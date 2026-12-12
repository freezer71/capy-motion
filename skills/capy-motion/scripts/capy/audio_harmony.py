"""Harmony: tuning, key, chords per beat and per bar, bass line.

Everything starts from a chromagram (energy per pitch class, C, C♯… B) computed on the
harmonic part of the signal. The key is the rotation of the Krumhansl,
Temperley and Sha'ath profiles that best correlates with the mean chroma; the chords are the
major / minor triads closest to the chroma of each beat, smoothed by
Viterbi. These are estimates: each result carries a confidence, and
music made mostly of bass and percussion gives unreliable chords.
"""
from __future__ import annotations

import math

from .audio_core import NOTE_NAMES, Track, midi_name, note_of

_PROFILES = {
    "krumhansl": ([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
                  [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]),
    "temperley": ([5.0, 2.0, 3.5, 2.0, 4.5, 4.0, 2.0, 4.5, 2.0, 3.5, 1.5, 4.0],
                  [5.0, 2.0, 3.5, 4.5, 2.0, 4.0, 2.0, 4.5, 3.5, 2.0, 1.5, 4.0]),
    "shaath": ([6.6, 2.0, 3.5, 2.3, 4.6, 4.0, 2.5, 5.2, 2.4, 3.7, 2.3, 3.4],
               [6.5, 2.7, 3.5, 5.4, 2.6, 3.5, 2.5, 5.2, 4.0, 2.7, 4.3, 3.2]),
}
MODE_LABELS = {"major": "major", "minor": "minor"}
_MAJOR_SCALE = [0, 2, 4, 5, 7, 9, 11]
_MINOR_SCALE = [0, 2, 3, 5, 7, 8, 10]
_ROMAN_MAJOR = {0: "I", 2: "ii", 4: "iii", 5: "IV", 7: "V", 9: "vi", 11: "vii°"}
_ROMAN_MINOR = {0: "i", 2: "ii°", 3: "III", 5: "iv", 7: "v", 8: "VI", 10: "VII"}
SR_H = 22050
HOP_H = 512


def chroma(tr: Track) -> dict:
    """Chromagram (12 × frames, 23 ms hop) of the harmonic part, tuning included."""
    import librosa
    import numpy as np

    def compute():
        y = tr.mono_at(SR_H)
        if y.size < 4096 or float(np.max(np.abs(y))) < 1e-4:
            return {"C": np.zeros((12, 0)), "tuning": 0.0, "energy": np.zeros(0), "harmonic_ratio": 0.0}
        D = librosa.stft(y, n_fft=2048, hop_length=HOP_H)
        H, Pc = librosa.decompose.hpss(D, margin=(3.0, 2.0))
        e_h, e_p, e_all = float((np.abs(H) ** 2).sum()), float((np.abs(Pc) ** 2).sum()), float((np.abs(D) ** 2).sum())
        yh = librosa.istft(H, hop_length=HOP_H, length=y.size)
        try:
            tuning = float(librosa.estimate_tuning(y=yh, sr=SR_H, bins_per_octave=12))
        except Exception:
            tuning = 0.0
        # from C3 (131 Hz) up: below it, kick drum glides and sub-bass distort the pitch
        # classes; the bass is tracked separately (`bass_line`)
        C = librosa.feature.chroma_cqt(y=yh, sr=SR_H, hop_length=HOP_H, tuning=tuning, bins_per_octave=36, n_octaves=5,
                                       fmin=librosa.note_to_hz("C3"), norm=None)
        energy = librosa.feature.rms(y=yh, frame_length=2048, hop_length=HOP_H)[0]
        m = min(C.shape[1], energy.size)
        return {"C": C[:, :m].astype(np.float64), "tuning": tuning, "energy": energy[:m].astype(np.float64),
                "harmonic_ratio": e_h / e_all if e_all > 0 else 0.0, "percussive_ratio": e_p / e_all if e_all > 0 else 0.0}

    return tr._memo("chroma", compute)


def estimate_key(tr: Track) -> dict:
    """Tonic and mode, with alternatives. `confidence` accounts for sharpness and for the lead over the runner-up."""
    import numpy as np

    ch = chroma(tr)
    C, e = ch["C"], ch["energy"]
    out: dict = {"tonic": None, "mode": None, "confidence": 0.0, "alternatives": [],
                 "tuning_cents": round(100 * ch["tuning"], 1), "a4_hz": round(440.0 * 2 ** (ch["tuning"] / 12), 2)}
    if C.shape[1] < 8 or float(C.sum()) <= 0:
        out["note"] = "no measurable harmonic content."
        return out
    w = e / (e.max() + 1e-12)
    prof = (C * w[None, :]).sum(axis=1)
    prof = prof / (prof.sum() + 1e-12)
    out["pitch_class_profile"] = {NOTE_NAMES[i]: round(float(prof[i]), 3) for i in range(12)}
    scores = {}
    per_set = {}
    for name, (maj, mi) in _PROFILES.items():
        for mode, p in (("major", maj), ("minor", mi)):
            p = np.asarray(p, dtype=float)
            for r in range(12):
                c = float(np.corrcoef(prof, np.roll(p, r))[0, 1])
                scores.setdefault((r, mode), []).append(c)
        best = max(((r, m) for r in range(12) for m in ("major", "minor")),
                   key=lambda k: scores[k][-1])
        per_set[name] = f"{NOTE_NAMES[best[0]]} {MODE_LABELS[best[1]]}"
    mean = {k: float(np.mean(v)) for k, v in scores.items()}
    ranked = sorted(mean.items(), key=lambda kv: -kv[1])
    (r0, m0), s0 = ranked[0]
    s1 = ranked[1][1]
    agree = sum(1 for v in per_set.values() if v == f"{NOTE_NAMES[r0]} {MODE_LABELS[m0]}") / len(per_set)
    conf = float(np.clip((s0 - 0.35) / 0.5, 0, 1) * (0.45 + 0.55 * np.clip((s0 - s1) / 0.15, 0, 1)) * (0.6 + 0.4 * agree))

    def relation(r, m):
        d = (r - r0) % 12
        if m0 == "major" and m == "minor" and d == 9:
            return "relative minor (same notes)"
        if m0 == "minor" and m == "major" and d == 3:
            return "relative major (same notes)"
        if d == 0 and m != m0:
            return "parallel key (same tonic, other mode)"
        if d == 7:
            return "dominant key"
        if d == 5:
            return "subdominant key"
        return ""

    scale = _MAJOR_SCALE if m0 == "major" else _MINOR_SCALE
    out.update({
        "tonic": NOTE_NAMES[r0], "mode": m0, "name": f"{NOTE_NAMES[r0]} {MODE_LABELS[m0]}",
        "confidence": round(conf, 3), "correlation": round(s0, 3),
        "scale_notes": [NOTE_NAMES[(r0 + s) % 12] for s in scale],
        "alternatives": [{"name": f"{NOTE_NAMES[r]} {MODE_LABELS[m]}", "correlation": round(s, 3), "relation": relation(r, m)}
                         for (r, m), s in ranked[1:5]],
        "by_profile": per_set,
        "harmonic_energy_ratio": round(ch["harmonic_ratio"], 3),
        "_root": r0, "_mode": m0,
    })
    in_scale = float(sum(prof[(r0 + s) % 12] for s in scale))
    out["in_scale_share"] = round(in_scale, 3)
    if conf < 0.35:
        out["note"] = ("uncertain key: weakly marked pitch profile (few held notes, or a piece built on bass "
                       "and percussion). Trust the dominant bass note first.")
    return out


def _chord_templates():
    import numpy as np

    names, T = [], []
    for r in range(12):
        for q, iv in (("", (0, 4, 7)), ("m", (0, 3, 7))):
            v = np.full(12, 0.0)
            for k, wgt in zip(iv, (1.0, 0.85, 0.9)):
                v[(r + k) % 12] = wgt
            names.append(f"{NOTE_NAMES[r]}{q}")
            T.append(v / np.linalg.norm(v))
    return names, np.array(T)


def roman(chord: str, key: dict) -> str | None:
    """Degree of a chord in the key (I, ii, V…; ♭ or ♯ for degrees outside the scale)."""
    r0, mode = key.get("_root"), key.get("_mode")
    if r0 is None or not chord or chord == "N":
        return None
    minor = chord.endswith("m") or "m7" in chord and "maj7" not in chord
    root = chord[:2] if len(chord) > 1 and chord[1] == "#" else chord[:1]
    if root not in NOTE_NAMES:
        return None
    d = (NOTE_NAMES.index(root) - r0) % 12
    table = _ROMAN_MAJOR if mode == "major" else _ROMAN_MINOR
    base = table.get(d)
    if base is None:
        lower = table.get((d + 1) % 12)
        base = ("♭" + lower) if lower else "?"
    core = base.rstrip("°")
    core = core.lower() if minor else core.upper()
    return core + ("°" if base.endswith("°") and minor else "")


def estimate_chords(tr: Track, tempo: dict, bars: dict, key: dict) -> dict:
    """Chord per beat (smoothed) then per bar. Without a reliable beat grid: one chord per half second."""
    import numpy as np

    ch = chroma(tr)
    C, e = ch["C"], ch["energy"]
    out: dict = {"per_beat": [], "per_bar": [], "progression": None}
    if C.shape[1] < 8:
        out["note"] = "no measurable harmonic content."
        return out
    rate = SR_H / HOP_H
    beats = np.asarray(tempo.get("beats") or [], dtype=float)
    synced = beats.size >= 4
    if synced:
        edges = np.concatenate([beats, [min(tr.duration, beats[-1] + float(np.median(np.diff(beats))))]])
    else:
        edges = np.arange(0.0, tr.duration + 0.5, 0.5)
        out["note"] = "no reliable beat grid: chords estimated in 0.5 s slices."
    names, T = _chord_templates()
    obs, seg_energy, seg_chroma = [], [], []
    for a, b in zip(edges[:-1], edges[1:]):
        i0, i1 = int(round(a * rate)), max(int(round(a * rate)) + 1, int(round(b * rate)))
        # skip the very start of the beat (percussion attack) when the slice is long enough
        skip = 1 if i1 - i0 >= 5 else 0
        seg = C[:, i0 + skip: i1]
        if seg.shape[1] == 0:
            seg = C[:, min(i0, C.shape[1] - 1): min(i0, C.shape[1] - 1) + 1]
        v = np.median(seg, axis=1)
        nv = np.linalg.norm(v)
        seg_chroma.append(v / nv if nv > 0 else v)
        obs.append(T @ (v / nv) if nv > 0 else np.zeros(len(names)))
        seg_energy.append(float(e[i0:i1].mean()) if i1 > i0 else 0.0)
    obs = np.array(obs)
    seg_energy = np.array(seg_energy)
    if obs.shape[0] == 0:
        return out
    # Viterbi: staying on the same chord is favored (a chord usually lasts several beats)
    n_states = len(names)
    stay = 0.82 if synced else 0.7
    log_trans = np.full((n_states, n_states), math.log((1 - stay) / (n_states - 1)))
    np.fill_diagonal(log_trans, math.log(stay))
    log_obs = 9.0 * obs  # sharpness: a 0.1 gap in similarity is worth a factor of ~2.5
    delta = log_obs[0].copy()
    back = np.zeros((obs.shape[0], n_states), dtype=int)
    for t in range(1, obs.shape[0]):
        m = delta[:, None] + log_trans
        back[t] = np.argmax(m, axis=0)
        delta = m[back[t], np.arange(n_states)] + log_obs[t]
    path = np.zeros(obs.shape[0], dtype=int)
    path[-1] = int(np.argmax(delta))
    for t in range(obs.shape[0] - 1, 0, -1):
        path[t - 1] = back[t, path[t]]
    e_ref = float(np.percentile(seg_energy, 90)) or 1.0
    per_beat = []
    for i, s in enumerate(path):
        sim = float(obs[i, s])
        margin = sim - float(np.sort(obs[i])[-6])  # lead over the 6th best template (the first 5 are neighbors)
        quiet = seg_energy[i] < 0.03 * e_ref
        conf = 0.0 if quiet else float(np.clip((sim - 0.55) / 0.35, 0, 1) * np.clip(margin / 0.18, 0.3, 1))
        name = "N" if quiet else names[s]
        # color: added seventh if the note is clearly present
        if not quiet:
            root = s // 2
            v = seg_chroma[i]
            triad = [(root + k) % 12 for k in ((0, 4, 7) if s % 2 == 0 else (0, 3, 7))]
            ref = float(np.mean([v[k] for k in triad]))
            if ref > 0:
                if v[(root + 10) % 12] > 0.75 * ref:
                    name += "7"
                elif s % 2 == 0 and v[(root + 11) % 12] > 0.75 * ref:
                    name += "maj7"
        per_beat.append({"t": round(float(edges[i]), 4), "frame": tr.frame_of(float(edges[i])), "chord": name,
                         "confidence": round(conf, 3), "roman": roman(name, key)})
    out["per_beat"] = per_beat

    # per bar: chord that takes up the most time (weighted by confidence)
    bar_list = bars.get("bars") or []
    per_bar = []
    if synced and bar_list:
        bt = np.array([b["t"] for b in per_beat])
        for b in bar_list:
            sel = [pb for pb, t in zip(per_beat, bt) if b["t"] - 1e-3 <= t < b["t_end"] - 1e-3]
            if not sel:
                continue
            tally: dict = {}
            for pb in sel:
                base = pb["chord"]
                tally[base] = tally.get(base, 0.0) + 0.25 + pb["confidence"]
            best = max(tally, key=tally.get)
            conf = float(np.mean([pb["confidence"] for pb in sel if pb["chord"] == best]))
            share = sum(1 for pb in sel if pb["chord"] == best) / len(sel)
            item = {"bar": b["n"], "t0": b["t"], "t1": b["t_end"], "frame": b["frame"], "chord": best,
                    "confidence": round(conf * (0.5 + 0.5 * share), 3), "roman": roman(best, key)}
            others = [pb["chord"] for pb in sel if pb["chord"] != best]
            if others:
                item["also"] = sorted(set(others))
            per_bar.append(item)
    else:
        # without bars: merge consecutive slices with the same chord
        for pb, a, b in zip(per_beat, edges[:-1], edges[1:]):
            if per_bar and per_bar[-1]["chord"] == pb["chord"]:
                per_bar[-1]["t1"] = round(float(b), 4)
                per_bar[-1]["_c"].append(pb["confidence"])
            else:
                per_bar.append({"bar": None, "t0": round(float(a), 4), "t1": round(float(b), 4), "frame": pb["frame"],
                                "chord": pb["chord"], "roman": pb["roman"], "_c": [pb["confidence"]]})
        for it in per_bar:
            it["confidence"] = round(float(np.mean(it.pop("_c"))), 3)
    out["per_bar"] = per_bar
    seq, last = [], None
    for it in per_bar:
        if it["chord"] != last:
            seq.append(it["chord"])
            last = it["chord"]
    out["progression"] = " → ".join(seq) if seq else None
    rom = []
    last = None
    for it in per_bar:
        if it["chord"] != last:
            rom.append(it.get("roman") or "?")
            last = it["chord"]
    out["progression_roman"] = " → ".join(rom) if rom else None
    confs = [it["confidence"] for it in per_bar]
    out["mean_confidence"] = round(float(np.mean(confs)), 3) if confs else 0.0
    if out["mean_confidence"] < 0.4:
        out["warning"] = ("unreliable chords (low mean confidence): the harmonic content is thin or masked by the bass "
                          "and percussion. Cross-check by ear or with a note transcription on separated stems (tool not provided here).")
    return out


def bass_line(tr: Track, tempo: dict, bars: dict) -> dict:
    """Bass line: most salient fundamental between 27 and 220 Hz (harmonic sum over a long window).

    Gives one note per beat (when it is stable), one note per bar and the overall register. The analysis
    window lasts 0.5 s: a note shorter than a quarter second can be missed.
    """
    import librosa
    import numpy as np

    sr_b = 4000
    y = tr._memo(("mono", sr_b), lambda: librosa.resample(tr.mono, orig_sr=tr.sr, target_sr=sr_b, res_type="soxr_hq"))
    out: dict = {"per_beat": [], "per_bar": [], "register": None}
    if y.size < sr_b or float(np.max(np.abs(y))) < 1e-4:
        out["note"] = "no measurable low end."
        return out
    win, n_fft, hop = 2048, 8192, 100  # 0.51 s window, 0.49 Hz bins (zero-padded), 25 ms hop
    S = np.abs(librosa.stft(y, n_fft=n_fft, win_length=win, hop_length=hop, window="hann", center=True))
    df = sr_b / n_fft
    midi_c = np.arange(21.0, 57.01, 0.1)  # A0 … A3, 10-cent steps
    f_c = 440.0 * 2.0 ** ((midi_c - 69.0) / 12.0)
    sal = np.zeros((midi_c.size, S.shape[1]))
    for h, wgt in ((1, 1.0), (2, 0.55), (3, 0.35), (4, 0.25)):
        idx = np.clip(np.round(h * f_c / df).astype(int), 0, S.shape[0] - 1)
        sal += wgt * S[idx]
    best = np.argmax(sal, axis=0)
    f0 = f_c[best]
    peak = sal[best, np.arange(S.shape[1])]
    # low-end energy (< 300 Hz): the note must carry a clear share of it to count
    low = np.sqrt((S[: int(300 / df)] ** 2).sum(axis=0) / (win / 2))
    lvl = S[np.clip(np.round(f0 / df).astype(int), 0, S.shape[0] - 1), np.arange(S.shape[1])]
    t = np.arange(S.shape[1]) * hop / sr_b
    ref = float(np.percentile(lvl, 95)) + 1e-9
    ok = (lvl > 0.12 * ref) & (peak > 0)
    out["voiced_share"] = round(float(ok.mean()), 3)
    if ok.sum() < 8:
        out["note"] = "no stable tonal bass detected (low end absent, or made only of percussion)."
        return out
    midi = 69 + 12 * np.log2(f0[ok] / 440.0)
    wgt = lvl[ok]
    order = np.argsort(midi)
    cw = np.cumsum(wgt[order]) / wgt.sum()
    med, lo, hi = (float(midi[order][np.searchsorted(cw, q)]) for q in (0.5, 0.1, 0.9))
    hist = np.zeros(12)
    np.add.at(hist, np.round(midi).astype(int) % 12, wgt)
    hist /= hist.sum() + 1e-12
    top = np.argsort(-hist)[:4]
    out["register"] = {"median": note_of(440.0 * 2 ** ((med - 69) / 12)),
                       "low": note_of(440.0 * 2 ** ((lo - 69) / 12)), "high": note_of(440.0 * 2 ** ((hi - 69) / 12)),
                       "note": "bass fundamental: median and range (10th-90th percentile, weighted by level)."}
    out["pitch_classes"] = [{"note": NOTE_NAMES[i], "share": round(float(hist[i]), 3)} for i in top if hist[i] > 0.03]
    out["_hist"] = hist

    def summarize(a: float, b: float):
        inside = (t >= a) & (t < b)
        sel = ok & inside
        if sel.sum() < 2:
            return None
        mm = 69 + 12 * np.log2(f0[sel] / 440.0)
        r = np.round(mm).astype(int)
        w_ = lvl[sel]
        vals = np.unique(r)
        mass = np.array([w_[r == v].sum() for v in vals])
        k = int(np.argmax(mass))
        cents = float(100 * np.average(mm[r == vals[k]] - vals[k], weights=w_[r == vals[k]]))
        return {"note": midi_name(int(vals[k])), "midi": int(vals[k]),
                "hz": round(float(440.0 * 2 ** ((vals[k] + cents / 100 - 69) / 12)), 1), "cents": int(round(cents)),
                "stability": round(float(mass[k] / mass.sum()), 2),
                "level": round(float(np.clip(w_[r == vals[k]].mean() / ref, 0, 1.5)), 2),
                "voiced": round(float(sel.sum() / max(1, inside.sum())), 2)}

    beats = np.asarray(tempo.get("beats") or [], dtype=float)
    if beats.size >= 4:
        P = float(np.median(np.diff(beats)))
        for i, b in enumerate(beats):
            s_ = summarize(float(b), float(beats[i + 1]) if i + 1 < beats.size else float(b + P))
            if s_ and s_["stability"] >= 0.5 and s_["voiced"] >= 0.5:
                out["per_beat"].append({"t": round(float(b), 4), "frame": tr.frame_of(float(b)), **s_})
        for b in bars.get("bars") or []:
            s_ = summarize(b["t"], b["t_end"])
            if s_:
                seq = []
                for pb in out["per_beat"]:
                    if b["t"] - 1e-3 <= pb["t"] < b["t_end"] - 1e-3 and (not seq or seq[-1] != pb["note"]):
                        seq.append(pb["note"])
                out["per_bar"].append({"bar": b["n"], "t0": b["t"], "frame": b["frame"], **s_, "sequence": seq})
    else:
        step = 1.0
        for a in np.arange(0.0, tr.duration, step):
            s_ = summarize(float(a), float(a + step))
            if s_ and s_["stability"] >= 0.5:
                out["per_beat"].append({"t": round(float(a), 3), "frame": tr.frame_of(float(a)), **s_})
    return out


def chroma_change_at(tr: Track, times) -> list[float]:
    """Change of harmony at each given time: distance between the chroma of the 0.3 s before and of the 0.3 s after."""
    import numpy as np

    ch = chroma(tr)
    C = ch["C"]
    if C.shape[1] < 8:
        return [0.0] * len(times)
    rate = SR_H / HOP_H
    w = max(2, int(round(0.3 * rate)))
    out = []
    for t in times:
        i = int(round(float(t) * rate))
        a, b = C[:, max(0, i - w): i], C[:, i + 1: i + 1 + w]
        if a.shape[1] < 2 or b.shape[1] < 2:
            out.append(0.0)
            continue
        va, vb = a.mean(axis=1), b.mean(axis=1)
        na, nb = np.linalg.norm(va), np.linalg.norm(vb)
        out.append(float(1.0 - (va @ vb) / (na * nb)) if na > 0 and nb > 0 else 0.0)
    return out
