"""Motion: global camera frame by frame, tracking an element, watching a zone, curve fitting.

- `capy motion`: overall motion (translation, zoom, rotation) between consecutive frames, detected camera
  moves and their easing curve, animation frame rate.
- `capy track` : tracks an element given by a box; gives its path, its scale and its curves.
- `capy watch` : watches a fixed zone; gives the times when its content changes (counter, button, badge…).
- `capy ease`  : fits an easing curve to a list of values.
"""
from __future__ import annotations

import math

from .common import Workdir, add_workdir, die, info, make_sheet, parse_box, parse_time, save_image, save_json, tc


def register(sub):
    p = sub.add_parser("motion", help="camera motion frame by frame, detected moves, curves → data/motion.json")
    add_workdir(p)
    p.add_argument("--width", type=int, default=640, help="analysis width (default 640)")
    p.add_argument("--no-refine", action="store_true", help="disables the direct realignment between sharp frames (faster, less exact)")
    p.set_defaults(func=cmd_motion)

    p = sub.add_parser("track", help="tracks an element (box) over time: path, scale, easing curves → probes/")
    add_workdir(p)
    p.add_argument("--t", required=True, help="reference time at which the box is placed (seconds, m:ss or f<frame>)")
    p.add_argument("--box", required=True, help="box x,y,w,h of the element at the reference time (pixels or fractions)")
    p.add_argument("--from", dest="t0", help="start of tracking (default: 2 s before)")
    p.add_argument("--to", dest="t1", help="end of tracking (default: 2 s after)")
    p.add_argument("--model", choices=["similarity", "translation"], default="similarity",
                   help="similarity = displacement + scale + rotation (default); translation = displacement only, more robust when "
                        "the element's content changes (counter, pieces flying off) or when it is partly out of frame")
    p.add_argument("--name", help="name of the output files")
    p.set_defaults(func=cmd_track)

    p = sub.add_parser("campath", help="camera path over a range: world → screen matrix per keyframe (reproducible as is)")
    add_workdir(p)
    p.add_argument("--from", dest="t0", required=True)
    p.add_argument("--to", dest="t1", required=True)
    p.add_argument("--ref", help="reference frame: the \"world\" is the screen as it is at that time (default: --from)")
    p.add_argument("--every", type=int, default=4, help="one keyframe every N frames (default 4)")
    p.add_argument("--point", action="append", default=[], help="x,y@time: converts a point seen on screen at that time into world coordinates (repeatable)")
    p.add_argument("--chain-only", action="store_true", help="uses only the frame-by-frame chain (no direct realignment on the reference)")
    p.set_defaults(func=cmd_campath)

    p = sub.add_parser("align", help="links two frames that show the same scenery directly: zoom and offset from one to the other → probes/")
    add_workdir(p)
    p.add_argument("--a", required=True, help="first frame (seconds, m:ss or f<frame>)")
    p.add_argument("--b", required=True, help="second frame")
    p.add_argument("--point", action="append", default=[], help="x,y in frame A: gives its position in frame B (repeatable)")
    p.set_defaults(func=cmd_align)

    p = sub.add_parser("watch", help="watches a fixed zone: times when its content changes, successive states → probes/")
    add_workdir(p)
    p.add_argument("--box", required=True, help="zone x,y,w,h (pixels or fractions)")
    p.add_argument("--from", dest="t0", help="start (default: start of the video)")
    p.add_argument("--to", dest="t1", help="end (default: end of the video)")
    p.add_argument("--threshold", type=float, default=1.2, help="mean gap (0-255) above which the zone \"changes\" (default 1.2)")
    p.add_argument("--follow", metavar="INSTANT", help="the zone is placed at this time and then follows the camera (from data/motion.json): "
                                                       "essential when the camera drifts or zooms while watching for a change")
    p.add_argument("--name", help="name of the output files")
    p.set_defaults(func=cmd_watch)

    p = sub.add_parser("ease", help="fits an easing curve to measured values (one per frame)")
    p.add_argument("--values", required=True, help="comma-separated values, from the start to the end of the move")
    p.add_argument("--fps", type=float, default=0.0, help="frame rate, to convert into durations and a spring")
    p.set_defaults(func=cmd_ease)


# --------------------------------------------------------------------------
# Motion between two frames
# --------------------------------------------------------------------------


def _pair_motion(prev, cur, mask=None, max_pts: int = 700):
    """Dominant similarity (translation + zoom + rotation) between two grayscale frames."""
    import cv2
    import numpy as np

    h, w = prev.shape[:2]
    fail = {"ok": False, "dx": 0.0, "dy": 0.0, "scale": 1.0, "rot": 0.0, "n": 0, "inliers": 0, "inlier_ratio": 0.0, "local": 0.0, "M": None}
    pts = cv2.goodFeaturesToTrack(prev, maxCorners=max_pts, qualityLevel=0.01, minDistance=6, blockSize=7, mask=mask)
    if pts is None or len(pts) < 8:
        return fail
    lk = dict(winSize=(21, 21), maxLevel=4, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
    nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, cur, pts, None, **lk)
    back, st2, _ = cv2.calcOpticalFlowPyrLK(cur, prev, nxt, None, **lk)
    fb = np.linalg.norm((pts - back).reshape(-1, 2), axis=1)
    good = (st.ravel() == 1) & (st2.ravel() == 1) & (fb < 1.0)
    if good.sum() < 8:
        return fail | {"n": int(good.sum())}
    a, b = pts[good].reshape(-1, 2), nxt[good].reshape(-1, 2)
    M, inl = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=1.5, maxIters=2000, confidence=0.995)
    if M is None or inl is None or inl.sum() < 6:
        return fail | {"n": int(good.sum())}
    inl = inl.ravel().astype(bool)
    scale = math.hypot(M[0, 0], M[1, 0])
    rot = math.degrees(math.atan2(M[1, 0], M[0, 0]))
    cx, cy = w / 2.0, h / 2.0
    dx = M[0, 0] * cx + M[0, 1] * cy + M[0, 2] - cx
    dy = M[1, 0] * cx + M[1, 1] * cy + M[1, 2] - cy
    # points that do not follow the overall motion = independently animated elements
    flow = np.linalg.norm(b - a, axis=1)
    # same fit without rotation (translation + scale, least squares on the kept points): a 2D animation
    # camera does not rotate, and leaving rotation free accumulates a false rotation in blurred frames
    ai, bi = a[inl], b[inl]
    am, bm = ai.mean(axis=0), bi.mean(axis=0)
    den = float(((ai - am) ** 2).sum())
    s2 = float(((ai - am) * (bi - bm)).sum() / den) if den > 1e-6 else 1.0
    t2 = bm - s2 * am
    nr = {"scale": s2, "dx": float(s2 * cx + t2[0] - cx), "dy": float(s2 * cy + t2[1] - cy),
          "M": np.array([[s2, 0, t2[0]], [0, s2, t2[1]]], dtype=np.float64)}
    return {"ok": True, "dx": float(dx), "dy": float(dy), "scale": float(scale), "rot": float(rot), "n": int(good.sum()),
            "inliers": int(inl.sum()), "inlier_ratio": float(inl.mean()), "local": float((~inl).mean()),
            "local_speed": float(flow[~inl].mean()) if (~inl).any() else 0.0, "M": M, "norot": nr}


def _compose(M2, M1):
    """M2 ∘ M1 for 2×3 affine matrices."""
    import numpy as np

    A = np.vstack([M1, [0, 0, 1]])
    B = np.vstack([M2, [0, 0, 1]])
    return (B @ A)[:2]


def _runs(mask):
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


def _smooth(x, k: int = 5):
    import numpy as np

    if k <= 1 or len(x) < k:
        return np.asarray(x, dtype=np.float64)
    pad = k // 2
    xp = np.pad(np.asarray(x, dtype=np.float64), pad, mode="edge")
    return np.array([np.median(xp[i:i + k]) for i in range(len(x))])



def _sift_feats(video, frame_ids, width: int = 960):
    """SIFT points (positions in source pixels) of a few frames."""
    import cv2
    import numpy as np

    sift = cv2.SIFT_create(nfeatures=4000, contrastThreshold=0.02)
    feats = {}
    for f, img in video.get_many(sorted(set(frame_ids)), width=width).items():
        kp, des = sift.detectAndCompute(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), None)
        feats[f] = (np.array([kpt.pt for kpt in kp], dtype=np.float64).reshape(-1, 2) * (video.w / width), des)
    return feats


