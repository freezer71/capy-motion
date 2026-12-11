"""Rhythm: attacks, tempo, beat grid, bars, percussion pattern.

Tempo principle: we look for the regular grid (period P, phase φ) that best
explains the detected attacks, with an F-measure-type score:

    F = 2·A / (S + K)

where A = mass of attacks falling on the grid, S = total mass of attacks (recall = A/S)
and K = number of grid points (precision = A/K). A grid that is too fine catches everything
but has many empty points, a grid that is too loose is always served but misses
most attacks: the maximum falls on the pulse you would tap your foot to. The
period is then refined by regression on the matched attacks (precision on the
order of a hundredth of a BPM over 20 s), and stability is checked slice by slice.
"""
from __future__ import annotations

import math

from .audio_core import BANDS3, Track, onset_envelopes

BPM_MIN, BPM_MAX = 50.0, 210.0


# --------------------------------------------------------------------------
# Attacks
# --------------------------------------------------------------------------


def detect_onsets(tr: Track) -> dict:
    """Attacks (transients): refined time, normalized strength, per-band strengths.

    Detection on the "a" onset curve (43 ms window, robust), timing on the "t" curve
    (11 ms window, 2.7 ms hop): the time precision is on the order of ±5 ms.
    """
    import librosa
    import numpy as np

    def compute():
        env = onset_envelopes(tr, "a")
        e = env["all"]
        rate = tr.rate("a")
        empty = {"t": np.zeros(0), "strength": np.zeros(0), "low": np.zeros(0), "mid": np.zeros(0),
                 "high": np.zeros(0), "scale": 0.0}
        if e.size < 8 or float(e.max()) <= 0:
            return empty
        scale = float(np.percentile(e, 99.7))
        if scale <= 0:
            scale = float(e.max())
        x = e / scale

        def r(sec):
            return max(1, int(round(sec * rate)))

        peaks = librosa.util.peak_pick(x, pre_max=r(0.03), post_max=r(0.03), pre_avg=r(0.10), post_avg=r(0.07),
                                       delta=0.055, wait=r(0.035))
        peaks = np.asarray(peaks, dtype=int)
        if peaks.size == 0:
            return empty
        et = onset_envelopes(tr, "t")["all"]
        rate_t = tr.rate("t")
        times = np.empty(peaks.size)
        for i, p in enumerate(peaks):
            t = p / rate
            a = max(0, int((t - 0.016) * rate_t))
            b = min(et.size, int((t + 0.030) * rate_t) + 1)
            times[i] = (a + int(np.argmax(et[a:b]))) / rate_t if b > a else t
        # two "a" peaks can land on the same fine attack: keep the stronger one
        keep = np.ones(peaks.size, dtype=bool)
        for i in range(1, peaks.size):
            if times[i] - times[i - 1] < 0.025:
                weaker = i if x[peaks[i]] < x[peaks[i - 1]] else i - 1
                keep[weaker] = False
        peaks, times = peaks[keep], times[keep]
        out = {"t": times, "strength": np.clip(x[peaks], 0, None), "scale": scale, "frames_a": peaks}
        for name, _, _ in BANDS3:
            b = env[name]
            sc = float(np.percentile(b, 99.7)) or float(b.max()) or 1.0
            # band maximum within ±16 ms around the global peak
            w = r(0.016)
            out[name] = np.array([float(b[max(0, p - w): p + w + 1].max()) / sc for p in peaks])
        return out

    return tr._memo("onsets", compute)


# --------------------------------------------------------------------------
# Tempo
# --------------------------------------------------------------------------


def _pulse_function(on_t, on_w, duration: float, fs: float = 1000.0, sigma: float = 0.014):
    """Attack presence function p(t) sampled at 1 kHz: a Gaussian (σ = 14 ms) per attack."""
    import numpy as np
    from scipy.ndimage import gaussian_filter1d

    n = int(math.ceil(duration * fs)) + 2
    p = np.zeros(n)
    idx = np.clip(np.round(on_t * fs).astype(int), 0, n - 1)
    np.maximum.at(p, idx, on_w)
    g = gaussian_filter1d(p, sigma * fs, mode="constant")
    return g * (sigma * fs * math.sqrt(2 * math.pi))  # an isolated attack of weight w peaks at w


