"""Looking at the video: overview sheets, keyframes, and "microscope" tools (frame strip, single frame, difference, trail).

A vision model does not "see" motion: it sees images. These commands make
the images that make motion readable — consecutive for an animation, overlaid for a
path, subtracted to know what has changed.
"""
from __future__ import annotations

from .common import Workdir, add_workdir, die, info, make_sheet, parse_box, parse_time, save_image, tc


def register(sub):
    p = sub.add_parser("sheets", help="contact sheets of the whole video (overview) → frames/sheets/")
    add_workdir(p)
    p.add_argument("--fps", type=float, default=2.0, help="frames per second sampled (default 2)")
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--rows", type=int, default=4)
    p.add_argument("--tile", type=int, default=470, help="width of a thumbnail in pixels")
    p.add_argument("--from", dest="t0", default=None)
    p.add_argument("--to", dest="t1", default=None)
    p.set_defaults(func=cmd_sheets)

    p = sub.add_parser("keyframes", help="full-resolution keyframes: held state of each segment and peak of each transition → frames/keyframes/")
    add_workdir(p)
    p.add_argument("--tile", type=int, default=470)
    p.set_defaults(func=cmd_keyframes)

    p = sub.add_parser("strip", help="strip of consecutive frames from a range (to read an animation frame by frame) → probes/")
    add_workdir(p)
    p.add_argument("--from", dest="t0", required=True, help="start: seconds (12.5), m:ss (0:12.5) or frame (f300)")
    p.add_argument("--to", dest="t1", required=True, help="end (inclusive)")
    p.add_argument("--every", type=int, default=1, help="one frame in N (default 1 = all)")
    p.add_argument("--crop", help="zone x,y,w,h in pixels or in fractions 0-1")
    p.add_argument("--cols", type=int, default=0, help="columns (default: automatic)")
    p.add_argument("--tile", type=int, default=0, help="width of a thumbnail (default: automatic)")
    p.add_argument("--max", type=int, default=30, help="thumbnails per sheet (default 30)")
    p.add_argument("--name", help="name of the output file (without extension)")
    p.set_defaults(func=cmd_strip)

    p = sub.add_parser("frame", help="one frame (or an enlarged zone) in full quality → probes/")
    add_workdir(p)
    p.add_argument("--t", required=True, action="append", help="time (repeatable): seconds, m:ss or f<frame>")
    p.add_argument("--crop", help="zone x,y,w,h in pixels or in fractions 0-1")
    p.add_argument("--scale", type=float, default=1.0, help="magnification (e.g. 3 to read small text)")
    p.add_argument("--grid", action="store_true", help="adds a reference grid in pixels to measure positions")
    p.add_argument("--name", help="name of the output file (without extension)")
    p.set_defaults(func=cmd_frame)

    p = sub.add_parser("zoom", help="magnifier: several enlarged details (different times and zones) gathered on a single sheet → probes/")
    add_workdir(p)
    p.add_argument("--at", required=True, action="append", help="time:x,y,w,h — e.g. f76:590,730,100,90 (repeatable)")
    p.add_argument("--tile", type=int, default=460, help="width of each enlarged detail (default 460)")
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--name", help="name of the output file")
    p.set_defaults(func=cmd_zoom)

    p = sub.add_parser("diff", help="what changes between two frames: A, B and difference map → probes/")
    add_workdir(p)
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--crop")
    p.add_argument("--gain", type=float, default=4.0, help="amplification of the difference (default 4)")
    p.set_defaults(func=cmd_diff)

    p = sub.add_parser("trail", help="trail: overlays a range of frames to reveal the paths → probes/")
    add_workdir(p)
    p.add_argument("--from", dest="t0", required=True)
    p.add_argument("--to", dest="t1", required=True)
    p.add_argument("--every", type=int, default=1)
    p.add_argument("--crop")
    p.add_argument("--mode", choices=["auto", "max", "min", "mean"], default="auto",
                   help="max = light objects on a dark background, min = dark objects on a light background, mean = long-exposure blur")
    p.set_defaults(func=cmd_trail)


def _label(i: int, fps: float) -> str:
    return f"f{i:04d} · {i / fps:.3f}s"


def _segment_of(shots, frame: int):
    if not shots:
        return None
    for s in shots.get("segments", []):
        if s["start_frame"] <= frame <= s["end_frame"]:
            return s["id"]
    return None


_SEG_COLORS = [(214, 250, 33), (120, 200, 255), (255, 170, 90), (255, 120, 190), (160, 255, 170), (200, 160, 255), (255, 230, 120), (140, 220, 220)]