def _guided_direct(fa, fb, S: float, T, frame_w: int):
    """Direct matching of two frames (translation + zoom), guided by a prediction x_b ≈ S·x_a + T.

    The guidance rules out false matches when the same pattern is repeated (grid of identical cards).
    Returns {"s", "t", "inliers", "matches"} or None.
    """
    import cv2
    import numpy as np

    (pa, da), (pb, db) = fa, fb
    if da is None or db is None or len(pa) < 12 or len(pb) < 12:
        return None
    pred = S * pa + np.asarray(T, dtype=np.float64)
    A, B = [], []
    for ms in cv2.BFMatcher(cv2.NORM_L2).knnMatch(da, db, k=min(4, len(pb))):
        for m in ms:  # the best descriptor neighbor that falls near the predicted position
            tol = 0.05 * frame_w + 0.12 * float(np.linalg.norm(pred[m.queryIdx] - pa[m.queryIdx]))
            if float(np.linalg.norm(pb[m.trainIdx] - pred[m.queryIdx])) < tol:
                A.append(pa[m.queryIdx])
                B.append(pb[m.trainIdx])
                break
    if len(A) < 12:
        return None
    A, B = np.array(A, dtype=np.float32), np.array(B, dtype=np.float32)
    M, inl = cv2.estimateAffinePartial2D(A, B, method=cv2.RANSAC, ransacReprojThreshold=3.0, maxIters=3000, confidence=0.995)
    if M is None or inl is None or inl.sum() < 12 or inl.mean() < 0.25:
        return None
    inl = inl.ravel().astype(bool)
    ai, bi = A[inl].astype(np.float64), B[inl].astype(np.float64)
    am, bm = ai.mean(axis=0), bi.mean(axis=0)
    den = float(((ai - am) ** 2).sum())
    if den < 1e-6:
        return None
    s_d = float(((ai - am) * (bi - bm)).sum() / den)
    if s_d <= 0:
        return None
    return {"s": s_d, "t": bm - s_d * am, "inliers": int(inl.sum()), "matches": int(len(A))}


def _refine_with_anchors(video, arr, ok, width: int = 960):
    """Realigns the frame-by-frame chain on direct matches between sharp frames.

    Chaining 20 estimates made on blurred frames accumulates an error (several % of zoom over a
    whip pan). So the last sharp frame before a move is matched directly to the first
    sharp frame after it (SIFT points, guided by the chain so as not to mistake a repeated pattern), and
    the gap is spread over the frames in between, in proportion to their motion.
    Modifies arr["scale"], arr["dx"], arr["dy"] in place; returns the list of corrections applied.
    """
    import cv2
    import numpy as np

    n = len(ok)
    Wv, Hv = video.w, video.h
    c = np.array([Wv / 2.0, Hv / 2.0])
    mag = np.hypot(arr["dx"], arr["dy"]) / Wv + np.abs(np.log(arr["scale"]))
    mag[~ok] = 0.0
    sharp = ok & (_smooth(mag, 3) < 0.012)
    pairs = []
    for a, b in _runs(ok):
        cand = [a - 1] + [f for f in range(a, b + 1) if sharp[f]]
        sel = [cand[0]]
        for f in cand[1:]:
            calm_between = bool(sharp[sel[-1] + 1:f + 1].all())
            if (calm_between and f - sel[-1] >= 16) or not calm_between:
                sel.append(f)
        pairs += [(p0, q0) for p0, q0 in zip(sel, sel[1:]) if q0 - p0 >= 2]
    if not pairs:
        return []
    feats = _sift_feats(video, [f for pq in pairs for f in pq], width)
    out = []
    for p0, q0 in pairs:
        if p0 not in feats or q0 not in feats:
            continue
        idx = np.arange(p0 + 1, q0 + 1)
        S, T = 1.0, np.zeros(2)
        for i in idx:  # the chain: x_q = S·x_p + T
            s_i = arr["scale"][i]
            S, T = s_i * S, s_i * T + c * (1 - s_i) + np.array([arr["dx"][i], arr["dy"][i]])
        d = _guided_direct(feats[p0], feats[q0], S, T, Wv)
        if d is None:
            continue
        s_d, t_d = d["s"], d["t"]
        dlog = math.log(s_d) - math.log(S)
        if abs(dlog) > 0.25:
            continue
        wgt = mag[idx]
        wgt = wgt / wgt.sum() if wgt.sum() > 1e-9 else np.full(len(idx), 1.0 / len(idx))
        new_s = arr["scale"][idx] * np.exp(wgt * dlog)
        S2, T2 = 1.0, np.zeros(2)
        for j, i in enumerate(idx):
            S2, T2 = new_s[j] * S2, new_s[j] * T2 + c * (1 - new_s[j]) + np.array([arr["dx"][i], arr["dy"][i]])
        e = t_d - T2
        if float(np.linalg.norm(e)) > 0.2 * Wv:
            continue
        suffix = np.ones(len(idx))  # product of the scales of the following frames: what amplifies an offset placed at frame i
        for j in range(len(idx) - 2, -1, -1):
            suffix[j] = suffix[j + 1] * new_s[j + 1]
        arr["scale"][idx] = new_s
        arr["dx"][idx] += wgt * e[0] / suffix
        arr["dy"][idx] += wgt * e[1] / suffix
        out.append({"from_frame": int(p0), "to_frame": int(q0), "matches": d["matches"], "inliers": d["inliers"],
                    "zoom_correction_pct": round(100 * (math.exp(dlog) - 1), 3), "shift_correction_px": [round(float(e[0]), 1), round(float(e[1]), 1)]})
    return out


