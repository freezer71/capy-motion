"""Measurements on a text crop: ink and background, colors, cap height, x-height,
stroke thickness, slant, letter-spacing.

Principle: the box is never averaged. The ink pixels are first separated from the background pixels
(the border of the box gives the background, the pixels farthest from the background give the ink), then
all measurements are made on the "ink map" (0 = background, 1 = full ink).

Used by `capy text` (colors, sizes, weight of each track) and by `capy font` (typographic
measurements independent of any font).
"""
from __future__ import annotations

import math

FLAT_CAPS = "BDEFHIKLMNPRTUVWXYZ"
ROUND_CAPS = "CGOQS"
DIGITS = "0123456789"
X_LETTERS = "acemnorsuvwxz"
ASCENDERS = "bdfhkl"
DESCENDERS = "gjpqy"
# what goes below the baseline or floats above it: excluded from the baseline computation
NON_BASELINE = set(DESCENDERS + ",;()[]{}|/\\@_$'\"`^~*-+=<>·•—–°Q")


# --------------------------------------------------------------------------
# Crop
# --------------------------------------------------------------------------


def clip_box(box, W: int, H: int, pad_x: float = 0.0, pad_y: float = 0.0) -> tuple[int, int, int, int]:
    """Box (x, y, w, h) → integer (x0, y0, x1, y1), widened then clamped to the image."""
    x, y, w, h = box
    x0 = int(math.floor(x - pad_x))
    y0 = int(math.floor(y - pad_y))
    x1 = int(math.ceil(x + w + pad_x))
    y1 = int(math.ceil(y + h + pad_y))
    x0, y0 = max(0, min(x0, W - 1)), max(0, min(y0, H - 1))
    x1, y1 = max(x0 + 1, min(x1, W)), max(y0 + 1, min(y1, H))
    return x0, y0, x1, y1


def crop_box(img, box, pad_x: float = 0.0, pad_y: float = 0.0):
    H, W = img.shape[:2]
    x0, y0, x1, y1 = clip_box(box, W, H, pad_x, pad_y)
    return img[y0:y1, x0:x1], (x0, y0)


# --------------------------------------------------------------------------
# Ink / background
# --------------------------------------------------------------------------


def _ring(rgb, frac: float = 0.07, valid=None):
    """Pixels of the border of a crop (band of `frac` × height). `valid`: mask of the pixels to keep."""
    import numpy as np

    h, w = rgb.shape[:2]
    b = max(1, int(round(frac * h)))
    sel = np.zeros((h, w), dtype=bool)
    sel[:b] = True
    sel[-b:] = True
    if w > 4 * b:
        sel[:, :b] = True
        sel[:, -b:] = True
    if valid is not None:
        kept = sel & valid
        # border almost entirely discarded: an approximate background is better than three pixels
        if kept.sum() >= max(8, 0.2 * sel.sum()):
            sel = kept
    return rgb[sel]


