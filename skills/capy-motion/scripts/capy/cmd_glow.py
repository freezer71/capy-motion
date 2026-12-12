"""`capy glow` and `capy bands`: what the global notes do not see — glows and animated backgrounds.

Is a glow around an element permanent, or is it a flash of a few frames at a precise moment?
Is the background fixed, or do bands of light cross it? Two classic mistakes of a reproduction
blueprint: writing "lime halo" where there is a 14-frame flash, and "gradient background" where two bands
sweep the screen. These two commands give the answer frame by frame.
"""
from __future__ import annotations

import math

from .common import Workdir, add_workdir, die, hex_of, load_json, parse_time, save_json


def register(sub):
    p = sub.add_parser("glow", help="glow around an element, frame by frame: permanent or flash, color, reach → probes/")
    add_workdir(p)
    p.add_argument("--rect", required=True, help="frame x,y,w,h of the element: in screen pixels, or in world space if --campath is given")
    p.add_argument("--campath", help="campath_*.json file: the frame is tracked through the camera moves")
    p.add_argument("--from", dest="t0", help="start (seconds, m:ss or f<frame>)")
    p.add_argument("--to", dest="t1", help="end (inclusive)")
    p.add_argument("--every", type=int, default=1, help="one frame in N (default 1)")
    p.add_argument("--near", default="4,16", help="band measured outside the frame: from A to B px from the edge, in the frame's unit (default 4,16)")
    p.add_argument("--name", default="element", help="name of the output files")
    p.set_defaults(func=cmd_glow)

    p = sub.add_parser("bands", help="bands of light that cross the background: position, strength, width, tilt, frame by frame → probes/")
    add_workdir(p)
    p.add_argument("--from", dest="t0", help="start (seconds, m:ss or f<frame>)")
    p.add_argument("--to", dest="t1", help="end (inclusive)")
    p.add_argument("--every", type=int, default=2, help="one frame in N (default 2)")
    p.add_argument("--strips", default="20-110,970-1060", help="two horizontal strips without content, \"y0-y1,y0-y1\" in pixels (default: top and bottom of a 1080p)")
    p.add_argument("--name", default="background", help="name of the output files")
    p.set_defaults(func=cmd_bands)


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


def _range(args, wd, video):
    fps = wd.fps
    fa = int(round(parse_time(args.t0, fps) * fps)) if args.t0 else 0
    fb = int(round(parse_time(args.t1, fps) * fps)) if args.t1 else video.n - 1
    return fa, min(fb, video.n - 1)


