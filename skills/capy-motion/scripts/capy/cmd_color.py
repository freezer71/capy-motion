"""Color and measurement: palettes, grading, color picker, profile along a line, measurement of an element, inventory of blocks.

- `capy color`   : global and per-segment palette, accent colors, background, light/contrast/saturation, grain, vignetting.
- `capy pick`    : exact color of a point or an area.
- `capy profile` : values along a line (edges, stroke thicknesses, gradient stops, extent of a glow).
- `capy measure` : from a point placed inside an element, its box, corner radius, fill, outline, glow.
- `capy layout`  : automatic inventory of the blocks of a frame (numbered boxes).
"""
from __future__ import annotations

import math

from .common import (Workdir, add_workdir, color_name, die, hex_of, info, make_sheet, oklab_to_srgb, parse_box, parse_time,
                     save_image, save_json, srgb_to_oklab, tc, ui_font)


def register(sub):
    p = sub.add_parser("color", help="palettes, accents, background, grading, grain, vignetting → data/color.json + viz/palette.png")
    add_workdir(p)
    p.add_argument("--k", type=int, default=6, help="number of dominant colors per palette (default 6)")
    p.add_argument("--sample-fps", type=float, default=4.0, help="frames analyzed per second (default 4)")
    p.set_defaults(func=cmd_color)

    p = sub.add_parser("pick", help="color picker: color of one or more points, or dominant colors of an area")
    add_workdir(p)
    p.add_argument("--t", required=True, help="time (seconds, m:ss or f<frame>)")
    p.add_argument("--xy", action="append", default=[], help="point x,y in pixels (repeatable)")
    p.add_argument("--radius", type=int, default=2, help="averaging radius around the point (default 2 → 5×5 square)")
    p.add_argument("--box", help="area x,y,w,h: gives its dominant colors")
    p.add_argument("--k", type=int, default=4)
    p.set_defaults(func=cmd_pick)

    p = sub.add_parser("profile", help="profile along a line: edges, thicknesses, gradients, glows → probes/")
    add_workdir(p)
    p.add_argument("--t", required=True)
    p.add_argument("--line", required=True, help="x1,y1,x2,y2 in pixels")
    p.add_argument("--edge", type=float, default=10.0, help="jump (0-255) from which an edge is counted (default 10)")
    p.set_defaults(func=cmd_profile)

    p = sub.add_parser("measure", help="measures an element from a point placed inside it: box, radius, fill, outline, glow")
    add_workdir(p)
    p.add_argument("--t", required=True)
    p.add_argument("--seed", required=True, action="append", help="point x,y placed in a flat area of the element (repeatable)")
    p.add_argument("--tol", type=float, default=14.0, help="color tolerance around the point (default 14)")
    p.set_defaults(func=cmd_measure)

    p = sub.add_parser("layout", help="automatic inventory of the blocks of a frame: numbered boxes, colors, radii → probes/")
    add_workdir(p)
    p.add_argument("--t", required=True)
    p.add_argument("--crop", help="area x,y,w,h to inventory")
    p.add_argument("--min-area", type=float, default=0.0008, help="minimum area of a block, as a share of the frame (default 0.0008)")
    p.add_argument("--delta", type=float, default=10.0, help="gap from the background (0-255) for a pixel to belong to a block (default 10)")
    p.add_argument("--max", type=int, default=90, help="maximum number of blocks listed (default 90)")
    p.set_defaults(func=cmd_layout)


# --------------------------------------------------------------------------
# Palettes
# --------------------------------------------------------------------------


def _palette(pixels_rgb, k: int, seed: int = 0):
    """Dominant colors by k-means in OKLab (perceptually uniform)."""
    import numpy as np
    from sklearn.cluster import KMeans

    px = np.asarray(pixels_rgb, dtype=np.float64).reshape(-1, 3)
    if len(px) > 60000:
        rng = np.random.default_rng(seed)
        px = px[rng.choice(len(px), 60000, replace=False)]
    lab = srgb_to_oklab(px)
    k = max(1, min(k, len(np.unique(px.round(), axis=0))))
    km = KMeans(n_clusters=k, n_init=3, random_state=seed).fit(lab)
    counts = np.bincount(km.labels_, minlength=k).astype(np.float64)
    order = np.argsort(-counts)
    out = []
    for j in order:
        rgb = oklab_to_srgb(km.cluster_centers_[j])
        L, a, b = km.cluster_centers_[j]
        out.append({"hex": hex_of(rgb), "share": float(counts[j] / counts.sum()), "name": color_name(rgb),
                    "lightness": float(L), "chroma": float(math.hypot(a, b))})
    return out