def ink_model(crop_bgr, bg_hint=None, exclude=None) -> dict | None:
    """Separates ink and background in a text crop.

    Returns `{"ink": [r, g, b], "bg": [r, g, b], "dist": ink-background gap, "polarity"}` or None if the
    crop is uniform. The background comes from the border of the box (OCR boxes overflow the
    text), the ink from the pixels farthest from the background: edge pixels, a mix of both through
    anti-aliasing, blur or glow, therefore do not pull the color toward the background.

    `exclude`: boolean mask (same size as the crop) of the pixels not to look at, neither for the
    background nor for the ink (see `foreign_ink`).
    """
    import numpy as np

    if crop_bgr is None or crop_bgr.ndim != 3:
        return None
    h, w = crop_bgr.shape[:2]
    if h < 3 or w < 3:
        return None
    rgb = crop_bgr[:, :, ::-1].astype(np.float32)
    valid = None
    if exclude is not None and exclude.shape == rgb.shape[:2] and exclude.any() and not exclude.all():
        valid = ~exclude
    flat = rgb.reshape(-1, 3) if valid is None else rgb[valid]
    if len(flat) > 80000:
        flat = flat[:: int(math.ceil(len(flat) / 80000))]
    bg0 = np.asarray(bg_hint, dtype=np.float32) if bg_hint is not None else np.median(_ring(rgb, valid=valid), axis=0)
    d = np.linalg.norm(flat - bg0, axis=1)
    dmax = float(np.percentile(d, 99.5))
    if dmax < 22.0:
        return None
    # ink candidates: clearly farther from the background than the noise
    cand = flat[d > max(0.45 * dmax, 14.0)]
    if len(cand) < 6:
        return None
    u = cand.mean(axis=0) - bg0
    nu = float(np.linalg.norm(u))
    if nu < 1e-3:
        return None
    u /= nu
    proj = (cand - bg0) @ u
    core = cand[proj >= np.percentile(proj, 70)]
    ink = np.median(core, axis=0)
    # discards foreign colors (another element in the box), then recomputes
    near = core[np.linalg.norm(core - ink, axis=1) < 48.0]
    if len(near) >= 4:
        ink = np.median(near, axis=0)
    v = ink - bg0
    n2 = float(v @ v)
    if n2 < 22.0 ** 2:
        return None
    a = ((flat - bg0) @ v) / n2
    low = flat[a < 0.12]
    bg = np.median(low, axis=0) if len(low) >= max(8, 0.04 * len(flat)) else bg0
    lum = lambda c: 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]  # noqa: E731
    return {"ink": [float(x) for x in ink], "bg": [float(x) for x in bg], "dist": float(np.linalg.norm(ink - bg)),
            "polarity": "light on dark" if lum(ink) > lum(bg) else "dark on light"}