def cmd_motion(args):
    import cv2
    import numpy as np

    from .easing import describe, fit_easing

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    W = args.width
    k = video.w / W  # back to source pixels
    shots = wd.load_data("shots", required=False)
    cut_frames = {c["frame"] for c in (shots or {}).get("cuts", [])}

    n = video.n
    keys = ("dx", "dy", "scale", "rot", "inlier_ratio", "local", "local_speed", "flow", "n", "dx0", "dy0", "scale0")
    arr = {key: np.zeros(n) for key in keys}
    arr["scale"][:] = 1.0
    arr["scale0"][:] = 1.0
    ok = np.zeros(n, dtype=bool)
    dup = np.zeros(n, dtype=bool)
    try:
        dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    except Exception:
        dis = None
    prev = None
    info("estimating the overall motion…")
    for i, gray in video.frames(width=W, gray=True):
        if prev is not None and i not in cut_frames:
            d = cv2.absdiff(gray, prev)
            dup[i] = d.mean() < 0.04 and d.max() < 6
            r = _pair_motion(prev, gray)
            ok[i] = r["ok"]
            if r["ok"]:
                arr["dx"][i], arr["dy"][i] = r["dx"] * k, r["dy"] * k
                arr["scale"][i], arr["rot"][i] = r["scale"], r["rot"]
                arr["dx0"][i], arr["dy0"][i], arr["scale0"][i] = r["norot"]["dx"] * k, r["norot"]["dy"] * k, r["norot"]["scale"]
                arr["inlier_ratio"][i], arr["local"][i] = r["inlier_ratio"], r["local"]
                arr["local_speed"][i] = r.get("local_speed", 0.0) * k
            arr["n"][i] = r["n"]
            if dis is not None:
                small_a = cv2.resize(prev, (W // 2, gray.shape[0] // 2), interpolation=cv2.INTER_AREA)
                small_b = cv2.resize(gray, (W // 2, gray.shape[0] // 2), interpolation=cv2.INTER_AREA)
                flow = dis.calc(small_a, small_b, None)
                arr["flow"][i] = float(np.linalg.norm(flow, axis=2).mean()) * 2 * k
        prev = gray

    # Does the camera really rotate? Judge it on sharp, well-tracked frames; otherwise lock
    # rotation to zero and keep the translation + scale fit (more stable in blurred frames).
    sure = ok & (arr["inlier_ratio"] > 0.8) & (arr["n"] >= 60)
    rot_p90 = float(np.percentile(np.abs(arr["rot"][sure]), 90)) if sure.sum() >= 10 else 0.0
    rotation_locked = bool(rot_p90 < 0.1)
    if rotation_locked:
        arr["dx"], arr["dy"], arr["scale"] = arr["dx0"], arr["dy0"], arr["scale0"]
        arr["rot"] = np.zeros(n)

    refinements = []
    if rotation_locked and not args.no_refine:
        info("direct realignment between sharp frames…")
        refinements = _refine_with_anchors(video, arr, ok)

    # cumulative camera path, reset at each cut or tracking loss
    zoom_rate = np.log(arr["scale"])
    cum = {"dx": np.zeros(n), "dy": np.zeros(n), "scale": np.ones(n), "rot": np.zeros(n)}
    run_id = np.zeros(n, dtype=int)
    cx, cy = video.w / 2.0, video.h / 2.0
    T = np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float64)
    rid = 0
    for i in range(1, n):
        if not ok[i]:
            if ok[i - 1] or i in cut_frames:
                rid += 1
                T = np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float64)
            run_id[i] = rid
            continue
        if not ok[i - 1] and i > 1:
            rid += 1
            T = np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float64)
        s, th = arr["scale"][i], math.radians(arr["rot"][i])
        c, sn = s * math.cos(th), s * math.sin(th)
        # similarity around the frame center, then translation measured at the center
        M = np.array([[c, -sn, cx - c * cx + sn * cy + arr["dx"][i]], [sn, c, cy - sn * cx - c * cy + arr["dy"][i]]])
        T = _compose(M, T)
        cum["scale"][i] = math.hypot(T[0, 0], T[1, 0])
        cum["rot"][i] = math.degrees(math.atan2(T[1, 0], T[0, 0]))
        cum["dx"][i] = T[0, 0] * cx + T[0, 1] * cy + T[0, 2] - cx
        cum["dy"][i] = T[1, 0] * cx + T[1, 1] * cy + T[1, 2] - cy
        run_id[i] = rid

    # ---- breakdown of the camera motion ----
    # A dimensionless "speed" per frame: share of the frame traveled + zoom rate + rotation.
    pan = np.hypot(arr["dx"], arr["dy"])
    mag = pan / video.w + np.abs(zoom_rate) + np.abs(np.radians(arr["rot"]))
    mag[~ok] = 0.0
    mag_s = _smooth(mag, 3)
    floor = 0.0006  # measurement noise: below it, the camera is considered static

    def net(a0, b):
        """Net motion from frame a0 to frame b (composes the transforms a0+1 … b) and cumulative progress."""
        Tm = np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float64)
        prog_pan, prog_zoom = [0.0], [0.0]
        for i in range(a0 + 1, b + 1):
            sc, th = arr["scale"][i], math.radians(arr["rot"][i])
            c, sn = sc * math.cos(th), sc * math.sin(th)
            M = np.array([[c, -sn, cx - c * cx + sn * cy + arr["dx"][i]], [sn, c, cy - sn * cx - c * cy + arr["dy"][i]]])
            Tm = _compose(M, Tm)
            prog_pan.append(prog_pan[-1] + pan[i])
            prog_zoom.append(math.log(math.hypot(Tm[0, 0], Tm[1, 0])))
        return {"scale": math.hypot(Tm[0, 0], Tm[1, 0]), "rot": math.degrees(math.atan2(Tm[1, 0], Tm[0, 0])),
                "dx": Tm[0, 0] * cx + Tm[0, 1] * cy + Tm[0, 2] - cx, "dy": Tm[1, 0] * cx + Tm[1, 1] * cy + Tm[1, 2] - cy,
                "prog_pan": prog_pan, "prog_zoom": prog_zoom}

    def describe_net(nt):
        parts = []
        zoom_dom = abs(math.log(nt["scale"])) > 0.02
        dist = math.hypot(nt["dx"], nt["dy"])
        pan_dom = dist > 0.02 * video.w
        if zoom_dom:
            parts.append(f"zoom {'in' if nt['scale'] > 1 else 'out'} ×{nt['scale']:.3f}")
        if pan_dom:
            horiz = "" if abs(nt["dx"]) < 0.35 * abs(nt["dy"]) else ("content to the left (camera to the right)" if nt["dx"] < 0 else "content to the right (camera to the left)")
            vert = "" if abs(nt["dy"]) < 0.35 * abs(nt["dx"]) else ("content upward (camera downward)" if nt["dy"] < 0 else "content downward (camera upward)")
            parts.append(" + ".join(x for x in (horiz, vert) if x) + f" by {dist:.0f} px")
        if abs(nt["rot"]) > 0.5:
            parts.append(f"rotation {nt['rot']:+.1f}°")
        return parts or ["tiny drift"], zoom_dom, pan_dom

    from scipy.signal import find_peaks

    peaks, props = find_peaks(mag_s, height=6 * floor, prominence=4 * floor, distance=3)
    peaks = [int(pk) for pk, pr, hh in zip(peaks, props["prominences"], props["peak_heights"]) if pr >= 0.3 * hh]
    claimed = np.zeros(n, dtype=bool)
    moves = []
    bounds = []
    for pk in peaks:
        h = mag_s[pk]
        # follow the move down to the measurement noise: very pronounced curves (quart, expo) have long slow tails,
        # and cutting them at 8% of the peak shortened the duration and softened the measured curve
        lim = 1.5 * floor

        def stop(i, step):
            """True if the fast move is over at i (speed has dropped, or settled at a drift level)."""
            if not ok[i] or mag_s[i] <= lim:
                return True
            if mag_s[i] < 0.25 * h:
                j = i + 4 * step
                if 0 <= j < n and ok[j] and abs(mag_s[j] - mag_s[i]) < 0.15 * mag_s[i]:
                    return True
            return False

        a = pk
        while a - 1 >= 1 and not claimed[a - 1] and not stop(a - 1, -1):
            a -= 1
        b = pk
        while b + 1 < n and not claimed[b + 1] and not stop(b + 1, 1):
            b += 1
        bounds.append([a, b, pk])
    # two neighboring peaks share the valley between them
    bounds.sort(key=lambda bd: bd[2])  # in peak order, so that the valley between two peaks is well defined
    for q in range(len(bounds) - 1):
        a1, b1, p1 = bounds[q]
        a2, b2, p2 = bounds[q + 1]
        if b1 >= a2 and p2 > p1:
            valley = p1 + int(np.argmin(mag_s[p1:p2 + 1]))
            valley = min(max(valley, p1), p2 - 1)
            bounds[q][1] = valley
            bounds[q + 1][0] = valley + 1
    for a, b, pk in bounds:
        if b - a + 1 < 2:
            continue
        claimed[a:b + 1] = True
        a0 = a - 1 if (a >= 1 and ok[a]) else a
        starts_run = a <= 1 or not ok[a - 1] or (a - 1) in cut_frames or a in cut_frames
        ends_run = b >= n - 1 or not ok[b + 1] or (b + 1) in cut_frames
        if starts_run and pk - a <= 2 and not ends_run:
            kind = "landing (arrives at speed from the transition, then decelerates)"
        elif ends_run and b - pk <= 2 and not starts_run:
            kind = "takeoff (accelerates into the transition)"
        else:
            kind = "impulse (accelerates then decelerates)"
        nt = net(a0, b)
        parts, zoom_dom, pan_dom = describe_net(nt)
        use_zoom = zoom_dom and (not pan_dom or abs(math.log(nt["scale"])) * video.w > math.hypot(nt["dx"], nt["dy"]))
        curve = nt["prog_zoom"] if use_zoom else nt["prog_pan"]
        fit = fit_easing(curve, duration_s=(b - a0) / fps) if len(curve) >= 4 else {"ok": False}
        moves.append({
            "kind": kind, "start_frame": a0, "end_frame": b, "peak_frame": pk, "t0": a0 / fps, "t1": b / fps, "frames": b - a0,
            "duration": (b - a0) / fps, "net_dx_px": nt["dx"], "net_dy_px": nt["dy"], "net_scale": nt["scale"], "net_rot_deg": nt["rot"],
            "peak_pan_px_per_frame": float(pan[a:b + 1].max()), "peak_zoom_pct_per_frame": float(100 * np.abs(zoom_rate[a:b + 1]).max()),
            "description": "; ".join(parts), "curve_measured_on": "zoom (log scale)" if use_zoom else "translation",
            "easing": {k2: v for k2, v in fit.items() if k2 != "progress"} if fit.get("ok") else None,
            "easing_text": describe(fit) if fit.get("ok") else None,
            "progress": fit.get("progress") if fit.get("ok") else None,
            "reliability": float(ok[a:b + 1].mean()),
        })
    # what remains above the noise: slow, continuous drifts
    drift = ok & (mag_s > floor) & ~claimed
    for a, b in _runs(~drift):
        if b - a + 1 <= 2 and a > 0 and b < n - 1 and ok[a:b + 1].all() and not claimed[a:b + 1].any():
            drift[a:b + 1] = True
    for a, b in _runs(drift):
        if b - a + 1 < 6:
            continue
        a0 = max(a - 1, 0)
        nt = net(a0, b)
        parts, zoom_dom, pan_dom = describe_net(nt)
        rate_zoom = 100 * float(np.mean(zoom_rate[a:b + 1]))
        rates = zoom_rate[a:b + 1] if zoom_dom else pan[a:b + 1]
        steady = float(np.std(rates) / (abs(np.mean(rates)) + 1e-9))
        moves.append({
            "kind": "drift (slow" + (", constant speed)" if steady < 0.35 else ", variable speed)"),
            "start_frame": a0, "end_frame": b, "peak_frame": None, "t0": a0 / fps, "t1": b / fps, "frames": b - a0, "duration": (b - a0) / fps,
            "net_dx_px": nt["dx"], "net_dy_px": nt["dy"], "net_scale": nt["scale"], "net_rot_deg": nt["rot"],
            "mean_zoom_pct_per_frame": rate_zoom, "mean_pan_px_per_frame": float(pan[a:b + 1].mean()),
            "peak_pan_px_per_frame": float(pan[a:b + 1].max()), "peak_zoom_pct_per_frame": float(100 * np.abs(zoom_rate[a:b + 1]).max()),
            "description": "; ".join(parts), "easing": None, "easing_text": None, "progress": None,
            "reliability": float(ok[a:b + 1].mean()),
        })
    moves.sort(key=lambda m: m["start_frame"])

    # shake: high-frequency jitter of the translation, once the trend is removed
    def jitter(x):
        trend = _smooth(x, 9)
        return float(np.sqrt(np.mean((x - trend)[ok] ** 2))) if ok.any() else 0.0

    shake = {"jitter_px": 0.5 * (jitter(arr["dx"]) + jitter(arr["dy"]))}
    shake["verdict"] = "shaky camera / wiggle" if shake["jitter_px"] > 0.004 * video.w else "stable camera (clean moves, animation-like or stabilized)"

    # animation frame rate: strictly repeated frames while there is motion
    moving = np.zeros(n, dtype=bool)
    if shots:
        d = np.array(shots["signals"]["diff"])
        moving[: len(d)] = d > (shots["stats"].get("still_threshold", 0.25))
    dup_ratio = float(dup[1:].mean())
    in_motion = moving | np.roll(moving, 1) | np.roll(moving, -1)
    dup_in_motion = float((dup & in_motion).sum() / max(1, in_motion.sum()))
    if dup_in_motion > 0.4:
        cadence = f"animation held over several frames (≈ {fps * (1 - dup_in_motion):.0f} real drawings/s for {fps:g} fps)"
    elif dup_in_motion > 0.15:
        cadence = "mixed frame rate: some frames are repeated (animation \"on twos\" in places or a lower-frame-rate source)"
    else:
        cadence = f"a new image on every frame ({fps:g} drawings/s): smooth motion, no animation \"on twos\""

    unreliable = [{"start_frame": a, "end_frame": b, "frames": b - a + 1} for a, b in _runs(~ok[1:]) for a, b in [(a + 1, b + 1)] if b - a + 1 >= 2]
    out = {
        "fps": fps, "n_frames": n, "analysis_width": W,
        "units": {"dx/dy": "source pixels per frame (displacement of the content at the frame center)", "scale": "factor per frame (>1 = the content grows)",
                  "rot": "degrees per frame", "cum_*": "cumulative since the last cut or tracking loss", "flow": "mean speed of the dense optical flow, source px/frame",
                  "local": "share of tracked points that do not follow the overall motion (separately animated elements)"},
        "rotation": {"locked_to_zero": rotation_locked, "p90_deg_per_frame_on_sharp_frames": rot_p90,
                     "verdict": "camera without roll (translation + zoom model)" if rotation_locked else "the camera rotates (roll): translation + zoom + rotation model"},
        "anchor_refinement": {"applied": bool(refinements), "pairs": refinements,
                              "note": "gaps corrected between the frame-by-frame chain and the direct matching of two sharp frames"},
        "moves": moves, "shake": shake, "cadence": {"duplicate_ratio": dup_ratio, "duplicate_ratio_in_motion": dup_in_motion, "verdict": cadence},
        "unreliable_ranges": unreliable,
        "per_frame": {"ok": ok.astype(int), "dx": np.round(arr["dx"], 2), "dy": np.round(arr["dy"], 2), "scale": np.round(arr["scale"], 5),
                      "rot": np.round(arr["rot"], 3), "inlier_ratio": np.round(arr["inlier_ratio"], 2), "local": np.round(arr["local"], 2),
                      "flow": np.round(arr["flow"], 2), "points": arr["n"].astype(int), "duplicate": dup.astype(int), "run": run_id,
                      "cum_dx": np.round(cum["dx"], 1), "cum_dy": np.round(cum["dy"], 1), "cum_scale": np.round(cum["scale"], 4),
                      "cum_rot": np.round(cum["rot"], 2)},
    }
    wd.save_data("motion", out)
    _plot_motion(wd, out, shots)

    print(f"overall motion measured on {int(ok.sum())}/{n - 1} frame pairs ({100 * ok[1:].mean():.0f}%) · {shake['verdict']}")
    print(f"frame rate: {cadence}")
    print(f"rotation: {out['rotation']['verdict']} (90th percentile on sharp frames: {rot_p90:.3f}°/frame)")
    if refinements:
        zc = [abs(r["zoom_correction_pct"]) for r in refinements]
        print(f"realignment: {len(refinements)} pairs of sharp frames matched directly · median zoom correction {np.median(zc):.2f}%, maximum {max(zc):.2f}%")
    if unreliable:
        print("unmeasurable ranges (blur, empty background, change too fast): " + ", ".join(f"f{u['start_frame']:04d}-f{u['end_frame']:04d}" for u in unreliable[:14]))
    print("\ncamera moves:")
    for m in moves:
        print(f"  f{m['start_frame']:04d}-f{m['end_frame']:04d}  {tc(m['t0'])} · {m['frames']:>3} fr ({m['duration']:.2f}s)  {m['kind']}: {m['description']}")
        if m["easing_text"]:
            print(f"      curve ({m['curve_measured_on']}): {m['easing_text']}")
        elif m.get("mean_zoom_pct_per_frame") is not None:
            print(f"      mean rate: zoom {m['mean_zoom_pct_per_frame']:+.2f}%/frame · translation {m['mean_pan_px_per_frame']:.1f} px/frame")
    if not moves:
        print("  none (static camera)")
    print(f"\n→ {wd.rel(wd.data('motion'))} · {wd.rel(wd.viz_dir / 'motion.png')}")
    return 0