def _accents(pixels_rgb, max_n: int = 4):
    """Vivid colors, even rare ones: grouped by hue. Often 2% of the pixels and 100% of the identity."""
    import numpy as np
    from sklearn.cluster import KMeans

    px = np.asarray(pixels_rgb, dtype=np.float64).reshape(-1, 3)
    lab = srgb_to_oklab(px)
    chroma = np.hypot(lab[:, 1], lab[:, 2])
    vivid = (chroma > 0.09) & (lab[:, 0] > 0.25)
    total = len(px)
    if vivid.sum() < max(30, 0.0005 * total):
        return []
    sel_lab, sel_px = lab[vivid], px[vivid]
    if len(sel_lab) > 40000:
        idx = np.random.default_rng(0).choice(len(sel_lab), 40000, replace=False)
        sel_lab, sel_px = sel_lab[idx], sel_px[idx]
    sel_ch = np.hypot(sel_lab[:, 1], sel_lab[:, 2])
    feats = np.stack([sel_lab[:, 1] / sel_ch, sel_lab[:, 2] / sel_ch], axis=1)  # hue direction, independent of saturation
    k = min(max_n, len(sel_lab))
    km = KMeans(n_clusters=k, n_init=3, random_state=0).fit(feats)
    out = []
    for j in range(k):
        m = km.labels_ == j
        if m.sum() < max(20, 0.02 * len(sel_lab)):
            continue
        # representative color: the most saturated part of the group (the core of the accent, not its blended edges)
        ch = np.hypot(sel_lab[m][:, 1], sel_lab[m][:, 2])
        core = sel_lab[m][ch >= np.percentile(ch, 70)]
        rgb = oklab_to_srgb(np.median(core, axis=0))
        out.append({"hex": hex_of(rgb), "share_of_frame": float(vivid.mean() * m.mean()), "name": color_name(rgb),
                    "hue_deg": float((math.degrees(math.atan2(np.median(core[:, 2]), np.median(core[:, 1]))) + 360) % 360),
                    "chroma": float(np.median(ch))})
    # merges neighboring hues
    out.sort(key=lambda c: -c["share_of_frame"])
    merged = []
    for c in out:
        for mcol in merged:
            dh = abs(c["hue_deg"] - mcol["hue_deg"])
            if min(dh, 360 - dh) < 18:
                mcol["share_of_frame"] += c["share_of_frame"]
                break
        else:
            merged.append(c)
    return merged


def _noise_sigma(gray):
    """Standard deviation of the spatial noise (Immerkær's method): grain or compression noise."""
    import numpy as np
    from scipy.signal import convolve2d

    k = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], dtype=np.float64)
    h, w = gray.shape
    conv = convolve2d(gray.astype(np.float64), k, mode="valid")
    return float(np.sqrt(np.pi / 2) * np.abs(conv).sum() / (6 * (w - 2) * (h - 2)))


