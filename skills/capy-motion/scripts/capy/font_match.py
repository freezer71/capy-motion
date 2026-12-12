"""Available fonts (index), rendering of a text in a font, similarity score against a crop.

Comparison method:
1. the crop becomes a silhouette (ink map, all tints together), brought to a fixed ink
   height;
2. each candidate font renders the SAME text at the same ink height; the letter-spacing is adjusted so
   that the total width is the same (a video almost always tightens or loosens its titles);
3. after a small realignment, two measurements: overlap of the silhouettes (soft IoU) and chamfer distance
   between outlines (more sensitive to the shape of the letters than to the weight);
4. variable fonts are explored axis by axis (weight, then width and optical size).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

CACHE_DIR = Path("~/.cache/vre").expanduser()
FONTS_DIR = CACHE_DIR / "fonts"
INDEX_PATH = CACHE_DIR / "font_index.json"
INDEX_VERSION = 3
H0 = 72  # working ink height, in pixels

_NEEDED = "".join(chr(c) for c in range(32, 127)) + "àâçéèêëîïôùûüÀÉÈÊÇ€£°·•–—’“”«»"


# --------------------------------------------------------------------------
# Font index
# --------------------------------------------------------------------------


def font_dirs(extra=()) -> list[Path]:
    dirs = [FONTS_DIR]
    if sys.platform == "darwin":
        dirs += [Path("/System/Library/Fonts"), Path("/System/Library/Fonts/Supplemental"), Path("/Library/Fonts"),
                 Path("~/Library/Fonts").expanduser(), Path("/System/Library/AssetsV2")]
    else:
        dirs += [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path("~/.fonts").expanduser(),
                 Path("~/.local/share/fonts").expanduser()]
    dirs += [Path(d).expanduser() for d in extra]
    return [d for d in dirs if d.is_dir()]


def list_font_files(extra=()) -> list[Path]:
    files = []
    for d in font_dirs(extra):
        if d.name == "AssetsV2":  # downloadable macOS fonts: only the font folders
            roots = [p for p in d.glob("com_apple_MobileAsset_Font*") if p.is_dir()]
        else:
            roots = [d]
        for r in roots:
            for ext in ("ttf", "otf", "ttc", "otc"):
                files += [p for p in r.rglob(f"*.{ext}") if not p.name.startswith("._")]
    seen, out = set(), []
    for p in files:
        key = str(p.resolve())
        if key not in seen:
            seen.add(key)
            out.append(p)
    return sorted(out)


def _describe_face(tt, path: Path, index: int) -> dict | None:
    try:
        cmap = tt.getBestCmap() or {}
    except Exception:
        return None
    if not all(ord(c) in cmap for c in "AEHOaeno"):
        return None  # no basic Latin: a symbol font or a font for another script
    name = tt["name"]
    family = name.getDebugName(16) or name.getDebugName(1) or path.stem
    style = name.getDebugName(17) or name.getDebugName(2) or "Regular"
    weight, width, italic, serif, mono = 400, 5, False, None, False
    if "OS/2" in tt:
        os2 = tt["OS/2"]
        weight = int(getattr(os2, "usWeightClass", 400) or 400)
        width = int(getattr(os2, "usWidthClass", 5) or 5)
        italic = bool(getattr(os2, "fsSelection", 0) & 1)
        pan = getattr(os2, "panose", None)
        fam_class = (getattr(os2, "sFamilyClass", 0) or 0) >> 8
        if pan is not None and getattr(pan, "bFamilyType", 0) == 2 and getattr(pan, "bSerifStyle", 0) >= 2:
            serif = pan.bSerifStyle <= 10
        elif fam_class in (1, 2, 3, 4, 5, 7):
            serif = True
        elif fam_class == 8:
            serif = False
    if "post" in tt:
        mono = bool(getattr(tt["post"], "isFixedPitch", 0))
    if "italic" in style.lower() or "oblique" in style.lower():
        italic = True
    axes = []
    if "fvar" in tt:
        for a in tt["fvar"].axes:
            axes.append([a.axisTag, float(a.minValue), float(a.defaultValue), float(a.maxValue)])
    return {
        "path": str(path), "index": index, "family": str(family), "style": str(style), "weight": weight, "width": width,
        "italic": italic, "serif": serif, "mono": mono, "axes": axes,
        "chars": "".join(c for c in _NEEDED if ord(c) in cmap),
        # font made first for another script (CJK, Indic, Thai, etc.): its Latin letters are an add-on
        "cjk": any(cp in cmap for cp in (0x4E00, 0xAC00, 0x3042, 0x0915, 0x0995, 0x0A15, 0x0A95, 0x0B15, 0x0B95, 0x0C15, 0x0C95,
                                         0x0D15, 0x0D85, 0x0E01, 0x0E81, 0x0F40, 0x1000, 0x10D0, 0x1200, 0x1780, 0x0531)),
    }


def build_index(extra=(), refresh: bool = False, quiet: bool = False) -> list[dict]:
    """List of usable Latin fonts (one entry per face), with an on-disk cache."""
    import json
    import logging

    from fontTools.ttLib import TTCollection, TTFont

    logging.getLogger("fontTools").setLevel(logging.ERROR)  # slightly damaged "post" tables: no consequence here

    from .common import info

    files = list_font_files(extra)
    cache = {}
    if INDEX_PATH.exists() and not refresh:
        try:
            data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
            if data.get("version") == INDEX_VERSION:
                cache = data.get("files", {})
        except Exception:
            cache = {}
    out, fresh, dirty = [], {}, False
    todo = 0
    for p in files:
        try:
            st = p.stat()
        except OSError:
            continue
        key = str(p)
        sig = [int(st.st_mtime), st.st_size]
        ent = cache.get(key)
        if ent and ent.get("sig") == sig:
            fresh[key] = ent
            out += ent["faces"]
            continue
        todo += 1
        if todo == 1 and not quiet:
            info("font index: reading new or modified files…")
        faces = []
        try:
            if p.suffix.lower() in (".ttc", ".otc"):
                n = len(TTCollection(str(p), lazy=True).fonts)
                for i in range(n):
                    tt = TTFont(str(p), fontNumber=i, lazy=True)
                    d = _describe_face(tt, p, i)
                    tt.close()
                    if d:
                        faces.append(d)
            else:
                tt = TTFont(str(p), lazy=True)
                d = _describe_face(tt, p, 0)
                tt.close()
                if d:
                    faces.append(d)
        except Exception:
            faces = []
        fresh[key] = {"sig": sig, "faces": faces}
        out += faces
        dirty = True
    if dirty or len(fresh) != len(cache):
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            INDEX_PATH.write_text(json.dumps({"version": INDEX_VERSION, "files": fresh}, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
    return out


# --------------------------------------------------------------------------
# Silhouette of the crop
# --------------------------------------------------------------------------


def target_from_crop(crop_bgr, text: str) -> dict | None:
    """BGR crop → normalized silhouette (ink height H0) + typographic measurements."""
    import cv2
    import numpy as np

    from .text_measure import alpha_map, ink_model, line_metrics, slant_deg, upscale_for_metrics

    model = ink_model(crop_bgr)
    if not model:
        return None
    big, k = upscale_for_metrics(crop_bgr, target_h=170)
    # all tints together: a green "100%" and a white "CASHBACK" on the same line both count as ink
    rgb = big[:, :, ::-1].astype(np.float32)
    dist = np.linalg.norm(rgb - np.asarray(model["bg"], dtype=np.float32), axis=2) / max(1.0, model["dist"])
    alpha = np.clip(dist, 0.0, 1.2).astype(np.float32)
    kk = int(max(9, 0.9 * big.shape[0])) | 1
    f = max(1, kk // 15)
    small = cv2.resize(alpha, (max(2, alpha.shape[1] // f), max(2, alpha.shape[0] // f)), interpolation=cv2.INTER_AREA)
    opened = cv2.morphologyEx(small, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(3, (kk // f) | 1),) * 2))
    alpha = np.clip(alpha - cv2.resize(opened, (alpha.shape[1], alpha.shape[0])), 0.0, 1.2)
    met = line_metrics(alpha, text)
    if not met:
        return None
    peak = float(np.percentile(alpha, 99.7)) or 1.0
    a = np.clip(alpha / peak, 0, 1)
    x0, y0, x1, y1 = met["ink_box"]
    # full ink height (descenders included): it is what the candidate rendering reproduces
    cols = np.nonzero((a[y0:y1] > 0.5).sum(axis=0) > 0)[0]
    rows_full = np.nonzero((a[:, x0:x1] > 0.5).sum(axis=1) >= max(1, 0.01 * (x1 - x0)))[0]
    if len(rows_full):
        # keeps only the band of rows contiguous with the body of the text
        r0, r1 = y0, y1
        on = set(int(r) for r in rows_full)
        while r0 - 1 in on:
            r0 -= 1
        while r1 in on:
            r1 += 1
        y0, y1 = r0, r1
    if not len(cols) or y1 - y0 < 8:
        return None
    sil = a[y0:y1, cols[0]:cols[-1] + 1]
    scale = H0 / float(sil.shape[0])
    T = cv2.resize(sil, (max(4, int(round(sil.shape[1] * scale))), H0), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    src_ink_h = (y1 - y0) / k  # ink height in the original image, in px
    cap = met["cap_h"] / k if met.get("cap_h") else None
    res = {
        "T": np.clip(T, 0, 1).astype(np.float32), "ink_h_px": src_ink_h, "upscale": H0 / max(1.0, src_ink_h),
        "ink": model["ink"], "bg": model["bg"], "cap_h": cap, "cap_basis": met.get("cap_basis"),
        "x_ratio": (met["x_h"] / met["cap_h"]) if met.get("x_h") and met.get("cap_h") and "estimate" not in str(met.get("cap_basis")) else None,
        "stroke_ratio": (met["stroke"] / met["cap_h"]) if met.get("stroke") and met.get("cap_h") else None,
        "stroke_contrast": (met["stem_v"] / met["stem_h"]) if met.get("stem_v") and met.get("stem_h") else None,
        "gap_ratio": (met["gap"] / met["cap_h"]) if met.get("gap") is not None and met.get("cap_h") else None,
        "slant_deg": slant_deg(a[y0:y1, x0:x1]), "mapped": met.get("mapped", False),
        "width_per_ink_h": T.shape[1] / float(H0),
        "ink_box_src": [cols[0] / k, y0 / k, (cols[-1] + 1) / k, y1 / k],  # ink box in the given crop
    }
    return res


# --------------------------------------------------------------------------
# Rendering of a candidate
# --------------------------------------------------------------------------


def _load(face: dict, size: float, variation: dict | None):
    from PIL import ImageFont

    font = ImageFont.truetype(face["path"], max(4, int(round(size))), index=face["index"], layout_engine=ImageFont.Layout.BASIC)
    if face["axes"]:
        vals = [float((variation or {}).get(tag, df)) for tag, mn, df, mx in face["axes"]]
        try:
            font.set_variation_by_axes(vals)
        except Exception:
            return None
    return font


def render(face: dict, text: str, variation: dict | None, width_px: int | None = None):
    """Renders `text` at ink height H0. If `width_px` is given, the letter-spacing is adjusted to reach it.

    Returns (cropped float32 silhouette, letter-spacing in em, size in px) or None.
    """
    import numpy as np
    from PIL import Image, ImageDraw

    try:
        probe = _load(face, 200, variation)
        if probe is None:
            return None
        l, t, r, b = probe.getbbox(text, anchor="ls")
    except Exception:
        return None
    if b - t < 8 or r - l < 8:
        return None
    size = max(6.0, min(900.0, 200.0 * H0 / float(b - t)))
    font = _load(face, size, variation)
    if font is None:
        return None
    size = float(font.size)
    try:
        adv = [font.getlength(ch) for ch in text]
    except Exception:
        return None
    gaps = max(1, len(text) - 1)

    def draw(track: float):
        total = sum(adv) + track * gaps
        pad = int(size)
        W, Hc = int(total + 2 * pad + abs(track) * 2) + 4, int(3.2 * size) + 4
        if W > 20000 or W < 4:
            return None
        im = Image.new("L", (W, Hc), 0)
        d = ImageDraw.Draw(im)
        x, base = float(pad), int(2.1 * size)
        for ch, a in zip(text, adv):
            if not ch.isspace():
                d.text((int(round(x)), base), ch, fill=255, font=font, anchor="ls")
            x += a + track
        arr = np.asarray(im, dtype=np.float32) / 255.0
        ys = np.nonzero(arr.max(axis=1) > 0.3)[0]
        xs = np.nonzero(arr.max(axis=0) > 0.3)[0]
        if not len(ys) or not len(xs):
            return None
        return arr[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]

    img = draw(0.0)
    if img is None:
        return None
    track = 0.0
    if width_px:
        # exact height first (rounding of the size), then width through the letter-spacing
        k = H0 / float(img.shape[0])
        track = (width_px / k - img.shape[1]) / gaps
        img = draw(track)
        if img is None:
            return None
    return img, track / size, size


def _fit(C, shape):
    """Fits the candidate silhouette to the target's format: same height, centered horizontally."""
    import cv2
    import numpy as np

    h, w = shape
    if C.shape[0] != h:
        C = cv2.resize(C, (max(2, int(round(C.shape[1] * h / C.shape[0]))), h), interpolation=cv2.INTER_AREA)
    out = np.zeros(shape, dtype=np.float32)
    if C.shape[1] >= w:
        x = (C.shape[1] - w) // 2
        out[:] = C[:, x:x + w]
    else:
        x = (w - C.shape[1]) // 2
        out[:, x:x + C.shape[1]] = C
    return out


