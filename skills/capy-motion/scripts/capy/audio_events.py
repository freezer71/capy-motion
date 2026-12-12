"""Sound events: measurement of each attack, sounds without an attack (whoosh, riser, dip), classification.

Two families of detectors, because a whoosh has no attack:

1. ATTACKS (transients): for each one we measure what the sound ADDS to the background that
   precedes it (added spectrum = spectrum just after − spectrum just before), hence its strength in dB,
   its low / mid / high distribution, its centroid, its decay time, its stereo
   position, its tonal character and its pitch;
2. SUSTAINED SOUNDS WITHOUT AN ATTACK: slow bumps of the noise energy (residual of the harmonic /
   percussive separation) → whoosh; continuous rises of level and brightness → riser;
   level drops → dips and silences.

The classification (`kind`) is an explainable heuristic: each event carries a `why`
field that cites the measurements it rests on.
"""
from __future__ import annotations

import math

from .audio_core import BANDS3, BANDS6, EPS, Track, fmt_hz, level_curve, note_of, pdb
from .audio_rhythm import detect_onsets, position_of


# --------------------------------------------------------------------------
# Measurement of each attack
# --------------------------------------------------------------------------


def measure_onsets(tr: Track) -> list[dict]:
    """Physical measurement of each detected attack (see the module header)."""
    import numpy as np

    on = detect_onsets(tr)
    n = on["t"].size
    if n == 0:
        return []
    S = tr.stft("a")
    P = S.astype(np.float64) ** 2
    f = tr.freqs("a")
    rate = tr.rate("a")
    nfr = P.shape[1]
    scale = 2.0 / (np.hanning(tr.nfft_a).sum() ** 2)
    stereo = tr.channels >= 2
    if stereo:
        PL = tr.stft("a", "left").astype(np.float64) ** 2
        PR = tr.stft("a", "right").astype(np.float64) ** 2
    St = tr.stft("t").astype(np.float64) ** 2
    rate_t = tr.rate("t")
    ft = tr.freqs("t")
    band3 = [(name, (f >= lo) & (f < hi)) for name, lo, hi in BANDS3]
    band6 = [(name, (f >= lo) & (f < hi)) for name, lo, hi in BANDS6]
    audible = f >= 20
    # coarse mel filter for the timbre fingerprint (30 bands)
    import librosa

    fb = librosa.filters.mel(sr=tr.sr, n_fft=tr.nfft_a, n_mels=30, fmin=30.0, fmax=min(16000.0, tr.sr / 2), norm=None)
    half_win = int(math.ceil(tr.nfft_a / 2 / tr.hop_a))  # STFT frames whose window overlaps the attack
    out = []
    times = on["t"]
    for i in range(n):
        t = float(times[i])
        j0 = int(round(t * rate))
        a_pre, b_pre = max(0, j0 - half_win - 8), max(1, j0 - half_win)
        if b_pre - a_pre < 2:
            a_pre, b_pre = 0, max(1, min(nfr, j0 - 1))
        B = np.median(P[:, a_pre:b_pre], axis=1)
        a_post, b_post = min(nfr - 1, j0), min(nfr, j0 + 9)
        A = P[:, a_post:b_post].max(axis=1)
        add = np.maximum(A - B, 0.0)
        e_add, e_bg = float(add[audible].sum()), float(B[audible].sum())
        if e_add <= 0:
            continue
        ev: dict = {"t": t, "strength": float(on["strength"][i])}
        # level jump above the background; the background is floored at −80 dBFS (otherwise a sound coming out of a
        # digital silence would show a meaningless jump)
        ev["rise_db"] = float(pdb((e_add + e_bg) / max(e_bg, 1e-8 / scale)))
        ev["level_db"] = float(pdb(e_add * scale))  # absolute level of what is added (approx. dBFS)
        ev["bg_db"] = float(pdb(e_bg * scale))
        ev["bands"] = {name: float(add[m].sum() / e_add) for name, m in band3}
        ev["bands6"] = {name: float(add[m].sum() / e_add) for name, m in band6}
        ev["centroid_hz"] = float((add[audible] * f[audible]).sum() / e_add)
        # bandwidth: interval holding 80% of the added energy
        c = np.cumsum(add[audible]) / e_add
        fa = f[audible]
        ev["f10_hz"], ev["f90_hz"] = float(fa[np.searchsorted(c, 0.10)]), float(fa[min(len(fa) - 1, np.searchsorted(c, 0.90))])
        # decay: added energy in the bins that belong to the event, down to −10 dB below its maximum
        own = add > 0.25 * np.percentile(add[audible], 97)
        if own.sum() < 3:
            own = add >= np.sort(add)[-3]
        t_next = float(times[i + 1]) if i + 1 < n else tr.duration
        horizon = min(nfr, j0 + int(2.5 * rate))
        env = np.maximum(P[own, a_post:horizon].sum(axis=0) - B[own].sum(), 0.0)
        if env.size >= 2 and env.max() > 0:
            pk = int(np.argmax(env[: max(2, int(0.06 * rate))]))
            below = np.where(env[pk:] < 0.1 * env[pk])[0]
            dec = (below[0] if below.size else env.size - pk) / rate
            trunc = bool(t + pk / rate + dec > t_next - 0.01)
            if trunc:  # the next attack arrives before the decay ends: duration capped at the interval, and flagged
                dec = max(0.0, min(dec, t_next - t))
            ev["decay_s"] = float(dec)
            ev["decay_truncated"] = trunc
            # decay to −20 dB (full tail) when it is measurable
            below20 = np.where(env[pk:] < 0.01 * env[pk])[0]
            ev["decay20_s"] = float(below20[0] / rate) if below20.size else None
        else:
            ev["decay_s"], ev["decay_truncated"], ev["decay20_s"] = 0.0, False, None
        # rise time, on the fine transform (11 ms window)
        k0 = int(round(t * rate_t))
        a_t, b_t = max(0, k0 - int(0.08 * rate_t)), min(St.shape[1], k0 + int(0.05 * rate_t))
        own_t = np.interp(ft, f, own.astype(float)) > 0.5
        if own_t.sum() < 2:
            own_t = np.ones_like(ft, dtype=bool)
        et = St[own_t, a_t:b_t].sum(axis=0)
        if et.size > 6:
            pk_t = int(np.argmax(et))
            base = float(np.median(et[: max(2, int(0.03 * rate_t))]))
            top = float(et[pk_t])
            if top > base:
                lo_thr, hi_thr = base + 0.1 * (top - base), base + 0.9 * (top - base)
                seg = et[: pk_t + 1]
                i_hi = int(np.argmax(seg >= hi_thr))
                under = np.where(seg[: i_hi + 1] <= lo_thr)[0]
                i_lo = int(under[-1]) if under.size else 0
                ev["attack_ms"] = float(1000.0 * max(1, i_hi - i_lo) / rate_t)
        ev.setdefault("attack_ms", None)
        # stereo position of what is added: −1 = hard left, +1 = hard right
        if stereo:
            al = float(np.maximum(PL[:, a_post:b_post].max(axis=1) - np.median(PL[:, a_pre:b_pre], axis=1), 0.0)[audible].sum())
            ar_ = float(np.maximum(PR[:, a_post:b_post].max(axis=1) - np.median(PR[:, a_pre:b_pre], axis=1), 0.0)[audible].sum())
            ev["pan"] = float((ar_ - al) / (ar_ + al)) if (ar_ + al) > 0 else 0.0
        else:
            ev["pan"] = 0.0
        # tonal character: share of the added energy (> 150 Hz) carried by its 4 main spectral lines, 20 to 65 ms after the attack
        a_l, b_l = min(nfr - 1, j0 + 4), min(nfr, j0 + 13)
        late = np.maximum(np.median(P[:, a_l:b_l], axis=1) - B, 0.0) if b_l - a_l >= 2 else add
        sel = f >= 150
        late_sel = late.copy()
        late_sel[~sel] = 0.0
        tot_late = float(late_sel.sum())
        partials = []
        if tot_late > 0:
            from scipy.signal import find_peaks

            pk_idx, _ = find_peaks(late_sel)
            if pk_idx.size:
                top = pk_idx[np.argsort(-late_sel[pk_idx])][:4]
                e_top = 0.0
                for k in top:
                    e_top += float(late_sel[max(0, k - 1): k + 2].sum())
                    if 0 < k < len(f) - 1:
                        y0, y1, y2 = [math.log(max(late_sel[k + d], 1e-30)) for d in (-1, 0, 1)]
                        den = y0 - 2 * y1 + y2
                        sh = 0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0
                    else:
                        sh = 0.0
                    partials.append((float((k + sh) * (f[1] - f[0])), float(late_sel[k])))
                ev["tonality"] = float(min(1.0, e_top / tot_late))
            # share of late energy relative to the attack: a sound that holds keeps energy after 20 ms
            ev["sustain_ratio"] = float(tot_late / max(float(add[sel].sum()), EPS))
        ev.setdefault("tonality", 0.0)
        ev.setdefault("sustain_ratio", 0.0)
        ev["_partials"] = partials
        ev["_timbre"] = np.log1p(1e4 * (fb @ add) / max(e_add, EPS))
        out.append(ev)
    # timbre novelty: distance to the 3 most similar attacks (0 = a sound that comes back identical)
    if len(out) >= 5:
        M = np.stack([e["_timbre"] for e in out])
        M = M / np.maximum(np.linalg.norm(M, axis=1, keepdims=True), EPS)
        D = 1.0 - M @ M.T
        np.fill_diagonal(D, np.inf)
        k = min(3, len(out) - 1)
        nearest = np.sort(D, axis=1)[:, :k].mean(axis=1)
        med = float(np.median(nearest)) or 1e-6
        for e, d in zip(out, nearest):
            e["timbre_novelty"] = float(d / med)
    else:
        for e in out:
            e["timbre_novelty"] = 1.0
    return out


