"""Engine of `capy synth`: a cue sheet (`audio_cues.json`) → a stereo signal, with numpy and scipy only.

Clean room: nothing here reads the source video or `audio/audio.wav`. Everything specific to a piece (tempo,
notes, patterns, levels, sound effects) is in the cue sheet; this module only holds parametric generators
and the mixing chain:

    tracks (drums, bass, pad) → automation (mutes, gains, filter, dips) ───────────┐
    sound effects (impact, whoosh, riser, click, chime, sub drop) ─────────────────┤→ stereo width
    energy following: the music bus is corrected, per band and per bar, so that    │  → rounded peaks → target level
    music + sound effects get back to the measured levels (`music.energy`) ────────┘

Level convention: every `level_db` is in dBFS as measured by `capy audio` (power of one STFT frame,
Hann window of ~43 ms, summed over frequencies; a full-scale sine is −1.2 dB there). For a sound with an
attack (drum hit, impact, click, chime) it is the `level_db` of an event: what the attack adds
in the 43 ms that follow it. A `gain_db` is a relative adjustment (0 = unchanged).

Randomness (noises, phases) is drawn from a fixed seed (`seed` of the cue sheet + name of the source): two renders
of the same cue sheet are identical, and adjusting one sound effect does not change the grain of the others.
"""
from __future__ import annotations

import json
import math
import re
import zlib
from pathlib import Path

from .common import die, info

FORMAT = "vre.audio_cues/1"
BANDS3 = (("low", 20.0, 250.0), ("mid", 250.0, 4000.0), ("high", 4000.0, 20000.0))  # the bands of `per_frame`
ENBW = 1.5  # a power summed over the bins of a Hann window is 1.5 × the true power
VELOCITY_DB = {"X": 0.0, "x": -5.0, "o": -10.0}  # pattern symbols: accent, normal hit, ghost note
RESTS = ".·-_ "
SFX_KINDS = ("impact", "click", "noise", "whoosh", "riser", "chime", "sub_drop")
CHORDS = {"": (0, 4, 7), "maj": (0, 4, 7), "m": (0, 3, 7), "min": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10),
          "maj7": (0, 4, 7, 11), "dim": (0, 3, 6), "aug": (0, 4, 8), "sus2": (0, 2, 7), "sus4": (0, 5, 7), "5": (0, 7)}
_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_ACC = {"": 0, "#": 1, "♯": 1, "b": -1, "♭": -1}


# --------------------------------------------------------------------------
# Cue sheet: reading, writing, small conversions
# --------------------------------------------------------------------------


def load_score(path: Path) -> dict:
    path = Path(path).expanduser()
    if not path.is_file():
        die(f"cue sheet not found: {path} (build it with `capy cues <analysis folder>`).")
    try:
        score = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        die(f"unreadable cue sheet ({path.name}, line {exc.lineno}, column {exc.colno}): {exc.msg}")
    if not isinstance(score, dict) or "duration_s" not in score:
        die(f"{path.name} is not a `capy cues` cue sheet (JSON object with \"duration_s\" expected).")
    if score.get("format") not in (None, FORMAT):
        info(f"warning: unknown cue sheet format \"{score.get('format')}\" (expected {FORMAT}), trying to read it anyway.")
    return score


def dump_score(obj, width: int = 168) -> str:
    """Readable, compact JSON: an object or a list fits on one line whenever possible (one line per
    bar, per pattern, per note, per sound effect), otherwise it is unfolded. Numbers rounded to 4 decimals."""

    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, bool) or o is None or isinstance(o, (str, int)):
            return o
        f = float(o)
        if not math.isfinite(f):
            return None
        return int(f) if f == int(f) and abs(f) < 1e15 and not isinstance(o, float) else round(f, 4)

    def flat(o) -> bool:  # object with no sub-object (a sound effect, a note, a voice): it gets a longer line
        return isinstance(o, dict) and not any(isinstance(v, dict) or (isinstance(v, list) and any(isinstance(x, (dict, list)) for x in v))
                                               for v in o.values())

    def fmt(o, ind: int) -> str:
        one = json.dumps(o, ensure_ascii=False, separators=(", ", ": "))
        if not isinstance(o, (dict, list)) or not o or len(one) + ind <= (300 if flat(o) else width):
            return one
        pad = " " * (ind + 1)
        if isinstance(o, dict):
            rows = [f"{pad}{json.dumps(k, ensure_ascii=False)}: {fmt(v, ind + 1)}" for k, v in o.items()]
            return "{\n" + ",\n".join(rows) + "\n" + " " * ind + "}"
        return "[\n" + ",\n".join(pad + fmt(v, ind + 1) for v in o) + "\n" + " " * ind + "]"

    return fmt(clean(obj), 0) + "\n"


def db2a(db: float) -> float:
    return 10.0 ** (float(db) / 20.0)


def note_to_midi(name) -> int:
    m = re.fullmatch(r"\s*([A-Ga-g])([#b♯♭]?)(-?\d+)\s*", str(name))
    if not m:
        die(f"unreadable note in the cue sheet: \"{name}\" (expected: F1, A#1, Bb2…).")
    return 12 * (int(m.group(3)) + 1) + _PC[m.group(1).upper()] + _ACC[m.group(2)]


def midi_to_hz(midi: float, a4: float = 440.0) -> float:
    return float(a4) * 2.0 ** ((float(midi) - 69.0) / 12.0)


