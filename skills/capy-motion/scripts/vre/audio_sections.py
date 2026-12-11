"""Splitting the soundtrack into sections (novelty = change of texture) and describing each one.

Each time unit (a musical beat if the grid is reliable, otherwise a quarter second) is described by its
level in six bands, and what comes before is compared with what follows: where "before" and "after" differ
clearly, novelty peaks; that is a section boundary (bass coming in or out, restart, fade).
"""
from __future__ import annotations

import math

from .audio_core import BANDS3, EPS, Track, pdb


def _units(tr: Track, tempo: dict):
    """Bounds of the analysis units: musical beats if the grid is stable, otherwise 0.25 s slices."""
    import numpy as np

    beats = np.asarray(tempo.get("beats") or [], dtype=float)
    if tempo.get("stable") and beats.size >= 12:
        P = float(np.median(np.diff(beats)))
        edges = np.concatenate([[0.0] if beats[0] > 0.02 else [], beats, [tr.duration]])
        edges = edges[np.concatenate([[True], np.diff(edges) > 0.25 * P])]
        return edges, "beat", P
    step = 0.25
    edges = np.arange(0.0, tr.duration + 1e-9, step)
    if edges[-1] < tr.duration - 0.05:
        edges = np.append(edges, tr.duration)
    return edges, "time", step


def find_sections(tr: Track, tempo: dict, bars: dict) -> dict:
    """Section boundaries + novelty curve.

    Each unit (a beat, or 0.25 s without a grid) is described by its level in dB in six bands. The novelty
    at a boundary is the distance between the median spectrum of the 4 units before and that of the 4 units after,
    expressed in "6 dB steps" (norm over the six bands): 1.0 = the equivalent of a 6 dB jump in one band.
    A boundary is kept when this distance peaks above 1.0. The median ignores isolated
    hits: we compare textures (presence of the bass, brightness), not the alternation of the percussion.
    """
    import numpy as np
    from scipy.signal import find_peaks

    from .audio_core import BANDS6

    edges, unit, step = _units(tr, tempo)
    n = len(edges) - 1
    out = {"bounds": [0.0, tr.duration], "unit": unit, "novelty_t": [], "novelty": [], "_edges": edges, "_feat": None}
    if n < 8:
        return out
    P = tr.stft("a").astype(np.float64) ** 2
    f = tr.freqs("a")
    rate = tr.rate("a")
    masks = [(f >= lo) & (f < hi) for _, lo, hi in BANDS6]
    feat = np.zeros((n, len(masks)))
    for i in range(n):
        a_, b_ = int(edges[i] * rate), max(int(edges[i] * rate) + 1, int(edges[i + 1] * rate))
        seg = P[:, a_:b_]
        for j, m in enumerate(masks):
            feat[i, j] = 10.0 * np.log10(float(seg[m].sum(axis=0).mean()) + 1e-12) if seg.shape[1] else -120.0
    # each band is floored 40 dB below its own maximum: a fade to silence is not worth ten boundaries
    feat = np.maximum(feat, feat.max(axis=0, keepdims=True) - 40.0) / 6.0
    L = 4
    nov = np.zeros(n + 1)
    for i in range(2, n - 1):
        before = np.median(feat[max(0, i - L): i], axis=0)
        after = np.median(feat[i: min(n, i + L)], axis=0)
        nov[i] = float(np.linalg.norm(after - before))
    peaks, _ = find_peaks(nov, distance=3, height=1.0, prominence=0.3)
    bounds = [0.0]
    downs = np.asarray(bars.get("downbeats") or [], dtype=float)
    min_len = max(1.2, 3 * step)
    for p_ in sorted(peaks, key=lambda k: -nov[k]):  # the sharpest boundaries first
        t = float(edges[p_])
        if unit == "beat" and downs.size:
            j = int(np.argmin(np.abs(downs - t)))
            reach = 2.05 if (bars.get("downbeat_confidence") or 0) >= 0.5 else 1.05
            if abs(downs[j] - t) <= reach * step:  # boundary close to the start of a bar: snap to it
                t = float(downs[j])
        if all(abs(t - x) >= min_len for x in bounds) and t >= min_len and tr.duration - t >= 0.8:
            bounds.append(t)
    bounds = sorted(bounds) + [tr.duration]
    out.update({"bounds": bounds, "novelty_t": [float(x) for x in edges], "novelty": [float(x) for x in nov],
                "_feat": feat})
    return out