def _soften(a, sigma: float):
    import cv2
    import numpy as np

    if sigma > 0.3:
        a = cv2.GaussianBlur(a, (0, 0), sigma)
    return np.clip((a - 0.25) / 0.5, 0.0, 1.0)


def compare(T, C, sigma: float) -> dict:
    """Similarity of two silhouettes of the same format: soft IoU and chamfer, after a ±3 px realignment."""
    import cv2
    import numpy as np

    Ts = _soften(T, 0.0)
    Cs = _soften(C, sigma)
    best, shift = -1.0, (0, 0)
    for dy in (-2, -1, 0, 1, 2):
        for dx in (-3, -2, -1, 0, 1, 2, 3):
            S = np.roll(np.roll(Cs, dy, axis=0), dx, axis=1)
            iou = float(np.minimum(Ts, S).sum() / max(1e-6, np.maximum(Ts, S).sum()))
            if iou > best:
                best, shift = iou, (dy, dx)
    S = np.roll(np.roll(Cs, shift[0], axis=0), shift[1], axis=1)
    k3 = np.ones((3, 3), np.uint8)
    mt, mc = (Ts > 0.5).astype(np.uint8), (S > 0.5).astype(np.uint8)
    et, ec = mt - cv2.erode(mt, k3), mc - cv2.erode(mc, k3)
    if et.sum() < 8 or ec.sum() < 8:
        return {"iou": best, "chamfer": 1.0, "score": 100.0 * 0.5 * best}
    dt_t = cv2.distanceTransform(1 - et, cv2.DIST_L2, 3)
    dt_c = cv2.distanceTransform(1 - ec, cv2.DIST_L2, 3)
    cham = 0.5 * (float(dt_t[ec > 0].mean()) + float(dt_c[et > 0].mean())) / float(T.shape[0])
    score = 100.0 * (0.5 * best + 0.5 * max(0.0, 1.0 - cham / 0.05))
    return {"iou": best, "chamfer": cham, "score": score, "overlay": S}