def cmd_sheets(args):
    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    start = int(round(parse_time(args.t0, fps) * fps)) if args.t0 else 0
    end = int(round(parse_time(args.t1, fps) * fps)) + 1 if args.t1 else video.n
    step = max(1, int(round(fps / max(0.05, args.fps))))
    shots = wd.load_data("shots", required=False)
    tiles, labels, colors = [], [], []
    for i, img in video.frames(start, end, step, width=args.tile):
        seg = _segment_of(shots, i)
        tiles.append(img)
        labels.append(_label(i, fps) + (f" · S{seg}" if seg else ""))
        colors.append(_SEG_COLORS[(seg - 1) % len(_SEG_COLORS)] if seg else None)
    per = args.cols * args.rows
    out_dir = wd.frames_dir / "sheets"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("overview_*.png"):
        old.unlink()
    paths = []
    for k in range(0, len(tiles), per):
        t_a = labels[k].split(" · ")[1]
        sheet = make_sheet(tiles[k:k + per], labels[k:k + per], cols=args.cols, label_colors=colors[k:k + per],
                           title=f"{wd.root.name} — overview at {fps / step:.2g} fps — from {t_a} (S = segment)")
        path = out_dir / f"overview_{k // per + 1:02d}.png"
        save_image(path, sheet)
        paths.append(path)
    print(f"{len(tiles)} thumbnails (1 frame in {step}) on {len(paths)} sheet(s):")
    for p in paths:
        print(f"  {p}")
    return 0


def cmd_keyframes(args):
    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    shots = wd.load_data("shots", hint="shots")
    out_dir = wd.frames_dir / "keyframes"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        old.unlink()
    import numpy as np

    sharp = np.array(shots["signals"]["sharp"])
    diff = np.array(shots["signals"]["diff"])
    wanted = {}  # frame → label
    for s in shots["segments"]:
        a, b = s["start_frame"], s["end_frame"]
        # the most "held" state of the segment: the calmest and sharpest frame, preferably toward the end
        idx = np.arange(a, b + 1)
        calm = -diff[idx] / (diff[idx].max() + 1e-6) + 0.5 * sharp[idx] / (sharp[idx].max() + 1e-6) + 0.2 * (idx - a) / max(1, b - a)
        best = int(idx[int(np.argmax(calm))])
        wanted[best] = f"S{s['id']}-held"
        if b - a >= 8:
            wanted.setdefault(a + min(2, b - a), f"S{s['id']}-start")
            wanted.setdefault(b - min(2, b - a), f"S{s['id']}-end")
        if b - a >= int(4 * fps):  # long segment: one marker about every second
            for f in range(a + int(fps), b - int(fps / 2), int(fps)):
                wanted.setdefault(f, f"S{s['id']}")
    for h in shots.get("holds", []):
        wanted.setdefault(h["settled_frame"], "pause")
    for t in shots.get("transitions", []):
        wanted.setdefault(t["peak_frame"], "transition")
    frames = video.get_many(sorted(wanted))
    tiles, labels, index = [], [], []
    for f in sorted(frames):
        name = f"f{f:04d}_{wanted[f]}.png"
        save_image(out_dir / name, frames[f])
        index.append({"frame": f, "t": f / fps, "role": wanted[f], "file": wd.rel(out_dir / name)})
        tiles.append(frames[f])
        labels.append(f"{_label(f, fps)} · {wanted[f]}")
    per, sheets = 16, []
    for k in range(0, len(tiles), per):
        sheet = make_sheet(tiles[k:k + per], labels[k:k + per], cols=4, tile_w=args.tile, title=f"{wd.root.name} — keyframes")
        sheets.append(save_image(wd.frames_dir / "sheets" / f"keyframes_{k // per + 1:02d}.png", sheet))
    wd.save_data("keyframes", {"keyframes": index})
    print(f"{len(index)} full-resolution keyframes in {out_dir}")
    for p in sheets:
        print(f"  sheet: {p}")
    return 0


