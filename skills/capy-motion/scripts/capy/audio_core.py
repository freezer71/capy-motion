"""Base of the audio module: loading, transforms, levels, per-video-frame descriptors.

The agent that reads these outputs hears nothing: everything measured here must be readable
in seconds AND in video frame numbers. The `Track` class holds the signal,
the time ↔ frame link and the cached transforms (computed once per analysis).

No heavy import at the top of the file (numpy, librosa… are imported inside the functions).
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from .common import die, info, need, run

# Frequency bands (Hz). The six bands describe timbre, the three bands are used for picture sync.
BANDS6 = [("sub", 20, 60), ("bass", 60, 250), ("low_mid", 250, 500), ("mid", 500, 2000),
          ("high_mid", 2000, 6000), ("air", 6000, 20000)]
BANDS6_LABELS = {"sub": "sub (20-60 Hz)", "bass": "bass (60-250 Hz)", "low_mid": "low-mid (250-500 Hz)",
             "mid": "mid (0.5-2 kHz)", "high_mid": "high-mid (2-6 kHz)", "air": "air (6-20 kHz)"}
BANDS3 = [("low", 20, 250), ("mid", 250, 4000), ("high", 4000, 20000)]

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

EPS = 1e-12


# --------------------------------------------------------------------------
# Small conversions
# --------------------------------------------------------------------------


def pdb(power, floor: float = -120.0):
    """Power → dB (clamped at `floor`)."""
    import numpy as np

    return np.maximum(10.0 * np.log10(np.maximum(power, EPS)), floor)


def adb(amp, floor: float = -120.0):
    """Amplitude → dB (clamped at `floor`)."""
    import numpy as np

    return np.maximum(20.0 * np.log10(np.maximum(amp, 1e-9)), floor)


def hz_to_midi(f: float) -> float:
    return 69.0 + 12.0 * math.log2(max(f, 1e-6) / 440.0)


def midi_to_hz(m: float) -> float:
    return 440.0 * 2.0 ** ((m - 69.0) / 12.0)


def midi_name(m: int) -> str:
    m = int(round(m))
    return f"{NOTE_NAMES[m % 12]}{m // 12 - 1}"


def note_of(f: float | None) -> dict | None:
    """Frequency → nearest note (English notation, A4 = 440 Hz) and deviation in cents."""
    if not f or f <= 0 or not math.isfinite(f):
        return None
    m = hz_to_midi(f)
    n = int(round(m))
    return {"hz": round(float(f), 2), "note": midi_name(n), "midi": n, "cents": int(round(100 * (m - n)))}


def fmt_hz(f: float | None) -> str:
    if f is None or not math.isfinite(f):
        return "—"
    return f"{f / 1000:.1f} kHz" if f >= 1000 else f"{f:.0f} Hz"


# --------------------------------------------------------------------------
# Audio track
# --------------------------------------------------------------------------


class Track:
    """Audio signal + time ↔ video frame link + cached transforms.

    Convention: frame `i` covers the interval [i / fps, (i + 1) / fps). A sound at time
    `t` (seconds from the start of the wav) falls on frame `floor((t + offset) * fps)`,
    where `offset` = start of the audio track − start of the video track in the source file.
    """

    def __init__(self, path: Path, fps: float, n_frames: int, offset: float = 0.0, label: str = "mix"):
        import numpy as np
        import soundfile as sf

        self.path = Path(path)
        if not self.path.is_file():
            die(f"audio file not found: {self.path} (rerun `capy ingest`).")
        try:
            y, sr = sf.read(str(self.path), dtype="float32", always_2d=True)
        except Exception as exc:  # unreadable or empty file
            die(f"unreadable audio file: {self.path} ({exc})")
        if y.shape[0] == 0:
            die(f"the audio track is empty (0 samples): {self.path}")
        if y.shape[1] > 2:
            y = y[:, :2]
        self.y = np.ascontiguousarray(y)
        self.sr = int(sr)
        self.n = int(y.shape[0])
        self.channels = int(y.shape[1])
        self.mono = np.ascontiguousarray(y.mean(axis=1))
        self.duration = self.n / self.sr
        self.fps = float(fps)
        self.n_frames = int(n_frames)
        self.offset = float(offset)
        self.label = label
        self._cache: dict = {}
        # Transform parameters, proportional to the sample rate.
        # "a" (analysis): window ~43 ms, hop ~5.3 ms → descriptors, bands, events.
        # "t" (transients): window ~10.7 ms, hop ~2.7 ms → fine timing of attacks.
        long = self.duration > 600
        self.nfft_a = _pow2(self.sr * 0.0427)
        self.hop_a = max(1, int(round(self.sr * (0.010667 if long else 0.005333))))
        self.nfft_t = _pow2(self.sr * 0.0107)
        self.hop_t = max(1, int(round(self.sr * (0.005333 if long else 0.002667))))

    # --- time ↔ frame -----------------------------------------------------

    def frame_of(self, t: float) -> int:
        f = int(math.floor((float(t) + self.offset) * self.fps + 1e-6))
        return max(0, min(f, max(0, self.n_frames - 1)))

    def t_of_frame(self, f: float) -> float:
        return float(f) / self.fps - self.offset

    @property
    def is_silent(self) -> bool:
        import numpy as np

        return bool(np.max(np.abs(self.y)) < 1e-4)  # < −80 dBFS everywhere

    # --- transforms (computed once) -----------------------------------------

    def _memo(self, key, fn):
        if key not in self._cache:
            self._cache[key] = fn()
        return self._cache[key]

    def stft(self, kind: str = "a", channel: str = "mono"):
        """STFT magnitude (float32, [n_bins, n_frames]). `kind`: "a" or "t"."""
        import librosa
        import numpy as np

        n_fft, hop = (self.nfft_a, self.hop_a) if kind == "a" else (self.nfft_t, self.hop_t)

        def compute():
            y = self.signal(channel)
            return np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop, window="hann", center=True)).astype(np.float32)

        return self._memo(("stft", kind, channel), compute)

    def signal(self, channel: str = "mono"):
        """`mono` (average), `left`, `right`, `mid`, `side`."""
        import numpy as np

        if channel in ("mono", "mid", "mix"):
            return self.mono
        left = self.y[:, 0]
        right = self.y[:, 1] if self.channels > 1 else self.y[:, 0]
        if channel == "left":
            return np.ascontiguousarray(left)
        if channel == "right":
            return np.ascontiguousarray(right)
        if channel == "side":
            return np.ascontiguousarray((left - right) * 0.5)
        die(f"unknown channel: {channel} (mono, left, right, mid, side)")

    def freqs(self, kind: str = "a"):
        import numpy as np

        n_fft = self.nfft_a if kind == "a" else self.nfft_t
        return np.fft.rfftfreq(n_fft, 1.0 / self.sr)

    def times(self, kind: str = "a"):
        import numpy as np

        hop = self.hop_a if kind == "a" else self.hop_t
        return np.arange(self.stft(kind).shape[1]) * hop / self.sr

    def rate(self, kind: str = "a") -> float:
        """Transform frames per second."""
        return self.sr / (self.hop_a if kind == "a" else self.hop_t)

    def band_mask(self, lo: float, hi: float, kind: str = "a"):
        f = self.freqs(kind)
        return (f >= lo) & (f < hi)

    def hpss(self):
        """Harmonic / percussive / residual separation (soft masks) on the analysis STFT.

        Harmonic = what holds over time (notes, pads); percussive = what is
        vertical (attacks); residual = neither (breaths, noise sweeps,
        reverb tails): that is where whooshes live.
        """
        import librosa

        def compute():
            S = self.stft("a")
            kt = _odd(0.16 * self.rate("a"))  # ~160 ms in time
            kf = _odd(700.0 / (self.sr / self.nfft_a))  # ~700 Hz in frequency
            H, P = librosa.decompose.hpss(S, kernel_size=(kt, kf), margin=(2.0, 2.0))
            R = S - H - P
            return H, P, R.clip(min=0)

        return self._memo("hpss", compute)

    def mono_at(self, sr: int = 22050):
        """Resampled mono signal (for tempo, chroma, pitch)."""
        import librosa

        def compute():
            if sr == self.sr:
                return self.mono
            return librosa.resample(self.mono, orig_sr=self.sr, target_sr=sr, res_type="soxr_hq")

        return self._memo(("mono", sr), compute)


def _pow2(x: float) -> int:
    return int(2 ** int(round(math.log2(max(16.0, x)))))


def _odd(x: float) -> int:
    n = max(3, int(round(x)))
    return n if n % 2 else n + 1


def audio_offset(meta: dict) -> float:
    """Offset (s) between the start of the audio track and the start of the video track in the source."""
    a = (meta.get("audio") or {}).get("start_time") or 0.0
    v = (meta.get("video") or {}).get("start_time") or 0.0
    try:
        return float(a) - float(v)
    except (TypeError, ValueError):
        return 0.0


def open_track(wd, path: Path | None = None, label: str = "mix") -> Track:
    """Opens the audio track of the working folder (or another wav), with a clear message if there is none."""
    meta = wd.meta
    if path is None:
        if not meta.get("audio"):
            die("this video has no audio track (meta.json: audio = null): there is no sound to analyze.")
        path = wd.audio_path
        if path is None:
            die("meta.json references no wav file: rerun `capy ingest`.")
    return Track(path, fps=wd.fps, n_frames=wd.n_frames, offset=audio_offset(meta), label=label)


# --------------------------------------------------------------------------
# Loudness (EBU R128, via ffmpeg)
# --------------------------------------------------------------------------

_NUM = r"(-?(?:\d+(?:\.\d+)?|inf)|nan)"
_RE_FRAME = re.compile(r"t:\s*([\d.]+)\s+TARGET:.*?M:\s*" + _NUM + r"\s+S:\s*" + _NUM + r"\s+I:\s*" + _NUM)


def _num(s: str | None) -> float | None:
    if s is None:
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    if not math.isfinite(v) or v <= -119.0:
        return None  # ffmpeg writes −120.7 when the measurement window is not yet full or is silent
    return v


def loudness(path: Path) -> dict:
    """EBU R128 measurement: integrated level, range (LRA), true peak, momentary (400 ms) and short-term (3 s) curves."""
    need("ffmpeg")
    proc = run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "info", "-i", str(path), "-map", "0:a:0",
                "-af", "ebur128=peak=true:framelog=info", "-f", "null", "-"])
    text = proc.stderr or ""
    t, m, s = [], [], []
    for mt in _RE_FRAME.finditer(text):
        t.append(float(mt.group(1)))
        m.append(_num(mt.group(2)))
        s.append(_num(mt.group(3)))
    summary = text[text.rfind("Summary:"):] if "Summary:" in text else ""

    def grab(pattern):
        mm = re.search(pattern, summary)
        return _num(mm.group(1)) if mm else None

    integrated = grab(r"I:\s+" + _NUM + r" LUFS")
    if integrated is not None and integrated <= -69.9:
        integrated = None  # −70 LUFS = measurement floor (silence)
    out = {
        "integrated_lufs": integrated,
        "lra_lu": grab(r"LRA:\s+" + _NUM + r" LU"),
        "lra_low_lufs": grab(r"LRA low:\s+" + _NUM + r" LUFS"),
        "lra_high_lufs": grab(r"LRA high:\s+" + _NUM + r" LUFS"),
        "true_peak_dbtp": grab(r"Peak:\s+" + _NUM + r" dBFS"),
        "curve_step_s": 0.1,
        "curve_t": [round(x, 3) for x in t],
        "momentary_lufs": m,
        "short_term_lufs": s,
        "note": "momentary = 400 ms sliding window, short_term = 3 s; each value is timestamped at the END of its window "
                "(null while the window is not full or if it is silent).",
    }
    mv = [x for x in m if x is not None]
    if mv:
        out["momentary_max_lufs"] = max(mv)
        out["momentary_min_lufs"] = min(mv)
    sv = [x for x in s if x is not None]
    if sv:
        out["short_term_max_lufs"] = max(sv)
    return out


# --------------------------------------------------------------------------
# Frame-by-frame descriptors
# --------------------------------------------------------------------------


def onset_envelopes(tr: Track, kind: str = "a") -> dict:
    """Onset strength curves (positive spectral flux on compressed mel bands, max filter in frequency).

    Returns `all`, `low`, `mid`, `high` (one value per frame of the `kind` STFT), not normalized.
    The max filter ("SuperFlux") keeps a vibrato or a glissando from passing for an attack.
    """
    import librosa
    import numpy as np
    from scipy.ndimage import maximum_filter1d

    def compute():
        S = tr.stft(kind)
        n_fft = tr.nfft_a if kind == "a" else tr.nfft_t
        fmax = min(16000.0, tr.sr / 2)
        n_mels = 64 if kind == "a" else 40
        fb = librosa.filters.mel(sr=tr.sr, n_fft=n_fft, n_mels=n_mels, fmin=30.0, fmax=fmax)
        M = fb @ (S.astype(np.float32) ** 2)
        L = np.log1p(1000.0 * M)  # soft compression: neither linear (only loud sounds count) nor pure log
        # "a": ~11 ms lag (sensitive to slow attacks); "t": adjacent frames, the peak falls at the moment
        # the energy rises fastest, i.e. on the attack itself (timing without notable bias)
        lag = 1 if kind == "t" else max(1, int(round(0.011 * tr.rate(kind))))
        ref = maximum_filter1d(L, size=3, axis=0)
        D = np.maximum(L[:, lag:] - ref[:, :-lag], 0.0)
        D = np.pad(D, ((0, 0), (lag, 0)))
        centers = librosa.mel_frequencies(n_mels=n_mels, fmin=30.0, fmax=fmax)
        out = {"all": D.mean(axis=0)}
        for name, lo, hi in BANDS3:
            sel = (centers >= lo) & (centers < hi)
            out[name] = D[sel].mean(axis=0) if sel.any() else np.zeros(D.shape[1], dtype=np.float32)
        return out

    return tr._memo(("onset_env", kind), compute)


def frame_bins(tr: Track, kind: str = "a"):
    """Video frame number of each STFT frame (−1 = outside the video)."""
    import numpy as np

    t = tr.times(kind) + tr.offset
    idx = np.floor(t * tr.fps + 1e-6).astype(int)
    idx[(idx < 0) | (idx >= tr.n_frames)] = -1
    return idx


def _agg(values, idx, n, how: str = "mean", fill=float("nan")):
    """Aggregates `values` (one per STFT frame) by video frame (`idx`)."""
    import numpy as np

    out = np.full(n, fill, dtype=np.float64)
    ok = idx >= 0
    if not ok.any():
        return out
    v, i = np.asarray(values, dtype=np.float64)[ok], idx[ok]
    if how == "mean":
        s = np.bincount(i, weights=v, minlength=n)
        c = np.bincount(i, minlength=n)
        nz = c > 0
        out[nz] = s[nz] / c[nz]
    elif how == "max":
        tmp = np.full(n, -np.inf)
        np.maximum.at(tmp, i, v)
        out = np.where(np.isfinite(tmp), tmp, fill)
    return out


def per_frame(tr: Track) -> dict:
    """One value per video frame: level, attacks, brightness, flux, low / mid / high energy.

    This is the table used to sync sound to picture (correlation with motion, cuts…).
    """
    import numpy as np

    n = tr.n_frames
    S = tr.stft("a")
    P = S.astype(np.float64) ** 2
    f = tr.freqs("a")
    idx = frame_bins(tr, "a")
    scale = 2.0 / (np.hanning(tr.nfft_a).sum() ** 2)  # power of a full-scale sine → 0.5 (−3 dBFS RMS)

    # RMS and peak level, computed on the exact samples of each frame
    bounds = np.round((np.arange(n + 1) / tr.fps - tr.offset) * tr.sr).astype(int)
    rms_db = np.full(n, -120.0)
    peak_db = np.full(n, -120.0)
    side_ratio = np.full(n, np.nan)
    mono = tr.mono
    absmax = np.abs(tr.y).max(axis=1)
    for i in range(n):
        a, b = max(0, bounds[i]), min(tr.n, bounds[i + 1])
        if b - a < 8:
            continue
        seg = mono[a:b]
        rms_db[i] = float(pdb(np.mean(seg.astype(np.float64) ** 2)))
        peak_db[i] = float(adb(absmax[a:b].max()))
    covered = int(np.sum(bounds[1:] <= tr.n))

    tot = P.sum(axis=0)
    centroid = (P * f[:, None]).sum(axis=0) / np.maximum(tot, EPS)
    # energy-weighted centroid within each frame
    cen = _agg(centroid * tot, idx, n) / np.maximum(_agg(tot, idx, n), EPS)
    env = onset_envelopes(tr, "a")
    peak_env = float(np.percentile(env["all"], 99.9)) if env["all"].size else 0.0
    norm = peak_env if peak_env > 0 else 1.0
    onset = np.clip(_agg(env["all"], idx, n, "max", fill=0.0) / norm, 0.0, 1.0)
    # spectral flux: mean change of the (log) spectrum from one STFT frame to the next, positive and negative
    L = np.log1p(1000.0 * P * scale)
    flux_t = np.concatenate([[0.0], np.abs(np.diff(L, axis=1)).mean(axis=0)])
    flux = _agg(flux_t, idx, n, fill=0.0)
    gm = np.exp(np.mean(np.log(P[(f >= 200) & (f < 12000)] + 1e-10), axis=0))
    am = np.mean(P[(f >= 200) & (f < 12000)] + 1e-10, axis=0)
    flat = _agg(gm / am, idx, n)

    out = {
        "note": "one value per video frame (index = frame number, 0 = first). Levels in dBFS (RMS). "
                "onset_strength is normalized 0-1 (1 = strongest attack of the track). A frame without sound (audio "
                "track shorter than the video) is −120 dB with 0 attack; only centroid_hz is null there.",
        "fps": tr.fps,
        "n_frames": n,
        "frames_with_audio": covered,
        "rms_db": np.round(rms_db, 2),
        "peak_db": np.round(peak_db, 2),
        "onset_strength": np.round(onset, 4),
        "centroid_hz": np.round(np.where(np.isfinite(cen), cen, np.nan), 0),
        "flux": np.round(flux, 4),
        "flatness": np.round(flat, 4),
    }
    for name, lo, hi in BANDS3:
        sel = (f >= lo) & (f < hi)
        band = _agg(P[sel].sum(axis=0) * scale, idx, n)
        out[name] = np.round(pdb(np.where(np.isfinite(band), band, 0.0)), 2)
    out["bands_hz"] = {name: [lo, hi] for name, lo, hi in BANDS3}
    # silent frames past the end of the track
    if covered < n:
        arr = np.asarray(out["centroid_hz"], dtype=np.float64)
        arr[covered:] = np.nan  # brightness undefined without sound; levels stay at the floor (−120 dB), never null
        out["centroid_hz"] = arr
    return out


# --------------------------------------------------------------------------
# Average spectrum, dynamics, stereo
# --------------------------------------------------------------------------


def spectral_summary(tr: Track) -> dict:
    """Energy distribution by band, brightness, dynamics, stereo image."""
    import numpy as np
    from scipy import signal as sg

    out: dict = {}
    nper = min(tr.n, 8192)
    f, psd = sg.welch(tr.mono.astype(np.float64), fs=tr.sr, nperseg=nper, noverlap=nper // 2, scaling="spectrum")
    total = float(psd[(f >= 20)].sum())
    bands = {}
    for name, lo, hi in BANDS6:
        sel = (f >= lo) & (f < hi)
        e = float(psd[sel].sum())
        bands[name] = {"hz": [lo, hi], "share": round(e / total, 4) if total > 0 else 0.0,
                       "db_rel": round(float(pdb(e / total)), 1) if total > 0 else None}
    out["bands"] = bands
    if total > 0:
        ok = f >= 20
        out["centroid_hz"] = round(float((psd[ok] * f[ok]).sum() / psd[ok].sum()), 0)
        c = np.cumsum(psd[ok]) / psd[ok].sum()
        out["rolloff85_hz"] = round(float(f[ok][np.searchsorted(c, 0.85)]), 0)
        out["rolloff95_hz"] = round(float(f[ok][np.searchsorted(c, 0.95)]), 0)
        # upper cutoff frequency: above it, the average spectrum collapses (signature of a lossy codec)
        db_curve = pdb(sg.medfilt(psd, 9))
        ref = float(np.median(db_curve[(f > 2000) & (f < 8000)])) if np.any((f > 2000) & (f < 8000)) else -120.0
        above = np.where((f > 4000) & (db_curve > max(ref - 45.0, -110.0)))[0]
        if above.size:
            cut = float(f[above[-1]])
            out["upper_cutoff_hz"] = round(cut, 0)
            if cut < 0.92 * tr.sr / 2:
                out["upper_cutoff_note"] = (f"nothing left above ~{cut / 1000:.1f} kHz: filtering by the source's lossy "
                                            "codec, not a mixing choice")
        # average spectrum per third octave (dB relative to the total): useful to EQ a resynthesis
        cf = 1000.0 * 2.0 ** (np.arange(-17, 13) / 3.0)
        third = []
        for c0 in cf:
            lo, hi = c0 / 2 ** (1 / 6), c0 * 2 ** (1 / 6)
            if lo < 20 or lo >= tr.sr / 2:
                continue
            sel = (f >= lo) & (f < hi)
            if sel.any():
                third.append([round(float(c0), 1), round(float(pdb(psd[sel].sum() / total)), 1)])
        out["third_octave_db_rel"] = third
    else:
        out["centroid_hz"] = None

    # dynamics: RMS levels over 50 ms
    win = max(8, int(0.05 * tr.sr))
    nwin = tr.n // win
    if nwin >= 4:
        seg = tr.mono[: nwin * win].astype(np.float64).reshape(nwin, win)
        lv = pdb((seg ** 2).mean(axis=1))
        active = lv[lv > -70]
        peak = float(np.abs(tr.y).max())
        rms = float(np.sqrt(np.mean(tr.mono.astype(np.float64) ** 2)))
        dyn = {
            "sample_peak_dbfs": round(float(adb(peak)), 2),
            "rms_dbfs": round(float(adb(rms)), 2),
            "crest_factor_db": round(float(adb(peak) - adb(rms)), 1) if rms > 0 else None,
            "clipped_samples": int(np.sum(np.abs(tr.y) >= 0.999)),
        }
        if active.size >= 4:
            p5, p50, p95 = np.percentile(active, [5, 50, 95])
            dyn.update({"level_p5_db": round(float(p5), 1), "level_p50_db": round(float(p50), 1),
                        "level_p95_db": round(float(p95), 1), "range_p95_p5_db": round(float(p95 - p5), 1)})
        out["dynamics"] = dyn

    # stereo
    if tr.channels >= 2:
        left, right = tr.y[:, 0].astype(np.float64), tr.y[:, 1].astype(np.float64)
        el, er = float((left ** 2).mean()), float((right ** 2).mean())
        mid, side = (left + right) / 2, (left - right) / 2
        em, es = float((mid ** 2).mean()), float((side ** 2).mean())
        st: dict = {}
        if el > 1e-10 and er > 1e-10:
            corr = float(np.mean(left * right) / math.sqrt(el * er))
            st["correlation"] = round(corr, 3)
            st["balance_db"] = round(float(pdb(er) - pdb(el)), 2)
            st["side_to_mid_db"] = round(float(pdb(es / max(em, EPS))), 1) if es > 0 else None
            st["width"] = round(es / max(em + es, EPS), 3)
            # per-band correlation: the low end is usually mono, the width comes from the mids / highs
            SL, SR = tr.stft("a", "left").astype(np.float64), tr.stft("a", "right").astype(np.float64)
            SM, SS = tr.stft("a", "mono").astype(np.float64), tr.stft("a", "side").astype(np.float64)
            fa = tr.freqs("a")
            per = {}
            for name, lo, hi in BANDS6:
                sel = (fa >= lo) & (fa < hi)
                m_e, s_e = float((SM[sel] ** 2).sum()), float((SS[sel] ** 2).sum())
                l_e, r_e = float((SL[sel] ** 2).sum()), float((SR[sel] ** 2).sum())
                if m_e + s_e > 0:
                    per[name] = {"width": round(s_e / (m_e + s_e), 3),
                                 "balance_db": round(float(pdb(r_e) - pdb(l_e)), 1) if l_e > 0 and r_e > 0 else None}
            st["per_band"] = per
            w = st["width"]
            st["verdict"] = ("mono (left = right)" if w < 0.005 else "near mono" if w < 0.03 else
                             "narrow stereo" if w < 0.10 else "medium stereo" if w < 0.25 else "wide stereo")
            st["note"] = ("width = share of the energy in the \"side\" channel (L−R): 0 = mono, 0.5 = decorrelated channels. "
                          "balance_db > 0 = louder on the right.")
        else:
            st["verdict"] = "one channel silent" if (el > 1e-10) != (er > 1e-10) else "silence"
        out["stereo"] = st
    return out


# --------------------------------------------------------------------------
# Silences and fades
# --------------------------------------------------------------------------


def level_curve(tr: Track, win_s: float = 0.02, hop_s: float = 0.005):
    """RMS level (dBFS) over a short sliding window. Returns (center time, dB)."""
    import numpy as np
    from scipy.ndimage import uniform_filter1d

    def compute():
        p = tr.mono.astype(np.float64) ** 2
        win = max(4, int(win_s * tr.sr))
        hop = max(1, int(hop_s * tr.sr))
        sm = uniform_filter1d(p, size=win, mode="constant")
        idx = np.arange(0, tr.n, hop)
        return idx / tr.sr, pdb(sm[idx])

    return tr._memo(("level", win_s, hop_s), compute)


def silences(tr: Track, integrated_lufs: float | None, min_s: float = 0.1) -> list[dict]:
    """Silent ranges: level below −60 dBFS, or more than 40 dB below the overall level (capped at −45 dBFS).

    A constant background noise, even a faint one, is not a silence. Two ranges separated by less than 80 ms
    (an isolated click, a fluctuation) count as one.
    """
    import numpy as np

    t, lv = level_curve(tr)
    ref = integrated_lufs if integrated_lufs is not None else float(np.percentile(lv, 90))
    thr = max(-60.0, min(-45.0, ref - 40.0))
    quiet = lv < thr
    # fills gaps shorter than 80 ms between two quiet ranges
    gap = max(1, int(round(0.08 / max(float(t[1] - t[0]), 1e-6)))) if t.size > 1 else 1
    idx = np.flatnonzero(quiet)
    for a, b in zip(idx[:-1], idx[1:]):
        if 1 < b - a <= gap:
            quiet[a:b] = True
    out = []
    i, n = 0, len(lv)
    while i < n:
        if quiet[i]:
            j = i
            while j + 1 < n and quiet[j + 1]:
                j += 1
            t0, t1 = float(t[i]), float(min(tr.duration, t[j] + (t[1] - t[0])))
            if t1 - t0 >= min_s:
                out.append({"t0": t0, "t1": t1, "duration": t1 - t0, "level_db": float(np.max(lv[i:j + 1])),
                            "digital": bool(np.max(lv[i:j + 1]) < -90.0), "threshold_db": thr})
            i = j + 1
        else:
            i += 1
    return out


def fades(tr: Track) -> dict:
    """Fade-in / fade-out: how long the level rises (or falls) toward the cruising level."""
    import numpy as np
    from scipy.ndimage import uniform_filter1d

    t, lv = level_curve(tr, win_s=0.05, hop_s=0.01)
    if lv.size < 20 or float(lv.max()) < -70:
        return {}
    sm = uniform_filter1d(lv, size=11)
    cruise = float(np.percentile(sm[sm > -70], 60)) if np.any(sm > -70) else -70.0
    out = {}
    # fade-out: last time within 4 dB of the cruising level, then the descent
    near = np.where(sm >= cruise - 4.0)[0]
    if near.size:
        last = int(near[-1])
        tail = sm[last:]
        end_level = float(sm[-1])
        dur = float(t[-1] - t[last])
        if dur >= 0.25 and end_level < cruise - 15.0:
            slope = float(np.polyfit(t[last:] - t[last], tail, 1)[0]) if tail.size > 3 else 0.0
            mono_ratio = float(np.mean(np.diff(tail) <= 0.3)) if tail.size > 2 else 0.0
            out["fade_out"] = {"t0": float(t[last]), "t1": float(tr.duration), "duration": float(tr.duration - t[last]),
                               "drop_db": round(cruise - end_level, 1), "slope_db_per_s": round(slope, 1),
                               "shape": "steady" if mono_ratio > 0.85 else "irregular (reverb tail or natural decay)"}
        first = int(near[0])
        if float(t[first]) >= 0.25 and float(sm[0]) < cruise - 15.0:
            out["fade_in"] = {"t0": 0.0, "t1": float(t[first]), "duration": float(t[first]),
                              "rise_db": round(cruise - float(sm[0]), 1)}
    return out


# --------------------------------------------------------------------------
# Spectrum of an excerpt: bands and spectral lines
# --------------------------------------------------------------------------


def spectral_peaks(seg, sr: int, fmin: float = 30.0, fmax: float | None = None, n_peaks: int = 10,
                   prominence_db: float = 9.0) -> dict:
    """Average spectrum of an excerpt: energy share per band, centroid, prominent spectral lines (with their note).

    The level of a line is in dBFS (full-scale sine = 0 dB).
    """
    import numpy as np
    from scipy import signal as sg

    out: dict = {"bands": {}, "centroid_hz": None, "peaks": []}
    seg = np.asarray(seg, dtype=np.float64)
    if seg.size < 256 or float(np.max(np.abs(seg))) < 1e-5:
        return out
    nper = int(min(2 ** 14, 2 ** int(math.floor(math.log2(seg.size)))))
    f, psd = sg.welch(seg, fs=sr, window="hann", nperseg=nper, noverlap=nper // 2, scaling="spectrum")
    ok = f >= 20
    total = float(psd[ok].sum())
    if total <= 0:
        return out
    for name, lo, hi in BANDS6:
        out["bands"][name] = float(psd[(f >= lo) & (f < hi)].sum() / total)
    out["centroid_hz"] = float((psd[ok] * f[ok]).sum() / total)
    level = 10.0 * np.log10(2.0 * psd + 1e-20)
    fmax = float(min(fmax or sr / 2, sr / 2))
    masked = np.where((f >= fmin) & (f <= fmax), level, -300.0)
    idx, props = sg.find_peaks(masked, prominence=prominence_db)
    if idx.size:
        order = idx[np.argsort(-level[idx])][:n_peaks]
        for k in order:
            if 0 < k < len(f) - 1:
                a, b, c = level[k - 1], level[k], level[k + 1]
                den = a - 2 * b + c
                shift = 0.5 * (a - c) / den if abs(den) > 1e-9 else 0.0
            else:
                shift = 0.0
            hz = float((k + shift) * (f[1] - f[0]))
            n = note_of(hz) or {}
            out["peaks"].append({"hz": round(hz, 1), "note": n.get("note"), "cents": n.get("cents", 0),
                                 "db": round(float(level[k]), 1)})
    return out