def _plot_motion(wd, out, shots):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    pf = out["per_frame"]
    n, fps = out["n_frames"], out["fps"]
    x = np.arange(n)
    okm = np.array(pf["ok"]).astype(bool)
    fig, axes = plt.subplots(4, 1, figsize=(18, 9), sharex=True, facecolor="#111")
    rows = [
        ("content translation (px/frame)", [("dx", np.array(pf["dx"]), "#7fd4ff"), ("dy", np.array(pf["dy"]), "#ffb36b")]),
        ("zoom (% per frame, >0 = in)", [("zoom", 100 * np.log(np.array(pf["scale"])), "#d6fa21")]),
        ("cumulative zoom (×) per continuous range", [("cumulative", np.array(pf["cum_scale"]), "#d6fa21")]),
        ("mean dense flow (px/frame) and share of local motion", [("flow", np.array(pf["flow"]), "#ffffff"), ("local ×20", 20 * np.array(pf["local"]), "#ff6fb5")]),
    ]
    for ax, (title, series) in zip(axes, rows):
        ax.set_facecolor("#111")
        for name, y, color in series:
            y = np.where(okm | (name in ("flow",)), y, np.nan)
            ax.plot(x, y, color=color, lw=1.2, label=name)
        ax.set_title(title, color="#ddd", fontsize=10, loc="left")
        ax.tick_params(colors="#aaa", labelsize=8)
        ax.grid(color="#333", lw=0.5)
        ax.legend(loc="upper right", fontsize=8, facecolor="#222", labelcolor="#ddd", edgecolor="#333")
        for sp in ax.spines.values():
            sp.set_color("#444")
        if shots:
            for c in shots.get("cuts", []):
                ax.axvline(c["frame"], color="#ff4040", lw=1.2)
            for t in shots.get("transitions", []):
                ax.axvspan(t["start_frame"], t["end_frame"], color="#ffffff", alpha=0.12)
        for m in out["moves"]:
            ax.axvspan(m["start_frame"], m["end_frame"], color="#d6fa21", alpha=0.06)
    axes[2].set_yscale("log")
    axes[-1].set_xlabel("frame (red line = cut, white band = transition, green band = camera move)", color="#aaa", fontsize=9)
    sec = axes[0].secondary_xaxis("top", functions=(lambda f: f / fps, lambda s: s * fps))
    sec.tick_params(colors="#aaa", labelsize=8)
    sec.set_xlabel("seconds", color="#aaa", fontsize=9)
    fig.tight_layout()
    fig.savefig(wd.viz_dir / "motion.png", dpi=100, facecolor="#111")
    plt.close(fig)


