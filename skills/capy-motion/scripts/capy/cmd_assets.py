"""`capy assets`: extracts the assets inset in a video — shots inside a frame, thumbnails, logo.

Two ways to reproduce a video: relying only on descriptions (strict clean room), or
reusing the components that could be extracted from it. This command serves the second: it isolates an inset media
by following its frame through the camera moves and straightens it into a sequence of fixed-size images.
"""
from __future__ import annotations

import math

from .common import Workdir, add_workdir, die, load_json, parse_time, save_image, save_json


def register(sub):
    p = sub.add_parser("assets", help="extracts an inset media (straightened image sequence, following the camera), thumbnails or a crop → assets/")
    add_workdir(p)
    p.add_argument("--name", required=True, help="name of the asset (folder or file in assets/)")
    p.add_argument("--rect", help="frame x,y,w,h of the media: in screen pixels, or in world space if --campath is given")
    p.add_argument("--campath", help="campath_*.json file: the frame is then given in its world space and tracked over time")
    p.add_argument("--from", dest="t0", help="start (seconds, m:ss or f<frame>)")
    p.add_argument("--to", dest="t1", help="end (inclusive)")
    p.add_argument("--every", type=int, default=1, help="one frame in N (default 1)")
    p.add_argument("--width", type=int, default=640, help="width of the output images (default 640); with --sequence: a ceiling, each object being output at its largest on-screen size")
    p.add_argument("--still", help="extracts a single crop at this time (png), instead of a sequence")
    p.add_argument("--blobs", help="blobs_*.json file: extracts one thumbnail per object, at the frame where it is most visible")
    p.add_argument("--sequence", action="store_true", help="with --blobs and --campath: one image sequence per object (from --from to --to), to keep its animation")
    p.add_argument("--matte", action="store_true", help="matting: what does not stand out from the background (estimated on the border of each image) becomes pure black, "
                                                        "to place the asset in \"lighten\" blend mode without a visible rectangle")
    p.add_argument("--thin", type=int, default=0, help="with --matte: also erases what is thinner than N px on screen (threads crossing the frame); default 0")
    p.add_argument("--pad", type=float, default=0.12, help="with --sequence: margin around each object, as a share of its size (default 0.12)")
    p.set_defaults(func=cmd_assets)


