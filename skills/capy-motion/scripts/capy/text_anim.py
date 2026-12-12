"""Frame-by-frame measurements of a text track, then classification of its entry and its exit.

For each frame around the life of a track, the "ink map" (0 = background, 1 = text color) is measured
in the text's area, and from it we derive:

- `ink`       amount of ink (sum of the map), relative to the held state;
- `opacity`   peak value of the map (1 = full color) → contrast ramp of a fade;
- `sharpness` edge energy per unit of ink → blur;
- position (center of mass of the ink), ink box, size;
- number of characters read by the OCR → progressive writing.

A fade raises `opacity` and `ink` together; a blur keeps `ink` but crushes `sharpness`; a
slide moves the center; a change of scale changes the size; a typewriter makes
the read string grow. The classification applies these rules and gives a confidence: it must be checked
by eye on the frame strip saved alongside.

All this assumes that the ink map contains only the text. What has its color without being it (the
dark background around a light card under a dark text, a neighboring line, a cursor) is removed
before the measurements: by its shape when the text is read at that frame (`text_measure.foreign_ink`), by
its permanence when it is not (`static_ink`). Without this, a fade on a card comes out as a slide:
during the ramp, the foreign element weighs more than the text and pulls the center and the box toward it.
"""
from __future__ import annotations

import math


# --------------------------------------------------------------------------
# Boxes over time
# --------------------------------------------------------------------------