# --------------------------------------------------------------------------
# Tracking an element
# --------------------------------------------------------------------------


def _quad(box, M):
    import numpy as np

    x, y, w, h = box
    pts = np.array([[x, y, 1], [x + w, y, 1], [x + w, y + h, 1], [x, y + h, 1]], dtype=np.float64)
    return pts @ M.T


def _track_dir(frames, ref_idx, order, box, ref, translation_only=False):
    """Tracks the box step by step through `order` (list of local indices), starting from the reference frame."""
    import cv2
    import numpy as np

    H, W = ref.shape[:2]
    M = np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float64)
    out = {}
    prev_idx, lost_count = ref_idx, 0
    for j in order:
        prev, cur = frames[prev_idx], frames[j]
        quad = _quad(box, M)
        mask = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(mask, np.round(quad).astype(np.int32), 255)
        r = _pair_motion(prev, cur, mask=mask, max_pts=400)
        if r["ok"] and translation_only:
            # displacement only: keep the displacement measured at the box center, without scale or rotation
            c0 = _quad(box, M).mean(axis=0)
            c1 = r["M"] @ np.array([c0[0], c0[1], 1.0])
            r["M"] = np.array([[1, 0, c1[0] - c0[0]], [0, 1, c1[1] - c0[1]]], dtype=np.float64)
        M_new = _compose(r["M"], M) if r["ok"] else M.copy()
        # realignment on the original template: limits the drift accumulated frame after frame
        q = _quad(box, M_new)
        x0, y0 = np.floor(q.min(axis=0)).astype(int)
        x1, y1 = np.ceil(q.max(axis=0)).astype(int)
        pad = 10
        score = 0.0
        if x1 - x0 >= 8 and y1 - y0 >= 8 and x0 >= pad and y0 >= pad and x1 < W - pad and y1 < H - pad:
            pred = cv2.warpAffine(ref, M_new, (W, H), flags=cv2.INTER_LINEAR)
            tpl = pred[y0:y1, x0:x1]
            search = cur[y0 - pad:y1 + pad, x0 - pad:x1 + pad]
            if tpl.std() > 2.0 and search.std() > 1.0:
                res = cv2.matchTemplate(search, tpl, cv2.TM_CCOEFF_NORMED)
                _, score, _, loc = cv2.minMaxLoc(res)
                ox, oy = float(loc[0] - pad), float(loc[1] - pad)
                # sub-pixel refinement by a parabola around the maximum
                lx, ly = loc
                if 0 < lx < res.shape[1] - 1 and 0 < ly < res.shape[0] - 1:
                    cxm, cym = res[ly, lx - 1], res[ly, lx + 1]
                    den = cxm - 2 * res[ly, lx] + cym
                    if abs(den) > 1e-9:
                        ox += 0.5 * (cxm - cym) / den
                    cu, cd = res[ly - 1, lx], res[ly + 1, lx]
                    den = cu - 2 * res[ly, lx] + cd
                    if abs(den) > 1e-9:
                        oy += 0.5 * (cu - cd) / den
                if score > 0.55:
                    M_new[0, 2] += ox
                    M_new[1, 2] += oy
        elif r["ok"]:
            score = float("nan")  # box at the frame edge: no realignment possible, trust the flow
        if not r["ok"] and not (score > 0.55):
            lost_count += 1
            if lost_count >= 3:
                break
        else:
            lost_count = 0
        M = M_new
        qc = _quad(box, M).mean(axis=0)
        out[j] = {"cx": float(qc[0]), "cy": float(qc[1]), "scale": float(math.hypot(M[0, 0], M[1, 0])),
                  "rot": float(math.degrees(math.atan2(M[1, 0], M[0, 0]))), "quality": float(score), "points": int(r["n"]),
                  "flow_ok": bool(r["ok"]), "quad": _quad(box, M).tolist()}
        prev_idx = j
    return out


