"""`capy pieces`: what moves in a surveyed tableau.

A tableau card describes a still frame. It does not say how a label came in, what lives while the tableau holds, nor
what is a separate piece. `pieces` measures it: it reads again the frames of the shot around the tableau frame, brings
them back into the frame of that picture with the camera already measured by `motion`, then tracks each shape of the
survey from frame to frame.

For each shape it knows whether it is in place, absent, or elsewhere (smaller, narrower, shifted, rotated), and what
it is attached to: the scenery, which follows the camera, or the screen, like an overlay. From this it derives, per
element of the survey, an entry (instant, fade, growing, opening, sliding, uncovering), a life (fixed, looping,
deforming, with its period, its amplitude and its pivot) and an exit.

Everything is measured at 960 px wide, one frame out of two at 60 frames per second; dimensions are given in video
pixels. What the measurement cannot track (a gradient shape, a shape that crosses another of the same tint) is stated
in the survey, not guessed.
"""
from __future__ import annotations

import math
from pathlib import Path

from .common import Workdir, add_workdir, die, load_json, make_sheet, parse_time, save_image, save_json, tc

AW = 960            # analysis width, in pixels
TOL = 18            # tint gap tolerated between two frames of a compressed video (levels, per channel)
NORM = 24           # side of the grid where two silhouettes are compared, each brought back to its box
# xl, xr, xt, xb: share of the silhouette that changed, per half of its box; simr: similarity once the shape is rotated back by the measured angle
FIELDS = ("x", "y", "w", "h", "area", "cx", "cy", "angle", "elong", "sim", "xl", "xr", "xt", "xb", "simr")
MEASUREMENT_VERSION = 4          # version of the measurement written in motion.json: `--all` redoes the surveys of an earlier version


def register(sub):
    p = sub.add_parser("pieces", help="what moves in a surveyed tableau: entries, loops, separate pieces, attachment to the scenery or the screen → tableaux/<name>/motion.json, MOTION.md, sheets")
    add_workdir(p)
    p.add_argument("--spec", help="analyst survey (JSON) of the tableau to measure")
    p.add_argument("--all", action="store_true", help="measures every tableau that has a card; skips those already measured by this version of the tool, unless --refresh")
    p.add_argument("--refresh", action="store_true", help="redoes the measurement even if it exists")
    p.add_argument("--rewrite", action="store_true", help="rewrites the notices and the cards from the measurements already made, without reading the video again")
    p.add_argument("--from", dest="t0", help="start of the range to explore (default: up to --reach seconds before the tableau frame, within its shot)")
    p.add_argument("--to", dest="t1", help="end of the range to explore")
    p.add_argument("--reach", type=float, default=15.0, help="seconds explored at most on each side of the tableau frame (default 15)")
    p.set_defaults(func=cmd_pieces)


# --------------------------------------------------------------------------
# Measurement: each shape, frame by frame
# --------------------------------------------------------------------------


def _axis(mask):
    """Area, center, direction of the major axis (degrees, between 0 and 180) and elongation of a silhouette, from its moments."""
    import cv2
    import numpy as np

    mm = cv2.moments(np.ascontiguousarray(mask, dtype=np.uint8), binaryImage=True)
    a = mm["m00"]
    if a < 6:
        return float(a), 0.0, 0.0, 0.0, 1.0
    half = math.sqrt(4 * mm["mu11"] ** 2 + (mm["mu20"] - mm["mu02"]) ** 2)
    l1, l2 = (mm["mu20"] + mm["mu02"] + half) / 2, (mm["mu20"] + mm["mu02"] - half) / 2
    ang = math.degrees(0.5 * math.atan2(2 * mm["mu11"], mm["mu20"] - mm["mu02"])) % 180.0
    return float(a), mm["m10"] / a, mm["m01"] / a, ang, float(math.sqrt(max(l1, 1e-9) / max(l2, 1e-9)))


def _norm(mask):
    """Silhouette brought back to its box, on a NORM × NORM grid."""
    import cv2
    import numpy as np

    return cv2.resize(mask.astype(np.float32), (NORM, NORM), interpolation=cv2.INTER_AREA) >= 0.5


def _prepare(ref, lab, regs, ids, size):
    """What must be known of each tracked shape, at the tableau frame: box, tint, silhouette, search window."""
    import cv2
    import numpy as np

    aw, ah = size
    out = []
    for rid in ids:
        r = regs[rid]
        m = lab == rid
        ys, xs = np.nonzero(m)
        if len(xs) < 20:
            continue
        x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
        px = ref[ys, xs].astype(np.float32)
        tint = np.median(px, axis=0)
        # a varying tint cannot be tracked by its color; edge smoothing and letters carried by the shape do not count
        if r.get("gradient") or float((np.abs(px - tint).max(axis=1) <= TOL).mean()) < 0.7:
            continue
        bw, bh = x1 - x0, y1 - y0
        if min(bw, bh) < 4:
            continue
        mg = int(max(10, 0.6 * max(bw, bh)))
        wx0, wy0, wx1, wy1 = max(0, x0 - mg), max(0, y0 - mg), min(aw, x1 + mg), min(ah, y1 + mg)
        d = int(max(2, round(0.12 * min(bw, bh))))
        sub = m[wy0:wy1, wx0:wx1].astype(np.uint8)
        dil = cv2.dilate(sub, np.ones((2 * d + 1, 2 * d + 1), np.uint8)) > 0
        # an edge that is not one: if the shape's tint continues into its neighbors (a band of a gradient, two twin flats), its color does not delimit it
        ring = (cv2.dilate(sub, np.ones((7, 7), np.uint8)) > 0) & ~(cv2.dilate(sub, np.ones((3, 3), np.uint8)) > 0)
        bleed = float((np.abs(ref[wy0:wy1, wx0:wx1][ring].astype(np.float32) - tint).max(axis=1) <= TOL).mean()) if ring.any() else 0.0
        if bleed > 0.55:
            continue
        ry, rx = np.nonzero(ring)
        _, mcx, mcy, ang, el = _axis(m[y0:y1, x0:x1])
        c = tint.round().astype(np.int16)
        out.append({"id": rid, "box": (x0, y0, bw, bh), "area": int(len(xs)), "c": c, "lo": np.clip(c - TOL, 0, 255).astype(np.uint8), "hi": np.clip(c + TOL, 0, 255).astype(np.uint8),
                    "mg": mg, "d": d, "dil": dil, "ring": ((ry + wy0) * aw + rx + wx0).astype(np.int64), "ring0": bleed, "m": m[y0:y1, x0:x1].copy(), "norm": _norm(m[y0:y1, x0:x1]), "cx": x0 + mcx, "cy": y0 + mcy, "angle": ang, "elong": el})
    return out




def _whole(box, r) -> bool:
    """The last time it was seen, the shape had its full size: it was sliding, it was neither growing nor opening."""
    bw, bh = r["box"][2], r["box"][3]
    return box is not None and abs(box[2] - bw) <= 0.15 * bw + 1 and abs(box[3] - bh) <= 0.15 * bh + 1


def _find(X, r, valid=None, last=None, wide: int = 0, color=None):
    """Where shape `r` is in frame `X`: the patch of its tint that touches its place (or its last known place), otherwise a patch of its size very close by.

    `valid` is the field mask (uint8). Returns (x, y, w, h, area, cx, cy, angle, elongation, silhouette similarity) or None if it is not there.
    """
    import cv2
    import numpy as np

    ah, aw = X.shape[:2]
    bw, bh = r["box"][2], r["box"][3]
    lx, ly, lw, lh = r["box"] if last is None else last
    mg = wide or r["mg"]
    wx0, wy0, wx1, wy1 = max(0, lx - mg), max(0, ly - mg), min(aw, lx + lw + mg), min(ah, ly + lh + mg)
    if wx1 - wx0 < 2 or wy1 - wy0 < 2:
        return None
    if color is None:
        K = cv2.inRange(X[wy0:wy1, wx0:wx1], r["lo"], r["hi"])
    else:
        K = cv2.inRange(X[wy0:wy1, wx0:wx1], np.clip(color - TOL, 0, 255).astype(np.uint8), np.clip(color + TOL, 0, 255).astype(np.uint8))
    if valid is not None:
        K = cv2.bitwise_and(K, valid[wy0:wy1, wx0:wx1])
    a0 = r["area"]
    if cv2.countNonZero(K) < max(4, 0.03 * a0):
        return None
    n, lb, st, ct = cv2.connectedComponentsWithStats(K, connectivity=8)
    ids = []
    if not wide:
        if last is None:
            near = lb[r["dil"]]
        else:
            d = r["d"]
            near = lb[max(0, ly - d - wy0):max(0, ly + lh + d - wy0), max(0, lx - d - wx0):max(0, lx + lw + d - wx0)]
        # a patch much larger than the shape: it has merged into a neighbor of the same tint, it is not tracked that way
        ids = [int(i) for i in np.unique(near) if i > 0 and st[i, cv2.CC_STAT_AREA] <= 2.2 * a0]
    if not ids and color is None and _whole(last, r):             # whole and already on its way: a patch of its size, very close to its last place
        ar, cw, chh = st[1:, cv2.CC_STAT_AREA], st[1:, cv2.CC_STAT_WIDTH], st[1:, cv2.CC_STAT_HEIGHT]
        cand = np.nonzero((ar >= 0.6 * a0) & (ar <= 1.4 * a0) & (np.abs(cw - bw) <= 0.2 * bw + 2) & (np.abs(chh - bh) <= 0.2 * bh + 2))[0] + 1
        if len(cand):
            ox, oy = lx + lw / 2.0 - wx0, ly + lh / 2.0 - wy0
            ids = [int(cand[int(np.argmin((ct[cand, 0] - ox) ** 2 + (ct[cand, 1] - oy) ** 2))])]
    if not ids:
        return None
    bx0 = int(min(st[i, cv2.CC_STAT_LEFT] for i in ids))
    by0 = int(min(st[i, cv2.CC_STAT_TOP] for i in ids))
    bx1 = int(max(st[i, cv2.CC_STAT_LEFT] + st[i, cv2.CC_STAT_WIDTH] for i in ids))
    by1 = int(max(st[i, cv2.CC_STAT_TOP] + st[i, cv2.CC_STAT_HEIGHT] for i in ids))
    sub = lb[by0:by1, bx0:bx1]
    sel = (sub == ids[0]) if len(ids) == 1 else np.isin(sub, ids)
    area, cx, cy, ang, el = _axis(sel)
    if area < max(4, 0.03 * a0):
        return None
    nm = _norm(sel)
    sim = float((nm & r["norm"]).sum() / max(1, (nm | r["norm"]).sum()))
    sides = (np.nan,) * 5
    if last is None and not wide and color is None:
        # where the silhouette changed: what differs from the shape in its place, in each half of its box (a cloth held by one edge does not change on that side)
        hx, hy = r["box"][0] - wx0, r["box"][1] - wy0
        x = np.zeros(K.shape, bool)
        x[by0:by1, bx0:bx1] = sel
        x[hy:hy + bh, hx:hx + bw] ^= r["m"]
        mx, my = hx + bw // 2, hy + bh // 2
        simr = np.nan
        da = (ang - r["angle"] + 90.0) % 180.0 - 90.0
        if abs(da) >= 4 and r["elong"] >= 1.5 and el >= 1.5:
            # a real rotation: rotated back by the measured angle and brought back onto its center, the shape recovers its silhouette. A rippling cloth does not.
            fm = np.zeros(K.shape, np.uint8)
            fm[by0:by1, bx0:bx1] = sel
            home = np.zeros(K.shape, bool)
            home[hy:hy + bh, hx:hx + bw] = r["m"]
            best = 0.0
            for sign in (1.0, -1.0):
                M = cv2.getRotationMatrix2D((cx + bx0, cy + by0), sign * da, 1.0)
                M[0, 2] += r["cx"] - wx0 - (cx + bx0)
                M[1, 2] += r["cy"] - wy0 - (cy + by0)
                back = cv2.warpAffine(fm, M, (K.shape[1], K.shape[0]), flags=cv2.INTER_NEAREST) > 0
                best = max(best, float((back & home).sum()) / max(1.0, float((back | home).sum())))
            simr = best
        sides = (float(x[:, :mx].sum()) / a0, float(x[:, mx:].sum()) / a0, float(x[:my].sum()) / a0, float(x[my:].sum()) / a0, simr)
    return (bx0 + wx0, by0 + wy0, bx1 - bx0, by1 - by0, area, cx + bx0 + wx0, cy + by0 + wy0, ang, el, sim) + sides


def _rigid(got, r) -> bool:
    """The shape found again kept its size and its silhouette: it only moved."""
    bw, bh = r["box"][2], r["box"][3]
    return got[9] >= 0.8 and abs(got[2] - bw) <= 0.12 * bw + 1 and abs(got[3] - bh) <= 0.12 * bh + 1 and 0.8 <= got[4] / r["area"] <= 1.2


