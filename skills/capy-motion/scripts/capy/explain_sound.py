"""The soundtrack of an explained film, built from the cues the film itself declares: {t, sound, gain, pitch, pan, d, echo}, and from its music.

Most sounds are real recordings (assets/sounds, all CC0, origins in sounds.json); the formulas below are for what must be in tune, and for what no
recording does better."""
from __future__ import annotations

import json
import subprocess
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np

SR = 48000
REAL = Path(__file__).resolve().parents[2] / "assets" / "sounds"
rng = np.random.default_rng(7)


def _t(d):
    return np.arange(int(SR * d)) / SR


def _band(x, lo, hi):
    F, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(F / (1 + (lo / np.maximum(f, 1)) ** 6) / (1 + (f / hi) ** 6), len(x))


def _noise(d, lo, hi):
    return _band(rng.normal(size=int(SR * d)), lo, hi)


def _kick(d=.45, f0=190, f1=47, k=9):
    t = _t(d)
    return np.sin(2 * np.pi * (f1 * t + (f0 - f1) / 32 * (1 - np.exp(-32 * t)))) * np.exp(-t * k) + .25 * _noise(d, 1500, 7000) * np.exp(-t * 220)


def _metal(f, d=.4, k=14):
    t = _t(d)
    return sum(a * np.sin(2 * np.pi * f * r * t + r) * np.exp(-t * k * (.6 + r * .5)) for r, a in ((1, 1), (2.76, .7), (5.4, .45), (8.93, .3), (13.3, .15)) if f * r < 18000) * .4 + _noise(d, 2500, 12000) * np.exp(-t * 260) * .6


def _clap(d=.22):
    t = _t(d)
    return _noise(d, 900, 6500) * (np.exp(-t * 26) + .7 * np.exp(-np.abs(t - .011) * 500) + .7 * np.exp(-np.abs(t - .022) * 500)) * .8


def _sweep(d, up):
    n, e = int(SR * d), np.linspace(0, 1, int(SR * d))
    x, out = rng.normal(size=n), np.zeros(n)
    for b in range(14):
        f = 250 * 2 ** (b / 14 * 5)
        out += _band(x, f * .8, f * 1.3) * np.exp(-((e if up else 1 - e) * 14 - b) ** 2 / 3)
    return out * (e if up else 1 - e) ** 2 * 1.6


def _boom(d=1.3):
    t = _t(d)
    return np.sin(2 * np.pi * (38 * t + 5 * (1 - np.exp(-t * 14)))) * np.exp(-t * 3.2) + _noise(d, 60, 900) * np.exp(-t * 16) * .7


def _pluck(f, d=.6):
    t = _t(d)
    return np.sin(2 * np.pi * f * t + 1.6 * np.exp(-t * 12) * np.sin(4 * np.pi * f * t)) * np.exp(-t * 8) * .5


def _boing(f, d=.5):
    t = _t(d)
    return np.sin(2 * np.pi * np.cumsum(f * (1 + .5 * np.exp(-t * 9) + .13 * np.sin(2 * np.pi * 21 * t) * np.exp(-t * 4))) / SR) * np.exp(-t * 8.5) * .5


def _pop(f):
    t = _t(.16)
    return np.sin(2 * np.pi * np.cumsum(f * (1 + 2.2 * t / .16)) / SR) * np.exp(-t * 26) * .9


def _shatter(p):
    out = np.zeros(int(SR * .9))
    for i in range(26):
        x, at = _metal(p * rng.uniform(1500, 4200), .25, 22), int(SR * rng.uniform(0, .35) ** 1.6)
        out[at:at + len(x)] += x * rng.uniform(.15, .5)
    return out


def _long(d, lo, hi, wob):
    e = _t(d)
    return _noise(d, lo, hi) * (.4 + .6 * np.abs(np.sin(2 * np.pi * wob * e))) * np.minimum(1, e * 6) * np.minimum(1, (d - e) * 8)


# name → (sound of a cue, its pitch p and its length d)
def _rub(d, lo, hi, grain, seed_wob=.35):
    """Something dragged on paper for d seconds: a band of noise whose strength follows the hand and the grain of the sheet."""
    d = max(d, .03)
    e = _t(d)
    n = len(e)
    if not n:
        return np.zeros(1)
    # noise is filtered on a longer piece: a stroke of 40 ms is too short to filter well
    x = _noise(max(d, .25), lo, hi)[:n]
    g = np.interp(e, np.arange(0, d + 2 / grain, 1 / grain), rng.uniform(1 - seed_wob * 2, 1, len(np.arange(0, d + 2 / grain, 1 / grain))))
    return x * g * np.minimum(1, e * 140) * np.minimum(1, (d - e) * 70)