def _fscore_scan(p, fs: float, periods, t_lo: float, t_hi: float, mass: float, phase_step: float = 0.004):
    """For each period: best F score and matching phase (phase = time of the first point ≥ t_lo)."""
    import numpy as np

    best_f = np.zeros(len(periods))
    best_phi = np.zeros(len(periods))
    span = t_hi - t_lo
    for i, P in enumerate(periods):
        nph = max(2, int(round(P / phase_step)))
        ph = t_lo + np.arange(nph) * (P / nph)
        K = max(1, int(math.floor(span / P)))
        k = np.arange(K)
        tt = ph[:, None] + k[None, :] * P
        idx = np.round(tt * fs).astype(int)
        ok = idx < p.size
        vals = np.where(ok, p[np.minimum(idx, p.size - 1)], 0.0)
        A = np.minimum(vals, 1.0).sum(axis=1)
        F = 2.0 * A / (mass + K)
        j = int(np.argmax(F))
        best_f[i], best_phi[i] = F[j], ph[j]
    return best_f, best_phi


def _prior(bpm: float) -> float:
    """Soft preference for usual tempos (centered on 120, standard deviation 0.9 octave)."""
    return math.exp(-0.5 * (math.log2(bpm / 120.0) / 0.9) ** 2)


def _relation(ratio: float) -> str | None:
    names = [(2.0, "double"), (0.5, "half"), (1.5, "×3/2"), (2 / 3, "×2/3"), (4 / 3, "×4/3"), (0.75, "×3/4"),
             (3.0, "triple"), (1 / 3, "third"), (4.0, "quadruple"), (0.25, "quarter")]
    for r, name in names:
        if abs(ratio / r - 1.0) < 0.025:
            return name
    return None


def _regress(on_t, on_w, P: float, phi: float, sub: int = 4, tol: float = 0.028):
    """Refinement of (P, φ) by weighted least squares on the attacks close to the grid (subdivided into `sub`)."""
    import numpy as np

    info = {"matched": 0, "resid_ms": None, "p_err": None}
    for _ in range(4):
        step = P / sub
        k = np.round((on_t - phi) / step)
        d = on_t - (phi + k * step)
        sel = np.abs(d) < min(tol, step * 0.3)
        if sel.sum() < 6 or np.ptp(k[sel]) < 4 * sub:
            break
        w = on_w[sel]
        kk, tt = k[sel], on_t[sel]
        W = w.sum()
        km, tm = (w * kk).sum() / W, (w * tt).sum() / W
        den = (w * (kk - km) ** 2).sum()
        if den <= 0:
            break
        slope = (w * (kk - km) * (tt - tm)).sum() / den
        inter = tm - slope * km
        res = tt - (inter + slope * kk)
        sd = float(math.sqrt((w * res ** 2).sum() / W))
        P, phi = float(slope * sub), float(inter)
        info = {"matched": int(sel.sum()), "resid_ms": 1000.0 * sd,
                "p_err": float(sub * sd / math.sqrt(max(den / max(w.mean(), 1e-9), 1e-9)))}
    return P, phi, info