def parse_chord(name):
    """`Fm7` → (pitch class of the root, intervals in semitones); None for "no chord" (N)."""
    s = str(name or "").strip()
    if s in ("", "N", "-", "none"):
        return None
    m = re.fullmatch(r"([A-Ga-g])([#b♯♭]?)(.*)", s)
    if not m or m.group(3) not in CHORDS:
        die(f"unreadable chord in the cue sheet: \"{name}\" (known qualities: {', '.join(repr(q) for q in CHORDS)}).")
    return (_PC[m.group(1).upper()] + _ACC[m.group(2)]) % 12, CHORDS[m.group(3)]


def _num(d: dict, key: str, default: float) -> float:
    v = d.get(key)
    return float(default if v is None else v)


def _seed(base, *parts) -> int:
    return (int(base) * 1_000_003 + zlib.crc32("/".join(str(p) for p in parts).encode())) % (2 ** 32)


class Grid:
    """Constant-tempo grid. Bar `first_downbeat_bar` starts at `first_downbeat_s`; a pickup (bar
    before it) therefore has a theoretical start earlier, possibly before 0."""

    def __init__(self, g: dict, duration: float):
        bpm = float(g.get("bpm") or 0)
        if bpm <= 0:
            die("cue sheet: \"grid.bpm\" must be a positive tempo (or \"grid\" must be null: sound effects only).")
        self.bpm = bpm
        self.beats_per_bar = int(g.get("beats_per_bar") or 4)
        self.beat = 60.0 / bpm
        self.bar = self.beat * self.beats_per_bar
        self.t1 = float(g.get("first_downbeat_s") or 0.0)
        self.n1 = int(g.get("first_downbeat_bar") or 0)
        self.duration = duration

    def bar_start(self, n: int) -> float:
        return self.t1 + (n - self.n1) * self.bar

    def span(self, a: int, b: int) -> tuple[float, float]:
        return max(0.0, self.bar_start(a)), min(self.duration, self.bar_start(b + 1))


def _span(item: dict, grid: Grid | None, duration: float, what: str) -> tuple[float, float]:
    """Time range of an entry: `t0`/`t1` in seconds if present, otherwise `bars` (one bar or [first, last])."""
    if "t0" in item or "t1" in item:
        return max(0.0, _num(item, "t0", 0.0)), min(duration, _num(item, "t1", duration))
    bars = item.get("bars", item.get("bar"))
    if bars is None:
        return 0.0, duration
    if grid is None:
        die(f"{what}: range given in bars, but the cue sheet has no grid (\"grid\"); give t0 and t1 in seconds.")
    if isinstance(bars, (int, float)):
        bars = [bars, bars]
    return grid.span(int(bars[0]), int(bars[-1]))


# --------------------------------------------------------------------------
# Measurements (the same as `capy audio`, to compare like with like)
# --------------------------------------------------------------------------


def _nfft(sr: int) -> int:
    return 1 << int(round(math.log2(sr * 0.0427)))


