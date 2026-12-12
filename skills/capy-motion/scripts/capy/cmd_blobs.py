"""`capy blobs`: a map of everything that stands out from the background on a frame — even small, blurred or tilted.

`capy layout` looks for sharp blocks; here we want the full inventory of a scatter of objects (constellation of
thumbnails, cloud of icons, crowd): position, size, mean color of each, and — with `--since` — the frame
where it appears. With `--world`, positions are given in the world space of a camera path,
so they can be used directly to rebuild the scene.
"""
from __future__ import annotations

import math

from .common import Workdir, add_workdir, color_name, die, hex_of, load_json, parse_box, parse_time, save_image, save_json


def register(sub):
    p = sub.add_parser("blobs", help="map of the objects that stand out from the background (position, size, color, frame of appearance) → probes/")
    add_workdir(p)
    p.add_argument("--t", required=True, help="reference frame of the map (seconds, m:ss or f<frame>)")
    p.add_argument("--delta", type=float, default=16.0, help="gap from the background (0-255) for a pixel to count (default 16)")
    p.add_argument("--min-area", type=int, default=80, help="minimum area of an object in pixels (default 80)")
    p.add_argument("--thin", type=int, default=3, help="erases what is thinner than N pixels; raise to 7-9 to separate objects joined by threads (default 3)")
    p.add_argument("--exclude", action="append", default=[], help="zone x,y,w,h to ignore on the reference frame (repeatable)")
    p.add_argument("--world", help="`campath_*.json` file: also gives the positions in its world space")
    p.add_argument("--since", help="goes back to this time to date the appearance of each object (needs --world if the camera moves)")
    p.add_argument("--every", type=int, default=3, help="step of the appearance search, in frames (default 3)")
    p.set_defaults(func=cmd_blobs)


def _mask(img, delta, thin: int = 3):
    import cv2
    import numpy as np

    rgb = img[:, :, ::-1].astype(np.int16)
    border = np.concatenate([rgb[:6].reshape(-1, 3), rgb[-6:].reshape(-1, 3), rgb[:, :6].reshape(-1, 3), rgb[:, -6:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    m = (np.abs(rgb - bg).max(axis=2) > delta).astype(np.uint8)
    # opening: erases grain and everything thinner than `thin` pixels (connecting lines, narrow glows),
    # which separates neighboring objects joined by a thread
    k = max(3, int(thin) | 1)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))
    if k <= 3:
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    return m


def _cam_at(keys, frame):
    """Camera (zoom, tx, ty) at a frame, interpolated between the keys of a campath file."""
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


def cmd_blobs(args):
    import cv2
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    f0 = int(round(parse_time(args.t, fps) * fps))
    img = video.get(f0)
    if img is None:
        die("frame out of range")
    mask = _mask(img, args.delta, args.thin)
    for spec in args.exclude:
        x, y, w, h = parse_box(spec, video.w, video.h)
        mask[max(0, y):y + h, max(0, x):x + w] = 0
    keys = None
    if args.world:
        cp = load_json(args.world if "/" in args.world else wd.probes_dir / args.world)
        keys = cp["keyframes"]
    num, lab, st, cen = cv2.connectedComponentsWithStats(mask, 8)
    rgb = img[:, :, ::-1].astype(np.float64)
    items = []
    for j in range(1, num):
        x, y, w, h, area = st[j]
        if area < args.min_area:
            continue
        px = rgb[lab == j]
        mean = px.mean(axis=0)
        mx, mn = px.max(axis=1), px.min(axis=1)
        sat = float(((mx - mn) / (mx + 1)).mean())
        lime = float(((px[:, 1] > 150) & (px[:, 0] > 120) & (px[:, 2] < 110)).mean())
        kind = "vivid accent" if lime > 0.35 else "gray (box, text)" if sat < 0.12 else "image"
        it = {"x": int(x), "y": int(y), "w": int(w), "h": int(h), "cx": float(cen[j][0]), "cy": float(cen[j][1]), "area_px": int(area),
              "color": hex_of(mean), "color_name": color_name(mean), "kind": kind, "texture": float(px.std(axis=0).mean())}
        if keys:
            z, tx, ty = _cam_at(keys, f0)
            it["world"] = {"cx": round((it["cx"] - tx) / z, 1), "cy": round((it["cy"] - ty) / z, 1), "w": round(w / z, 1), "h": round(h / z, 1)}
        items.append(it)

    # appearance: go back in time and look, at the spot of each object, since when something has been there
    if args.since:
        fs = int(round(parse_time(args.since, fps) * fps))
        frames = list(range(fs, f0, max(1, args.every)))
        present = {f: None for f in frames}
        for f, im in video.get_many(frames).items():
            present[f] = _mask(im, args.delta, args.thin)
        z0, tx0, ty0 = _cam_at(keys, f0) if keys else (1.0, 0.0, 0.0)
        for it in items:
            wx, wy = (it["cx"] - tx0) / z0, (it["cy"] - ty0) / z0
            first = f0
            for f in reversed(frames):
                m = present.get(f)
                if m is None:
                    continue
                z, tx, ty = _cam_at(keys, f) if keys else (1.0, 0.0, 0.0)
                sx, sy = int(round(z * wx + tx)), int(round(z * wy + ty))
                if not (0 <= sx < video.w and 0 <= sy < video.h):
                    break  # out of frame: unknown, stop here
                # look at the object's whole footprint, not only its center: an image dark in the middle
                # (a night thumbnail) stands out from the background only in places
                hw = max(3, int(round(it["w"] / z0 * z / 2)))
                hh = max(3, int(round(it["h"] / z0 * z / 2)))
                if m[max(0, sy - hh):sy + hh + 1, max(0, sx - hw):sx + hw + 1].mean() < 0.2:
                    break
                first = f
            it["appears_frame"] = int(first)
            it["appears_by"] = "enters the frame or already there" if first == frames[0] else "appears"
    items.sort(key=lambda it: (it.get("appears_frame", 0), it["cy"], it["cx"]))
    for k, it in enumerate(items, 1):
        it["id"] = k

    vis = img.copy()
    for it in items:
        col = (33, 250, 214) if it["kind"] == "vivid accent" else (200, 200, 200) if it["kind"].startswith("gray") else (255, 120, 255)
        cv2.rectangle(vis, (it["x"], it["y"]), (it["x"] + it["w"], it["y"] + it["h"]), col, 1)
    name = f"blobs_f{f0:04d}"
    path = save_image(wd.probes_dir / f"{name}.png", vis)
    save_json(wd.probes_dir / f"{name}.json", {"frame": f0, "delta": args.delta, "min_area": args.min_area, "world": args.world, "blobs": items})
    kinds = {}
    for it in items:
        kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
    print(f"frame f{f0:04d} · {len(items)} objects: " + ", ".join(f"{n} × {k}" for k, n in kinds.items()))
    if args.since:
        hist = {}
        for it in items:
            hist[it["appears_frame"]] = hist.get(it["appears_frame"], 0) + 1
        run = 0
        print("  objects present over time: " + " · ".join(f"f{f}: {(run := run + hist[f])}" for f in sorted(hist)))
    print(f"→ {wd.probes_dir / (name + '.json')}\n→ {path}  (pink = image, gray = box or text, green = vivid accent)")
    return 0