def glyph_layers(face: dict, text: str, variation: dict | None) -> dict | None:
    """Renders each character separately, at ink height H0 for this text.

    Returns `{"size", "glyphs": [(image, x in the line, y)], "adv", "width", "height"}` in coordinates of the
    line's ink box (zero letter-spacing).
    """
    import numpy as np
    from PIL import Image, ImageDraw

    try:
        probe = _load(face, 200, variation)
        if probe is None:
            return None
        l, t, r, b = probe.getbbox(text, anchor="ls")
    except Exception:
        return None
    if b - t < 8 or r - l < 8:
        return None
    font = _load(face, max(6.0, min(900.0, 200.0 * H0 / float(b - t))), variation)
    if font is None:
        return None
    size = float(font.size)
    pad = int(0.6 * size) + 2
    base = int(2.1 * size)
    Hc = int(3.2 * size) + 4
    glyphs, adv, x = [], [], 0.0
    try:
        for ch in text:
            a = float(font.getlength(ch))
            adv.append(a)
            if not ch.isspace():
                im = Image.new("L", (int(a) + 2 * pad + 2, Hc), 0)
                ImageDraw.Draw(im).text((pad, base), ch, fill=255, font=font, anchor="ls")
                arr = np.asarray(im, dtype=np.float32) / 255.0
                ys = np.nonzero(arr.max(axis=1) > 0.02)[0]
                xs = np.nonzero(arr.max(axis=0) > 0.02)[0]
                if len(ys) and len(xs):
                    glyphs.append([arr[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1], x + xs[0] - pad, float(ys[0]), len(adv) - 1])
            x += a
    except Exception:
        return None
    if not glyphs:
        return None
    # origin = top-left corner of the ink (threshold 0.3 as for the target)
    def ink_extent(g):
        ys = np.nonzero(g[0].max(axis=1) > 0.3)[0]
        xs = np.nonzero(g[0].max(axis=0) > 0.3)[0]
        if not len(ys):
            return None
        return g[1] + xs[0], g[2] + ys[0], g[1] + xs[-1] + 1, g[2] + ys[-1] + 1

    ext = [e for e in (ink_extent(g) for g in glyphs) if e]
    if not ext:
        return None
    x0, y0 = min(e[0] for e in ext), min(e[1] for e in ext)
    x1, y1 = max(e[2] for e in ext), max(e[3] for e in ext)
    for g in glyphs:
        g[1] -= x0
        g[2] -= y0
    return {"size": size, "glyphs": glyphs, "adv": adv, "width": x1 - x0, "height": y1 - y0, "n": len(text)}


