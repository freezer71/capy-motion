"""`capy plate`: the background alone of a sequence, without what sits on it.

A motion design background is rarely plain: wide glows, bands of light, veils that move. Describing it in
words always leaves a gap. This command isolates it: everything with sharp edges (text, cards, thumbnails, threads)
is removed, and the hole is filled from the surrounding background. What is soft — glows, bands, gradients — stays.
The result is a sequence of small images, one per video frame, to place as is behind the reproduction.
"""
from __future__ import annotations

from .common import Workdir, add_workdir, die, load_json, parse_time, save_image, save_json


def register(sub):
    p = sub.add_parser("plate", help="background alone, frame by frame: removes what has sharp edges and fills in → assets/<name>/")
    add_workdir(p)
    p.add_argument("--name", default="background", help="name of the asset (folder in assets/)")
    p.add_argument("--from", dest="t0", help="start (seconds, m:ss or f<frame>)")
    p.add_argument("--to", dest="t1", help="end (inclusive)")
    p.add_argument("--every", type=int, default=1, help="one frame in N (default 1)")
    p.add_argument("--width", type=int, default=240, help="width of the output images (default 240: a background is soft, it needs no more)")
    p.add_argument("--sharp", type=float, default=10.0, help="edge strength (0-255) from which an element is considered to sit on the background (default 10)")
    p.add_argument("--exclude", action="append", default=[], help="zone x,y,w,h to remove regardless (repeatable): a blurred inset media has no sharp edges "
                                                                  "and would leave its color in the background; in world space if --campath is given")
    p.add_argument("--campath", help="campath_*.json file: the --exclude zones follow the camera")
    p.set_defaults(func=cmd_plate)


def plate_of(img, sharp: float = 10.0, exclude=()):
    """Background of a BGR image (uint8): same size, sharp-edged elements removed and filled in."""
    import cv2
    import numpy as np

    h, w = img.shape[:2]
    s = 960.0 / max(w, 1)
    small = cv2.resize(img, (960, int(round(h * s))), interpolation=cv2.INTER_AREA).astype(np.float32)
    gray = small.mean(axis=2)
    g = cv2.GaussianBlur(gray, (0, 0), 1.0)
    mag = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)) / 4.0
    edges = (mag > sharp).astype(np.uint8)
    edges = cv2.dilate(edges, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    # the inside of a closed contour (card, thumbnail, letter) is part of the element
    ff = edges.copy()
    hh, ww = ff.shape
    pad = np.zeros((hh + 2, ww + 2), np.uint8)
    canvas = np.zeros((hh + 2, ww + 2), np.uint8)
    canvas[1:-1, 1:-1] = ff
    cv2.floodFill(canvas, np.zeros((hh + 4, ww + 4), np.uint8), (0, 0), 2)
    obj = ((canvas[1:-1, 1:-1] != 2) | (ff > 0)).astype(np.uint8)
    del pad
    for (x, y, bw, bh) in exclude:  # in pixels of the original image
        x0, y0, x1, y1 = int(round(x * s)), int(round(y * s)), int(round((x + bw) * s)), int(round((y + bh) * s))
        obj[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = 1
    obj = cv2.dilate(obj, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
    keep = 1.0 - obj.astype(np.float32)
    # filling: weighted mean of the visible background around, wider and wider while holes remain
    out = np.zeros_like(small)
    filled = np.zeros(gray.shape, np.float32)
    for sigma in (12, 30, 70, 160):
        wsum = cv2.GaussianBlur(keep, (0, 0), sigma)
        est = cv2.GaussianBlur(small * keep[:, :, None], (0, 0), sigma) / np.maximum(wsum, 1e-4)[:, :, None]
        take = np.clip((wsum - 0.04) / 0.10, 0, 1) * (1 - filled)
        out += est * take[:, :, None]
        filled += take
    low = cv2.GaussianBlur(cv2.erode(small, np.ones((41, 41), np.uint8)), (0, 0), 30)
    out += low * (1 - filled)[:, :, None]
    # the visible background is kept as is (softened), the holes take the estimate
    # a blur on the whole image would bleed the removed elements into the kept background: only the visible background is blurred
    soft = cv2.GaussianBlur(small * keep[:, :, None], (0, 0), 3) / np.maximum(cv2.GaussianBlur(keep, (0, 0), 3), 1e-3)[:, :, None]
    m = np.clip(cv2.GaussianBlur(keep, (0, 0), 4) * 2.0 - 1.0, 0, 1)[:, :, None]
    res = soft * m + out * (1 - m)
    return np.clip(res, 0, 255).astype(np.uint8), float(obj.mean())


def cmd_plate(args):
    import cv2

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    fa = int(round(parse_time(args.t0, fps) * fps)) if args.t0 else 0
    fb = min(video.n - 1, int(round(parse_time(args.t1, fps) * fps)) if args.t1 else video.n - 1)
    out = wd.sub("assets") / args.name
    out.mkdir(parents=True, exist_ok=True)
    ow = int(args.width) // 2 * 2
    rows = []
    try:
        zones = [tuple(float(v) for v in z.split(",")) for z in args.exclude]
        assert all(len(z) == 4 for z in zones)
    except Exception:
        die("--exclude expects x,y,w,h")
    keys = load_json(args.campath if "/" in args.campath else wd.probes_dir / args.campath)["keyframes"] if args.campath else None
    from .cmd_glow import _cam
    for f, img in video.frames(fa, fb + 1, max(1, args.every)):
        z, tx, ty = _cam(keys, f)
        ex = [(z * x + tx, z * y + ty, z * bw, z * bh) for (x, y, bw, bh) in zones]
        plate, covered = plate_of(img, args.sharp, ex)
        oh = int(round(ow * img.shape[0] / img.shape[1])) // 2 * 2
        save_image(out / f"f{f:04d}.png", cv2.resize(plate, (ow, oh), interpolation=cv2.INTER_AREA))
        rows.append({"frame": f, "covered": round(covered, 3)})
    save_json(out / "index.json", {
        "name": args.name, "size": [ow, int(round(ow * video.h / video.w)) // 2 * 2], "frames": rows,
        "note": "background alone: one image per video frame, to stretch over the whole screen with a blur of a few pixels; `covered` = share of the frame "
                "that was hidden by elements and has been filled in — above 0.6 the background of that frame is mostly guessed. "
                "Heavily motion-blurred text (soft edges) is not recognized as an element and can leave a trace: check on a sheet."})
    worst = max(rows, key=lambda r: r["covered"])
    print(f"{len(rows)} backgrounds {ow} px (f{fa:04d} → f{fb:04d}) · filled-in share: median {sorted(r['covered'] for r in rows)[len(rows) // 2]:.2f}, "
          f"maximum {worst['covered']:.2f} at f{worst['frame']} · → {out}")
    return 0
