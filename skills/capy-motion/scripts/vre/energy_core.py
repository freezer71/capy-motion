# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.26", "opencv-python-headless>=4.9"]
# ///
"""Energy profile of a video — what makes it "go fast" or "feel alive", regardless of what it shows.

Two videos can have the same cutting, the same camera and the same tempo, and not give the same impression:
one teems (media playing in every box, counters, pieces, sparks), the other walks through still pictures.
This file measures that, sequence by sequence and second by second, directly on the video file:

  activity          mean change from one frame to the next (0-255): camera included
  inner_life        change that remains once the camera motion is removed (0-255): what moves INSIDE the frame
  live_area         share of the frame that changes apart from the camera motion (%)
  bursts_per_s      activity peaks per second: the rate of visual events
  held_frame        share of almost still frames (%)
  attacks_per_s     sound attacks per second
  level_db          mean sound level (dBFS)
  brightness        share of the sound energy above 250 Hz (%): a dull or a present sound

Besides the means, `cue_sheet()` says WHEN: the visual key moments frame by frame, the sound attacks with their
strength, the calm ranges. This cue sheet is what is given to whoever makes another video; the numeric comparison
(`compare`, `compare_time`) stays at review, so that the video is not tuned to the counter.

Standalone (numpy, OpenCV, and ffmpeg for the sound). Usage:

    uv run check_energy.py my_video.mp4                     # measures, and compares to target.json if it is next to it
    uv run check_energy.py my_video.mp4 --target target.json
    uv run check_energy.py reference.mp4 --write target.json --sequences "0-58,59-160,…"
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

FORMAT = "vre.energy/3"
METRICS = [("activity", "activity", 1, 0.4), ("inner_life", "inner life", 2, 0.15), ("live_area", "live area %", 1, 1.0), ("bursts_per_s", "bursts/s", 1, 0.4),
           ("held_frame", "held frame %", 0, 6.0), ("attacks_per_s", "sound attacks/s", 1, 0.6), ("level_db", "sound level dB", 1, None), ("brightness", "sound brightness %", 1, 2.0)]


def measure(path, width: int = 480):
    """Frame-by-frame signals. Returns a dict of lists of the same length (one value per video frame)."""
    import cv2
    import numpy as np

    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    act, resid, alive, changed = [], [], [], []
    prev = None
    while True:
        ok, im = cap.read()
        if not ok:
            break
        h = int(round(im.shape[0] * width / im.shape[1]))
        g = cv2.cvtColor(cv2.resize(im, (width, h), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        if prev is None:
            act.append(0.0), resid.append(float("nan")), alive.append(float("nan")), changed.append(0.0)
        else:
            d = cv2.absdiff(g, prev)
            act.append(float(d.mean()))
            changed.append(float((d > 12).mean() * 100))  # share of the frame that changes at this frame, camera included
            r = a = float("nan")
            pts = cv2.goodFeaturesToTrack(prev, 400, 0.01, 6)
            if pts is not None and len(pts) >= 12:
                nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, g, pts, None, winSize=(21, 21), maxLevel=3)
                good = st.ravel() == 1
                if good.sum() >= 12:
                    M, inl = cv2.estimateAffinePartial2D(pts[good], nxt[good], method=cv2.RANSAC, ransacReprojThreshold=2.0)
                    if M is not None and inl is not None and inl.mean() > 0.35:
                        warped = cv2.warpAffine(prev, M, (width, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                        valid = cv2.warpAffine(np.full((h, width), 255, np.uint8), M, (width, h), flags=cv2.INTER_NEAREST) > 0
                        valid[:6], valid[-6:], valid[:, :6], valid[:, -6:] = False, False, False, False
                        if valid.mean() > 0.5:
                            # a slight blur absorbs the one-pixel realignment error, which is not life
                            rd = cv2.absdiff(cv2.GaussianBlur(g, (0, 0), 1.5), cv2.GaussianBlur(warped, (0, 0), 1.5))[valid]
                            r, a = float(rd.mean()), float((rd > 10).mean() * 100)
            resid.append(r), alive.append(a)
        prev = g
    cap.release()
    n = len(act)
    out = {"fps": float(fps), "n_frames": n, "activity": act, "inner_life": resid, "live_area": alive, "changed_share": changed}
    # ---- sound
    rms = [float("nan")] * n
    onset = [0] * n
    onset_db = [None] * n  # strength of the strongest attack in the frame, in dB above the median sound level
    bright = [float("nan")] * n
    try:
        raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "22050", "-f", "f32le", "-"], stdout=subprocess.PIPE).stdout
        x = np.frombuffer(raw, dtype=np.float32)
    except Exception:
        x = np.zeros(0, np.float32)
    if len(x) > 4096:
        sr, win, hop = 22050, 1024, 256
        nh = 1 + (len(x) - win) // hop
        idx = np.arange(win)[None, :] + hop * np.arange(nh)[:, None]
        S = np.abs(np.fft.rfft(x[idx] * np.hanning(win)[None, :], axis=1)) ** 2
        freqs = np.fft.rfftfreq(win, 1 / sr)
        tot = S.sum(axis=1) + 1e-12
        hi = S[:, freqs >= 250].sum(axis=1)
        logS = np.log1p(1000 * np.sqrt(S))
        flux = np.maximum(0, np.diff(logS, axis=0)).sum(axis=1)
        flux = np.concatenate([[0], flux])
        k = int(0.5 * sr / hop)
        local = np.convolve(flux, np.ones(k) / k, mode="same") + 1e-9
        peak = np.zeros(nh, bool)
        for i in range(3, nh - 3):
            if flux[i] > 1.6 * local[i] and flux[i] > 0.25 * flux.max() * 0.2 and flux[i] == flux[i - 3:i + 4].max():
                peak[i] = True
        t_h = (np.arange(nh) * hop + win / 2) / sr
        ref = float(np.median(tot[tot > 1e-9])) if (tot > 1e-9).any() else 1.0
        # detection works on a log scale (a faint tick counts as much as an impact): the strength, on the other hand, is linear
        strength = np.array([10 * np.log10(tot[i:i + 4].max() / ref + 1e-12) for i in range(nh)])
        for f in range(n):
            sel = (t_h >= f / fps) & (t_h < (f + 1) / fps)
            if sel.any():
                rms[f] = float(10 * np.log10(tot[sel].mean() / (win * (np.hanning(win) ** 2).sum()) * 2 + 1e-12))
                bright[f] = float(100 * hi[sel].sum() / tot[sel].sum())
                onset[f] = int(peak[sel].sum())
                if peak[sel].any():
                    onset_db[f] = round(float(strength[sel][peak[sel]].max()), 1)
    out.update(level_db=rms, attacks=onset, attacks_db=onset_db, brightness=bright)
    return out


def strong_moments(m):
    """Visual key moments of the whole video: {frame: strength}, the strength being the activity relative to the median."""
    import numpy as np

    if "_strong" in m:
        return m["_strong"]
    whole = np.array(m["activity"], float)
    med = float(np.median(whole[whole > 0])) if (whole > 0).any() else 1.0
    out = {}
    for i in range(1, len(whole)):
        nxt = whole[i + 1] if i + 1 < len(whole) else 0.0
        if whole[i] > 1.5 * med and whole[i] >= whole[i - 1] and whole[i] > nxt and whole[i] > 1.35 * np.median(whole[max(0, i - 6):i + 7]):
            out[i] = round(float(whole[i] / med), 1)
    m["_strong"] = out
    return out


def _stats(m, a, b):
    import numpy as np

    fps = m["fps"]
    a, b = max(0, int(a)), min(m["n_frames"] - 1, int(b))
    dur = (b - a + 1) / fps
    act = np.array(m["activity"][a:b + 1], float)
    res, srf = np.array(m["inner_life"][a:b + 1], float), np.array(m["live_area"][a:b + 1], float)
    # bounds included: a key moment on the first or the last frame of a range counts in that range
    bursts = sum(1 for i in strong_moments(m) if a <= i <= b)
    nm = lambda v: None if np.all(np.isnan(v)) else round(float(np.nanmean(v)), 2)
    lvl = np.array(m["level_db"][a:b + 1], float)
    return {"from": a, "to": b, "duration_s": round(dur, 2), "activity": round(float(act.mean()), 2), "inner_life": nm(res), "live_area": nm(srf),
            "bursts_per_s": round(bursts / dur, 2), "held_frame": round(float((act < 0.5).mean() * 100), 1),
            "attacks_per_s": round(sum(m["attacks"][a:b + 1]) / dur, 2),
            "level_db": None if np.all(np.isnan(lvl)) else round(float(10 * np.log10(np.nanmean(10 ** (lvl / 10)))), 1), "brightness": nm(np.array(m["brightness"][a:b + 1], float))}


def cue_sheet(m, sequences=None):
    """What the video does, and when: visual key moments, sound attacks and their strength, calm ranges."""
    import numpy as np

    n, fps = m["n_frames"], m["fps"]
    seq_of = lambda f: next((k for k, (a, b, _) in enumerate(sequences or [], 1) if a <= f <= b), None)
    pc = m.get("changed_share") or []
    strong = [{"image": i, "strength": v, "share_of_frame": round(pc[i], 1) if i < len(pc) else None, "sequence": seq_of(i)} for i, v in sorted(strong_moments(m).items())]
    dbs = [d for d in m.get("attacks_db") or [] if d is not None]
    hi, lo = (float(np.percentile(dbs, 67)), float(np.percentile(dbs, 33))) if dbs else (0.0, 0.0)
    att = [{"image": f, "level_db": d, "strength": "strong" if d >= hi else "weak" if d < lo else "medium", "sequence": seq_of(f)}
           for f, d in enumerate(m.get("attacks_db") or []) if d is not None]
    act = np.array(m["activity"], float)
    calm, start = [], None
    for i in range(1, n + 1):
        still = i < n and act[i] < 0.5
        if still and start is None:
            start = i
        if not still and start is not None:
            if i - start >= 3:
                calm.append({"from": start, "to": i - 1})
            start = None
    life = np.array(m["inner_life"], float)
    mean = float(np.nanmean(life)) if not np.all(np.isnan(life)) else 0.0
    k = int(round(fps))
    secs = []
    for s0 in range(0, n, k):
        a, b = s0, min(n, s0 + k) - 1
        v = life[a:b + 1]
        r = None if np.all(np.isnan(v)) or mean <= 0 else float(np.nanmean(v)) / mean
        secs.append({"second": s0 // k, "from": a, "to": b, "life_in_frame": None if r is None else ("strong" if r > 1.3 else "calm" if r < 0.7 else "medium"),
                     "ratio_to_mean": None if r is None else round(r, 2), "key_moments": [x["image"] for x in strong if a <= x["image"] <= b],
                     "sound_attacks": sum(m["attacks"][a:b + 1]), "strong_attacks": [x["image"] for x in att if a <= x["image"] <= b and x["strength"] == "strong"]})
    return {"key_moments": strong, "sound_attacks": att, "calm_ranges": calm, "per_second": secs,
            "reading": "key_moments: frames where the picture changes at once (entry, spark, cut, camera jolt), strength = activity relative to the video's median, "
                       "share_of_frame = share of the screen that changes at that frame, in %; "
                       "life_in_frame: what moves apart from the camera motion, relative to the video's mean; calm_ranges: at least three almost still frames"}


def compare_time(target, m, tol=2, band=0.4):
    """Similarity over time: second by second, and key moments found. The instants are scaled to the duration of `m`."""
    import numpy as np

    n, nt, fps_t = m["n_frames"], target["images"], target["fps"]
    k = int(round(fps_t))
    sc = n / nt
    out = {"per_second": {}, "tolerance_frames": max(tol, int(round(tol * sc))), "band": band}
    secs = target.get("per_second") or []
    got = [_stats(m, int(round(s["second"] * k * sc)), max(int(round(s["second"] * k * sc)), int(round((s["second"] + 1) * k * sc)) - 1)) for s in secs]
    for key in ("activity", "inner_life", "live_area", "attacks_per_s", "level_db"):
        a = np.array([np.nan if s.get(key) is None else s[key] for s in secs], float)
        b = np.array([np.nan if g.get(key) is None else g[key] for g in got], float)
        ok = ~np.isnan(a) & ~np.isnan(b)
        if ok.sum() < 3:
            continue
        corr = float(np.corrcoef(a[ok], b[ok])[0, 1]) if a[ok].std() > 0 and b[ok].std() > 0 else None
        out_band = [] if key == "level_db" else [int(secs[i]["second"]) for i in np.where(ok)[0] if abs(a[i]) > 0.05 * np.nanmax(np.abs(a)) and not (1 - band <= b[i] / a[i] <= 1 + band)]
        out["per_second"][key] = {"target_mean": round(float(a[ok].mean()), 2), "measured_mean": round(float(b[ok].mean()), 2),
                                  "similarity": None if corr is None else round(corr, 2), "seconds_out_of_band": out_band}
    ref = [x["image"] for x in (target.get("cue_sheet") or {}).get("key_moments") or []]
    mine = sorted(strong_moments(m))
    t = out["tolerance_frames"]
    found = [f for f in ref if any(abs(f * sc - g) <= t for g in mine)]
    mpc = m.get("changed_share") or []
    rpc = {x["image"]: x.get("share_of_frame") for x in (target.get("cue_sheet") or {}).get("key_moments") or []}
    out["key_moment_magnitude"] = [{"image": f, "share_of_frame_target": rpc.get(f), "share_of_frame_measured": round(max(mpc[max(0, int(round(f * sc)) - t):int(round(f * sc)) + t + 1] or [0]), 1)} for f in ref]
    out["key_moments"] = {"reference": len(ref), "found": len(found), "missed": [f for f in ref if f not in found],
                          "extra": [g for g in mine if not any(abs(f * sc - g) <= t for f in ref)], "measured": len(mine)}
    # Where: the ranges to put into words for whoever makes the video ("from f100 to f160 the picture stops"), rather than a total per sequence.
    act = np.asarray(m["activity"], float)
    calm = [(int(round(c["from"] * sc)), int(round(c["to"] * sc))) for c in (target.get("cue_sheet") or {}).get("calm_ranges") or []]
    stops, i = [], 0
    while i < n:
        if act[i] < 0.5:
            j = i
            while j + 1 < n and act[j + 1] < 0.5:
                j += 1
            if j - i + 1 >= 3 and not any(a - t <= i and j <= b + t for a, b in calm):
                stops.append({"from": i, "to": j})
            i = j + 1
        else:
            i += 1
    out["freezes"] = stops
    out["reference_freezes"] = [{"from": a, "to": b} for a, b in calm]
    spans = []
    for s, g in zip(secs, got):
        a, b = s.get("activity"), g.get("activity")
        if not a or b is None or max(a, b) < 0.4:
            continue
        r = (b + 1e-6) / (a + 1e-6)
        direction = "less" if r < 0.67 else "more" if r > 1.5 else None
        if direction is None:
            continue
        f = round(1 / r if direction == "less" else r, 1)
        if spans and spans[-1]["direction"] == direction and spans[-1]["to"] + 1 >= g["from"]:
            spans[-1].update(to=g["to"], factor_min=min(spans[-1]["factor_min"], f), factor_max=max(spans[-1]["factor_max"], f))
        else:
            spans.append({"from": g["from"], "to": g["to"], "direction": direction, "factor_min": f, "factor_max": f})
    out["gap_ranges"] = spans
    return out


def time_report(tc):
    L = ["over time — measured mean / reference, second-by-second similarity (1 = same profile), seconds outside ± %d%%" % round(100 * tc["band"])]
    lab = {k: l for k, l, _, _ in METRICS} | {"attacks_per_s": "sound attacks/s"}
    for key, v in tc["per_second"].items():
        r = "—" if v["similarity"] is None else f"{v['similarity']:.2f}"
        L.append(f"  {lab.get(key, key):<20}{v['measured_mean']:>8g} / {v['target_mean']:<8g} similarity {r:<6}" + (f" out of band: {v['seconds_out_of_band']}" if v["seconds_out_of_band"] else ""))
    tf = tc["key_moments"]
    if tf["reference"]:
        L.append(f"key moments — {tf['found']} of {tf['reference']} found within ± {tc['tolerance_frames']} frames; {len(tf['extra'])} extra")
        if tf["missed"]:
            amp = {x["image"]: x for x in tc.get("key_moment_magnitude") or []}
            L.append("  missed (reference frame: share of the screen that changes, measured vs reference): "
                     + ", ".join(f"f{f}: {amp[f]['share_of_frame_measured']:g}% vs {amp[f]['share_of_frame_target']:g}%" if f in amp and amp[f].get("share_of_frame_target") is not None else f"f{f}" for f in tf["missed"]))
        if tf["extra"]:
            L.append(f"  extra (frames of the video): {tf['extra']}")
    if tc.get("freezes") is not None:
        ref = ", ".join(f"f{x['from']} → f{x['to']}" for x in tc.get("reference_freezes") or []) or "none"
        L.append("where the picture stops (3 or more almost still frames; in the reference: " + ref + "): "
                 + (", ".join(f"f{x['from']} → f{x['to']}" for x in tc["freezes"]) or "nowhere"))
    if tc.get("gap_ranges"):
        L.append("where it moves differently from the reference (activity, per second): "
                 + "; ".join(f"f{x['from']} → f{x['to']}: " + (f"{x['factor_min']:g}" if x["factor_min"] == x["factor_max"] else f"{x['factor_min']:g} to {x['factor_max']:g}")
                             + f" times {x['direction']}" for x in tc["gap_ranges"]))
    return "\n".join(L)


def profile(m, sequences=None):
    """`sequences`: list of (from, to, name) in frames; by default six equal parts. The ranges are also kept as a fraction of the duration."""
    n, fps = m["n_frames"], m["fps"]
    if not sequences:
        sequences = [(round(k * n / 6), round((k + 1) * n / 6) - 1, f"part {k + 1}") for k in range(6)]
    seqs = []
    for a, b, name in sequences:
        s = _stats(m, a, b)
        s.update(name=name, start=round(a / n, 4), end=round((b + 1) / n, 4))
        seqs.append(s)
    k = int(round(fps))
    secs = [dict(_stats(m, i, i + k - 1), second=i // k) for i in range(0, n - k + 1, k)]
    return {"format": FORMAT, "fps": round(fps, 3), "images": n, "duration_s": round(n / fps, 3), "overall": _stats(m, 0, n - 1), "sequences": seqs,
            "cue_sheet": cue_sheet(m, sequences),
            "per_second": [{kk: s[kk] for kk in ("second", "activity", "inner_life", "live_area", "attacks_per_s", "level_db")} for s in secs],
            "reading": "inner_life and live_area say what moves inside the frame once the camera is removed; bursts_per_s is the rate of visual events; "
                       "attacks_per_s and brightness say whether the sound is as dense and as present"}


def compare(target, m):
    """Measures video `m` over the same ranges (as a fraction of the duration) as the target. Returns (rows, alerts)."""
    n = m["n_frames"]
    rows, alerts = [], []
    for s in target["sequences"]:
        a, b = int(round(s["start"] * n)), int(round(s["end"] * n)) - 1
        got = _stats(m, a, b)
        row = {"name": s.get("name"), "from": a, "to": b}
        for key, label, nd, floor in METRICS:
            t, g = s.get(key), got.get(key)
            row[key] = {"target": t, "measured": g}
            if t is None or g is None:
                continue
            if key == "level_db":
                if abs(g - t) > 3:
                    alerts.append((abs(g - t) / 3, f"{s.get('name')}: sound level {g:+.1f} dB vs {t:+.1f} dB"))
                continue
            if max(t, g) < (floor or 0):
                continue
            if g <= 0.02 * t:
                alerts.append((50, f"{s.get('name')}: {label} absent ({g} vs {t})"))
                continue
            ratio = (g + 1e-6) / (t + 1e-6)
            row[key]["ratio"] = round(ratio, 2)
            if key == "held_frame":
                if g - t > 8:
                    alerts.append(((g - t) / 8, f"{s.get('name')}: {g:.0f}% held frames vs {t:.0f}% — the video stops where the reference keeps moving"))
            elif ratio < 0.67:
                alerts.append((1 / ratio, f"{s.get('name')}: {label} {1 / ratio:.1f} times weaker ({g} vs {t})"))
            elif ratio > 1.5:
                alerts.append((ratio, f"{s.get('name')}: {label} {ratio:.1f} times stronger ({g} vs {t})"))
        rows.append(row)
    return rows, [a for _, a in sorted(alerts, key=lambda x: -x[0])]


def table(rows):
    L = ["sequence".ljust(34) + "".join(lab[:17].rjust(19) for _, lab, _, _ in METRICS)]
    for r in rows:
        cells = []
        for key, _, nd, _ in METRICS:
            c = r[key]
            cells.append(("—" if c["measured"] is None else f"{c['measured']:g}") + " / " + ("—" if c["target"] is None else f"{c['target']:g}"))
        L.append(str(r["name"])[:32].ljust(34) + "".join(c.rjust(19) for c in cells))
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Energy profile of a video, and comparison to a target (measured / target).")
    ap.add_argument("video")
    ap.add_argument("--target", help="target profile (default: target.json next to this script, if it exists)")
    ap.add_argument("--write", help="writes the profile of this video to this file")
    ap.add_argument("--sequences", help="ranges in frames, \"0-58,59-160,…\" (default: those of the target, or six equal parts)")
    a = ap.parse_args(argv)
    m = measure(a.video)
    seqs = None
    if a.sequences:
        seqs = [(int(x.split("-")[0]), int(x.split("-")[1]), f"f{x}") for x in a.sequences.split(",")]
    target_path = Path(a.target) if a.target else Path(__file__).with_name("target.json")
    if a.write:
        Path(a.write).write_text(json.dumps(profile(m, seqs), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"profile written: {a.write}")
    if target_path.exists() and not (a.write and Path(a.write).resolve() == target_path.resolve()):
        target = json.loads(target_path.read_text(encoding="utf-8"))
        rows, alerts = compare(target, m)
        print(f"energy of {a.video} — measured / target, by sequence")
        print(table(rows))
        print("\n" + ("gaps, from largest to smallest:\n" + "\n".join(f"  - {x}" for x in alerts) if alerts else "no energy gap beyond ± 50%"))
        if target.get("cue_sheet"):
            print("\n" + time_report(compare_time(target, m)))
        return 1 if alerts else 0
    if not a.write:
        print(json.dumps(profile(m, seqs)["sequences"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