def measure(wd: Workdir, fi: dict, reach: float = 15.0, t0=None, t1=None):
    """Reads again the frames around the tableau, step by step outward from its own, and returns the state of each shape of the survey at each frame read."""
    import cv2
    import numpy as np

    from .cmd_motion import chain_transforms

    f = int(fi["image"])
    w, h = wd.size
    fps = wd.fps
    sc = AW / w
    ah = max(2, int(round(h * sc)))
    name = f"regions_f{f:04d}"
    jp, lp = wd.probes_dir / f"{name}.json", wd.probes_dir / f"{name}_labels.png"
    if not jp.exists() or not lp.exists():
        die(f"shapes of f{f} not found: redo the card with `capy layers`")
    rj = load_json(jp)
    regs = {r["id"]: r for r in rj["regions"]}
    full = cv2.imread(str(lp), cv2.IMREAD_UNCHANGED).astype(np.int32)
    ys = np.minimum(h - 1, ((np.arange(ah) + 0.5) / sc).astype(int))
    xs = np.minimum(w - 1, ((np.arange(AW) + 0.5) / sc).astype(int))
    lab = full[ys][:, xs]
    nlab = int(lab.max()) + 1
    video = wd.video()
    ref = video.get(f, width=AW)

    # the elements of the survey: who each shape belongs to, and which ones are background
    owner, els = {}, []
    for ci, c in enumerate(fi["layers"]):
        for e in c["elements"]:
            ids = [rid for rid in e.get("shape_ids", []) if rid < nlab]
            if not ids:
                continue
            els.append({"name": e["name"], "layer": c["name"], "depth": ci, "ids": np.array(ids, int), "box": e.get("box")})
            for rid in ids:
                owner[rid] = len(els) - 1
    area = np.bincount(lab.ravel(), minlength=nlab).astype(np.float64)
    cand = sorted((rid for rid in owner if 24 <= area[rid] <= 0.25 * AW * ah), key=lambda rid: -area[rid])[:320]
    tracked = _prepare(ref, lab, regs, cand, (AW, ah))
    for r in tracked:
        # its settled size, measured the way it will be measured on the other frames: by the patch of its tint. The cut-out one also counts the blended
        # outline of its edge, and would read a shape back at exactly its size as 2 to 3% too small (a 5% overshoot would go unnoticed).
        g0 = _find(ref, r)
        fits = g0 is not None and abs(g0[2] - r["box"][2]) <= 0.15 * r["box"][2] + 2 and abs(g0[3] - r["box"][3]) <= 0.15 * r["box"][3] + 2
        r["w0"], r["h0"], r["a0"] = (float(g0[2]), float(g0[3]), float(g0[4])) if fits else (float(r["box"][2]), float(r["box"][3]), float(r["area"]))
    rear_ids = np.concatenate([e["ids"] for e in els if e["depth"] == 0] or [np.zeros(0, int)])
    for e in els:
        e["area"] = float(area[e["ids"]].sum())
        e["tracked_area"] = float(sum(r["area"] for r in tracked if owner[r["id"]] == els.index(e)))

    # the range to explore: the tableau's shot, as long as the camera is measured in it without a gap
    mo = wd.load_data("motion", hint="motion")
    pf = mo["per_frame"]
    n = min(wd.n_frames, len(pf["ok"]))
    a, b = 0, n - 1
    shots = wd.load_data("shots", required=False) or {}
    for sg in shots.get("segments") or shots.get("shots") or []:
        if sg["start_frame"] <= f <= sg["end_frame"]:
            a, b = int(sg["start_frame"]), int(sg["end_frame"])
            break
    rf = int(round(reach * fps))
    lo, hi = max(a, f - rf), min(b, f + rf)
    if t0:
        lo = min(f, max(0, int(round(parse_time(t0, fps) * fps))))
    if t1:
        hi = max(f, min(n - 1, int(round(parse_time(t1, fps) * fps))))
    bad = [i for i in range(lo + 1, f + 1) if not pf["ok"][i]]             # a frame without a camera measurement breaks the chain
    if bad:
        lo = max(bad)
    bad = [i for i in range(f + 1, hi + 1) if not pf["ok"][i]]
    if bad:
        hi = min(bad) - 1
    T = chain_transforms(pf, (w, h), f, lo, hi)
    step = max(1, int(round(fps / 30.0)))
    start = f - step * ((f - lo) // step)

    k5 = np.ones((5, 5), np.uint8)
    k3 = np.ones((3, 3), np.uint8)
    lo_b = np.clip(cv2.erode(ref, k5).astype(np.int16) - TOL, 0, 255).astype(np.uint8)       # a frame keeps its place if each pixel stays between the darkest
    hi_b = np.clip(cv2.dilate(ref, k5).astype(np.int16) + TOL, 0, 255).astype(np.uint8)      # and the lightest of its neighbors in the tableau frame, within the tolerance
    edges0 = cv2.Canny(cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY), 40, 120) > 0
    S, Si = np.diag([sc, sc, 1.0]), np.diag([1 / sc, 1 / sc, 1.0])
    flat = lab.ravel()
    corners = np.array([[0, 0, 1], [AW, 0, 1], [0, ah, 1], [AW, ah, 1], [AW / 2.0, ah / 2.0, 1]]).T
    nt, ne, nf = len(tracked), len(els), len(FIELDS)
    tr_ids = np.array([r["id"] for r in tracked], int)
    tr_area = np.array([r["area"] for r in tracked], float)
    everything = np.ones((ah, AW), bool)
    wide = int(0.2 * AW)
    # the ring around each tracked shape, laid end to end: a single pass per frame says where a shape's tint spills out of its place
    ring_idx = np.concatenate([r["ring"] for r in tracked]) if nt else np.zeros(0, np.int64)
    ring_len = np.array([len(r["ring"]) for r in tracked], int)
    ring_at = np.concatenate([[0], np.cumsum(ring_len)])[:-1] if nt else np.zeros(0, int)
    ring_lo = np.concatenate([np.repeat(r["lo"][None], len(r["ring"]), axis=0) for r in tracked]) if nt else np.zeros((0, 3), np.uint8)
    ring_hi = np.concatenate([np.repeat(r["hi"][None], len(r["ring"]), axis=0) for r in tracked]) if nt else np.zeros((0, 3), np.uint8)
    ring_base = np.array([r["ring0"] for r in tracked], float)
    recs = {}

    def one(t, img, stt):
        Tb = S @ T[t] @ Si
        zoom = math.hypot(Tb[0, 0], Tb[1, 0])
        base = float(np.abs((Tb @ corners) - corners)[:2].max())
        for attempt in (0, 1):
            Ta = Tb.copy()
            Ta[:2, 2] += stt["corr"]
            moved = float(np.abs((Ta @ corners) - corners)[:2].max())
            if moved < 0.35:
                st, valid, valid8 = img, everything, None
            else:
                Mi = np.linalg.inv(Ta)[:2]
                st = cv2.warpAffine(img, Mi, (AW, ah), flags=cv2.INTER_LINEAR)
                valid8 = cv2.erode(cv2.warpAffine(np.full((ah, AW), 255, np.uint8), Mi, (AW, ah), flags=cv2.INTER_NEAREST), k3)
                valid = valid8 > 0
            same_px = (cv2.inRange(st, lo_b, hi_b) > 0) & valid
            nv = np.bincount(flat[valid.ravel()], minlength=nlab).astype(np.float64)
            ni = np.bincount(flat[same_px.ravel()], minlength=nlab).astype(np.float64)
            p = np.where(nv >= 0.6 * np.maximum(area, 1), ni / np.maximum(nv, 1), np.nan)       # NaN: shape out of the field at this frame
            vfrac = float(valid.mean())
            vxs, vys = np.nonzero(valid.any(axis=0))[0], np.nonzero(valid.any(axis=1))[0]
            vbox = [int(vxs[0]), int(vys[0]), int(vxs[-1]) + 1, int(vys[-1]) + 1] if len(vxs) and len(vys) else [0, 0, 0, 0]
            unchanged = float(same_px.sum() / max(1, valid.sum()))
            rear_in = float(ni[rear_ids].sum() / max(1.0, nv[rear_ids].sum())) if len(rear_ids) else 0.0
            e_t = cv2.dilate((cv2.Canny(cv2.cvtColor(st, cv2.COLOR_BGR2GRAY), 40, 120) > 0).astype(np.uint8), k3) > 0
            e_ref = edges0 & valid
            edges = float((e_ref & e_t).sum() / max(1, e_ref.sum()))
            same = vfrac >= 0.3 and (unchanged >= 0.5 or rear_in >= 0.6 or edges >= 0.5)
            q = ni_q = None
            if moved >= 6:                                     # the camera moved: what is attached to the screen is no longer in its place in the scenery
                ni_q = np.bincount(flat[(cv2.inRange(img, lo_b, hi_b) > 0).ravel()], minlength=nlab).astype(np.float64)
                q = ni_q / np.maximum(area, 1)
            fs = np.full((nt, nf), np.nan, np.float32)
            fq = np.full((nt, nf), np.nan, np.float32)
            ti = np.full((nt, 3), np.nan, np.float32)
            last, lost, lastq, lostq, held = list(stt["last"]), stt["lost"].copy(), list(stt["lastq"]), stt["lostq"].copy(), stt["held"].copy()
            votes = []
            if same:
                spill = np.zeros(nt, bool)
                if nt and len(ring_idx):
                    pix = st.reshape(-1, 3)[ring_idx]
                    hit = ((pix >= ring_lo) & (pix <= ring_hi)).all(axis=1).astype(np.float64)
                    share = np.add.reduceat(hit, ring_at) / np.maximum(ring_len, 1)
                    spill = (ring_len > 0) & (share >= ring_base + 0.15)
                for k, r in enumerate(tracked):
                    ps = p[r["id"]]
                    qs = q[r["id"]] if q is not None else np.nan
                    if ps >= 0.9:
                        last[k], lost[k], lastq[k], lostq[k] = None, 0, None, 0
                        votes.append((0.0, 0.0, r["area"]))
                        if spill[k]:                                # it covers its place and spills out of it: larger (an overshoot) or slightly shifted
                            got = _find(st, r, valid8, None)
                            if got:
                                fs[k] = got
                        continue
                    if qs >= 0.9:
                        lastq[k], lostq[k], held[k] = None, 0, True
                        continue
                    if not np.isnan(ps):
                        got = _find(st, r, valid8, last[k] if lost[k] < 3 else None)
                        if got is None and lost[k] == 0 and _whole(last[k], r):        # seen whole, away from its place, in the previous frame: it may have shot further
                            got = _find(st, r, valid8, last[k], wide=wide)
                        if got:
                            fs[k], last[k], lost[k] = got, tuple(int(v) for v in got[:4]), 0
                            if _rigid(got, r):
                                votes.append((got[5] - r["cx"], got[6] - r["cy"], r["area"]))
                        else:
                            lost[k] += 1
                            if ps < 0.5:                                # nothing of its tint in its place: the same silhouette, in another tint?
                                x, y, bw, bh = r["box"]
                                px = st[y:y + bh, x:x + bw][r["m"]].astype(np.float32)
                                mean = np.median(px, axis=0)
                                if float((np.abs(px - mean).max(axis=1) <= TOL).mean()) >= 0.75 and float(np.abs(mean - r["c"]).max()) > TOL:
                                    alt = _find(st, r, valid8, None, color=mean.round().astype(np.int16))
                                    if alt and alt[9] >= 0.85 and abs(alt[2] - bw) <= 0.08 * bw + 1 and abs(alt[3] - bh) <= 0.08 * bh + 1:
                                        ti[k] = mean
                    if q is not None and held[k]:                      # it has already held on the screen while the scenery moved: look for it there too
                        got = _find(img, r, None, lastq[k] if lostq[k] < 3 else None)
                        if got is None and lostq[k] == 0 and _whole(lastq[k], r):
                            got = _find(img, r, None, lastq[k], wide=wide)
                        if got:
                            fq[k], lastq[k], lostq[k] = got, tuple(int(v) for v in got[:4]), 0
                        else:
                            lostq[k] += 1
            # the camera chain is off by a few pixels over a long slide: it is realigned on the shapes that only moved together
            if attempt == 0 and same and base >= 6 and votes:
                v = np.array(votes)
                best, shift = 0.0, None
                for dx, dy, _ in votes:
                    near = np.hypot(v[:, 0] - dx, v[:, 1] - dy) <= 2.0
                    wsum = float(v[near, 2].sum())
                    if wsum > best:
                        best, shift = wsum, (v[near, :2] * v[near, 2:3]).sum(axis=0) / wsum
                if shift is not None and best >= 0.3 * v[:, 2].sum() and float(np.hypot(*shift)) >= 1.5:
                    new = stt["corr"] + Ta[:2, :2] @ shift
                    if float(np.hypot(*new)) <= 0.2 * base + 8:
                        stt["corr"] = new
                        continue
            break
        stt["last"], stt["lost"], stt["lastq"], stt["lostq"], stt["held"] = last, lost, lastq, lostq, held
        mc = np.zeros((nt, 3), np.float32)
        if nt and same:
            vw = valid.ravel().astype(np.float64)
            den = np.maximum(nv[tr_ids], 1)
            for ch in range(3):
                mc[:, ch] = np.bincount(flat, weights=st[..., ch].ravel() * vw, minlength=nlab)[tr_ids] / den
        ep = np.array([ni[e["ids"]].sum() / max(1.0, nv[e["ids"]].sum()) if nv[e["ids"]].sum() >= 0.5 * e["area"] else np.nan for e in els], np.float32)
        eq = np.array([ni_q[e["ids"]].sum() / max(1.0, e["area"]) for e in els], np.float32) if ni_q is not None else np.full(ne, np.nan, np.float32)
        Tsrc = Si @ Ta @ S
        return {"row": {"image": int(t), "zoom": zoom, "tx": float(Tsrc[0, 2]), "ty": float(Tsrc[1, 2]), "moved": moved / sc, "realignment": float(np.hypot(*stt["corr"]) / sc),
                        "field": vfrac, "field_box": vbox, "unchanged": unchanged, "background_in_place": rear_in, "edges": edges, "same_scene": bool(same),
                        "background_on_screen": float(ni_q[rear_ids].sum() / max(1.0, area[rear_ids].sum())) if ni_q is not None and len(rear_ids) else None},
                "M": Tsrc, "P": p[tr_ids].astype(np.float32) if nt else np.zeros(0, np.float32),
                "Q": (q[tr_ids] if q is not None else np.full(nt, np.nan)).astype(np.float32), "MC": mc, "FS": fs, "FQ": fq, "TI": ti, "EP": ep, "EQ": eq}

    def state():
        return {"corr": np.zeros(2), "last": [None] * nt, "lost": np.zeros(nt, int), "lastq": [None] * nt, "lostq": np.zeros(nt, int), "held": np.zeros(nt, bool)}

    def backward():
        c1 = f
        while c1 > start:
            c0 = max(start, c1 - 96 * step)
            for item in reversed(list(video.frames(c0, c1, step, width=AW))):
                yield item
            c1 = c0

    for frames_iter in (video.frames(f, hi + 1, step, width=AW), backward()):
        stt, streak = state(), 0
        for t, img in frames_iter:
            recs[t] = one(t, img, stt)
            streak = 0 if recs[t]["row"]["same_scene"] else streak + 1
            if streak >= 45:                                   # a second and a half of another scene: no use going further
                break
    if f not in recs:
        die(f"frame f{f} could not be read again from the video")
    order = sorted(recs)
    stack = lambda key: np.array([recs[t][key] for t in order])  # noqa: E731
    return {"f": f, "step": step, "scale": sc, "size": (AW, ah), "frames": np.array(order), "rows": [recs[t]["row"] for t in order], "M": stack("M"),
            "tracked": tracked, "owner": owner, "els": els, "regs": regs, "P": stack("P"), "Q": stack("Q"), "MC": stack("MC"), "FS": stack("FS"), "FQ": stack("FQ"),
            "TI": stack("TI"), "EP": stack("EP"), "EQ": stack("EQ"), "shot": [a, b], "explored": [int(lo), int(hi)]}