def cmd_color(args):
    import cv2
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    shots = wd.load_data("shots", required=False)
    segments = (shots or {}).get("segments") or [{"id": 1, "start_frame": 0, "end_frame": video.n - 1, "t0": 0.0, "t1": video.n / fps}]
    step = max(1, int(round(fps / args.sample_fps)))
    info("sampling colors…")
    frames_small, frame_idx = [], []
    per_frame_mean = np.zeros((video.n, 3))
    last = 0
    for i, img in video.frames(width=192):
        per_frame_mean[i] = img.reshape(-1, 3).mean(axis=0)[::-1]
        last = i
        if i % step == 0:
            frames_small.append(img[:, :, ::-1].copy())  # RGB
            frame_idx.append(i)
    per_frame_mean = per_frame_mean[: last + 1]
    frame_idx = np.array(frame_idx)
    stack = np.stack(frames_small)  # (N, h, w, 3) RGB
    all_px = stack.reshape(-1, 3)

    def stats(px):
        lab = srgb_to_oklab(px.astype(np.float64))
        L = lab[:, 0]
        chroma = np.hypot(lab[:, 1], lab[:, 2])
        luma = (0.2126 * px[:, 0] + 0.7152 * px[:, 1] + 0.0722 * px[:, 2])
        warm = float(np.average(lab[:, 2], weights=chroma + 1e-6))  # blue(-) / yellow(+) axis weighted by saturation
        tint = float(np.average(lab[:, 1], weights=chroma + 1e-6))  # green(-) / magenta(+) axis
        return {
            "luma_mean": float(luma.mean()), "luma_p01": float(np.percentile(luma, 1)), "luma_p50": float(np.percentile(luma, 50)),
            "luma_p99": float(np.percentile(luma, 99)), "contrast_p95_p05": float(np.percentile(luma, 95) - np.percentile(luma, 5)),
            "dark_share": float((luma < 26).mean()), "bright_share": float((luma > 230).mean()),
            "chroma_mean": float(chroma.mean()), "vivid_share": float((chroma > 0.09).mean()),
            "warm_cool": warm, "green_magenta": tint, "lightness_mean": float(L.mean()),
        }

    def verdict(st):
        key = "dark (low-key)" if st["luma_p50"] < 50 else "bright (high-key)" if st["luma_p50"] > 170 else "medium"
        sat = "near monochrome with accents" if st["chroma_mean"] < 0.03 and st["vivid_share"] > 0.002 else "desaturated" if st["chroma_mean"] < 0.04 else "saturated" if st["chroma_mean"] > 0.10 else "moderate saturation"
        temp = "warm" if st["warm_cool"] > 0.02 else "cool" if st["warm_cool"] < -0.02 else "neutral"
        blacks = "deep blacks" if st["luma_p01"] < 8 else "lifted blacks (haze)" if st["luma_p01"] > 22 else "normal blacks"
        return f"{key} · {sat} · {temp} · {blacks}"

    glob = stats(all_px[:: max(1, len(all_px) // 400000)])
    palette = _palette(all_px, args.k)
    accents = _accents(all_px[:: max(1, len(all_px) // 300000)])

    # background: the most frequent color around the edge of the frame
    border = np.concatenate([stack[:, :6].reshape(-1, 3), stack[:, -6:].reshape(-1, 3), stack[:, :, :6].reshape(-1, 3), stack[:, :, -6:].reshape(-1, 3)])
    q = (border // 4).astype(np.int32)
    code = q[:, 0] * 4096 + q[:, 1] * 64 + q[:, 2]
    vals, counts = np.unique(code, return_counts=True)
    top = vals[np.argmax(counts)]
    bg = np.array([(top // 4096) * 4 + 2, ((top // 64) % 64) * 4 + 2, (top % 64) * 4 + 2])
    background = {"hex": hex_of(bg), "name": color_name(bg), "share_of_border": float(counts.max() / counts.sum())}

    seg_out = []
    for s in segments:
        m = (frame_idx >= s["start_frame"]) & (frame_idx <= s["end_frame"])
        if not m.any():
            m = np.zeros(len(frame_idx), bool)
            m[int(np.argmin(np.abs(frame_idx - (s["start_frame"] + s["end_frame"]) // 2)))] = True
        px = stack[m].reshape(-1, 3)
        st = stats(px[:: max(1, len(px) // 150000)])
        seg_out.append({"id": s["id"], "start_frame": s["start_frame"], "end_frame": s["end_frame"], "palette": _palette(px, args.k),
                        "accents": _accents(px[:: max(1, len(px) // 150000)]), "stats": st, "look": verdict(st)})

    # grain / noise: measured at full resolution on a few held frames
    cand = [h["settled_frame"] for h in (shots or {}).get("holds", [])][:6] or [int(video.n * f) for f in (0.2, 0.5, 0.8)]
    sig = []
    for f, img in video.get_many(cand).items():
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        sig.append(_noise_sigma(gray))
    sigma = float(np.median(sig)) if sig else 0.0
    grain = {"sigma": sigma, "verdict": "very clean image (no grain or barely measurable)" if sigma < 1.2 else "light grain / noise" if sigma < 3.0 else "pronounced grain",
             "note": "spatial measurement at full resolution; the platform's compression smooths the original grain"}

    # vignetting / radial gradient: mean brightness as a function of the distance to the center
    mean_img = stack.mean(axis=0)
    lum = 0.2126 * mean_img[..., 0] + 0.7152 * mean_img[..., 1] + 0.0722 * mean_img[..., 2]
    hh, ww = lum.shape
    yy, xx = np.mgrid[0:hh, 0:ww]
    r = np.hypot((xx - ww / 2) / (ww / 2), (yy - hh / 2) / (hh / 2)) / math.sqrt(2)
    radial = [float(lum[(r >= a) & (r < a + 0.1)].mean()) for a in np.arange(0, 1.0, 0.1)]
    vign_ratio = radial[-1] / (radial[0] + 1e-6)
    vignette = {"radial_luma_center_to_corner": radial, "corner_over_center": float(vign_ratio),
                "verdict": "edges clearly darker than the center (vignetting or radial gradient)" if vign_ratio < 0.6
                else "edges slightly darker" if vign_ratio < 0.85 else "no darkening of the edges",
                "note": "mean over the whole video: on a graphic background, it is the background's gradient that is measured"}

    out = {"global": {"palette": palette, "accents": accents, "background": background, "stats": glob, "look": verdict(glob)},
           "segments": seg_out, "grain": grain, "vignette": vignette,
           "per_frame_mean_color": [hex_of(c) for c in per_frame_mean]}
    wd.save_data("color", out)
    _draw_palette(wd, out, per_frame_mean, fps)

    print(f"overall look: {out['global']['look']}")
    print(f"background: {background['hex']} ({background['name']}, {100 * background['share_of_border']:.0f}% of the edge)")
    print("global palette:")
    for c in palette:
        print(f"  {c['hex']}  {100 * c['share']:5.1f}%  {c['name']}")
    if accents:
        print("accents (vivid colors, even rare ones):")
        for c in accents:
            print(f"  {c['hex']}  {100 * c['share_of_frame']:5.2f}% of the frame  {c['name']}  hue {c['hue_deg']:.0f}°")
    else:
        print("accents: none (no vivid color)")
    print(f"light: median {glob['luma_p50']:.0f}/255 · blacks {glob['luma_p01']:.0f} · whites {glob['luma_p99']:.0f} · {100 * glob['dark_share']:.0f}% very dark pixels")
    print(f"grain: {grain['verdict']} (σ = {sigma:.2f}) · edges: {vignette['verdict']} (corner/center = {vign_ratio:.2f})")
    print("per segment:")
    for s in seg_out:
        acc = " ".join(a["hex"] for a in s["accents"][:3]) or "—"
        print(f"  S{s['id']:<2} {' '.join(c['hex'] for c in s['palette'][:4])}  accents {acc}  · {s['look']}")
    print(f"→ {wd.rel(wd.data('color'))} · {wd.rel(wd.viz_dir / 'palette.png')} · {wd.rel(wd.viz_dir / 'color_barcode.png')}")
    return 0


def _draw_palette(wd, out, per_frame_mean, fps):
    import numpy as np
    from PIL import Image, ImageDraw

    from .common import rgb_of_hex

    font, small = ui_font(15), ui_font(12)
    rows = [("GLOBAL", out["global"]["palette"], out["global"]["accents"])] + [
        (f"S{s['id']}  f{s['start_frame']:04d}-f{s['end_frame']:04d}", s["palette"], s["accents"]) for s in out["segments"]]
    W, rh = 1600, 86
    im = Image.new("RGB", (W, 40 + rh * len(rows)), (18, 18, 18))
    d = ImageDraw.Draw(im)
    d.text((12, 10), "Palette (left: dominant colors, width = share of pixels · right: vivid accents)", fill=(230, 230, 230), font=font)
    for r, (label, pal, acc) in enumerate(rows):
        y = 40 + r * rh
        d.text((12, y + 28), label, fill=(210, 210, 210), font=small)
        x, bar_w = 210, 900
        for c in pal:
            w = max(46, int(bar_w * c["share"]))
            rgb = rgb_of_hex(c["hex"])
            d.rectangle([x, y + 6, x + w - 2, y + 56], fill=rgb, outline=(70, 70, 70))
            d.text((x + 2, y + 60), c["hex"], fill=(200, 200, 200), font=small)
            x += w
            if x > 210 + bar_w + 240:
                break
        x = 1290
        for c in acc[:4]:
            rgb = rgb_of_hex(c["hex"])
            d.rectangle([x, y + 6, x + 68, y + 56], fill=rgb, outline=(70, 70, 70))
            d.text((x, y + 60), c["hex"], fill=(200, 200, 200), font=small)
            x += 76
    save_image(wd.viz_dir / "palette.png", im)

    # barcode: mean color of each frame, from left to right
    n = len(per_frame_mean)
    bw = max(1, 1800 // n)
    bar = np.repeat(per_frame_mean[None, :, :], 150, axis=0)
    bar = np.repeat(bar, bw, axis=1).astype(np.uint8)
    im = Image.new("RGB", (bar.shape[1] + 20, 210), (18, 18, 18))
    im.paste(Image.fromarray(bar), (10, 30))
    d = ImageDraw.Draw(im)
    d.text((10, 8), "Color barcode: mean color of each frame (left = start)", fill=(230, 230, 230), font=small)
    sec = 0
    while sec * fps < n:
        x = 10 + int(sec * fps) * bw
        d.line([(x, 180), (x, 188)], fill=(200, 200, 200))
        d.text((x + 2, 190), f"{sec}s", fill=(200, 200, 200), font=small)
        sec += 1 if n / fps <= 40 else 5 if n / fps <= 200 else 30
    save_image(wd.viz_dir / "color_barcode.png", im)


# --------------------------------------------------------------------------
# Color picker
# --------------------------------------------------------------------------


def cmd_pick(args):
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    f = int(round(parse_time(args.t, wd.fps) * wd.fps))
    img = video.get(f)
    if img is None:
        die("frame out of range")
    rgb = img[:, :, ::-1]
    print(f"frame f{f:04d} ({tc(f / wd.fps)})")
    for xy in args.xy:
        try:
            x, y = [int(round(float(v))) for v in xy.split(",")]
        except ValueError:
            die("--xy expects x,y")
        r = args.radius
        patch = rgb[max(0, y - r): y + r + 1, max(0, x - r): x + r + 1].reshape(-1, 3)
        if not len(patch):
            die(f"point ({x},{y}) outside the frame")
        mean, spread = patch.mean(axis=0), patch.std(axis=0).max()
        lab = srgb_to_oklab(mean)
        print(f"  ({x},{y})  {hex_of(mean)}  rgb({mean[0]:.0f},{mean[1]:.0f},{mean[2]:.0f})  {color_name(mean)}  "
              f"lightness {lab[0]:.2f} · saturation {math.hypot(lab[1], lab[2]):.3f}" + (f"  [area not flat, spread {spread:.0f}]" if spread > 6 else ""))
    if args.box:
        x, y, w, h = parse_box(args.box, video.w, video.h)
        px = rgb[y:y + h, x:x + w].reshape(-1, 3)
        print(f"  area {x},{y},{w},{h} — dominant colors:")
        for c in _palette(px, args.k):
            print(f"    {c['hex']}  {100 * c['share']:5.1f}%  {c['name']}")
        for c in _accents(px):
            print(f"    accent {c['hex']}  {100 * c['share_of_frame']:5.2f}%  {c['name']}")
    if not args.xy and not args.box:
        die("give at least --xy or --box")
    return 0


# --------------------------------------------------------------------------
# Profile along a line
# --------------------------------------------------------------------------


def cmd_profile(args):
    import cv2
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    f = int(round(parse_time(args.t, wd.fps) * wd.fps))
    img = video.get(f)
    try:
        x1, y1, x2, y2 = [float(v) for v in args.line.split(",")]
    except ValueError:
        die("--line expects x1,y1,x2,y2")
    length = math.hypot(x2 - x1, y2 - y1)
    n = max(2, int(round(length)) + 1)
    xs, ys = np.linspace(x1, x2, n), np.linspace(y1, y2, n)
    samp = cv2.remap(img.astype(np.float32), xs.reshape(1, -1).astype(np.float32), ys.reshape(1, -1).astype(np.float32), cv2.INTER_LINEAR)[0][:, ::-1]
    luma = 0.2126 * samp[:, 0] + 0.7152 * samp[:, 1] + 0.0722 * samp[:, 2]
    # edges: color jumps, grouped when they follow each other (a softened edge spreads over 2-3 pixels)
    jump = np.abs(np.diff(samp, axis=0)).max(axis=1)
    edges, i = [], 0
    while i < len(jump):
        if jump[i] >= args.edge / 2:
            j = i
            while j + 1 < len(jump) and jump[j + 1] >= args.edge / 2:
                j += 1
            total = float(np.abs(samp[j + 1] - samp[i]).max())
            if total >= args.edge:
                pos = (i + j + 1) / 2.0
                edges.append({"pos": pos, "x": float(x1 + (x2 - x1) * pos / (n - 1)), "y": float(y1 + (y2 - y1) * pos / (n - 1)),
                              "width_px": j - i + 1, "from": hex_of(samp[max(0, i - 1)]), "to": hex_of(samp[min(n - 1, j + 2)]), "jump": total})
            i = j + 1
        else:
            i += 1
    spans = []
    marks = [0.0] + [e["pos"] for e in edges] + [float(n - 1)]
    for a, b in zip(marks, marks[1:]):
        ia, ib = int(math.ceil(a + 0.5)), int(math.floor(b - 0.5))
        if ib - ia < 0:
            continue
        seg = samp[ia:ib + 1]
        gradient = float(np.abs(seg[-1] - seg[0]).max()) if len(seg) > 3 else 0.0
        spans.append({"from_px": round(a, 1), "to_px": round(b, 1), "length_px": round(b - a, 1), "color": hex_of(np.median(seg, axis=0)),
                      "start_color": hex_of(seg[0]), "end_color": hex_of(seg[-1]), "gradient": gradient > 12})
    name = f"profile_f{f:04d}_{int(x1)}-{int(y1)}_{int(x2)}-{int(y2)}"
    fig, ax = plt.subplots(figsize=(15, 4.2), facecolor="#111")
    ax.set_facecolor("#111")
    d = np.arange(n)
    for ch, col in zip(range(3), ("#ff6b6b", "#7dff7d", "#6ba8ff")):
        ax.plot(d, samp[:, ch], color=col, lw=1.0, alpha=0.9)
    ax.plot(d, luma, color="#ffffff", lw=1.6, label="luminance")
    for e in edges:
        ax.axvline(e["pos"], color="#d6fa21", lw=0.8, alpha=0.7)
    ax.set_xlabel(f"distance along the line ({x1:.0f},{y1:.0f}) → ({x2:.0f},{y2:.0f}), in pixels · green lines = edges", color="#aaa")
    ax.set_ylim(-5, 260)
    ax.tick_params(colors="#aaa")
    ax.grid(color="#333", lw=0.5)
    for sp in ax.spines.values():
        sp.set_color("#444")
    fig.tight_layout()
    ppath = wd.probes_dir / f"{name}.png"
    fig.savefig(ppath, dpi=100, facecolor="#111")
    plt.close(fig)
    save_json(wd.probes_dir / f"{name}.json", {"frame": f, "line": [x1, y1, x2, y2], "edges": edges, "spans": spans,
                                               "samples_rgb": np.round(samp, 1), "luma": np.round(luma, 1)})
    print(f"frame f{f:04d} · line ({x1:.0f},{y1:.0f}) → ({x2:.0f},{y2:.0f}) · {n} px · {len(edges)} edge(s)")
    print("  spans (between two edges):")
    for s in spans[:60]:
        grad = f"  gradient {s['start_color']} → {s['end_color']}" if s["gradient"] else ""
        print(f"    {s['from_px']:7.1f} → {s['to_px']:7.1f}  ({s['length_px']:6.1f} px)  {s['color']}{grad}")
    print(f"→ {ppath}")
    return 0


# --------------------------------------------------------------------------
# Measurement of an element
# --------------------------------------------------------------------------


def _corner_radius(mask, x, y, w, h):
    """Corner radius: fits a circular arc on the edge's inset, line by line, at the four corners.

    Corners touching the edge of the frame are ignored (element cut by the frame: these are not its real corners).

    At depth d below the edge, a corner of radius r starts at r − √(2rd − d²) from the corner. Reading only the
    first line underestimates r by about √r: so r is fitted over a dozen lines and columns.
    """
    import numpy as np

    sub = mask[y:y + h, x:x + w].astype(bool)
    if sub.size == 0 or min(w, h) < 4:
        return 0.0
    rmax = min(w, h) / 2.0
    depths = np.arange(0, int(max(3, min(14, rmax))))
    dd = depths + 0.5
    cands = np.arange(0.0, rmax + 0.5, 0.5)
    ests = []
    H, W = mask.shape[:2]
    for flip_v in (False, True):
        for flip_h in (False, True):
            if (y <= 1 and not flip_v) or (y + h >= H - 1 and flip_v) or (x <= 1 and not flip_h) or (x + w >= W - 1 and flip_h):
                continue
            m = sub[::-1] if flip_v else sub
            m = m[:, ::-1] if flip_h else m
            for lines in (m, m.T):
                offs = []
                for d in depths:
                    nz = np.flatnonzero(lines[d]) if d < lines.shape[0] else []
                    offs.append(float(nz[0]) if len(nz) else np.nan)
                offs = np.array(offs)
                valid = ~np.isnan(offs)
                if valid.sum() < 3:
                    continue
                errs = []
                for r in cands:
                    pred = np.where(dd < r, r - np.sqrt(np.clip(2 * r * dd - dd * dd, 0, None)), 0.0)
                    errs.append(np.mean(np.abs(pred[valid] - offs[valid])))
                ests.append(float(cands[int(np.argmin(errs))]))
    return float(np.median(ests)) if ests else 0.0


def _measure_seed(img, seed, tol):
    import cv2
    import numpy as np

    h, w = img.shape[:2]
    x, y = seed
    if not (0 <= x < w and 0 <= y < h):
        die(f"point ({x},{y}) outside the frame")
    flags = 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)

    def fill(barrier, tolerance):
        mask = np.zeros((h + 2, w + 2), np.uint8)
        if barrier is not None:
            mask[1:-1, 1:-1] = barrier
        cv2.floodFill(img.copy(), mask, (int(x), int(y)), 0, (tolerance,) * 3, (tolerance,) * 3, flags)
        reg = mask[1:-1, 1:-1] == 255
        return reg

    # 1) fill stopped by sharp edges: crosses the gradients and glows laid on the element,
    #    but stops at its real edge. 2) if it leaks (broken edge), fall back on a strict color tolerance.
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 20, 60)
    method = "edges"
    region, best = None, -1.0
    for grow in (1, 2, 3):  # thickens the edges to close their small gaps (softened corners, glows)
        kern = np.ones((2 * grow + 1, 2 * grow + 1), np.uint8)
        barrier = cv2.dilate((edges > 0).astype(np.uint8), kern)
        if barrier[int(y), int(x)]:
            continue
        cand = fill(barrier, 3 * tol)
        ys, xs = np.nonzero(cand)
        leak = (len(xs) == 0 or cand.mean() > 0.6
                or sum([xs.min() <= grow + 1, ys.min() <= grow + 1, xs.max() >= w - grow - 2, ys.max() >= h - grow - 2]) >= 3)
        if leak:
            continue
        cand = cv2.dilate(cand.astype(np.uint8), kern)  # gives back to the element the thickness taken by the barrier
        cs, _ = cv2.findContours(cand, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        c0 = max(cs, key=cv2.contourArea)
        _, _, cw, ch = cv2.boundingRect(c0)
        compact = cv2.contourArea(c0) / max(1.0, cw * ch)  # a leak into a glow gives a lopsided silhouette
        if compact > best + 0.01:
            best, region = compact, cand.astype(bool)
    if region is None:
        method = "color tolerance"
        region = fill(None, tol)
    # fills the holes (text, icons laid on the element) to measure its silhouette
    filled = region.copy().astype(np.uint8)
    cnts, _ = cv2.findContours(filled, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cnts:
        return None
    cnt = max(cnts, key=cv2.contourArea)
    sil = np.zeros((h, w), np.uint8)
    cv2.drawContours(sil, [cnt], -1, 1, -1)
    bx, by, bw, bh = cv2.boundingRect(cnt)
    area = float(sil.sum())
    radius = _corner_radius(sil, bx, by, bw, bh)
    rgb = img[:, :, ::-1].astype(np.float64)
    fill = np.median(rgb[region], axis=0)
    fill_lo, fill_hi = np.percentile(rgb[region], 5, axis=0), np.percentile(rgb[region], 95, axis=0)
    # fill gradient: top/bottom and left/right comparison of the flat area
    ys, xs = np.nonzero(region)
    top = np.median(rgb[region & (np.arange(h)[:, None] < by + bh * 0.25)], axis=0) if (ys < by + bh * 0.25).any() else fill
    bot = np.median(rgb[region & (np.arange(h)[:, None] > by + bh * 0.75)], axis=0) if (ys > by + bh * 0.75).any() else fill
    left = np.median(rgb[region & (np.arange(w)[None, :] < bx + bw * 0.25)], axis=0) if (xs < bx + bw * 0.25).any() else fill
    right = np.median(rgb[region & (np.arange(w)[None, :] > bx + bw * 0.75)], axis=0) if (xs > bx + bw * 0.75).any() else fill
    # outline: ring of 1 to 3 px just outside the silhouette
    k3 = np.ones((3, 3), np.uint8)
    ring1 = cv2.dilate(sil, k3, iterations=2).astype(bool) & ~sil.astype(bool)
    stroke = np.median(rgb[ring1], axis=0) if ring1.any() else fill
    # glow / shadow: brightness at increasing distance from the edge
    dist = cv2.distanceTransform((1 - sil).astype(np.uint8), cv2.DIST_L2, 3)
    halo = []
    for d0, d1 in ((3, 6), (6, 12), (12, 24), (24, 48), (48, 96), (96, 160)):
        band = (dist > d0) & (dist <= d1)
        if band.sum() > 20:
            halo.append({"from_px": d0, "to_px": d1, "color": hex_of(np.median(rgb[band], axis=0)),
                         "luma": float(np.median(0.2126 * rgb[band][:, 0] + 0.7152 * rgb[band][:, 1] + 0.0722 * rgb[band][:, 2]))})
    far = halo[-1]["luma"] if halo else 0.0
    glow_extent = 0
    for hb in halo:
        if abs(hb["luma"] - far) > 4:
            glow_extent = hb["to_px"]
    shape = "rectangle" if radius < 1.5 else "pill (fully rounded edges)" if radius >= 0.46 * min(bw, bh) else "rounded rectangle"
    rect_fill = area / (bw * bh)
    if abs(bw - bh) <= max(2, 0.06 * bw) and abs(rect_fill - math.pi / 4) < 0.05:
        shape = "circle"
        radius = (bw + bh) / 4.0
    if rect_fill < 0.55 and shape.endswith("rectangle"):
        shape = "free shape (not a rectangle)"
    return {"seed": [int(x), int(y)], "method": method, "box": {"x": int(bx), "y": int(by), "w": int(bw), "h": int(bh)},
            "center": [bx + bw / 2, by + bh / 2], "shape": shape, "corner_radius_px": round(radius, 1),
            "area_px": int(area), "rect_fill": round(rect_fill, 3),
            "fill": hex_of(fill), "fill_range": [hex_of(fill_lo), hex_of(fill_hi)],
            "fill_gradient": {"top": hex_of(top), "bottom": hex_of(bot), "left": hex_of(left), "right": hex_of(right),
                              "vertical": bool(np.abs(top - bot).max() > 8), "horizontal": bool(np.abs(left - right).max() > 8)},
            "outside_edge_color": hex_of(stroke), "halo": halo, "glow_or_shadow_extent_px": glow_extent,
            "contour": cnt.reshape(-1, 2)}


def cmd_measure(args):
    import cv2
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    f = int(round(parse_time(args.t, wd.fps) * wd.fps))
    img = video.get(f)
    vis = img.copy()
    results = []
    for k, sd in enumerate(args.seed):
        try:
            seed = [int(round(float(v))) for v in sd.split(",")]
        except ValueError:
            die("--seed expects x,y")
        m = _measure_seed(img, seed, args.tol)
        if m is None:
            print(f"  point {seed}: nothing measurable")
            continue
        cnt = m.pop("contour")
        cv2.drawContours(vis, [cnt.reshape(-1, 1, 2)], -1, (33, 250, 214), 2)
        b = m["box"]
        cv2.rectangle(vis, (b["x"], b["y"]), (b["x"] + b["w"], b["y"] + b["h"]), (255, 120, 60), 1)
        cv2.circle(vis, tuple(seed), 5, (60, 60, 255), -1)
        cv2.putText(vis, str(k + 1), (b["x"] + 4, max(18, b["y"] - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        results.append(m)
        g = m["fill_gradient"]
        print(f"[{k + 1}] point {seed} → {m['shape']} · x={b['x']} y={b['y']} w={b['w']} h={b['h']} · center ({m['center'][0]:.0f},{m['center'][1]:.0f}) · outline found by {m['method']}")
        print(f"    corner radius ≈ {m['corner_radius_px']} px · fill {m['fill']} (from {m['fill_range'][0]} to {m['fill_range'][1]})")
        if g["vertical"] or g["horizontal"]:
            print(f"    gradient: top {g['top']} → bottom {g['bottom']} · left {g['left']} → right {g['right']}")
        print(f"    just outside: {m['outside_edge_color']} · glow/shadow up to ≈ {m['glow_or_shadow_extent_px']} px: "
              + " ".join(f"{hb['from_px']}-{hb['to_px']}px {hb['color']}" for hb in m["halo"]))
    if not results:
        return 1
    xs = [r["box"]["x"] for r in results] + [r["box"]["x"] + r["box"]["w"] for r in results]
    ys = [r["box"]["y"] for r in results] + [r["box"]["y"] + r["box"]["h"] for r in results]
    pad = 80
    x0, y0 = max(0, min(xs) - pad), max(0, min(ys) - pad)
    x1, y1 = min(video.w, max(xs) + pad), min(video.h, max(ys) + pad)
    name = f"measure_f{f:04d}_{results[0]['seed'][0]}-{results[0]['seed'][1]}"
    path = save_image(wd.probes_dir / f"{name}.png", vis[y0:y1, x0:x1])
    save_json(wd.probes_dir / f"{name}.json", {"frame": f, "tolerance": args.tol, "elements": results})
    print(f"→ {path}  (green = measured silhouette, orange = box, red = placed point)")
    return 0


# --------------------------------------------------------------------------
# Automatic inventory of the blocks
# --------------------------------------------------------------------------


def cmd_layout(args):
    import cv2
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    f = int(round(parse_time(args.t, wd.fps) * wd.fps))
    crop = parse_box(args.crop, video.w, video.h)
    img = video.get(f, crop=crop)
    ox, oy = (crop[0], crop[1]) if crop else (0, 0)
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # A block = a smooth region surrounded by sharp edges. Diffuse glows have no edge: they do not
    # create a block and do not weld two neighboring blocks together.
    edges = cv2.Canny(gray, 20, 60)
    grow = 2  # thickens the edges to close their small gaps; given back to the blocks below
    kern = np.ones((2 * grow + 1, 2 * grow + 1), np.uint8)
    smooth = (cv2.dilate(edges, kern) == 0).astype(np.uint8)
    num, lab, st, _ = cv2.connectedComponentsWithStats(smooth, 4)
    items = []
    min_area = args.min_area * w * h
    rgb = img[:, :, ::-1].astype(np.float64)
    border_bg = np.median(np.concatenate([rgb[:4].reshape(-1, 3), rgb[-4:].reshape(-1, 3), rgb[:, :4].reshape(-1, 3), rgb[:, -4:].reshape(-1, 3)]), axis=0)
    for j in range(1, num):
        x, y, bw, bh, area = st[j]
        if area < min_area:
            continue
        touches = sum([x <= 1, y <= 1, x + bw >= w - 1, y + bh >= h - 1])
        if (bw > 0.9 * w and bh > 0.9 * h) or touches >= 3:
            continue  # the background
        comp = cv2.dilate((lab == j).astype(np.uint8), kern)
        x, y = max(0, x - grow), max(0, y - grow)
        bw, bh = min(w - x, bw + 2 * grow), min(h - y, bh + 2 * grow)
        cnts, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        c = max(cnts, key=cv2.contourArea)
        sil = np.zeros((h, w), np.uint8)
        cv2.drawContours(sil, [c], -1, 1, -1)
        sil_area = float(sil.sum())
        fill = np.median(rgb[lab == j], axis=0)
        if touches >= 1 and np.abs(fill - border_bg).max() < 10 and sil_area / (bw * bh) < 0.5:
            continue  # scrap of background
        items.append({"x": int(x + ox), "y": int(y + oy), "w": int(bw), "h": int(bh), "area_px": int(sil_area),
                      "rect_fill": round(sil_area / (bw * bh), 3), "corner_radius_px": round(_corner_radius(sil, x, y, bw, bh), 1),
                      "fill": hex_of(fill), "fill_name": color_name(fill), "cut_by_frame": bool(touches), "depth": 0, "_c": c})
    # nesting: a block contained in another one is one level below
    for a in items:
        for b in items:
            if a is not b and b["x"] <= a["x"] and b["y"] <= a["y"] and b["x"] + b["w"] >= a["x"] + a["w"] and b["y"] + b["h"] >= a["y"] + a["h"] and b["area_px"] > a["area_px"]:
                a["depth"] += 1
    # Inset media (photos, video thumbnails): their inside is textured, so without a "smooth region". They are
    # found another way: what stands out from the background as a solid rectangle.
    diff_bg = np.abs(rgb - border_bg).max(axis=2)
    blob = (diff_bg > 2.2 * args.delta).astype(np.uint8)
    blob = cv2.morphologyEx(blob, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))   # erases thin lines and specks
    blob = cv2.morphologyEx(blob, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    numb, labb, stb, _ = cv2.connectedComponentsWithStats(blob, 8)
    for j in range(1, numb):
        x, y, bw, bh, area = stb[j]
        if area < min_area or bw < 12 or bh < 12 or not (0.35 < bw / bh < 3.6):
            continue
        if area / (bw * bh) < 0.78:
            continue
        inner = rgb[y + bh // 6:y + bh - bh // 6, x + bw // 6:x + bw - bw // 6]
        texture = float(inner.std(axis=(0, 1)).mean()) if inner.size else 0.0
        if texture < 12:
            continue  # flat: already covered by the smooth blocks
        covered = any(it["x"] - ox <= x + 3 and it["y"] - oy <= y + 3 and it["x"] - ox + it["w"] >= x + bw - 3 and it["y"] - oy + it["h"] >= y + bh - 3
                      and it["area_px"] < 1.6 * bw * bh for it in items)
        if covered:
            continue
        mean = inner.reshape(-1, 3).mean(axis=0)
        touches = sum([x <= 1, y <= 1, x + bw >= w - 1, y + bh >= h - 1])
        items.append({"x": int(x + ox), "y": int(y + oy), "w": int(bw), "h": int(bh), "area_px": int(area), "rect_fill": round(float(area / (bw * bh)), 3),
                      "corner_radius_px": round(_corner_radius((labb == j).astype(np.uint8), x, y, bw, bh), 1), "fill": hex_of(mean),
                      "fill_name": "media (image or video), mean color " + color_name(mean), "cut_by_frame": bool(touches), "depth": 0,
                      "kind": "media", "_c": np.array([[[x, y]], [[x + bw, y]], [[x + bw, y + bh]], [[x, y + bh]]], dtype=np.int32)})
    items.sort(key=lambda it: (-it["area_px"]))
    items = items[:args.max]
    items.sort(key=lambda it: (it["y"] // 40, it["x"]))
    vis = img.copy()
    for k, it in enumerate(items, 1):
        it["id"] = k
        c = it.pop("_c")
        color = (255, 120, 255) if it.get("kind") == "media" else [(33, 250, 214), (255, 170, 60), (255, 110, 200), (120, 200, 255)][it["depth"] % 4]
        cv2.rectangle(vis, (it["x"] - ox, it["y"] - oy), (it["x"] - ox + it["w"], it["y"] - oy + it["h"]), color, 2)
        cv2.putText(vis, str(k), (it["x"] - ox + 3, it["y"] - oy + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(vis, str(k), (it["x"] - ox + 3, it["y"] - oy + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2, cv2.LINE_AA)
    name = f"layout_f{f:04d}" + (f"_crop{crop[0]}-{crop[1]}-{crop[2]}-{crop[3]}" if crop else "")
    path = save_image(wd.probes_dir / f"{name}.png", vis)
    save_json(wd.probes_dir / f"{name}.json", {"frame": f, "crop": crop, "blocks": items})
    print(f"frame f{f:04d} · {len(items)} block(s) (coordinates in video pixels)")
    print("    #      x      y      w      h  radius  solid  lvl  fill")
    for it in items:
        print(f"  {it['id']:>3}  {it['x']:>5}  {it['y']:>5}  {it['w']:>5}  {it['h']:>5}  {it['corner_radius_px']:>6}  {it['rect_fill']:>5}  {it['depth']:>3}  {it['fill']} {it['fill_name']}"
              + ("  (cut by the edge)" if it["cut_by_frame"] else ""))
    print(f"→ {path}")
    n_media = sum(1 for it in items if it.get("kind") == "media")
    if n_media:
        print(f"including {n_media} inset media (textured rectangles that stand out from the background, pink frame on the image).")
    print("note: a block = a smooth region bounded by edges (lvl = nesting level). Letters and icons show up too;"
          " for a fine measurement of an element, `capy measure --seed x,y`.")
    return 0