def cmd_glow(args):
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    keys = load_json(args.campath if "/" in args.campath else wd.probes_dir / args.campath)["keyframes"] if args.campath else None
    try:
        rx, ry, rw, rh = [float(v) for v in args.rect.split(",")]
        d0, d1 = [float(v) for v in args.near.split(",")]
    except ValueError:
        die("--rect expects x,y,w,h and --near expects A,B")
    fa, fb = _range(args, wd, video)

    def bands(off0, off1):
        # four bands outside the frame (below, above, left, right), shortened to avoid the corners
        m = min(rw, rh) * 0.2
        return {"below": (rx + m, ry + rh + off0, rw - 2 * m, off1 - off0), "above": (rx + m, ry - off1, rw - 2 * m, off1 - off0),
                "left": (rx - off1, ry + m, off1 - off0, rh - 2 * m), "right": (rx + rw + off0, ry + m, off1 - off0, rh - 2 * m)}

    near, far = bands(d0, d1), bands(d1 * 2.5, d1 * 2.5 + (d1 - d0) * 1.5)
    rows = []
    for f, img in video.frames(fa, fb + 1, max(1, args.every)):
        z, tx, ty = _cam(keys, f)

        def mean(rc):
            x, y, w, h = rc
            x0, y0, x1, y1 = int(round(z * x + tx)), int(round(z * y + ty)), int(round(z * (x + w) + tx)), int(round(z * (y + h) + ty))
            if x0 < 0 or y0 < 0 or x1 > video.w or y1 > video.h or x1 - x0 < 2 or y1 - y0 < 1:
                return None
            return img[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0)[::-1]
        sides = {k: mean(rc) for k, rc in near.items()}
        ok = {k: v for k, v in sides.items() if v is not None}
        if not ok:
            rows.append({"frame": f, "visible": False})
            continue
        chroma = {k: float(v.max() - v.min()) for k, v in ok.items()}
        # the median of the sides rules out what passes on one side only (an object brushing past the element)
        order = sorted(ok, key=lambda k: chroma[k])
        mid = order[(len(order) - 1) // 2]
        fars = [v for v in (mean(rc) for rc in far.values()) if v is not None]
        farc = np.median(np.array(fars), axis=0) if fars else None
        rows.append({"frame": f, "visible": True, "chroma": round(chroma[mid], 1), "level": round(float(ok[mid].mean()), 1), "color": hex_of(ok[mid]),
                     "far_color": hex_of(farc) if farc is not None else None, "far_chroma": round(float(farc.max() - farc.min()), 1) if farc is not None else None,
                     "sides": {k: round(c, 1) for k, c in chroma.items()}})
    vis = [r for r in rows if r["visible"]]
    if not vis:
        die("the zone around the element is never fully on screen over this range")
    ch = np.array([r["chroma"] for r in vis])
    rest = float(np.median(ch))
    thr = rest + max(6.0, 4.0 * float(np.median(np.abs(ch - rest))))
    flashes, cur = [], None
    for r in vis:
        if r["chroma"] > thr:
            if cur is None or r["frame"] - cur["end"] > 2 * max(1, args.every):
                cur = {"start": r["frame"], "end": r["frame"], "peak_frame": r["frame"], "peak_chroma": r["chroma"], "peak_color": r["color"], "peak_far_color": r["far_color"]}
                flashes.append(cur)
            cur["end"] = r["frame"]
            if r["chroma"] > cur["peak_chroma"]:
                cur.update(peak_frame=r["frame"], peak_chroma=r["chroma"], peak_color=r["color"], peak_far_color=r["far_color"])
    rest_rows = [r for r in vis if r["chroma"] <= thr]
    rest_color = hex_of(np.median(np.array([[int(r["color"][i:i + 2], 16) for i in (1, 3, 5)] for r in rest_rows]), axis=0)) if rest_rows else None
    kind = ("no glow at rest" if rest < 4 else "faint permanent glow" if rest < 12 else "clear permanent glow")
    out = {"name": args.name, "rect": [rx, ry, rw, rh], "campath": args.campath, "near_band": [d0, d1], "rest_chroma": round(rest, 1), "rest_color": rest_color,
           "verdict": kind, "flashes": flashes,
           "note": "chroma = gap between the strongest and the weakest of the three color channels (0 = neutral gray) in a band just outside the frame; "
                   "far_color = same measurement 2.5 times farther, for the reach of the glow",
           "frames": rows}
    path = save_json(wd.probes_dir / f"glow_{args.name}.json", out)
    print(f"glow around \"{args.name}\" (f{fa:04d} → f{fb:04d}, visible on {len(vis)}/{len(rows)} frames): {kind} — at rest chroma {rest:.0f}, color {rest_color}")
    for fl in flashes:
        print(f"  flash f{fl['start']} → f{fl['end']} ({fl['end'] - fl['start'] + 1} frames), peak at f{fl['peak_frame']}: chroma {fl['peak_chroma']:.0f}, "
              f"{fl['peak_color']} near the edge, {fl['peak_far_color']} farther out")
    if not flashes:
        print("  no flash")
    print("  frame:chroma  " + " ".join(f"{r['frame']}:{r['chroma']:.0f}" if r["visible"] else f"{r['frame']}:–" for r in rows[:: max(1, len(rows) // 90)]))
    print(f"→ {path}")
    return 0


def cmd_bands(args):
    import cv2
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    fa, fb = _range(args, wd, video)
    try:
        strips = [tuple(int(v) for v in s.split("-")) for s in args.strips.split(",")]
        assert len(strips) == 2
    except Exception:
        die("--strips expects two strips \"y0-y1,y0-y1\"")

    def peak(p):
        k = int(p.argmax())
        base = float(np.percentile(p, 10))
        half = base + (p[k] - base) / 2
        a = k
        while a > 0 and p[a] > half:
            a -= 1
        b = k
        while b < len(p) - 1 and p[b] > half:
            b += 1
        return k, float(p[k]), b - a, float(p[k] - base)

    rows = []
    for f, img in video.frames(fa, fb + 1, max(1, args.every)):
        row = {"frame": f}
        per = []
        for (y0, y1) in strips:
            s = img[y0:y1].astype(np.float32)
            chroma = cv2.GaussianBlur((s.max(axis=2) - s.min(axis=2)).mean(axis=0).reshape(1, -1), (0, 0), 8).ravel()
            lum = cv2.GaussianBlur(s.mean(axis=(0, 2)).reshape(1, -1), (0, 0), 12).ravel()
            per.append((peak(chroma), peak(lum)))
        ym = [(a + b) / 2 for a, b in strips]
        for name, idx, min_contrast in (("colored", 0, 5.0), ("light", 1, 4.0)):
            (xt, vt, wt, ct), (xb, vb, wb, cb) = per[0][idx], per[1][idx]
            d = {"x_top": xt, "x_bottom": xb, "strength": round((vt + vb) / 2, 1), "fwhm": round((wt + wb) / 2), "present": bool(ct > min_contrast and cb > min_contrast)}
            if d["present"]:
                d["x_mid"] = round((xt + xb) / 2)
                d["angle_deg"] = round(math.degrees(math.atan2(xt - xb, ym[1] - ym[0])), 1)
            row[name] = d
        rows.append(row)
    path = save_json(wd.probes_dir / f"bands_{args.name}.json", {
        "name": args.name, "strips": strips,
        "note": "colored = colored band (chroma), light = light band (luminance), measured in two strips without content; x_mid = position at mid-height; "
                "angle_deg > 0: the top leans right; fwhm = width at half maximum, measured horizontally; strength = value at the core (0-255). "
                "A band whose x_mid changes from frame to frame sweeps the screen: give the table to the blueprint, not \"gradient background\".",
        "frames": rows})
    print(f"background bands f{fa:04d} → f{fb:04d} (strips y{strips[0][0]}-{strips[0][1]} and y{strips[1][0]}-{strips[1][1]})")
    print("  frame │ colored: x mid-height, strength, width, angle │ light: x mid-height, level, width, angle")
    step = max(1, len(rows) // 40)
    for r in rows[::step]:
        def fmt(d):
            return f"x {d['x_mid']:>5} · {d['strength']:>5.0f} · w {d['fwhm']:>4} · {d['angle_deg']:>5.1f}°" if d["present"] else "—" + " " * 33
        print(f"  f{r['frame']:04d} │ {fmt(r['colored'])} │ {fmt(r['light'])}")
    for name, label in (("colored", "colored band"), ("light", "light band")):
        xs = [(r["frame"], r[name]["x_mid"]) for r in rows if r[name]["present"]]
        if len(xs) >= 4:
            travel = xs[-1][1] - xs[0][1]
            verdict = "still" if abs(travel) < 40 else f"sweeps the screen to the {'right' if travel > 0 else 'left'} ({travel:+d} px from f{xs[0][0]} to f{xs[-1][0]})"
            print(f"  {label}: {verdict}")
    print(f"→ {path}")
    return 0