def band_powers(mono, sr: int):
    """Low / mid / high power of each STFT frame (Hann STFT ~43 ms, hop ~5.3 ms) → (times, array [3, frames])."""
    import numpy as np

    n_fft, hop = _nfft(sr), max(1, int(round(sr * 0.005333)))
    w = np.hanning(n_fft)
    scale = 2.0 / (w.sum() ** 2)
    f = np.fft.rfftfreq(n_fft, 1.0 / sr)
    masks = [(f >= lo) & (f < hi) for _, lo, hi in BANDS3]
    view = np.lib.stride_tricks.sliding_window_view(np.pad(np.asarray(mono, dtype=np.float64), n_fft // 2), n_fft)[::hop]
    out = np.zeros((3, view.shape[0]))
    for a in range(0, view.shape[0], 512):
        S = np.abs(np.fft.rfft(view[a:a + 512] * w, axis=1)) ** 2
        for k, m in enumerate(masks):
            out[k, a:a + S.shape[0]] = S[:, m].sum(axis=1) * scale
    return np.arange(view.shape[0]) * hop / sr, out


def _interval_means(times, P, edges):
    """Mean of each row of P over the intervals [edges[i], edges[i+1]) → array [rows, intervals]."""
    import numpy as np

    idx = np.searchsorted(times, edges)
    out = np.zeros((P.shape[0], len(edges) - 1))
    for i in range(len(edges) - 1):
        a = min(int(idx[i]), P.shape[1] - 1)
        b = max(a + 1, int(idx[i + 1]))
        out[:, i] = P[:, a:b].mean(axis=1)
    return out


def win_level_db(x, sr: int) -> float:
    """Maximum level of a sound, as seen by one analysis frame (`level_db` convention)."""
    import numpy as np
    from scipy.signal import fftconvolve

    mono = x.mean(axis=1) if x.ndim == 2 else x
    n_fft = _nfft(sr)
    p = float(fftconvolve(mono ** 2, np.hanning(n_fft) ** 2, mode="full").max()) * 4.0 / n_fft
    return 10.0 * math.log10(max(p, 1e-20))


def onset_level_db(x, sr: int) -> float:
    """Level of an attack, measured like the `level_db` of a `capy audio` event: over the ~43 ms that follow
    the attack (9 STFT frames), maximum of each bin, summed over frequencies. `x` must start on the attack."""
    import numpy as np

    mono = x.mean(axis=1) if x.ndim == 2 else x
    n_fft, hop = _nfft(sr), max(1, int(round(sr * 0.005333)))
    w = np.hanning(n_fft)
    xp = np.concatenate([np.zeros(n_fft // 2), mono, np.zeros(n_fft + 9 * hop)])
    P = (np.abs(np.fft.rfft(np.stack([xp[k * hop: k * hop + n_fft] for k in range(9)]) * w, axis=1)) ** 2).max(axis=0)
    f = np.fft.rfftfreq(n_fft, 1.0 / sr)
    return 10.0 * math.log10(max(float(P[f >= 20.0].sum()) * 2.0 / (w.sum() ** 2), 1e-20))


def at_level(x, sr: int, level_db: float, attack: bool = False):
    """Brings a sound to the wanted level; `attack`: sound with an attack (hit, click, chime), measured like an event."""
    return x * db2a(float(level_db) - (onset_level_db(x, sr) if attack else win_level_db(x, sr)))


# --------------------------------------------------------------------------
# Synthesis building blocks
# --------------------------------------------------------------------------


def _bell_noise(rng, n: int, sr: int, fc: float, bw_oct: float):
    """Noise whose spectrum is a bell in log-frequency (center `fc`, standard deviation `bw_oct` octaves), power 1."""
    import numpy as np

    f = np.fft.rfftfreq(n, 1.0 / sr)
    W = np.exp(-0.5 * (np.log2(np.maximum(f, 1.0) / max(20.0, fc)) / max(0.1, bw_oct)) ** 2)
    W[f < 20.0] = 0.0
    x = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * W, n)
    return x / (math.sqrt(float(np.mean(x ** 2))) + 1e-12)


def _stereo(mid, side, width: float):
    """Two independent signals → stereo; `width` = amplitude of the side channel relative to the mid."""
    import numpy as np

    return np.stack([mid + width * side, mid - width * side], axis=1) / math.sqrt(1.0 + width * width)


def _swept_noise(rng, n: int, sr: int, f0: float, f1: float, sweep_n: int, bw_rel: float = 1.0):
    """Noise whose band glides from f0 to f1 in `sweep_n` samples then stays on f1: a complex low-pass noise
    is shifted in frequency (heterodyning), which gives a continuous sweep without a variable filter."""
    import numpy as np

    f0, f1 = max(40.0, f0), max(40.0, f1)
    fc = f0 * (f1 / f0) ** np.clip(np.arange(n) / max(1, sweep_n), 0.0, 1.0)
    half_band = 0.5 * bw_rel * math.sqrt(f0 * f1)
    fz = np.fft.fftfreq(n, 1.0 / sr)
    z = np.fft.ifft(np.fft.fft(rng.standard_normal(n) + 1j * rng.standard_normal(n)) * np.exp(-0.5 * (fz / half_band) ** 2))
    x = np.real(z * np.exp(2j * np.pi * np.cumsum(fc) / sr))
    return x / (math.sqrt(float(np.mean(x ** 2))) + 1e-12)


def perc_hit(sr: int, rng, p: dict):
    """Parametric hit: tonal body (sine whose pitch falls by `drop_st` semitones) + bell-shaped noise around
    `noise_hz`, under an exponential envelope that has lost 10 dB at `decay_ms`. `tone_mix` = share of the energy
    given to the tonal body."""
    import numpy as np

    decay = max(0.004, _num(p, "decay_ms", 80.0) / 1000.0)
    attack = max(0.0003, _num(p, "attack_ms", 1.0) / 1000.0)
    tau = 0.8686 * decay
    n = int(sr * min(4.0, attack + 7.0 * tau)) + 1
    t = np.arange(n) / sr
    env = np.exp(-np.maximum(t - attack, 0.0) / tau) * np.minimum(1.0, t / attack)
    mix = min(1.0, max(0.0, _num(p, "tone_mix", 0.5)))
    tone_hz = _num(p, "tone_hz", 0.0)
    out = np.zeros((n, 2))
    if tone_hz > 0 and mix > 0:
        tau_p = min(0.04, max(0.006, 0.5 * tau))
        f = tone_hz * 2.0 ** (_num(p, "drop_st", 0.0) / 12.0 * np.exp(-t / tau_p))
        out += (math.sqrt(2.0 * mix) * np.sin(2.0 * np.pi * np.cumsum(f) / sr))[:, None]
    else:
        mix = 0.0
    if mix < 1.0:
        fc, bw = _num(p, "noise_hz", 2000.0), _num(p, "noise_bw_oct", 1.2)
        out += math.sqrt(1.0 - mix) * _stereo(_bell_noise(rng, n, sr, fc, bw), _bell_noise(rng, n, sr, fc, bw), _num(p, "width", 0.35))
    return out * env[:, None]


def _pan(x, pan):
    """`pan` = measured balance (−1 hard left … +1 hard right, in power); a number or [start, end]."""
    import numpy as np

    if pan is None:
        return x
    if isinstance(pan, (list, tuple)):
        p = np.linspace(float(pan[0]), float(pan[-1]), x.shape[0])
    else:
        p = np.full(x.shape[0], float(pan))
    if not np.any(np.abs(p) > 1e-3):
        return x
    theta = math.pi / 4 + 0.5 * np.arcsin(np.clip(p, -1.0, 1.0))
    return x * (math.sqrt(2.0) * np.stack([np.cos(theta), np.sin(theta)], axis=1))


def _add(buf, x, t: float, sr: int):
    i0 = int(round(t * sr))
    a, b = max(0, i0), min(buf.shape[0], i0 + x.shape[0])
    if b > a:
        buf[a:b] += x[a - i0:b - i0]


def _mask(n: int, sr: int, t0: float, t1: float, ramp: float = 0.015):
    """1 within [t0, t1), 0 elsewhere. The ramps end on the boundaries: a hit placed exactly on t0 or t1
    is never half cut."""
    import numpy as np

    t = np.arange(n) / sr
    return np.minimum(np.clip((t - (t0 - ramp)) / ramp, 0.0, 1.0), np.clip((t1 - t) / ramp, 0.0, 1.0))


def _steps(n: int, sr: int, t0s, vals, ramp: float = 0.02):
    """Piecewise-constant curve (vals[i] from t0s[i] on); each ramp ends on its boundary."""
    import numpy as np

    xs, ys, prev = [], [], vals[0]
    for a, v in zip(t0s, vals):
        xs += [a - ramp, a]
        ys += [prev, v]
        prev = v
    return np.interp(np.arange(n) / sr, xs, ys)


def _lowpass(x, sr: int, fc: float, order: int = 2):
    from scipy.signal import butter, sosfiltfilt

    fc = min(max(30.0, float(fc)), 0.45 * sr)
    return sosfiltfilt(butter(order, fc, "low", fs=sr, output="sos"), x, axis=0)


def _split3(x, sr: int):
    """Three complementary bands (their sum gives back x), split at the boundaries of `per_frame` (250 Hz, 4 kHz)."""
    lo = _lowpass(x, sr, BANDS3[0][2], 4)
    lm = _lowpass(x, sr, BANDS3[1][2], 4)
    return [lo, lm - lo, x - lm]


# --------------------------------------------------------------------------
# Tracks
# --------------------------------------------------------------------------


def render_drums(tr: dict, grid: Grid | None, n: int, sr: int, seed: int):
    import numpy as np

    if grid is None:
        die(f"track \"{tr.get('id', 'drums')}\": drums need a grid (\"grid\").")
    buf = np.zeros((n, 2))
    protos = {}
    for name, p in (tr.get("voices") or {}).items():
        hit = perc_hit(sr, np.random.default_rng(_seed(seed, "drums", name)), p)
        protos[name] = _pan(at_level(hit, sr, _num(p, "level_db", -12.0), attack=True), p.get("pan"))
    hits = 0
    for pat in tr.get("patterns") or []:
        bars = pat.get("bars", pat.get("bar"))
        if bars is None:
            die("drum pattern without \"bars\": give the bar or the range [first, last].")
        a, b = (int(bars), int(bars)) if isinstance(bars, (int, float)) else (int(bars[0]), int(bars[-1]))
        for name, steps in pat.items():
            if name in ("bars", "bar", "note", "assumed") or not isinstance(steps, str):
                continue
            if name not in protos:
                die(f"drum pattern (bars {a}-{b}): the voice \"{name}\" is not described in \"voices\".")
            for nbar in range(a, b + 1):
                t_bar = grid.bar_start(nbar)
                for i, ch in enumerate(steps):
                    if ch in RESTS:
                        continue
                    if ch not in VELOCITY_DB:
                        die(f"drum pattern \"{steps}\": unknown symbol \"{ch}\" (X accent, x hit, o ghost note, . rest).")
                    t = t_bar + i * grid.bar / len(steps)
                    if 0.0 <= t < grid.duration:
                        _add(buf, protos[name] * db2a(VELOCITY_DB[ch]), t, sr)
                        hits += 1
    return buf, f"{hits} hits"


def render_bass(tr: dict, grid: Grid | None, n: int, sr: int, a4: float):
    """Sustained bass: one note per range, continuous phase, short glide between two notes."""
    import numpy as np
    from scipy.ndimage import uniform_filter1d

    freq = np.zeros(n)
    amp = np.zeros(n)
    count = 0
    for note in tr.get("notes") or []:
        if note.get("note") in (None, "", "-", "rest"):
            continue
        t0, t1 = _span(note, grid, n / sr, "bass note")
        a, b = max(0, int(round(t0 * sr))), min(n, int(round(t1 * sr)))
        if b <= a:
            continue
        freq[a:b] = midi_to_hz(note_to_midi(note["note"]) + _num(note, "cents", 0.0) / 100.0, a4)
        amp[a:b] = db2a(_num(note, "gain_db", 0.0))
        count += 1
    if not count:
        return np.zeros((n, 2)), "no notes"
    # in the rests the frequency keeps that of the neighboring note: no glide up from 0 Hz
    idx = np.where(freq > 0, np.arange(n), 0)
    np.maximum.accumulate(idx, out=idx)
    freq = freq[idx]
    first = int(np.argmax(freq > 0))
    freq[:first] = freq[first]
    freq = uniform_filter1d(freq, size=max(1, int(_num(tr, "glide_ms", 25.0) / 1000.0 * sr)), mode="nearest")
    amp = uniform_filter1d(amp, size=max(1, int(0.02 * sr)), mode="constant")
    phase = 2.0 * np.pi * np.cumsum(freq) / sr
    wave = str(tr.get("wave") or "sine")
    if wave not in ("sine", "saw", "square"):
        die(f"track \"{tr.get('id', 'bass')}\": unknown waveform \"{wave}\" (sine, saw, square).")
    x = np.sin(phase)
    power = 1.0
    if wave != "sine":
        ks = [k for k in range(2, 9) if (wave == "saw" or k % 2 == 1) and k * float(freq.max()) < 0.45 * sr]
        if ks:
            # harmonics in 1/k, scaled so that their total power is `harmonics_db` below the fundamental
            target = 10.0 ** (_num(tr, "harmonics_db", -6.0) / 10.0)
            g = math.sqrt(target / sum(1.0 / k ** 2 for k in ks))
            for k in ks:
                x += g / k * np.sin(k * phase)
            power += target
    peak = math.sqrt(2.0 * 10.0 ** (_num(tr, "level_db", -14.0) / 10.0) / (ENBW * power))
    x = x * amp * peak
    return np.stack([x, x], axis=1), f"{count} notes, {wave} wave"


def render_pad(tr: dict, grid: Grid | None, n: int, sr: int, a4: float, seed: int):
    """Pad: each note of the chord = two sawtooths (one per side, different phases), low-pass filter.
    `detune_cents` detunes them: more alive, but the beating modulates the level (0 by default: still pad)."""
    import numpy as np

    size = 2048
    ramp = np.arange(size + 1)
    octave = int(_num(tr, "octave", 3))
    detune = _num(tr, "detune_cents", 0.0)
    cutoff = _num(tr, "lowpass_hz", 1800.0)
    att, rel = _num(tr, "attack_ms", 40.0) / 1000.0, _num(tr, "release_ms", 150.0) / 1000.0
    cross = min(1.0, max(0.0, _num(tr, "width", 0.25))) * 1.4
    rng = np.random.default_rng(_seed(seed, "pad", tr.get("id", "pad")))
    buf = np.zeros((n, 2))
    active = np.zeros(n)
    count = 0
    for ch in tr.get("chords") or []:
        parsed = parse_chord(ch.get("chord"))
        if parsed is None:
            continue
        t0, t1 = _span(ch, grid, n / sr, "chord")
        a, b = max(0, int(round(t0 * sr))), min(n, int(round((t1 + rel) * sr)))
        if b <= a:
            continue
        t = np.arange(a, b) / sr
        env = np.minimum(np.clip((t - t0) / max(att, 1e-4), 0.0, 1.0), np.clip((t1 + rel - t) / max(rel, 1e-4), 0.0, 1.0))
        env *= db2a(_num(ch, "gain_db", 0.0))
        root = 12 * (octave + 1) + parsed[0]
        for iv in parsed[1]:
            f0 = midi_to_hz(root + iv, a4)
            kmax = max(1, min(64, int(min(0.45 * sr, 4.0 * cutoff) / f0)))
            table = np.zeros(size + 1)
            for k in range(1, kmax + 1):
                table += np.sin(2.0 * np.pi * k * ramp / size) / k
            sides = []
            for sign in (1.0, -1.0):
                ph = (rng.random() + f0 * 2.0 ** (sign * detune / 1200.0) * t) % 1.0
                sides.append(np.interp(ph * size, ramp, table))
            mid_, side_ = 0.5 * (sides[0] + sides[1]), 0.5 * (sides[0] - sides[1])
            buf[a:b, 0] += (mid_ + cross * side_) * env
            buf[a:b, 1] += (mid_ - cross * side_) * env
        active[a:b] = np.maximum(active[a:b], env)
        count += 1
    if not count:
        return buf, "no chords"
    buf = _lowpass(buf, sr, cutoff, 2)
    on = active > 0.5
    if on.any():
        mean = float(np.mean(buf[on].mean(axis=1) ** 2))
        buf *= math.sqrt(10.0 ** (_num(tr, "level_db", -26.0) / 10.0) / (ENBW * max(mean, 1e-12)))
    return buf, f"{count} chords"


# --------------------------------------------------------------------------
# Sound effects
# --------------------------------------------------------------------------


def render_sfx(s: dict, sr: int, seed: int, a4: float):
    """One sound effect → (stereo signal at level `level_db`, start time in seconds)."""
    import numpy as np

    sid = s.get("id", "?")
    kind = s.get("kind")
    rng = np.random.default_rng(_seed(seed, "sfx", sid, kind))
    if kind in ("impact", "click"):
        p = dict(s)
        p.setdefault("decay_ms", 120.0 if kind == "impact" else 25.0)
        p.setdefault("tone_hz", 60.0 if kind == "impact" else 2500.0)
        p.setdefault("tone_mix", 0.6 if kind == "impact" else 0.3)
        p.setdefault("noise_hz", 1500.0 if kind == "impact" else 3000.0)
        p.setdefault("drop_st", 12.0 if kind == "impact" else 0.0)
        x = perc_hit(sr, rng, p)
    elif kind in ("noise", "whoosh"):
        # burst (sharp attack) or whoosh (slow rise): noise with a gliding band, rise then decay
        attack = max(0.002, _num(s, "attack_s", 0.01 if kind == "noise" else 0.3))
        decay = max(0.02, _num(s, "decay_s", 0.3))  # duration of the fall down to −20 dB
        n = int(sr * (attack + min(4.0, 2.0 * decay)))
        t = np.arange(n) / sr
        up = np.clip(t / attack, 0.0, 1.0)
        env = (up if kind == "noise" else np.sin(0.5 * np.pi * up) ** 2) * np.exp(-np.maximum(t - attack, 0.0) * 2.3026 / decay)
        env *= np.clip((n - 1 - np.arange(n)) / (0.02 * sr), 0.0, 1.0)
        sweep = s.get("sweep_hz") or [_num(s, "centroid_hz", 2500.0)] * 2
        f0, f1 = float(sweep[0]), float(sweep[-1])
        sweep_n = int(sr * max(0.05, _num(s, "duration_s", attack + decay)))
        x = _stereo(_swept_noise(rng, n, sr, f0, f1, sweep_n), _swept_noise(rng, n, sr, f0, f1, sweep_n), _num(s, "width", 0.5))
        x *= env[:, None]
    elif kind == "riser":
        # riser: band-limited noise whose level climbs by `rise_db`, steadily in dB, up to `level_db`
        dur = max(0.1, _num(s, "duration_s", 1.5))
        rel = max(0.01, _num(s, "release_ms", 120.0) / 1000.0)
        n = int(sr * (dur + rel))
        t = np.arange(n) / sr
        env_db = -_num(s, "rise_db", 18.0) * (1.0 - np.minimum(t / dur, 1.0)) - 60.0 * np.clip((t - dur) / rel, 0.0, 1.0)
        env = 10.0 ** (env_db / 20.0) * np.clip(t / 0.03, 0.0, 1.0)
        band = s.get("band_hz") or [200.0, 4000.0]
        lo, hi = max(20.0, float(band[0])), max(40.0, float(band[-1]))
        fc, bw = math.sqrt(lo * hi), max(0.3, math.log2(hi / lo) / 3.0)
        x = _stereo(_bell_noise(rng, n, sr, fc, bw), _bell_noise(rng, n, sr, fc, bw), _num(s, "width", 0.3))
        tone = s.get("tone_hz")
        if tone:  # option: a sine that glides from tone_hz[0] to tone_hz[1] during the rise
            f = float(tone[0]) * (float(tone[-1]) / float(tone[0])) ** np.minimum(t / dur, 1.0)
            x += (math.sqrt(2.0) * np.sin(2.0 * np.pi * np.cumsum(f) / sr))[:, None]
        x *= env[:, None]
    elif kind == "chime":
        if s.get("note"):
            f0 = midi_to_hz(note_to_midi(s["note"]) + _num(s, "cents", 0.0) / 100.0, a4)
        else:
            f0 = _num(s, "hz", 880.0)
        ratios = [float(r) for r in (s.get("partials") or [1.0, 2.0, 3.0, 4.2])]
        decay = max(0.02, _num(s, "decay_ms", 400.0) / 1000.0)
        attack = max(0.0005, _num(s, "attack_ms", 2.0) / 1000.0)
        n = int(sr * min(6.0, attack + 7.0 * 0.8686 * decay)) + 1
        t = np.arange(n) / sr
        mono = np.zeros(n)
        for rank, r in enumerate(ratios):
            if r * f0 < 0.45 * sr:  # high partials die out faster, as on a real chime
                mono += np.sin(2.0 * np.pi * r * f0 * t + rng.random() * 6.283) / (rank + 1) * np.exp(-t / (0.8686 * decay / (1.0 + 0.35 * rank)))
        mono *= np.minimum(1.0, t / attack)
        x = np.stack([mono, mono], axis=1)
    elif kind == "sub_drop":
        decay = max(0.1, _num(s, "decay_ms", 500.0) / 1000.0)
        sweep = s.get("sweep_hz") or [90.0, 40.0]
        n = int(sr * min(6.0, 7.0 * 0.8686 * decay)) + 1
        t = np.arange(n) / sr
        f = float(sweep[0]) * (float(sweep[-1]) / float(sweep[0])) ** np.minimum(t / (2.0 * decay), 1.0)
        mono = np.sin(2.0 * np.pi * np.cumsum(f) / sr) * np.exp(-t / (0.8686 * decay)) * np.minimum(1.0, t / 0.004)
        x = np.stack([mono, mono], axis=1)
    else:
        die(f"sound effect \"{sid}\": unknown type \"{kind}\" (types: {', '.join(SFX_KINDS)}).")
    x = at_level(x, sr, _num(s, "level_db", -18.0) + _num(s, "gain_db", 0.0), attack=kind not in ("noise", "whoosh", "riser"))
    return _pan(x, s.get("pan")), float(s["t"])


# --------------------------------------------------------------------------
# Energy following
# --------------------------------------------------------------------------


def _energy_points(energy: dict, duration: float):
    """`music.energy.points` → (interval starts, targets [3, n] in dB, NaN = no target). Each interval
    lasts until the start of the next one."""
    import numpy as np

    rows = []
    for g in energy.get("points") or []:
        if g.get("t0") is not None and float(g["t0"]) < duration - 1e-3:
            rows.append((float(g["t0"]), [math.nan if g.get(f"{name}_db") is None else float(g[f"{name}_db"]) for name, _, _ in BANDS3]))
    rows.sort(key=lambda r: r[0])
    return np.array([r[0] for r in rows]), np.array([r[1] for r in rows]).T.reshape(3, -1)


def follow_energy(music, sfx, sr: int, energy: dict):
    """Corrects the music bus, per band and per interval, so that music + sound effects have the measured levels.

    Sound effects keep their own level: their share is removed from the target, the music supplies the rest. The
    correction is capped (`max_correction_db`): it adjusts a balance, it does not fabricate a missing sound.
    """
    import numpy as np

    n = music.shape[0]
    t0s, target_db = _energy_points(energy, n / sr)
    if t0s.size == 0:
        return music, None
    lim = abs(_num(energy, "max_correction_db", 12.0))
    edges = np.append(t0s, n / sr)
    target = 10.0 ** (target_db / 10.0)
    times, p_sfx = band_powers(sfx.mean(axis=1), sr)
    sfx_i = _interval_means(times, p_sfx, edges)
    want = np.maximum(target - sfx_i, target * 10.0 ** (-lim / 10.0))
    bands = _split3(music, sr)
    gain_db = np.zeros_like(target_db)
    out = music
    for _ in range(2):  # two passes: band filters are not walls, the first correction spills over a little
        mus_i = _interval_means(*band_powers(out.mean(axis=1), sr), edges)
        ok = np.isfinite(want) & (mus_i > 1e-10)
        step = np.where(ok, 10.0 * np.log10(np.where(ok, want, 1.0) / np.maximum(mus_i, 1e-12)), 0.0)
        gain_db = np.clip(gain_db + step, -lim, lim)
        out = sum(b * (10.0 ** (_steps(n, sr, t0s, gain_db[k]) / 20.0))[:, None] for k, b in enumerate(bands))
    stats = {name: {"mean_abs_db": round(float(np.mean(np.abs(gain_db[k]))), 1),
                    "at_limit": int(np.sum(np.abs(gain_db[k]) >= lim - 0.05))} for k, (name, _, _) in enumerate(BANDS3)}
    stats["intervals"] = int(t0s.size)
    return out, stats


# --------------------------------------------------------------------------
# Full render
# --------------------------------------------------------------------------


def _fade_curve_db(a: dict, n: int, sr: int, t0: float, t1: float):
    import numpy as np

    pts = a.get("curve_db")
    if not pts:
        end = -abs(_num(a, "drop_db", 60.0)) if a.get("type") == "fade_out" else 0.0
        start = 0.0 if a.get("type") == "fade_out" else -abs(_num(a, "rise_db", 60.0))
        pts = [start, end]
    return np.interp(np.arange(n) / sr, np.linspace(t0, max(t1, t0 + 1e-3), len(pts)), [float(v) for v in pts])


def render(score: dict, follow: bool | None = None):
    """Cue sheet → (stereo signal before leveling, sample rate, report)."""
    import numpy as np

    sr = int(score.get("sample_rate") or 48000)
    duration = float(score.get("duration_s") or 0.0)
    if not 0.05 <= duration <= 3600:
        die(f"cue sheet: \"duration_s\" = {duration} s, out of bounds (0.05 s to 1 h).")
    n = int(round(duration * sr))
    seed = int(score.get("seed") or 0)
    a4 = _num(score.get("key") or {}, "a4_hz", 440.0)
    grid = Grid(score["grid"], duration) if score.get("grid") else None
    music_def = score.get("music") or {}
    report = {"tracks": {}, "sfx": 0, "automation": 0}

    # ---- tracks ----
    tracks = {}
    for i, tr in enumerate(music_def.get("tracks") or []):
        tid, typ = str(tr.get("id") or f"track{i + 1}"), tr.get("type")
        if typ == "drums":
            buf, what = render_drums(tr, grid, n, sr, seed)
        elif typ == "bass":
            buf, what = render_bass(tr, grid, n, sr, a4)
        elif typ == "pad":
            buf, what = render_pad(tr, grid, n, sr, a4, seed)
        else:
            die(f"track \"{tid}\": unknown type \"{typ}\" (drums, bass, pad).")
        tracks[tid] = buf * db2a(_num(tr, "gain_db", 0.0))
        report["tracks"][tid] = what

    # ---- automation ----
    gain_db = np.zeros(n)     # music bus
    master_db = np.zeros(n)   # music + sound effects
    lowpass = []
    for a in music_def.get("automation") or []:
        typ = a.get("type", "section")
        t0, t1 = _span(a, grid, duration, f"automation \"{typ}\"")
        if t1 <= t0:
            continue
        report["automation"] += 1
        if typ == "section":
            m = _mask(n, sr, t0, t1)
            for tid in a.get("mute") or []:
                if tid not in tracks:
                    die(f"automation {a.get('section', '')}: track \"{tid}\" to mute not found (tracks: {', '.join(tracks) or 'none'}).")
                tracks[tid] = tracks[tid] * (1.0 - m)[:, None]
            gain_db += _num(a, "gain_db", 0.0) * m
            if a.get("lowpass_hz"):
                lowpass.append((float(a["lowpass_hz"]), m))
        elif typ == "dip":
            curve = -abs(_num(a, "depth_db", 12.0)) * _mask(n, sr, t0, t1, 0.03)
            if a.get("target") == "master":
                master_db += curve
            else:
                gain_db += curve
        elif typ in ("fade_in", "fade_out"):
            master_db += _fade_curve_db(a, n, sr, t0, t1)
        else:
            die(f"automation: unknown type \"{typ}\" (section, dip, fade_in, fade_out).")

    music = np.zeros((n, 2))
    for buf in tracks.values():
        music += buf
    for fc, m in lowpass:
        music = music * (1.0 - m)[:, None] + _lowpass(music, sr, fc, 2) * m[:, None]
    start = _num(music_def, "start_s", 0.0)
    if start > 0:
        gain_db += -120.0 * (1.0 - _mask(n, sr, start, duration + 1.0, 0.01))
    master = 10.0 ** (master_db / 20.0)
    music *= (10.0 ** (gain_db / 20.0) * master)[:, None]

    # ---- sound effects ----
    sfx = np.zeros((n, 2))
    fps = score.get("fps")
    for s in score.get("sfx") or []:
        if s.get("t") is None:
            if s.get("frame") is None or not fps:
                die(f"sound effect \"{s.get('id', '?')}\": neither \"t\" (seconds) nor \"frame\" (with \"fps\" in the header).")
            s = {**s, "t": float(s["frame"]) / float(fps) - _num(score, "audio_offset_s", 0.0)}
        x, t = render_sfx(s, sr, seed, a4)
        _add(sfx, x, t, sr)
        report["sfx"] += 1
    sfx *= master[:, None]

    # ---- energy following ----
    energy = music_def.get("energy") or {}
    do_follow = bool(energy.get("follow", True)) if follow is None else follow
    if do_follow and energy.get("points") and tracks:
        music, report["follow"] = follow_energy(music, sfx, sr, energy)
    y = music + sfx

    # ---- stereo width ----
    width = (score.get("master") or {}).get("stereo_width")
    mid, side = 0.5 * (y[:, 0] + y[:, 1]), 0.5 * (y[:, 0] - y[:, 1])
    e_mid, e_side = float(np.sum(mid ** 2)), float(np.sum(side ** 2))
    if width is not None and e_mid > 0 and e_side > 0 and 0.0 <= float(width) < 0.95:
        g = min(2.0, math.sqrt(float(width) * e_mid / (e_side * (1.0 - float(width)))))
        y = np.stack([mid + g * side, mid - g * side], axis=1)
        e_side *= g * g
    report["stereo_width"] = round(e_side / (e_mid + e_side), 3) if e_mid + e_side > 0 else 0.0
    return y, sr, report


# --------------------------------------------------------------------------
# Limiter and leveling
# --------------------------------------------------------------------------


def soft_clip(y, ceiling_db: float, knee_db: float = 3.0):
    """Soft limiting: nothing changes below the knee (ceiling − `knee_db`); above it, the peak is rounded (tanh)
    and never reaches the ceiling. Only the transients are touched, the level between hits does not pump."""
    import numpy as np

    c = db2a(ceiling_db)
    k = c * db2a(-abs(knee_db))
    a = np.abs(y)
    return np.where(a <= k, y, np.sign(y) * (k + (c - k) * np.tanh((a - k) / (c - k))))


def master_to_file(y, sr: int, out_path: Path, target_lufs: float | None, tp_max_db: float, max_iter: int = 10) -> dict:
    """Rounds the peaks, measures (EBU R128, via ffmpeg), corrects the gain, repeats until the target level; writes the 24-bit WAV."""
    import os

    import numpy as np
    import soundfile as sf

    from .audio_core import loudness

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_name(out_path.stem + ".partial.wav")
    gain_db, ceiling = 0.0, float(tp_max_db) - 0.3
    res = {"passes": 0, "integrated_lufs": None, "true_peak_dbtp": None, "gain_db": 0.0}
    try:
        if float(np.abs(y).max()) < 1e-6:
            sf.write(str(tmp), y, sr, subtype="PCM_24")
            res["warning"] = "the render is silent (no audible track or sound effect)."
        else:
            for i in range(max_iter):
                z = soft_clip(y * db2a(gain_db), ceiling)
                sf.write(str(tmp), z, sr, subtype="PCM_24")
                m = loudness(tmp)
                lufs, tp = m.get("integrated_lufs"), m.get("true_peak_dbtp")
                res.update(passes=i + 1, integrated_lufs=lufs, true_peak_dbtp=tp, lra_lu=m.get("lra_lu"), gain_db=round(gain_db, 2),
                           limited_samples_pct=round(100.0 * float(np.mean(np.abs(y).max(axis=1) * db2a(gain_db) > db2a(ceiling - 3.0))), 2))
                if lufs is None or target_lufs is None:
                    break
                err, over = float(target_lufs) - lufs, (tp - float(tp_max_db)) if tp is not None else 0.0
                if abs(err) < 0.15 and over <= 0.05:  # ffmpeg gives the level to a tenth
                    break
                if over > 0.05:
                    ceiling -= over + 0.05
                gain_db += err
            if target_lufs is not None and res["integrated_lufs"] is not None and abs(float(target_lufs) - res["integrated_lufs"]) > 0.5:
                res["warning"] = (f"target level {target_lufs} LUFS not reached ({res['integrated_lufs']} LUFS): the peaks hit the ceiling. "
                                  "Lower the target or raise \"true_peak_max_dbtp\".")
        os.replace(tmp, out_path)
    finally:
        if tmp.exists():
            tmp.unlink()
    return res
