"""`capy dots`: tracks small colored objects in flight, frame by frame (coins, particles, sparks).

Small fast objects are what a reproduction gets wrong last: they get described ("three coins follow the
dotted line") instead of surveyed, and their start, their count and their path end up off by one to three
frames. This command gives their position on every frame, in world space if the camera moves, leaving out
fixed elements of the same color.
"""
from __future__ import annotations

from .common import Workdir, add_workdir, die, load_json, parse_time, rgb_of_hex, save_json


def register(sub):
    p = sub.add_parser("dots", help="small colored objects in flight, frame by frame: position, size, count → probes/")
    add_workdir(p)
    p.add_argument("--from", dest="t0", required=True, help="start (seconds, m:ss or f<frame>)")
    p.add_argument("--to", dest="t1", required=True, help="end (inclusive)")
    p.add_argument("--color", help="color of the objects (#rrggbb); default: the accent from data/color.json")
    p.add_argument("--tolerance", type=float, default=70.0, help="accepted color gap (0-255, default 70)")
    p.add_argument("--exclude", action="append", default=[], help="zone x,y,w,h of a fixed element of the same color to ignore (repeatable); in world space if --campath")
    p.add_argument("--campath", help="campath_*.json file: zones and positions in world space")
    p.add_argument("--min-area", type=int, default=60, help="minimum on-screen area, in pixels (default 60)")
    p.add_argument("--max-area", type=int, default=9000, help="maximum on-screen area, in pixels (default 9000)")
    p.add_argument("--name", default="objects", help="name of the output file")
    p.set_defaults(func=cmd_dots)


def cmd_dots(args):
    import cv2
    import numpy as np

    from .cmd_glow import _cam

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    fa, fb = int(round(parse_time(args.t0, fps) * fps)), min(video.n - 1, int(round(parse_time(args.t1, fps) * fps)))
    color = args.color
    if not color:
        col = wd.load_data("color", required=False) or {}
        acc = (col.get("global") or {}).get("accents") or col.get("accents") or []
        color = (acc[0].get("hex") if acc and isinstance(acc[0], dict) else acc[0]) if acc else None
    if not color:
        die("give --color (no known accent in data/color.json)")
    target = np.array(rgb_of_hex(color), dtype=np.float32)[::-1]  # BGR
    try:
        zones = [tuple(float(v) for v in z.split(",")) for z in args.exclude]
        assert all(len(z) == 4 for z in zones)
    except Exception:
        die("--exclude expects x,y,w,h")
    keys = load_json(args.campath if "/" in args.campath else wd.probes_dir / args.campath)["keyframes"] if args.campath else None
    rows = []
    for f, img in video.frames(fa, fb + 1, 1):
        z, tx, ty = _cam(keys, f)
        m = (np.abs(img.astype(np.float32) - target).max(axis=2) < args.tolerance).astype(np.uint8)
        for (x, y, w, h) in zones:
            x0, y0, x1, y1 = int(z * x + tx), int(z * y + ty), int(z * (x + w) + tx), int(z * (y + h) + ty)
            m[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = 0
        n, _, st, cen = cv2.connectedComponentsWithStats(m, 8)
        objs = []
        for j in range(1, n):
            a = int(st[j, cv2.CC_STAT_AREA])
            if args.min_area <= a <= args.max_area:
                objs.append({"x": round((cen[j][0] - tx) / z, 1), "y": round((cen[j][1] - ty) / z, 1),
                             "w": round(st[j, cv2.CC_STAT_WIDTH] / z, 1), "h": round(st[j, cv2.CC_STAT_HEIGHT] / z, 1), "area_px": a})
        rows.append({"frame": f, "objects": sorted(objs, key=lambda o: (o["x"], o["y"]))})
    path = save_json(wd.probes_dir / f"dots_{args.name}.json", {
        "name": args.name, "color": color, "campath": args.campath, "exclude": zones,
        "note": "center and size of each small object of the given color, outside excluded zones; a width much smaller than the height "
                "signals an object seen edge-on (a spinning coin), a blob bigger than the object a flash or a glow",
        "frames": rows})
    print(f"{color} objects in flight, f{fa:04d} → f{fb:04d}" + (" (world space)" if keys else "") + " — frame: (x, y, width×height)")
    for r in rows:
        print(f"  f{r['frame']:04d}: " + ("  ".join(f"({o['x']:.0f}, {o['y']:.0f}, {o['w']:.0f}×{o['h']:.0f})" for o in r["objects"]) or "—"))
    counts = [len(r["objects"]) for r in rows]
    first = next((r["frame"] for r in rows if r["objects"]), None)
    last = next((r["frame"] for r in reversed(rows) if r["objects"]), None)
    print(f"  first object at f{first}, last at f{last}, up to {max(counts) if counts else 0} at once")
    print(f"→ {path}")
    return 0