def voice_of(ev: dict) -> str:
    """Percussion family of an attack, from its added spectrum (heuristic)."""
    b = ev["bands"]
    c = ev["centroid_hz"]
    if b["low"] >= 0.45 or c < 280:
        return "kick"
    if b["high"] >= 0.55 and c >= 5000 and b["low"] < 0.12:
        return "hat"
    if b["mid"] + b["high"] >= 0.6 and 500 <= c < 6500 and ev.get("tonality", 0) < 0.6:
        return "snare/clap"
    return "other"


# --------------------------------------------------------------------------
# Musical position, percussion pattern
# --------------------------------------------------------------------------


def annotate_onsets(tr: Track, measured: list[dict], tempo: dict, bars: dict) -> dict | None:
    """Adds to each attack: frame, voice, position in the bar, membership of the recurring pattern.

    Returns the percussion pattern (attack probability per sixteenth note of the bar, per voice), or None
    if there is no reliable beat grid.
    """
    import numpy as np

    for e in measured:
        e["frame"] = tr.frame_of(e["t"])
        e["voice"] = voice_of(e)
        e["pos"] = position_of(e["t"], tempo, bars)
        e["pattern_prob"] = 0.0
    if not tempo.get("stable") or not bars.get("bars"):
        return None
    meter = bars["beats_per_bar"]
    steps = meter * 4
    full = [b["n"] for b in bars["bars"] if not b.get("partial") and b["beats"] == meter]
    # "active" bars: at least two clean attacks on the grid (we ignore the empty intro and the fading end)
    per_bar: dict = {}
    for e in measured:
        p = e["pos"]
        if p and p["on_grid"] and e["strength"] >= 0.15:
            per_bar.setdefault(p["bar"], []).append(e)
    active = [n for n in full if len(per_bar.get(n, [])) >= 3]
    if len(active) < 2:
        return None
    seen: dict = {}
    for n in active:
        for e in per_bar[n]:
            seen.setdefault((e["voice"], e["pos"]["step"]), set()).add(n)
    for e in measured:
        p = e["pos"]
        if p and p["on_grid"] and p["bar"] in active:
            hits = seen.get((e["voice"], p["step"]), ())
            e["pattern_prob"] = len(hits) / len(active) if len(hits) >= 3 else 0.0
    out = {"steps_per_bar": steps, "bars_used": len(active), "bar_numbers": active,
           "step_s": round(tempo["_grid"]["P"] / 4, 4), "voices": {}, "text": {}}
    names = {"kick": "low (kick drum or bass note)", "snare/clap": "broadband mid (snare / clap)",
             "hat": "short high (hi-hat)", "other": "other (note, chord, sound effect)"}
    for voice in ("kick", "snare/clap", "hat", "other"):
        prob = np.array([len(seen.get((voice, s), ())) / len(active) for s in range(steps)])
        if prob.max() < 0.2:
            continue
        out["voices"][voice] = {"label": names[voice], "hit_probability": [round(float(x), 2) for x in prob]}
        out["text"][voice] = "".join("X" if pr >= 0.7 else "x" if pr >= 0.4 else "·" for pr in prob)
    out["legend"] = ("one column per sixteenth note of the bar (column 1 = downbeat); X = attack in ≥ 70% of "
                     "bars, x = 40-70%, · = rare. Voices are classified from the spectrum of each attack, not "
                     "from a real separation of the instruments.")
    return out


