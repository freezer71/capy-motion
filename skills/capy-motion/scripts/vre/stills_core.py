# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.26", "opencv-python-headless>=4.9", "pillow>=10.0"]
# ///
"""Sheets of numbered frames, taken from any video file or from a folder of images.

Whoever makes or reviews a video without seeing it move has only still frames to check it with. This sheet is that
check: the requested frames, each with its number UNDER the frame (nothing is drawn on it), and if needed the same
frame of a second video placed just below, to compare two versions or a video with its reference.

    uv run sheet.py video.mp4 --frames 1,7,15,300-312 -o sheet.png               # specific frames and a range
    uv run sheet.py video.mp4 --frames 0-end/24 -o overview.jpg                  # one frame out of 24, from start to end
    uv run sheet.py video.mp4 --frames 300-312 --against reference.mp4 -o pairs.png
                                                                                 # the same frame of the reference below
    uv run sheet.py video.mp4 --frames 262-277 --crop 1380,330,300,330 --ticks 50 -o foot.png
                                                                                 # a detail followed frame by frame: does it slide?
    uv run sheet.py png_folder/ --every 6 --bg "#102a2c" -o animation.png        # a sequence of cut-out images

A sheet shows neither motion nor sound. A text present on a frame may never be sharp long enough
to be read: then extract the range as consecutive frames. Rhythm can only be judged by watching.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")
SHEET_BG = (16, 16, 16)
INK, INK_DIM, MARK = (205, 205, 205), (140, 140, 140), (242, 201, 76)  # RGB: labels, row headers, frame of a marked image
_FONTS = ("/System/Library/Fonts/SFNSMono.ttf", "/System/Library/Fonts/Menlo.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
          "C:/Windows/Fonts/consola.ttf")
_FONT_CACHE: dict = {}


def _die(msg: str):
    print(f"sheet: {msg}", file=sys.stderr)
    raise SystemExit(2)


def _font(size: int):
    from PIL import ImageFont

    if size not in _FONT_CACHE:
        font = None
        for cand in _FONTS:
            if Path(cand).exists():
                try:
                    font = ImageFont.truetype(cand, size)
                    break
                except Exception:
                    continue
        if font is None:
            try:
                font = ImageFont.load_default(size=size)
            except TypeError:
                font = ImageFont.load_default()
        _FONT_CACHE[size] = font
    return _FONT_CACHE[size]


def info(path) -> dict:
    """What the source is: {"kind": "video" | "images", "n", "fps", "w", "h", "files", "name"}."""
    import cv2

    p = Path(path).expanduser()
    if p.is_dir():
        files = sorted(f for f in p.iterdir() if f.suffix.lower() in IMAGE_EXT and not f.name.startswith("."))
        numbered = [f for f in files if re.search(r"\d+$", f.stem)]  # a sequence "000.png, 001.png…": a check sheet stored alongside is left aside
        if numbered and len(numbered) >= 0.5 * len(files):
            files = numbered
        first = cv2.imread(str(files[0]), cv2.IMREAD_UNCHANGED) if files else None
        if first is None:
            _die(f"no readable image in {p}")
        return {"kind": "images", "n": len(files), "fps": 0.0, "w": int(first.shape[1]), "h": int(first.shape[0]), "files": files, "name": p.name}
    if not p.is_file():
        _die(f"source not found: {p}")
    cap = cv2.VideoCapture(str(p))
    n, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    if n <= 0 or w <= 0 or h <= 0:
        _die(f"unreadable video: {p}")
    return {"kind": "video", "n": n, "fps": fps or 24.0, "w": w, "h": h, "files": None, "name": p.name}


def parse_frames(spec: str, n: int, fps: float = 24.0) -> list[int]:
    """"1,7,15", "300-312", "0-end/24" (one frame out of 24), "f300", "12.5s", "0:12.5". Order kept, duplicates removed, bounds clamped to the source."""

    def one(tok: str) -> int:
        t = tok.strip().lower()
        if t == "end":
            return n - 1
        if re.fullmatch(r"f\d+", t):
            return int(t[1:])
        if ":" in t:
            sec = 0.0
            for part in t.split(":"):
                sec = sec * 60 + float(part)
            return int(round(sec * (fps or 24.0)))
        if t.endswith("s"):
            return int(round(float(t[:-1]) * (fps or 24.0)))
        return int(t)

    out: list[int] = []
    try:
        for part in re.split(r"[,\s]+", str(spec).strip()):
            if not part:
                continue
            step = 1
            if "/" in part:
                part, st = part.split("/", 1)
                step = max(1, int(st))
            if "-" in part[1:]:
                a, b = part.split("-", 1)
                a, b = one(a), one(b)
                out += list(range(a, b + 1, step)) if b >= a else list(range(a, b - 1, -step))
            else:
                out.append(one(part))
    except ValueError:
        _die(f"badly written frames: \"{spec}\" (expected: 1,7,15 · 300-312 · 0-end/24 · f300 · 12.5s)")
    seen, keep = set(), []
    for f in out:
        f = max(0, min(n - 1, f))
        if f not in seen:
            seen.add(f)
            keep.append(f)
    return keep


def parse_box(value, w: int, h: int):
    """"x,y,w,h" in source pixels, or in 0-1 fractions."""
    if not value:
        return None
    try:
        parts = [float(v) for v in str(value).replace(" ", "").split(",")]
    except ValueError:
        parts = []
    if len(parts) != 4:
        _die("--crop expects x,y,width,height")
    if all(0.0 <= v <= 1.0 for v in parts):
        parts = [parts[0] * w, parts[1] * h, parts[2] * w, parts[3] * h]
    x, y, bw, bh = [int(round(v)) for v in parts]
    x, y = max(0, min(x, w - 2)), max(0, min(y, h - 2))
    return x, y, max(2, min(bw, w - x)), max(2, min(bh, h - y))


def bgr_of_hex(value: str):
    v = str(value).strip().lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    try:
        return int(v[4:6], 16), int(v[2:4], 16), int(v[0:2], 16)
    except ValueError:
        _die(f"badly written color: \"{value}\" (expected: #102a2c)")


def read(path, frames, width: int | None = None, crop=None, bg=(16, 16, 16), src: dict | None = None) -> dict:
    """{frame number: BGR array} for the requested frames (missing ones are absent from the result).

    `crop` = (x, y, w, h) in source pixels; `width` scales the thumbnail to that width; `bg` (B, G, R) goes under transparency.
    Reading is sequential from the start: a frame's number is its rank in the file, with no approximation.
    """
    import cv2
    import numpy as np

    src = src or info(path)
    want = sorted({int(f) for f in frames if 0 <= int(f) < src["n"]})
    out: dict = {}

    def fit(im):
        if im.ndim == 2:
            im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
        if im.dtype != np.uint8:
            im = (im.astype(np.float32) / 257).astype(np.uint8)
        if im.shape[2] == 4:
            a = im[:, :, 3:4].astype(np.float32) / 255.0
            im = (im[:, :, :3].astype(np.float32) * a + np.array(bg, np.float32) * (1.0 - a)).astype(np.uint8)
        if crop:
            x, y, cw, ch = crop
            im = im[y:y + ch, x:x + cw]
        if width and im.shape[1] != width:
            hh = max(2, int(round(im.shape[0] * width / im.shape[1])))
            im = cv2.resize(im, (int(width), hh), interpolation=cv2.INTER_AREA if width < im.shape[1] else cv2.INTER_CUBIC)
        return im

    if src["kind"] == "images":
        for i in want:
            im = cv2.imread(str(src["files"][i]), cv2.IMREAD_UNCHANGED)
            if im is not None:
                out[i] = fit(im)
        return out
    cap = cv2.VideoCapture(str(Path(path).expanduser()))
    wanted, last, i = set(want), (want[-1] if want else -1), 0
    while i <= last:
        if not cap.grab():
            break
        if i in wanted:
            ok, im = cap.retrieve()
            if ok and im is not None:
                out[i] = fit(im)
        i += 1
    cap.release()
    return out


def label_of(src: dict, i: int) -> str:
    if src["kind"] == "images":
        return src["files"][i].stem if 0 <= i < len(src["files"]) else f"{i}"
    return f"f{i:04d} · {i / src['fps']:.3f} s"


def compose(rows, tile_w: int | None = None, headers=None, title: str | None = None, pad: int = 6, label_h: int = 20, gap_after=(), tick_h: int = 0):
    """Assembles rows of thumbnails into a sheet. Returns (PIL image, thumbnail boxes, row after row).

    A thumbnail: {"img": BGR array or None, "label": text, "mark": bool, "ticks": x positions of tick marks, in thumbnail pixels}.
    The label and the ticks are under the image, the frame of a marked image around it: nothing is drawn on the image.
    `headers` names each row in a left margin; `gap_after` widens the space under some rows (between two pairs).
    """
    from PIL import Image, ImageDraw

    if not rows or not any(rows):
        _die("no image to assemble")
    pad = max(pad, 5)
    prepared = []
    for row in rows:
        line = []
        for cell in row:
            im = None
            if cell.get("img") is not None:
                a = cell["img"]
                im = Image.fromarray(a if a.ndim == 2 else a[:, :, ::-1])
                if tile_w and im.width != tile_w:
                    im = im.resize((tile_w, max(1, round(im.height * tile_w / im.width))), Image.LANCZOS)
            line.append(im)
        prepared.append(line)
    tw = max((im.width for line in prepared for im in line if im is not None), default=tile_w or 320)
    heights = [max((im.height for im in line if im is not None), default=round(tw * 9 / 16)) for line in prepared]
    font, head_font = _font(max(10, min(13, label_h - 7))), _font(13)
    probe = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    gutter = (max(int(probe.textlength(str(h), font=head_font)) for h in headers if h) + 12) if headers and any(headers) else 0
    title_h = 28 if title else 0
    cols = max(len(r) for r in rows)
    W = gutter + pad + cols * (tw + pad)
    H = title_h + pad + sum(h + tick_h + label_h + pad + (10 if k in gap_after else 0) for k, h in enumerate(heights))
    sheet = Image.new("RGB", (W, H), SHEET_BG)
    draw = ImageDraw.Draw(sheet)
    if title:
        draw.text((pad, 6), str(title)[: max(20, W // 8)], fill=(235, 235, 235), font=_font(15))
    boxes, y = [], title_h + pad
    for k, (row, line) in enumerate(zip(rows, prepared)):
        th = heights[k]
        if gutter and headers and k < len(headers) and headers[k]:
            draw.text((pad, y + th // 2 - 8), str(headers[k]), fill=INK_DIM, font=head_font)
        for c, (cell, im) in enumerate(zip(row, line)):
            x = gutter + pad + c * (tw + pad)
            if im is None:
                draw.rectangle([x, y, x + tw - 1, y + th - 1], fill=(28, 28, 28))
                draw.text((x + 8, y + th // 2 - 8), "missing frame", fill=INK_DIM, font=font)
                w_, h_ = tw, th
            else:
                sheet.paste(im, (x, y))
                w_, h_ = im.width, im.height
            if cell.get("mark"):
                draw.rectangle([x - 3, y - 3, x + w_ + 2, y + h_ + 2], outline=MARK, width=3)
            for tx in cell.get("ticks") or []:
                if 0 <= tx <= w_ - 1:
                    draw.line([(x + tx, y + h_ + 2), (x + tx, y + h_ + 1 + max(4, tick_h - 2))], fill=(235, 235, 235), width=1)
            draw.text((x + 2, y + th + tick_h + 3), str(cell.get("label", ""))[: max(8, tw // 7)], fill=MARK if cell.get("mark") else INK, font=font)
            boxes.append({"row": k, "col": c, "x": x, "y": y, "w": w_, "h": h_})
        y += th + tick_h + label_h + pad + (10 if k in gap_after else 0)
    return sheet, boxes


def save(im, path, quality: int = 90) -> Path:
    path = Path(path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() in (".jpg", ".jpeg"):
        im.convert("RGB").save(path, quality=quality, subsampling=0, optimize=True)
    else:
        im.save(path)
    return path


def pair_rows(frames, a_imgs: dict, a_label, b_imgs: dict | None = None, b_of=None, b_label=None, cols: int = 6, marks=(), ticks=None):
    """Splits a list of frames into rows of `cols`; with a second source, each row is followed by its own.

    Returns (rows, header per row: 0 for the first source, 1 for the second, indices of the rows to space out).
    """
    rows, who, gaps = [], [], []
    for k in range(0, len(frames), cols):
        chunk = frames[k:k + cols]
        rows.append([{"img": a_imgs.get(f), "label": a_label(f), "mark": f in marks, "ticks": ticks} for f in chunk])
        who.append(0)
        if b_imgs is not None:
            rows.append([{"img": b_imgs.get(b_of(f)), "label": b_label(b_of(f)), "mark": f in marks, "ticks": ticks} for f in chunk])
            who.append(1)
            gaps.append(len(rows) - 1)
    return rows, who, gaps[:-1]


def add_arguments(p):
    p.add_argument("source", help="video file, or folder of numbered images (000.png, 001.png…)")
    p.add_argument("--frames", help="frames to extract: \"1,7,15\", a range \"300-312\", with a step \"0-end/24\", a time \"12.5s\" or \"0:12.5\" (default: 12 frames spread over the whole duration)")
    p.add_argument("--every", type=int, help="the whole source, one frame out of N")
    p.add_argument("--against", help="second video (or folder): the same frame, scaled to its duration, is placed just below")
    p.add_argument("--labels", default="A,B", help="names of the two rows with --against (default: A,B)")
    p.add_argument("--crop", help="keep only an area: x,y,w,h in source pixels, or in 0-1 fractions")
    p.add_argument("--ticks", type=int, help="a tick mark every N source pixels under each thumbnail: a foot planted on the ground must stay on the same mark from one frame to the next")
    p.add_argument("--mark", help="frames to outline (same syntax as --frames)")
    p.add_argument("--cols", type=int, default=0, help="thumbnails per row (default: automatic)")
    p.add_argument("--tile", type=int, default=0, help="width of a thumbnail in pixels (default: automatic, sheet about 1960 px wide)")
    p.add_argument("--max", type=int, default=48, help="thumbnails (or pairs) per sheet; beyond that, several numbered files (default 48)")
    p.add_argument("--bg", default="#101010", help="color placed under transparent images (default #101010)")
    p.add_argument("--title", help="title of the sheet (default: source and frames)")
    p.add_argument("-o", "--out", required=True, help="output file, .png or .jpg")
    return p


def run(a) -> int:
    src = info(a.source)
    if a.frames:
        frames = parse_frames(a.frames, src["n"], src["fps"])
    elif a.every:
        frames = list(range(0, src["n"], max(1, a.every)))
    else:
        k = min(12, src["n"])
        frames = sorted({int(round(i * (src["n"] - 1) / max(1, k - 1))) for i in range(k)})
    if not frames:
        _die("no frame requested")
    other = info(a.against) if a.against else None
    crop = parse_box(a.crop, src["w"], src["h"])
    marks = set(parse_frames(a.mark, src["n"], src["fps"])) if a.mark else set()
    bg = bgr_of_hex(a.bg)
    cw, ch = (crop[2], crop[3]) if crop else (src["w"], src["h"])
    names = [s.strip() for s in str(a.labels).split(",")] + ["A", "B"]
    cols = a.cols or min(len(frames), 8 if cw / ch < 1.1 else 6)
    gutter = 60 if other else 0
    tile = a.tile or min(cw, max(120, (1960 - gutter - 6 * (cols + 1)) // cols))
    ticks = None
    if a.ticks and a.ticks > 0:
        x0 = crop[0] if crop else 0
        ticks = [round((k * a.ticks - x0) * tile / cw) for k in range(math.ceil(x0 / a.ticks), (x0 + cw) // a.ticks + 1)]
    imgs_a = read(a.source, frames, width=tile, crop=crop, bg=bg, src=src)
    imgs_b, b_of = None, None
    if other:
        ratio = other["n"] / src["n"]
        b_of = lambda f: max(0, min(other["n"] - 1, int(round(f * ratio))))  # noqa: E731
        crop_b = (round(crop[0] * other["w"] / src["w"]), round(crop[1] * other["h"] / src["h"]),
                  max(2, round(crop[2] * other["w"] / src["w"])), max(2, round(crop[3] * other["h"] / src["h"]))) if crop else None
        imgs_b = read(a.against, [b_of(f) for f in frames], width=tile, crop=crop_b, bg=bg, src=other)
    out = Path(a.out).expanduser()
    per = max(1, a.max)
    chunks = [frames[k:k + per] for k in range(0, len(frames), per)]
    missing = [f for f in frames if f not in imgs_a]
    written = []
    for n, chunk in enumerate(chunks, 1):
        rows, who, gaps = pair_rows(chunk, imgs_a, lambda f: label_of(src, f), imgs_b, b_of, (lambda j: label_of(other, j)) if other else None, cols=cols, marks=marks, ticks=ticks)
        title = a.title or (f"{src['name']} — {len(frames)} frame(s)" + (f" · area {crop[0]},{crop[1]} {crop[2]}×{crop[3]}" if crop else "")
                            + (f" · {names[0]} = {src['name']}, {names[1]} = {other['name']}" if other else "")
                            + (f" · a tick every {a.ticks} px" if ticks else "") + (f" · sheet {n}/{len(chunks)}" if len(chunks) > 1 else ""))
        sheet, _ = compose(rows, tile_w=tile, headers=[names[w] for w in who] if other else None, title=title, gap_after=gaps, tick_h=8 if ticks else 0)
        dst = out if len(chunks) == 1 else out.with_name(f"{out.stem}_{n}{out.suffix}")
        save(sheet, dst)
        written.append((dst, sheet.size))
    print(f"{len(frames)} frame(s) of {src['name']}" + (f", each with that of {other['name']} below" if other else "") + ":")
    for dst, size in written:
        print(f"  {dst}  ({size[0]}×{size[1]})")
    if missing:
        print(f"  missing from the source: {', '.join('f%d' % f for f in missing[:12])}" + (" …" if len(missing) > 12 else ""))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Sheet of numbered frames taken from a video file or a folder of images; --against places the same frame of a second video below.")
    add_arguments(ap)
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