def _kalimba(f, d=1.4):
    t = _t(d)
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 4.2) + .28 * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t * 8) + .12 * np.sin(2 * np.pi * f * 5.43 * t) * np.exp(-t * 26)) * np.minimum(1, t * 900) * .5


def _splash(d, p):
    e = _t(d)
    out = _noise(d, 350 * p, 4200 * p) * (np.minimum(1, e * 90) * np.exp(-e * 6.5)) * .9 + np.sin(2 * np.pi * np.cumsum(70 * p + 120 * p * np.exp(-e * 18)) / SR) * np.exp(-e * 9) * .6
    for _ in range(9):  # the drops that fall back
        x, at = _pop(rng.uniform(500, 1300) * p), int(SR * rng.uniform(.12, max(.13, d * .7)))
        m = min(len(x), len(out) - at)
        out[at:at + m] += x[:m] * rng.uniform(.04, .16)
    return out


SOUNDS = {
    "scratch": lambda p, d: _rub(d or .2, 2300 * p, 7200 * p, 38) * .5, "pencil": lambda p, d: _rub(d or .2, 1300 * p, 4600 * p, 60, .45) * .5,
    "marker": lambda p, d: _rub(d or .4, 700 * p, 2600 * p, 22, .2) * .55, "brush": lambda p, d: _rub(d or .6, 400 * p, 1700 * p, 7, .3) * .4,
    "page": lambda p, d: _sweep(d or .6, True) * .35 + _rub(d or .6, 900 * p, 5200 * p, 26, .5) * .5,
    "tap": lambda p, d: _mix(_metal(900 * p, .06, 70) * .25, _kick(.09, 240 * p, 120 * p, 40) * .5), "splash": lambda p, d: _splash(d or .9, p), "kalimba": lambda p, d: _kalimba(261.63 * p, d or 1.4),
    "hit": lambda p, d: _mix(_kick(), _metal(640 * p) * .9, _clap() * .4),
    "thud": lambda p, d: _kick(.4, 170 * p, 46 * p) * 1.1,
    "boom": lambda p, d: _boom(d or 1.3),
    "clack": lambda p, d: _mix(_boom(1.5) * 1.1, _metal(170 * p, .9, 5), _metal(760 * p) * .7, _clap() * .7),
    "metal": lambda p, d: _metal(420 * p, d or .5, 9), "click": lambda p, d: _metal(1300 * p, .12, 32), "tick": lambda p, d: _metal(2100 * p, .06, 60) * .6,
    "snap": lambda p, d: _clap(), "pop": lambda p, d: _pop(330 * p), "boing": lambda p, d: _boing(240 * p), "note": lambda p, d: _pluck(523.25 * p, d or .6),
    "ding": lambda p, d: _mix(_pluck(1046.5 * p, 1.2), _pluck(1568 * p, 1.2) * .6), "shatter": lambda p, d: _shatter(p),
    "whoosh": lambda p, d: _sweep(d or .5, True), "fall": lambda p, d: _sweep(d or .5, False),
    "riser": lambda p, d: _sweep(d or 1.5, True) * .8 + np.sin(2 * np.pi * np.cumsum(110 * p * 2 ** (np.linspace(0, 2, int(SR * (d or 1.5))))) / SR) * np.linspace(0, .22, int(SR * (d or 1.5))) ** 1.2,
    "scrape": lambda p, d: _long(d or 1, 1800 * p, 5200 * p, 9) * .12, "rumble": lambda p, d: _long(d or 2, 25, 140 * p, 5) * 1.6, "wind": lambda p, d: _long(d or 2, 300 * p, 1500 * p, .4) * .3, "bubble": lambda p, d: _pop(180 * p) * .8,
}
SOUNDS["chalk"] = SOUNDS["pencil"]
RECORDED = json.loads((REAL / "sounds.json").read_text())  # name → its takes, used in turn so that a repeated sound is never twice the same
LASTING = {"pencil", "marker", "chalk", "wind", "scrape"}  # a piece of the recording, as long as the gesture
ALIAS = {"scratch": "pencil", "fall": "whoosh"}
WEIGHT = {"hit": (.5, 52), "thud": (.18, 48), "clack": (.5, 46), "boom": (.8, 40)}  # what a small recorded blow lacks to be felt: how strong, how low