def cmd_track(args):
    import cv2
    import numpy as np

    from .easing import describe, fit_easing

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    f0 = int(round(parse_time(args.t, fps) * fps))
    fa = int(round(parse_time(args.t0, fps) * fps)) if args.t0 else max(0, f0 - int(2 * fps))
    fb = int(round(parse_time(args.t1, fps) * fps)) if args.t1 else min(video.n - 1, f0 + int(2 * fps))
    fa, fb = max(0, min(fa, f0)), min(video.n - 1, max(fb, f0))
    box_src = parse_box(args.box, video.w, video.h)
    if fb - fa > 900:
        die("range too long for tracking (900 frames max): narrow --from/--to")
    # working width: full resolution if possible, otherwise enough to keep the box detailed
    Wk = video.w if (fb - fa) <= 320 else min(video.w, 1280)
    s = Wk / video.w
    box = [v * s for v in box_src]
    frames = [g for _, g in video.frames(fa, fb + 1, 1, width=Wk if s != 1 else None, gray=True)]
    ref_idx = f0 - fa
    ref = frames[ref_idx]
    res = {ref_idx: {"cx": box[0] + box[2] / 2, "cy": box[1] + box[3] / 2, "scale": 1.0, "rot": 0.0, "quality": 1.0, "points": 0,
                     "flow_ok": True, "quad": _quad(box, np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float64)).tolist()}}
    only_t = args.model == "translation"
    res.update(_track_dir(frames, ref_idx, list(range(ref_idx + 1, len(frames))), box, ref, only_t))
    res.update(_track_dir(frames, ref_idx, list(range(ref_idx - 1, -1, -1)), box, ref, only_t))
    idx = sorted(res)
    rows = []
    for j in idx:
        r = res[j]
        rows.append({"frame": fa + j, "t": (fa + j) / fps, "cx": r["cx"] / s, "cy": r["cy"] / s, "scale": r["scale"], "rot": r["rot"],
                     "quality": r["quality"], "points": r["points"], "w": box_src[2] * r["scale"], "h": box_src[3] * r["scale"]})
    fr = np.array([r["frame"] for r in rows])
    cx, cy, sc = (np.array([r[key] for r in rows]) for key in ("cx", "cy", "scale"))

    # the element's motion intervals and easing curves
    speed = np.hypot(np.diff(cx, prepend=cx[0]), np.diff(cy, prepend=cy[0]))
    dscale = np.abs(np.diff(np.log(sc), prepend=math.log(sc[0])))
    active = (_smooth(speed, 3) > 0.35) | (_smooth(dscale, 3) > 0.0015)
    for a, b in _runs(~active):
        if b - a + 1 <= 2 and a > 0 and b < len(active) - 1:
            active[a:b + 1] = True
    moves = []
    for a, b in _runs(active):
        if b - a + 1 < 3:
            continue
        a0 = max(0, a - 1)
        dx, dy = cx[b] - cx[a0], cy[b] - cy[a0]
        path = np.concatenate([[0], np.cumsum(speed[a0 + 1:b + 1])])
        dist = math.hypot(dx, dy)
        zoom = sc[b] / sc[a0]
        move = {"start_frame": int(fr[a0]), "end_frame": int(fr[b]), "frames": int(fr[b] - fr[a0]), "duration": float((fr[b] - fr[a0]) / fps),
                "from": [round(float(cx[a0]), 1), round(float(cy[a0]), 1)], "to": [round(float(cx[b]), 1), round(float(cy[b]), 1)],
                "dx": round(float(dx), 1), "dy": round(float(dy), 1), "scale_from": round(float(sc[a0]), 4), "scale_to": round(float(sc[b]), 4)}
        dur = (fr[b] - fr[a0]) / fps
        if dist > 3:
            # progress along the start → end line (also reveals an overshoot)
            proj = ((cx[a0:b + 1] - cx[a0]) * dx + (cy[a0:b + 1] - cy[a0]) * dy) / (dist * dist)
            fit = fit_easing(proj, duration_s=dur)
            if fit.get("ok"):
                move["position_easing"] = {k2: v for k2, v in fit.items() if k2 != "progress"}
                move["position_easing_text"] = describe(fit)
                move["position_progress"] = fit["progress"]
        if abs(math.log(zoom)) > 0.02:
            fit = fit_easing(np.log(sc[a0:b + 1]), duration_s=dur)
            if fit.get("ok"):
                move["scale_easing"] = {k2: v for k2, v in fit.items() if k2 != "progress"}
                move["scale_easing_text"] = describe(fit)
                move["scale_progress"] = fit["progress"]
        moves.append(move)

    name = args.name or f"track_f{f0:04d}_{box_src[0]}-{box_src[1]}-{box_src[2]}-{box_src[3]}"
    out = {"reference_frame": f0, "box": {"x": box_src[0], "y": box_src[1], "w": box_src[2], "h": box_src[3]}, "fps": fps,
           "tracked_range": [int(fr[0]), int(fr[-1])], "requested_range": [fa, fb], "moves": moves, "path": rows,
           "units": "cx/cy: center of the element in source pixels; scale: size relative to the reference frame; quality: similarity to the template (0-1)"}
    jpath = save_json(wd.probes_dir / f"{name}.json", out)

    # visual check: the tracked box drawn on frames spread out over the range
    pick = sorted(set([idx[0], idx[-1], ref_idx] + [idx[int(q)] for q in np.linspace(0, len(idx) - 1, 10)]))
    tiles, labels = [], []
    colour = video.get_many([fa + j for j in pick], width=Wk if s != 1 else None)
    for j in pick:
        img = colour[fa + j].copy()
        q = np.round(np.array(res[j]["quad"])).astype(np.int32)
        cv2.polylines(img, [q], True, (33, 250, 214) if j != ref_idx else (60, 60, 255), 3)
        tiles.append(img)
        ql = res[j]["quality"]
        labels.append(f"f{fa + j:04d} · {(fa + j) / fps:.3f}s · q={ql:.2f}" + (" · REFERENCE" if j == ref_idx else ""))
    spath = save_image(wd.probes_dir / f"{name}_check.png", make_sheet(tiles, labels, cols=4, tile_w=470, title=f"tracking {name} — check that the box sticks to the element"))
    ppath = _plot_track(wd, name, rows, moves, f0)

    q = np.array([r["quality"] for r in rows])
    print(f"tracked from f{int(fr[0]):04d} to f{int(fr[-1]):04d} ({len(rows)} frames; requested f{fa:04d}-f{fb:04d}) · median similarity {np.nanmedian(q):.2f}")
    if int(fr[0]) > fa or int(fr[-1]) < fb:
        print("  tracking stopped before the end of the range: element lost (blur, leaving the frame, change of appearance)")
    weak = [int(r["frame"]) for r in rows if not (r["quality"] >= 0.5)]
    if weak:
        print(f"  {len(weak)} frame(s) with weak or unmeasurable similarity (f{weak[0]:04d}…f{weak[-1]:04d}): approximate positions on these frames"
              " — motion blur, element at the frame edge or whose content changes. Look at the check sheet;"
              " if the scale drifts wrongly, run again with --model translation.")
    print(f"  reference f{f0:04d}: center ({box_src[0] + box_src[2] / 2:.0f}, {box_src[1] + box_src[3] / 2:.0f}), size {box_src[2]}×{box_src[3]}")
    print(f"  start  f{int(fr[0]):04d}: center ({cx[0]:.0f}, {cy[0]:.0f}), scale ×{sc[0]:.3f}")
    print(f"  end    f{int(fr[-1]):04d}: center ({cx[-1]:.0f}, {cy[-1]:.0f}), scale ×{sc[-1]:.3f}")
    for m in moves:
        print(f"  move f{m['start_frame']:04d}→f{m['end_frame']:04d} ({m['frames']} fr, {m['duration']:.2f}s): ({m['from'][0]:.0f},{m['from'][1]:.0f}) → ({m['to'][0]:.0f},{m['to'][1]:.0f})"
              f"  Δ=({m['dx']:+.0f},{m['dy']:+.0f}) px · scale ×{m['scale_from']:.3f} → ×{m['scale_to']:.3f}")
        if m.get("position_easing_text"):
            print(f"      position: {m['position_easing_text']}")
        if m.get("scale_easing_text"):
            print(f"      scale:    {m['scale_easing_text']}")
    if not moves:
        print("  element still over the tracked range")
    print(f"→ {jpath}\n→ {spath}\n→ {ppath}")
    return 0


def _plot_track(wd, name, rows, moves, f0):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fr = [r["frame"] for r in rows]
    fig, axes = plt.subplots(4, 1, figsize=(14, 8), sharex=True, facecolor="#111")
    for ax, (key, title, color) in zip(axes, [("cx", "center x (px)", "#7fd4ff"), ("cy", "center y (px)", "#ffb36b"),
                                               ("scale", "scale (×)", "#d6fa21"), ("quality", "similarity to the template", "#bbbbbb")]):
        ax.set_facecolor("#111")
        ax.plot(fr, [r[key] for r in rows], color=color, lw=1.4, marker="o", ms=2.5)
        ax.set_title(title, color="#ddd", fontsize=10, loc="left")
        ax.tick_params(colors="#aaa", labelsize=8)
        ax.grid(color="#333", lw=0.5)
        ax.axvline(f0, color="#ff5050", lw=1, ls="--")
        for m in moves:
            ax.axvspan(m["start_frame"], m["end_frame"], color="#d6fa21", alpha=0.08)
        for sp in ax.spines.values():
            sp.set_color("#444")
    axes[1].invert_yaxis()
    axes[-1].set_xlabel("frame (red dashed line = reference, bands = detected moves)", color="#aaa", fontsize=9)
    fig.tight_layout()
    path = wd.probes_dir / f"{name}_curves.png"
    fig.savefig(path, dpi=100, facecolor="#111")
    plt.close(fig)
    return path


# --------------------------------------------------------------------------
# Watching a fixed zone
# --------------------------------------------------------------------------