def compose(layers: dict, shape, tracking_px: float, T=None, elastic: int = 0):
    """Assembles the characters on a background in the target's format, with uniform letter-spacing.

    `elastic` > 0: each character may also slide by ±elastic px toward where it best overlaps
    the target. Without this, the lack of kerning (AV, LY… pairs) gradually shifts a long line and penalizes
    precisely the right font.
    """
    import numpy as np

    H, W = shape
    out = np.zeros(shape, dtype=np.float32)
    for arr, gx, gy, k in layers["glyphs"]:
        x = int(round(gx + tracking_px * k))
        y = int(round(gy))
        h, w = arr.shape
        best_dx = 0
        if elastic and T is not None:
            best = None
            mass = float(arr.sum()) or 1.0
            for dx in range(-elastic, elastic + 1):
                xa, xb = x + dx, x + dx + w
                ca, cb = max(0, xa), min(W, xb)
                ra, rb = max(0, y), min(H, y + h)
                if cb - ca < 2 or rb - ra < 2:
                    continue
                g = arr[ra - y:rb - y, ca - xa:cb - xa]
                win = T[ra:rb, ca:cb]
                val = float(np.minimum(g, win).sum() - 0.6 * np.maximum(g - win, 0).sum()) - 0.012 * abs(dx) * mass
                if best is None or val > best:
                    best, best_dx = val, dx
        x += best_dx
        ca, cb = max(0, x), min(W, x + w)
        ra, rb = max(0, y), min(H, y + h)
        if cb - ca < 1 or rb - ra < 1:
            continue
        np.maximum(out[ra:rb, ca:cb], arr[ra - y:rb - y, ca - x:cb - x], out=out[ra:rb, ca:cb])
    return out