def estimate_tempo(tr: Track) -> dict:
    """Tempo, beat grid and reliability. See the module header for the principle."""
    import numpy as np

    on = detect_onsets(tr)
    t_on, s_on = on["t"], on["strength"]
    out: dict = {"bpm": None, "confidence": 0.0, "stable": False, "beats": [], "candidates": [], "n_onsets": int(t_on.size)}
    if t_on.size < 6:
        out["verdict"] = (f"no measurable pulse: only {t_on.size} attack(s) detected "
                          "(ambience, pad, voice alone or silence).")
        return out
    ref = float(np.percentile(s_on, 85)) or 1.0
    w = np.clip(s_on / ref, 0.0, 1.0) ** 0.7
    p = _pulse_function(t_on, w, tr.duration)
    fs = 1000.0
    t_lo, t_hi = float(t_on.min()), float(t_on.max())
    span = t_hi - t_lo
    if span < 2.0:
        out["verdict"] = f"no measurable pulse: the attacks only cover {span:.1f} s."
        return out
    mass = float(w.sum())

    # 1) coarse scan of all plausible periods
    bpms = np.exp(np.linspace(math.log(BPM_MIN), math.log(BPM_MAX), 900))
    periods = 60.0 / bpms
    F, PH = _fscore_scan(p, fs, periods, t_lo, t_hi, mass)
    score = F * np.array([_prior(b) for b in bpms])
    # local maxima
    cand = [i for i in range(1, len(F) - 1) if F[i] >= F[i - 1] and F[i] > F[i + 1]]
    if not cand:
        cand = [int(np.argmax(F))]
    cand.sort(key=lambda i: -score[i])
    cand = cand[:8]

    # 2) fine refinement of each candidate, then regression
    refined = []
    for i in cand:
        fine = 60.0 / (bpms[i] * np.exp(np.linspace(-0.006, 0.006, 61)))
        Ff, PHf = _fscore_scan(p, fs, fine, t_lo, t_hi, mass, phase_step=0.002)
        j = int(np.argmax(Ff))
        P, phi = float(fine[j]), float(PHf[j])
        P2, phi2, reg = _regress(t_on, w, P, phi)
        if not (0.97 * P < P2 < 1.03 * P):
            P2, phi2 = P, phi
        # F score recomputed at the refined period
        f2, ph2 = _fscore_scan(p, fs, [P2], t_lo, t_hi, mass, phase_step=0.001)
        refined.append({"P": P2, "phi": float(ph2[0]), "F": float(f2[0]), "bpm": 60.0 / P2, "reg": reg,
                        "score": float(f2[0]) * _prior(60.0 / P2)})
    # deduplication (two neighboring candidates that converge to the same period)
    uniq = []
    for c in sorted(refined, key=lambda c: -c["score"]):
        if all(abs(c["bpm"] / u["bpm"] - 1.0) > 0.012 for u in uniq):
            uniq.append(c)
    best = uniq[0]
    P, phi = best["P"], best["phi"]

    # chance level: F score of the same list of attacks with randomly drawn times
    rng = np.random.default_rng(7)
    rand_scores = []
    for _ in range(6):
        tt = np.sort(rng.uniform(t_lo, t_hi, t_on.size))
        pr = _pulse_function(tt, w, tr.duration)
        fr, _ = _fscore_scan(pr, fs, periods[::6], t_lo, t_hi, mass, phase_step=0.006)
        rand_scores.append(float(fr.max()))
    chance = float(np.mean(rand_scores))
    chance_sd = float(np.std(rand_scores)) + 0.01

    # 3) grid over the whole duration
    first = phi - math.floor(phi / P) * P  # first beat ≥ 0
    n_beats = int(math.floor((tr.duration - first) / P)) + 1
    beats = first + np.arange(n_beats) * P
    beats = beats[beats <= tr.duration]
    strength = np.minimum(p[np.clip(np.round(beats * fs).astype(int), 0, p.size - 1)], 1.0)

    # 4) fit quality: gaps between the attacks and the sixteenth-note grid
    step = P / 4
    k = np.round((t_on - first) / step)
    dev = t_on - (first + k * step)
    tol = min(0.028, step * 0.3)
    on_grid = np.abs(dev) < tol
    strong = w >= 0.45
    resid_ms = float(1000 * np.sqrt(np.mean(dev[on_grid] ** 2))) if on_grid.any() else None
    on_grid_share = float((w * on_grid).sum() / mass)
    # drift: median of the gaps per slice of 8 beats (strong attacks on the grid)
    drift = []
    sel = on_grid & strong
    if sel.sum() >= 8:
        kb = np.floor((t_on[sel] - first) / (8 * P)).astype(int)
        for g in np.unique(kb):
            d = dev[sel][kb == g]
            if d.size >= 3:
                drift.append(float(np.median(d)))
    drift_range_ms = float(1000 * (max(drift) - min(drift))) if len(drift) >= 2 else 0.0

    # 5) tempo per slice (variable tempo?), only if the piece is long enough
    local = []
    win = max(8 * P, 6.0)
    if span >= 2.2 * win:
        starts = np.arange(t_lo, t_hi - win + 1e-6, win / 2)
        fine = 60.0 / ((60.0 / P) * np.exp(np.linspace(-0.05, 0.05, 81)))
        for s0 in starts:
            sel_w = (t_on >= s0) & (t_on <= s0 + win)
            if sel_w.sum() < 8:
                continue
            fw, _ = _fscore_scan(p, fs, fine, float(s0), float(s0 + win), float(w[sel_w].sum()), phase_step=0.003)
            j = int(np.argmax(fw))
            local.append({"t0": float(s0), "t1": float(s0 + win), "bpm": float(60.0 / fine[j]), "fit": float(fw[j])})
    good_local = [x for x in local if x["fit"] >= 0.75 * best["F"]]
    local_spread = (max(x["bpm"] for x in good_local) / min(x["bpm"] for x in good_local) - 1.0) if len(good_local) >= 2 else 0.0

    # 6) verdict
    bpm = 60.0 / P
    z = (best["F"] - chance) / chance_sd
    n_supported = int(np.sum(strength >= 0.35))
    # confidence that a regular pulse exists (the period, up to a simple ratio)…
    pulse_conf = float(np.clip((z - 3.0) / 6.0, 0.0, 1.0)) * (1.0 if n_supported >= 12 else 0.5 + n_supported / 24.0)
    rivals = [u for u in uniq[1:] if _relation(u["bpm"] / bpm) is None]
    rival_gap = 1.0 if not rivals else float(np.clip((best["score"] - rivals[0]["score"]) / max(best["score"], 1e-9) / 0.25, 0.0, 1.0))
    # … then in the chosen metric level: a neighboring reading (half, ×2/3…) almost as good lowers it
    related = [u for u in uniq[1:] if _relation(u["bpm"] / bpm) is not None]
    level_ratio = (related[0]["score"] / max(best["score"], 1e-9)) if related else 0.0
    level_conf = 1.0 - 0.5 * float(np.clip((level_ratio - 0.6) / 0.4, 0.0, 1.0))
    confidence = round(pulse_conf * (0.6 + 0.4 * rival_gap) * level_conf, 3)
    has_pulse = z >= 4.0 and best["F"] >= 0.30 and n_supported >= 6
    stable = bool(has_pulse and (resid_ms or 99) <= 16.0 and drift_range_ms <= 22.0 and local_spread <= 0.012)

    err = (best["reg"].get("p_err") or 0.0)
    bpm_unc = float(bpm * bpm / 60.0 * err) if err else 0.0
    # if the grid slips by a few milliseconds from one end to the other, the tempo is not known better than that
    bpm_unc = max(bpm_unc, bpm * (drift_range_ms / 1000.0) / max(span, 1e-6), 0.01)
    cands = []
    for u in uniq[:6]:
        rel = "chosen" if u is best else (_relation(u["bpm"] / bpm) or "other")
        cands.append({"bpm": round(u["bpm"], 2), "fit": round(u["F"], 3), "score": round(u["score"], 3), "relation": rel})
    # half and double always present in the list, even if the scan did not bring them out
    for mult, name in ((0.5, "half"), (2.0, "double")):
        b2 = bpm * mult
        if not any(abs(c["bpm"] / b2 - 1) < 0.02 for c in cands) and 30 <= b2 <= 320:
            f2, _ = _fscore_scan(p, fs, [60.0 / b2], t_lo, t_hi, mass, phase_step=0.002)
            cands.append({"bpm": round(b2, 2), "fit": round(float(f2[0]), 3), "score": round(float(f2[0]) * _prior(b2), 3),
                          "relation": name})

    out.update({
        "bpm": round(bpm, 2) if has_pulse else None,
        "bpm_raw": round(bpm, 3),
        "bpm_uncertainty": round(bpm_unc, 3) if bpm_unc else None,
        "bpm_rounded": int(round(bpm)) if abs(bpm - round(bpm)) <= max(0.12, 3 * (bpm_unc or 0.0)) else None,
        "period_s": round(P, 5),
        "first_beat_s": round(float(first), 4),
        "confidence": confidence if has_pulse else round(min(confidence, 0.2), 3),
        "pulse_confidence": round(pulse_conf, 3),
        "confidence_note": "pulse_confidence: a regular pulse of this period exists (up to a simple "
                           "ratio). confidence: it is indeed this level that one taps (lower if half, double or ×2/3 "
                           "explain the attacks almost as well).",
        "stable": stable,
        "fit": {
            "f_score": round(best["F"], 3), "chance_level": round(chance, 3), "z_vs_chance": round(z, 1),
            "onset_mass_on_16th_grid": round(on_grid_share, 3), "grid_residual_ms": None if resid_ms is None else round(resid_ms, 1),
            "drift_range_ms": round(drift_range_ms, 1), "beats_with_onset": n_supported, "beats_total": int(beats.size),
            "local_tempo_spread_pct": round(100 * local_spread, 2), "local": local,
            "note": "f_score: 1 = all attacks on the beats and all beats served; chance_level = score "
                    "obtained with the same attacks placed at random. grid_residual_ms = standard deviation of the attacks from the "
                    "sixteenth-note grid.",
        },
        "candidates": cands,
    })
    if not has_pulse:
        out["verdict"] = (f"no stable pulse: the best grid ({bpm:.1f} BPM) does not explain the attacks better "
                          f"than chance (score {best['F']:.2f} versus {chance:.2f}). Ambience, pad, voice or sound effects "
                          "without rhythmic music.")
        out["beats"] = []
        return out
    out["beats"] = [round(float(b), 4) for b in beats]
    out["beat_frames"] = [tr.frame_of(float(b)) for b in beats]
    out["beat_strength"] = [round(float(s), 3) for s in strength]
    out["_grid"] = {"P": P, "first": float(first)}
    if stable:
        out["method"] = "constant-tempo grid (fitted on the attacks)"
        note = f"constant tempo: {bpm:.2f} BPM"
        if bpm_unc:
            note += f" (± {max(bpm_unc, 0.01):.2f})"
        note += f", attacks within {resid_ms:.0f} ms of the grid"
        out["verdict"] = note
    else:
        # unreliable grid: dynamic tracking (librosa's dynamic programming) as a fallback
        import librosa

        env = onset_envelopes(tr, "a")["all"]
        try:
            _, bt = librosa.beat.beat_track(onset_envelope=env, sr=tr.sr, hop_length=tr.hop_a, start_bpm=bpm, tightness=100,
                                            units="time")
            bt = np.asarray(bt, dtype=float)
        except Exception:
            bt = beats
        if bt.size >= 4:
            out["beats"] = [round(float(b), 4) for b in bt]
            out["beat_frames"] = [tr.frame_of(float(b)) for b in bt]
            out["beat_strength"] = [round(float(min(1.0, p[min(p.size - 1, int(round(b * fs)))])), 3) for b in bt]
            ibi = np.diff(bt)
            out["bpm_range"] = [round(float(60.0 / np.percentile(ibi, 90)), 1), round(float(60.0 / np.percentile(ibi, 10)), 1)]
        out["method"] = "dynamic beat tracking (the tempo is not constant or the grid drifts)"
        why = []
        if (resid_ms or 0) > 16:
            why.append(f"attacks scattered around the grid ({resid_ms:.0f} ms)")
        if drift_range_ms > 22:
            why.append(f"the grid drifts by {drift_range_ms:.0f} ms over the track (music edit or moving tempo)")
        if local_spread > 0.012:
            why.append(f"the tempo varies by {100 * local_spread:.1f}% across slices")
        out["verdict"] = f"pulse present around {bpm:.1f} BPM but irregular: " + "; ".join(why or ["poor fit"])
    return out