def _auto_layout(n: int, w: int, h: int, cols: int, tile: int):
    """Chooses columns and thumbnail width to stay readable under ~2000 px wide."""
    if not cols:
        ratio = w / h
        cols = 6 if ratio < 0.8 else 5 if ratio < 1.3 else 4 if ratio < 2.6 else 3 if ratio < 5 else 2
        cols = min(cols, n)
        if n <= 3:
            cols = n
    if not tile:
        tile = min(w, max(160, (1960 - 6 * (cols + 1)) // cols))
    return cols, tile


def cmd_strip(args):
    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    a = int(round(parse_time(args.t0, fps) * fps))
    b = int(round(parse_time(args.t1, fps) * fps))
    if b < a:
        die("--to must be after --from")
    crop = parse_box(args.crop, video.w, video.h)
    tiles, labels = [], []
    for i, img in video.frames(a, b + 1, args.every, crop=crop):
        tiles.append(img)
        labels.append(_label(i, fps))
    if not tiles:
        die("no frame in this range")
    h, w = tiles[0].shape[:2]
    cols, tile = _auto_layout(min(len(tiles), args.max), w, h, args.cols, args.tile)
    base = args.name or f"strip_f{a:04d}-f{b:04d}" + (f"_x{args.every}" if args.every > 1 else "") + (f"_crop{crop[0]}-{crop[1]}-{crop[2]}-{crop[3]}" if crop else "")
    paths = []
    for k in range(0, len(tiles), args.max):
        title = f"{_label(a, fps)} → {_label(b, fps)}" + (f" · 1 frame in {args.every}" if args.every > 1 else " · consecutive frames") + (f" · zone {crop}" if crop else "")
        sheet = make_sheet(tiles[k:k + args.max], labels[k:k + args.max], cols=cols, tile_w=tile, title=title)
        suffix = f"_{k // args.max + 1}" if len(tiles) > args.max else ""
        paths.append(save_image(wd.probes_dir / f"{base}{suffix}.png", sheet))
    print(f"{len(tiles)} frames (f{a}→f{b}, step {args.every}):")
    for p in paths:
        print(f"  {p}")
    return 0


def _draw_grid(im, x0: int, y0: int, scale: float, step: int | None = None):
    """Reference grid: coordinates in the space of the source video."""
    from PIL import ImageDraw

    from .common import ui_font

    draw = ImageDraw.Draw(im, "RGBA")
    w, h = im.size
    src_w, src_h = w / scale, h / scale
    if not step:
        target = max(src_w, src_h) / 10
        step = next(s for s in (5, 10, 20, 25, 50, 100, 200, 250, 500) if s >= target)
    font = ui_font(11)
    x = (x0 // step + 1) * step
    while x < x0 + src_w:
        px = (x - x0) * scale
        draw.line([(px, 0), (px, h)], fill=(255, 255, 255, 70), width=1)
        draw.text((px + 2, 2), str(x), fill=(255, 255, 0, 255), font=font, stroke_width=2, stroke_fill=(0, 0, 0, 255))
        x += step
    y = (y0 // step + 1) * step
    while y < y0 + src_h:
        py = (y - y0) * scale
        draw.line([(0, py), (w, py)], fill=(255, 255, 255, 70), width=1)
        draw.text((2, py + 2), str(y), fill=(255, 255, 0, 255), font=font, stroke_width=2, stroke_fill=(0, 0, 0, 255))
        y += step
    return im


def cmd_frame(args):
    from PIL import Image

    from .common import bgr_to_pil

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    crop = parse_box(args.crop, video.w, video.h)
    for k, t in enumerate(args.t):
        f = int(round(parse_time(t, fps) * fps))
        img = video.get(f, crop=crop)
        if img is None:
            die(f"frame {f} out of range")
        im = bgr_to_pil(img)
        if args.scale != 1.0:
            # sharp magnification (nearest neighbor beyond ×3: we want to see the real pixels)
            im = im.resize((round(im.width * args.scale), round(im.height * args.scale)), Image.NEAREST if args.scale >= 3 else Image.LANCZOS)
        if args.grid:
            im = _draw_grid(im, crop[0] if crop else 0, crop[1] if crop else 0, args.scale)
        base = args.name or f"frame_f{f:04d}" + (f"_crop{crop[0]}-{crop[1]}-{crop[2]}-{crop[3]}" if crop else "") + (f"_x{args.scale:g}" if args.scale != 1 else "") + ("_grid" if args.grid else "")
        if args.name and len(args.t) > 1:
            base = f"{args.name}_{k + 1}"
        path = save_image(wd.probes_dir / f"{base}.png", im)
        print(f"f{f:04d} ({tc(f / fps)}) {im.width}×{im.height} → {path}")
    return 0


def cmd_diff(args):
    import cv2
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    fa = int(round(parse_time(args.a, fps) * fps))
    fb = int(round(parse_time(args.b, fps) * fps))
    crop = parse_box(args.crop, video.w, video.h)
    A, B = video.get(fa, crop=crop), video.get(fb, crop=crop)
    d = cv2.absdiff(A, B)
    mag = d.max(axis=2).astype(np.float32)
    heat = cv2.applyColorMap(np.clip(mag * args.gain, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    changed = mag > 12
    stats = {"changed_ratio": float(changed.mean()), "mean_abs_diff": float(mag.mean())}
    boxes = []
    if changed.any():
        m = cv2.morphologyEx(changed.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
        num, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
        x0, y0 = (crop[0], crop[1]) if crop else (0, 0)
        for j in range(1, num):
            x, y, w, h, area = st[j]
            if area >= 0.0004 * m.size:
                boxes.append({"x": int(x + x0), "y": int(y + y0), "w": int(w), "h": int(h), "area_px": int(area)})
        boxes.sort(key=lambda r: -r["area_px"])
    sheet = make_sheet([A, B, heat], [f"A {_label(fa, fps)}", f"B {_label(fb, fps)}", f"difference ×{args.gain:g}"], cols=3,
                       tile_w=min(A.shape[1], 640))
    path = save_image(wd.probes_dir / f"diff_f{fa:04d}_f{fb:04d}.png", sheet)
    print(f"f{fa} ↔ f{fb}: {100 * stats['changed_ratio']:.1f}% of pixels change (mean gap {stats['mean_abs_diff']:.1f}/255)")
    for r in boxes[:12]:
        print(f"  changed zone: x={r['x']} y={r['y']} w={r['w']} h={r['h']}")
    print(f"→ {path}")
    return 0


def cmd_trail(args):
    import numpy as np

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    a = int(round(parse_time(args.t0, fps) * fps))
    b = int(round(parse_time(args.t1, fps) * fps))
    crop = parse_box(args.crop, video.w, video.h)
    acc, count, mode = None, 0, args.mode
    for i, img in video.frames(a, b + 1, args.every, crop=crop):
        f = img.astype(np.float32)
        if acc is None:
            if mode == "auto":
                mode = "max" if img.mean() < 110 else "min"
            acc = f.copy()
        elif mode == "max":
            acc = np.maximum(acc, f)
        elif mode == "min":
            acc = np.minimum(acc, f)
        else:
            acc += f
        count += 1
    if acc is None:
        die("no frame in this range")
    if mode == "mean":
        acc /= count
    path = save_image(wd.probes_dir / f"trail_{mode}_f{a:04d}-f{b:04d}.png", np.clip(acc, 0, 255).astype(np.uint8))
    print(f"{count} frames overlaid (mode {mode}) → {path}")
    return 0


def cmd_zoom(args):
    import cv2

    wd = Workdir(args.workdir)
    video = wd.video()
    fps = wd.fps
    specs = []
    for spec in args.at:
        try:
            t, box = spec.split(":", 1)
            f = int(round(parse_time(t, fps) * fps))
            crop = parse_box(box, video.w, video.h)
        except Exception:
            die(f"malformed --at: \"{spec}\" (expected time:x,y,w,h)")
        specs.append((f, crop))
    frames = video.get_many([f for f, _ in specs])
    tiles, labels = [], []
    for f, (x, y, w, h) in specs:
        img = frames[f][max(0, y):y + h, max(0, x):x + w]
        if img.size == 0:
            die(f"zone {x},{y},{w},{h} outside the frame")
        k = args.tile / img.shape[1]
        # beyond ×3 keep the real pixels (nearest neighbor): that is what we want to read
        img = cv2.resize(img, (args.tile, max(1, round(img.shape[0] * k))), interpolation=cv2.INTER_NEAREST if k >= 3 else cv2.INTER_CUBIC)
        tiles.append(img)
        labels.append(f"f{f:04d} · zone {x},{y} {w}×{h} · ×{k:.1f}")
    # same height for all thumbnails (padded at the bottom), for a clean grid
    import numpy as np

    hmax = max(t.shape[0] for t in tiles)
    tiles = [np.vstack([t, np.full((hmax - t.shape[0], t.shape[1], 3), 16, np.uint8)]) if t.shape[0] < hmax else t for t in tiles]
    name = args.name or f"zoom_f{specs[0][0]:04d}_{len(specs)}"
    path = save_image(wd.probes_dir / f"{name}.png", make_sheet(tiles, labels, cols=min(args.cols, len(tiles)), title="enlarged details"))
    print(f"{len(tiles)} detail(s) → {path}")
    return 0