# --------------------------------------------------------------------------
# Sustained sounds without an attack: whoosh, noise burst, riser, dip
# --------------------------------------------------------------------------


def _regions(mask, min_len: int, max_gap: int):
    """Contiguous ranges of a boolean mask, merging short gaps."""
    import numpy as np

    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return []
    out, a, prev = [], int(idx[0]), int(idx[0])
    for i in idx[1:]:
        i = int(i)
        if i - prev > max_gap + 1:
            out.append((a, prev + 1))
            a = i
        prev = i
    out.append((a, prev + 1))
    return [(a, b) for a, b in out if b - a >= min_len]


def noise_events(tr: Track, measured: list[dict]) -> list[dict]:
    """Bumps of sustained noise (residual neither harmonic nor percussive, above 500 Hz): whoosh or noise burst.

    A whoosh rises slowly and has no attack; a burst starts on a sharp attack.
    """
    import numpy as np
    from scipy.ndimage import gaussian_filter1d, percentile_filter

    _, _, R = tr.hpss()
    f = tr.freqs("a")
    rate = tr.rate("a")
    sel = f >= 500
    if R.shape[1] < int(0.6 * rate):
        return []
    scale = 2.0 / (np.hanning(tr.nfft_a).sum() ** 2)
    e = (R[sel].astype(np.float64) ** 2).sum(axis=0) * scale
    env = gaussian_filter1d(e, 0.025 * rate)
    env_db = pdb(env)
    if float(env_db.max()) < -75:
        return []
    size = max(5, int(min(4.0, tr.duration * 0.8) * rate))
    base = percentile_filter(env_db, 35, size=size, mode="nearest")
    base = np.maximum(base, float(env_db.max()) - 70.0)
    excess = env_db - base
    regs = []
    for a0, b0 in _regions(excess >= 4.0, min_len=int(0.18 * rate), max_gap=int(0.04 * rate)):
        # keep only the part within 20 dB of the top: smoothing spreads a short sound over the neighboring silence
        top = float(env_db[a0:b0].max())
        inner = np.flatnonzero(env_db[a0:b0] >= top - 20.0)
        a1, b1 = a0 + int(inner[0]), a0 + int(inner[-1]) + 1
        if b1 - a1 >= int(0.18 * rate):
            regs.append((a1, b1))
    Pfull = tr.stft("a").astype(np.float64) ** 2
    stereo = tr.channels >= 2
    if stereo:
        PL = tr.stft("a", "left").astype(np.float64) ** 2
        PR = tr.stft("a", "right").astype(np.float64) ** 2
    fs = f[sel]
    out = []
    for a, b in regs:
        seg = env[a:b]
        pk = a + int(np.argmax(seg))
        peak_excess = float(excess[pk])
        if peak_excess < 7.0:
            continue
        t0, t1, tp = a / rate, b / rate, pk / rate
        # rise time: from 10% to 50% of the bump's maximum power (a sharp hit: ~25 ms, smoothing included)
        half = np.flatnonzero(seg >= 0.5 * seg.max())
        i50 = int(half[0]) if half.size else 0
        low10 = np.flatnonzero(seg[: i50 + 1] <= 0.1 * seg.max())
        i10 = int(low10[-1]) if low10.size else 0
        rise = float((i50 - i10) / rate)
        t_on = t0 + i10 / rate
        near = [m for m in measured if t_on - 0.05 <= m["t"] <= t0 + i50 / rate + 0.03 and m["rise_db"] >= 5.0]
        attack = bool(near) or rise < 0.045
        t0 = t_on  # audible start of the bump
        spec = R[sel, a:b].astype(np.float64) ** 2
        cen = (spec * fs[:, None]).sum(axis=0) / np.maximum(spec.sum(axis=0), EPS)
        third = max(1, (b - a) // 3)
        c0, c1 = float(np.median(cen[:third])), float(np.median(cen[-third:]))
        octaves = math.log2(max(c1, 1.0) / max(c0, 1.0))
        sweep = "rising" if octaves >= 0.35 else "falling" if octaves <= -0.35 else "stable"
        ev = {"t": t0, "t_peak": tp, "t_end": t1, "duration": t1 - t0, "rise_s": rise, "fall_s": float(t1 - tp),
              "excess_db": peak_excess, "level_db": float(env_db[pk]), "centroid_start_hz": c0, "centroid_end_hz": c1,
              "centroid_hz": float(np.median(cen)), "sweep": sweep, "sweep_octaves": octaves, "attack": attack}
        tot = Pfull[:, a:b].sum(axis=1)
        e_tot = float(tot[f >= 20].sum())
        ev["bands"] = {name: float(tot[(f >= lo) & (f < hi)].sum() / max(e_tot, EPS)) for name, lo, hi in BANDS3}
        if stereo:
            pl, pr = PL[sel, a:b].sum(axis=0), PR[sel, a:b].sum(axis=0)
            pan = (pr - pl) / np.maximum(pr + pl, EPS)
            ev["pan_start"], ev["pan_end"] = float(np.median(pan[:third])), float(np.median(pan[-third:]))
        slow = rise >= 0.07 and not near
        if slow and rise >= 0.6 and ev["fall_s"] <= 0.35 * rise:
            ev["kind"] = "riser"
            why = (f"sustained noise that swells for {rise:.2f} s (+{peak_excess:.0f} dB) then falls back in {ev['fall_s']:.2f} s")
        elif slow:
            ev["kind"] = "whoosh"
            why = (f"noise bump of +{peak_excess:.0f} dB over {t1 - t0:.2f} s, rising in {1000 * rise:.0f} ms without a sharp attack")
        else:
            ev["kind"] = "noise-burst"
            why = (f"broadband noise of +{peak_excess:.0f} dB for {t1 - t0:.2f} s, starting abruptly "
                   f"(rise {1000 * rise:.0f} ms" + (", attack detected at the start" if near else "") + ")")
        why += f"; noise centroid {fmt_hz(c0)} → {fmt_hz(c1)} ({sweep})"
        if stereo and abs(ev["pan_end"] - ev["pan_start"]) >= 0.25:
            why += f"; moves {'to the right' if ev['pan_end'] > ev['pan_start'] else 'to the left'}"
        ev["why"] = why
        ev["salience"] = float(min(1.0, peak_excess / 16.0))
        out.append(ev)
    return out


def trend_events(tr: Track, measured: list[dict]) -> list[dict]:
    """Continuous rises (risers): level of a band that climbs steadily for at least 0.7 s.

    We test windows of 0.8 to 5 s on the low / mid / high level (smoothed over 120 ms); a window is
    kept if the fitted line explains the curve well (R² ≥ 0.8), if each quarter of the window rises (which
    rules out level steps: an instrument coming in, a restart) and if the total gain exceeds 8 dB.
    """
    import numpy as np
    from scipy.ndimage import gaussian_filter1d

    P = tr.stft("a").astype(np.float64) ** 2
    f = tr.freqs("a")
    rate = tr.rate("a")
    n = P.shape[1]
    if n < int(1.0 * rate):
        return []
    scale = 2.0 / (np.hanning(tr.nfft_a).sum() ** 2)
    dec = max(1, int(round(rate / 50.0)))  # curves at ~50 points per second
    tot = P[f >= 20].sum(axis=0)
    cen = (P * f[:, None]).sum(axis=0) / np.maximum(tot, EPS)
    curves, fine = {}, {}
    for name, lo, hi in BANDS3:
        e = P[(f >= lo) & (f < hi)].sum(axis=0) * scale
        # smoothing done on the dB curve, not on the power: smoothing the power spreads each strong attack
        # backward and fabricates a fake half-second ramp before it
        level = pdb(gaussian_filter1d(e, 0.015 * rate))
        curves[name] = gaussian_filter1d(level, 0.12 * rate)[::dec]
        fine[name] = gaussian_filter1d(level, 0.04 * rate)[::dec]  # lightly smoothed: to check that it really rises
    lcen = np.log2(np.maximum(gaussian_filter1d(cen, 0.12 * rate), 20.0))[::dec]
    r2 = rate / dec
    m = len(lcen)
    tt = np.arange(m) / r2
    floor = max(float(max(c.max() for c in curves.values())) - 60.0, -85.0)
    cands = []
    for W in (0.8, 1.2, 1.8, 2.6, 3.6, 5.0):
        w = int(W * r2)
        if w < 8 or w >= m:
            continue
        x = tt[:w] - tt[:w].mean()
        sxx = float((x ** 2).sum())
        for name, c in fine.items():
            # all tests run on the lightly smoothed curve (40 ms): with long smoothing, a simple level
            # step becomes a half-second ramp and would pass for a rise in a short window
            for a in range(0, m - w, max(1, int(0.08 * r2))):
                y = c[a:a + w]
                if y[-1] < floor + 6:
                    continue
                ym = y.mean()
                slope = float((x * (y - ym)).sum() / sxx)
                gain = slope * W
                if gain < 8.0:
                    continue
                res = y - (ym + slope * x)
                syy = float(((y - ym) ** 2).sum())
                r2_ = 1.0 - float((res ** 2).sum()) / syy if syy > 0 else 0.0
                if r2_ < 0.8:
                    continue
                # a staircase step also fits a line: we require each quarter of the window to rise…
                q = [float(np.median(y[i * w // 4:(i + 1) * w // 4])) for i in range(4)]
                g_ = q[3] - q[0]
                if g_ <= 0 or min(q[1] - q[0], q[2] - q[1], q[3] - q[2]) < 0.12 * g_:
                    continue
                # … and that two plateaus (best split) do not explain the curve as well as the line
                c1 = np.cumsum(y)
                c2 = np.cumsum(y ** 2)
                ks = np.arange(max(2, w // 8), w - max(2, w // 8))
                ss_l = c2[ks - 1] - c1[ks - 1] ** 2 / ks
                ss_r = (c2[-1] - c2[ks - 1]) - (c1[-1] - c1[ks - 1]) ** 2 / (w - ks)
                if float((ss_l + ss_r).min()) <= 1.5 * float((res ** 2).sum()):
                    continue
                # … and that the lightly smoothed curve rises almost all the time (rank correlation with time):
                # two noise bursts in a row do not make a rise
                rk = np.argsort(np.argsort(y))
                rho = float(np.corrcoef(rk, np.arange(w))[0, 1])
                if rho < 0.8:
                    continue
                cands.append({"a": a, "b": a + w, "band": name, "gain": gain, "r2": r2_, "rho": rho,
                              "score": gain * r2_ * math.sqrt(W)})
    cands.sort(key=lambda c: -c["score"])
    kept = []
    for c in cands:
        if all(c["b"] <= k["a"] or c["a"] >= k["b"] for k in kept):
            kept.append(c)
    out = []
    names = {"low": "low", "mid": "mid", "high": "high"}
    for c in kept:
        t0, t1 = c["a"] / r2, c["b"] / r2
        if t0 < 0.15 and curves[c["band"]][c["a"]] < floor + 10:
            continue  # this is the track's fade-in, described elsewhere
        c0, c1 = float(2 ** lcen[c["a"]]), float(2 ** lcen[c["b"] - 1])
        after = min(m - 1, c["b"] + int(0.2 * r2))
        drop = float(curves[c["band"]][c["b"] - 1] - curves[c["band"]][after])
        hit = [mm for mm in measured if t1 - 0.12 <= mm["t"] <= t1 + 0.2 and mm["rise_db"] >= 8.0]
        ending = ("ends on a strong hit" if hit else "falls back right away" if drop >= 5 else
                  "leads into a level that stays high")
        ev = {"t": t0, "t_end": t1, "t_peak": t1, "duration": t1 - t0, "kind": "riser", "band": c["band"],
              "gain_db": c["gain"], "fit_r2": c["r2"], "centroid_start_hz": c0, "centroid_end_hz": c1,
              "centroid_hz": 0.5 * (c0 + c1), "level_db": float(curves[c["band"]][c["b"] - 1]),
              "salience": float(min(1.0, c["gain"] / 20.0)),
              "why": (f"the {names[c['band']]} level rises steadily by +{c['gain']:.0f} dB in {t1 - t0:.1f} s "
                      f"(R² {c['r2']:.2f}, monotonicity {c['rho']:.2f}), centroid {fmt_hz(c0)} → {fmt_hz(c1)}; {ending}")}
        tot_seg = P[:, int(t0 * rate): int(t1 * rate)].sum(axis=1)
        e_tot = float(tot_seg[f >= 20].sum())
        ev["bands"] = {name: float(tot_seg[(f >= lo) & (f < hi)].sum() / max(e_tot, EPS)) for name, lo, hi in BANDS3}
        out.append(ev)
    return out


def dip_events(tr: Track, silent: list[dict], fade: dict) -> list[dict]:
    """Dips: the level falls at least 9 dB below its usual level for more than 0.1 s, without going to silence."""
    import numpy as np
    from scipy.ndimage import median_filter, uniform_filter1d

    t, lv = level_curve(tr, win_s=0.05, hop_s=0.01)
    if lv.size < 50:
        return []
    sm = uniform_filter1d(lv, size=5)
    size = max(5, int(min(4.0, tr.duration * 0.8) / 0.01))
    med = median_filter(sm, size=size, mode="nearest")
    lo_t = (fade.get("fade_in") or {}).get("t1", 0.0)
    hi_t = (fade.get("fade_out") or {}).get("t0", tr.duration)
    mask = (sm <= med - 9.0) & (med > -50.0) & (t >= lo_t) & (t <= hi_t)
    for s in silent:
        mask &= ~((t >= s["t0"] - 0.02) & (t <= s["t1"] + 0.02))
    P = tr.stft("a").astype(np.float64) ** 2
    f = tr.freqs("a")
    rate = tr.rate("a")
    out = []
    for a, b in _regions(mask, min_len=10, max_gap=3):
        t0, t1 = float(t[a]), float(t[b - 1] + 0.01)
        depth = float((med[a:b] - sm[a:b]).max())
        after = sm[b: b + 30]  # the following 0.3 s
        if after.size < 5 or float(after.mean()) < float(sm[a:b].mean()) + 6.0:
            continue  # the level does not come back up: it is the end of a passage (described by the sections), not a hole
        ja, jb = int(t0 * rate), max(int(t0 * rate) + 1, int(t1 * rate))
        ra, rb = max(0, ja - int(0.4 * rate)), ja
        drops = {}
        for name, lo, hi in BANDS3:
            m_ = (f >= lo) & (f < hi)
            inside = float(P[m_, ja:jb].sum(axis=0).mean()) if jb > ja else 0.0
            before = float(P[m_, ra:rb].sum(axis=0).mean()) if rb > ra else 0.0
            drops[name] = float(pdb(inside) - pdb(before)) if before > 0 else 0.0
        worst = min(drops, key=drops.get)
        names = {"low": "the low end", "mid": "the mids", "high": "the highs"}
        out.append({"t": t0, "t_end": t1, "duration": t1 - t0, "kind": "break", "depth_db": depth,
                    "level_db": float(sm[a:b].min()), "band_drop_db": {k: round(v, 1) for k, v in drops.items()},
                    "salience": float(min(1.0, depth / 20.0)),
                    "why": (f"the level falls {depth:.0f} dB below its usual level for {t1 - t0:.2f} s "
                            f"(mostly {names[worst]}: {drops[worst]:+.0f} dB) without going all the way to silence")})
    return out


# --------------------------------------------------------------------------
# Classification of attacks and final list
# --------------------------------------------------------------------------


def _pitch_of(ev: dict) -> dict | None:
    parts = ev.get("_partials") or []
    if not parts:
        return None
    hz = parts[0][0]
    n = note_of(hz)
    if not n:
        return None
    n["partials_hz"] = [round(p[0], 1) for p in parts[:4]]
    return n


def classify_onset(e: dict, structural: bool) -> tuple[str, str]:
    """Heuristic type of an isolated or structural attack, with the reason (measurements cited)."""
    b = e["bands"]
    c = e["centroid_hz"]
    dec = e.get("decay_s") or 0.0
    rise = e["rise_db"]
    low6 = e["bands6"]["sub"] + e["bands6"]["bass"]
    facts = (f"jump of +{rise:.0f} dB above the background, centroid {fmt_hz(c)}, "
             f"low {100 * b['low']:.0f}% / mid {100 * b['mid']:.0f}% / high {100 * b['high']:.0f}%, "
             f"decay {1000 * dec:.0f} ms" + (" (cut off by the next attack)" if e.get("decay_truncated") else ""))
    if low6 >= 0.8 and c < 260 and dec >= 0.3:
        return "sub-drop", f"energy almost entirely below 250 Hz ({100 * low6:.0f}%) that holds for {dec:.2f} s; {facts}"
    if structural and rise >= 9.0:
        return "impact", f"strong hit that opens a passage; {facts}"
    if e.get("tonality", 0) >= 0.7 and e.get("sustain_ratio", 0) >= 0.3 and c >= 350 and dec >= 0.08 and b["low"] < 0.5:
        p = _pitch_of(e)
        note = f", main spectral line {fmt_hz(p['hz'])} ({p['note']})" if p else ""
        return "tonal/chime", (f"sound with clean spectral lines (the 4 main lines carry {100 * e['tonality']:.0f}% of the added "
                               f"energy) that holds after the attack{note}; {facts}")
    if dec <= 0.07 and c >= 1800 and b["low"] <= 0.25:
        return "click/tick", f"short, high transient; {facts}"
    if rise >= 6.0:
        where = "low" if b["low"] >= 0.5 else "broadband" if e["f90_hz"] / max(e["f10_hz"], 20.0) >= 30 else "mid"
        return "impact", f"clean {where} hit; {facts}"
    if e["voice"] == "kick":
        return "impact", f"moderate low hit; {facts}"
    if e["voice"] == "hat" or (c >= 3000 and dec <= 0.12):
        return "click/tick", f"high transient; {facts}"
    if e.get("tonality", 0) >= 0.6 and c >= 350:
        p = _pitch_of(e)
        note = f"; main spectral line {fmt_hz(p['hz'])} ({p['note']})" if p else ""
        return "tonal/chime", f"rather tonal attack{note}; {facts}"
    return "impact", f"moderate mid attack; {facts}"


def build_events(tr: Track, measured: list[dict], tempo: dict, bars: dict, sustained: list[dict], silent: list[dict],
                 section_starts: list[float], cuts: list[float], transitions: list[tuple[float, float]]) -> list[dict]:
    """Final list of salient events, in time order.

    Hits of the recurring rhythmic pattern are not in it (they are described by `percussion` and listed
    in `onsets`): we keep what is isolated, structural, sustained or silent, that is, what an editor
    would have placed by hand or what structures the music.
    """
    import numpy as np

    t_lv, lv = level_curve(tr, win_s=0.05, hop_s=0.01)
    typical = float(np.median(lv[lv > -70])) if np.any(lv > -70) else -70.0
    by_voice: dict = {}
    for e in measured:
        by_voice.setdefault(e["voice"], []).append(e["rise_db"])
    def quiet_before(e):
        i0 = int(max(0, (e["t"] - 0.35) / 0.01))
        i1 = int(max(1, (e["t"] - 0.05) / 0.01))
        before = float(np.mean(lv[i0:i1])) if i1 > i0 and i1 <= lv.size else typical
        return before <= typical - 7.0

    quiet = [quiet_before(e) for e in measured]
    # in a sparse track (clicks separated by silence), every attack comes out of calm: the criterion says nothing
    quiet_is_rare = (sum(quiet) / max(1, len(quiet))) <= 0.35
    events = []
    for e, q in zip(measured, quiet):
        pos = e.get("pos")
        on_grid = bool(pos and pos["on_grid"])
        in_pattern = on_grid and e.get("pattern_prob", 0.0) >= 0.35
        recurrent = on_grid and e.get("timbre_novelty", 1.0) <= 0.5 and e["voice"] in ("kick", "snare/clap", "hat")
        # structural: opens a section, or bursts out after a clearly quieter passage
        after_quiet = q and quiet_is_rare
        opens = any(abs(e["t"] - s) <= 0.07 for s in section_starts)
        structural = e["rise_db"] >= 9.0 and (after_quiet or opens)
        e["role"] = "structural" if structural else "pattern" if (in_pattern or recurrent) else "isolated"
        salience = float(np.clip(0.6 * min(1.0, e["rise_db"] / 12.0) + 0.4 * min(1.0, e["strength"]), 0.0, 1.0))
        e["salience"] = salience
        if e["role"] == "pattern":
            continue
        keep = (structural or e["rise_db"] >= 6.0 or (not on_grid and e["rise_db"] >= 5.0)
                or (e["strength"] >= 0.6 and e["rise_db"] >= 3.5))
        if not keep:
            continue
        soft = (e.get("attack_ms") or 0.0) >= 20.0
        if soft and not structural and any(s["kind"] in ("whoosh", "riser") and s["t"] - 0.15 <= e["t"] <= s.get("t_peak", s["t_end"])
                                           for s in sustained):
            continue  # slow attack at the foot of a whoosh or a riser: it is that sound, not a hit
        kind, why = classify_onset(e, structural)
        if pos:
            where = f"bar {pos['bar']}, beat {pos['beat']:g}"
            why += (f"; {where}, on the grid" if on_grid else
                    f"; off the grid ({pos['dev_ms']:+.0f} ms from the nearest sixteenth note, near {where})")
            why += (" but outside the repeated pattern" if on_grid and not structural else "")
        ev = {"t": e["t"], "frame": e["frame"], "t_end": e["t"] + (e.get("decay_s") or 0.0),
              "duration": e.get("decay_s") or 0.0, "kind": kind, "role": e["role"], "salience": salience,
              "strength_db": e["rise_db"], "level_db": e["level_db"], "bands": e["bands"], "centroid_hz": e["centroid_hz"],
              "attack_ms": e.get("attack_ms"), "decay_ms": 1000.0 * (e.get("decay_s") or 0.0),
              "decay_truncated": e.get("decay_truncated", False), "pan": e.get("pan", 0.0),
              "tonality": e.get("tonality", 0.0), "on_grid": on_grid, "why": why}
        if pos:
            ev["position"] = {"bar": pos["bar"], "beat": pos["beat"], "dev_ms": pos["dev_ms"]}
        if kind == "tonal/chime":
            ev["pitch"] = _pitch_of(e)
        events.append(ev)
    for s in sustained:
        ev = {"t": s["t"], "frame": tr.frame_of(s["t"]), "t_end": s["t_end"], "duration": s["duration"], "kind": s["kind"],
              "role": "sustained", "salience": s.get("salience", 0.5), "level_db": s.get("level_db"),
              "bands": s.get("bands"), "centroid_hz": s.get("centroid_hz"), "why": s["why"]}
        for k in ("t_peak", "rise_s", "fall_s", "excess_db", "centroid_start_hz", "centroid_end_hz", "sweep", "pan_start",
                  "pan_end", "gain_db", "band", "depth_db", "band_drop_db"):
            if k in s:
                ev[k] = s[k]
        if "t_peak" in s:
            ev["frame_peak"] = tr.frame_of(s["t_peak"])
        ev["frame_end"] = tr.frame_of(max(s["t"], s["t_end"] - 1e-4))
        pos = position_of(s["t"], tempo, bars)
        if pos:
            ev["position"] = {"bar": pos["bar"], "beat": pos["beat"], "dev_ms": pos["dev_ms"]}
        events.append(ev)
    for s in silent:
        events.append({"t": s["t0"], "frame": tr.frame_of(s["t0"]), "t_end": s["t1"], "frame_end": tr.frame_of(max(s["t0"], s["t1"] - 1e-4)),
                       "duration": s["duration"], "kind": "silence", "role": "silence", "salience": 0.3,
                       "level_db": s["level_db"],
                       "why": (f"level below {s['threshold_db']:.0f} dBFS for {s['duration']:.2f} s"
                               + (" (digital silence)" if s["digital"] else ""))})
    events.sort(key=lambda ev: (ev["t"], ev["kind"]))
    # link with the picture: cut or visual transition within 3 frames
    marks = [("cut", c, c) for c in cuts] + [("transition", a, b) for a, b in transitions]
    for i, ev in enumerate(events):
        ev["id"] = f"e{i + 1:02d}"
        best = None
        for typ, a, b in marks:
            d = 0.0 if a <= ev["t"] <= b else (ev["t"] - a if ev["t"] < a else ev["t"] - b)
            df = d * tr.fps
            if abs(df) <= 3.0 and (best is None or abs(df) < abs(best["delta_frames"])):
                best = {"type": typ, "frame": tr.frame_of(a), "delta_frames": round(df, 1)}
        if best:
            ev["near_visual"] = best
    return events
