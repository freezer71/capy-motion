"""Reading text in an image: Apple Vision (macOS) with a tesseract fallback.

A single useful public function: `ocr_image(img)` → list of lines
`{"text", "conf", "box": [x, y, w, h], "quad", "angle", "words": [{"text", "box"}]}`.

All coordinates are in pixels of the given image, origin at the top
left (Vision works in normalized coordinates, origin at the bottom left:
the conversion is done here, once and for all).
"""
from __future__ import annotations

import math
import re
import shutil
import subprocess
import sys

from .common import die

# Languages passed to Vision. Without language correction they only serve to choose
# the alphabet: English also reads French accents (checked on "Rétro-ingénierie… où ?").
DEFAULT_LANGS = ("en-US", "fr-FR")

_TESS_LANG = {"en": "eng", "fr": "fra", "de": "deu", "es": "spa", "it": "ita", "pt": "por", "nl": "nld"}


# --------------------------------------------------------------------------
# Engine choice
# --------------------------------------------------------------------------


def vision_available() -> bool:
    if sys.platform != "darwin":
        return False
    try:
        import Vision  # noqa: F401
        import Quartz  # noqa: F401
    except Exception:
        return False
    return True


def pick_engine(name: str = "auto") -> str:
    """Returns "vision" or "tesseract"; stops with a clear message if nothing is available."""
    name = (name or "auto").lower()
    if name in ("auto", "vision") and vision_available():
        return "vision"
    if name == "vision":
        die("Apple Vision unavailable (macOS + pyobjc-framework-Vision required). Try `--engine tesseract`.")
    if shutil.which("tesseract"):
        return "tesseract"
    die("no OCR engine: neither Apple Vision (macOS) nor tesseract (`brew install tesseract`).")


# --------------------------------------------------------------------------
# Apple Vision
# --------------------------------------------------------------------------


def _cgimage_from_bgr(img):
    """OpenCV image (BGR or gray, uint8) → sRGB CGImage, without going through a file."""
    import numpy as np
    import Quartz
    from Foundation import NSData

    if img.ndim == 2:
        rgb = np.repeat(img[:, :, None], 3, axis=2)
    else:
        rgb = img[:, :, 2::-1]
    h, w = rgb.shape[:2]
    rgbx = np.empty((h, w, 4), dtype=np.uint8)
    rgbx[:, :, :3] = rgb
    rgbx[:, :, 3] = 255
    data = NSData.dataWithBytes_length_(rgbx.tobytes(), rgbx.nbytes)
    provider = Quartz.CGDataProviderCreateWithCFData(data)
    space = Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB)
    return Quartz.CGImageCreate(w, h, 8, 32, w * 4, space, Quartz.kCGImageAlphaNoneSkipLast, provider, None, False,
                                Quartz.kCGRenderingIntentDefault)


def _utf16_len(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2


def _vision_ocr(img, langs, correction: bool, min_text_frac: float | None, fast: bool = False) -> list[dict]:
    import objc
    import Vision

    H, W = img.shape[:2]
    lines: list[dict] = []
    with objc.autorelease_pool():
        cg = _cgimage_from_bgr(img)
        handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg, None)
        req = Vision.VNRecognizeTextRequest.alloc().init()
        req.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelFast if fast else Vision.VNRequestTextRecognitionLevelAccurate)
        # Interface text ("+2,000", "6,000 left", "HIGGSFIELD.AI") is not prose:
        # dictionary correction is off by default.
        req.setUsesLanguageCorrection_(bool(correction))
        try:
            req.setRecognitionLanguages_(list(langs or DEFAULT_LANGS))
        except Exception:
            pass
        if min_text_frac:
            req.setMinimumTextHeight_(float(min_text_frac))
        ok, err = handler.performRequests_error_([req], None)
        if not ok:
            die(f"Apple Vision failed: {err}")
        for obs in req.results() or []:
            cands = obs.topCandidates_(1)
            if not cands:
                continue
            cand = cands[0]
            text = str(cand.string())
            if not text.strip():
                continue
            bb = obs.boundingBox()
            box = [bb.origin.x * W, (1.0 - bb.origin.y - bb.size.height) * H, bb.size.width * W, bb.size.height * H]
            quad = [[p.x * W, (1.0 - p.y) * H] for p in (obs.topLeft(), obs.topRight(), obs.bottomRight(), obs.bottomLeft())]
            angle = math.degrees(math.atan2(quad[1][1] - quad[0][1], quad[1][0] - quad[0][0]))
            words = []
            for m in re.finditer(r"\S+", text):
                start = _utf16_len(text[: m.start()])
                length = _utf16_len(m.group())
                try:
                    rect, _ = cand.boundingBoxForRange_error_((start, length), None)
                except Exception:
                    rect = None
                if rect is None:
                    continue
                wb = rect.boundingBox()
                words.append({"text": m.group(),
                              "box": [wb.origin.x * W, (1.0 - wb.origin.y - wb.size.height) * H, wb.size.width * W, wb.size.height * H]})
            lines.append({"text": text, "conf": float(cand.confidence()), "box": box, "quad": quad, "angle": angle, "words": words})
    lines.sort(key=lambda l: (round(l["box"][1] / 8.0), l["box"][0]))
    return lines


