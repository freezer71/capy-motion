"""The sound of a journey (`capy world sound`): each scene keeps its own wav, the sky gets a score that follows the camera.

A gust leaves with each move and brakes with it, a soft landing and a bell mark the stop, the chords open a little more at each view.
Everything is synthesized with assets/world/engine/soundkit.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve, resample_poly

from .common import die

CHORDS = [([40, 52, 55, 59, 66], [64, 67, 71, 76]), ([36, 48, 55, 59, 64], [67, 66, 71, 74]), ([41, 48, 57, 60, 67], [81, 76, 74, 69])]
# view: bell of the landing, chord, brightness, level; then the planets that ring while they go round (period, note, pan, level)
VIEWS = {
    "moon": (67, [43, 50, 55, 59, 66], 1500, .34, []),
    "inner": (71, [40, 47, 52, 59, 62, 67], 1600, .36, [(.92, 88, -.4, .05), (2.34, 83, .4, .06), (3.8, 79, .1, .08), (7.2, 74, -.2, .08)]),
    "giants": (64, [36, 43, 48, 55, 59, 66], 1500, .38, [(.97, 84, .4, .045), (2.95, 71, -.4, .09), (7.3, 64, .5, .09)]),
    "solar": (69, [33, 45, 52, 57, 62, 64], 1500, .38, [(.6, 91, .1, .03), (1.3, 81, -.3, .05), (2.6, 76, .4, .07), (9, 69, -.5, .08)]),
    "stars": (73, [54, 61, 69, 73, 76], 2600, .2, []),
    "inside": (65, [34, 46, 53, 57, 62, 65], 1900, .42, []),
    "nebula": (74, [26, 38, 45, 50, 57, 62, 66, 69], 2600, .62, []),
}


def _read(path: Path, sr: int) -> np.ndarray:
    try:
        rate, x = wavfile.read(path)
    except ValueError as e:
        die(f"{path}: not a wav that can be read ({e}); convert it with ffmpeg -i … -ar 48000 -c:a pcm_s16le")
    x = x.astype(float) / (np.iinfo(x.dtype).max if x.dtype.kind == "i" else 1.0)
    x = x if x.ndim > 1 else np.stack([x, x], 1)
    return x[:, :2] if rate == sr else resample_poly(x[:, :2], sr, rate, axis=0)


def mix(folder: Path, plan: dict, out: Path) -> dict:
    sys.path.insert(0, str(folder / "engine"))
    import soundkit as S

    S.rng = np.random.default_rng(7)
    sr, fps, total = S.SR, plan["fps"], plan["frames"] / plan["fps"]
    k = S.Kit(total)

    music = plan.get("music", True)

    def gust(t0, d, up, g, pan=0.0):  # wind that leaves at once and brakes for long, as the picture does; the pitch falls when one moves away
        n = int(d * 1.25 * sr); u = np.arange(n) / n
        e = (u / .17) ** 1.3 * np.exp(1.3 * (1 - u / .17)) * np.minimum(1, (1 - u) / .2)
        s, o, c = S.rng.standard_normal(n), np.zeros(n), (u if up else 1 - u) * 4
        for i, (a, b) in enumerate([(160, 420), (380, 900), (800, 1900), (1700, 4000), (3600, 8000)]):
            o += S.bp(s, a, b) * np.exp(-((c - i) / .9) ** 2) * (1.25 - .14 * i)
        k.put(o * e, max(0, t0 - .03), g, pan, .35)

    def land(t0, m, g=.5, b=.16):
        k.put(S.skin(44, .9, .02), t0, g, 0, .3)
        if not music:  # `music: false` in trip.js: only the wind of the moves and their landing
            return
        k.put(S.kal(m, 3.0), t0 + .02, b, .18, .9); k.put(S.kal(m + 7, 3.0), t0 + .09, b * .6, -.25, .9)

    def glass(m, d=2.6):
        t = S.tt(d); f = S.hz(m)
        return (np.sin(2*np.pi*f*t + 1.2*np.sin(2*np.pi*f*3.01*t)*np.exp(-t*7)) + .3*np.sin(2*np.pi*f*2.003*t)) * np.exp(-t*2.1) * S.env(len(t), .004, .3)

    def tune(t0, ms, gap, g, inst=S.kal):
        if not music:
            return
        for i, m in enumerate(ms):
            if m:
                k.put(inst(m, 2.4), t0 + i * gap, g * (1 if i % 4 == 0 else .75), (-1) ** i * .3, .7)

    pad = k.pad if music else (lambda *a, **b: None)
    sky = [p for p in plan["pieces"] if p["kind"] == "sky"]
    for n, p in enumerate(sky):
        o = p["at"]
        if p["id"] == "retreat":
            gust(o - .3, 2.4, False, .4); land(o + .75, 69); pad([38, 50, 57, 62, 64], 5.5, .34, o, 1500)
            for i, (a, d, hold, view) in enumerate(p["moves"]):
                bell, chord, cut, g, ring = VIEWS[view]; last = i == len(p["moves"]) - 1
                gust(o + a, d, False, .30 + .025 * i, (-1) ** i * .12); land(o + a + d * .42, bell, .5 + .05 * i, .17)
                pad(chord, d + hold - (.5 if last else -.5), g, o + a + .5, cut)
                for j, (per, m, pan, g2) in enumerate(ring if music else []):
                    x = a + 1.0 + .1 * j
                    while x < a + d + hold - .2:
                        k.put(glass(m), o + x, g2, pan, .8); x += per
                if view == "stars":
                    for j in range(9):
                        k.put(glass([85, 88, 93, 90, 97][j % 5], 3), o + a + 1.5 + j * .37 + .1 * np.sin(j * 5), .035, np.sin(j * 2.4) * .8, 1.0)
                if view == "nebula":
                    m = max(4, min(12, int((hold - 1) / .46)))
                    tune(o + a + 1.6, [62, 69, 74, 76, 78, 76, 74, 81, 78, 74, 69, 74][:m], .46, .2); tune(o + a + 1.83, [0, 0, 86, 0, 90, 0, 0, 93, 0, 86, 0, 88][:m], .46, .06, glass)
        elif n == 0:
            pad([38, 45, 50, 57, 64], 3.6, .34, o, 1500); pad([43, 50, 55, 59, 66], 2.6, .34, o + 2.6, 1700); tune(o + .4, [62, 69, 74, 76], .36, .2)
            gust(o + 1.75, 2.0, False, .30); land(o + 2.5, 74); gust(o + 3.0, 1.9, True, .42); land(o + 3.8, 78, .5, .16)
        else:
            c, ms = CHORDS[(n - 1) % 3]
            gust(o - .25, 1.9, False, .38, -.1); gust(o + .2, 2.0, True, .16, .35); pad(c, 3.5, .36, o - .3, 1700); tune(o + .6, ms, .18, .17); gust(o + 1.1, 1.9, True, .44, .1); land(o + 1.9, ms[-1], .5, .14)
    ir = S.rng.standard_normal(int(3.0 * sr)) * np.exp(-S.tt(3.0) * 2.1); a, b = S.lp(ir, 4600), S.lp(np.roll(ir, 6100), 4600); q = .16 / np.sqrt(np.mean(a ** 2) * len(a)) * 2.6
    m = S.hp(np.stack([k.L + fftconvolve(k.W, a)[:k.N] * q, k.R + fftconvolve(k.W, b)[:k.N] * q]), 28).T
    ref = np.zeros((1, 2)) if not sky else np.concatenate([m[int((p["at"] + .4) * sr): int((p["at"] + p["frames"] / fps - .4) * sr)] for p in sky])
    m *= 10 ** ((-17.5 if music else -27) / 20) / max(1e-9, np.sqrt(np.mean(ref ** 2)))
    silent = []
    for p in plan["pieces"]:
        if p["kind"] != "scene":
            continue
        if not p.get("sound"):
            silent.append(p["id"]); continue
        if not (folder / p["sound"]).exists():
            die(f'stop "{p["id"]}": no sound file {p["sound"]} (write scenes/{p["id"]}.py, which makes it, or take `sound` out of trip.js)')
        d = p["frames"] / fps; x = _read(folder / p["sound"], sr)[:int(d * sr)]; i = int(p["at"] * sr); x = x[:len(m) - i]
        m[i:i + len(x)] += x * np.interp(np.arange(len(x)) / sr, [0, .05, .6, d - .6, d], [0, .2, 1, 1, 0])[:, None]
    m *= np.interp(np.arange(len(m)) / sr, [0, .5, total - 1.8, total - .05], [0, 1, 1, 0])[:, None]
    m = np.tanh(m * 1.08); m *= min(1.0, .8 / max(1e-9, np.abs(m).max()))
    out.parent.mkdir(parents=True, exist_ok=True); wavfile.write(out, sr, (m * 32767).astype(np.int16))
    return {"silent": silent, "seconds": total}
