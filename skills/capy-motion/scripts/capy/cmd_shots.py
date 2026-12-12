"""`capy shots`: frame-by-frame signals, hard cuts, transitions, holds, shots and segments.

Vocabulary (the same throughout the skill):
- cut (`cuts`)          : a one-frame discontinuity between two shots.
- transition            : a burst of global change over several frames (whip pan, zoom, fade…).
- hold (`holds`)        : the frame is held (no or little change): it is the "finished" state of a scene.
- move (`moves`)        : an interval where something moves (local = one element, global = the whole frame).
- shot (`shots`)        : what lies between two hard cuts.
- segment (`segments`)  : what lies between two cuts OR two global transitions. In a motion design piece
                          made as a long take there is almost no cut: the segments are what counts.
"""
from __future__ import annotations

from .common import Workdir, add_workdir, info, tc


def register(sub):
    p = sub.add_parser("shots", help="cuts, transitions, holds, shots and segments → data/shots.json")
    add_workdir(p)
    p.add_argument("--cut-ratio", type=float, default=3.0, help="peak/neighborhood ratio to declare a cut (default 3.0)")
    p.add_argument("--cut-min", type=float, default=12.0, help="minimum content score of a cut (default 12)")
    p.add_argument("--cut-area", type=float, default=0.45, help="minimum share of the frame that must change for a cut (default 0.45)")
    p.add_argument("--burst-ratio", type=float, default=3.0, help="ratio to the background level for a transition (default 3.0)")
    p.set_defaults(func=cmd_shots)


def compute_signals(video, width: int = 320):
    """Per-frame measurements, on a downscaled version: change, histogram, sharpness, light, saturation."""
    import cv2
    import numpy as np

    n = video.n
    sig = {k: np.zeros(n, dtype=np.float64) for k in ("diff", "area", "content", "hist", "sharp", "luma", "luma_std", "sat")}
    prev_gray = prev_hsv = prev_hist = None
    last = -1
    for i, img in video.frames(width=width):
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        hist = np.concatenate([
            cv2.calcHist([hsv], [0, 1], None, [18, 8], [0, 180, 0, 256]).ravel(),
            cv2.calcHist([hsv], [2], None, [32], [0, 256]).ravel() * 1.0,
        ])
        hist = hist / max(1.0, hist.sum())
        sig["luma"][i] = gray.mean()
        sig["luma_std"][i] = gray.std()
        sig["sat"][i] = hsv[..., 1].mean()
        sig["sharp"][i] = cv2.Laplacian(gray, cv2.CV_64F).var()
        if prev_gray is not None:
            d = cv2.absdiff(gray, prev_gray)
            sig["diff"][i] = d.mean()
            sig["area"][i] = float((d > 10).mean())
            dh = cv2.absdiff(hsv, prev_hsv).astype(np.float64)
            # hue is circular (0-179) and only makes sense if the color is saturated
            hue = np.minimum(dh[..., 0], 180 - dh[..., 0]) * (np.minimum(hsv[..., 1], prev_hsv[..., 1]) > 40)
            sig["content"][i] = (hue.mean() * 2 + dh[..., 1].mean() + dh[..., 2].mean()) / 3.0
            sig["hist"][i] = 0.5 * np.abs(hist - prev_hist).sum()
        prev_gray, prev_hsv, prev_hist = gray, hsv, hist
        last = i
    if last + 1 < n:  # the container announced more frames than it holds
        for k in sig:
            sig[k] = sig[k][: last + 1]
    return sig


def _runs(mask):
    """List of the intervals [start, end] (inclusive) where mask is true."""
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def detect_cuts(sig, ratio_min: float, score_min: float, area_min: float = 0.45):
    """Hard cut = an isolated one-frame peak, clearly above its neighbors (adaptive detector).

    A peak that touches only a small part of the frame is not a cut: it is an element that
    appears all at once on an unchanged background (common in motion design). It goes into `pops`.
    """
    import numpy as np

    score = sig["content"] + 60.0 * sig["hist"]  # content (0-255) + histogram (0-1) brought onto a common scale
    n = len(score)
    cuts, pops = [], []
    for i in range(1, n):
        if score[i] < score_min:
            continue
        lo, hi = max(1, i - 3), min(n, i + 4)
        neigh = np.concatenate([score[lo:i], score[i + 1:hi]])
        base = float(neigh.mean()) if len(neigh) else 0.0
        ratio = score[i] / (base + 1e-6)
        if ratio >= ratio_min and score[i] >= neigh.max(initial=0.0):
            item = {"frame": i, "score": float(score[i]), "ratio": float(min(ratio, 999.0)), "area": float(sig["area"][i])}
            (cuts if sig["area"][i] >= area_min else pops).append(item)
    return cuts, pops, score