def score_face(face: dict, text: str, target: dict, variation: dict | None) -> dict | None:
    T = target["T"]
    layers = glyph_layers(face, text, variation)
    if layers is None:
        return None
    gaps = max(1, layers["n"] - 1)
    tracking_px = (T.shape[1] - layers["width"]) / gaps
    sigma = 0.45 * target["upscale"] if target["upscale"] > 1.0 else 0.0
    C = compose(layers, T.shape, tracking_px, T=_soften(T, 0.0), elastic=4)
    res = compare(T, C, sigma=sigma)
    res["natural_width"] = layers["width"] / float(T.shape[1])
    res["tracking_em"] = tracking_px / layers["size"]
    # implausible letter-spacing signals a wrong width class: soft penalty
    extra = max(0.0, abs(res["tracking_em"]) - 0.12)
    res["score"] *= 1.0 - min(0.3, 1.5 * extra)
    # with equal shapes (Inter / Inter Tight differ only in their sidebearings), the font that fits without
    # added letter-spacing is the most plausible: slight advantage, 4 points at most
    res["score"] -= min(4.0, 25.0 * abs(res["tracking_em"]))
    res["variation"] = dict(variation) if variation else None
    return res


def _axis(face, tag):
    return next((a for a in face["axes"] if a[0] == tag), None)