def alpha_map(crop_bgr, ink, bg, local_bg: int = 0, tol: float = 0.42):
    """Ink map: 0 = background color, 1 = ink color (projection on the background → ink axis).

    Pixels far from this axis (another color: a neighboring text of another tint, an image) are 0.
    `local_bg` > 0 also removes the slow background (reflections, gradients) by a morphological opening of
    that diameter: only finer structures remain, hence the letters.
    """
    import cv2
    import numpy as np

    rgb = crop_bgr[:, :, ::-1].astype(np.float32)
    ink = np.asarray(ink, dtype=np.float32)
    bg = np.asarray(bg, dtype=np.float32)
    v = ink - bg
    n2 = float(v @ v) or 1.0
    diff = rgb - bg
    a = (diff @ v) / n2
    resid = np.linalg.norm(diff - a[..., None] * v, axis=2)
    a = np.clip(a, 0.0, 1.2)
    # off the background → ink axis: tolerated gap proportional to the pixel's amplitude (angle criterion), so
    # that another tint, even a dark one (halo of a neighboring text), does not count as ink
    a[resid > np.maximum(16.0, tol * np.linalg.norm(diff, axis=2))] = 0.0
    if local_bg and local_bg >= 3 and min(a.shape) > 3:
        k = int(local_bg) | 1
        small = a
        # opening on a reduced version: same result at the scale of the reflection, much faster
        f = max(1, k // 15)
        if f > 1:
            small = cv2.resize(a, (max(2, a.shape[1] // f), max(2, a.shape[0] // f)), interpolation=cv2.INTER_AREA)
        kk = max(3, (k // f) | 1)
        opened = cv2.morphologyEx(small, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kk, kk)))
        if f > 1:
            opened = cv2.resize(opened, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_LINEAR)
        a = np.clip(a - opened, 0.0, 1.2)
    return a.astype(np.float32)


def foreign_ink(alpha, core, grow: float = 1.5, inside: float = 0.5):
    """The "foreign" ink of an ink map wider than the read line: boolean mask, or None if there is none.

    `core` = (x0, y0, x1, y1) is the box of the line read by the OCR, in the map's coordinates. A
    letter fits in that box. A connected ink component that touches the edge of the map (so it
    continues beyond it) and more than half of which is outside the read box comes from elsewhere: the dark
    background around a light card when the text is dark, a neighboring line of the same color, the
    edge of a button. Counting it would inflate the ink box and skew color, size and position.

    A component that touches the edge but mostly fits in the read box is kept: it is the text
    itself (cut by the edge of the image, widened by a blur or a glow). The mask is widened by `grow`
    pixels to take along the anti-aliasing fringe of what is removed.
    """
    import cv2
    import numpy as np

    if alpha is None or alpha.ndim != 2 or min(alpha.shape) < 4:
        return None
    h, w = alpha.shape
    peak = float(np.percentile(alpha, 99.7))
    if peak < 0.15:
        return None
    mask = (alpha >= max(0.5 * peak, 0.15)).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n <= 1:
        return None
    x, y, bw, bh, area = (stats[:, i] for i in range(5))
    touch = (x <= 0) | (y <= 0) | (x + bw >= w) | (y + bh >= h)
    touch[0] = False  # label 0 is the background
    if not touch.any():
        return None
    cx0, cy0 = max(0, int(math.floor(core[0]))), max(0, int(math.floor(core[1])))
    cx1, cy1 = min(w, int(math.ceil(core[2]))), min(h, int(math.ceil(core[3])))
    in_core = np.zeros(n, dtype=np.int64)
    if cx1 > cx0 and cy1 > cy0:
        in_core = np.bincount(labels[cy0:cy1, cx0:cx1].ravel(), minlength=n)
    bad = touch & (in_core < inside * area)
    if not bad.any():
        return None
    out = bad[labels].astype(np.uint8)
    r = int(math.ceil(grow))
    if r >= 1:
        out = cv2.dilate(out, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    return out > 0


def quick_colors(crop_bgr) -> tuple[list[float], list[float]] | None:
    """Ink and background color of a small crop (one word), fast version for the OCR pass."""
    m = ink_model(crop_bgr)
    if not m:
        return None
    return m["ink"], m["bg"]


def contrast_ratio(c1, c2) -> float:
    """WCAG contrast ratio between two sRGB 0-255 colors."""
    def lum(c):
        out = []
        for v in c[:3]:
            v = max(0.0, min(255.0, float(v))) / 255.0
            out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]

    a, b = lum(c1), lum(c2)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def color_delta(c1, c2) -> dict:
    """Gap between two sRGB colors in OKLab: total, lightness only, chroma (hue + saturation)."""
    import numpy as np

    from .common import srgb_to_oklab

    l1 = srgb_to_oklab(np.asarray(c1, dtype=np.float64)[:3])
    l2 = srgb_to_oklab(np.asarray(c2, dtype=np.float64)[:3])
    dl = float(l1[0] - l2[0])
    dab = float(math.hypot(l1[1] - l2[1], l1[2] - l2[2]))
    return {"de": math.hypot(dl, dab), "dl": dl, "dab": dab, "c1": float(math.hypot(l1[1], l1[2])), "c2": float(math.hypot(l2[1], l2[2]))}


def different_hue(c1, c2) -> bool:
    """True if two inks differ in hue or saturation (not only in lightness).

    Used to split a two-color line (green "100%" + white "CASHBACK") without splitting a word that is
    simply fading in (same hue, darker).
    """
    d = color_delta(c1, c2)
    hi, lo = max(d["c1"], d["c2"]), min(d["c1"], d["c2"])
    if hi < 0.05:
        return False  # two grays
    if lo < 0.035 and hi > 0.09:
        return True  # a gray and a clear color
    return d["dab"] > 0.11 and d["dab"] > 0.6 * hi


# --------------------------------------------------------------------------
# Glyph geometry
# --------------------------------------------------------------------------


def _components(mask):
    """Connected components of a mask, stacked pieces merged (dots of i, colons, %).

    Returns a list of boxes [x0, y0, x1, y1, area] sorted from left to right.
    """
    import cv2
    import numpy as np

    n, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    total = float(mask.sum())
    boxes = []
    for i in range(1, n):
        x, y, w, h, area = [int(v) for v in stats[i]]
        if area < max(4.0, 0.0012 * total):
            continue
        boxes.append([x, y, x + w, y + h, area])
    boxes.sort(key=lambda b: b[0])
    merged = True
    while merged:
        merged = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                ov = min(a[2], b[2]) - max(a[0], b[0])
                if ov > 0.55 * min(a[2] - a[0], b[2] - b[0]):
                    boxes[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]), a[4] + b[4]]
                    del boxes[j]
                    merged = True
                    break
            if merged:
                break
        boxes.sort(key=lambda b: b[0])
    return boxes


def _run_mode(mask, axis: int, max_len: float) -> float | None:
    """Most frequent ink run length along an axis (0 = rows → vertical stems)."""
    import numpy as np

    m = mask if axis == 0 else mask.T
    pad = np.zeros((m.shape[0], 1), dtype=bool)
    mm = np.concatenate([pad, m, pad], axis=1).astype(np.int8)
    d = np.diff(mm, axis=1)
    rows_s, cols_s = np.nonzero(d == 1)
    rows_e, cols_e = np.nonzero(d == -1)
    if len(cols_s) == 0 or len(cols_s) != len(cols_e):
        return None
    lens = (cols_e - cols_s).astype(np.float64)
    lens = lens[(lens >= 1) & (lens <= max_len)]
    if len(lens) < 6:
        return None
    hist = np.bincount(lens.astype(int))
    if len(hist) >= 3:  # light smoothing so as not to depend on one pixel
        hist = np.convolve(hist, [0.25, 0.5, 0.25], mode="same")
    mode = int(np.argmax(hist))
    sel = lens[np.abs(lens - mode) <= max(1.0, 0.18 * mode)]
    return float(sel.mean()) if len(sel) else float(mode)


def line_metrics(alpha, text: str | None = None) -> dict | None:
    """Metrics of a line from its ink map (sufficient resolution: cap height ≥ ~40 px).

    All values are in pixels of the given map. Main keys: `ink_box`, `baseline`,
    `cap_h` (+ `cap_basis`), `x_h`, `asc_h`, `desc`, `stem_v`, `stem_h`, `stroke`, `glyphs` (boxes per
    character when the segmentation is right), `gap` (median space between letters), `char_w`.
    """
    import cv2
    import numpy as np

    if alpha is None or alpha.size == 0:
        return None
    peak = float(np.percentile(alpha, 99.7))
    if peak < 0.2:
        return None
    a = np.clip(alpha / peak, 0.0, 1.0)
    mask = a > 0.5
    if mask.sum() < 12:
        return None
    comps = _components(mask)
    if not comps:
        return None
    rows = mask.sum(axis=1).astype(np.float64)
    cols = mask.sum(axis=0).astype(np.float64)
    ys = np.nonzero(rows >= max(1.0, 0.10 * rows.max()))[0]
    xs = np.nonzero(cols > 0)[0]
    top, bottom = int(ys[0]), int(ys[-1]) + 1
    out: dict = {"ink_box": [int(xs[0]), top, int(xs[-1]) + 1, bottom], "n_components": len(comps)}

    chars = [c for c in (text or "") if not c.isspace()]
    mapped = bool(chars) and len(chars) == len(comps)
    baseline = cap_top = x_top = asc_top = desc_bot = None
    basis = None
    if mapped:
        glyphs = [{"ch": c, "box": b[:4]} for c, b in zip(chars, comps)]
        out["glyphs"] = glyphs

        def med(sel, idx):
            vals = [g["box"][idx] for g in glyphs if g["ch"] in sel]
            return float(np.median(vals)) if vals else None

        base_vals = [g["box"][3] for g in glyphs if g["ch"].isalnum() and g["ch"] not in NON_BASELINE]
        if base_vals:
            baseline = float(np.median(base_vals))
            cap_top = med(FLAT_CAPS, 1)
            basis = "capitals"
            if cap_top is None:
                cap_top = med(ROUND_CAPS, 1)
            if cap_top is None:
                cap_top, basis = med(DIGITS, 1), "digits"
            x_top = med(X_LETTERS, 1)
            asc_top = med(ASCENDERS, 1)
            desc_bot = med(DESCENDERS, 3)
        else:
            mapped = False
    if not mapped or baseline is None:
        # fallback through the row profile: dense band = body of the letters
        dense = rows >= 0.5 * np.percentile(rows[top:bottom], 80)
        best, cur = (top, bottom), None
        runs = []
        for y in range(top, bottom + 1):
            on = y < bottom and bool(dense[y])
            if on and cur is None:
                cur = y
            elif not on and cur is not None:
                runs.append((cur, y))
                cur = None
        if runs:
            best = max(runs, key=lambda r: r[1] - r[0])
        has_lower = any(c.islower() for c in chars)
        has_tall = any(c.isupper() or c.isdigit() or c in ASCENDERS for c in chars) or not chars
        baseline = float(best[1])
        if has_lower and has_tall and (best[0] - top) > 0.12 * (best[1] - top):
            x_top = float(best[0])
            cap_top, basis = float(top), "top of the ink (capitals or ascenders)"
        elif has_lower and not has_tall:
            x_top = float(best[0])
        else:
            cap_top, basis = float(top), "top of the ink"
            baseline = float(best[1]) if (bottom - best[1]) > 0.06 * (bottom - top) else float(bottom)
        if bottom - baseline > 0.06 * (bottom - top):
            desc_bot = float(bottom)

    out["baseline"] = baseline
    out["mapped"] = bool(mapped)
    cap_h = (baseline - cap_top) if cap_top is not None else None
    x_h = (baseline - x_top) if x_top is not None else None
    asc_h = (baseline - asc_top) if asc_top is not None else None
    if cap_h is None and asc_h is not None:
        cap_h, basis = 0.96 * asc_h, "ascenders × 0.96 (estimate)"
    if cap_h is None and x_h is not None:
        cap_h, basis = x_h / 0.72, "x-height ÷ 0.72 (estimate)"
    if cap_h is None or cap_h < 3:
        cap_h, basis = float(bottom - top), "ink height"
    out.update({"cap_h": cap_h, "cap_basis": basis, "cap_top": baseline - cap_h, "x_h": x_h, "asc_h": asc_h,
                "desc": (desc_bot - baseline) if desc_bot is not None else None})

    # stroke thickness: vertical stems (horizontal runs) and bars (vertical runs)
    body = mask[max(0, int(baseline - cap_h)):int(math.ceil(baseline))]
    stem_v = _run_mode(body, 0, 0.6 * cap_h) if body.size else None
    stem_h = _run_mode(body, 1, 0.42 * cap_h) if body.size else None
    dt = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5)
    ridge = (dt >= cv2.dilate(dt, np.ones((3, 3), np.uint8)) - 1e-6) & (dt >= 0.75)
    stroke_dt = float(2.0 * np.median(dt[ridge]) - 0.5) if ridge.any() else None
    out.update({"stem_v": stem_v, "stem_h": stem_h, "stroke_dt": stroke_dt,
                "stroke": stem_v if stem_v else stroke_dt,
                "ink_ratio": float(mask[max(0, int(baseline - cap_h)):int(math.ceil(baseline)), xs[0]:xs[-1] + 1].mean())})

    # character width and spaces between letters (only when the segmentation is right)
    if mapped and out.get("glyphs"):
        gl = out["glyphs"]
        widths = [g["box"][2] - g["box"][0] for g in gl if g["ch"].isalnum()]
        gaps, word_gaps = [], []
        idx = 0
        src = text or ""
        prev = None
        for c in src:
            if c.isspace():
                if prev is not None:
                    prev = ("space", prev[1])
                continue
            g = gl[idx]
            idx += 1
            if prev is not None:
                gap = g["box"][0] - prev[1]["box"][2]
                (word_gaps if prev[0] == "space" else gaps).append(gap)
            prev = ("char", g)
        out["char_w"] = float(np.median(widths)) if widths else None
        out["gap"] = float(np.median(gaps)) if gaps else None
        out["word_gap"] = float(np.median(word_gaps)) if word_gaps else None
    return out


def slant_deg(alpha) -> float | None:
    """Slant of the stems in degrees (0 = upright, ~8 to 14 = italic): the shear that makes the columns sharpest."""
    import cv2
    import numpy as np

    peak = float(np.percentile(alpha, 99.7))
    if peak < 0.2:
        return None
    a = np.clip(alpha / peak, 0, 1).astype(np.float32)
    h, w = a.shape
    if h < 12 or w < 12:
        return None
    best, scores = None, []
    angles = np.arange(-12.0, 26.0, 1.0)
    for ang in angles:
        t = math.tan(math.radians(ang))
        # shears to the left going up: straightens an italic leaning right
        M = np.float32([[1, t, -t * h / 2.0], [0, 1, 0]])
        sh = cv2.warpAffine(a, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
        prof = sh.sum(axis=0)
        scores.append(float(np.sum(np.diff(prof) ** 2)))
    i = int(np.argmax(scores))
    best = float(angles[i])
    if 0 < i < len(scores) - 1:
        y0, y1, y2 = scores[i - 1], scores[i], scores[i + 1]
        den = y0 - 2 * y1 + y2
        if abs(den) > 1e-9:
            best += float(0.5 * (y0 - y2) / den)
    return best


def sharpness(alpha) -> float:
    """Sharpness of an ink map: edge energy relative to the amount of ink (unitless)."""
    import numpy as np

    if alpha.size == 0:
        return 0.0
    gy, gx = np.gradient(alpha.astype(np.float32))
    mass = float(alpha.sum())
    if mass < 1e-3:
        return 0.0
    return float(np.sqrt(gx * gx + gy * gy).sum() / mass)


# --------------------------------------------------------------------------
# Full measurement of a line in an image
# --------------------------------------------------------------------------

# Weight classes from the stem thickness relative to the cap height.
# Calibrated on 2026-12-06 on six variable fonts (Inter, Roboto, Montserrat, Work Sans, Archivo, Public Sans)
# rendered from 100 to 900 then measured by `line_metrics`: medians 0.034 · 0.059 · 0.085 · 0.123 · 0.151 · 0.183 ·
# 0.205 · 0.237 · 0.279; the thresholds are the midpoints. From one family to another the gap reaches ±1 class.
WEIGHT_STEPS = [(0.046, "thin", 100), (0.072, "extralight", 200), (0.104, "light", 300), (0.137, "regular", 400),
                (0.167, "medium", 500), (0.194, "semibold", 600), (0.221, "bold", 700), (0.258, "extrabold", 800),
                (9.0, "black", 900)]


def weight_class(stroke_ratio: float | None) -> tuple[str, int] | tuple[None, None]:
    if stroke_ratio is None or stroke_ratio <= 0:
        return None, None
    for lim, name, num in WEIGHT_STEPS:
        if stroke_ratio < lim:
            return name, num
    return "black", 900


def case_of(text: str) -> str:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return "digits/symbols"
    if all(c.isupper() for c in letters):
        return "uppercase"
    if all(c.islower() for c in letters):
        return "lowercase"
    words = [w for w in text.split() if any(c.isalpha() for c in w)]
    firsts = [next(c for c in w if c.isalpha()) for w in words]
    rest_lower = all(c.islower() for w in words for c in [x for x in w if x.isalpha()][1:])
    if rest_lower and all(c.isupper() for c in firsts) and len(words) > 1:
        return "title (Capital On Each Word)"
    if rest_lower and firsts and firsts[0].isupper():
        return "sentence (initial capital)"
    return "mixed"


def upscale_for_metrics(crop_bgr, target_h: int = 150, max_scale: float = 8.0):
    """Enlarges a crop to measure at sub-pixel level (bicubic). Returns (image, factor)."""
    import cv2

    h, w = crop_bgr.shape[:2]
    k = min(max_scale, max(1.0, target_h / float(max(h, 1))))
    if k * w > 6000:
        k = max(1.0, 6000.0 / w)
    if k <= 1.01:
        return crop_bgr, 1.0
    return cv2.resize(crop_bgr, (int(round(w * k)), int(round(h * k))), interpolation=cv2.INTER_CUBIC), float(k)


# Margin, in read-box heights, of the area where foreign ink is looked for: the same for the measurement of a
# line (`measure_line`) and for the frame-by-frame measurements (`text_anim.roi_for`), so that they discard the
# same elements. The wider the area, the better one sees that an element comes from elsewhere.
CONTEXT_PAD = 0.3


def _foreign_in_context(img, box, ink, bg, tight):
    """Ink foreign to the line read in `box`, looked for in a wider context than the measurement crop.

    `tight` = (x0, y0, x1, y1), the measurement crop in the image. Returns a boolean mask the size of that
    crop (original resolution), or None.
    """
    H, W = img.shape[:2]
    cx0, cy0, cx1, cy1 = clip_box(box, W, H, pad_x=CONTEXT_PAD * box[3], pad_y=CONTEXT_PAD * box[3])
    cx0, cy0, cx1, cy1 = min(cx0, tight[0]), min(cy0, tight[1]), max(cx1, tight[2]), max(cy1, tight[3])
    a = alpha_map(img[cy0:cy1, cx0:cx1], ink, bg)
    foreign = foreign_ink(a, (box[0] - cx0, box[1] - cy0, box[0] + box[2] - cx0, box[1] + box[3] - cy0))
    if foreign is None:
        return None
    sub = foreign[tight[1] - cy0:tight[3] - cy0, tight[0] - cx0:tight[2] - cx0]
    return sub if sub.any() else None


def measure_line(img, box, text: str | None = None, pad: float = 0.12) -> dict | None:
    """Colors + metrics of a text line located in `box` = (x, y, w, h) of the BGR image.

    The returned lengths are in pixels of the original image; `ink_box` and `baseline` are in
    coordinates of the full image. `foreign` = share of the crop discarded as ink foreign to the line
    (border of a card, neighboring line: see `foreign_ink`), 0 when there is none.
    """
    import cv2
    import numpy as np

    h_box = box[3]
    crop, (ox, oy) = crop_box(img, box, pad_x=pad * h_box, pad_y=pad * h_box)
    model = ink_model(crop)
    if not model:
        return None
    big, k = upscale_for_metrics(crop)
    alpha = alpha_map(big, model["ink"], model["bg"])
    # the OCR box often overflows the text, sometimes beyond its support: what has the color of
    # the ink without belonging to the read line is removed before any measurement, and the colors are measured again without
    # it (on a fading text, it was that, and not the text, that passed for the ink)
    tight = (ox, oy, ox + crop.shape[1], oy + crop.shape[0])
    foreign = _foreign_in_context(img, box, model["ink"], model["bg"], tight)
    if foreign is not None:
        again = ink_model(crop, exclude=foreign)
        if again:
            model = again
            alpha = alpha_map(big, model["ink"], model["bg"])
            more = _foreign_in_context(img, box, model["ink"], model["bg"], tight)
            if more is not None:
                foreign = foreign | more
        alpha[cv2.resize(foreign.astype(np.float32), (big.shape[1], big.shape[0]), interpolation=cv2.INTER_LINEAR) > 0.0] = 0.0
    met = line_metrics(alpha, text)
    if not met:
        return None
    res = {"ink": model["ink"], "bg": model["bg"], "polarity": model["polarity"], "color_dist": model["dist"],
           "contrast_ratio": contrast_ratio(model["ink"], model["bg"]), "scale_used": k, "mapped": met["mapped"],
           "foreign": float(foreign.mean()) if foreign is not None else 0.0}
    ib = met["ink_box"]
    res["ink_box"] = [ox + ib[0] / k, oy + ib[1] / k, (ib[2] - ib[0]) / k, (ib[3] - ib[1]) / k]
    res["baseline"] = oy + met["baseline"] / k
    res["cap_top"] = oy + met["cap_top"] / k
    for key in ("cap_h", "x_h", "asc_h", "desc", "stem_v", "stem_h", "stroke", "stroke_dt", "char_w", "gap", "word_gap"):
        v = met.get(key)
        res[key] = (v / k) if v is not None else None
    res["cap_basis"] = met.get("cap_basis")
    cap = res["cap_h"] or 0.0
    res["stroke_ratio"] = (res["stroke"] / cap) if cap and res.get("stroke") else None
    res["x_ratio"] = (res["x_h"] / cap) if cap and res.get("x_h") and "estimate" not in str(res["cap_basis"]) else None
    res["contrast_strokes"] = (res["stem_v"] / res["stem_h"]) if res.get("stem_v") and res.get("stem_h") else None
    res["gap_ratio"] = (res["gap"] / cap) if cap and res.get("gap") is not None else None
    res["sharpness"] = sharpness(alpha) * k  # brought back to the original scale (per source pixel)
    res["slant_deg"] = slant_deg(alpha)
    res["alpha"] = alpha
    res["alpha_scale"] = k
    res["alpha_origin"] = (ox, oy)
    return res