def _matte(img, thin: int = 0, keep_box=None):
    """Sets to black what does not stand out from the background. The background is the median color of the image's border.

    `keep_box` (x0, y0, x1, y1 in image pixels): zone kept as is — the known footprint of the object. Without it,
    a dark thumbnail would be eaten away (it barely stands out from the background), and a thumbnail that fills the image
    would be taken for the background."""
    import cv2
    import numpy as np

    h, w = img.shape[:2]
    b = max(2, int(round(min(h, w) * 0.06)))
    ring = np.concatenate([img[:b].reshape(-1, 3), img[-b:].reshape(-1, 3), img[:, :b].reshape(-1, 3), img[:, -b:].reshape(-1, 3)])
    bg = np.median(ring, axis=0)
    if float(bg.max()) > 40.0:
        return img  # the border is not background: the object spills over the frame, no matting
    d = np.abs(img.astype(np.float32) - bg).max(axis=2)
    d = cv2.GaussianBlur(d, (0, 0), 1.2)
    a = np.clip((d - 5.0) / 9.0, 0.0, 1.0)
    if thin and thin >= 3:
        # `thin` is given in pixels of the output image (the caller converts from screen pixels)
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(round(thin)) | 1, int(round(thin)) | 1))
        # the thinness test is done on the core of the shapes (clear gap from the background): a thread's halo thickens it, its core stays thin
        core = cv2.morphologyEx((d > 24.0).astype(np.uint8), cv2.MORPH_OPEN, k)
        grow = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(3, int(round(thin * 0.6))) | 1,) * 2)
        keep = cv2.dilate(core, grow)
        # a thumbnail dark in places must not get holes: each large shape is kept whole (convex hull)
        cs, _ = cv2.findContours(core, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        solid = np.zeros_like(core)
        for c in cs:
            if cv2.contourArea(c) >= 0.04 * h * w:
                cv2.fillConvexPoly(solid, cv2.convexHull(c), 1)
        keep = np.maximum(keep, solid)
        a = np.maximum(a, solid.astype(np.float32)) * cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 1.0)
    if keep_box is not None:
        x0, y0, x1, y1 = [int(round(v)) for v in keep_box]
        box = np.zeros((h, w), np.float32)
        box[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = 1.0
        a = np.maximum(a, cv2.GaussianBlur(box, (0, 0), 1.5))
    return (img.astype(np.float32) * a[:, :, None]).astype(np.uint8)


def _cam(keys, frame):
    if not keys:
        return 1.0, 0.0, 0.0
    if frame <= keys[0]["frame"]:
        k = keys[0]
        return k["zoom"], k["tx"], k["ty"]
    for a, b in zip(keys, keys[1:]):
        if frame <= b["frame"]:
            u = (frame - a["frame"]) / max(1, b["frame"] - a["frame"])
            z = math.exp(math.log(a["zoom"]) + u * (math.log(b["zoom"]) - math.log(a["zoom"])))
            return z, a["tx"] + u * (b["tx"] - a["tx"]), a["ty"] + u * (b["ty"] - a["ty"])
    k = keys[-1]
    return k["zoom"], k["tx"], k["ty"]


def cmd_assets(args):
    import cv2
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    out_root = wd.sub("assets")
    keys = None
    if args.campath:
        keys = load_json(args.campath if "/" in args.campath else wd.probes_dir / args.campath)["keyframes"]

    # --- thumbnails from an object map ---
    if args.blobs:
        blobs = load_json(args.blobs if "/" in args.blobs else wd.probes_dir / args.blobs)
        f_map = blobs["frame"]
        out = out_root / args.name
        out.mkdir(parents=True, exist_ok=True)
        if args.sequence:
            if not keys:
                die("--sequence needs --campath (objects are tracked in world space)")
            fa = int(round(parse_time(args.t0, fps) * fps)) if args.t0 else keys[0]["frame"]
            fb = int(round(parse_time(args.t1, fps) * fps)) if args.t1 else f_map
            objs = []
            for b in blobs["blobs"]:
                if "world" not in b:
                    continue
                w = b["world"]
                pw, ph = w["w"] * (1 + 2 * args.pad), w["h"] * (1 + 2 * args.pad)
                # resolution: the largest size the object reaches on screen while it is in frame, capped by --width
                rx0, ry0 = w["cx"] - pw / 2, w["cy"] - ph / 2
                zmax = 0.0
                for f in range(fa, fb + 1, max(1, args.every)):
                    z, tx, ty = _cam(keys, f)
                    if z * (rx0 + pw) + tx > 0 and z * rx0 + tx < video.w and z * (ry0 + ph) + ty > 0 and z * ry0 + ty < video.h:
                        zmax = max(zmax, z)
                ow = max(32, min(int(args.width), int(math.ceil(pw * (zmax or 1.0))))) // 2 * 2
                oh = max(8, int(round(ow * ph / pw)) // 2 * 2)
                d = out / f"n{b['id']:03d}"
                d.mkdir(parents=True, exist_ok=True)
                kx, ky = ow * args.pad / (1 + 2 * args.pad), oh * args.pad / (1 + 2 * args.pad)
                objs.append({"id": b["id"], "rect": [round(w["cx"] - pw / 2, 1), round(w["cy"] - ph / 2, 1), round(pw, 1), round(ph, 1)], "size": [ow, oh], "dir": d, "canvas": None,
                             "keep": (kx, ky, ow - kx, oh - ky)})
            frames_done = []
            for f, img in video.frames(fa, fb + 1, max(1, args.every)):
                z, tx, ty = _cam(keys, f)
                for o in objs:
                    rx, ry, rw, rh = o["rect"]
                    ow, oh = o["size"]
                    M = np.array([[z * rw / ow, 0, z * rx + tx], [0, z * rh / oh, z * ry + ty]], dtype=np.float64)
                    interp = cv2.INTER_AREA if z * rw > ow else cv2.INTER_CUBIC
                    warped = cv2.warpAffine(img, M, (ow, oh), flags=interp | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
                    valid = cv2.warpAffine(np.full(img.shape[:2], 255, np.uint8), M, (ow, oh), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP,
                                           borderMode=cv2.BORDER_CONSTANT, borderValue=0) > 0
                    if o["canvas"] is None:
                        o["canvas"] = warped.copy()
                    else:
                        o["canvas"][valid] = warped[valid]
                    save_image(o["dir"] / f"f{f:04d}.jpg", _matte(o["canvas"], min(args.thin * ow / max(1.0, z * rw), min(ow, oh) / 3.5) if args.thin else 0, o["keep"]) if args.matte else o["canvas"], quality=86)
                frames_done.append(f)
            save_json(out / "index.json", {"source_map": str(args.blobs), "campath": args.campath, "frames": frames_done, "pad": args.pad,
                                           "note": "one folder per object (nNNN/fNNNN.jpg); `rect` = frame x,y,w,h in world space, margin included: "
                                                   "placing each image in this frame is enough to replay the object's appearance and animation",
                                           "items": [{"id": o["id"], "dir": o["dir"].name, "rect": o["rect"], "size": o["size"]} for o in objs]})
            print(f"{len(objs)} objects × {len(frames_done)} frames (f{frames_done[0]:04d} → f{frames_done[-1]:04d}) → {out}")
            return 0
        wanted = {}
        for b in blobs["blobs"]:
            if "world" not in b or not keys:
                f_best, box = f_map, (b["x"], b["y"], b["w"], b["h"])
            else:
                # the object is largest on screen shortly after it appears (the camera zooms out afterwards)
                f_best = min(f_map, int(b.get("appears_frame", f_map)) + 9)
                z, tx, ty = _cam(keys, f_best)
                w_, h_ = b["world"]["w"] * z, b["world"]["h"] * z
                box = (z * b["world"]["cx"] + tx - w_ / 2, z * b["world"]["cy"] + ty - h_ / 2, w_, h_)
            wanted.setdefault(f_best, []).append((b["id"], box))
        index = []
        for f, img in video.get_many(sorted(wanted)).items():
            for bid, (x, y, w_, h_) in wanted[f]:
                x0, y0 = int(max(0, round(x - 2))), int(max(0, round(y - 2)))
                x1, y1 = int(min(video.w, round(x + w_ + 2))), int(min(video.h, round(y + h_ + 2)))
                if x1 - x0 < 6 or y1 - y0 < 6:
                    continue
                name = f"n{bid:03d}.jpg"
                save_image(out / name, img[y0:y1, x0:x1])
                index.append({"id": bid, "file": name, "frame": f, "w": x1 - x0, "h": y1 - y0})
        save_json(out / "index.json", {"source_map": str(args.blobs), "items": index})
        print(f"{len(index)} thumbnails extracted → {out}")
        return 0

    if not args.rect:
        die("give --rect (or --blobs)")
    try:
        rx, ry, rw, rh = [float(v) for v in args.rect.split(",")]
    except ValueError:
        die("--rect expects x,y,w,h")

    # --- a single crop ---
    if args.still:
        f = int(round(parse_time(args.still, fps) * fps))
        z, tx, ty = _cam(keys, f)
        x0, y0 = int(round(z * rx + tx)), int(round(z * ry + ty))
        x1, y1 = int(round(z * (rx + rw) + tx)), int(round(z * (ry + rh) + ty))
        img = video.get(f)[max(0, y0):y1, max(0, x0):x1]
        path = save_image(out_root / f"{args.name}.png", img)
        print(f"crop f{f:04d} {img.shape[1]}×{img.shape[0]} → {path}")
        return 0

    # --- straightened image sequence ---
    fa = int(round(parse_time(args.t0, fps) * fps)) if args.t0 else 0
    fb = int(round(parse_time(args.t1, fps) * fps)) if args.t1 else video.n - 1
    ow = int(args.width) // 2 * 2
    oh = int(round(ow * rh / rw)) // 2 * 2
    out = out_root / args.name
    out.mkdir(parents=True, exist_ok=True)
    canvas = None
    rows = []
    for f, img in video.frames(fa, fb + 1, max(1, args.every)):
        z, tx, ty = _cam(keys, f)
        sx, sy, sw, sh = z * rx + tx, z * ry + ty, z * rw, z * rh
        # output (u, v) → source (sx + u·sw/ow, sy + v·sh/oh)
        M = np.array([[sw / ow, 0, sx], [0, sh / oh, sy]], dtype=np.float64)
        interp = cv2.INTER_AREA if sw > ow else cv2.INTER_CUBIC
        warped = cv2.warpAffine(img, M, (ow, oh), flags=interp | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
        valid = cv2.warpAffine(np.full(img.shape[:2], 255, np.uint8), M, (ow, oh), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP,
                               borderMode=cv2.BORDER_CONSTANT, borderValue=0) > 0
        vis = float(valid.mean())
        if canvas is None:
            canvas = warped.copy()
        else:
            canvas[valid] = warped[valid]  # what leaves the frame keeps its last known image
        save_image(out / f"f{f:04d}.jpg", _matte(canvas, min(args.thin * ow / max(1.0, sw), min(ow, oh) / 3.5) if args.thin else 0) if args.matte else canvas, quality=88)
        rows.append({"frame": f, "visible": round(vis, 3), "source_width_px": round(sw, 1)})
    save_json(out / "index.json", {"name": args.name, "rect": [rx, ry, rw, rh], "campath": args.campath, "size": [ow, oh], "fps": fps / max(1, args.every),
                                   "note": "one image per video frame, named by its number; `visible` = share of the frame actually on screen "
                                           "(the rest keeps the last known image); `source_width_px` = width of the frame on screen, hence the real resolution",
                                   "frames": rows})
    full = sum(1 for r in rows if r["visible"] > 0.98)
    print(f"{len(rows)} images {ow}×{oh} (f{fa:04d} → f{fb:04d}) · frame fully visible on {full} · → {out}")
    return 0