def best_for_face(face: dict, text: str, target: dict) -> dict | None:
    """Best setting of a face. Variable font: weight first, then width and optical size, then refined weight."""
    if not face["axes"]:
        return score_face(face, text, target, None)
    var = {tag: df for tag, mn, df, mx in face["axes"]}
    best = None

    def try_values(tag, values):
        nonlocal best, var
        for v in values:
            cand = dict(var)
            cand[tag] = v
            r = score_face(face, text, target, cand)
            if r and (best is None or r["score"] > best["score"]):
                best = r
        if best and best.get("variation"):
            var = dict(best["variation"])

    wg = _axis(face, "wght")
    if wg:
        try_values("wght", sorted({w for w in (100, 200, 300, 400, 500, 600, 700, 800, 900) if wg[1] <= w <= wg[3]} | {wg[2]}))
    else:
        try_values(face["axes"][0][0], [face["axes"][0][2]])
    wd = _axis(face, "wdth")
    if wd and wd[3] > wd[1]:
        try_values("wdth", sorted({wd[1], (wd[1] + wd[2]) / 2, wd[2], (wd[2] + wd[3]) / 2, wd[3]}))
    oz = _axis(face, "opsz")
    if oz and oz[3] > oz[1]:
        try_values("opsz", sorted({oz[1], oz[3]}))
    if wg and best and best.get("variation"):
        w0 = best["variation"]["wght"]
        try_values("wght", [w for w in (w0 - 50, w0 + 50) if wg[1] <= w <= wg[3]])
    return best


def face_label(face: dict, variation: dict | None) -> tuple[str, str]:
    name = face["family"] if not face["axes"] else face["family"]
    style = face["style"]
    setting = ""
    if variation and face["axes"]:
        parts = []
        for tag, mn, df, mx in face["axes"]:
            v = variation.get(tag, df)
            if tag in ("wght", "wdth", "opsz") or abs(v - df) > 1e-6:
                parts.append(f"{tag} {v:g}")
        setting = " · ".join(parts)
        style = "variable"
    return f"{name} {style}".strip(), setting


def width_reference(text: str, target: dict) -> dict | None:
    """Width of the text relative to a "normal" system grotesque (Helvetica or Arial), at the same ink height."""
    bold = (target.get("stroke_ratio") or 0) >= 0.16
    cands = [("/System/Library/Fonts/Helvetica.ttc", 1 if bold else 0, "Helvetica Bold" if bold else "Helvetica"),
             ("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf", 0,
              "Arial Bold" if bold else "Arial"),
             ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0,
              "DejaVu Sans")]
    for path, idx, name in cands:
        if Path(path).exists():
            r = render({"path": path, "index": idx, "axes": []}, text, None)
            if r is not None:
                ratio = target["T"].shape[1] / (r[0].shape[1] * H0 / r[0].shape[0])
                cls = ("very condensed" if ratio < 0.78 else "condensed" if ratio < 0.92 else "normal" if ratio < 1.10
                       else "wide" if ratio < 1.25 else "very wide")
                return {"reference": name, "ratio": ratio, "class": cls}
    return None