@lru_cache(None)
def _take(file: str) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(REAL / file), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).astype(float)


def _speed(x, k):
    """Played k times faster, and higher by as much."""
    return x if abs(k - 1) < 1e-3 else np.interp(np.arange(0, len(x) - 1, k), np.arange(len(x)), x)


def _real(name: str, p: float, d: float | None, i: int) -> tuple[np.ndarray, float]:
    """The i-th use of a recorded sound, and the seconds it starts before its cue: its strongest moment falls on the cue, or at the end of what announces it."""
    takes = RECORDED[ALIAS.get(name, name)]
    q = takes[i % len(takes)]
    x, peak = _take(q["file"]) * q["gain"], q["peak"]
    if name == "scratch":  # the pen: lighter than the pencil, and there are hundreds of strokes
        x, p = x * .45, p * 1.35
    if ALIAS.get(name, name) == "whoosh":
        d = d or .5
        p *= float(np.clip(len(x) / SR / (d * 1.3), .55, 1.5))  # a long move is a slower, lower air
        x, peak = _speed(x, p), peak / p
        return (x[::-1], len(x) / SR - peak) if name == "fall" else (x, peak - d)
    x, peak = _speed(x, p), peak / p
    if name == "riser":
        d = min(d or 1.5, peak)
        x = x[int((peak - d) * SR):].copy()
        m = min(len(x), int(.25 * d * SR))
        x[:m] *= np.linspace(0, 1, m) ** 2
        return x, 0.
    if ALIAS.get(name, name) in LASTING:
        n = max(int(SR * (d or .3)), 480)
        f = min(int(SR * .12), n // 3, len(x) // 4)
        while len(x) < n + SR // 10:  # longer than the recording: it goes on, without a seam
            x = np.concatenate([x[:-f], x[-f:] * np.linspace(1, 0, f) + x[:f] * np.linspace(0, 1, f), x[f:]])
        starts = rng.integers(0, len(x) - n, 6)
        a = max(starts, key=lambda a: (x[a:a + n] ** 2).mean())  # a short stroke must not fall between two strokes
        level = np.sqrt((x ** 2).mean())
        x, f = x[a:a + n].copy(), max(48, min(int(SR * (.3 if name == "wind" else .012)), n // 3))
        x[:f] *= np.linspace(0, 1, f)
        x[-f:] *= np.linspace(1, 0, f)
        return x * min(1, level / max(np.sqrt((x ** 2).mean()), 1e-6)), 0.
    if name in WEIGHT:
        g, f = WEIGHT[name]
        t = _t(1.1 if name == "boom" else .4)
        low = g * np.sin(2 * np.pi * (f * p * t + 2 * (1 - np.exp(-30 * t)))) * np.exp(-t * (3.5 if name == "boom" else 10)) * np.minimum(1, t * 400)
        x = _mix(x, np.concatenate([np.zeros(int(peak * SR)), low]))
    return x, peak


def _cue(name: str, p: float, d: float | None, i: int) -> tuple[np.ndarray, float]:
    return _real(name, p, d, i) if ALIAS.get(name, name) in RECORDED else (SOUNDS[name](p, d), 0.)


GROOVES = {  # sixteenths of a bar: k kick, s snap, h hat, b bass
    "drive": ("k...k...k...k...", "....s.......s...", "h.h.h.h.h.h.h.h.", "b.b.b.b.b.b.b.b."),
    "break": ("k.....k...k.....", "....s.......s..s", "h.hhh.h.h.hhh.h.", "b..b..b...b.b..."),
    "funk": ("k..k......k.k...", "....s..s....s...", "hhhhhhhhhhhhhhhh", "b..b.b....b..b.b"),
    "heavy": ("k.......k.......", "........s.......", "....h.......h...", "b.......b...b..."),
    "light": ("k.......k.......", "....s.......s...", "..h...h...h...h.", "b.....b...b....."),
}


def _mix(*xs):
    out = np.zeros(max(map(len, xs)))
    for x in xs:
        out[:len(x)] += x
    return out


def _speech(n: int, lines: list[tuple[float, Path]]) -> tuple[np.ndarray, np.ndarray]:
    """The lines at their seconds, all as loud as one another, and the room the rest leaves them (1: none, lower under the voice)."""
    x, room = np.zeros(n), np.ones(n)
    for t, f in lines:
        with wave.open(str(f)) as w:
            v = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
        step = SR // 50
        e = np.sqrt((v[:len(v) // step * step].reshape(-1, step) ** 2).mean(1))
        v = v * .13 / max(np.sqrt((e[e > e.max() * .1] ** 2).mean()), 1e-4)
        i = int(round(t * SR))
        m = min(len(v), n - i)
        if m > 0:
            x[i:i + m] += v[:m]
            room[max(0, i - SR // 10):i + m + SR // 8] = .34
    k = SR // 8
    s = np.cumsum(np.concatenate([np.ones(k), room, np.ones(k)]))
    return x, ((s[k:] - s[:-k]) / k)[k // 2:k // 2 + n]


def build(seconds: float, cues: list[dict], music: dict | None, out: Path, speech: list[tuple[float, Path]] = ()) -> list[str]:
    n = int(SR * seconds)
    dry, wet, beat = (np.zeros((n, 2)) for _ in range(3))

    def put(bus, t, x, g=1., pan=0.):
        i = int(round(t * SR))
        if i < 0:
            x, i = x[-i:], 0
        x = x[:max(0, n - i)]
        for ch, side in ((0, 1 - pan), (1, 1 + pan)):
            bus[i:i + len(x), ch] += x * g * np.sqrt(max(side, 0) / 2) * 1.41

    unknown = sorted({q["sound"] for q in cues} - set(SOUNDS))
    duck, used = np.ones(n), {}
    for q in cues:
        if q["sound"] not in SOUNDS:
            continue
        i = used[q["sound"]] = used.get(q["sound"], -1) + 1
        (x, lead), g, pan = _cue(q["sound"], q.get("pitch", 1), q.get("d"), i), q.get("gain", 1), q.get("pan", 0)
        put(dry, q["t"] - lead, x, g, pan)
        put(wet, q["t"] - lead, x, g * q.get("echo", .55 if q["sound"] in ("clack", "note", "ding", "shatter") else .2), pan)
        if q["sound"] in ("hit", "boom", "clack", "thud") and g > .55:
            i, e = int(q["t"] * SR), _t(.35)
            m = min(len(e), n - i)
            if m > 0:
                duck[i:i + m] = np.minimum(duck[i:i + m], (.25 + .75 * e / .35)[:m])
    if music:
        step, (K, S, Hh, B) = 60 / music["bpm"] / 4, GROOVES.get(music["groove"], GROOVES["drive"])
        if music["groove"] not in GROOVES:
            unknown.append(f"groove {music['groove']}")
        line = music["line"]
        for a, b in music["ranges"]:
            for k in range(int(round(a / step)), int(round(b / step))):
                t, q = k * step, k % 16
                if K[q] == "k": put(beat, t, _kick(.3, 150, 50), .5)
                if S[q] == "s": put(beat, t, _clap(), .24)
                if Hh[q] == "h": put(beat, t, _noise(.07, 7500, 16000) * np.exp(-_t(.07) * (70 if k % 2 else 110)), .15, .3 if k % 4 else -.2)
                if B[q] == "b":
                    d = step * 1.7; e = _t(d); f = music["root"] * 2 ** (line[(k // 2) % len(line)] / 12)
                    put(beat, t, np.tanh(1.5 * sum(np.sin(2 * np.pi * f * h * e) / h * np.exp(-e * h * 1.6) for h in range(1, 9))) * np.minimum(1, e * 300) * np.minimum(1, (d - e) * 60) * .5, .42)
        beat *= music.get("gain", 1)
    ir = rng.normal(size=(int(SR * .9), 2)) * np.exp(-_t(.9) * 6)[:, None]
    m = n + len(ir)
    rev = np.stack([np.fft.irfft(np.fft.rfft(wet[:, i], m) * np.fft.rfft(ir[:, i], m), m)[:n] for i in (0, 1)], 1) * .035
    x = np.tanh((dry * .62 + rev + beat * duck[:, None] * .62) * 1.15)
    if speech:
        v, room = _speech(n, speech)
        x = x / max(np.abs(x).max(), 1e-6) * .6 * room[:, None] + v[:, None]
    x *= .89 / max(np.abs(x).max(), 1e-6)
    x[-int(.15 * SR):] *= np.linspace(1, 0, int(.15 * SR))[:, None]
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype("<i2").tobytes())
    return unknown