def cmd_watch(args):
    import cv2
    import numpy as np

    from .common import hex_of

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    box = parse_box(args.box, video.w, video.h)
    fa = int(round(parse_time(args.t0, fps) * fps)) if args.t0 else 0
    fb = int(round(parse_time(args.t1, fps) * fps)) if args.t1 else video.n - 1
    rows, crops = [], {}
    prev = None
    skipped = 0

    def note(i, img):
        nonlocal prev
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        d = float(cv2.absdiff(gray, prev).mean()) if prev is not None else 0.0
        mean = img.reshape(-1, 3).mean(axis=0)[::-1]
        rows.append({"frame": i, "t": i / fps, "change": d, "luma": float(gray.mean()), "contrast": float(gray.std()),
                     "sharpness": float(cv2.Laplacian(gray, cv2.CV_64F).var()), "mean_color": hex_of(mean)})
        crops[i] = img
        prev = gray

    if args.follow:
        # the zone follows the camera: compose the frame-by-frame transforms from the placement time
        fref = int(round(parse_time(args.follow, fps) * fps))
        pf = wd.load_data("motion", hint="motion")["per_frame"]
        cxv, cyv = video.w / 2.0, video.h / 2.0

        def step(i):
            sc = pf["scale"][i]
            return np.array([[sc, 0, cxv * (1 - sc) + pf["dx"][i]], [0, sc, cyv * (1 - sc) + pf["dy"][i]], [0, 0, 1.0]])

        T = {fref: np.eye(3)}
        cur = np.eye(3)
        for i in range(fref + 1, fb + 1):
            cur = step(i) @ cur
            T[i] = cur
        cur = np.eye(3)
        for i in range(fref, fa, -1):
            cur = np.linalg.inv(step(i)) @ cur
            T[i - 1] = cur
        bx, by, bw, bh = box
        for i, img in video.frames(fa, fb + 1, 1):
            M = T.get(i)
            if M is None:
                continue
            x0, y0 = M[0, 0] * bx + M[0, 2], M[1, 1] * by + M[1, 2]
            x1, y1 = M[0, 0] * (bx + bw) + M[0, 2], M[1, 1] * (by + bh) + M[1, 2]
            if x0 < 0 or y0 < 0 or x1 > video.w or y1 > video.h or x1 - x0 < 4 or y1 - y0 < 4:
                skipped += 1
                prev = None  # the zone leaves the frame: do not compare across the gap
                continue
            # sub-pixel crop brought back to the zone's original size
            A = np.array([[(x1 - x0) / bw, 0, x0], [0, (y1 - y0) / bh, y0]], dtype=np.float64)
            patch = cv2.warpAffine(img, A, (bw, bh), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
            note(i, patch)
    else:
        for i, img in video.frames(fa, fb + 1, 1, crop=box):
            note(i, img)
    if not rows:
        die("no frame in this range")
    change = np.array([r["change"] for r in rows])
    moving = change > args.threshold
    for a, b in _runs(~moving):
        if b - a + 1 <= 1 and a > 0 and b < len(moving) - 1:
            moving[a:b + 1] = True
    events, states = [], []
    for a, b in _runs(moving):
        events.append({"start_frame": rows[a]["frame"], "end_frame": rows[b]["frame"], "frames": b - a + 1, "mid_frame": rows[(a + b) // 2]["frame"],
                       "t0": rows[a]["t"], "peak_change": float(change[a:b + 1].max()),
                       "luma_from": rows[max(0, a - 1)]["luma"], "luma_to": rows[b]["luma"]})
    for a, b in _runs(~moving):
        states.append({"start_frame": rows[a]["frame"], "end_frame": rows[b]["frame"], "frames": b - a + 1,
                       "mean_color": rows[b]["mean_color"], "luma": rows[b]["luma"]})
    name = args.name or f"watch_{box[0]}-{box[1]}-{box[2]}-{box[3]}_f{fa:04d}-f{fb:04d}"
    jpath = save_json(wd.probes_dir / f"{name}.json", {"box": box, "threshold": args.threshold, "events": events, "states": states, "per_frame": rows})
    # sheet: one held state per thumbnail (the last frame of each state), then the middle of each change
    marks = [(s["end_frame"], f"held state f{s['start_frame']:04d}-f{s['end_frame']:04d}") for s in states]
    marks += [(e["mid_frame"], f"change f{e['start_frame']:04d}-f{e['end_frame']:04d}") for e in events]
    marks.sort()
    marks = marks[:48]
    tiles = [crops[f] for f, _ in marks]
    spath = None
    if tiles:
        cols = 6 if box[2] / box[3] < 1.5 else 4 if box[2] / box[3] < 3.5 else 2
        spath = save_image(wd.probes_dir / f"{name}.png", make_sheet(tiles, [m[1] for m in marks], cols=cols, tile_w=min(box[2] * 2, 1900 // cols),
                                                                   title=f"zone {box} — successive states and changes"))
    print(f"zone {box} · f{fa:04d}-f{fb:04d} · {len(events)} change(s), {len(states)} held state(s)"
          + (f" · zone following the camera from f{int(round(parse_time(args.follow, fps) * fps)):04d}" if args.follow else "")
          + (f" · {skipped} frame(s) where the zone is out of frame" if skipped else ""))
    for e in events[:60]:
        print(f"  change f{e['start_frame']:04d}→f{e['end_frame']:04d} ({e['frames']} fr, {tc(e['t0'])})  peak {e['peak_change']:.1f}  brightness {e['luma_from']:.0f} → {e['luma_to']:.0f}")
    print(f"→ {jpath}" + (f"\n→ {spath}" if spath else ""))
    return 0


def cmd_ease(args):
    from .easing import describe, fit_easing

    try:
        vals = [float(x) for x in args.values.replace(";", ",").split(",") if x.strip()]
    except ValueError:
        die("--values expects comma-separated numbers")
    dur = (len(vals) - 1) / args.fps if args.fps else None
    fit = fit_easing(vals, duration_s=dur)
    if not fit.get("ok"):
        die(fit.get("reason", "fitting failed"))
    print(describe(fit))
    print("ranking:")
    for r in fit["ranking"]:
        print(f"  {r['name']:<16} gap {r['rmse']:.4f}  cubic-bezier({', '.join(f'{x:g}' for x in r['bezier'])})")
    print(f"fitted cubic-bezier: ({', '.join(f'{x:g}' for x in fit['bezier'])})  gap {fit['bezier_rmse']}")
    print(f"50% of the travel at {fit['t50']} of the time · 90% at {fit['t90']}" + (f" · duration {dur:.3f}s" if dur else ""))
    if fit.get("spring"):
        print(f"spring: {fit['spring']}")
    return 0


# --------------------------------------------------------------------------
# Exportable camera path
# --------------------------------------------------------------------------


def chain_transforms(pf, size, fref: int, lo: int, hi: int) -> dict:
    """Transform (3×3) from frame `fref` to each frame from `lo` to `hi`, through the frame-by-frame chain of `motion`.

    A point placed at p on frame `fref` is displayed at T[i]·p on frame i, as long as the camera is the only motion.
    """
    import numpy as np

    w, h = size
    cx, cy = w / 2.0, h / 2.0

    def step(i):
        """Transform from frame i-1 to frame i (3×3)."""
        sc, th = pf["scale"][i], math.radians(pf["rot"][i])
        c, sn = sc * math.cos(th), sc * math.sin(th)
        return np.array([[c, -sn, cx - c * cx + sn * cy + pf["dx"][i]], [sn, c, cy - sn * cx - c * cy + pf["dy"][i]], [0, 0, 1]])

    T = {fref: np.eye(3)}
    cur = np.eye(3)
    for i in range(fref + 1, hi + 1):
        cur = step(i) @ cur
        T[i] = cur
    cur = np.eye(3)
    for i in range(fref, lo, -1):
        # before the reference: T[i-1] = step(i)⁻¹ ∘ T[i] (order matters as soon as there is zoom)
        cur = np.linalg.inv(step(i)) @ cur
        T[i - 1] = cur
    return T


def cmd_campath(args):
    import numpy as np

    wd = Workdir(args.workdir)
    fps = wd.fps
    w, h = wd.size
    mo = wd.load_data("motion", hint="motion")
    pf = mo["per_frame"]
    n = mo["n_frames"]
    fa = int(round(parse_time(args.t0, fps) * fps))
    fb = int(round(parse_time(args.t1, fps) * fps))
    fref = int(round(parse_time(args.ref, fps) * fps)) if args.ref else fa
    fa, fb = max(0, min(fa, fb)), min(n - 1, max(fa, fb))
    cx, cy = w / 2.0, h / 2.0
    lo, hi = min(fa, fref), max(fb, fref)
    broken = [i for i in range(lo + 1, hi + 1) if not pf["ok"][i]]
    T = chain_transforms(pf, (w, h), fref, lo, hi)
    keys = sorted((set(range(fa, fb + 1, max(1, args.every))) | {fa, fb}) | ({fref} if fa <= fref <= fb else set()))
    # Direct realignment: the frame-by-frame chain drifts a little; as soon as a keyframe shares enough scenery with the
    # reference (or, failing that, with the nearest keyframe already realigned), link it by direct matching.
    video = wd.video()
    final, source = {fref: np.eye(3)}, {fref: "reference"}
    if not args.chain_only:
        feats = _sift_feats(video, keys + [fref])

        def as_mat(sc, t):
            return np.array([[sc, 0, t[0]], [0, sc, t[1]], [0, 0, 1.0]])

        def link(src, dst):
            """Direct transform src → dst, guided by the chain; None if the matching fails."""
            if src not in feats or dst not in feats:
                return None
            C = T[dst] @ np.linalg.inv(T[src])
            d = _guided_direct(feats[src], feats[dst], float(C[0, 0]), C[:2, 2], w)
            return (as_mat(d["s"], d["t"]), d["inliers"]) if d else None

        for seq in (sorted(k for k in keys if k > fref), sorted((k for k in keys if k < fref), reverse=True)):
            prev = fref
            for kf in seq:
                got = link(fref, kf)
                if got and got[1] >= 20:
                    final[kf], source[kf] = got[0], f"direct to the reference ({got[1]} points)"
                else:
                    got = link(prev, kf) if prev != fref else None
                    if got and got[1] >= 20:
                        final[kf], source[kf] = got[0] @ final[prev], f"direct to f{prev:04d} ({got[1]} points)"
                    else:
                        final[kf], source[kf] = T[kf] @ np.linalg.inv(T[prev]) @ final[prev], f"chain from f{prev:04d}"
                prev = kf
    rows = []
    for i in keys:
        M = final.get(i, T[i])
        zoom = math.hypot(M[0, 0], M[1, 0])
        rot = math.degrees(math.atan2(M[1, 0], M[0, 0]))
        ctr = M @ np.array([cx, cy, 1.0])
        rows.append({"frame": i, "t": i / fps, "zoom": zoom, "rot_deg": rot, "tx": float(M[0, 2]), "ty": float(M[1, 2]),
                     "center_shift_x": float(ctr[0] - cx), "center_shift_y": float(ctr[1] - cy), "source": source.get(i, "chain"),
                     "css_matrix": f"matrix({M[0, 0]:.5f}, {M[1, 0]:.5f}, {M[0, 1]:.5f}, {M[1, 1]:.5f}, {M[0, 2]:.2f}, {M[1, 2]:.2f})"})
    for i in keys:  # point conversions use the best known transform
        T[i] = final.get(i, T[i])
    points = []
    for spec in args.point:
        try:
            xy, at = spec.split("@")
            px, py = [float(v) for v in xy.split(",")]
            fi = int(round(parse_time(at, fps) * fps))
        except ValueError:
            die("--point expects x,y@time")
        if fi not in T:
            die(f"the point at f{fi} is outside the computed range (f{lo}-f{hi})")
        wpt = np.linalg.inv(T[fi]) @ np.array([px, py, 1.0])
        points.append({"screen": [px, py], "frame": fi, "world": [float(wpt[0]), float(wpt[1])]})
    out = {"reference_frame": fref, "range": [fa, fb], "fps": fps, "frame_size": [w, h], "keyframes": rows, "points": points,
           "unreliable_frames": broken,
           "how_to_use": "The \"world\" is the screen as it is on the reference frame (pixels, origin at the top left). At each keyframe, "
                         "a world point p is displayed on screen at zoom·R·p + (tx, ty). Apply `css_matrix` (transform-origin: 0 0) to the layer "
                         "that contains the whole scene, and interpolate between keyframes (zoom on a log scale)."}
    path = save_json(wd.probes_dir / f"campath_f{fa:04d}-f{fb:04d}_ref{fref:04d}.json", out)
    print(f"camera path f{fa:04d} → f{fb:04d} · world = screen at f{fref:04d} · one keyframe every {args.every} frames")
    if broken:
        print(f"  WARNING: {len(broken)} frame(s) without a reliable measurement in the range (f{broken[0]:04d}…f{broken[-1]:04d}): the path is wrong beyond them."
              " Choose a range and a reference on the same side of a transition.")
    print("  frame      t      zoom        tx        ty   measured by")
    for r in rows:
        print(f"  f{r['frame']:04d}  {r['t']:6.3f}  {r['zoom']:7.4f}  {r['tx']:8.1f}  {r['ty']:8.1f}   {r['source']}")
    for q in points:
        print(f"  screen point ({q['screen'][0]:.0f},{q['screen'][1]:.0f}) at f{q['frame']:04d} → world ({q['world'][0]:.1f}, {q['world'][1]:.1f})")
    print(f"→ {path}")
    return 0


# --------------------------------------------------------------------------
# Direct alignment of two frames
# --------------------------------------------------------------------------


def cmd_align(args):
    """Matches two frames by SIFT points: independent of the frame-by-frame chain, hence without drift."""
    import cv2
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    fa = int(round(parse_time(args.a, fps) * fps))
    fb = int(round(parse_time(args.b, fps) * fps))
    A, B = video.get(fa), video.get(fb)
    if A is None or B is None:
        die("frame out of range")
    sift = cv2.SIFT_create(nfeatures=6000, contrastThreshold=0.02)
    ka, da = sift.detectAndCompute(cv2.cvtColor(A, cv2.COLOR_BGR2GRAY), None)
    kb, db = sift.detectAndCompute(cv2.cvtColor(B, cv2.COLOR_BGR2GRAY), None)
    if da is None or db is None or len(ka) < 8 or len(kb) < 8:
        die("not enough detail in these frames to match them")
    good = []
    for ms in cv2.BFMatcher(cv2.NORM_L2).knnMatch(da, db, k=2):
        if len(ms) == 2 and ms[0].distance < 0.8 * ms[1].distance:
            good.append(ms[0])
    if len(good) < 8:
        die(f"only {len(good)} common points: these two frames probably do not show the same scenery")
    pa = np.float32([ka[m.queryIdx].pt for m in good])
    pb = np.float32([kb[m.trainIdx].pt for m in good])
    M, inl = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=2.5, maxIters=5000, confidence=0.999)
    if M is None or inl is None or inl.sum() < 8:
        die("no consistent transform found between these two frames")
    inl = inl.ravel().astype(bool)
    zoom = math.hypot(M[0, 0], M[1, 0])
    rot = math.degrees(math.atan2(M[1, 0], M[0, 0]))
    if abs(rot) < 0.15:  # no real rotation: refit translation + zoom only, more stable
        ai, bi = pa[inl].astype(np.float64), pb[inl].astype(np.float64)
        am, bm = ai.mean(axis=0), bi.mean(axis=0)
        zoom = float(((ai - am) * (bi - bm)).sum() / ((ai - am) ** 2).sum())
        t = bm - zoom * am
        M = np.array([[zoom, 0, t[0]], [0, zoom, t[1]]])
        rot = 0.0
    resid = np.linalg.norm((pa[inl] @ M[:, :2].T + M[:, 2]) - pb[inl], axis=1)
    cx, cy = video.w / 2.0, video.h / 2.0
    ctr = M @ np.array([cx, cy, 1.0])
    warped = cv2.warpAffine(A, M, (video.w, video.h))
    blend = cv2.addWeighted(warped, 0.5, B, 0.5, 0)
    sheet = make_sheet([A, B, blend], [f"A f{fa:04d}", f"B f{fb:04d}", "A realigned on B (50/50 overlay: sharp = good alignment)"], cols=3, tile_w=640)
    path = save_image(wd.probes_dir / f"align_f{fa:04d}_f{fb:04d}.png", sheet)
    out = {"a": fa, "b": fb, "zoom": zoom, "rot_deg": rot, "tx": float(M[0, 2]), "ty": float(M[1, 2]), "matches": len(good), "inliers": int(inl.sum()),
           "residual_px_median": float(np.median(resid)), "points": []}
    print(f"f{fa:04d} → f{fb:04d}: zoom ×{zoom:.4f} · rotation {rot:.2f}° · the center of A ends up at ({ctr[0]:.1f}, {ctr[1]:.1f}) in B")
    print(f"  a point (x, y) of A is at ({zoom:.4f}·x {M[0, 2]:+.1f}, {zoom:.4f}·y {M[1, 2]:+.1f}) in B" if rot == 0.0 else f"  matrix A→B: {np.round(M, 4).tolist()}")
    print(f"  {int(inl.sum())} consistent points out of {len(good)} matched · median gap {np.median(resid):.2f} px"
          + ("  ⚠ few points: fragile result, check the overlay" if inl.sum() < 20 else ""))
    for spec in args.point:
        try:
            px, py = [float(v) for v in spec.split(",")]
        except ValueError:
            die("--point expects x,y")
        q = M @ np.array([px, py, 1.0])
        out["points"].append({"a": [px, py], "b": [float(q[0]), float(q[1])]})
        print(f"  point A ({px:.0f},{py:.0f}) → B ({q[0]:.1f}, {q[1]:.1f})")
    save_json(wd.probes_dir / f"align_f{fa:04d}_f{fb:04d}.json", out)
    print(f"→ {path}")
    return 0