# --------------------------------------------------------------------------
# Bars and downbeats
# --------------------------------------------------------------------------


def estimate_bars(tr: Track, tempo: dict, measured: list[dict] | None = None, chroma_change=None) -> dict:
    """Meter (3 or 4 beats) and downbeat of each bar, with an honest confidence.

    Clues for choosing which beat is the "1": a low attack (kick drum, bass note) falls on it,
    snare / clap-type hits fall elsewhere (offbeats: beats 2 and 4), hits that
    open a passage fall on it, the harmony changes on it. `measured` = measured attacks (with their `voice`).
    The result remains an estimate: the beat grid is reliable, the bar numbering less so.
    """
    import numpy as np

    beats = np.asarray(tempo.get("beats") or [], dtype=float)
    out: dict = {"meter": None, "downbeats": [], "bars": [], "downbeat_confidence": 0.0}
    if beats.size < 8:
        out["note"] = "too few beats to estimate the bars."
        return out
    env = onset_envelopes(tr, "a")
    rate = tr.rate("a")

    def at(curve, half_s=0.03):
        h = max(1, int(round(half_s * rate)))
        idx = np.clip(np.round(beats * rate).astype(int), 0, curve.size - 1)
        return np.array([float(curve[max(0, i - h): i + h + 1].max()) for i in idx])

    def norm(v):
        v = np.asarray(v, dtype=float)
        pos = v[v > 0]
        sc = float(np.percentile(pos, 90)) if pos.size else 0.0
        return np.clip(v / sc, 0, 1.5) if sc > 0 else np.zeros_like(v)

    nb = beats.size
    feats: dict = {}
    if measured:
        kick, snare, struct = np.zeros(nb), np.zeros(nb), np.zeros(nb)
        for e in measured:
            k = int(np.argmin(np.abs(beats - e["t"])))
            if abs(beats[k] - e["t"]) > 0.035:
                continue
            voice = e.get("voice")
            if voice == "kick":
                kick[k] = max(kick[k], e["strength"] * e["bands"]["low"])
            elif voice == "snare/clap":
                snare[k] = max(snare[k], e["strength"])
            if e["rise_db"] >= 9.0:
                struct[k] = max(struct[k], min(1.5, e["rise_db"] / 12.0))
        feats["low"], feats["offbeat"], feats["structure"] = norm(kick), norm(snare), struct
    else:
        feats["low"] = norm(at(env["low"]))
    if chroma_change is not None and len(chroma_change) == nb:
        feats["harmony"] = norm(chroma_change)
    weights = {"low": 1.0, "offbeat": -0.6, "structure": 0.8, "harmony": 0.3}
    combined = sum(weights[k] * v for k, v in feats.items())
    active = np.asarray(tempo.get("beat_strength") or np.ones(nb)) > 0.15

    # 3 or 4 beats per bar: does the accent profile repeat every 3 or every 4 beats?
    accent = norm(at(env["low"])) + 0.5 * norm(at(env["all"]))

    def periodicity(m):
        x = accent - accent.mean()
        if x.size <= 2 * m:
            return 0.0
        den = float((x ** 2).sum())
        return float((x[:-m] * x[m:]).sum() / den) if den > 0 else 0.0

    p3, p4, p2 = periodicity(3), periodicity(4), periodicity(2)
    meter = 3 if (p3 > 0.25 and p3 > p4 + 0.15 and p3 > p2 + 0.15) else 4
    scores = []
    for c in range(meter):
        sel = (np.arange(nb) % meter == c) & active
        scores.append(float(combined[sel].mean()) if sel.any() else 0.0)
    order = np.argsort(scores)[::-1]
    best, second = int(order[0]), int(order[1])
    spread = max(scores) - min(scores)
    conf = float(np.clip((scores[best] - scores[second]) / (spread + 1e-9) / 0.6, 0.0, 1.0)) if spread > 0.05 else 0.0
    detail = {}
    for k, v in feats.items():
        per = []
        for c in range(meter):
            sel = (np.arange(nb) % meter == c) & active
            per.append(round(float(v[sel].mean()), 3) if sel.any() else 0.0)
        detail[k] = per
    down_idx = np.arange(best, nb, meter)
    downs = beats[down_idx]
    P = float(np.median(np.diff(beats)))
    bars = []
    if best > 0:  # incomplete bar at the start (pickup), numbered 0
        bars.append({"n": 0, "t": round(float(beats[0]), 4), "frame": tr.frame_of(float(beats[0])),
                     "t_end": round(float(downs[0]), 4), "beats": int(best), "partial": True})
    for j, i in enumerate(down_idx):
        t0 = float(beats[i])
        t_end = float(beats[i + meter]) if i + meter < nb else min(tr.duration, t0 + meter * P)
        bars.append({"n": 1 + j, "t": round(t0, 4), "frame": tr.frame_of(t0), "t_end": round(t_end, 4),
                     "beats": int(min(meter, nb - i))})
    out.update({
        "meter": f"{meter}/4",
        "beats_per_bar": meter,
        "bar_duration_s": round(meter * P, 4),
        "downbeats": [round(float(d), 4) for d in downs],
        "downbeat_frames": [tr.frame_of(float(d)) for d in downs],
        "downbeat_confidence": round(conf, 3),
        "bars": bars,
        "downbeat_evidence": {
            "phase_scores": [round(x, 3) for x in scores], "per_feature": detail, "weights": weights,
            "periodicity": {"2": round(p2, 3), "3": round(p3, 3), "4": round(p4, 3)},
            "note": "phase_scores[c] = mean score of the beats of rank c (0 = first beat of the grid); the "
                    "best-scored rank is taken as the downbeat. \"offbeat\" counts negatively.",
        },
        "_phase": best,
    })
    if conf < 0.35:
        out["downbeat_note"] = ("uncertain downbeat: several positions are equally likely. The beat grid "
                                "remains reliable, but the bar numbering may be shifted by 1 to 3 beats.")
    return out