# --------------------------------------------------------------------------
# tesseract (fallback: other system, or Vision missing)
# --------------------------------------------------------------------------

_TESS_LANGS_CACHE: list[str] | None = None


def _tesseract_langs(langs) -> str:
    global _TESS_LANGS_CACHE
    if _TESS_LANGS_CACHE is None:
        try:
            out = subprocess.run(["tesseract", "--list-langs"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
            _TESS_LANGS_CACHE = [l.strip() for l in out.splitlines()[1:] if l.strip()]
        except Exception:
            _TESS_LANGS_CACHE = ["eng"]
    wanted = []
    for l in langs or DEFAULT_LANGS:
        code = _TESS_LANG.get(str(l).split("-")[0].lower())
        if code and code in _TESS_LANGS_CACHE and code not in wanted:
            wanted.append(code)
    return "+".join(wanted or ["eng"])


def _tesseract_ocr(img, langs) -> list[dict]:
    import cv2
    import numpy as np

    exe = shutil.which("tesseract")
    if not exe:
        die("tesseract not found (`brew install tesseract`).")
    gray = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # tesseract reads dark on light better: images with a dark background are inverted
    if float(np.median(gray)) < 110:
        gray = 255 - gray
    ok, png = cv2.imencode(".png", gray)
    if not ok:
        return []
    proc = subprocess.run([exe, "stdin", "stdout", "--psm", "11", "-l", _tesseract_langs(langs), "tsv"],
                          input=png.tobytes(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    rows = proc.stdout.decode("utf-8", "replace").splitlines()
    groups: dict[tuple, list] = {}
    for row in rows[1:]:
        parts = row.split("\t")
        if len(parts) < 12 or parts[0] != "5":
            continue
        txt = parts[11].strip()
        try:
            conf = float(parts[10])
        except ValueError:
            conf = -1.0
        if not txt or conf < 0:
            continue
        key = (parts[2], parts[3], parts[4])
        groups.setdefault(key, []).append((int(parts[6]), int(parts[7]), int(parts[8]), int(parts[9]), conf, txt))
    lines = []
    for ws in groups.values():
        ws.sort(key=lambda w: w[0])
        x0 = min(w[0] for w in ws)
        y0 = min(w[1] for w in ws)
        x1 = max(w[0] + w[2] for w in ws)
        y1 = max(w[1] + w[3] for w in ws)
        box = [float(x0), float(y0), float(x1 - x0), float(y1 - y0)]
        lines.append({
            "text": " ".join(w[5] for w in ws), "conf": sum(w[4] for w in ws) / len(ws) / 100.0, "box": box,
            "quad": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "angle": 0.0,
            "words": [{"text": w[5], "box": [float(w[0]), float(w[1]), float(w[2]), float(w[3])]} for w in ws],
        })
    lines.sort(key=lambda l: (round(l["box"][1] / 8.0), l["box"][0]))
    return lines


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------


def ocr_image(img, engine: str = "auto", langs=None, correction: bool = False, min_text_frac: float | None = None) -> list[dict]:
    """Reads all the text lines of a BGR image. Coordinates in pixels of that image."""
    engine = pick_engine(engine)
    if img is None or img.shape[0] < 8 or img.shape[1] < 8:
        return []  # Vision rejects images smaller than 3 px on a side; nothing readable anyway
    if engine == "vision":
        return _vision_ocr(img, langs, correction, min_text_frac)
    return _tesseract_ocr(img, langs)


def _covered(a, b) -> float:
    """Share of box a covered by box b."""
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    return inter / (a[2] * a[3]) if a[2] * a[3] > 0 else 0.0


def ocr_bands(img, engine: str = "auto", langs=None, correction: bool = False, frac: float = 0.6) -> list[dict]:
    """Second reading, through two overlapping horizontal bands (top and bottom, 60% of the height each).

    Full-frame Vision sometimes misses a thin line isolated on a large gradient background (seen on an end
    card: 0 lines full-frame, perfect reading on a band). Lines cut by the inner edge
    of a band are discarded. Coordinates returned in the full image.
    """
    H = img.shape[0]
    if H < 360:
        return []
    bh = int(round(frac * H))
    out = []
    for y0 in (0, H - bh):
        for ln in ocr_image(img[y0:y0 + bh], engine=engine, langs=langs, correction=correction):
            top, bot = ln["box"][1], ln["box"][1] + ln["box"][3]
            if (y0 == 0 and bot >= bh - 3) or (y0 > 0 and top <= 3):
                continue
            ln["box"][1] += y0
            ln["quad"] = [[q[0], q[1] + y0] for q in ln["quad"]]
            for w in ln["words"]:
                w["box"][1] += y0
            if any(_covered(ln["box"], o["box"]) > 0.5 or _covered(o["box"], ln["box"]) > 0.5 for o in out):
                continue
            out.append(ln)
    return out


def merge_lines(full: list[dict], extra: list[dict]) -> list[dict]:
    """Adds to the full-frame lines those from the bands that are not already there."""
    out = list(full)
    for ln in extra:
        if any(_covered(ln["box"], o["box"]) > 0.5 or _covered(o["box"], ln["box"]) > 0.5 for o in out):
            continue
        out.append(ln)
    out.sort(key=lambda l: (round(l["box"][1] / 8.0), l["box"][0]))
    return out


def ocr_image_robust(img, engine: str = "auto", langs=None, correction: bool = False) -> list[dict]:
    """Full frame + overlapping bands: the reading to use when nothing must be missed."""
    full = ocr_image(img, engine=engine, langs=langs, correction=correction)
    return merge_lines(full, ocr_bands(img, engine=engine, langs=langs, correction=correction))


def auto_scale(w: int, h: int, target: int = 1600, max_scale: float = 4.0) -> float:
    """Recommended enlargement for a crop: small text reads better once enlarged."""
    s = target / float(max(w, h, 1))
    return float(max(1.0, min(max_scale, s)))


def ocr_region(img, box=None, scale: float | None = None, **kw) -> tuple[list[dict], float, tuple[int, int]]:
    """OCR of an area `box` = (x, y, w, h) of the image, enlarged if needed.

    Returns (lines in full-image coordinates, enlargement factor, origin of the area).
    """
    import cv2

    H, W = img.shape[:2]
    if box:
        x, y, bw, bh = [int(round(v)) for v in box]
        x, y = max(0, min(x, W - 2)), max(0, min(y, H - 2))
        bw, bh = max(2, min(bw, W - x)), max(2, min(bh, H - y))
    else:
        x, y, bw, bh = 0, 0, W, H
    sub = img[y:y + bh, x:x + bw]
    if scale is None:
        scale = auto_scale(bw, bh) if box else 1.0
    if abs(scale - 1.0) > 1e-3:
        sub = cv2.resize(sub, (max(2, int(round(bw * scale))), max(2, int(round(bh * scale)))),
                         interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
    robust = kw.pop("robust", False)
    lines = ocr_image_robust(sub, **kw) if robust else ocr_image(sub, **kw)
    sx = bw / float(sub.shape[1])
    sy = bh / float(sub.shape[0])

    def back(b):
        return [x + b[0] * sx, y + b[1] * sy, b[2] * sx, b[3] * sy]

    for ln in lines:
        ln["box"] = back(ln["box"])
        ln["quad"] = [[x + p[0] * sx, y + p[1] * sy] for p in ln["quad"]]
        for w in ln["words"]:
            w["box"] = back(w["box"])
    return lines, float(scale), (x, y)