def box_at(obs: list[dict], f: int) -> list[float]:
    """OCR box of a track at frame f: measured, interpolated between two readings, or extrapolated at the ends."""
    if f <= obs[0]["f"]:
        b = list(obs[0]["box"])
        if len(obs) >= 2 and f < obs[0]["f"]:
            o1 = next((o for o in obs[1:] if o["f"] - obs[0]["f"] >= 1), None)
            if o1 and o1["f"] - obs[0]["f"] <= 4:
                k = min(obs[0]["f"] - f, 4) / (o1["f"] - obs[0]["f"])
                for i in range(2):
                    b[i] -= (o1["box"][i] - obs[0]["box"][i]) * k
        return b
    if f >= obs[-1]["f"]:
        b = list(obs[-1]["box"])
        if len(obs) >= 2 and f > obs[-1]["f"]:
            o1 = next((o for o in reversed(obs[:-1]) if obs[-1]["f"] - o["f"] >= 1), None)
            if o1 and obs[-1]["f"] - o1["f"] <= 4:
                k = min(f - obs[-1]["f"], 4) / (obs[-1]["f"] - o1["f"])
                for i in range(2):
                    b[i] += (obs[-1]["box"][i] - o1["box"][i]) * k
        return b
    lo, hi = 0, len(obs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if obs[mid]["f"] <= f:
            lo = mid
        else:
            hi = mid
    a, b = obs[lo], obs[hi]
    if a["f"] == f:
        return list(a["box"])
    u = (f - a["f"]) / float(b["f"] - a["f"])
    return [a["box"][i] + (b["box"][i] - a["box"][i]) * u for i in range(4)]


def roi_for(obs: list[dict], f: int, W: int, H: int) -> tuple[int, int, int, int]:
    """Measurement area at frame f: the text box slightly widened; much wider outside the read life of the track."""
    from .text_measure import CONTEXT_PAD, clip_box

    b = box_at(obs, f)
    inside = obs[0]["f"] <= f <= obs[-1]["f"]
    if inside:
        return clip_box(b, W, H, pad_x=CONTEXT_PAD * b[3], pad_y=CONTEXT_PAD * b[3])
    edge = obs[0]["box"] if f < obs[0]["f"] else obs[-1]["box"]
    x0 = min(b[0], edge[0])
    y0 = min(b[1], edge[1])
    x1 = max(b[0] + b[2], edge[0] + edge[2])
    y1 = max(b[1] + b[3], edge[1] + edge[3])
    h = edge[3]
    return clip_box([x0, y0, x1 - x0, y1 - y0], W, H, pad_x=0.45 * h, pad_y=0.45 * h)


# --------------------------------------------------------------------------
# Measurement of a frame
# --------------------------------------------------------------------------


def zone_alpha(crop, ink, bg_ref, k_open: int):
    """Ink map of a measurement area: background taken from its border, slow background removed (see `alpha_map`)."""
    import numpy as np

    from .text_measure import _ring, alpha_map

    ink = np.asarray(ink, dtype=np.float32)
    bg_ref = np.asarray(bg_ref, dtype=np.float32)
    bg = np.median(_ring(crop[:, :, ::-1].astype(np.float32)), axis=0)
    # border overrun by ink (area too tight, text everywhere): the reference background is kept
    if np.linalg.norm(bg - ink) < 0.5 * np.linalg.norm(bg_ref - ink):
        bg = bg_ref
    return alpha_map(crop, ink, bg, local_bg=k_open)


def _core_in(roi, box):
    """Box (x, y, w, h) of the full image → (x0, y0, x1, y1) in the coordinates of the area `roi`."""
    return (box[0] - roi[0], box[1] - roi[1], box[0] + box[2] - roi[0], box[1] + box[3] - roi[1])


def static_ink(edge_crop, roi, ink, bg_ref, k_open: int, box):
    """Ink foreign to the track, taken in `roi` on a frame where the text was read in `box` (x, y, w, h).

    `edge_crop` is the content of `roi` at that frame (the first or last reading of the track). Everything
    there that has the text's color outside its read box is not the text: dark border of a light card, neighboring
    text of the same color. Inside the read box, only what comes from the edge of the area is kept (`foreign_ink`).
    This map is used to clean the frames where the text is not yet (or no longer) read: only
    what was already at the same place is removed there, so neither a text arriving from elsewhere nor its blur.
    """
    import cv2
    import numpy as np

    from .text_measure import foreign_ink

    if edge_crop is None or edge_crop.shape[0] < 3 or edge_crop.shape[1] < 3:
        return None
    a = zone_alpha(edge_crop, ink, bg_ref, k_open)
    core = _core_in(roi, box)
    pad = 0.12 * box[3]
    own = np.zeros(a.shape, dtype=bool)
    oy0, oy1 = max(0, int(core[1] - pad)), max(0, int(math.ceil(core[3] + pad)))
    ox0, ox1 = max(0, int(core[0] - pad)), max(0, int(math.ceil(core[2] + pad)))
    own[oy0:oy1, ox0:ox1] = True
    foreign = foreign_ink(a, core)
    if foreign is not None:
        own &= ~foreign
    a[own] = 0.0
    if float(a.max()) < 0.12:
        return None
    # one pixel of tolerance: video encoding makes edges jitter from one frame to the next
    return cv2.dilate(a, np.ones((3, 3), np.uint8))


def frame_measure(img, roi, ink, bg_ref, k_open: int, inner=None, core=None, static=None) -> dict:
    """Measurements of the ink map in `roi` = (x0, y0, x1, y1). Coordinates returned in the full image.

    `inner` = (x0, y0, x1, y1): when the text was read at that frame, only the measurements taken in its box
    count (the rest of the area only serves to estimate the background), so as not to pick up a neighbor of the same color.
    `core` = (x, y, w, h), the read box itself: ink that comes from the edge of the area without fitting in that
    box is removed (`foreign_ink`); without this, the dark background around a light card counts as dark
    text, and during a fade it weighs more than the text: false movement, false scale.
    `static`: map of the known foreign ink (`static_ink`), removed when the text is not read at that frame.
    """
    import numpy as np

    from .text_measure import foreign_ink

    x0, y0, x1, y1 = roi
    crop = img[y0:y1, x0:x1]
    out = {"ink": 0.0, "peak": 0.0, "sharp": 0.0, "cx": None, "cy": None, "box": None, "sx": None, "sy": None}
    if crop.shape[0] < 3 or crop.shape[1] < 3:
        return out
    a = zone_alpha(crop, ink, bg_ref, k_open)
    if core is not None:
        foreign = foreign_ink(a, _core_in(roi, core))
        if foreign is not None:
            a[foreign] = 0.0
            out["foreign"] = round(float(foreign.mean()), 4)
    if static is not None and static.shape == a.shape:
        a = np.clip(a - static, 0.0, None)
    if inner is not None:
        ix0, iy0 = max(0, int(inner[0]) - x0), max(0, int(inner[1]) - y0)
        ix1, iy1 = min(a.shape[1], int(inner[2]) - x0), min(a.shape[0], int(inner[3]) - y0)
        if ix1 - ix0 >= 3 and iy1 - iy0 >= 3:
            keep = np.zeros_like(a)
            keep[iy0:iy1, ix0:ix1] = a[iy0:iy1, ix0:ix1]
            a = keep
    mass = float(a.sum())
    if mass < 2.0:
        return out
    peak = float(np.percentile(a, 99.6)) if a.size > 600 else float(a.max())
    # sharpness = slope of the steepest edges, relative to the peak: depends neither on the size of the
    # text nor on its opacity (an enlarged or half-transparent text stays "sharp")
    gy, gx = np.gradient(a)
    grad = np.sqrt(gx * gx + gy * gy)
    edge = float(np.percentile(grad[a > 0.1 * max(peak, 1e-3)], 97)) if (a > 0.1 * max(peak, 1e-3)).sum() > 20 else float(grad.max())
    out.update({"ink": mass, "peak": peak, "sharp": edge / max(peak, 1e-3)})
    w = np.where(a >= max(0.12, 0.2 * peak), a, 0.0)
    ws = float(w.sum())
    if ws > 1e-3:
        ys, xs = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        cx = float((w * xs).sum() / ws)
        cy = float((w * ys).sum() / ws)
        out["cx"], out["cy"] = x0 + cx, y0 + cy
        out["sx"] = float(math.sqrt(max(0.0, (w * (xs - cx) ** 2).sum() / ws)))
        out["sy"] = float(math.sqrt(max(0.0, (w * (ys - cy) ** 2).sum() / ws)))
    mask = a >= max(0.5 * peak, 0.15)
    need = 2 if min(mask.shape) > 40 else 1
    rsum = mask.sum(axis=1)
    on = rsum >= max(need, 0.06 * float(rsum.max()))
    # main band of rows: the body of the text, plus what almost touches it (dots, accents, descenders);
    # a neighbor of the same color separated by a real gap (line above, halo) stays out
    runs, cur = [], None
    for y in range(len(on) + 1):
        v = y < len(on) and bool(on[y])
        if v and cur is None:
            cur = y
        elif not v and cur is not None:
            runs.append([cur, y, float(rsum[cur:y].sum())])
            cur = None
    if runs:
        k = max(range(len(runs)), key=lambda i: runs[i][2])
        r0, r1 = runs[k][0], runs[k][1]
        tol = max(1.0, 0.14 * (r1 - r0))
        i = k - 1
        while i >= 0 and r0 - runs[i][1] <= tol:
            r0 = runs[i][0]
            i -= 1
        i = k + 1
        while i < len(runs) and runs[i][0] - r1 <= tol:
            r1 = runs[i][1]
            i += 1
        cols = np.nonzero(mask[r0:r1].sum(axis=0) >= need)[0]
        if len(cols):
            out["box"] = [float(x0 + cols[0]), float(y0 + r0), float(cols[-1] + 1 - cols[0]), float(r1 - r0)]
            out["fills_roi"] = bool((cols[-1] + 1 - cols[0]) >= 0.94 * a.shape[1])
    return out


# --------------------------------------------------------------------------
# Classification of the entry and the exit
# --------------------------------------------------------------------------


def _med(vals):
    import numpy as np

    vals = [v for v in vals if v is not None and not (isinstance(v, float) and math.isnan(v))]
    return float(np.median(vals)) if vals else None


def _direction(dx: float, dy: float) -> str:
    if abs(dx) >= abs(dy):
        return "right" if dx > 0 else "left"
    return "down" if dy > 0 else "up"


_DIR_WORDS = {"right": "to the right", "left": "to the left", "up": "upward", "down": "downward"}


def classify_edge(track: dict, side: str, fps: float, frame_range: tuple[int, int], others: list[dict] | None = None,
                  shots: dict | None = None) -> dict:
    """Classifies the entry (`side="enter"`) or the exit (`side="exit"`) of a track from its per-frame measurements.

    `track["rows"]`: dict frame → measurements (see `frame_measure`) + `n` (characters read) + `seen` (read by the OCR).
    For the exit, the sequence is walked backward: all the reasoning is written "as an entry".
    """
    import numpy as np

    rows = track["rows"]
    F0, F1 = track["F0"], track["F1"]
    cap = max(4.0, float(track["ref"].get("cap_h") or 10.0))
    full_len = len(track["text"])
    enter = side == "enter"
    sgn = 1 if enter else -1
    edge = F0 if enter else F1
    life = F1 - F0 + 1
    start, end = frame_range
    pre = int(round(0.5 * fps))
    post = int(min(max(8, round(1.5 * fps)), max(3, life - 1)))
    seq = [edge - sgn * pre + sgn * i for i in range(pre + post + 1)]
    seq = [f for f in seq if f in rows and start <= f < end]
    res: dict = {"type": None, "also": [], "confidence": 0.5}
    if len(seq) < 3 or edge not in seq:
        res.update({"type": "unknown", "confidence": 0.1, "note": "too few frames measured"})
        return res
    ie = seq.index(edge)
    R = [rows[f] for f in seq]
    n = len(R)
    info_ = track["info"]
    chain = info_["reveal_in"] if enter else info_["reveal_out"]

    # reference held state: after the entry, away from the edge of the track
    settled_zone = R[min(n - 1, ie + 6):]
    if len(settled_zone) < 3:
        settled_zone = R[-3:]
    m_ref = _med([r["ink"] for r in settled_zone]) or 1.0
    p_ref = _med([r["peak"] for r in settled_zone]) or 1.0
    s_ref = _med([r["sharp"] for r in settled_zone if r["ink"] > 0]) or 1.0
    m = [r["ink"] / m_ref for r in R]
    p = [r["peak"] / p_ref for r in R]
    s = [(r["sharp"] / s_ref) if r["ink"] > 0 else 0.0 for r in R]
    pos = [(r["cx"], r["cy"]) if r["cx"] is not None else None for r in R]

    def size_of(r):
        if not r.get("box"):
            return None
        return float(r["box"][3]) if chain else math.sqrt(max(1.0, r["box"][2] * r["box"][3]))

    siz = [size_of(r) for r in R]

    def step(i, j):
        if pos[i] is None or pos[j] is None:
            return None
        return math.hypot(pos[j][0] - pos[i][0], pos[j][1] - pos[i][1])

    # 1) first frame where the text leaves a trace. We go back from the first OCR reading, as long as
    #    the ink exceeds the "stray" level from before and position and size stay continuous.
    pre_m = [m[i] for i in range(0, ie)]
    base = float(np.percentile(pre_m, 20)) if pre_m else 0.0
    base = min(base, 0.9)
    # area already busy before the appearance: a clear rise is required to go back earlier
    thr = base + (0.10 if base < 0.15 else 0.45) * (1.0 - base)

    def trace(i):
        if not (m[i] > thr and p[i] >= 0.08 and pos[i] is not None):
            return False
        j = i + 1
        if siz[i] and siz[j] and not (0.5 <= siz[i] / siz[j] <= 2.0):
            return False
        st = step(i, j)
        nxt = step(j, j + 1) if j + 1 < n else None
        if st is not None and st > max(1.5 * cap, 2.5 * (nxt or 0.0) + 0.6 * cap):
            return False
        return True

    ia = ie
    polluted = base > 0.3
    # area already busy before (another element of the same color): the first OCR reading is the safest reference
    while not polluted and ia > 0 and trace(ia - 1):
        ia -= 1
    at_limit = (seq[ia] == start) if enter else (seq[ia] == end - 1)
    window_limit = ia == 0 and not at_limit

    # 2) frame where everything settles: opacity, sharpness, speed, size, complete text
    v = [step(i, i + 1) if i + 1 < n else None for i in range(n)]
    g = [abs(math.log(siz[i + 1] / siz[i])) if i + 1 < n and siz[i] and siz[i + 1] else None for i in range(n)]
    full_from = None
    if chain:
        st_ = info_["states"]
        full_frame = st_[0]["frame"] if enter else st_[-1]["last_frame"]
        full_from = seq.index(full_frame) if full_frame in seq else None

    def settled(i):
        if i >= n or pos[i] is None:
            return False
        if p[i] < 0.9 or s[i] < 0.85 or not (0.8 <= m[i] <= 1.25):
            return False
        if full_from is not None and i < full_from:
            return False
        # the next frame is dimmed (button being pressed, passing reflection): its center and size are
        # poorly measured, the step leading to it proves neither movement nor change of scale
        if i + 1 < n and p[i + 1] < 0.9:
            return True
        fut_v = _med(v[i + 1:i + 5])
        # a slow, regular drift (camera) is tolerated, not an accelerating whip pan
        if v[i] is not None and v[i] > max(0.02 * cap + 0.3, min(1.35 * (fut_v or 0.0) + 0.2, 0.12 * cap + 1.0)):
            return False
        fut_g = _med(g[i + 1:i + 5])
        if g[i] is not None and g[i] > max(0.008, 1.35 * (fut_g or 0.0) + 0.003):
            return False
        return True

    is_ = None
    if full_from is not None and full_from >= ia:
        is_ = full_from  # progressive writing: held when the text is complete
    else:
        for i in range(ia, n):
            if settled(i) and (i + 1 >= n or settled(i + 1)):
                is_ = i
                break
    never = is_ is None
    if never:
        is_ = min(n - 1, max(ia + 1, ie + min(post, int(round(fps)))))
    elif full_from is None:
        # fade: the hold is the end of the opacity ramp, not the crossing of 90%
        k = 0
        while is_ + 1 < n and k < 6 and p[is_] < 0.985 and p[is_ + 1] > p[is_] + 0.012 and pos[is_ + 1] is not None:
            is_ += 1
            k += 1
    duration = is_ - ia
    seg = list(range(ia, is_ + 1))

    # 3) components measured between the appearance and the hold
    comps: dict[str, dict] = {}
    scale_rel = [(siz[i] / siz[is_]) if siz[i] and siz[is_] else None for i in range(n)]
    # ink relative to the text's area: > 1 = luminous halo around the letters, not a change of size
    ink_n = [m[i] / (scale_rel[i] ** 2) if scale_rel[i] else m[i] for i in range(n)]
    p0, m0 = p[ia], m[ia]
    s_min = min(s[i] for i in seg)
    # luminous halo: much more ink than the text's area, while the edges stay fairly steep
    ink_max = max(ink_n[i] for i in seg)
    if duration >= 1 and ink_max >= 1.6 and s_min >= 0.45 and min(p[i] for i in seg) >= 0.75:
        comps["glow"] = {"ink_max": round(ink_max, 2), "sharpness_min": round(s_min, 3)}
    elif duration >= 1 and s_min < 0.65:
        comps["blur"] = {"sharpness_min": round(s_min, 3)}
    if duration >= 2 and p0 < 0.7 and m0 < 0.75:
        comps["fade"] = {"opacity_start": round(p0, 3),
                         "frames": int(next((i for i in seg if p[i] >= 0.9), is_) - ia)}
    # movement: net vector, corrected for a regular drift (camera); direction = largest excursion
    drift = (0.0, 0.0)
    tail = [(pos[i + 1][0] - pos[i][0], pos[i + 1][1] - pos[i][1]) for i in range(is_, min(n - 1, is_ + 5))
            if pos[i] is not None and pos[i + 1] is not None]
    if len(tail) >= 4:
        mx, my = _med([q[0] for q in tail]), _med([q[1] for q in tail])
        dev = _med([math.hypot(q[0] - mx, q[1] - my) for q in tail])
        if dev <= 0.5 * math.hypot(mx, my) + 0.3:
            drift = (mx, my)
    if duration >= 1 and pos[ia] is not None and pos[is_] is not None and not chain:
        net = (pos[is_][0] - pos[ia][0] - drift[0] * duration, pos[is_][1] - pos[ia][1] - drift[1] * duration)
        far_i = max((i for i in seg if pos[i] is not None), key=lambda i: math.hypot(pos[i][0] - pos[is_][0], pos[i][1] - pos[is_][1]))
        far = (pos[is_][0] - pos[far_i][0], pos[is_][1] - pos[far_i][1])
        dn, df = math.hypot(*net), math.hypot(*far)
        vec = far if df > 1.3 * dn else net
        # text wider than the measured area (greatly enlarged): the center of mass no longer means anything
        unreliable = bool(R[ia].get("fills_roi")) and bool(scale_rel[ia]) and abs(math.log(scale_rel[ia])) >= 0.47
        if max(dn, df) >= max(0.35 * cap, 8.0) and not unreliable:
            comps["slide"] = {"direction": _direction(vec[0] * sgn, vec[1] * sgn), "dx": round(net[0] * sgn, 1), "dy": round(net[1] * sgn, 1),
                              "distance_px": round(dn, 1), "distance_cap": round(dn / cap, 2)}
            if df > 1.3 * dn:
                comps["slide"]["excursion_px"] = round(df, 1)
                comps["slide"]["note"] = "non-straight path: overshoots its place then comes back (or changes direction)"
    if duration >= 1 and scale_rel[ia] and not chain:
        r = scale_rel[ia]
        thr_s = 0.22 if ("blur" in comps or "glow" in comps) else 0.10
        if abs(math.log(r)) >= thr_s:
            grows = (r < 1.0) == enter  # in real time: is the text growing?
            comps["scale"] = {"from": round(r if enter else 1.0, 3), "to": round(1.0 if enter else r, 3), "direction": "up" if grows else "down"}
    if chain and len(chain) >= 2:
        full = info_["states"][0 if enter else -1]["text"]
        steps = [c["chars"] for c in chain]
        fr = [c["frame"] for c in chain]
        full_f = info_["states"][0]["frame"] if enter else info_["states"][-1]["last_frame"]
        span = abs(full_f - fr[0]) if enter else abs(fr[-1] - full_f)
        total = (full_len - steps[0]) if enter else (full_len - steps[-1])
        on_words = all(c["chars"] >= len(full) or full[c["chars"]:c["chars"] + 1] == " " or full[c["chars"] - 1:c["chars"]] == " " for c in chain)
        comps["reveal"] = {"unit": "word" if on_words else "character", "chars_per_frame": round(total / max(1, span), 2),
                           "steps": [[c["frame"], c["chars"]] for c in chain] + ([[int(full_f), full_len]] if enter else []),
                           "total_chars": full_len}
    # reveal by a mask: the ink box grows on one side, the other edge does not move, without blur or fade
    if not chain and duration >= 2 and R[ia].get("box") and R[is_].get("box") and "blur" not in comps and p0 >= 0.6:
        a_, b_ = R[ia]["box"], R[is_]["box"]
        W_, H_ = track.get("frame_size", (10 ** 9, 10 ** 9))
        touches = a_[0] <= 2 or a_[1] <= 2 or a_[0] + a_[2] >= W_ - 2 or a_[1] + a_[3] >= H_ - 2
        if not touches:
            if a_[2] <= 0.6 * b_[2] and abs(a_[3] - b_[3]) <= 0.2 * b_[3]:
                left_fixed = abs(a_[0] - b_[0]) <= 0.06 * b_[2]
                right_fixed = abs(a_[0] + a_[2] - b_[0] - b_[2]) <= 0.06 * b_[2]
                if left_fixed != right_fixed:
                    comps["wipe"] = {"direction": ("right" if left_fixed else "left") if enter else ("left" if left_fixed else "right"),
                                     "width_start": round(a_[2] / b_[2], 3)}
            elif a_[3] <= 0.6 * b_[3] and abs(a_[2] - b_[2]) <= 0.2 * b_[2]:
                top_fixed = abs(a_[1] - b_[1]) <= 0.1 * b_[3]
                bottom_fixed = abs(a_[1] + a_[3] - b_[1] - b_[3]) <= 0.1 * b_[3]
                if top_fixed != bottom_fixed:
                    comps["wipe"] = {"direction": ("down" if top_fixed else "up") if enter else ("up" if top_fixed else "down"),
                                     "height_start": round(a_[3] / b_[3], 3)}
            if "wipe" in comps:
                comps.pop("slide", None)
                comps.pop("scale", None)

    # 4) main type, by order of priority
    blur_name = "blur-in" if enter else "blur-out"
    names = {"reveal": "word-by-word" if comps.get("reveal", {}).get("unit") == "word" else "typewriter", "wipe": "mask-wipe",
             "slide": f"slide-{comps.get('slide', {}).get('direction', '')}", "scale": "scale", "blur": blur_name, "glow": "glow", "fade": "fade"}
    order = ["reveal", "wipe", "slide", "scale", "blur", "fade", "glow"]
    present = [k for k in order if k in comps]
    typ = names[present[0]] if present else "cut"
    also = [names[k] for k in present[1:]]

    # 5) confidence
    conf = 0.85
    notes = []
    if at_limit and ia == ie and typ == "cut":
        typ, also, conf = ("already present" if enter else "still present"), [], 0.9
        notes.append("visible from the first analyzed frame" if enter else "visible up to the last analyzed frame")
        comps = {}
    else:
        if at_limit:
            conf -= 0.1
            notes.append("starts with the video: the state before does not exist" if enter else "ends with the video")
        if window_limit:
            conf -= 0.25
            notes.append("trace visible up to the edge of the measurement window: the real start may be earlier" if enter
                         else "trace visible up to the edge of the measurement window: the real end may be later")
        if polluted:
            conf -= 0.2
            notes.append("area already busy before the appearance (another element of the same color): measurements less reliable" if enter
                         else "area still busy after the disappearance (another element of the same color): measurements less reliable")
        if never:
            conf -= 0.2
            notes.append("the text does not settle within the window (continuous movement or change)")
        if (ie - ia) > 6:
            conf -= 0.1
            notes.append(f"readable by the OCR only {ie - ia} frames after the first trace" if enter
                         else f"still visible {ie - ia} frames after the last OCR reading")
        if typ == "cut" and duration <= 1:
            conf += 0.05
        if life < 6:
            conf -= 0.15

    # context: hard cut or global transition at the same moment (data/shots.json if it exists)
    f_a, f_s = seq[ia], seq[is_]
    lo, hi = min(f_a, f_s), max(f_a, f_s)
    if shots:
        for c in shots.get("cuts") or []:
            cf = c.get("frame")
            if cf is None:
                continue
            if (enter and abs(cf - f_a) <= 1) or (not enter and abs(cf - 1 - f_a) <= 1):
                res["shot_cut"] = int(cf)
                notes.append(f"coincides with the shot cut at frame {cf}")
                if typ == "cut":
                    conf = max(conf, 0.92)
        for tr in shots.get("transitions") or []:
            a_, b_ = tr.get("start_frame"), tr.get("end_frame")
            if a_ is None or b_ is None:
                continue
            if a_ - 1 <= hi and lo <= b_ + 1:
                res["global_transition"] = [int(a_), int(b_)]
                notes.append(f"during a global transition (frames {a_}-{b_}" + (", whip pan" if tr.get("motion_blur") else "")
                             + "): the whole frame is moving, not this text alone")
                break
    # same movement / same change of size as the neighboring texts already held → camera movement
    if others and ("slide" in comps or "scale" in comps) and pos[ia] is not None and pos[is_] is not None:
        vecs, zooms = [], []
        for o in others:
            ra, rb = o["rows"].get(lo), o["rows"].get(hi)
            if o is track or not ra or not rb or ra["cx"] is None or rb["cx"] is None:
                continue
            if not (o["F0"] <= lo + 1 and hi - 1 <= o["F1"]):
                continue
            vecs.append((rb["cx"] - ra["cx"], rb["cy"] - ra["cy"]))
            if ra.get("box") and rb.get("box") and ra["box"][3] > 0 and not (o["info"]["reveal_in"] or o["info"]["reveal_out"]):
                zooms.append(math.sqrt((rb["box"][2] * rb["box"][3]) / max(1.0, ra["box"][2] * ra["box"][3])))
        raw = (pos[is_][0] - pos[ia][0], pos[is_][1] - pos[ia][1]) if enter else (pos[ia][0] - pos[is_][0], pos[ia][1] - pos[is_][1])
        if zooms and "scale" in comps and scale_rel[ia]:
            mine = (1.0 / scale_rel[ia]) if enter else scale_rel[ia]
            if abs(math.log(mine / _med(zooms))) < 0.4 * abs(math.log(mine)):
                comps["scale"]["cause"] = "camera"
                notes.append(f"same change of size as {len(zooms)} other text(s) present: camera zoom (or zoom of the whole group)")
                if "slide" in comps:
                    W_, H_ = track.get("frame_size", (0, 0))
                    radial = math.hypot(pos[is_][0] - W_ / 2.0, pos[is_][1] - H_ / 2.0) * abs(1.0 - scale_rel[ia])
                    if comps["slide"]["distance_px"] <= 1.6 * radial + 0.5 * cap:
                        comps["slide"]["cause"] = "zoom"
        if vecs and "slide" in comps and "cause" not in comps["slide"]:
            ox, oy = _med([q[0] for q in vecs]), _med([q[1] for q in vecs])
            if math.hypot(raw[0] - ox, raw[1] - oy) < 0.35 * max(1.0, math.hypot(*raw)):
                comps["slide"]["cause"] = "camera"
                notes.append(f"same movement as {len(vecs)} other text(s) present: it is the camera (or the whole group) that moves")
        if comps.get("slide", {}).get("cause") == "zoom":
            # radial movement due to the zoom: it is not a slide of the text itself
            sl = comps.pop("slide")
            comps["scale"]["radial_shift_px"] = [sl["dx"], sl["dy"]]
            present = [k for k in order if k in comps]
            typ = names[present[0]] if present else "cut"
            also = [names[k] for k in present[1:]]

    conf = max(0.15, min(0.95, conf))
    res.update({"type": typ, "also": also, "duration_frames": int(duration), "duration_s": round(duration / fps, 4),
                "confidence": round(conf, 2)})
    if enter:
        res.update({"start_frame": int(f_a), "settled_frame": int(f_s), "first_read_frame": int(F0)})
    else:
        res.update({"start_frame": int(f_s), "end_frame": int(f_a), "last_read_frame": int(F1)})
    res["components"] = comps
    if notes:
        res["notes"] = notes

    # 6) supporting measurements, in real-time order
    lo_i, hi_i = max(0, ia - 2), min(n - 1, is_ + 2)
    idx = list(range(lo_i, hi_i + 1))
    if not enter:
        idx = idx[::-1]
    ref_pos = pos[is_]
    res["measures"] = {
        "frames": [int(seq[i]) for i in idx],
        "opacity": [round(min(p[i], 2.0), 3) for i in idx],
        "ink": [round(min(m[i], 3.0), 3) for i in idx],
        "sharpness": [round(min(s[i], 2.0), 3) for i in idx],
        "dx": [round(pos[i][0] - ref_pos[0], 1) if pos[i] is not None and ref_pos is not None else None for i in idx],
        "dy": [round(pos[i][1] - ref_pos[1], 1) if pos[i] is not None and ref_pos is not None else None for i in idx],
        "scale": [round(scale_rel[i], 3) if scale_rel[i] else None for i in idx],
        "chars": [R[i].get("n") for i in idx],
        "legend": "opacity/ink/sharpness/scale equal 1 in the held state; dx, dy in px relative to the held position",
    }
    # easing curve of the dominant component
    try:
        from .easing import fit_easing

        vals, on = None, None
        if "slide" in comps and duration >= 3:
            ux, uy = pos[is_][0] - pos[ia][0], pos[is_][1] - pos[ia][1]
            un = math.hypot(ux, uy) or 1.0
            vals = [((pos[i][0] - pos[ia][0]) * ux + (pos[i][1] - pos[ia][1]) * uy) / un if pos[i] is not None else float("nan") for i in seg]
            on = "position"
        elif "scale" in comps and duration >= 3:
            vals, on = [math.log(siz[i]) if siz[i] else float("nan") for i in seg], "scale"
        elif "fade" in comps and duration >= 3:
            vals, on = [p[i] for i in seg], "opacity"
        elif "blur" in comps and duration >= 3:
            vals, on = [s[i] for i in seg], "sharpness"
        if vals is not None:
            if not enter:
                vals = vals[::-1]
            fit = fit_easing(vals, duration_s=duration / fps)
            if fit.get("ok"):
                res["easing"] = {"on": on, "family": fit["family"], "best": fit["best"], "bezier": fit["bezier"], "rmse": fit.get("bezier_rmse")}
    except Exception:
        pass
    return res


def describe_edge(e: dict) -> str:
    """One-line summary for the table: "slide-up + blur-in · 5 fr"."""
    if not e or not e.get("type"):
        return "?"
    s = e["type"]
    if e.get("also"):
        s += " + " + " + ".join(e["also"])
    if e.get("duration_frames") is not None and e["type"] not in ("already present", "still present", "unknown"):
        s += f" · {e['duration_frames']} fr"
    return s


# --------------------------------------------------------------------------
# Frame strips
# --------------------------------------------------------------------------


def strip_frames(first: int, last: int, limit: int = 14, keep=()) -> list[int]:
    """Consecutive frames from `first` to `last`; subsampled beyond `limit` while keeping `keep`."""
    frames = list(range(first, last + 1))
    if len(frames) <= limit:
        return frames
    step = (len(frames) - 1) / float(limit - 1)
    picked = sorted({frames[int(round(i * step))] for i in range(limit)} | {f for f in keep if first <= f <= last})
    return picked