# --------------------------------------------------------------------------
# Reading: from a shape's series to its story
# --------------------------------------------------------------------------


def _window(rows, i_f: int, gap: int = 8):
    """The range where the tableau's scene is seen, around its frame: it stops as soon as the scene is missing for more than `gap` frames read in a row."""
    ends = []
    for d in (-1, 1):
        end, miss, j = i_f, 0, i_f
        while 0 <= j + d < len(rows) and miss <= gap:
            j += d
            if rows[j]["same_scene"]:
                end, miss = j, 0
            else:
                miss += 1
        ends.append(end)
    return ends[0], ends[1]


def _series(m, k: int, i0: int, i1: int):
    """State of a shape at each frame of the range: L (in place), F (found elsewhere or otherwise), T (there, in another tint), A (absent), H (off frame)."""
    import numpy as np

    r = m["tracked"][k]
    sl = slice(i0, i1 + 1)
    P, Q, FS, FQ, TI = m["P"][sl, k], m["Q"][sl, k], m["FS"][sl, k], m["FQ"][sl, k], m["TI"][sl, k]
    moved = np.array([row["moved"] for row in m["rows"][sl]]) * m["scale"] >= 6
    L = np.nan_to_num(P, nan=0.0) >= 0.9
    E = np.nan_to_num(Q, nan=0.0) >= 0.9
    screen = int(E.sum()) >= 3 and int(E.sum()) > int((L & moved).sum())
    G = np.where((moved & screen)[:, None], FQ, FS)
    st = np.full(len(P), "A", dtype="<U1")
    if not screen:
        st[np.isnan(P)] = "H"
    st[~np.isnan(TI[:, 0])] = "T"
    st[~np.isnan(G[:, 0])] = "F"
    st[(E | (L & ~moved)) if screen else L] = "L"
    x0, y0, bw, bh = r["box"]
    aw, ah = m["size"]
    field = np.array([[0, 0, aw, ah] if (screen and mv) else row["field_box"] for row, mv in zip(m["rows"][sl], moved)], float)
    # the frame cuts its place: if what is seen of it is indeed the expected piece, it is in place; if almost nothing of it remains, it is off frame
    ex0, ey0 = np.maximum(field[:, 0], x0), np.maximum(field[:, 1], y0)
    ex1, ey1 = np.minimum(field[:, 2], x0 + bw), np.minimum(field[:, 3], y0 + bh)
    vis = np.clip(ex1 - ex0, 0, None) * np.clip(ey1 - ey0, 0, None) / float(bw * bh)
    cut = vis < 0.98
    tolc = 3 + 0.02 * np.array([row["moved"] for row in m["rows"][sl]]) * m["scale"]
    fits = (np.abs(G[:, 0] - ex0) <= tolc) & (np.abs(G[:, 1] - ey0) <= tolc) & (np.abs(G[:, 0] + G[:, 2] - ex1) <= tolc) & (np.abs(G[:, 1] + G[:, 3] - ey1) <= tolc)
    st[cut & (st == "F") & fits] = "L"
    st[cut & (vis < 0.35) & (st != "L")] = "H"
    # it covers its place, but it was measured larger or slightly shifted: an entry is not finished while that is the case (an overshoot, the end
    # of a slide). The life of a shape, on the other hand, is read without those gaps: the video noise would produce them everywhere.
    s_raw = np.where(np.isnan(G[:, 4]), 1.0, np.sqrt(G[:, 4] / r["a0"]))
    d_raw = np.where(np.isnan(G[:, 5]), 0.0, np.hypot(G[:, 5] - r["cx"], G[:, 6] - r["cy"]))
    off = (st == "L") & ~np.isnan(G[:, 0]) & ((s_raw > 1.04) | (d_raw > 1.5))
    here = st == "L"
    geo = {"l": np.where(here, 1.0, G[:, 2] / r["w0"]), "h": np.where(here, 1.0, G[:, 3] / r["h0"]), "s": np.where(here, 1.0, np.sqrt(G[:, 4] / r["a0"])),
           "dx": np.where(here, 0.0, G[:, 5] - r["cx"]), "dy": np.where(here, 0.0, G[:, 6] - r["cy"]),
           "da": np.where(here, 0.0, (G[:, 7] - r["angle"] + 90.0) % 180.0 - 90.0), "sim": np.where(here, 1.0, G[:, 9]),
           "left": np.where(here, 0.0, G[:, 0] - x0), "right": np.where(here, 0.0, G[:, 0] + G[:, 2] - x0 - bw),
           "top": np.where(here, 0.0, G[:, 1] - y0), "bottom": np.where(here, 0.0, G[:, 1] + G[:, 3] - y0 - bh),
           "x0": G[:, 0], "y0": G[:, 1], "x1": G[:, 0] + G[:, 2], "y1": G[:, 1] + G[:, 3],
           "xl": np.where(here, 0.0, G[:, 10]), "xr": np.where(here, 0.0, G[:, 11]), "xt": np.where(here, 0.0, G[:, 12]), "xb": np.where(here, 0.0, G[:, 13]), "simr": G[:, 14]}
    size = float(max(bw, bh))
    settled = here | ((st == "F") & (np.abs(geo["l"] - 1) <= 0.1) & (np.abs(geo["h"] - 1) <= 0.1) & (np.hypot(geo["dx"], geo["dy"]) <= max(3.0, 0.25 * size)))
    sized = here | ((st == "F") & (np.abs(geo["l"] - 1) <= 0.1) & (np.abs(geo["h"] - 1) <= 0.1))
    # what is seen of it fits inside its place: another piece passes in front of it (or it opens: the entry says so, not the life)
    inside = ((st == "F") & (geo["x0"] >= x0 - 2) & (geo["y0"] >= y0 - 2) & (geo["x1"] <= x0 + bw + 2) & (geo["y1"] <= y0 + bh + 2)
              & (G[:, 4] <= 1.1 * np.nan_to_num(P, nan=0.0) * r["area"] + 4))
    share = np.where(moved & screen, np.nan_to_num(Q, nan=0.0), np.nan_to_num(P, nan=0.0))       # share of its pixels in their place, according to what it is attached to
    return {"st": st, "geo": geo, "screen": screen, "settled": settled, "sized": sized, "inside": inside, "field": field, "off": off, "s_raw": s_raw, "d_raw": d_raw, "share": share,
            "ok": np.array([row["same_scene"] for row in m["rows"][sl]])}


def _side(lo: float, mid: float, hi: float, tol: float, names):
    """Which edge stayed in place while a shape was opening: the first, the center or the last."""
    if abs(mid) <= tol:
        return names[1]
    if abs(lo) <= tol:
        return names[0]
    if abs(hi) <= tol:
        return names[2]
    return None


def _transition(m, k: int, S, order, i0: int):
    """How a shape arrives (or leaves, reading the range backward): returns None if it was already there at the end of the range."""
    import numpy as np

    r = m["tracked"][k]
    st, geo = S["st"], S["geo"]
    known = [i for i in order if st[i] != "H" and S["ok"][i]]
    if len(known) < 4:
        return None
    there = {i: st[i] in "LF" for i in known}
    if sum(not there[i] for i in known[:3]) < 2:
        return None
    j_in = next((n for n, i in enumerate(known) if there[i] and sum(there[j] for j in known[n:n + 5]) >= 3), None)
    if j_in is None:
        return None
    j_set = next((n for n in range(j_in, len(known)) if S["settled"][known[n]]), j_in)
    tr = [known[n] for n in range(j_in, j_set) if st[known[n]] == "F"]
    bw, bh = r["box"][2], r["box"][3]
    sc = m["scale"]
    out = {"last_absent": int(known[j_in - 1]) if j_in else int(known[0]), "settled": int(known[j_set])}
    def full(j_from):
        """First frame, from the settling on, where the shape is fully in its place: an entry that ends gently gets there well after its within-10% point."""
        def still(i):
            return st[i] == "L" and not S["off"][i] and S["share"][i] >= 0.985

        # it must stay there: a piece that overshoots its size passes through its place before coming back to it
        return next((int(known[n]) for n in range(j_from, len(known)) if all(still(known[q]) for q in range(n, min(len(known), n + 3)))), None)

    if tr:
        i = tr[0]
        l0, h0, dx0, dy0 = float(geo["l"][i]), float(geo["h"][i]), float(geo["dx"][i]), float(geo["dy"][i])
        if l0 <= 0.85 and h0 <= 0.85 and min(l0, h0) / max(l0, h0) >= 0.7:
            out.update(gesture="scale", from_size=round((l0 + h0) / 2, 2),
                       anchor=[_side(geo["left"][i], dx0, geo["right"][i], 0.08 * bw + 1.5, ("left", "center", "right")),
                               _side(geo["top"][i], dy0, geo["bottom"][i], 0.08 * bh + 1.5, ("top", "center", "bottom"))])
        elif l0 <= 0.8 and h0 >= 0.85:
            out.update(gesture="width", from_size=round(l0, 2), anchor=_side(geo["left"][i], dx0, geo["right"][i], 0.08 * bw + 1.5, ("left", "center", "right")))
        elif h0 <= 0.8 and l0 >= 0.85:
            out.update(gesture="height", from_size=round(h0, 2), anchor=_side(geo["top"][i], dy0, geo["bottom"][i], 0.08 * bh + 1.5, ("top", "center", "bottom")))
        elif l0 >= 0.85 and h0 >= 0.85 and math.hypot(dx0, dy0) >= max(3.0, 0.2 * max(bw, bh)):
            out.update(gesture="slide", from_offset=[round(dx0 / sc), round(dy0 / sc)])
        else:
            out.update(gesture="mask")
        if out["gesture"] in ("scale", "width", "height") and r["area"] < 0.35 * bw * bh and out.get("from_size", 0) >= 0.5:
            # a hollow or thin shape (a rule line, a frame) of which more than half is already seen: it is being drawn or uncovered, it does not grow
            out.pop("from_size", None), out.pop("anchor", None)
            out["gesture"] = "mask"
        if out["gesture"] != "slide":
            # it touches the edge of the frame on the side it comes from: only a piece of it is seen, it is a slide in from off frame
            fx0, fy0, fx1, fy1 = S["field"][i]
            edge = None
            if geo["x1"][i] >= fx1 - 3 and geo["left"][i] > 0.15 * bw:
                edge, off = "right", [float(geo["left"][i]), 0.0]
            elif geo["x0"][i] <= fx0 + 2 and geo["right"][i] < -0.15 * bw:
                edge, off = "left", [float(geo["right"][i]), 0.0]
            elif geo["y1"][i] >= fy1 - 3 and geo["top"][i] > 0.15 * bh:
                edge, off = "bottom", [0.0, float(geo["top"][i])]
            elif geo["y0"][i] <= fy0 + 2 and geo["bottom"][i] < -0.15 * bh:
                edge, off = "top", [0.0, float(geo["bottom"][i])]
            if edge:
                for key in ("from_size", "anchor"):
                    out.pop(key, None)
                out.update(gesture="slide", from_offset=[round(off[0] / sc), round(off[1] / sc)], frame_edge=edge)
        if out["gesture"] == "slide":                               # a slide is finished when the shape stops moving, not when it almost covers its place again
            far0 = math.hypot(*out["from_offset"]) * sc
            j_set = next((n for n in range(j_in, len(known)) if (st[known[n]] == "L" and not S["off"][known[n]]) or (st[known[n]] in "LF" and S["d_raw"][known[n]] <= max(2.0, 0.03 * far0)
                                                                                                                 and (st[known[n]] == "L" or abs(geo["l"][known[n]] - 1) <= 0.1))), j_set)
            out["settled"] = int(known[j_set])
        if out["gesture"] in ("scale", "width", "height"):      # an entry by size is finished when the size is reached, even if the shape is still moving
            j_set = next((n for n in range(j_in, len(known)) if S["sized"][known[n]]), j_set)
            out["settled"] = int(known[j_set])
        after = [known[n] for n in range(j_in, min(len(known), j_set + 8)) if st[known[n]] in "LF"]
        peak = float(np.nanmax(S["s_raw"][after])) if after else 1.0
        if out["gesture"] == "scale" and peak >= 1.03:
            out["overshoot"] = round(peak, 2)
        out["full"] = full(j_set)
    else:
        before = [known[n] for n in range(max(0, j_in - 16), j_in)]
        if before and st[before[-1]] == "T":
            run = []
            for i in reversed(before):
                if st[i] != "T":
                    break
                run.append(i)
            run = run[::-1]
            cols = m["TI"][[i0 + i for i in run], k].astype(np.float64)
            c = cols[-1]
            if len(run) >= 2 and float(np.abs(cols[-1] - cols[0]).max()) > TOL:
                # the same silhouette, in a tint that shifts from frame to frame toward its own: a fade
                out.update(gesture="fade")
                out["last_absent"] = int(run[0] - 1) if run[0] > 0 else int(run[0])
            else:
                out.update(gesture="tint", tint_before="#%02x%02x%02x" % (int(c[2]), int(c[1]), int(c[0])))
                out["last_absent"] = int(run[-1])
        else:
            # a fade: the mean tint of its place shifts, from frame to frame, from what was there before toward its own
            mc = m["MC"][i0:i0 + len(st), k].astype(np.float64)
            far = [i for i in known[:max(1, j_in)] if not there[i]][:3]
            c = r["c"].astype(np.float64)
            base = np.median(mc[far], axis=0) if far else None
            mids = []
            if base is not None and float(np.abs(c - base).max()) >= 2 * TOL:
                den = float(((c - base) ** 2).sum())
                alpha = {i: float(((mc[i] - base) * (c - base)).sum() / den) for i in before}
                mids = [i for i in before if 0.2 <= alpha[i] <= 0.85]
            if len(mids) >= 2 and all(abs(mids[n + 1] - mids[n]) == 1 for n in range(len(mids) - 1)):
                out.update(gesture="fade")
                out["last_absent"] = int(mids[0])
            else:
                out.update(gesture="instant")
                if j_in <= 2:                                   # at the edge of the range: it is the scene that starts or ends, not the shape that enters
                    return None
    return out