def cmd_shots(args):
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    info("measuring frame-by-frame signals…")
    sig = compute_signals(video)
    n = len(sig["diff"])

    cuts, pops, score = detect_cuts(sig, args.cut_ratio, args.cut_min, args.cut_area)
    for q in pops:
        q["t"] = q["frame"] / fps

    # flashes: two "cuts" 1-3 frames apart that return to the same image = flash, not two shots
    flashes, keep = [], []
    i = 0
    while i < len(cuts):
        if i + 1 < len(cuts) and cuts[i + 1]["frame"] - cuts[i]["frame"] <= 3:
            a, b = cuts[i]["frame"], cuts[i + 1]["frame"]
            bright = sig["luma"][a:b].mean() - 0.5 * (sig["luma"][max(0, a - 1)] + sig["luma"][min(n - 1, b)])
            before_after = abs(sig["luma"][max(0, a - 1)] - sig["luma"][min(n - 1, b)])
            if abs(bright) > 25 and before_after < 12:
                flashes.append({"start_frame": a, "end_frame": b - 1, "t": a / fps, "frames": b - a,
                                "to": "white" if bright > 0 else "black"})
                i += 2
                continue
        keep.append(cuts[i])
        i += 1
    cuts = keep
    for c in cuts:
        c["t"] = c["frame"] / fps

    # black / white frames (fades)
    fades = []
    for name, mask in (("black", (sig["luma"] < 10) & (sig["luma_std"] < 6)), ("white", (sig["luma"] > 244) & (sig["luma_std"] < 6))):
        for a, b in _runs(mask):
            # length of the monotonic brightness ramps on either side
            ramp_in = 0
            j = a
            while j - 1 > 0 and abs(sig["luma"][j - 1] - sig["luma"][j]) > 0.5 and (sig["luma"][j - 1] > sig["luma"][j]) == (name == "black") and ramp_in < 3 * fps:
                ramp_in += 1
                j -= 1
            ramp_out = 0
            j = b
            while j + 1 < n and abs(sig["luma"][j + 1] - sig["luma"][j]) > 0.5 and (sig["luma"][j + 1] > sig["luma"][j]) == (name == "black") and ramp_out < 3 * fps:
                ramp_out += 1
                j += 1
            fades.append({"color": name, "start_frame": a, "end_frame": b, "t0": a / fps, "t1": (b + 1) / fps, "frames": b - a + 1,
                          "fade_out_frames_before": ramp_in, "fade_in_frames_after": ramp_out})

    # activity: smoothed change level, compared to a local background level
    diff = sig["diff"].copy()
    cut_frames = {c["frame"] for c in cuts}
    for f in cut_frames:  # a cut is not a move
        diff[f] = 0.5 * (diff[f - 1] + (diff[f + 1] if f + 1 < n else diff[f - 1]))
    k = max(1, int(round(fps * 1.5)))
    base = np.array([np.median(diff[max(0, i - k): i + k + 1]) for i in range(n)])
    still_thr = max(0.25, 0.06 * float(np.percentile(diff, 95)))
    moving = diff > still_thr
    # fills one-frame gaps and removes one-frame moves
    for a, b in _runs(~moving):
        if b - a + 1 <= 1 and a > 0 and b < n - 1:
            moving[a:b + 1] = True
    moves, holds = [], []
    for a, b in _runs(moving):
        seg = diff[a:b + 1]
        area = float(sig["area"][a:b + 1].max())
        peak = int(a + int(np.argmax(seg)))
        moves.append({"start_frame": a, "end_frame": b, "t0": a / fps, "t1": (b + 1) / fps, "frames": b - a + 1,
                      "peak_frame": peak, "peak_diff": float(seg.max()), "mean_diff": float(seg.mean()),
                      "max_area": area, "scope": "global" if area > 0.45 else "partial" if area > 0.12 else "local"})
    for a, b in _runs(~moving):
        if b - a + 1 >= 2:
            holds.append({"start_frame": a, "end_frame": b, "t0": a / fps, "t1": (b + 1) / fps, "frames": b - a + 1,
                          "settled_frame": b, "exact_still": bool(diff[a + 1:b + 1].max(initial=0.0) < 0.05)})

    # global transitions: bursts clearly above the background level, over a large part of the frame
    burst = (diff > np.maximum(args.burst_ratio * base, 4.0 * still_thr)) & (sig["area"] > 0.35)
    for a, b in _runs(~burst):
        if b - a + 1 <= 2 and a > 0 and b < n - 1:
            burst[a:b + 1] = True
    transitions = []
    for a, b in _runs(burst):
        if b - a + 1 < 2:
            continue
        seg = diff[a:b + 1]
        peak = int(a + int(np.argmax(seg)))
        blur = float(sig["sharp"][a:b + 1].min() / (max(sig["sharp"][max(0, a - 3):a].max(initial=1e-6), sig["sharp"][b + 1:b + 4].max(initial=1e-6)) + 1e-6))
        transitions.append({"start_frame": a, "end_frame": b, "peak_frame": peak, "t0": a / fps, "t1": (b + 1) / fps,
                            "frames": b - a + 1, "peak_diff": float(seg.max()), "sharpness_ratio": round(blur, 3),
                            "motion_blur": bool(blur < 0.5), "contains_cut": any(a <= f <= b for f in cut_frames)})

    # shots (between cuts) and segments (between cuts or global transitions)
    def build(bounds, kinds):
        units = []
        edges = [0] + bounds + [n]
        tags = ["start"] + kinds + ["end"]
        for j in range(len(edges) - 1):
            a, b = edges[j], edges[j + 1] - 1
            if b < a:
                continue
            seg = sig["diff"][a + 1:b + 1]
            units.append({"id": len(units) + 1, "start_frame": a, "end_frame": b, "t0": a / fps, "t1": (b + 1) / fps,
                          "n_frames": b - a + 1, "duration": (b - a + 1) / fps, "in": tags[j], "out": tags[j + 1],
                          "mean_diff": float(seg.mean()) if len(seg) else 0.0,
                          "mean_luma": float(sig["luma"][a:b + 1].mean()), "mean_sat": float(sig["sat"][a:b + 1].mean())})
        return units

    cut_list = sorted(cut_frames)
    shots = build(cut_list, ["cut"] * len(cut_list))
    marks = {f: "cut" for f in cut_list}
    for t in transitions:
        if not t["contains_cut"]:
            marks.setdefault(t["peak_frame"], "transition")
    seg_bounds = sorted(marks)
    # avoids segments shorter than 4 frames created by two adjacent bounds
    filtered = []
    for f in seg_bounds:
        if filtered and f - filtered[-1] < 4 and marks[f] != "cut":
            continue
        filtered.append(f)
    segments = build(filtered, [marks[f] for f in filtered])

    durations = np.array([s["duration"] for s in shots])
    seg_durations = np.array([s["duration"] for s in segments])
    still_frames = int((~moving).sum())
    stats = {
        "n_cuts": len(cuts), "n_shots": len(shots), "n_transitions": len(transitions), "n_segments": len(segments),
        "shot_length_mean": float(durations.mean()), "shot_length_median": float(np.median(durations)),
        "shot_length_min": float(durations.min()), "shot_length_max": float(durations.max()),
        "segment_length_mean": float(seg_durations.mean()), "segment_length_median": float(np.median(seg_durations)),
        "cuts_per_minute": 60.0 * len(cuts) / (n / fps), "boundaries_per_minute": 60.0 * len(filtered) / (n / fps),
        "still_ratio": still_frames / n, "still_threshold": still_thr,
        "kind": ("edited with cuts" if len(cuts) >= 3 and 60.0 * len(cuts) / (n / fps) >= 6
                 else "continuous animation (long take, transitions carried by motion)" if len(transitions) >= 2 or still_frames / n < 0.5
                 else "little or no cutting"),
    }
    out = {"fps": fps, "n_frames": n, "stats": stats, "cuts": cuts, "pops": pops, "flashes": flashes, "fades": fades,
           "transitions": transitions, "moves": moves, "holds": holds, "shots": shots, "segments": segments,
           "signals": {k: np.round(v, 3) for k, v in sig.items()} | {"cut_score": np.round(score, 3)}}
    wd.save_data("shots", out)

    print(f"{n} frames · {len(cuts)} hard cut(s) · {len(transitions)} global transition(s) · "
          f"{len(segments)} segments · {len(holds)} holds · type: {stats['kind']}")
    print(f"held frame {100 * stats['still_ratio']:.0f}% of the time · mean segment duration {stats['segment_length_mean']:.2f} s "
          f"(median {stats['segment_length_median']:.2f} s)")
    print("\nsegments:")
    print("  id  frames        time               duration entry → exit")
    for s in segments:
        print(f"  {s['id']:>2}  f{s['start_frame']:04d}-f{s['end_frame']:04d}  {tc(s['t0'])} → {tc(s['t1'])}  {s['duration']:5.2f}s  {s['in']} → {s['out']}")
    if transitions:
        print("\nglobal transitions:")
        for t in transitions:
            print(f"  f{t['start_frame']:04d}-f{t['end_frame']:04d}  {tc(t['t0'])} → {tc(t['t1'])}  {t['frames']:>2} frames  peak f{t['peak_frame']:04d}"
                  f"{'  motion blur' if t['motion_blur'] else ''}{'  (contains a cut)' if t['contains_cut'] else ''}")
    if pops:
        print("\nsudden appearances (an element popping in, not a cut):", ", ".join(f"f{q['frame']:04d}" for q in pops))
    if fades:
        print("\nfades:", ", ".join(f"{f['color']} f{f['start_frame']}-f{f['end_frame']}" for f in fades))
    print(f"\n→ {wd.rel(wd.data('shots'))}")
    return 0