def describe_sections(tr: Track, found: dict, tempo: dict, bars: dict, chords: dict, bass: dict, measured: list[dict],
                      events: list[dict], loud: dict, fade: dict) -> list[dict]:
    """Measurements per section: level, brightness, bands, density of attacks and events, bars, chord, bass."""
    import numpy as np

    bounds = found["bounds"]
    edges = found["_edges"]
    Z = found.get("_feat")
    P = tr.stft("a").astype(np.float64) ** 2
    f = tr.freqs("a")
    rate = tr.rate("a")
    scale = 2.0 / (np.hanning(tr.nfft_a).sum() ** 2)
    audible = f >= 20
    ct = np.asarray(loud.get("curve_t") or [], dtype=float)
    mom = np.array([np.nan if v is None else v for v in (loud.get("momentary_lufs") or [])], dtype=float)
    mid_t = 0.5 * (edges[:-1] + edges[1:]) if Z is not None else None
    sections, vecs = [], []
    whole = float(pdb(P[audible].sum(axis=0).mean() * scale))
    for i, (a, b) in enumerate(zip(bounds[:-1], bounds[1:])):
        ja, jb = int(a * rate), max(int(a * rate) + 1, int(b * rate))
        seg = P[:, ja:jb]
        tot = seg[audible].sum(axis=0)
        spec = seg.sum(axis=1)
        e = float(spec[audible].sum())
        lvl = float(pdb(tot.mean() * scale))
        s = {"index": i + 1, "t0": round(float(a), 3), "t1": round(float(b), 3), "frame0": tr.frame_of(a),
             "frame1": tr.frame_of(max(a, b - 1e-4)), "duration": round(float(b - a), 3), "level_db": round(lvl, 1),
             "level_vs_track_db": round(lvl - whole, 1),
             "centroid_hz": round(float((spec[audible] * f[audible]).sum() / max(e, EPS)), 0),
             "bands": {name: round(float(spec[(f >= lo) & (f < hi)].sum() / max(e, EPS)), 3) for name, lo, hi in BANDS3}}
        sel = (ct - 0.2 >= a) & (ct - 0.2 < b) & np.isfinite(mom) if ct.size else np.zeros(0, dtype=bool)
        if sel.size and sel.any():
            s["loudness_lufs"] = round(float(np.mean(mom[sel])), 1)
        ons = [m for m in measured if a <= m["t"] < b]
        s["onsets_per_s"] = round(len(ons) / max(b - a, 1e-6), 2)
        evs = [ev for ev in events if a <= ev["t"] < b and ev["kind"] != "silence"]
        s["events"] = len(evs)
        s["events_per_s"] = round(len(evs) / max(b - a, 1e-6), 2)
        s["event_ids"] = [ev["id"] for ev in evs]
        blist = [bb for bb in (bars.get("bars") or []) if a - 0.05 <= bb["t"] < b - 0.05]
        if blist:
            s["bars"] = [blist[0]["n"], blist[-1]["n"]]
            s["n_bars"] = len(blist)
        cb = [c for c in (chords.get("per_bar") or []) if c.get("t0") is not None and a - 0.05 <= c["t0"] < b - 0.05]
        if cb:
            tally: dict = {}
            for c in cb:
                tally[c["chord"]] = tally.get(c["chord"], 0.0) + 0.2 + (c.get("confidence") or 0.0)
            s["chord"] = max(tally, key=tally.get)
            seq = []
            for c in cb:
                if not seq or seq[-1] != c["chord"]:
                    seq.append(c["chord"])
            s["chords"] = seq
        bb_ = [x for x in (bass.get("per_bar") or []) if a - 0.05 <= x["t0"] < b - 0.05]
        if bb_:
            tally = {}
            for x in bb_:
                tally[x["note"]] = tally.get(x["note"], 0.0) + x.get("level", 0.5) * x.get("stability", 0.5)
            s["bass_note"] = max(tally, key=tally.get)
        if Z is not None and mid_t is not None:
            m_ = (mid_t >= a) & (mid_t < b)
            vecs.append(np.median(Z[m_], axis=0) if m_.any() else np.zeros(Z.shape[1]))
        sections.append(s)
    # labels: same letter for two sections whose median spectrum differs by less than 4.5 dB (norm over 6 bands)
    letters = []
    for i, s in enumerate(sections):
        label = None
        if vecs:
            for j in range(i):
                if float(np.linalg.norm(vecs[i] - vecs[j])) <= 0.75:
                    label = letters[j]
                    break
        if label is None:
            label = chr(65 + len(set(letters)))
        letters.append(label)
        s["label"] = label
    # readable summary
    dens = [s["onsets_per_s"] for s in sections] or [0.0]
    fo = (fade.get("fade_out") or {}).get("t0")
    for i, s in enumerate(sections):
        d = s["level_vs_track_db"]
        energy = "loud" if d >= 1.5 else "quiet" if d <= -4.0 else "medium"
        s["energy"] = energy
        bits = [f"{energy} level ({s['level_db']:.0f} dB)"]
        bits.append("low end dominant" if s["bands"]["low"] >= 0.8 else "little low end" if s["bands"]["low"] < 0.4 else "low end present")
        if s["onsets_per_s"] <= 0.5 * float(np.median(dens)) and s["onsets_per_s"] < 3:
            bits.append("few attacks")
        if s.get("n_bars"):
            bits.append(f"{s['n_bars']} bars")
        if fo is not None and s["t1"] > fo + 0.2 and i == len(sections) - 1:
            bits.append("fade-out")
        s["summary"] = " · ".join(bits)
    return sections