def position_of(t: float, tempo: dict, bars: dict) -> dict | None:
    """Musical position of a time, snapped to the nearest sixteenth note.

    Returns the bar, the beat within the bar (1, 1.25, 1.5…), the sixteenth-note rank within the bar
    (`step`, 0 = downbeat) and the gap in milliseconds to that sixteenth note.
    """
    g = tempo.get("_grid")
    if not g or not tempo.get("stable"):
        return None
    P, first = g["P"], g["first"]
    meter = bars.get("beats_per_bar") or 4
    phase = bars.get("_phase", 0)
    b16 = (t - first) / P * 4.0  # sixteenth-note index (float) from the first beat of the grid
    q = int(round(b16))
    dev_ms = (b16 - q) * P / 4.0 * 1000.0
    rel = q - phase * 4
    steps = meter * 4
    bar = rel // steps + 1
    step = rel % steps
    return {"bar": int(bar), "beat": round(1.0 + step / 4.0, 2), "step": int(step), "dev_ms": round(float(dev_ms), 1),
            "on_grid": bool(abs(dev_ms) <= min(28.0, P * 1000.0 / 4.0 * 0.3))}


# --------------------------------------------------------------------------
# Subdivision of the beat
# --------------------------------------------------------------------------


def subdivision_profile(tr: Track, tempo: dict) -> dict | None:
    """Where the attacks fall within the beat: binary (eighth notes, sixteenths) or ternary (triplets, swing)."""
    import numpy as np

    if not tempo.get("stable"):
        return None
    g = tempo["_grid"]
    on = detect_onsets(tr)
    if on["t"].size < 8:
        return None
    ph = ((on["t"] - g["first"]) / g["P"]) % 1.0
    w = on["strength"]
    tol = 0.045

    def mass(centers):
        d = np.min(np.abs(((ph[:, None] - np.array(centers)[None, :]) + 0.5) % 1.0 - 0.5), axis=1)
        return float(w[d < tol].sum() / w.sum())

    prof = {"on_beat": mass([0.0]), "eighth_offbeat": mass([0.5]), "sixteenths": mass([0.25, 0.75]),
            "triplets": mass([1 / 3, 2 / 3])}
    prof = {k: round(v, 3) for k, v in prof.items()}
    binary = prof["eighth_offbeat"] + prof["sixteenths"]
    feel = "ternary (triplets / shuffle)" if prof["triplets"] > 1.3 * binary and prof["triplets"] > 0.15 else "binary"
    finest = ("sixteenth notes" if prof["sixteenths"] >= 0.12 else "eighth notes" if prof["eighth_offbeat"] >= 0.12 else "quarter notes")
    return {"mass_by_position": prof, "feel": feel, "finest_regular_subdivision": finest if feel == "binary" else "triplets",
            "onsets_per_beat": round(float(on["t"].size / max(1, len(tempo.get("beats") or [1]))), 2),
            "note": "share of attack strength falling on the beat, the offbeat eighth, the sixteenths, the triplets."}