def _period(sig, step: int):
    """Period of a signal sampled at a regular step (in frames), or None if it does not clearly repeat."""
    import numpy as np

    x = np.asarray(sig, float)
    n = len(x)
    if n < 24:
        return None
    x = x - x.mean()
    var = float((x * x).mean())
    if var < 1e-6:
        return None
    ac = np.correlate(x, x, "full")[n - 1:] / (var * np.arange(n, 0, -1))
    neg = next((i for i in range(1, n // 2) if ac[i] < 0), None)
    if neg is None:
        return None
    lag = neg + int(np.argmax(ac[neg:n // 2])) if n // 2 > neg else None
    if lag is None or ac[lag] < 0.5 or lag < 3:
        return None
    return int(lag * step)


def _keyframes(frames, xs, ys, tol: float, limit: int = 24):
    """A path reduced to its waypoints: [frame, dx, dy], such that going straight from one to the next never strays by more than `tol`."""
    import numpy as np

    t = np.asarray(frames, float)
    P = np.vstack([np.convolve(np.pad(np.asarray(v, float), 1, mode="edge"), np.ones(3) / 3, "valid") for v in (xs, ys)]).T
    keep = {0, len(t) - 1}

    def split(a, b):
        if b - a < 2 or len(keep) >= limit + 1:
            return
        u = ((t[a + 1:b] - t[a]) / max(1e-9, t[b] - t[a]))[:, None]
        dev = np.hypot(*(P[a + 1:b] - (P[a] + u * (P[b] - P[a]))).T)
        j = int(np.argmax(dev))
        if dev[j] > tol:
            keep.add(a + 1 + j)
            split(a, a + 1 + j)
            split(a + 1 + j, b)

    split(0, len(t) - 1)
    return [[int(t[i]), int(round(P[i, 0])), int(round(P[i, 1]))] for i in sorted(keep)]


def _story(m, k: int, i0: int, i1: int):
    """The story of a shape over the tableau's range: its attachment, its entry, its life, its exit."""
    import numpy as np

    r = m["tracked"][k]
    S = _series(m, k, i0, i1)
    st, geo = S["st"], S["geo"]
    n = len(st)
    sc, step = m["scale"], m["step"]
    fr = m["frames"][i0:i1 + 1]
    out = {"id": int(r["id"]), "el": m["owner"][r["id"]], "area": r["area"], "attachment": "screen" if S["screen"] else "scenery"}
    known = [i for i in range(n) if st[i] != "H" and S["ok"][i]]
    if len(known) < 4:
        out["tracking"] = "off frame"
        return out
    ent = _transition(m, k, S, list(range(n)), i0)
    ext = _transition(m, k, S, list(range(n - 1, -1, -1)), i0)
    a, b = (ent["settled"] if ent else known[0]), (ext["settled"] if ext else known[-1])
    for key, tr in (("entry", ent), ("exit", ext)):
        if tr:
            lo, hi = sorted((tr["last_absent"], tr["settled"]))
            tr.update({"from": int(fr[lo]), "to": int(fr[hi]), "images": int(fr[hi] - fr[lo])})
            tr.pop("last_absent"), tr.pop("settled")
            full_at = tr.pop("full", None)
            # the complete end of an entry: kept if it closely follows the settling (later, something else has hidden the shape)
            if key == "entry" and full_at is not None and 0 < fr[full_at] - fr[hi] <= 3 * (fr[hi] - fr[lo]) + 12 * m["step"]:
                tr["in_place"] = int(fr[full_at])
            out[key] = tr
    life = [i for i in known if a <= i <= b]
    if m.get("real_camera"):
        # a real camera (the background follows it): far from its pose at the tableau frame, parallax and zoom distort a shape's gap from its place.
        # Its own gesture is read only on the frames where the camera is close to that pose.
        rows = m["rows"]
        close = [i for i in life if rows[i0 + i]["moved"] < 40 and abs(rows[i0 + i]["zoom"] - 1) < 0.03]
        for key in ("entry", "exit"):
            tr = out.get(key)
            if tr and tr["gesture"] in ("instant", "mask"):
                j = int(np.argmin(np.abs(fr - (tr["to"] if key == "entry" else tr["from"]))))
                if not (rows[i0 + j]["moved"] < 40 and abs(rows[i0 + j]["zoom"] - 1) < 0.03):
                    out.pop(key)
        if len(close) < 12:
            out["life"] = {"gesture": "camera"}
            return out
        life = close
    if len(life) < 4:
        out["life"] = {"gesture": "too brief"}
        return out
    stl = st[life]
    fixed = float((stl == "L").mean())
    gone = float(np.isin(stl, ["A", "T"]).mean())
    hidden = float(S["inside"][life].mean())
    if fixed + hidden >= 0.85:
        out["life"] = {"gesture": "fixed", "fixed_share": round(fixed, 2)} | ({"hidden_share": round(hidden, 2)} if hidden >= 0.1 else {})
        return out
    seen = [i for i in life if st[i] in "LF" and not S["inside"][i]]
    if len(seen) < 4:
        out["life"] = {"gesture": "not tracked", "absent_share": round(gone, 2)}
        return out
    bw, bh = r["box"][2], r["box"][3]
    dx, dy, da, s, sim = (geo[key][seen] for key in ("dx", "dy", "da", "s", "sim"))
    amp = float(np.percentile(np.hypot(dx, dy), 95))
    dsize = float(np.percentile(s, 95) - np.percentile(s, 5))
    found = [i for i in seen if st[i] == "F"]
    # an angle can only be read on an elongated shape that stayed whole: otherwise the major axis jumps from one frame to the next
    long_ = [i for i in found if m["FQ" if S["screen"] and not np.isnan(m["FQ"][i0 + i, k, 8]) else "FS"][i0 + i, k, 8] >= 1.5 and abs(geo["s"][i] - 1) <= 0.2]
    rot = float(np.percentile(geo["da"][long_], 90) - np.percentile(geo["da"][long_], 10)) if r["elong"] >= 1.5 and len(long_) >= 0.6 * max(1, len(found)) and len(long_) >= 4 else 0.0
    simm = float(np.median(geo["sim"][found])) if found else 1.0
    v = {"fixed_share": round(fixed, 2)}
    if gone >= 0.15:
        v["absent_share"] = round(gone, 2)
    # tracking that jumps from one frame to the next has taken another shape for this one: nothing is said about its gesture
    if len(seen) >= 4:
        gaps = np.maximum(1, np.diff(seen))
        jump = np.hypot(np.diff(dx), np.diff(dy)) / gaps
        if float(np.percentile(jump, 90)) > max(10.0, 0.35 * max(bw, bh)) or float(jump.max()) > max(24.0, 1.5 * max(bw, bh)) or (simm < 0.6 and amp > max(bw, bh)):
            out["life"] = v | {"gesture": "not tracked"}
            return out
    # another depth plane: the shape follows the global motion, but more (it is closer) or less (further away) than it.
    # Its on-screen displacement w and that of the whole u, taken at its place, then stay proportional: w = k·u
    rigid = [i for i in seen if st[i] == "L" or (geo["sim"][i] >= 0.75 and abs(geo["s"][i] - 1) <= 0.25)]
    if len(rigid) >= 6 and len(rigid) >= 0.6 * len(seen):
        p0 = np.array([r["cx"] / sc, r["cy"] / sc, 1.0])
        U, Wd = [], []
        for i in rigid:
            Mi = m["M"][i0 + i]
            if S["screen"] and m["rows"][i0 + i]["moved"] * sc >= 6:
                continue
            U.append((Mi @ p0)[:2] - p0[:2])
            Wd.append((Mi @ (p0 + np.array([geo["dx"][i] / sc, geo["dy"][i] / sc, 0.0])))[:2] - p0[:2])
        if len(U) >= 6:
            U, Wd = np.array(U), np.array(Wd)
            den = float((U * U).sum())
            if float(np.hypot(*U.T).max()) >= 30 and den > 0:
                kf = float((U * Wd).sum() / den)
                res = float(np.sqrt(((Wd - kf * U) ** 2).sum(axis=1).mean()))
                if res <= max(4.0, 0.12 * float(np.hypot(*Wd.T).max())) and float(np.hypot(*U.T).max()) >= 60:
                    if abs(kf - 1) >= 0.08:
                        out["life"] = {"gesture": "depth", "factor": round(kf, 2), "fixed_share": round(fixed, 2)}
                        return out
                    if res <= 1.5 / sc and len(rigid) >= 0.9 * len(seen):      # it follows the whole, without a gesture of its own
                        out["life"] = {"gesture": "fixed", "fixed_share": round(fixed, 2)}
                        return out
    # a rippling cloth tilts its major axis by a few degrees: below 12°, a change of silhouette in place wins over a rotation
    wavy = (bool(found) and len(found) >= 0.3 * len(seen) and float(np.percentile(geo["sim"][found], 10)) < 0.85 and amp <= 0.2 * max(bw, bh) and dsize < 0.15
            and r["area"] >= 0.35 * bw * bh)                    # a thin or hollow shape (a rule line, a frame) changes silhouette at the slightest gap: it is not read this way
    turned = [i for i in long_ if np.isfinite(geo["simr"][i])]
    rigid_turn = len(turned) >= 3 and float(np.median(geo["simr"][turned])) >= 0.8      # rotated back by its angle, it recovers its silhouette: it really is a rotation
    if 6 <= rot <= 70 and rigid_turn:
        v.update(gesture="rotates", angle_deg=round(rot, 1))
        sig = geo["da"]
        big = [i for i in long_ if abs(geo["da"][i]) >= 4]
        if len(big) >= 3:                                       # the point that does not move when the shape rotates: (I − R)·P = c' − R·c
            c0 = np.array([r["cx"], r["cy"]])
            pts = []
            for i in big:
                th = math.radians(float(geo["da"][i]))
                R = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
                c1 = c0 + np.array([geo["dx"][i], geo["dy"][i]])
                pts.append(np.linalg.solve(np.eye(2) - R, c1 - R @ c0))
            P0 = np.median(np.array(pts), axis=0)
            spread = float(np.median(np.hypot(*(np.array(pts) - P0).T)))
            if spread <= 0.5 * max(bw, bh):
                v["pivot"] = [round(float(P0[0]) / sc), round(float(P0[1]) / sc)]
    elif (simm < 0.6 and dsize < 0.3) or wavy or (6 <= rot <= 70 and dsize < 0.3 and amp <= 0.35 * max(bw, bh)):
        # the silhouette changes without the shape leaving: a cloth, a flame, a blot
        v.update(gesture="deforms", silhouette_gap=round(1 - simm, 2), amplitude_px=round(amp / sc, 1))
        xs_ = {key: float(np.nanmedian(geo[key][found])) if np.isfinite(geo[key][found]).any() else np.nan for key in ("xl", "xr", "xt", "xb")}
        hold = []
        for a_, b_, na, nb in (("xl", "xr", "left", "right"), ("xt", "xb", "top", "bottom")):
            if np.isfinite(xs_[a_]) and np.isfinite(xs_[b_]) and max(xs_[a_], xs_[b_]) >= 0.03:
                if xs_[a_] <= 0.5 * xs_[b_]:
                    hold.append(na)
                elif xs_[b_] <= 0.5 * xs_[a_]:
                    hold.append(nb)
        if hold:
            v["held_by"] = hold
        tot = np.nan_to_num(geo["xl"] + geo["xr"], nan=0.0)
        sig = tot if float(np.std(tot[seen])) > 0 else (geo["dy"] if np.std(dy) >= np.std(dx) else geo["dx"])
    elif amp >= max(2.0, 0.06 * max(bw, bh)):
        v.update(gesture="moves", amplitude_px=round(amp / sc, 1))
        sig = geo["dy"] if np.std(dy) >= np.std(dx) else geo["dx"]
    elif dsize >= 0.08:
        v.update(gesture="resizes", variation=round(dsize, 2))
        sig = geo["s"]
    else:
        v.update(gesture="quivers")
        sig = None
    if sig is not None:
        full = np.interp(np.arange(life[0], life[-1] + 1), seen, np.asarray(sig)[seen])
        per = _period(full, step)
        if per:
            v["period_frames"] = per
        elif v["gesture"] == "moves":
            tolk = max(6.0, 0.08 * amp / sc)
            keys = _keyframes(fr[seen], dx / sc, dy / sc, tol=tolk)
            while len(keys) > 7 and tolk < amp / sc:
                tolk *= 1.6
                keys = _keyframes(fr[seen], dx / sc, dy / sc, tol=tolk)
            if 2 <= len(keys) <= 7:
                v["path"] = keys
    out["life"] = v
    return out


# --------------------------------------------------------------------------
# From the per-shape survey to the per-element survey
# --------------------------------------------------------------------------


def _wmedian(values, weights):
    import numpy as np

    v, wt = np.asarray(values, float), np.asarray(weights, float)
    o = np.argsort(v)
    c = np.cumsum(wt[o])
    return float(v[o][min(len(v) - 1, int(np.searchsorted(c, c[-1] / 2.0)))])


def _merge_transitions(group):
    """A single entry (or exit) for an element, drawn from those of its shapes: the gesture that weighs most, its median dates and dimensions."""
    wt = {}
    for s, tr in group:
        wt[tr["gesture"]] = wt.get(tr["gesture"], 0.0) + s["area"]
    total = sum(wt.values())
    main = max(wt, key=wt.get)
    mine = [(s, tr) for s, tr in group if tr["gesture"] == main]
    ar = [s["area"] for s, _ in mine]
    calm = [(s, tr) for s, tr in mine if (s.get("life") or {}).get("gesture") == "fixed"]          # a shape that moves afterwards does not say when the element settled
    ends = calm if sum(s["area"] for s, _ in calm) >= 0.3 * sum(ar) else mine
    out = {"gesture": main, "from": int(round(_wmedian([tr["from"] for _, tr in mine], ar))),
           "to": int(round(_wmedian([tr["to"] for _, tr in ends], [s["area"] for s, _ in ends]))),
           "agreement": round(wt[main] / total, 2), "shapes": sorted(s["id"] for s, _ in mine)[:40]}
    out["to"] = max(out["to"], out["from"])
    out["images"] = max(0, out["to"] - out["from"])
    full_ = [(tr["in_place"], s["area"]) for s, tr in ends if tr.get("in_place")]
    if full_ and sum(a_ for _, a_ in full_) >= 0.5 * sum(s["area"] for s, _ in ends):
        out["in_place"] = max(out["to"], int(round(_wmedian([v for v, _ in full_], [a_ for _, a_ in full_]))))
    if main in ("scale", "width", "height"):
        out["from_size"] = round(_wmedian([tr["from_size"] for _, tr in mine], ar), 2)
        anc = {}
        for s, tr in mine:
            key = tuple(tr["anchor"]) if isinstance(tr.get("anchor"), list) else tr.get("anchor")
            anc[key] = anc.get(key, 0.0) + s["area"]
        best = max(anc, key=anc.get)
        out["anchor"] = list(best) if isinstance(best, tuple) else best
        over = [(tr["overshoot"], s["area"]) for s, tr in mine if tr.get("overshoot")]
        if over and sum(a_ for _, a_ in over) >= 0.5 * sum(ar):
            out["overshoot"] = round(_wmedian([o for o, _ in over], [a_ for _, a_ in over]), 2)
    if main == "slide":
        far = sorted(mine, key=lambda t: math.hypot(*t[1]["from_offset"]))
        acc, pick = 0.0, far[-1]
        for s, tr in far:                                       # the shapes of an element travel together: the one seen earliest gives the best bound
            acc += s["area"]
            if acc >= 0.85 * sum(ar):
                pick = (s, tr)
                break
        out["from_offset"] = [int(pick[1]["from_offset"][0]), int(pick[1]["from_offset"][1])]
        hc = {}
        for s, tr in mine:
            if tr.get("frame_edge"):
                hc[tr["frame_edge"]] = hc.get(tr["frame_edge"], 0.0) + s["area"]
        if hc and max(hc.values()) >= 0.3 * sum(ar):
            out["frame_edge"] = max(hc, key=hc.get)
    if main == "tint":
        out["tint_before"] = max(mine, key=lambda t: t[0]["area"])[1].get("tint_before")
    others = sorted(((g, w_) for g, w_ in wt.items() if g != main and w_ >= 0.2 * total), key=lambda t: -t[1])
    if others:
        out["also"] = [g for g, _ in others][:2]
    return out


def _element(m, e_idx: int, stories, i0: int, i1: int):
    """What happens to an element of the survey: attachment, entry, life, exit, and its moving pieces."""
    import numpy as np

    el = m["els"][e_idx]
    mine = [s for s in stories if s["el"] == e_idx and not s.get("tracking")]
    out = {"name": el["name"], "layer": el["layer"], "box": el["box"], "shapes": int(len(el["ids"])), "tracked_shapes": len(mine),
           "tracked_share": round(min(1.0, el["tracked_area"] / max(1.0, el["area"])), 2)}
    if el["tracked_area"] < 0.25 * el["area"] and not (len(mine) == 1 and el["tracked_area"] >= 0.08 * el["area"]):
        mine = []                                              # a few tracked crumbs say nothing of the whole element
    fr = m["frames"][i0:i1 + 1]
    ep, eq = m["EP"][i0:i1 + 1, e_idx], m["EQ"][i0:i1 + 1, e_idx]
    ok = np.array([r["same_scene"] for r in m["rows"][i0:i1 + 1]])
    moved = np.array([r["moved"] for r in m["rows"][i0:i1 + 1]]) * m["scale"] >= 6
    total = sum(s["area"] for s in mine)
    if mine:
        scr = sum(s["area"] for s in mine if s["attachment"] == "screen")
        out["attachment"] = "screen" if scr > 0.5 * total else "scenery"
    else:
        both = moved & ok & ~np.isnan(ep) & ~np.isnan(eq)
        out["attachment"] = "screen" if both.sum() >= 3 and float(np.mean(eq[both])) > float(np.mean(ep[both])) + 0.3 else "scenery"
    if not np.any(moved & ok):
        out["attachment_sure"] = False                           # the camera did not move: nothing tells the scenery from the screen
    for key in ("entry", "exit"):
        grp = [(s, s[key]) for s in mine if s.get(key)]
        if grp and sum(s["area"] for s, _ in grp) >= 0.5 * total:
            out[key] = _merge_transitions(grp)
    if not mine or el["tracked_area"] < 0.25 * el["area"]:
        # an element in a gradient, or made of shapes that are too small: all that can be said is when it is in its place
        cur = np.where(out["attachment"] == "screen", np.where(moved, eq, ep), ep)
        good = ok & ~np.isnan(cur)
        idx = np.nonzero(good)[0]
        if len(idx) >= 6:
            head, tail = cur[idx[:3]], cur[idx[-3:]]
            cam = np.array([r["moved"] for r in m["rows"][i0:i1 + 1]])

            def calm(j):
                return j is not None and 3 < j < len(cur) - 4 and float(np.ptp(cam[max(0, j - 6):j + 7])) < 6

            if "entry" not in out and float(np.median(head)) < 0.3:
                j = next((i for i in idx if cur[i] >= 0.7), None)
                if calm(j):
                    out["entry"] = {"gesture": "unknown", "from": int(fr[max(idx[0], j - 1)]), "to": int(fr[j]), "images": int(fr[j] - fr[max(idx[0], j - 1)])}
            if "exit" not in out and float(np.median(tail)) < 0.3:
                j = next((i for i in idx[::-1] if cur[i] >= 0.7), None)
                if calm(j):
                    out["exit"] = {"gesture": "unknown", "from": int(fr[j]), "to": int(fr[min(idx[-1], j + 1)]), "images": int(fr[min(idx[-1], j + 1)] - fr[j])}
            mid = cur[idx]
            out["in_place_share"] = round(float((mid >= 0.9).mean()), 2)
    deep = [s for s in mine if (s.get("life") or {}).get("gesture") == "depth"]
    if deep and sum(s["area"] for s in deep) >= 0.4 * total:
        out["depth"] = round(_wmedian([s["life"]["factor"] for s in deep], [s["area"] for s in deep]), 2)
    movers = [s for s in mine if s.get("life") and s["life"]["gesture"] not in ("fixed", "too brief", "depth", "camera")]
    if mine and sum(s["area"] for s in mine if (s.get("life") or {}).get("gesture") == "camera") >= 0.6 * total:
        out["life_not_measured"] = "camera"
    w_mov = sum(s["area"] for s in movers)
    if not mine:
        out["life"] = {"gesture": "not tracked"}
    elif out.get("life_not_measured"):
        out["life"] = {"gesture": "camera"}
    elif w_mov < 0.1 * total:
        out["life"] = {"gesture": "fixed"}
    else:
        groups = {}
        for s in movers:
            groups.setdefault(s["life"]["gesture"], []).append(s)
        pieces = []
        for g, ss in sorted(groups.items(), key=lambda kv: -sum(s["area"] for s in kv[1])):
            ar = [s["area"] for s in ss]
            pc = {"gesture": g, "shapes": sorted(s["id"] for s in ss)[:40], "share_of_element": round(sum(ar) / total, 2)}
            for key in ("amplitude_px", "angle_deg", "variation", "silhouette_gap"):
                vals = [(s["life"][key], s["area"]) for s in ss if key in s["life"]]
                if vals:
                    pc[key] = round(_wmedian([v for v, _ in vals], [a_ for _, a_ in vals]), 1 if key != "variation" else 2)
            per = [(s["life"]["period_frames"], s["area"]) for s in ss if s["life"].get("period_frames")]
            if per and sum(a_ for _, a_ in per) >= 0.4 * sum(ar):
                pc["period_frames"] = int(round(_wmedian([v for v, _ in per], [a_ for _, a_ in per])))
            held = {}
            for s in ss:
                for side in s["life"].get("held_by", []):
                    held[side] = held.get(side, 0.0) + s["area"]
            if held:
                pc["held_by"] = [side for side, w_ in held.items() if w_ >= 0.5 * sum(ar)]
            piv = [s["life"]["pivot"] for s in ss if s["life"].get("pivot")]
            if piv:
                pc["pivots"] = [{"shape": s["id"], "x": s["life"]["pivot"][0], "y": s["life"]["pivot"][1]} for s in ss if s["life"].get("pivot")][:6]
            trj = [s["life"]["path"] for s in ss if s["life"].get("path")]
            if trj and len(trj) >= 0.5 * len(ss):
                pc["path"] = max(((s["area"], s["life"]["path"]) for s in ss if s["life"].get("path")), key=lambda t: t[0])[1]
            pieces.append(pc)
        out["life"] = {"gesture": pieces[0]["gesture"] if pieces[0]["share_of_element"] >= 0.5 * (w_mov / total) else "mixed", "moving_share": round(w_mov / total, 2), "pieces": pieces[:5]}
    return out


def _scenery(m, i0: int, i1: int):
    """What the whole scenery does on screen over the range: its slides and its zooms, and whether the background follows it."""
    import numpy as np

    rows = m["rows"][i0:i1 + 1]
    w = m["size"][0] / m["scale"]
    h = m["size"][1] / m["scale"]
    c = np.array([w / 2.0, h / 2.0, 1.0])
    pos = np.array([(m["M"][i0 + i] @ c)[:2] - c[:2] for i in range(len(rows))])
    zoom = np.array([r["zoom"] for r in rows])
    ok = np.array([r["same_scene"] for r in rows])
    fr = m["frames"][i0:i1 + 1]
    active = np.zeros(len(rows), bool)
    active[1:] = (np.hypot(*(pos[1:] - pos[:-1]).T) > 0.8) | (np.abs(zoom[1:] / zoom[:-1] - 1) > 0.0012)
    moves, i = [], 0
    while i < len(rows):
        if not active[i]:
            i += 1
            continue
        j, quiet = i, 0
        while j + 1 < len(rows) and quiet <= 3:
            j += 1
            quiet = 0 if active[j] else quiet + 1
        j -= quiet
        a, b = max(0, i - 1), j
        d = pos[b] - pos[a]
        z = float(zoom[b] / zoom[a])
        if float(np.hypot(*d)) >= 8 or abs(z - 1) >= 0.015:
            moves.append({"from": int(fr[a]), "to": int(fr[b]), "images": int(fr[b] - fr[a]), "dx": int(round(d[0])), "dy": int(round(d[1])), "zoom": round(z, 3)})
        i = j + 1
    back = [r["background_on_screen"] for r, o in zip(rows, ok) if o and r["background_on_screen"] is not None]
    out = {"moves": moves, "max_realignment_px": round(float(max(r["realignment"] for r in rows)), 1)}
    if back:
        out["background_fixed_on_screen"] = bool(np.median(back) >= 0.85)
    return out


# --------------------------------------------------------------------------
# Words
# --------------------------------------------------------------------------

def _n(v: float, digits: int = 2) -> str:
    """A number with a decimal point."""
    return f"{v:.{digits}f}"


_SIDE = {"left": "its left edge", "right": "its right edge", "center": "its center", "top": "the top", "bottom": "the bottom"}
_EDGE = {"left": "the left edge", "right": "the right edge", "top": "the top", "bottom": "the bottom"}


def _dir(dx: float, dy: float, toward: bool = False) -> str:
    """Where a shape shifted by (dx, dy) from its place comes from (or leaves toward)."""
    words = []
    if abs(dx) >= 0.4 * abs(dy):
        words.append("the right" if dx > 0 else "the left")
    if abs(dy) >= 0.4 * abs(dx):
        words.append("the bottom" if dy > 0 else "the top")
    return ("toward " if toward else "from ") + " and ".join(words)


def _anchor(a) -> str:
    if isinstance(a, list):
        hz, vt = a
        if hz == "center" and vt == "center":
            return "from its center"
        if vt in ("top", "bottom") and hz in (None, "center"):
            return f"from {_SIDE[vt]}"
        if hz in ("left", "right") and vt in (None, "center"):
            return f"from {_SIDE[hz]}"
        if hz and vt:
            return f"from the {vt}-{hz} corner"
        return ""
    return f"from {_SIDE[a]}" if a else ""


def describe_transition(tr: dict, is_exit: bool = False) -> str:
    """An entry or an exit, in one sentence."""
    txt = _describe_transition(tr, is_exit)
    if not is_exit and tr.get("in_place") and tr["in_place"] - tr["to"] >= 4:
        txt += f"; fully in place at f{tr['in_place']} ({tr['in_place'] - tr['from']} frames)"
    return txt


def _describe_transition(tr: dict, is_exit: bool = False) -> str:
    g = tr["gesture"]
    span = f"from f{tr['from']} to f{tr['to']} ({tr['images']} frames)"
    if g == "instant":
        return ("disappears" if is_exit else "appears") + f" instantly around f{tr['from'] if is_exit else tr['to']}"
    if g == "fade":
        return ("fades out" if is_exit else "fades in") + f", {span}"
    if g == "tint":
        return (f"stays in place and changes tint (toward `{tr.get('tint_before')}`) around f{tr['from']}" if is_exit
                else f"is already in place in another tint (`{tr.get('tint_before')}`), then takes its own around f{tr['to']}")
    if g == "scale":
        txt = ("exits shrinking down to" if is_exit else "enters growing from") + f" ×{_n(tr['from_size'])} {_anchor(tr.get('anchor'))}".rstrip() + f", {span}"
        if tr.get("overshoot") and not is_exit:
            txt += f"; overshoots its size (×{_n(tr['overshoot'])}" + (f" at f{tr['peak']}" if tr.get("peak") else "") + ") before settling"
        return txt
    if g in ("width", "height"):
        return (("closes" if is_exit else "opens") + f" along its {g} {_anchor(tr.get('anchor'))}".rstrip() + f" ({'down to' if is_exit else 'from'} ×{_n(tr['from_size'])}), {span}")
    if g == "slide":
        dx, dy = tr["from_offset"]
        if tr.get("frame_edge"):
            return ("slides out" if is_exit else "slides in") + f" through {_EDGE[tr['frame_edge']]} of the frame (at least {int(round(math.hypot(dx, dy)))} px), {span}"
        return ("slides out" if is_exit else "slides in") + f" {_dir(dx, dy, toward=is_exit)} ({int(round(math.hypot(dx, dy)))} px), {span}"
    if g == "mask":
        return ("is covered" if is_exit else "is uncovered") + f" little by little in its place (mask or stroke), {span}"
    return ("is no longer in its place" if is_exit else "is in its place") + f" from f{tr['to'] if not is_exit else tr['from']} (gesture not measured)"


def describe_piece(pc: dict) -> str:
    """What a moving piece does while the tableau holds."""
    g = pc["gesture"]
    per = f", looping every {pc['period_frames']} frames" if pc.get("period_frames") else ""
    if g == "deforms":
        hold = (", held by " + " and ".join(_SIDE[s_] for s_ in pc["held_by"])) if pc.get("held_by") else ""
        return ("changes silhouette without leaving its place" + (f" (about {100 * pc['silhouette_gap']:.0f}% of its area)" if pc.get("silhouette_gap") else "")
                + hold + (f"; its center moves by {pc['amplitude_px']:.0f} px at most" if pc.get("amplitude_px", 0) >= 2 else "") + per)
    if g == "rotates":
        return f"rotates by {pc.get('angle_deg', 0):.0f}°{per}"
    if g == "moves":
        if pc.get("path"):
            return "moves relative to its place: " + " → ".join(f"f{f_} ({x_:+d}, {y_:+d})" for f_, x_, y_ in pc["path"])
        return f"moves by {pc.get('amplitude_px', 0):.0f} px{per}"
    if g == "resizes":
        return f"changes size (±{100 * pc.get('variation', 0) / 2:.0f}%){per}"
    if g == "quivers":
        return "barely moves (less than the measurement can resolve)"
    return "moves, without the measurement tracking it (see the strip)"


def _curve_valid(vals) -> bool:
    """An entry curve starts from a small size, does not fly off, and ends at the settled size: otherwise it is not the piece alone that was tracked."""
    return len(vals) >= 5 and vals[0] <= 0.7 and max(vals) <= 1.6 and abs(vals[-1] - 1) <= 0.05


def curves(wd: Workdir, m, rel: dict) -> None:
    """Reads again, at every frame, the entry by size of each element and attaches its curve to it: the size of its largest shape, frame by frame, from its
    first visible frame. The global measurement reads only one frame out of two and does not give the shape of the gesture; yet that is what is needed to redo it.
    The dates and the overshoot of the entry are then taken from the curve, to the frame."""
    import cv2
    import numpy as np

    from .easing import fit_easing

    sc, (aw, ah), step = m["scale"], m["size"], m["step"]
    S, Si = np.diag([sc, sc, 1.0]), np.diag([1 / sc, 1 / sc, 1.0])
    frames = [int(t) for t in m["frames"]]
    at = {t: i for i, t in enumerate(frames)}
    by_id = {r["id"]: r for r in m["tracked"]}
    jobs = []
    for e in rel["elements"]:
        tr = e.get("entry")
        if not tr or tr["gesture"] not in ("scale", "width", "height", "mask", "slide"):
            continue
        cand = [by_id[i] for i in tr.get("shapes", []) if i in by_id]
        if not cand:
            continue
        lo, hi = max(frames[0], tr["from"] - 3 * step), min(frames[-1], (tr.get("in_place") or tr["to"]) + 14 * step)
        if 6 <= hi - lo <= 200:
            jobs.append({"e": e, "tr": tr, "r": max(cand, key=lambda r: r["area"]), "lo": lo, "hi": hi, "v": {}})
    if not jobs:
        return

    def transform(t):
        """The place of the tableau's frame at frame t: that of the global measurement, or the mean of its two neighbors for a frame it did not read."""
        if t in at:
            return m["M"][at[t]]
        near = [m["M"][at[q]] for q in (t - 1, t + 1) if q in at]
        return sum(near) / len(near) if near else None

    corners = np.array([[0, 0, 1], [aw, 0, 1], [0, ah, 1], [aw, ah, 1]]).T
    video = wd.video()
    spans, cur = [], None
    for lo, hi in sorted((j["lo"], j["hi"]) for j in jobs):
        if cur and lo <= cur[1] + 24:
            cur[1] = max(cur[1], hi)
        else:
            cur = [lo, hi]
            spans.append(cur)
    for lo, hi in spans:
        for t, img in video.frames(lo, hi + 1, 1, width=AW):
            mine = [j for j in jobs if j["lo"] <= t <= j["hi"]]
            if not mine:
                continue
            st = valid8 = None
            for j in mine:
                if j["e"]["attachment"] == "screen":
                    got = _find(img, j["r"])
                else:
                    if st is None:
                        Ms = transform(t)
                        if Ms is None:
                            break
                        Ta = S @ Ms @ Si
                        if float(np.abs((Ta @ corners) - corners)[:2].max()) < 0.35:
                            st = img
                        else:
                            Mi = np.linalg.inv(Ta)[:2]
                            st = cv2.warpAffine(img, Mi, (aw, ah), flags=cv2.INTER_LINEAR)
                            valid8 = cv2.erode(cv2.warpAffine(np.full((ah, aw), 255, np.uint8), Mi, (aw, ah), flags=cv2.INTER_NEAREST), np.ones((3, 3), np.uint8))
                    got = _find(st, j["r"], valid8)
                if got:
                    r = j["r"]
                    j["v"][t] = (got[2] / r["w0"], got[3] / r["h0"], got)
    for j in jobs:
        tr, v = j["tr"], j["v"]
        ts = sorted(v)
        # the first visible frame: the shape is there, and in the next two frames as well
        born = next((t for t in ts if t + 1 in v and t + 2 in v), None)
        if born is None:
            continue
        # the gesture, read again on the first visible frame: the global measurement, which reads one frame out of two and tracks the shape from frame to frame, sometimes names it wrongly
        r = j["r"]
        x0, y0, bw, bh = r["box"]
        l0, h0, g0 = v[born]
        seen = "scale" if l0 <= 0.8 and h0 <= 0.8 and 0.6 <= l0 / max(h0, 1e-6) <= 1.67 else "width" if l0 <= 0.75 and h0 >= 0.85 else "height" if h0 <= 0.75 and l0 >= 0.85 else None
        if tr["gesture"] in ("mask", "slide"):
            home = g0[0] >= x0 - 0.1 * bw and g0[1] >= y0 - 0.1 * bh and g0[0] + g0[2] <= x0 + 1.1 * bw and g0[1] + g0[3] <= y0 + 1.1 * bh
            if seen is None or not home or r["area"] < 0.35 * bw * bh:
                continue                                        # nothing says it grows or opens in its place: keep what the global measurement saw
        gesture = seen or tr["gesture"]
        pick = {"scale": lambda a: (a[0] + a[1]) / 2, "width": lambda a: a[0], "height": lambda a: a[1]}[gesture]
        vals, t = [], born
        while t <= j["hi"] and len(vals) < 72:
            if t in v:
                vals.append(pick(v[t]))
            elif t - 1 in v and t + 1 in v:
                vals.append((pick(v[t - 1]) + pick(v[t + 1])) / 2)
            else:
                break
            t += 1
        if len(vals) < 5 or vals[0] > 0.7 or max(vals) < 0.9:
            continue                                            # it is not an entry by size that was read again here
        stop = next((i for i in range(2, len(vals) - 2) if all(abs(x - 1) <= 0.015 for x in vals[i:i + 3])), None)
        reach = next(i for i, x in enumerate(vals) if x >= 0.9)
        if reach < 3:
            continue                                            # it has its size from the third frame on: nothing of a curve
        keep = vals[:(stop + 1) if stop is not None else len(vals)]
        if not _curve_valid(keep):
            continue
        peak = int(np.argmax(keep))
        # the pace of the rise, from the first visible frame up to its size (or its peak): the closest named curve, and a Bezier curve when there are enough frames
        rise = keep[:(peak if keep[peak] >= 1.025 else min(len(keep), reach + 4)) + 1]
        fit = fit_easing(rise) if len(rise) >= 5 else {"ok": False}
        pace = None
        if fit.get("ok") and fit["best_rmse"] <= 0.06:
            pace = ("roughly constant speed" if fit["best"] == "linear" else f"{fit['family'].split(' (')[0]}, close to {fit['best']}")
            if len(rise) >= 16 and fit.get("bezier"):
                pace += "; cubic-bezier(" + ", ".join(f"{x:g}" for x in fit["bezier"]) + ")"
        if gesture != tr["gesture"]:
            for key in ("from_offset", "frame_edge", "anchor", "also"):
                tr.pop(key, None)
            tr["gesture"] = gesture
        # the point that does not move while it grows, read when it is about half its size
        if not tr.get("during_global_move"):
            half = next((born + i for i, x in enumerate(vals) if x >= 0.45 and born + i in v), born)
            g = v[half][2]
            ox, oy = (g[0] - x0, g[5] - r["cx"], g[0] + g[2] - x0 - bw), (g[1] - y0, g[6] - r["cy"], g[1] + g[3] - y0 - bh)
            ax = _side(*ox, 0.08 * bw + 1.5, ("left", "center", "right"))
            ay = _side(*oy, 0.08 * bh + 1.5, ("top", "center", "bottom"))
            tr["anchor"] = [ax, ay] if gesture == "scale" else ax if gesture == "width" else ay
        tr["curve"] = {"shape": int(j["r"]["id"]), "measured": {"scale": "size", "width": "width", "height": "height"}[gesture], "first_frame": int(born),
                       "values": [round(float(x), 2) for x in keep], "pace": pace}
        tr["from"], tr["to"] = int(born - 1), int(born + reach)
        tr["images"] = tr["to"] - tr["from"]
        tr["from_size"] = round(float(vals[0]), 2)
        tr.pop("overshoot", None), tr.pop("peak", None), tr.pop("in_place", None)
        if keep[peak] >= 1.025:
            tr["overshoot"], tr["peak"] = round(float(keep[peak]), 2), int(born + peak)
        if stop is not None and stop > reach:
            tr["in_place"] = int(born + stop)


def _tidy(rel: dict) -> dict:
    """Removes from a survey the jolts of a few frames and a few pixels of the global motion: they are realignment steps, not gestures."""
    def real(from_, to, dx, dy, zoom):
        return to - from_ > 4 or math.hypot(dx, dy) >= 30 or abs(zoom - 1) >= 0.015

    rel["scenery"]["moves"] = [mv for mv in rel["scenery"]["moves"] if real(mv["from"], mv["to"], mv["dx"], mv["dy"], mv["zoom"])]
    for e in rel["elements"]:                                   # a curve surveyed by a version that did not check it yet
        tr = e.get("entry") or {}
        if tr.get("curve") and not _curve_valid(tr["curve"]["values"]):
            for key in ("curve", "overshoot", "peak", "in_place"):
                tr.pop(key, None)
    rel["events"] = _events(rel["scenery"], rel["elements"])
    return rel


def _events(scenery: dict, elements: list) -> list:
    """The dated sequence of events of a tableau: the global moves, then the entry and the exit of each element, in frame order."""
    events = []
    for mv in scenery["moves"]:
        what = []
        if math.hypot(mv["dx"], mv["dy"]) >= 8:
            what.append(f"slides {int(round(math.hypot(mv['dx'], mv['dy'])))} px {_dir(mv['dx'], mv['dy'], toward=True)}")
        if abs(mv["zoom"] - 1) >= 0.015:
            what.append(f"{'grows' if mv['zoom'] > 1 else 'shrinks'} by ×{_n(mv['zoom'], 3)}")
        events.append({"image": mv["from"], "end": mv["to"], "element": "the whole scenery", "what": " and ".join(what)})
    for e in elements:
        if e.get("entry"):
            events.append({"image": e["entry"]["from"], "end": e["entry"]["to"], "element": e["name"], "what": describe_transition(e["entry"])})
        if e.get("exit"):
            events.append({"image": e["exit"]["from"], "end": e["exit"]["to"], "element": e["name"], "what": describe_transition(e["exit"], is_exit=True)})
    events.sort(key=lambda ev: (ev["image"], ev["end"]))
    return events


def interpret(m, fi: dict) -> dict:
    """The motion survey of a tableau: the range, the scenery, each element, and the dated events."""
    import numpy as np

    i_f = int(np.nonzero(m["frames"] == m["f"])[0][0])
    i0, i1 = _window(m["rows"], i_f)
    fr = m["frames"]
    scenery = _scenery(m, i0, i1)
    # a real camera: the background follows the global motion, or the whole changes size clearly (a group sliding over a fixed background does not zoom)
    m["real_camera"] = bool(scenery["moves"]) and (not scenery.get("background_fixed_on_screen") or any(abs(mv["zoom"] - 1) >= 0.08 for mv in scenery["moves"]))
    scenery["real_camera"] = m["real_camera"]
    stories = [_story(m, k, i0, i1) for k in range(len(m["tracked"]))]
    elements = [_element(m, e, stories, i0, i1) for e in range(len(m["els"]))]
    for e in elements:
        tr = e.get("entry")
        # the range opens on a global move: what "appears" during that move without a readable gesture was already there, it is the scene that arrives
        if tr and tr["gesture"] in ("mask", "instant", "fade", "tint", "unknown") and any(
                mv["from"] <= int(fr[i0]) + 4 * m["step"] and mv["from"] <= tr["from"] <= mv["to"] + 2 * m["step"] for mv in scenery["moves"]):
            e.pop("entry")
    for e in elements:
        for key in ("entry", "exit"):
            tr = e.get(key)
            if tr and tr.get("anchor") and any(mv["from"] <= tr["to"] and tr["from"] <= mv["to"] and math.hypot(mv["dx"], mv["dy"]) >= 8 for mv in scenery["moves"]):
                tr["anchor"] = None
                tr["during_global_move"] = True
    events = _events(scenery, elements)
    return {"tableau": fi["name"], "image": m["f"], "range": [int(fr[i0]), int(fr[i1])], "explored_range": m["explored"], "shot": m["shot"], "step": m["step"],
            "frames_read": int(i1 - i0 + 1), "bounds": {"start": "start of the shot" if fr[i0] - m["shot"][0] <= 2 * m["step"] else "the scene is not yet that of the tableau" if i0 > 0 else "limit of the explored range",
                                                     "end": "end of the shot" if m["shot"][1] - fr[i1] <= 2 * m["step"] else "the scene is no longer that of the tableau" if i1 < len(fr) - 1 else "limit of the explored range"},
            "scenery": scenery, "elements": elements, "events": events,
            "shapes": [{k: v for k, v in s.items() if k not in ("el", "area")} | {"element": m["els"][s["el"]]["name"]} for s in stories],
            "fingerprint": {"shapes": len(m["regs"]), "tracked": len(m["tracked"])}, "measurement_version": MEASUREMENT_VERSION}


# --------------------------------------------------------------------------
# Sheets, notice, command
# --------------------------------------------------------------------------


def _slug(name: str) -> str:
    from .cmd_layers import slug

    return slug(name)


def _plan(rel: dict, m):
    """The frames to extract: for the tableau's sheet, and for the strip of each element that enters, exits or moves."""
    import numpy as np

    step = m["step"]
    a, b = rel["range"]
    fr = m["frames"][(m["frames"] >= a) & (m["frames"] <= b)]

    def snap(f):
        return int(fr[int(np.argmin(np.abs(fr - f)))])

    marks = {}
    for f, txt in ((a, "start of the range"), (rel["image"], "TABLEAU FRAME"), (b, "end of the range")):
        marks.setdefault(snap(f), []).append(txt)
    for ev in rel["events"]:
        marks.setdefault(snap(ev["image"]), []).append(f"{ev['element']}: start")
        if ev["end"] - ev["image"] >= 6 * step:
            marks.setdefault(snap((ev["image"] + ev["end"]) // 2), []).append(f"{ev['element']}: middle")
        marks.setdefault(snap(ev["end"]), []).append(f"{ev['element']}: end")
    main = sorted(marks)
    if len(main) > 20:
        keep = {snap(a), snap(rel["image"]), snap(b)}
        rest = [f for f in main if f not in keep]
        keep |= {rest[int(i * len(rest) / 17)] for i in range(17)}
        main = sorted(keep)
    strips = []
    for e in rel["elements"]:
        if not e.get("box"):
            continue
        want = []
        for key, lab in (("entry", "entry"), ("exit", "exit")):
            tr = e.get(key)
            c = (tr or {}).get("curve")
            if c:                                               # read again at every frame: the last frame without it, then its curve at a regular step, its size under each thumbnail
                n_ = len(c["values"])
                step_ = max(1, math.ceil(n_ / 9))
                want.append((c["first_frame"] - 1, "entry, before its first measurement"))
                want += [(c["first_frame"] + i, f"entry ×{_n(c['values'][i])}") for i in list(range(0, n_, step_)) + ([n_ - 1] if (n_ - 1) % step_ else [])]
            elif tr:
                want += [(snap(f), lab) for f in np.linspace(tr["from"] - step, tr["to"] + step, 6)]
        v = e.get("life") or {}
        if v.get("pieces"):
            lo = e["entry"]["to"] if e.get("entry") else a
            hi = e["exit"]["from"] if e.get("exit") else b
            per = next((pc["period_frames"] for pc in v["pieces"] if pc.get("period_frames")), None)
            if per and hi - lo >= per:
                c0 = min(max(rel["image"] - per // 2, lo), hi - per)
                lo, hi = c0, c0 + per
            if hi > lo:
                want += [(snap(f), "life") for f in np.linspace(lo, hi, 8)]
        seen, uniq = set(), []
        for f, lab in want:
            if f not in seen:
                seen.add(f)
                uniq.append((f, lab))
        if uniq:
            strips.append({"element": e, "frames": sorted(uniq)})
    strips.sort(key=lambda s: -(s["element"]["box"][2] * s["element"]["box"][3]))
    return main, marks, strips[:14]


def render(wd: Workdir, rel: dict, m, out_dir: Path):
    """Writes the sheet of the tableau's states (motion.jpg) and one strip per element that enters, exits or moves (pieces/…jpg)."""
    import cv2
    import numpy as np

    video = wd.video()
    w, h = wd.size
    main, marks, strips = _plan(rel, m)
    M_of = {int(f): m["M"][i] for i, f in enumerate(m["frames"])}
    for t in sorted({f for s in strips for f, _ in s["frames"]} - set(M_of)):       # a frame the global measurement did not read: the mean of its neighbors
        near = [M_of[q] for q in (t - 1, t + 1) if q in M_of]
        if near:
            M_of[t] = sum(near) / len(near)
    for s in strips:
        s["frames"] = [(t, lab) for t, lab in s["frames"] if t in M_of]
    boxes = {e["name"]: (e["box"], e["attachment"]) for e in rel["elements"] if e.get("box")}
    for s in strips:
        x, y, bw, bh = s["element"]["box"]
        amp = max([pc.get("amplitude_px", 0) for pc in (s["element"].get("life") or {}).get("pieces", [])] + [0])
        mg = int(max(24, 0.25 * max(bw, bh)) + amp)
        x0, y0, x1, y1 = max(0, x - mg), max(0, y - mg), min(w, x + bw + mg), min(h, y + bh + mg)
        s["crop"], s["zoom"], s["tiles"] = (x0, y0, x1 - x0, y1 - y0), float(min(4.0, max(0.35, 300.0 / (x1 - x0)))), {}
        s["want"] = {f for f, _ in s["frames"]}
    need = sorted(set(main) | {f for s in strips for f in s["want"]})
    runs, cur = [], [need[0]]
    for f in need[1:]:
        if f - cur[-1] <= 48:
            cur.append(f)
        else:
            runs.append(cur)
            cur = [f]
    runs.append(cur)
    tiles = {}
    tw = 640
    k = tw / w
    for run in runs:
        want = set(run)
        for t, img in video.frames(run[0], run[-1] + 1):
            if t not in want:
                continue
            if t in marks and t in main:
                vis = cv2.resize(img, (tw, int(round(h * k))), interpolation=cv2.INTER_AREA)
                for ev in rel["events"]:
                    if ev["image"] <= t <= ev["end"] and ev["element"] in boxes:
                        (x, y, bw, bh), att = boxes[ev["element"]]
                        A = np.eye(3) if att == "screen" else M_of[t]
                        p0, p1 = A @ np.array([x, y, 1.0]), A @ np.array([x + bw, y + bh, 1.0])
                        cv2.rectangle(vis, (int(p0[0] * k), int(p0[1] * k)), (int(p1[0] * k), int(p1[1] * k)), (255, 0, 255), 1, cv2.LINE_AA)
                tiles[t] = vis
            for s in strips:
                if t in s["want"]:
                    x0, y0, cw, ch = s["crop"]
                    z = s["zoom"]
                    A = np.eye(3) if s["element"]["attachment"] == "screen" else np.linalg.inv(M_of[t])
                    Z = np.array([[z, 0, -x0 * z], [0, z, -y0 * z], [0, 0, 1.0]])
                    s["tiles"][t] = cv2.warpAffine(img, (Z @ A)[:2], (max(2, int(round(cw * z))), max(2, int(round(ch * z)))),
                                                   flags=cv2.INTER_AREA if z < 1 else cv2.INTER_CUBIC, borderValue=(40, 40, 40))
    shown = [t for t in main if t in tiles]
    labels = [(f"f{t} · " + "; ".join(marks[t]))[:72] for t in shown]
    sheet = make_sheet([tiles[t] for t in shown], labels=labels, cols=4, tile_w=tw,
                       title=f"{rel['tableau']} — what moves from f{rel['range'][0]} to f{rel['range'][1]} (magenta frame: the place of the element that enters or exits)")
    save_image(out_dir / "motion.jpg", sheet, quality=84)
    pdir = out_dir / "pieces"
    if pdir.exists():
        for old in pdir.glob("*.jpg"):
            old.unlink()
    for s in strips:
        got = [(t, lab) for t, lab in s["frames"] if t in s["tiles"]]
        if not got:
            continue
        e = s["element"]
        sheet = make_sheet([s["tiles"][t] for t, _ in got], labels=[f"{lab} f{t}" for t, lab in got], cols=min(8, len(got)),
                           title=f"{e['name']} — brought back to its place in the frame of f{rel['image']} (×{s['zoom']:.2g})")
        e["sheet"] = f"pieces/{_slug(e['name'])}.jpg"
        save_image(out_dir / e["sheet"], sheet, quality=86)


def describe_depth(k: float) -> str:
    return f"follows the global motion at ×{_n(k)}: a " + ("closer plane, which moves more than the rest" if k > 1 else "more distant plane, which moves less than the rest")


def describe_life(v: dict, depth=None) -> str:
    if depth and (not v or v.get("gesture") in ("fixed", None)):
        return describe_depth(depth)
    if not v or v.get("gesture") == "fixed":
        return "fixed"
    if v.get("gesture") == "not tracked":
        return "not tracked"
    if v.get("gesture") == "camera":
        return "not measured: the camera moves over almost the whole range (see the sheet)"
    shown = [pc for pc in v["pieces"] if pc["share_of_element"] >= 0.05 and pc["gesture"] != "quivers"][:3] or v["pieces"][:1]
    return "; ".join((f"{100 * pc['share_of_element']:.0f}% of the element " if len(shown) > 1 or pc["share_of_element"] < 0.8 else "") + describe_piece(pc) for pc in shown)


def describe_scenery(rel: dict) -> list:
    d, out = rel["scenery"], []
    for mv in d["moves"]:
        what = []
        if math.hypot(mv["dx"], mv["dy"]) >= 8:
            what.append(f"slides {int(round(math.hypot(mv['dx'], mv['dy'])))} px {_dir(mv['dx'], mv['dy'], toward=True)}")
        if abs(mv["zoom"] - 1) >= 0.015:
            what.append(f"{'grows' if mv['zoom'] > 1 else 'shrinks'} by ×{_n(mv['zoom'], 3)}")
        out.append(f"from f{mv['from']} to f{mv['to']} ({mv['images']} frames): the whole {' and '.join(what)}")
    return out


def summary(rel: dict) -> dict:
    """What the tableau card keeps of the motion survey."""
    els = []
    for e in rel["elements"]:
        row = {"name": e["name"], "attachment": e["attachment"], "life": describe_life(e.get("life"), e.get("depth"))}
        if e.get("depth"):
            row["depth"] = e["depth"]
        if e.get("attachment_sure") is False:
            row["attachment_sure"] = False
        if e.get("entry"):
            row["entry"] = describe_transition(e["entry"])
        if e.get("exit"):
            row["exit"] = describe_transition(e["exit"], is_exit=True)
        if e.get("sheet"):
            row["sheet"] = e["sheet"]
        row["tracked_share"] = e["tracked_share"]
        els.append(row)
    return {"range": rel["range"], "step": rel["step"], "file": "motion.json", "notice": "MOTION.md", "sheet": "motion.jpg", "scenery": describe_scenery(rel),
            "background_fixed_on_screen": rel["scenery"].get("background_fixed_on_screen"), "real_camera": rel["scenery"].get("real_camera"), "events": rel["events"], "elements": els, "fingerprint": rel["fingerprint"]}


def notice(rel: dict) -> str:
    a, b = rel["range"]
    fps = rel.get("fps") or 60.0
    L = [f"# What moves — tableau \"{rel['tableau']}\" (f{rel['image']})", "",
         f"Measured range: f{a} → f{b} ({_n((b - a) / fps, 1)} s), one frame out of {rel['step']}. It starts where {rel['bounds']['start']} and ends where {rel['bounds']['end']}.".replace("where start of the shot", "at the start of the shot").replace("where end of the shot", "at the end of the shot").replace("where limit", "at the limit"),
         "", "Dimensions are in video pixels, in the frame of the tableau picture. An entry runs from the last frame where the piece is absent to the one where it "
         "reaches **90% of its size** (or of its place, for a slide); when it takes longer to settle, the notice adds the frame where it is fully in place "
         "(within 1.5%, and it stays there). An entry by size (it grows, it opens) is read again at every frame: its dates are exact to the frame, and its **curve** is given "
         f"below; that is what must be reused to redo the gesture (its first visible frame is the one where the piece covers at least 3% of its area: it may be faintly visible, "
         f"tiny, one frame earlier). The other dates are exact to within one frame read (one out of {rel['step']}): the piece may appear one frame after \"from\". "
         "A fixed point that is not stated was not measured. \"Attached to the scenery\": the element follows the rest of the scene when "
         "it slides or grows. \"Attached to the screen\": it stays in its place when the scene moves, like an overlay.",
         "", "Sheets: `motion.jpg` (the states of the tableau, from the start to the end of the range) and `pieces/` (one strip per element that enters, exits or moves, brought back to its place).", ""]
    L += ["## The whole scene", ""]
    dec = describe_scenery(rel)
    L += [f"- {p}." for p in dec] or ["- The whole does not move over the range."]
    if dec and rel["scenery"].get("background_fixed_on_screen") and not rel["scenery"].get("real_camera"):
        L.append("- **The background does not follow**: it stays identical on screen during these moves. It is the elements that slide over a fixed background, not a camera that moves.")
    elif dec and rel["scenery"].get("real_camera"):
        L.append("- It is a camera that moves" + (" (the background itself does not change on screen)" if rel["scenery"].get("background_fixed_on_screen") else "")
                 + f". Far from its pose at f{rel['image']}, parallax distorts a shape's gap from its place: the elements' own gesture is read only near that pose.")
    if rel["scenery"]["max_realignment_px"] >= 4:
        L.append(f"- The camera trajectory from `motion` was realigned on the shapes of the tableau (up to {rel['scenery']['max_realignment_px']:.0f} px).")
    L += ["", "## Sequence of events", ""]
    if rel["events"]:
        L += ["| Frames | Element | What happens |", "|---|---|---|"]
        L += [f"| f{ev['image']} → f{ev['end']} | {ev['element']} | {ev['what']} |" for ev in rel["events"]]
    else:
        L.append("Nothing enters or exits over the range.")
    L += ["", "## Element by element", "", "| Element | Layer | Attached | Entry | While the tableau holds | Exit | Tracking | Strip |", "|---|---|---|---|---|---|---|---|"]
    for e in rel["elements"]:
        att = ("to the screen" if e["attachment"] == "screen" else "to the scenery") + (" (undecidable: nothing slid)" if e.get("attachment_sure") is False else "")
        L.append(f"| {e['name']} | {e['layer']} | {att} | {describe_transition(e['entry']) if e.get('entry') else '—'} | {describe_life(e.get('life'), e.get('depth'))} | "
                 f"{describe_transition(e['exit'], is_exit=True) if e.get('exit') else '—'} | {100 * e['tracked_share']:.0f}% of its area, {e['tracked_shapes']} shape{'s' if e['tracked_shapes'] > 1 else ''} out of {e['shapes']} | "
                 f"{'`' + e['sheet'] + '`' if e.get('sheet') else '—'} |")
    crb = [e for e in rel["elements"] if (e.get("entry") or {}).get("curve")]
    if crb:
        L += ["", "## Entry curves, frame by frame", "",
              "The size of the piece at each frame, from its first visible frame, as a share of its settled size (1.00): its width for a piece that opens, the mean of its "
              "width and its height for a piece that grows. The series stops when the piece is in place. Measured on its largest shape (its number in `drawing.svg`).", "",
              "| Element | Measured | First visible frame | Value at each frame | Peak | Pace of the rise |", "|---|---|---|---|---|---|"]
        for e in crb:
            tr, c = e["entry"], e["entry"]["curve"]
            som = f"×{_n(tr['overshoot'])} at +{tr['peak'] - c['first_frame']}" if tr.get("overshoot") else "no overshoot"
            L.append(f"| {e['name']} (f{c['shape']}) | {c['measured']} | f{c['first_frame']} | " + " ".join(_n(x) for x in c["values"]) + f" | {som} | {c.get('pace') or '—'} |")
    mob = [e for e in rel["elements"] if (e.get("life") or {}).get("pieces")]
    if mob:
        L += ["", "## Moving pieces", "", "Shapes carry the number of their path in `drawing.svg` (\"f12\" for shape 12). Shapes that make the same gesture are to be drawn as a separate piece.", ""]
        for e in mob:
            L.append(f"**{e['name']}** — {100 * e['life']['moving_share']:.0f}% of its tracked area moves.")
            for pc in e["life"]["pieces"]:
                ids = ", ".join(f"f{i}" for i in pc["shapes"][:16]) + ("…" if len(pc["shapes"]) > 16 else "")
                piv = (" Pivot: " + "; ".join(f"f{q['shape']} around ({q['x']}, {q['y']})" for q in pc["pivots"][:4]) + ".") if pc.get("pivots") else ""
                L.append(f"- {ids}: {describe_piece(pc)}.{piv}")
            L.append("")
    weak = [e["name"] for e in rel["elements"] if e["tracked_share"] < 0.4]
    L += ["", "## What this measurement does not say", "",
          "- A gradient shape, or one of the same tint as its neighbor, is not tracked by its color: all that is known is when it is in its place."
          + (f" Poorly tracked elements here: {', '.join(weak[:10])}{'…' if len(weak) > 10 else ''}." if weak else ""),
          "- A pivot and an angle are read on the major axis of an elongated shape: on a round shape, or one partly hidden, they are missing.",
          "- The gesture of an entry is read on its first visible frame: an entry shorter than four frames is called \"instant\". Only entries by size have a curve: "
          "not exits, nor a stroke, nor a mask (two dates only; where the stroke starts and in which direction, the strip shows it).",
          "- When the curves of pieces of the same kind do not agree within a tableau, take their median: a piece that appears one frame later reads as shifted.",
          "- The fixed point of a piece is read on its box, not on what holds it: nothing here says it is at the end of its stem or of its tip.",
          "- Look at the strips: they show what a piece uncovers when it moves, and what the numbers do not say.", ""]
    return "\n".join(L)


def _one(wd: Workdir, tdir: Path, args) -> dict:
    from .cmd_layers import _card_md

    fi = load_json(tdir / "card.json")
    m = measure(wd, fi, args.reach, getattr(args, "t0", None), getattr(args, "t1", None))
    rel = interpret(m, fi)
    curves(wd, m, rel)
    rel = _tidy(rel)
    rel["fps"] = wd.fps
    render(wd, rel, m, tdir)
    save_json(tdir / "motion.json", rel)
    (tdir / "MOTION.md").write_text(notice(rel), encoding="utf-8")
    fi["motion"] = summary(rel)
    fi.setdefault("files", {})["motion"] = "motion.json"
    save_json(tdir / "card.json", fi)
    (tdir / "CARD.md").write_text(_card_md(fi), encoding="utf-8")
    return rel


def _rewrite(wd: Workdir, tdir: Path) -> int:
    """Rewrites the notices and the cards from the measurements already made, without reading the video again (after an update of the sentences)."""
    from .cmd_layers import _card_md

    n = 0
    for mp in sorted(tdir.glob("*/motion.json")):
        rel = _tidy(load_json(mp))
        save_json(mp, rel)
        (mp.parent / "MOTION.md").write_text(notice(rel), encoding="utf-8")
        fp = mp.parent / "card.json"
        if fp.exists():
            fi = load_json(fp)
            if fi.get("image") == rel.get("image"):
                fi["motion"] = summary(rel)
                fi.setdefault("files", {})["motion"] = "motion.json"
                save_json(fp, fi)
                (mp.parent / "CARD.md").write_text(_card_md(fi), encoding="utf-8")
        n += 1
    print(f"{n} motion notice(s) rewritten from the measurements in place")
    return 0


def cmd_pieces(args):
    wd = Workdir(args.workdir)
    tdir = wd.root / "tableaux"
    if getattr(args, "rewrite", False):
        return _rewrite(wd, tdir)
    if getattr(args, "all", False):
        todo = [fp.parent for fp in sorted(tdir.glob("*/card.json"))] if tdir.exists() else []
    elif args.spec:
        sp = Path(args.spec).expanduser()
        if not sp.exists():
            die(f"survey not found: {sp}")
        spec = load_json(sp)
        f = spec.get("image")
        todo = [tdir / _slug(spec.get("name") or f"f{int(f):04d}")]
        if not (todo[0] / "card.json").exists():
            die(f"no card for this survey ({todo[0].name}): run `capy layers --spec` first")
    else:
        die("give a survey (--spec), or --all to measure every tableau that has a card")
    done = skipped = 0
    failed = []
    for d in todo:
        if getattr(args, "all", False) and (d / "motion.json").exists() and not args.refresh and load_json(d / "motion.json").get("measurement_version") == MEASUREMENT_VERSION:
            skipped += 1
            continue
        try:
            rel = _one(wd, d, args)
        except SystemExit:
            failed.append(d.name)
            continue
        except Exception as e:                                   # a tableau that breaks must not stop the others
            if not getattr(args, "all", False):
                raise
            failed.append(d.name)
            print(f"FAILED {d.name} · {type(e).__name__}: {e}")
            continue
        done += 1
        a, b = rel["range"]
        ent = sum(1 for e in rel["elements"] if e.get("entry"))
        mob = sum(1 for e in rel["elements"] if (e.get("life") or {}).get("pieces"))
        if rel["scenery"].get("real_camera"):
            print(f"       (a real camera moves over this range: the elements' own gesture is read only near its pose at f{rel['image']})")
        print(f"ok     {d.name} · f{a} → f{b} ({rel['frames_read']} frames read) · {len(rel['scenery']['moves'])} global move(s), {ent} entry(ies), "
              f"{sum(1 for e in rel['elements'] if e.get('exit'))} exit(s), {mob} moving element(s) out of {len(rel['elements'])}")
        if not getattr(args, "all", False):
            for ev in rel["events"]:
                print(f"         f{ev['image']} → f{ev['end']} · {ev['element']}: {ev['what']}")
            for e in rel["elements"]:
                if (e.get("life") or {}).get("pieces") or e.get("depth"):
                    print(f"         {e['name']}: {describe_life(e['life'], e.get('depth'))}")
            print(f"→ {d / 'MOTION.md'} · motion.json · motion.jpg · pieces/")
    if getattr(args, "all", False):
        print(f"{done} tableau(x) measured, {skipped} already measured, {len(failed)} failed" + (": " + ", ".join(failed[:12]) if failed else ""))
    return 1 if failed else 0
