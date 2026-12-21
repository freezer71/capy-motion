"""`capy selftest`: makes a synthetic video whose truth is known, analyzes it, and compares.

It serves two purposes: checking that an installation works end to end, and putting a number on the precision of the
tools (is a cut dated to the exact frame? is a ×1.6 zoom measured as ×1.6?).
"""
from __future__ import annotations

import json
import os
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

from .common import Workdir, die, ffmpeg, hex_of, info, need

W, H, FPS, N = 1280, 720, 30, 300
LIME = (0xD4, 0xFD, 0x19)
CARD = (340, 200, 600, 320)  # x, y, w, h
CUTS = (90, 180)
ZOOM = (100, 150, 1.6)       # start, end, factor
PAN = (190, 250, 800)        # start, end, shift in pixels
TEXT = "HELLO VRE 42"
BPM = 120.0


def register(sub):
    p = sub.add_parser("selftest", help="self-test: synthetic video with a known truth, analyzed then compared (checks the installation, measures the precision)")
    p.add_argument("--keep", help="folder where the synthetic video and its analysis are kept (default: temporary folder, deleted)")
    p.add_argument("--skip-text", action="store_true", help="skips the text reading (the longest step)")
    p.set_defaults(func=cmd_selftest)


def _ease_in_out(u, p):
    return (2 * u) ** p / 2 if u < 0.5 else 1 - (2 - 2 * u) ** p / 2


def _font(size):
    from PIL import ImageFont

    for cand in (Path.home() / ".cache/vre/fonts/inter/Inter[opsz,wght].ttf", Path("/System/Library/Fonts/Helvetica.ttc"),
                 Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
        if cand.exists():
            try:
                f = ImageFont.truetype(str(cand), size)
                try:
                    f.set_variation_by_axes([14, 700] if "opsz" in cand.name else [700])
                except Exception:
                    pass
                return f, cand.name
            except Exception:
                continue
    return ImageFont.load_default(size=size), "default"


def _make_video(dst: Path):
    """Writes the synthetic video (picture + sound) and returns the ground truth."""
    import subprocess

    import cv2
    import numpy as np
    import soundfile as sf
    from PIL import Image, ImageDraw

    rng = np.random.default_rng(7)
    # textured "world": sharp shapes of varied colors, so that the tracking has something to hold on to
    world = np.full((1500, 2600, 3), (16, 20, 24), np.uint8)
    for _ in range(260):
        x, y = int(rng.integers(0, 2500)), int(rng.integers(0, 1420))
        w, h = int(rng.integers(30, 190)), int(rng.integers(24, 120))
        col = tuple(int(v) for v in rng.integers(40, 235, 3))
        if rng.random() < 0.3:
            cv2.circle(world, (x, y), w // 3, col, -1, cv2.LINE_AA)
        else:
            cv2.rectangle(world, (x, y), (x + w, y + h), col, -1, cv2.LINE_AA)

    # shot A: lime card + text that fades in
    font, font_name = _font(78)
    base = Image.new("RGB", (W, H), (16, 20, 24))
    d = ImageDraw.Draw(base)
    x, y, cw, ch = CARD
    d.rounded_rectangle([x, y, x + cw - 1, y + ch - 1], radius=40, fill=LIME)
    with_text = base.copy()
    dt = ImageDraw.Draw(with_text)
    box = dt.textbbox((0, 0), TEXT, font=font)
    tx, ty = x + (cw - (box[2] - box[0])) // 2 - box[0], y + (ch - (box[3] - box[1])) // 2 - box[1]
    dt.text((tx, ty), TEXT, font=font, fill=(18, 34, 0))
    # ground truth: the box of the ink actually laid down (PIL's typographic box includes the side bearings of the letters)
    from PIL import ImageChops

    ink = ImageChops.difference(base, with_text).getbbox()
    tb = ink if ink else dt.textbbox((tx, ty), TEXT, font=font)
    a0, a1 = np.asarray(base, np.float32), np.asarray(with_text, np.float32)

    def cam(zoom, cx, cy):
        M = np.array([[zoom, 0, W / 2 - zoom * cx], [0, zoom, H / 2 - zoom * cy]], np.float64)
        return cv2.warpAffine(world, M, (W, H), flags=cv2.INTER_LINEAR)

    need("ffmpeg")
    silent = dst.with_suffix(".silent.mp4")
    ff = subprocess.Popen(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264",
                           "-crf", "12", "-preset", "fast", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
                           str(silent)], stdin=subprocess.PIPE)
    for f in range(N):
        if f < CUTS[0]:
            op = min(1.0, max(0.0, (f - 10) / 15))  # linear fade f10 → f25
            img = (a0 + (a1 - a0) * op).astype(np.uint8)
        elif f < CUTS[1]:
            u = min(1.0, max(0.0, (f - ZOOM[0]) / (ZOOM[1] - ZOOM[0])))
            img = cam(ZOOM[2] ** _ease_in_out(u, 3), 1300, 750)[:, :, ::-1]
        else:
            u = min(1.0, max(0.0, (f - PAN[0]) / (PAN[1] - PAN[0])))
            img = cam(1.0, 900 + PAN[2] * _ease_in_out(u, 4), 750)[:, :, ::-1]
            if f >= 285:
                img = (img.astype(np.float32) * max(0.0, (299 - f) / 14)).astype(np.uint8)
        ff.stdin.write(np.ascontiguousarray(img).tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        die("ffmpeg could not encode the synthetic video")

    # sound: clicks at 120 BPM (accented downbeat), low pad, dull thud on each cut
    sr = 48000
    t = np.arange(int(N / FPS * sr)) / sr
    audio = 0.05 * np.sin(2 * np.pi * 110 * t)
    beat = 60.0 / BPM
    for k in range(int(N / FPS / beat)):
        i0 = int(k * beat * sr)
        n = int(0.03 * sr)
        env = np.exp(-np.arange(n) / (0.004 * sr))
        audio[i0:i0 + n] += (0.7 if k % 4 == 0 else 0.4) * env * np.sin(2 * np.pi * (1800 if k % 4 == 0 else 1200) * np.arange(n) / sr)
    for c in CUTS:
        i0 = int(c / FPS * sr)
        n = int(0.35 * sr)
        tt = np.arange(n) / sr
        audio[i0:i0 + n] += 0.8 * np.exp(-tt / 0.09) * np.sin(2 * np.pi * (55 + 60 * np.exp(-tt / 0.03)) * tt)
    wav = dst.with_suffix(".wav")
    sf.write(wav, np.stack([audio, audio], axis=1) * 0.8, sr)
    ffmpeg("-i", str(silent), "-i", str(wav), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(dst))
    silent.unlink()
    wav.unlink()
    return {"text_box": [tb[0], tb[1], tb[2] - tb[0], tb[3] - tb[1]], "font": font_name}


MOVING = {"n": 180, "image": 150, "pan": (60, 80, 200), "banner": (20, 32, (430, 38, 420, 64)), "label": (40, 46, 48, (200, 512, 180, 56)),
          "arm": {"pivot": (290, 360), "angle": 20.0, "period": 24, "length": 170, "thickness": 26}, "flag": {"period": 30, "amplitude": 34, "box": (620, 250, 150, 80)},
          "card": (90, 102, (880, 300, 220, 150)), "disc": (110, 122, (980, 560, 40)), "square": (130, (760, 480, 80, 80), (40, 90, 230), (240, 140, 30))}


def _make_moving(dst: Path):
    """Writes the clip of the moving pieces: scenery that slides, a banner fixed on screen that opens, a label that grows, an arm that rotates,
    a cloth that ripples, a card that comes in from the edge, a disc that fades in and a square that changes tint. Everything in it is dated and dimensioned (`MOVING`)."""
    import cv2
    import numpy as np

    rng = np.random.default_rng(11)
    T = MOVING
    WW = W + 420
    stage = (58, 44, 30)                                    # BGR
    world = np.full((H, WW, 3), (24, 20, 16), np.uint8)
    for _ in range(170):                                    # two textured bands, at the top and at the bottom: something to measure the scenery sliding with
        x, y = int(rng.integers(0, WW - 60)), int(rng.choice([rng.integers(118, 150), rng.integers(612, 690)]))
        w_, h_ = int(rng.integers(26, 120)), int(rng.integers(14, 34))
        cv2.rectangle(world, (x, y), (x + w_, min(H - 1, y + h_)), tuple(int(v) for v in rng.integers(60, 235, 3)), -1, cv2.LINE_AA)
    cv2.rectangle(world, (0, 160), (WW - 1, 605), stage, -1)
    pan0, pan1, pan = T["pan"]

    def poly(img, pts, col):
        cv2.fillPoly(img, [np.round(np.array(pts, np.float64) * 16).astype(np.int32)], col, cv2.LINE_AA, 4)

    def rect(img, x, y, w_, h_, col):
        poly(img, [(x, y), (x + w_, y), (x + w_, y + h_), (x, y + h_)], col)

    ff = subprocess.Popen(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264",
                           "-crf", "12", "-preset", "fast", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
                           str(dst)], stdin=subprocess.PIPE)
    f0 = T["image"]
    for f in range(T["n"]):
        wd_ = world.copy()
        ox = 200                                             # the dimensions in MOVING are those of the screen at the tableau's frame: the world is offset there by 200 px
        rect(wd_, ox + 160, 470, 260, 26, (140, 90, 60))                                   # pedestal, fixed
        px, py = T["arm"]["pivot"]
        th = math.radians(T["arm"]["angle"] * math.sin(2 * math.pi * (f - f0) / T["arm"]["period"]))
        ln, ep = T["arm"]["length"], T["arm"]["thickness"]
        c, s_ = math.cos(th), math.sin(th)
        poly(wd_, [(ox + px + c * u - s_ * v, py + s_ * u + c * v) for u, v in ((0, -ep / 2), (ln, -ep / 2), (ln, ep / 2), (0, ep / 2))], (60, 200, 240))   # arm
        rect(wd_, ox + 230, 330, 60, 140, (60, 80, 200))                                   # body, in front of the joint
        b0, b1, b2, (lx, ly, lw, lh) = T["label"]
        if f >= b0:
            sc = 0.3 + (1.1 - 0.3) * (f - b0) / (b1 - b0) if f <= b1 else 1.1 - 0.1 * min(1.0, (f - b1) / (b2 - b1))
            cx, cy = ox + lx + lw / 2, ly + lh / 2
            rect(wd_, cx - sc * lw / 2, cy - sc * lh / 2, sc * lw, sc * lh, (120, 160, 40))  # label: grows from its center, overshoots, settles
        dx, dy, dl, dh = T["flag"]["box"]
        rect(wd_, ox + dx - 8, dy - 10, 8, 270, (130, 120, 120))                           # pole
        ph = 2 * math.pi * (f - f0) / T["flag"]["period"]
        xs = np.linspace(0, dl, 26)
        wave = T["flag"]["amplitude"] * (xs / dl) * np.sin(2 * math.pi * xs / dl - ph)
        poly(wd_, [(ox + dx + x_, dy + w_) for x_, w_ in zip(xs, wave)] + [(ox + dx + x_, dy + dh + w_) for x_, w_ in zip(xs[::-1], wave[::-1])], (90, 60, 220))   # cloth
        c0, c1, (kx, ky, kw, kh) = T["card"]
        if f >= c0:
            u = min(1.0, (f - c0) / (c1 - c0))
            rect(wd_, ox + kx + (1 - (1 - (1 - u) ** 3)) * (W + 20 - kx), ky, kw, kh, (200, 70, 90))                                  # card: comes in from the right edge
        d0, d1, (qx, qy, qr) = T["disc"]
        if f >= d0:
            a = min(1.0, (f - d0) / (d1 - d0))
            lay = wd_.copy()
            cv2.circle(lay, (ox + qx, qy), qr, (250, 250, 250), -1, cv2.LINE_AA)
            wd_ = cv2.addWeighted(lay, a, wd_, 1 - a, 0)                                    # disc: fade
        t0, (sx, sy, sw, sh), before, after = T["square"]
        rect(wd_, ox + sx, sy, sw, sh, (before if f < t0 else after)[::-1])                 # square: changes tint at once
        u = min(1.0, max(0.0, (f - pan0) / (pan1 - pan0)))
        shift = int(round(pan * _ease_in_out(u, 2)))                                        # the scenery slides 200 px to the left
        img = wd_[:, shift:shift + W].copy()
        h0, h1, (bx, by, bw, bh) = T["banner"]
        if f >= h0:
            wv = bw * min(1.0, (f - h0) / (h1 - h0))
            rect(img, bx + bw / 2 - wv / 2, by, wv, bh, (150, 150, 30))                     # banner: holds on screen, opens in width from its center
        ff.stdin.write(np.ascontiguousarray(img).tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        die("ffmpeg could not encode the clip of the moving pieces")


def cmd_selftest(args):
    import contextlib
    import io
    import shutil

    from .cli import build_parser
    from .cmd_pipeline import run_step

    tmp = Path(args.keep).expanduser() if args.keep else Path(tempfile.mkdtemp(prefix="capy-selftest-"))
    tmp.mkdir(parents=True, exist_ok=True)
    video = tmp / "synthetic.mp4"
    info("making the synthetic video (10 s, 1280×720, 30 fps)…")
    truth = _make_video(video)
    parser = build_parser()
    wd_path = tmp / "analysis"
    steps = [["ingest", str(video), "--workdir", str(wd_path), "--force"], ["shots", str(wd_path)], ["motion", str(wd_path)], ["color", str(wd_path)],
             ["audio", str(wd_path)]]
    if not args.skip_text and "text" in parser.capy_commands:
        steps.append(["text", str(wd_path)])
    steps.append(["rhythm", str(wd_path)])
    failed_steps = []
    for argv in steps:
        if argv[0] not in parser.capy_commands:
            failed_steps.append(f"{argv[0]} (command missing)")
            continue
        info(f"  {argv[0]}…")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok, err = run_step(parser, argv)
        if not ok:
            failed_steps.append(f"{argv[0]} ({err})")
    wd = Workdir(wd_path)

    rows = []

    def check(name, expected, got, ok):
        rows.append((name, expected, got, bool(ok)))

    shots = wd.load_data("shots", required=False) or {}
    cuts = [c["frame"] for c in shots.get("cuts", [])]
    check("hard cuts", f"f{CUTS[0]}, f{CUTS[1]}", ", ".join(f"f{c}" for c in cuts) or "none", cuts == list(CUTS))
    fades = shots.get("fades", [])
    check("final fade to black", "detected at the end of the video", ", ".join(f"f{f['start_frame']}-f{f['end_frame']}" for f in fades) or "none",
          any(f["color"] == "black" and f["end_frame"] >= N - 2 for f in fades))

    motion = wd.load_data("motion", required=False) or {}
    moves = motion.get("moves", [])
    pf = motion.get("per_frame", {})

    def total(key, a, b, ratio=False):
        """Camera total between two held frames of the same shot (reset at each cut)."""
        v = pf.get(key) or []
        if len(v) <= b:
            return None
        return v[b] / v[a] if ratio else v[b] - v[a]

    z_net = total("cum_scale", ZOOM[0] - 4, ZOOM[1] + 6, ratio=True)
    check("zoom in (trajectory)", f"×{ZOOM[2]:.3f}", f"×{z_net:.3f}" if z_net else "not measured", bool(z_net) and abs(z_net / ZOOM[2] - 1) < 0.01)
    dx = total("cum_dx", PAN[0] - 4, PAN[1] + 6)
    check("pan (trajectory)", f"content by −{PAN[2]} px", f"{dx:+.0f} px" if dx is not None else "not measured", dx is not None and abs(dx + PAN[2]) < 0.01 * PAN[2])
    zm = [m for m in moves if ZOOM[0] - 8 <= m["start_frame"] <= ZOOM[1] and abs(math.log(m["net_scale"])) > 0.1]
    check("zoom in (detected duration)", f"f{ZOOM[0]} → f{ZOOM[1]}", f"f{zm[0]['start_frame']} → f{zm[-1]['end_frame']}" if zm else "no move",
          bool(zm) and abs(zm[0]["start_frame"] - ZOOM[0]) <= 6 and abs(zm[-1]["end_frame"] - ZOOM[1]) <= 6)
    pm = [m for m in moves if PAN[0] - 8 <= m["start_frame"] <= PAN[1] and abs(m["net_dx_px"]) > 50]
    check("pan (detected duration)", f"f{PAN[0]} → f{PAN[1]}", f"f{pm[0]['start_frame']} → f{pm[-1]['end_frame']}" if pm else "no move",
          # wide tolerance: the first and last 8 frames of a "quart" curve move less than the measurement noise
          bool(pm) and abs(pm[0]["start_frame"] - PAN[0]) <= 9 and abs(pm[-1]["end_frame"] - PAN[1]) <= 9)
    best = (pm[0].get("easing") or {}).get("best", "") if pm else ""
    check("pan curve", "S-shaped (easeInOutQuart)", f"{best}" if best else "not measured", "InOut" in best)
    check("camera rotation", "none (locked)", motion.get("rotation", {}).get("verdict", "?"), motion.get("rotation", {}).get("locked_to_zero") is True)

    color = wd.load_data("color", required=False) or {}
    seg1 = (color.get("segments") or [{}])[0]
    acc = [a["hex"] for a in seg1.get("accents", [])]

    def near(hex_a, rgb, tol=10):
        try:
            v = [int(hex_a[i:i + 2], 16) for i in (1, 3, 5)]
        except Exception:
            return False
        return max(abs(a - b) for a, b in zip(v, rgb)) <= tol

    check("accent color of the first shot", "#d4fd19", ", ".join(acc[:2]) or "none", any(near(a, LIME) for a in acc))

    audio = wd.load_data("audio", required=False) or {}
    bpm = (audio.get("tempo") or {}).get("bpm")
    ok_bpm = bpm is not None and min(abs(bpm - BPM), abs(bpm - 2 * BPM), abs(bpm - BPM / 2)) < 0.5
    check("tempo", f"{BPM:g} BPM", f"{bpm}" if bpm else "not found", ok_bpm)
    ev = [e.get("frame") for e in audio.get("events", []) if e.get("kind") in ("impact", "sub-drop")]
    check("sound hits on the cuts", f"around f{CUTS[0]} and f{CUTS[1]}", ", ".join(f"f{e}" for e in ev[:6]) or "none",
          all(any(abs(e - c) <= 2 for e in ev) for c in CUTS))

    rhythm = wd.load_data("rhythm", required=False) or {}
    offs = [e.get("beat_offset_frames") for e in rhythm.get("visual_events", []) if e.get("type") == "cut"]
    check("cuts on the beats", "offset ≤ 1 frame", ", ".join(f"{o:+.1f}" for o in offs if o is not None) or "not measured",
          bool(offs) and all(o is not None and abs(o) <= 1.0 for o in offs))

    if not args.skip_text and "text" in parser.capy_commands:
        text = wd.load_data("text", required=False) or {}
        tr = next((t for t in text.get("tracks", []) if "HELLO" in str(t.get("text", "")).upper()), None)
        check("text read", TEXT, tr["text"] if tr else "not found", bool(tr) and tr["text"].replace(" ", "").upper() == TEXT.replace(" ", ""))
        if tr:
            check("text appearance", "fade from f10 to f25", f"f{tr['first_frame']}, {(tr.get('enter') or {}).get('type', '?')} ({(tr.get('enter') or {}).get('duration_frames', '?')} fr.)",
                  9 <= tr["first_frame"] <= 14 and (tr.get("enter") or {}).get("type") == "fade")
            bx = tr.get("box") or {}
            exp = truth["text_box"]
            check("text box", f"x {exp[0]}, w {exp[2]}", f"x {bx.get('x')}, w {bx.get('w')}",
                  abs(bx.get("x", -99) - exp[0]) <= 4 and abs(bx.get("w", -99) - exp[2]) <= 8)

    # measuring an element: the lime card, on a held frame
    try:
        from .cmd_color import _measure_seed

        m = _measure_seed(wd.video().get(60), (CARD[0] + 40, CARD[1] + 30), 14.0)
        b = m["box"]
        check("card measurement", f"{CARD[0]},{CARD[1]} {CARD[2]}×{CARD[3]} radius 40 #d4fd19",
              f"{b['x']},{b['y']} {b['w']}×{b['h']} radius {m['corner_radius_px']} {m['fill']}",
              abs(b["x"] - CARD[0]) <= 2 and abs(b["y"] - CARD[1]) <= 2 and abs(b["w"] - CARD[2]) <= 3 and abs(b["h"] - CARD[3]) <= 3
              and abs(m["corner_radius_px"] - 40) <= 4 and near(m["fill"], LIME, 6))
    except Exception as e:  # the measurement must not prevent the summary
        check("card measurement", "box and radius", f"error: {e}", False)

    # study and export tools: the lime card serves as a marker (colored object with sharp edges, without glow)
    def quiet(argv):
        if argv[0] not in parser.capy_commands:
            return False, "command missing"
        with contextlib.redirect_stdout(io.StringIO()):
            return run_step(parser, argv)
    try:
        cxy = (CARD[0] + CARD[2] / 2, CARD[1] + CARD[3] / 2)
        ok, err = quiet(["dots", str(wd_path), "--from", "f60", "--to", "f60", "--color", "#d4fd19", "--max-area", "400000", "--name", "selftest"])
        objs = (json.loads((wd.probes_dir / "dots_selftest.json").read_text(encoding="utf-8"))["frames"][0]["objects"]) if ok else []
        big = max(objs, key=lambda o: o["area_px"]) if objs else None
        check("colored object found (dots)", f"center {cxy[0]:.0f},{cxy[1]:.0f}", f"{big['x']:.0f},{big['y']:.0f}" if big else f"nothing ({err})",
              bool(big) and abs(big["x"] - cxy[0]) <= 4 and abs(big["y"] - cxy[1]) <= 4)
        ok, err = quiet(["glow", str(wd_path), "--rect", ",".join(str(v) for v in CARD), "--from", "f58", "--to", "f62", "--name", "selftest"])
        g = json.loads((wd.probes_dir / "glow_selftest.json").read_text(encoding="utf-8")) if ok else {}
        check("glow around the card (glow)", "no flash", f"{len(g.get('flashes', []))} flash(es), {g.get('verdict')}" if g else f"error ({err})",
              bool(g) and not g.get("flashes"))
        ok, err = quiet(["plate", str(wd_path), "--from", "f60", "--to", "f60", "--name", "selftest"])
        pl = wd.root / "assets" / "selftest" / "f0060.png"
        if ok and pl.exists():
            import cv2

            im = cv2.imread(str(pl))
            px = im[int(cxy[1] * im.shape[0] / H), int(cxy[0] * im.shape[1] / W)].astype(int)
            check("background only (plate)", "the lime card is removed", f"pixel at the center of the card {hex_of(px[::-1])}", (px[1] - px[0]) < 60)
        else:
            check("background only (plate)", "a background image", f"error ({err})", False)
        ok, err = quiet(["bands", str(wd_path), "--from", "f0", "--to", "f20", "--strips", "10-60,660-710", "--name", "selftest"])
        check("background bands (bands)", "one survey per frame", "written" if ok and (wd.probes_dir / "bands_selftest.json").exists() else f"error ({err})",
              ok and (wd.probes_dir / "bands_selftest.json").exists())
        ex_dir = tmp / "export"
        ok, err = quiet(["export", str(wd_path), "-o", str(ex_dir), "--level", "mini"])
        pcard = json.loads((ex_dir / "card.json").read_text(encoding="utf-8")) if ok and (ex_dir / "card.json").exists() else {}
        n_prompts = len(list((ex_dir / "prompts").glob("*.md"))) if (ex_dir / "prompts").exists() else 0
        idx = json.loads((ex_dir / "index.json").read_text(encoding="utf-8")) if (ex_dir / "index.json").exists() else {}
        part = tmp / "export-partial"
        ok2, err2 = quiet(["export", str(wd_path), "-o", str(part), "--level", "mini", "--only", "transitions,sound", "--sequence", "1"])
        got_part = sorted(d.name for d in (part / "bricks").iterdir()) if ok2 and (part / "bricks").exists() else []
        check("modular export (bricks, sequences)", "16 bricks; partial export: music, sfx, transitions + 1 sequence",
              f"{len(idx.get('bricks', []))} bricks, {len(idx.get('sequences', []))} sequence(s); partial: {', '.join(got_part) or err2} + {len(list((part / 'sequences').iterdir())) if (part / 'sequences').exists() else 0} sequence(s)",
              len(idx.get("bricks", [])) == 16 and bool(idx.get("sequences")) and got_part == ["music", "sfx", "transitions"]
              and (part / "sequences").exists() and len(list((part / "sequences").iterdir())) == 1 and not (part / "card.json").exists())
        # each prompt exists only once: the overall brief in prompts/, the others in the module they serve
        homes = [ex_dir / "prompts" / "reproduce.md", ex_dir / "bricks" / "music" / "prompt.md", ex_dir / "bricks" / "recipe" / "scenario-template.md"]
        n_seq_prompts = len(list((ex_dir / "sequences").glob("*/prompt-video.md"))) if (ex_dir / "sequences").exists() else 0
        check("export package (export)", "card vre.card/1; brief, music, scenario and one video prompt per sequence, each only once",
              (f"{pcard.get('format')}, {sum(1 for h in homes if h.exists())}/3 overall prompts, {n_seq_prompts} sequence prompt(s) for {len((pcard.get('editing') or {}).get('sequences') or [])} sequence(s), "
               f"{n_prompts} file(s) in prompts/") if pcard else f"error ({err})",
              pcard.get("format") == "vre.card/1" and all(h.exists() for h in homes) and bool((pcard.get("editing") or {}).get("sequences"))
              and n_seq_prompts == len(pcard["editing"]["sequences"]) and n_prompts == 1)
    except Exception as e:
        check("study and export tools", "without error", f"error: {e}", False)

    # overlay pieces: a tip or a stem sticking out of a label, a banner with two tips. Read from their box alone,
    # they passed for very rounded rectangles and for pills (survey of a real video, December 2026).
    try:
        import cv2
        import numpy as np

        from .cmd_layers import measure_regions, segment

        im = np.full((1080, 1920, 3), (40, 30, 24), np.uint8)

        def _poly(pts, col):
            cv2.fillPoly(im, [np.array(pts, np.int32)], col, cv2.LINE_AA)

        def _rrect(x, y, w_, h_, r_, col):
            cv2.rectangle(im, (x + r_, y), (x + w_ - r_, y + h_), col, -1, cv2.LINE_AA)
            cv2.rectangle(im, (x, y + r_), (x + w_, y + h_ - r_), col, -1, cv2.LINE_AA)
            for cx_, cy_ in ((x + r_, y + r_), (x + w_ - r_, y + r_), (x + r_, y + h_ - r_), (x + w_ - r_, y + h_ - r_)):
                cv2.circle(im, (cx_, cy_), r_, col, -1, cv2.LINE_AA)

        cols = {"banner": (66, 42, 165), "label": (70, 140, 40), "bubble": (76, 100, 33), "pill": (188, 142, 5), "marker": (60, 60, 200),
                "disc": (230, 220, 210), "tree": (60, 150, 90), "slant": (40, 160, 220), "legs": (150, 60, 120)}
        _poly([(100, 140), (136, 100), (564, 100), (600, 140), (564, 180), (136, 180)], cols["banner"])           # 500 × 81, tips of 36 px
        cv2.rectangle(im, (700, 121), (855, 178), cols["label"], -1)                                              # body 156 × 58, sharp corners
        _poly([(760, 121), (778, 101), (796, 121)], cols["label"])                                                # its tip, 36 × 20, at the top
        _rrect(1000, 100, 268, 66, 12, cols["bubble"])                                                            # body 268 × 66, radius 12
        cv2.rectangle(im, (1128, 166), (1138, 189), cols["bubble"], -1)                                           # its stem, 11 × 23, at the bottom
        _rrect(100, 300, 300, 80, 40, cols["pill"])
        cv2.rectangle(im, (1200, 327), (1287, 384), cols["marker"], -1)
        _poly([(1200, 327), (1244, 300), (1287, 327)], cols["marker"])                                            # a tip as wide as the whole box
        cv2.circle(im, (1450, 350), 50, cols["disc"], -1, cv2.LINE_AA)
        cv2.circle(im, (1700, 300), 60, cols["tree"], -1, cv2.LINE_AA)                                            # a crown and its trunk:
        cv2.rectangle(im, (1692, 350), (1707, 425), cols["tree"], -1)                                             # not a label
        _poly([(100, 534), (140, 500), (470, 500), (430, 534)], cols["slant"])                                    # a scenery band cut on the slant
        cv2.rectangle(im, (600, 500), (679, 559), cols["legs"], -1)                                               # a body and its two legs
        cv2.rectangle(im, (610, 560), (624, 589), cols["legs"], -1)
        cv2.rectangle(im, (655, 560), (669, 589), cols["legs"], -1)
        im = cv2.GaussianBlur(im, (3, 3), 0)
        lab_, n_, int_, det_, thin_ = segment(im, 5.0, 40)
        regs_, _fit = measure_regions(im, lab_, n_, int_, det_, thin_)
        got = {k: next((r for r in regs_ if r["area_px"] > 1500 and near(r["fill"], col[::-1], 10)), None) for k, col in cols.items()}
        g = {k: (r or {}) for k, r in got.items()}
        lb, bu = g["label"].get("appendage") or {}, g["bubble"].get("appendage") or {}
        check("overlay pieces: tip, stem, banner with tips (regions)",
              "band with two tips of 36 px; label: body 156 × 58, tip 36 × 20 at the top, sharp corner; bubble: body 268 × 66 radius 12, stem 11 × 23 at the bottom; "
              "marker: box with one tip; pill, disc and tree unchanged; a band cut on the slant and a body with two legs are read neither as a banner nor as a label with a tip",
              (f"{g['banner'].get('shape')} of {(g['banner'].get('tips') or {}).get('len')} px; label: body "
               f"{'×'.join(str(v) for v in (g['label'].get('body') or [0, 0, 0, 0])[2:])}, {lb.get('kind')} {lb.get('w')} × {lb.get('len')} at the {lb.get('side')}, "
               f"radius {g['label'].get('corner_radius_px')}; bubble: body {'×'.join(str(v) for v in (g['bubble'].get('body') or [0, 0, 0, 0])[2:])} "
               f"radius {g['bubble'].get('corner_radius_px')}, {bu.get('kind')} {bu.get('w')} × {bu.get('len')} at the {bu.get('side')}; marker: {g['marker'].get('shape')}; "
               f"{g['pill'].get('shape')}, {g['disc'].get('shape')}, tree: {g['tree'].get('shape')}; slanted band: {g['slant'].get('shape')}; "
               f"two legs: {g['legs'].get('shape')}{', with a tip' if g['legs'].get('appendage') else ', without a tip'}"),
              all(got.values())
              and g["banner"]["shape"] == "two-tipped band" and abs(g["banner"]["tips"]["len"] - 36) <= 3
              and lb.get("kind") == "tip" and lb.get("side") == "top" and abs(lb["w"] - 36) <= 4 and abs(lb["len"] - 20) <= 3
              and abs(g["label"]["body"][2] - 156) <= 3 and abs(g["label"]["body"][3] - 58) <= 3 and g["label"]["corner_radius_px"] < 6
              and bu.get("kind") == "stem" and bu.get("side") == "bottom" and abs(bu["w"] - 11) <= 3 and abs(bu["len"] - 23) <= 3
              and abs(g["bubble"]["body"][3] - 66) <= 3 and abs(g["bubble"]["corner_radius_px"] - 12) <= 4
              and g["marker"]["shape"] == "one-tipped box" and g["pill"]["shape"] == "pill" and g["disc"]["shape"] == "disc"
              and not g["tree"].get("appendage") and g["tree"]["shape"] not in ("rectangle", "rounded rectangle", "pill")
              and not g["slant"].get("tips") and not g["legs"].get("appendage") and not g["legs"].get("tips"))
    except Exception as e:
        check("overlay pieces: tip, stem, banner with tips (regions)", "without error", f"error: {e}", False)

    # survey of a tableau: all the shapes of a held frame, then their sorting into depth layers.
    # Frame f60 is known: a plain background, a lime card with round corners, ten dark letters laid on it.
    try:
        ok, err = quiet(["regions", str(wd_path), "--t", "f60"])
        rj = wd.probes_dir / "regions_f0060.json"
        R = json.loads(rj.read_text(encoding="utf-8")) if ok and rj.exists() else {}
        regs = R.get("regions", [])
        bg = regs[0] if regs else None
        card = next((r for r in regs if near(r["fill"], LIME, 8) and r["area_px"] > 0.4 * CARD[2] * CARD[3]), None)
        letters = [r for r in regs if card and r.get("on") == card["id"] and not near(r["fill"], LIME, 40)]
        area = sum(r["area_px"] for r in regs)   # the small shapes are already counted in their carrier
        check("all the shapes of a frame (regions)",
              f"the background first, the card {CARD[0]},{CARD[1]} {CARD[2]}×{CARD[3]} radius 40 #d4fd19, at least 9 letters laid on it, the whole frame counted",
              (f"{len(regs)} shapes; background {bg['fill']}; card {card['x']},{card['y']} {card['w']}×{card['h']} radius {card['corner_radius_px']} {card['fill']}; "
               f"{len(letters)} dark shape(s) laid on the card; {100 * area / (W * H):.1f}% of the frame") if card and bg
              else f"error ({err})" if not ok else f"{len(regs)} shapes, card not found",
              bool(card and bg) and near(bg["fill"], (16, 20, 24), 6) and bg["area_px"] > 0.6 * W * H
              and abs(card["x"] - CARD[0]) <= 2 and abs(card["y"] - CARD[1]) <= 2 and abs(card["w"] - CARD[2]) <= 3 and abs(card["h"] - CARD[3]) <= 3
              and abs(card["corner_radius_px"] - 40) <= 5 and len(letters) >= 9 and abs(area - W * H) <= 0.001 * W * H)

        spec = {"name": "selftest", "image": 60, "family": "card on a plain background", "layers": [
            {"name": "background", "elements": [{"name": "background", "regions": [bg["id"]] if bg else []}]},
            {"name": "foreground", "elements": [{"name": "card", "role": "label", "boxes": [[CARD[0] - 4, CARD[1] - 4, CARD[2] + 8, CARD[3] + 8]], "note": "lime card and its text"}]}]}
        sp = tmp / "tableau_selftest.json"
        sp.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        ok2, err2 = quiet(["layers", str(wd_path), "--spec", str(sp)])
        td = wd.root / "tableaux" / "selftest"
        tcard = json.loads((td / "card.json").read_text(encoding="utf-8")) if (td / "card.json").exists() else {}
        els = {e["name"]: e for c in tcard.get("layers", []) for e in c.get("elements", [])}
        card_el = els.get("card") or {}
        cb = card_el.get("box") or [0, 0, 0, 0]
        tints = [t["color"] for t in card_el.get("tints", [])]
        plans = sorted(p.name for p in td.glob("layer_[0-9]*.png")) if td.exists() else []
        check("tableau sorted into layers (layers)",
              "two layers; the card in the foreground with its box and its two tints (lime, dark ink); the whole frame sorted; one plan per layer and one detail per element",
              (f"{len(tcard.get('layers', []))} layer(s); card {cb[0]},{cb[1]} {cb[2]}×{cb[3]}, {card_el.get('tone_count')} tone(s) {', '.join(tints[:3])}; "
               f"{100 * (tcard.get('coverage') or {}).get('assigned', 0):.1f}% sorted; {len(plans)} plan(s), {len(list((td / 'atlas').glob('*.png'))) if (td / 'atlas').exists() else 0} detail(s)")
              if tcard else f"error ({err2})",
              ok2 and len(tcard.get("layers", [])) == 2 and abs(cb[0] - CARD[0]) <= 2 and abs(cb[1] - CARD[1]) <= 2 and abs(cb[2] - CARD[2]) <= 3 and abs(cb[3] - CARD[3]) <= 3
              and card_el.get("tone_count") == 2 and any(near(t, LIME, 8) for t in tints) and any(near(t, (18, 34, 0), 14) for t in tints)
              and (tcard.get("coverage") or {}).get("assigned", 0) >= 0.995 and len(plans) == 2 and (td / "layer_plan.png").exists()
              and (td / "atlas" / "card.png").exists() and (td / "CARD.md").exists())

        # the vector drawing of the same tableau: the card with round corners must become four lines and four arcs again, and the render must match the frame
        dz = tcard.get("drawing") or {}
        gl, ge, n_l, n_c, n_paths = [], {}, -1, -1, 0
        try:
            import xml.etree.ElementTree as ET

            ns_ = "{http://www.w3.org/2000/svg}"
            root_ = ET.parse(td / "drawing.svg").getroot()
            gl = [g for g in root_.findall(f"{ns_}g") if g.get("data-layer")]
            ge = {g.get("data-element"): g for layer_ in gl for g in layer_.findall(f"{ns_}g")}
            cps = sorted(ge["card"].iter(f"{ns_}path"), key=lambda e_: -int(e_.get("data-area", 0))) if "card" in ge else []
            n_paths = len(cps)
            d0 = cps[0].get("d") if cps else ""
            n_l, n_c = d0.count("L"), d0.count("C")
        except Exception:
            pass
        check("vector drawing of a tableau (layers)",
              "one group per layer and per element; the card with round corners drawn in 20 lines and 16 curves at most; its letters drawn with it; "
              "the render of the drawing in the same tint as the frame over 98% of the area at least",
              f"{len(gl)} layer group(s), elements: {', '.join(ge) or 'none'}; card: {n_l} line(s), {n_c} curve(s), {n_paths} path(s) in its element; "
              f"same tint over {100 * dz.get('same_tint', 0):.1f}%; {dz.get('size_bytes', 0) / 1024:.0f} KB",
              len(gl) == 2 and "card" in ge and 4 <= n_l <= 20 and 4 <= n_c <= 16 and n_paths >= 10 and dz.get("same_tint", 0) >= 0.98 and (td / "drawing_render.png").exists())

        # a survey that forgets the card must be refused, and say what is missing
        spec2 = {"name": "selftest-incomplete", "image": 60, "layers": [spec["layers"][0]]}
        sp2 = tmp / "tableau_selftest_incomplete.json"
        sp2.write_text(json.dumps(spec2, ensure_ascii=False), encoding="utf-8")
        ok3, err3 = quiet(["layers", str(wd_path), "--spec", str(sp2)])
        f3p = wd.root / "tableaux" / "selftest-incomplete" / "card.json"
        f3 = json.loads(f3p.read_text(encoding="utf-8")) if f3p.exists() else {}
        missing = (f3.get("coverage") or {}).get("without_element", [])
        check("incomplete survey refused (layers)", "the card forgotten: the command fails and the card names the shape left without an element",
              f"{'refused' if not ok3 else 'accepted'} ({err3}); {len(missing)} shape(s) without an element, the largest {missing[0]['x']},{missing[0]['y']} {missing[0]['w']}×{missing[0]['h']}"
              if missing else f"{'refused' if not ok3 else 'accepted'} ({err3}); no shape reported",
              (not ok3) and bool(missing) and abs(missing[0]["x"] - CARD[0]) <= 2 and abs(missing[0]["w"] - CARD[2]) <= 3)

        # the list of tableaux: at least one held frame per shot, none in the final black; the status says what is left to survey
        ok4, err4 = quiet(["tableaux", str(wd_path)])
        ip = wd.root / "notes" / "tableaux" / "index.json"
        tabs = json.loads(ip.read_text(encoding="utf-8")).get("tableaux", []) if ip.exists() else []
        fr = [t["image"] for t in tabs]
        plans = [any(a_ <= f_ <= b_ for f_ in fr) for a_, b_ in ((0, CUTS[0] - 1), (CUTS[0], CUTS[1] - 1), (CUTS[1], N - 1))]
        ok5, err5 = quiet(["tableaux", str(wd_path), "--status"])
        index_md = wd.root / "tableaux" / "INDEX.md"
        table = index_md.read_text(encoding="utf-8") if index_md.exists() else ""
        double = "selftest-incomplete" in table.split("Cards not counted")[-1] if "Cards not counted" in table else False
        check("list and status of the tableaux (tableaux)", "at least one held frame in each of the three shots, none in the final black; the status writes its table, reports what is left to survey and sets the duplicate card apart",
              f"{len(fr)} tableau(x): {', '.join(f'f{f_}' for f_ in fr[:8])}; shots covered: {sum(plans)}/3; status {'refused' if not ok5 else 'accepted'}, table {'written' if index_md.exists() else 'missing'}, duplicate card {'set apart' if double else 'counted'}"
              if ok4 else f"error ({err4})",
              ok4 and all(plans) and 3 <= len(fr) <= 12 and all(f_ < 286 for f_ in fr) and (not ok5) and index_md.exists() and double)

        # the construction rules: the card, called "label" in the survey, must come out with its dimensions and its letters
        ok6, err6 = quiet(["rules", str(wd_path), "--min", "1"])
        rg = wd.root / "tableaux" / "rules" / "rules.json"
        G = json.loads(rg.read_text(encoding="utf-8")) if rg.exists() else {}
        case = ((((G.get("overlay") or {}).get("label") or {}).get("cases")) or [{}])[0]
        check("construction rules (rules)",
              f"the card, surveyed as a label: height {CARD[3]} px, radius 40 px, at least 9 letters laid on it; one role read in the survey, the other guessed from the name",
              (f"{G.get('tableaux', 0)} tableau(x), {G.get('elements', 0)} element(s), {G.get('guessed_roles', '?')} role(s) guessed; label: height {case.get('height')}, "
               f"radius {case.get('radius')}, {case.get('letters')} letter(s), capitals of {case.get('cap_height')} px")
              if G else f"error ({err6})",
              ok6 and bool(case) and abs((case.get("height") or 0) - CARD[3]) <= 4 and abs((case.get("radius") or 0) - 40) <= 6 and (case.get("letters") or 0) >= 9
              and G.get("guessed_roles") == 1 and (wd.root / "tableaux" / "rules" / "RULES.md").exists())

        # the "drawing" brick of the export package carries these rules, a sheet and the model tableau, and the package passes its consistency check
        dd = tmp / "export-drawing"
        ok7, err7 = quiet(["export", str(wd_path), "--only", "drawing", "-o", str(dd)])
        bd = dd / "bricks" / "drawing"
        got7 = sorted(p_.relative_to(bd).as_posix() for p_ in bd.rglob("*") if p_.is_file()) if bd.exists() else []
        check("\"drawing\" brick of the export package (export --only drawing)",
              "the rules, the direction page, the brief to fill, a sheet, the model tableau (card and drawing); package accepted by the consistency check",
              (f"{len(got7)} file(s): " + ", ".join(got7[:10]) + ("…" if len(got7) > 10 else "") + f"; package {'accepted' if ok7 else 'refused'}") if got7 else f"error ({err7})",
              ok7 and {"RULES.md", "DIRECTION.md", "prompt-tableau.md", "rules.json", "brick.json", "BRICK.md"} <= set(got7)
              and any(x_.startswith("sheets/") for x_ in got7) and any(x_.endswith(".svg") for x_ in got7) and any(x_.startswith("models/") and x_.endswith(".md") for x_ in got7))
    except Exception as e:
        check("survey of a tableau (regions, layers)", "without error", f"error: {type(e).__name__}: {e}", False)

    # what moves in a tableau: a clip where each gesture is dated and dimensioned
    try:
        T = MOVING
        clip = tmp / "moving.mp4"
        info("  pieces (clip of the moving pieces)…")
        _make_moving(clip)
        mwd = tmp / "moving"
        err8 = ""
        for argv in (["ingest", str(clip), "--workdir", str(mwd), "--force"], ["shots", str(mwd)], ["motion", str(mwd)], ["regions", str(mwd), "--t", f"f{T['image']}"]):
            ok8, e8 = quiet(argv)
            if not ok8:
                err8 = f"{argv[0]}: {e8}"
                break

        def around(b, m_=6):
            return [b[0] - m_, b[1] - m_, b[2] + 2 * m_, b[3] + 2 * m_]

        pvx, pvy = T["arm"]["pivot"]
        fl, dq = T["flag"]["box"], T["disc"][2]
        spec8 = {"name": "moving", "image": T["image"], "family": "synthetic", "layers": [
            {"name": "background", "elements": [{"name": "scenery", "boxes": [[0, 0, W, H]]}]},
            {"name": "subject", "elements": [
                {"name": "pedestal", "boxes": [around((160, 470, 260, 26), 3)]},
                {"name": "arm", "boxes": [[pvx - 4, pvy - 22, T["arm"]["length"] + 12, 44]], "except_tints": ["#c85040"]},
                {"name": "body", "boxes": [around((230, 330, 60, 140), 3)], "except_tints": ["#f0c83c"]},
                {"name": "cloth", "boxes": [[fl[0] - 2, fl[1] - 40, fl[2] + 8, fl[3] + 80]]},
                {"name": "card", "boxes": [around(T["card"][2])]},
                {"name": "disc", "boxes": [[dq[0] - dq[2] - 5, dq[1] - dq[2] - 5, 2 * dq[2] + 10, 2 * dq[2] + 10]]},
                {"name": "square", "boxes": [around(T["square"][1])]}]},
            {"name": "overlay", "elements": [{"name": "banner", "role": "banner", "boxes": [around(T["banner"][2])]},
                                             {"name": "label", "role": "label", "boxes": [around(T["label"][3])]}]}]}
        sp8 = tmp / "tableau_moving.json"
        sp8.write_text(json.dumps(spec8, ensure_ascii=False), encoding="utf-8")
        ok8a, e8a = quiet(["layers", str(mwd), "--spec", str(sp8)]) if not err8 else (False, err8)
        ok8b, e8b = quiet(["pieces", str(mwd), "--spec", str(sp8)]) if ok8a else (False, e8a)
        td8 = mwd / "tableaux" / "moving"
        mv = json.loads((td8 / "motion.json").read_text(encoding="utf-8")) if (td8 / "motion.json").exists() else {}
        E8 = {e["name"]: e for e in mv.get("elements", [])}

        def ent(name):
            return (E8.get(name) or {}).get("entry") or {}

        def piece(name):
            return (((E8.get(name) or {}).get("life") or {}).get("pieces") or [{}])[0]

        sce = (mv.get("scenery") or {}).get("moves") or []
        ban, lab, car, dis, sq = ent("banner"), ent("label"), ent("card"), ent("disc"), ent("square")
        check("what holds to the scenery and what holds to the screen (pieces)",
              f"the scenery slides {T['pan'][2]} px to the left from f{T['pan'][0]} to f{T['pan'][1]}; the banner stays on screen, the rest follows the scenery; pedestal and body fixed",
              (f"{len(sce)} overall move(s)" + (f": {sce[0]['dx']:+d} px from f{sce[0]['from']} to f{sce[0]['to']}" if sce else "") + "; banner: "
               f"{(E8.get('banner') or {}).get('attachment', '?')}; label: {(E8.get('label') or {}).get('attachment', '?')}; pedestal: {((E8.get('pedestal') or {}).get('life') or {}).get('gesture', '?')}, "
               f"body: {((E8.get('body') or {}).get('life') or {}).get('gesture', '?')}") if mv else f"error ({e8b})",
              ok8b and len(sce) == 1 and abs(sce[0]["dx"] + T["pan"][2]) <= 6 and abs(sce[0]["from"] - T["pan"][0]) <= 3 and abs(sce[0]["to"] - T["pan"][1]) <= 3
              and (E8.get("banner") or {}).get("attachment") == "screen" and all((E8.get(n_) or {}).get("attachment") == "scenery" for n_ in ("label", "arm", "card", "pedestal"))
              and all(((E8.get(n_) or {}).get("life") or {}).get("gesture") == "fixed" and not ent(n_) for n_ in ("pedestal", "body")))
        b0, b1, _b2, _lb = T["label"]
        crv = (lab.get("curve") or {}).get("values") or []
        crv_ok = (len(crv) >= 7 and (lab.get("curve") or {}).get("first_frame") == b0 and abs(crv[0] - 0.3) <= 0.05 and abs(crv[3] - 0.7) <= 0.05
                  and abs(max(crv) - 1.1) <= 0.03 and abs((lab.get("peak") or 0) - b1) <= 1)
        near_blue = sq.get("tint_before") and max(abs(int(sq["tint_before"][i:i + 2], 16) - v_) for i, v_ in zip((1, 3, 5), T["square"][2])) <= 14
        check("entries dated and dimensioned (pieces)",
              f"banner: opens in width from its center, f{T['banner'][0]} → f{T['banner'][1]}; label: born at f{b0} at ×0.30, grows by 0.13 per frame, overshoots to ×1.10 at f{b1}, "
              f"fully in place at f{_b2}; "
              f"card: slides in through the right edge, f{T['card'][0]} → f{T['card'][1]}; disc: fade f{T['disc'][0]} → f{T['disc'][1]}; square: changes tint at f{T['square'][0]}",
              (f"banner: {ban.get('gesture')} {ban.get('anchor')} f{ban.get('from')} → f{ban.get('to')}; label: {lab.get('gesture')} ×{lab.get('from_size')} {lab.get('anchor')} f{lab.get('from')} → f{lab.get('to')}, "
               f"overshoots ×{lab.get('overshoot')} at f{lab.get('peak')}, in place at f{lab.get('in_place')}, curve {' '.join(str(v) for v in crv[:9])}; card: {car.get('gesture')} {car.get('frame_edge')} f{car.get('from')} → f{car.get('to')}; disc: {dis.get('gesture')} f{dis.get('from')} → f{dis.get('to')}; "
               f"square: {sq.get('gesture')} {sq.get('tint_before')} f{sq.get('to')}") if mv else f"error ({e8b})",
              ok8b and ban.get("gesture") == "width" and ban.get("anchor") == "center" and abs(ban["from"] - T["banner"][0]) <= 2 and abs(ban["to"] - T["banner"][1]) <= 2
              and lab.get("gesture") == "scale" and abs(lab["from_size"] - 0.3) <= 0.05 and lab.get("anchor") == ["center", "center"] and abs(lab["from"] - b0) <= 2
              and 1.07 <= (lab.get("overshoot") or 0) <= 1.13 and abs((lab.get("in_place") or 0) - _b2) <= 2 and crv_ok
              and car.get("gesture") == "slide" and car.get("frame_edge") == "right" and abs(car["from"] - T["card"][0]) <= 2 and T["card"][1] - 6 <= car["to"] <= T["card"][1] + 2
              and dis.get("gesture") == "fade" and abs(dis["from"] - T["disc"][0]) <= 2 and abs(dis["to"] - T["disc"][1]) <= 2
              and sq.get("gesture") == "tint" and abs(sq["to"] - T["square"][0]) <= 1 and bool(near_blue))
        arm, flag = piece("arm"), piece("cloth")
        piv = (arm.get("pivots") or [{}])[0]
        bands = sorted(p_.name for p_ in (td8 / "pieces").glob("*.jpg")) if (td8 / "pieces").exists() else []
        card8 = (td8 / "CARD.md").read_text(encoding="utf-8") if (td8 / "CARD.md").exists() else ""
        check("moving pieces: pivot, loop, cloth (pieces)",
              f"arm: rotates by 38° around ({pvx}, {pvy}), in a loop of {T['arm']['period']} frames; cloth: changes silhouette in place, held by its left edge, in a loop of "
              f"{T['flag']['period']} frames; a sheet of the states, one strip per element that enters or moves, and the card that says so",
              (f"arm: {arm.get('gesture')} {arm.get('angle_deg')}° around ({piv.get('x')}, {piv.get('y')}), loop of {arm.get('period_frames')}; cloth: {flag.get('gesture')}, "
               f"held by {flag.get('held_by')}, loop of {flag.get('period_frames')}; {len(bands)} strip(s), sheet {'written' if (td8 / 'motion.jpg').exists() else 'missing'}, "
               f"card {'up to date' if 'What moves' in card8 else 'without motion'}") if mv else f"error ({e8b})",
              ok8b and arm.get("gesture") == "rotates" and abs((arm.get("angle_deg") or 0) - 38) <= 5 and abs((arm.get("period_frames") or 0) - T["arm"]["period"]) <= 2
              and piv and abs(piv["x"] - pvx) <= 6 and abs(piv["y"] - pvy) <= 6
              and flag.get("gesture") == "deforms" and abs((flag.get("period_frames") or 0) - T["flag"]["period"]) <= 2 and flag.get("held_by") == ["left"]
              and len(bands) >= 6 and (td8 / "motion.jpg").exists() and (td8 / "MOTION.md").exists() and "What moves" in card8)
    except Exception as e:
        check("what moves in a tableau (pieces)", "without error", f"error: {type(e).__name__}: {e}", False)

    # the tracer: three shapes of known geometry
    try:
        import numpy as np

        from . import tracer

        yy_, xx_ = np.mgrid[0:400, 0:400]
        disc = ((xx_ - 200) ** 2 + (yy_ - 200) ** 2 <= 100 ** 2).astype(np.uint8)
        p_d = tracer.trace(disc)
        pts_ = np.concatenate(tracer.polylines(p_d, 0.5))
        rad = np.hypot(pts_[:, 0] - 200.5, pts_[:, 1] - 200.5)
        rect = np.zeros((400, 400), np.uint8)
        rect[60:160, 50:250] = 1
        p_r = tracer.trace(rect)
        wrong = int(((tracer.coverage(p_r, rect.shape) > 0.5) != (rect > 0)).sum())
        line = np.zeros((400, 400), np.uint8)
        line[100:102, 50:250] = 1
        a_l = float(tracer.coverage(tracer.trace(line), line.shape).sum())
        check("tracing of a disc, a rectangle and a stroke (tracer)",
              "disc of radius 100 in 12 curves at most, within 0.6 px; rectangle in 4 lines, without a single wrong pixel; stroke 2 px wide: its area within 15%",
              f"disc: {tracer.count(p_d)[1]} curve(s), radius from {rad.min():.2f} to {rad.max():.2f}; rectangle: {tracer.count(p_r)[0]} line(s), {tracer.count(p_r)[1]} curve(s), "
              f"{wrong} wrong pixel(s); stroke: area {a_l:.0f} for 400",
              tracer.count(p_d)[1] <= 12 and abs(rad.min() - 100) <= 0.6 and abs(rad.max() - 100) <= 0.6 and tracer.count(p_r) == (4, 0) and wrong == 0 and abs(a_l - 400) <= 60)
    except Exception as e:
        check("tracing of a disc, a rectangle and a stroke (tracer)", "without error", f"error: {type(e).__name__}: {e}", False)

    # characters: every brick draws, the example scene holds together, and the check sees a movement broken on purpose
    try:
        kit = Path(__file__).resolve().parents[2] / "assets" / "characters"
        node = lambda *a: subprocess.run(["node", str(kit / "tools.mjs"), *a], text=True, capture_output=True)
        r = node("draw-all", str(kit))
        check("bricks of the characters (character)", "every brick of the three families, under eight angles", (r.stdout or r.stderr).strip()[:300], r.returncode == 0)
        r = subprocess.run(["node", str(kit / "styles" / "check.mjs")], text=True, capture_output=True)
        check("drawing styles (character style)", "flat, ink, riso, paper and pixel draw at every moment, the realistic actor holds together", (r.stdout or r.stderr).strip()[-300:], r.returncode == 0)
        r = node("check", str(kit))
        check("example scene (character check)", "a human, a dragon and an object hold together", (r.stdout or r.stderr).strip().splitlines()[-1], r.returncode == 0)
        for part, rule in (("head", "the body follows the pelvis"), ("feet", "planted feet do not slide")):
            r = node("check", str(kit), "--sabotage", part)
            seen = [x for x in r.stdout.splitlines() if "FAIL" in x and rule in x]
            check(f"movement broken on purpose: {part} (character check)", "refused", f"refused ({len(seen)} actor(s))" if seen and r.returncode == 1 else "accepted", bool(seen) and r.returncode == 1)
    except Exception as e:
        check("characters (character)", "without error", f"error: {type(e).__name__}: {e}", False)

    # world: feet planted for every species, the example journey planned and drawn, and an impossible walk refused
    try:
        kit = Path(__file__).resolve().parents[2] / "assets" / "world"
        node = lambda what, d: subprocess.run(["node", str(kit / "engine" / "tools.mjs"), what, str(d)], text=True, capture_output=True)
        r = node("check", kit)
        check("animals and example scene (world check)", "planted feet, scene drawn, legs against ground", (r.stdout or r.stderr).strip().splitlines()[-1], r.returncode == 0)
        plan = json.loads(node("plan", kit).stdout)
        check("example journey (world plan)", "to the stop, the scene, the retreat, without a gap", " → ".join(p["id"] for p in plan["pieces"]),
              [p["id"] for p in plan["pieces"]] == ["to_savanna", "savanna", "retreat"] and plan["frames"] == sum(p["frames"] for p in plan["pieces"]))
        with tempfile.TemporaryDirectory() as short:
            d = Path(short); (d / "scenes").mkdir(); shutil.copy(kit / "scenes" / "savanna.js", d / "scenes")
            (d / "trip.js").write_text('window.TRIP = { intro: false, music: false, stops: [{ id: "savanna", lon: 37, lat: -3, scene: "scenes/savanna.js" }], retreat: { views: [], earth: { lat: -46 } } };')
            r = node("plan", d); got = json.loads(r.stdout) if r.returncode == 0 else {"pieces": []}
            check("from a scene to the Earth, nothing else (world plan)", "the scene, then the retreat; no music", " → ".join(p["id"] for p in got["pieces"]) or r.stderr.strip()[-200:],
                  [p["id"] for p in got["pieces"]] == ["savanna", "retreat"] and got["music"] is False and got["pieces"][0]["in"] is False)
        with tempfile.TemporaryDirectory() as broken:
            d = Path(broken); (d / "scenes").mkdir(); shutil.copy(kit / "trip.js", d); shutil.copy(kit / "scenes" / "savanna.py", d / "scenes")
            src = (kit / "scenes" / "savanna.js").read_text()
            for name, old, new, seen in (("ground faster than the legs", "const ground = (t) => RUN * t, zph = (t) => ground(t)", "const ground = (t) => RUN * 1.2 * t, zph = (t) => RUN * t", "legs against ground"), ("random drawing", "const z = F.draw(", "o += Math.random(); const z = F.draw(", "pure function")):
                assert old in src
                (d / "scenes" / "savanna.js").write_text(src.replace(old, new)); r = node("check", d)
                hit = [x for x in r.stdout.splitlines() if "FAIL" in x and seen in x]
                check(f"scene broken on purpose: {name} (world check)", "refused", "refused" if hit and r.returncode == 1 else "accepted", bool(hit) and r.returncode == 1)
    except Exception as e:
        check("animals and journey (world)", "without error", f"error: {type(e).__name__}: {e}", False)

    # explain: the example film accepted, and defects put back on purpose refused
    try:
        from concurrent.futures import ThreadPoolExecutor
        from .cmd_character import _browser, _playwright
        kit = Path(__file__).resolve().parents[2] / "assets" / "explain"
        cases = {"as it is": None, "in a tall frame": None, "the lock": None, "the lock with punch, shakes and all": None, "the volcano with punch": None, "the coffee with punch, in a tall frame": None, "the story of the coat": None, "the notebook of the boat": None, "a notebook where the hand must be in two places": ("film.js", "book({", "ink(9.02, [[0, 0], [400, 300]], { d: 1 }); ink(9.1, [[900, 0], [400, 300]], { d: 1 }); book({", "hand"), "layers that flash when they start": ("kit.js", "|| (u < 1 && !T.some((e) => age(e) > 0))", "", "flashes"),
                 "the bare world": None, "a world where a part floats": ("film.js", "grey, 0, 2.15, 0)", "grey, 0, 2.3, 0)", "every part holds"), "a world where the camera goes through a pillar": ("film.js", "ball_.position.x - 5, 1.5, .3", "ball_.position.x - 3, 1.5, 1.1", "goes through nothing"),
                 "nothing on the first frame": ("film.js", "const IN = [-1.6", "const IN = [.4", "first frame"), "a name cut by the edge": ("film.js", "[1600, 680]]", "[1780, 680]]", "inside the frame"),
                 "no look chosen": ("film.js", "look({", "void ({", "no look chosen"), "a spot that appears for two frames in the middle of a shake": ("film.js", "  if (t < 9.9) { world(t, NIGHT);", "  if (t < 9.9) { world(t, NIGHT); if (t > 3.6 && t < 3.66) disc(1600, 300, 110, CREAM);", "flashes"),
                 "a chart without a source": ("film.js", ', source: "Source: Our World in Data, Population. Rounded."', "", "no source")}
        with tempfile.TemporaryDirectory() as root:
            def play(item):
                d = Path(root) / str(list(cases).index(item[0])); shutil.copytree(kit, d, ignore=shutil.ignore_patterns("examples")); _playwright(d)
                if item[0] == "the lock":
                    shutil.copy(kit / "examples" / "lock" / "film.js", d / "film.js")
                if "notebook" in item[0]:
                    shutil.copy(kit / ("starters/notebook.js" if item[1] else "examples/boat-notebook/film.js"), d / "film.js")
                    (d / "page.html").write_text((d / "page.html").read_text().replace('<script src="film.js">', '<script src="notebook.js"></script><script src="film.js">'))
                if "story" in item[0]:
                    shutil.copy(kit / "examples" / "coat-story" / "film.js", d / "film.js")
                    (d / "page.html").write_text((d / "page.html").read_text().replace('<script src="film.js">', '<script src="punch.js"></script><script src="story.js"></script><script src="film.js">'))
                if "punch" in item[0] or "shake" in item[0]:
                    shutil.copy(kit / "examples" / next(f"{k}-punch" for k in ("volcano", "coffee", "lock") if k in item[0] or k == "lock") / "film.js", d / "film.js")
                    (d / "page.html").write_text((d / "page.html").read_text().replace('<script src="film.js">', '<script src="punch.js"></script><script src="film.js">'))
                if "world" in item[0]:
                    shutil.copy(kit / "starters" / "world.js", d / "film.js")
                    (d / "page.html").write_text((d / "page.html").read_text().replace('<script src="film.js">', '<script src="three.js"></script><script src="world.js"></script><script src="film.js">'))
                if "tall" in item[0]:
                    (d / "page.html").write_text((d / "page.html").read_text().replace('width="1920" height="1080"', 'width="1080" height="1920"'))
                if item[1]:
                    f, old, new, _ = item[1]; src = (d / f).read_text(); assert src.count(old) == 1, old; (d / f).write_text(src.replace(old, new))
                return subprocess.run(["node", "check.mjs", "page.html"], cwd=d, env=_browser(), text=True, capture_output=True)
            with ThreadPoolExecutor(3) as pool:
                done = list(pool.map(play, cases.items()))
        for (name, case), r in zip(cases.items(), done):
            if case is None:
                check(f"example film, {name} (explain check)", "accepted", "accepted" if r.returncode == 0 else (r.stdout + r.stderr)[-300:], r.returncode == 0)
            else:
                hit = any(x.startswith("FAIL") and case[3] in x for x in r.stdout.splitlines())
                check(f"film broken on purpose: {name} (explain check)", "refused", "refused" if hit and r.returncode == 1 else "accepted", hit and r.returncode == 1)
        # the soundtrack: every impact heard at the second it was declared
        from .explain_sound import SR, build
        import wave
        wav, at = tmp / "cues.wav", [.5, 1.25, 2.0, 2.6]
        unknown = build(3.5, [{"t": t, "sound": s, "gain": 1} for t, s in zip(at, ("hit", "clack", "pop", "boom"))] + [{"t": 3, "sound": "nothing"}], None, wav)
        with wave.open(str(wav)) as w:
            e = np.abs(np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2).mean(1)).astype(float)
        e = e[:len(e) // 240 * 240].reshape(-1, 240).max(1)
        heard = [max(range(int(t * SR / 240) - 12, int(t * SR / 240) + 13), key=lambda i: e[i] - e[i - 2:i].max()) * 240 / SR for t in at]
        check("impacts in the soundtrack (explain sound)", "each within 10 ms of its second, an unknown sound named", f"{[round(1000 * (a - b)) for a, b in zip(heard, at)]} ms; {unknown}", all(abs(a - b) <= .01 for a, b in zip(heard, at)) and unknown == ["nothing"])
        from .explain_sound import REAL, RECORDED, _cue
        takes = [x for v in RECORDED.values() for x in v]
        bad = [x["file"] for x in takes if x["licence"] != "CC0-1.0" or not x["author"] or not x["page"] or not (REAL / x["file"]).is_file()]
        bad += [p.name for p in REAL.glob("*.ogg") if p.name not in {x["file"] for x in takes}]
        bad += [f"{s}: {len(x) / SR:.2f} s" for s in ("pencil", "scratch", "wind", "chalk") for d in (.05, 12) for x in [_cue(s, 1, d, 0)[0]] if abs(len(x) / SR - d) > .02 or not np.abs(x).max() > .01]
        check("the recorded sounds (explain sound)", "each with its file, its author, its source and its licence; a lasting one as long as asked", f"{len(takes)} recordings; faults: {bad}", len(takes) > 30 and not bad)
        # the voice: a recorded one (nothing to download), its words, its place in the film, and the faults that must be refused
        def voiced():  # its own names: this long test shares its variables
            from .explain_voice import speak, spread, words_of
            d = tmp / "spoken"
            shutil.copytree(kit, d, ignore=shutil.ignore_patterns("examples")); _playwright(d); (d / "voice" / "own").mkdir(parents=True)
            for name, f in (("one", 300), ("two", 500)):
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f={f}:d=1", "-af", "adelay=200,apad=pad_dur=0.2", str(d / "voice" / "own" / f"{name}.wav")], check=True)
            speak({"provider": "files"}, [(x, "", d / "voice" / f"{x}.wav") for x in ("one", "two")], d)
            from .explain_voice import QWEN, READY
            lens = [subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(READY / f"{v}-fr.wav")], capture_output=True, text=True).stdout.strip() for v in QWEN]
            check("the voices that are ready (explain voices)", "3 recordings of 2 to 8 s", ", ".join(lens), len(lens) == 3 and all(x and 2 < float(x) < 8 for x in lens))
            W = words_of("Elle tombe : c’est l’automne !")
            S = spread(W, [[.2, 1.2]])
            check("words of a line (explain voice)", "4 words, signs kept, from 0.2 to 1.2 s, in order", f"{W}, {S[0][0]:.2f} → {S[-1][1]:.2f}", len(W) == 4 and W[1].endswith(":") and abs(S[0][0] - .2) < .01 and abs(S[-1][1] - 1.2) < .01 and all(a < b for a, b in S))
            (d / "voice" / "voice.js").write_text("window.VOICE = " + json.dumps([{"id": x, "text": "Elle tombe : c’est l’automne !", "seconds": 1.4, "words": [[w, a, b] for w, (a, b) in zip(W, S)]} for x in ("one", "two")]))
            (d / "page.html").write_text((d / "page.html").read_text().replace('<script src="film.js">', '<script src="voice/voice.js"></script><script src="film.js">'))
            film = 'look({ bg: "#FFFFFF", ink: "#222222", accent: "#C4481F", font: "Arial" }); say("one", .5); %s film(%s, (t) => { disc(960, 400, 200, "#C4481F"); if (t > when("one", "automne")) disc(1400, 400, 90, "#222222"); captions(t); });'
            faults = {"as it should be": ('say("two", 2.5);', 5, None), "two lines at once": ('say("two", 1.2);', 5, "one at a time"), "a line cut by the end": ('say("two", 2.5);', 3, "cut by the end"), "a line never said": ("", 5, "never said"), "a word that is not in the line": ('say("two", 2.5); when("two", "hiver");', 5, "does not say")}

            def spoken(item):
                e = tmp / f"spoken-{list(faults).index(item[0])}"; shutil.copytree(d, e, symlinks=True); (e / "film.js").write_text(film % item[1][:2])
                return subprocess.run(["node", "check.mjs", "page.html"], cwd=e, env=_browser(), text=True, capture_output=True).stdout
            with ThreadPoolExecutor(3) as pool:
                for (name, (_, _, want)), r in zip(faults.items(), pool.map(spoken, faults.items())):
                    check(f"film with a voice: {name} (explain check)", "accepted" if want is None else "refused", r[-300:] if want is None and "FAIL" in r else "accepted" if "FAIL" not in r else "refused", "FAIL" not in r and bool(r) if want is None else any(x.startswith("FAIL") and want in x for x in r.splitlines()))
            build(5, [], {"bpm": 120, "ranges": [[0, 5]], "groove": "drive", "root": 55, "line": [0]}, wav, [(.5, d / "voice" / "one.wav"), (2.5, d / "voice" / "two.wav")])
            with wave.open(str(wav)) as w:
                x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2).mean(1).astype(float)

            def share(f, a, b):
                q = np.abs(np.fft.rfft(x[int(a * SR):int(b * SR)] * np.hanning(int(b * SR) - int(a * SR)))); k = round(f * (b - a)); return float(np.sqrt((q[k - 3:k + 4] ** 2).sum() / (q ** 2).sum()))
            got = [share(300, .8, 1.6), share(500, 2.8, 3.6), share(300, 3.9, 4.7)]
            check("a voice over the music (explain sound)", "each line at its place, in front of the music", ", ".join(f"{v:.2f}" for v in got), got[0] > .7 and got[1] > .7 and got[2] < .3)

        voiced()
    except Exception as e:
        check("explained films (explain)", "without error", f"error: {type(e).__name__}: {e}", False)

    # inspect: the cuts found, an incomplete grid refused at each step, and one line per cause in the report
    try:
        rv = tmp / "review"; shutil.rmtree(rv, ignore_errors=True)
        ok, err = quiet(["inspect", "start", str(video), "-o", str(rv)])
        g = json.loads((rv / "grid.json").read_text()); starts = [round(s["from"] * FPS) for s in g["shots"]]
        check("review: shots (inspect)", f"a shot starts at f{CUTS[0]} and f{CUTS[1]}", ", ".join(f"f{x}" for x in starts), ok and all(min(abs(c - x) for x in starts) <= 2 for c in CUTS[:2]))
        save = lambda: (rv / "grid.json").write_text(json.dumps(g))
        t0, t1 = g["shots"][0]["from"], g["shots"][0]["to"]; at = {f"{t0 + (t1 - t0) * k / 5:.2f}": [100, 100, 200, 150] for k in range(1, 5)}
        for s in g["shots"][1:]:
            s["empty"] = "nobody"
        parts = {"shape": {"expected": "one card", "at": dict(at)}, "gesture": {"expected": "it slides", "at": dict(at)}}
        g["shots"][0]["subjects"] = [{"name": "card", "kind": "object", "parts": parts}]; save()
        refused, why = quiet(["inspect", "crops", str(rv)])
        check("review: a part left out (inspect)", "refused", "accepted" if refused else "refused", not refused)
        parts["attachment"] = {"hidden": "nothing holds it"}; save()
        ok, err = quiet(["inspect", "crops", str(rv)]); early, _ = quiet(["inspect", "report", str(rv)])
        check("review: close-ups made, empty answers refused (inspect)", "made, refused", f"{'made' if ok and list((rv / 'pages').glob('*.jpg')) else 'missing'}, {'accepted' if early else 'refused'}", ok and bool(list((rv / "pages").glob("*.jpg"))) and not early)
        for x in ("shape", "gesture"):
            parts[x].update(seen="the card is cut in two halves", verdict="defect", level="obvious", when=float(list(at)[1]), cause="cut card")
        save(); ok, err = quiet(["inspect", "report", str(rv)]); text = (rv / "REPORT.md").read_text() if ok else err
        check("review: one line per cause (inspect)", "1 defect(s)", text.splitlines()[2] if ok else str(err), ok and text.splitlines()[2].startswith("1 defect(s)") and "also: card, gesture" in text)
    except Exception as e:
        check("review (inspect)", "without error", f"error: {type(e).__name__}: {e}", False)

    # energy: the cue sheet finds the two cuts again, and a video compared with itself is judged identical
    try:
        ok, err = quiet(["energy", str(wd_path), "--against", str(video)])
        prof = json.loads((wd.root / "data" / "energy.json").read_text(encoding="utf-8")) if ok else {}
        strong = [x["image"] for x in (prof.get("cue_sheet") or {}).get("key_moments") or []]
        cmp_ = json.loads((wd.root / "compare" / f"energy_{video.stem}.json").read_text(encoding="utf-8")) if ok else {}
        tf = (cmp_.get("over_time") or {}).get("key_moments") or {}
        vi = ((cmp_.get("over_time") or {}).get("per_second") or {}).get("activity") or {}
        check("energy cue sheet (energy)", f"key moments on the cuts f{CUTS[0]} and f{CUTS[1]}; the video finds itself",
              (f"key moments {', '.join('f%d' % i for i in strong[:8])}; {tf.get('found')}/{tf.get('reference')} found, {len(tf.get('extra') or [])} extra, "
               f"similarity {vi.get('similarity')}, {len(cmp_.get('gaps') or [])} gap(s)") if ok else f"error ({err})",
              ok and all(any(abs(i - c) <= 1 for i in strong) for c in CUTS) and tf.get("found") == tf.get("reference") and not tf.get("extra")
              and (vi.get("similarity") or 0) > 0.99 and not cmp_.get("gaps"))
        tr_dir = tmp / "export-transposition"
        ok, err = quiet(["export", str(wd_path), "-o", str(tr_dir), "--level", "mini", "--transpose"])
        bricks = sorted(d.name for d in (tr_dir / "bricks").iterdir()) if ok and (tr_dir / "bricks").exists() else []
        scen = (tr_dir / "SCENARIO.md").read_text(encoding="utf-8") if (tr_dir / "SCENARIO.md").exists() else ""
        en = tr_dir / "bricks" / "energy"
        check("transposition package (export --transpose)", "scenario to fill, cue sheet, sheet tool, no subject brick, no counter delivered",
              (f"{len(bricks)} bricks; scenario {'present' if scen else 'missing'}; cue sheet {'present' if (en / 'CUE_SHEET.md').exists() else 'missing'}; "
               f"sheet tool {'delivered' if (tr_dir / 'tools' / 'sheet.py').exists() else 'missing'}") if ok else f"error ({err})",
              ok and "{{" in scen and f"f{CUTS[0]}" in scen and (en / "CUE_SHEET.md").exists() and not list(tr_dir.rglob("check_energy.py"))
              and not {"theme", "texts", "editing", "recipe"} & set(bricks) and not (tr_dir / "sequences").exists() and (tr_dir / "tools" / "sheet.py").exists())
        # make: the way back, from the analysis to a production folder (a transposition with a prompt, a reproduction without)
        mk = tmp / "remake-transposition"
        shutil.rmtree(mk, ignore_errors=True)
        ok, err = quiet(["remake", str(wd_path), "a", "video", "for", "https://example.com", "about", "booking", "-o", str(mk)])
        mj = json.loads((mk / "remake.json").read_text(encoding="utf-8")) if ok and (mk / "remake.json").exists() else {}
        brief = (mk / "BRIEF.md").read_text(encoding="utf-8") if (mk / "BRIEF.md").exists() else ""
        prm = (mk / "PROMPT.md").read_text(encoding="utf-8") if (mk / "PROMPT.md").exists() else ""
        mr = tmp / "remake-reproduction"
        shutil.rmtree(mr, ignore_errors=True)
        made_bp = not (wd_path / "BLUEPRINT.md").exists()
        if made_bp:
            (wd_path / "BLUEPRINT.md").write_text("# Blueprint (selftest)\n", encoding="utf-8")
        ok2, err2 = quiet(["remake", str(wd_path), "-o", str(mr)])
        if made_bp:
            (wd_path / "BLUEPRINT.md").unlink()
        rbrief = (mr / "BRIEF.md").read_text(encoding="utf-8") if (mr / "BRIEF.md").exists() else ""
        check("way back (remake)", "with a prompt: scenario to fill, prompt kept with its site, brief at the video's format; without: blueprint and clean-room brief",
              (f"transposition: {mj.get('mode')}, scenario {'present' if (mk / 'modules' / 'SCENARIO.md').exists() else 'missing'}, "
               f"site {'noted' if 'https://example.com' in prm else 'missing'}; reproduction: {'blueprint and brief' if (mr / 'BLUEPRINT.md').exists() and rbrief else 'missing'}")
              if ok and ok2 else f"error ({err or err2})",
              ok and ok2 and mj.get("mode") == "transpose" and (mk / "modules" / "SCENARIO.md").exists() and "https://example.com" in prm
              and f"exactly {N} frames" in brief and "{{" not in brief and (mk / "render.mjs").exists()
              and (mr / "BLUEPRINT.md").exists() and (mr / "render.mjs").exists() and f"exactly {N} frames" in rbrief and "[" + "number]" not in rbrief)
        # list: what is there, in the global folder ($CAPY_HOME) and in a project's ./capy-motion/
        lr = tmp / "list-root"
        shutil.rmtree(lr, ignore_errors=True)
        la_dir = lr / "home" / "analyses" / wd_path.name  # the analysis, with the transposition package made above inside it
        la_dir.mkdir(parents=True)
        for n_ in ("meta.json", "data"):
            (la_dir / n_).symlink_to(wd_path / n_)
        (la_dir / "export-transposition").symlink_to(tr_dir, target_is_directory=True)
        (lr / "capy-motion" / "transpositions").mkdir(parents=True)
        (lr / "capy-motion" / "transpositions" / mk.name).symlink_to(mk, target_is_directory=True)
        (mk / "out").mkdir(exist_ok=True)
        (mk / "out" / "video.mp4").write_bytes(b"\0" * 10)
        buf = io.StringIO()
        old_home = os.environ.get("CAPY_HOME")
        os.environ["CAPY_HOME"] = str(lr / "home")
        try:
            with contextlib.redirect_stdout(buf):
                ok, err = run_step(parser, ["list", "--root", str(lr), "--json"])
        finally:
            os.environ.pop("CAPY_HOME") if old_home is None else os.environ.__setitem__("CAPY_HOME", old_home)
        try:
            lj = json.loads(buf.getvalue()) if ok else {}
        except ValueError:
            lj = {}
        la, lv = lj.get("analyses") or [], lj.get("videos") or []
        check("what is there (list)", "the analysis in the global folder with its export package, the project's transposition with its video",
              f"{len(la)} analysis, {sum(len(a['exports']) for a in la)} export package(s); {len(lv)} video folder(s), "
              f"{sum(len(v['videos']) for v in lv)} video file(s)" if ok else f"error ({err})",
              ok and len(la) == 1 and [e["kind"] for e in la[0]["exports"]] == ["export-transposition"] and len(lv) == 1
              and lv[0]["kind"] == "transposition" and len(lv[0]["videos"]) == 1)
    except Exception as e:
        check("energy and transposition", "without error", f"error: {e}", False)

    # export: layout (dimensioned elements, rendered on screen through the measured trajectory), mechanics as tables, consistency check
    try:
        import cv2

        from . import export_check as XC

        stem = f"campath_f{CUTS[0] + 2:04d}-f{CUTS[1] - 4:04d}_ref{CUTS[0] + 5:04d}"
        ok_c, err_c = quiet(["campath", str(wd_path), "--from", f"f{CUTS[0] + 2}", "--to", f"f{CUTS[1] - 4}", "--ref", f"f{CUTS[0] + 5}", "--every", "4"])
        ok_b, err_b = quiet(["blueprint", str(wd_path)])
        bp_path = wd.root / "blueprint.json"
        bp = json.loads(bp_path.read_text(encoding="utf-8")) if ok_b and bp_path.exists() else {}
        principle = ("The text rises in a linear fade on the card, without moving or changing scale, then stays in place until the cut. " * 3).strip()
        mark = [W // 2 - 100, H // 2 - 100, 200, 200]  # a centered square, in the world of the second scene (the screen at the reference frame)
        bp["scenes"] = [{"id": "card", "from": 0, "to": CUTS[0] - 1, "space": "screen", "camera": "fixed: only the text appears", "keyframes": [60]},
                        {"id": "world", "from": CUTS[0], "to": CUTS[1] - 1, "trajectory": stem, "keyframes": [CUTS[0] + 5, 160]},
                        {"id": "tracking", "from": CUTS[1], "to": N - 1}]
        bp["components"] = {"card": {"card": {"rect": list(CARD), "radius": 40, "color": "#d4fd19"},
                                     "ghost": {"rect": [20, 20, 60, 60], "present": [[0, 30]]}},  # shown from f0 to f30 only: absent from keyframe f60
                            "world": {"marker": {"rect": mark}}}
        bp["mechanics"] = [{"id": "fade", "name": "Text fade", "scene": "card", "from": 10, "to": 25, "principle": principle, "counts": {"texts": 1},
                            "tables": [{"title": "Text opacity", "columns": ["image", "opacity"], "rows": [[10, 0], [25, 1]], "source": "truth of the synthetic video"}]}]
        bp_path.write_text(json.dumps(bp, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        full = tmp / "export-full"
        ok, err = quiet(["export", str(wd_path), "-o", str(full)])
        lay = json.loads((full / "bricks" / "layout" / "brick.json").read_text(encoding="utf-8"))["content"] if (full / "bricks" / "layout" / "brick.json").exists() else {}
        at = {k["image"]: k for k in lay.get("at_keyframes") or []}

        def el(frame, name):
            return next((e for e in (at.get(frame) or {}).get("elements") or [] if e.get("name") == name), {})

        def close(e, exp, tol):
            return bool(e) and all(abs(e.get(k, -999) - v) <= tol for k, v in zip(("x", "y", "width", "height"), exp))

        e_card, e_ref, e_zoom = el(60, "card"), el(CUTS[0] + 5, "marker"), el(160, "marker")
        z = ZOOM[2]
        exp_zoom = [W / 2 - 100 * z, H / 2 - 100 * z, 200 * z, 200 * z]
        plan = full / "bricks" / "layout" / (at.get(60) or {}).get("plan", "missing")
        px = None
        if plan.exists():
            im = cv2.imread(str(plan))
            k = im.shape[1] / W
            px = im[int(round(CARD[1] * k)), int(round((CARD[0] + CARD[2] / 2) * k))].astype(int)  # middle of the top edge of the card: the dimension line passes there
        fmt = lambda e: f"{e.get('x', 0):.0f},{e.get('y', 0):.0f} {e.get('width', 0):.0f}×{e.get('height', 0):.0f}" if e else "missing"
        check("layout (export)", f"the card at f60: {CARD[0]},{CARD[1]} {CARD[2]}×{CARD[3]}; the world square at f160, after the ×{z:g} zoom: "
              f"{exp_zoom[0]:.0f},{exp_zoom[1]:.0f} {exp_zoom[2]:.0f}×{exp_zoom[3]:.0f}; one dimensioned plan per keyframe; an element dated outside its presence is not in it",
              (f"card {fmt(e_card)}; square at the reference {fmt(e_ref)}, at f160 {fmt(e_zoom)}; dimension line on the plan {hex_of(px[::-1]) if px is not None else 'missing'}; "
               f"element outside its presence {'placed anyway' if el(60, 'ghost') else 'left out'}")
              if ok or lay else f"error ({err or err_c or err_b})",
              close(e_card, CARD, 0.5) and close(e_ref, mark, 3) and close(e_zoom, exp_zoom, 8) and px is not None and px[0] > 150 and px[2] < 120 and not el(60, "ghost"))
        if not args.skip_text and "text" in parser.capy_commands:
            tx = next((t for t in (at.get(60) or {}).get("texts") or [] if "HELLO" in str(t.get("text", "")).upper()), {})
            txs = json.loads((full / "bricks" / "texts" / "brick.json").read_text(encoding="utf-8"))["content"]["texts"] if (full / "bricks" / "texts" / "brick.json").exists() else []
            row = next((t for t in txs or [] if "HELLO" in str(t.get("text", "")).upper()), {})
            exp = truth["text_box"]
            bxp = row.get("box") or [None, None, None, None]
            check("dated text box (export)", f"x {exp[0]}, w {exp[2]} at f60 as in the settled box, and the range of frames where the text is settled",
                  f"x {tx.get('x')}, w {tx.get('width')} at f60; settled box x {bxp[0]}, w {bxp[2]}, from f{row.get('settled_from')} to f{row.get('settled_to')}" if tx else "text missing from the keyframe",
                  bool(tx) and abs(tx["x"] - exp[0]) <= 4 and abs(tx["width"] - exp[2]) <= 8 and row.get("settled_from") is not None and 20 <= row["settled_from"] <= 30 and row.get("settled_to", 0) >= 80
                  and bxp[0] is not None and abs(bxp[0] - exp[0]) <= 4 and abs(bxp[2] - exp[2]) <= 8)
        cam = json.loads((full / "bricks" / "camera" / "brick.json").read_text(encoding="utf-8"))["content"] if (full / "bricks" / "camera" / "brick.json").exists() else {}
        cov = cam.get("coverage") or []
        state = lambda sc: " / ".join(r["camera"].split(";")[0] for r in cov if r.get("scene") == sc)
        pan = next((m_ for m_ in cam.get("moves") or [] if abs(m_.get("dx") or 0) > 50), {})
        check("complete camera path (export)", "three scenes: declared screen space, measured trajectory from f92 to f176 with its edges without keys, and a scene without measurement reported, "
              "whose pan is attributed neither to the camera nor to the elements",
              f"card: {state('card') or 'missing'}; world: {state('world') or 'missing'}; tracking: {state('tracking') or 'missing'}; pan: {pan.get('nature') or 'not attributed'}",
              state("card").startswith("no camera") and "measured trajectory" in state("world") and "no key" in state("world") and state("tracking").startswith("not measured")
              and any(r.get("scene") == "world" and r["from"] == CUTS[0] + 2 and r["to"] == CUTS[1] - 4 for r in cov) and bool(pan) and not pan.get("nature"))
        mec_md = (full / "bricks" / "mechanics" / "BRICK.md").read_text(encoding="utf-8") if (full / "bricks" / "mechanics" / "BRICK.md").exists() else ""
        tr_md = (full / "bricks" / "transitions" / "BRICK.md").read_text(encoding="utf-8") if (full / "bricks" / "transitions" / "BRICK.md").exists() else ""
        check("mechanics as tables, nothing cut (export)", "the whole principle (more than 300 characters), the table row by row, and all the columns of a transition",
              f"principle {'whole' if principle in mec_md else 'cut or missing'}; table {'present' if '| 25 | 1 |' in mec_md and 'Text opacity' in mec_md else 'missing'}; "
              f"transitions: sync {'present' if 'downbeat offset' in tr_md else 'missing'}, prompt {'present' if 'prompt (in English)' in tr_md else 'missing'}",
              len(principle) > 300 and principle in mec_md and "| 25 | 1 |" in mec_md and "Text opacity" in mec_md and "downbeat offset" in tr_md and "prompt (in English)" in tr_md)

        # the final fade of the synthetic video: the light drops from f286 on (f285 is still full); f298 and f299 fall below the black threshold
        tr_json = json.loads((full / "bricks" / "transitions" / "brick.json").read_text(encoding="utf-8"))["content"]["transitions"] if (full / "bricks" / "transitions" / "brick.json").exists() else []
        fade = next((t for t in tr_json if "fade" in str(t.get("type"))), {})
        check("fade dated on its frames (export)", "fade to black from f286 to f297, solid from f298",
              f"{fade.get('type')} from f{fade.get('from')} to f{fade.get('to')}, solid from f{fade.get('solid_from')} to f{fade.get('solid_to')}" if fade else "no fade in the brick",
              bool(fade) and fade.get("from") == 286 and fade.get("to") == 297 and fade.get("solid_from") == 298 and fade.get("solid_to") == N - 1)

        # the consistency check: the packages made pass, and each defect planted in a copy is found
        packs = {"full": full, "mini": tmp / "export", "partial": tmp / "export-partial", "transposition": tmp / "export-transposition"}
        reports = {k: XC.check(d) for k, d in packs.items() if d.exists()}
        check("consistency check: packages made (export)", "four packages, no error",
              "; ".join(f"{k}: {len(r['errors'])} error(s)" + (f" ({r['errors'][0]['rule']}: {r['errors'][0]['detail'][:90]})" if r["errors"] else "") for k, r in reports.items()) or "no package",
              len(reports) == 4 and all(not r["errors"] for r in reports.values()) and ok)
        bad = tmp / "export-defects"
        if bad.exists():
            shutil.rmtree(bad)
        shutil.copytree(full, bad)
        b_md = bad / "bricks" / "mechanics" / "BRICK.md"
        b_md.write_text(b_md.read_text(encoding="utf-8").replace(principle, principle[:120]), encoding="utf-8")                   # a text cut short
        (bad / "assets").mkdir(exist_ok=True)
        shutil.copyfile(bad / "bricks" / "style" / "tokens.css", bad / "assets" / "tokens.css")                                      # a duplicated file
        ry = bad / "bricks" / "rhythm" / "brick.json"
        d_ry = json.loads(ry.read_text(encoding="utf-8"))
        d_ry["content"]["downbeats"][1]["image"] += 3                                                                               # a grid that says something else than the cue sheet
        ry.write_text(json.dumps(d_ry, ensure_ascii=False, indent=1), encoding="utf-8")
        with (bad / "README.md").open("a", encoding="utf-8") as fh:
            fh.write("\nSee also `bricks/missing/plan.json`. The track is at 999 BPM.\n")                                           # a reference to nothing, a contradicted number
        fi = bad / "card.json"
        d_fi = json.loads(fi.read_text(encoding="utf-8"))
        d_fi["editing"]["transitions"] = d_fi["editing"]["transitions"][1:]                                                         # one transition fewer in the card than in the brick
        fi.write_text(json.dumps(d_fi, ensure_ascii=False, indent=1), encoding="utf-8")
        found = {e["rule"] for e in XC.check(bad)["errors"]}
        want = {"text cut or missing from the readable file": "text cut short", "the same file in two places": "duplicated file",
                "the bar grid is not the same everywhere": "contradicted grid", "number in a sentence contradicted by the measurement": "tempo contradicted in a sentence",
                "reference to a file missing from the package": "reference to nothing", "the card and the brick do not give the same list": "transition missing from the card"}
        ok_x, err_x = quiet(["export", str(wd_path), "-o", str(bad), "--check"])
        check("consistency check: planted defects (export --check)", "six planted defects, each found by its rule, and the command fails",
              f"found: {', '.join(v for k, v in want.items() if k in found) or 'none'}; missed: {', '.join(v for k, v in want.items() if k not in found) or 'none'}; "
              f"command {'refused' if not ok_x else 'accepted'}", set(want) <= found and not ok_x)

        # long narrated video: what shows only with rules written as whole sentences, transitions close together and sequences that meet in the black
        notes_p = wd.root / "notes" / "export.json"
        notes_p.parent.mkdir(parents=True, exist_ok=True)
        rule = ("A cut falls at the start of a sentence or a clause of the voice, a tenth of a second before it, and never on a beat of the music, "
                "whatever the length of the shot.")
        reason = "The first sentence contradicts the viewer before the fifth second, and the picture says the same thing without a word: we see only what the light shows."
        rule2 = ("A text on screen settles on its word or in the half second before it, whereas an illustration without text is placed freely within its sentence, "
                 "sometimes two seconds early.")
        reason2 = "Each part follows the same path, so the grammar learned in the first one serves the following ones without anyone needing to explain it again."
        mes = next((t for t in (wd.load_data("shots", required=False) or {}).get("transitions") or [] if not t.get("contains_cut")), None)
        pk = mes["peak_frame"] if mes else PAN[0] + 31  # the transition the measurement finds in the pan
        notes_p.write_text(json.dumps({
            "sequences": [{"from": 0, "to": CUTS[0] - 1, "role": "opening", "description": "Three vignettes slide above a bowl of grain."},
                          {"from": CUTS[0], "to": N - 3, "role": "middle", "inner_life": "A very visible film grain covers the whole picture."},
                          {"from": N - 2, "to": N - 1, "role": "final black"}],
            "sync_rules": [rule, rule2], "why_it_works": [reason, reason2],  # two of each: rendered as a list, as in the scenario to fill
            # the first gives its bounds, its type and the absence of blur: the export takes them up instead of assuming ± 4 frames of motion blur
            "transitions": [{"image": PAN[0] + 12, "name": "first push", "from": PAN[0] + 2, "to": PAN[0] + 22, "motion_blur": False, "type": "elements sliding"},
                            {"image": PAN[0] + 40, "name": "second push"},
                            # the third falls on a transition the measurement found: the analyst looked at it, its bounds and its verdict on blur prevail
                            {"image": pk, "name": "measured, refined", "from": pk - 5, "to": pk + 5, "motion_blur": True, "type": "whip pan"}],
            # all the text readings are discarded: their styles must not stay in the package
            "texts": [{"id": t["id"], "ignore": True} for t in (wd.load_data("text", required=False) or {}).get("tracks") or []]}, ensure_ascii=False), encoding="utf-8")
        long_ = tmp / "export-long"
        try:
            ok_l, err_l = quiet(["export", str(wd_path), "-o", str(long_)])
        finally:
            notes_p.unlink()
        rep = XC.check(long_) if (long_ / "index.json").exists() else {"errors": [{"rule": "package missing", "detail": str(err_l)}], "to_check": []}
        pol = [h for h in rep["to_check"] if "denied here" in h["rule"]]
        tr_p = long_ / "bricks" / "transitions" / "brick.json"
        tr_l = json.loads(tr_p.read_text(encoding="utf-8"))["content"]["transitions"] if tr_p.exists() else []
        pushes = [t for t in tr_l if t.get("name") in ("first push", "second push")]
        keys = [{(m.get("from"), m.get("to")): m for m in t.get("camera") or []} for t in pushes]
        shared = set(keys[0]) & set(keys[1]) if len(keys) == 2 else set()
        once = bool(shared) and all(sum(1 for k in keys if k[s].get("type")) == 1 and sum(1 for k in keys if k[s].get("see_transition")) == 1 for s in shared)
        ap1 = next((t for t in pushes if t.get("name") == "first push"), {})
        bounds = (ap1.get("from") == PAN[0] + 2 and ap1.get("to") == PAN[0] + 22 and ap1.get("duration_frames") == 21 and ap1.get("motion_blur") is False
                  and ap1.get("type") == "elements sliding")
        prec = next((t for t in tr_l if t.get("name") == "measured, refined"), {})
        precise = (mes is not None and prec.get("from") == pk - 5 and prec.get("to") == pk + 5 and prec.get("motion_blur") is True and prec.get("type") == "whip pan"
                   and "analyst" in str(prec.get("origin")))
        last_dir = next(iter(sorted((long_ / "sequences").glob("03-*"))), None) if (long_ / "sequences").exists() else None
        last_imgs = sorted(x.name for x in last_dir.glob("f*.jpg")) if last_dir else None  # f298 is still fading (standard deviation 4.5), f299 is all black
        check("package of a long narrated video (export)",
              f"no error; a move shared by two transitions described only once; a transition described by the analyst keeps its bounds, its type and its absence of blur; "
              f"a measured transition that the analyst refines takes its bounds and its verdict on blur; "
              f"the final sequence keeps f{N - 2} and leaves out f{N - 1}, all black; "
              "\"vignettes\" and \"bowl of grain\" do not pass for a vignetting or an image grain, \"very visible film grain\" does",
              (f"{len(rep['errors'])} error(s)" + (f" ({rep['errors'][0]['rule']}: {rep['errors'][0]['detail'][:70]})" if rep["errors"] else "")
               + f"; shared move {'described once' if once else 'described twice' if shared else 'not found'}; "
               f"analyst's transition: f{ap1.get('from')} → f{ap1.get('to')}, {ap1.get('duration_frames')} frames, \"{ap1.get('type')}\", blur {ap1.get('motion_blur')}; "
               f"measured transition refined: f{prec.get('from')} → f{prec.get('to')}, blur {prec.get('motion_blur')}, origin \"{prec.get('origin')}\"; "
               f"frames of the final sequence: {', '.join(last_imgs) if last_imgs else 'none'}; "
               f"{len(pol)} hint(s) of a denied property" + (f" ({pol[0]['detail'][:60]}…)" if pol else "")),
              ok_l and not rep["errors"] and once and bounds and precise and last_imgs == [f"f{N - 2:04d}.jpg"] and len(pol) == 1 and "film grain" in pol[0]["detail"])
        if not args.skip_text and "text" in parser.capy_commands:
            read = lambda name, key: (json.loads((long_ / "bricks" / name / "brick.json").read_text(encoding="utf-8"))["content"].get(key)
                                      if (long_ / "bricks" / name / "brick.json").exists() else None)
            tx_l, st_l = read("texts", "texts"), read("typography", "styles")
            check("text reading discarded by the analyst (export)", "neither text nor text style in the package when all the readings are discarded",
                  f"{len(tx_l or [])} text(s), {len(st_l or [])} style(s)", not tx_l and not st_l)
    except Exception as e:
        check("export: layout, mechanics, consistency", "without error", f"error: {type(e).__name__}: {e}", False)

    # resources of a product: a yellow disc that crosses a plain blue background, cited in a page
    try:
        import cv2
        import numpy as np

        prod = tmp / "product"
        (prod / "public").mkdir(parents=True, exist_ok=True)
        (prod / "components").mkdir(exist_ok=True)
        vw = cv2.VideoWriter(str(prod / "public" / "pill-jumps.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 24, (320, 240))
        for i in range(25):
            im = np.full((240, 320, 3), (235, 20, 10), np.uint8)
            cv2.circle(im, (80 + int(160 * (0.5 - 0.5 * math.cos(2 * math.pi * i / 24))), 120), 40, (40, 210, 250), -1, cv2.LINE_AA)
            vw.write(im)
        vw.release()
        (prod / "components" / "hero.tsx").write_text('export const HERO = { src: "/pill-jumps.mp4", label: "The pill that jumps for joy" };\n', encoding="utf-8")
        kit = tmp / "kit"
        ok, err = quiet(["kit", str(prod), "-o", str(kit)])
        inv = json.loads((kit / "inventory.json").read_text(encoding="utf-8")) if ok and (kit / "inventory.json").exists() else {}
        an = (inv.get("animations") or [{}])[0]
        v0 = (an.get("versions") or [{}])[0]
        use = (an.get("used_in") or [{}])[0]
        check("inventory of the resources (kit)", "1 animation on a plain blue background, cited in components/hero.tsx",
              f"{len(inv.get('animations') or [])} animation(s), background {v0.get('plain_background')}, cited in {use.get('file')}" if inv else f"error ({err})",
              len(inv.get("animations") or []) == 1 and bool(v0.get("plain_background")) and use.get("file") == "components/hero.tsx" and "jumps for joy" in (use.get("text") or "")
              and (kit / "INVENTORY.md").exists())
        cut = tmp / "cutout"
        ok, err = quiet(["cutout", str(prod / "public" / "pill-jumps.mp4"), "-o", str(cut)])
        meta = json.loads((cut / "cutout.json").read_text(encoding="utf-8")) if ok and (cut / "cutout.json").exists() else {}
        fr = cv2.imread(str(cut / "000.png"), cv2.IMREAD_UNCHANGED) if meta else None
        mid = fr[fr.shape[0] // 2] if fr is not None else None
        check("cutout on a plain background (cutout)", "24 frames in a loop, transparent background, opaque disc",
              (f"{meta.get('images')} frames, loop {'yes' if meta.get('loop') else 'no'}, opacity at the edge {int(fr[2, 2, 3])} and at the center of the disc {int(mid[40, 3])}"
               if fr is not None else f"error ({err})"),
              fr is not None and meta.get("images") == 24 and meta.get("loop") and fr.shape[2] == 4 and fr[2, -3, 3] < 10 and mid[40, 3] > 245 and (cut / "check.png").exists())
    except Exception as e:
        check("resources of a product", "without error", f"error: {e}", False)

    # review: sheets drawn from any file, then the kit (side-by-side video, sheets on the key moments and the gaps, page)
    try:
        import cv2
        import numpy as np

        from . import stills_core as S

        st = tmp / "sheets"
        ok, err = quiet(["stills", str(video), "--frames", "60,88-91", "--against", str(video), "--cols", "5", "--tile", "320", "-o", str(st / "pairs.png")])
        got = cv2.imread(str(st / "pairs.png")) if ok and (st / "pairs.png").exists() else None
        fr = S.read(video, [60, 90], width=320)
        rows_ = [[{"img": fr[60], "label": "f60"}, {"img": fr[90], "label": "f90"}], [{"img": fr[60], "label": "f60"}, {"img": fr[90], "label": "f90"}]]
        sheet, boxes = S.compose(rows_, headers=["A", "B"])
        arr = np.asarray(sheet)[:, :, ::-1]
        b60, b90, c60 = boxes[0], boxes[1], boxes[2]
        mid = lambda b: arr[b["y"] + int(b["h"] * 0.347), b["x"] + b["w"] // 2].astype(int)  # in the card, above the text
        same = int(np.abs(arr[b60["y"]:b60["y"] + b60["h"], b60["x"]:b60["x"] + b60["w"]].astype(int)
                          - arr[c60["y"]:c60["y"] + c60["h"], c60["x"]:c60["x"] + c60["w"]].astype(int)).max())
        ok2, err2 = quiet(["stills", str(tmp / "cutout"), "--every", "6", "--bg", "#102a2c", "-o", str(st / "folder.png")])
        folder = S.read(tmp / "cutout", [0, 6, 12, 18], width=120, bg=(0x2c, 0x2a, 0x10))
        check("sheet of any file (stills)", "f60 shows the lime card, f90 does not; the row below is the same picture; a folder of images reads too",
              (f"sheet {got.shape[1]}×{got.shape[0]}, f60 {hex_of(mid(b60)[::-1])}, f90 {hex_of(mid(b90)[::-1])}, gap between rows {same}, {len(folder)} images from the folder"
               if got is not None else f"error ({err})"),
              got is not None and near(hex_of(mid(b60)[::-1]), LIME, 24) and not near(hex_of(mid(b90)[::-1]), LIME, 60) and same == 0 and ok2 and len(folder) == 4
              and (st / "folder.png").exists())

        def kit_of(d):
            return json.loads((d / "review.json").read_text(encoding="utf-8")) if (d / "review.json").exists() else {}

        def probe(f):
            c = cv2.VideoCapture(str(f))
            out = (int(c.get(cv2.CAP_PROP_FRAME_COUNT)), int(c.get(cv2.CAP_PROP_FRAME_WIDTH)), round(c.get(cv2.CAP_PROP_FPS)))
            c.release()
            return out

        for stale in (tmp / "review-self", tmp / "review-variant"):  # with --keep, a folder kept from a previous run would skew the count of passes
            if stale.exists():
                shutil.rmtree(stale)
        k1 = tmp / "review-self"
        ok, err = quiet(["review", str(wd_path), str(video), "-o", str(k1)])
        d1 = kit_of(k1)
        pv = probe(k1 / "side-by-side.mp4") if (k1 / "side-by-side.mp4").exists() else (0, 0, 0)
        tf1 = d1.get("key_moments") or []
        page = (k1 / "index.html").read_text(encoding="utf-8") if (k1 / "index.html").exists() else ""
        check("review kit (review)", f"side-by-side video of {N} frames, the two key moments found with their sheet, nothing to review, page and summary written",
              (f"{pv[0]} frames at {pv[2]} fps, width {pv[1]}; {sum(1 for x in tf1 if x.get('state') == 'found')}/{len(tf1)} key moments found; "
               f"{len(d1.get('to_review') or [])} point(s) to review; page {'written' if page else 'missing'}") if ok else f"error ({err})",
              ok and abs(pv[0] - N) <= 1 and pv[2] == FPS and pv[1] >= 2 * 480 and len(tf1) >= 2 and all(x.get("state") == "found" for x in tf1)
              and all((k1 / x["sheet"]).exists() for x in tf1) and not d1.get("to_review") and '"vre.review/1"' in page
              and (k1 / "REVIEW.md").exists() and (k1 / "side-by-side_reference-sound.mp4").exists())

        # the same video, frozen from f170 to f200: the cut at f180 disappears, a jolt appears at f201, the picture stops in between
        variant = tmp / "variant.mp4"
        cap = cv2.VideoCapture(str(video))
        ff = subprocess.Popen(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-i", str(video), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "copy",
                               "-shortest", str(variant)], stdin=subprocess.PIPE)
        held, i = None, 0
        while True:
            okf, im = cap.read()
            if not okf:
                break
            if i == 170:
                held = im
            ff.stdin.write((held if held is not None and 170 <= i <= 200 else im).tobytes())
            i += 1
        cap.release()
        ff.stdin.close()
        ff.wait()
        k2 = tmp / "review-variant"
        ok, err = quiet(["review", str(wd_path), str(variant), "-o", str(k2)])
        d2 = kit_of(k2)
        items = d2.get("to_review") or []
        stop = next((x for x in items if x.get("kind") == "freeze"), None)
        lost = next((x for x in items if x.get("kind") == "missed"), None)
        extra = next((x for x in items if x.get("kind") == "extra"), None)
        seen = [x for x in items if not x["kind"].startswith("sound_")]  # a sound gap is listened to: it has no sheet
        check("review of a frozen variant (review)", "a freeze from f171 to f200, the key moment at f180 missed, an extra jolt at f201, each with its sheet",
              (f"freeze {'f%d → f%d' % (stop['from'], stop['to']) if stop else 'missing'}, missed {'f%d' % lost['from'] if lost else 'none'}, extra {'f%d' % extra['from'] if extra else 'none'}, "
               f"{sum(1 for x in seen if x.get('sheet') and (k2 / x['sheet']).exists())}/{len(seen)} sheets") if ok else f"error ({err})",
              ok and bool(stop) and stop["from"] <= 172 and stop["to"] >= 199 and bool(lost) and lost["from"] == CUTS[1] and bool(extra) and abs(extra["from"] - 201) <= 1
              and all(x.get("sheet") and (k2 / x["sheet"]).exists() for x in seen))

        # a second pass reviewed in the same folder: the table of passes builds itself
        ok, err = quiet(["review", str(wd_path), str(video), "-o", str(k2), "--no-video"])
        d3 = kit_of(k2)
        hist = d3.get("history") or []
        md = (k2 / "REVIEW.md").read_text(encoding="utf-8") if (k2 / "REVIEW.md").exists() else ""
        check("successive passes (review)", "two passes reviewed in the same folder: a table with two columns, the second with nothing to review and no stale video",
              (f"{len(hist)} pass(es): " + ", ".join(f"{h.get('file')} ({h.get('to_review')} point(s))" for h in hist)
               + f"; table {'present' if 'Pass 2' in md else 'missing'}; video of the previous pass {'left' if (k2 / 'side-by-side.mp4').exists() else 'removed'}") if ok else f"error ({err})",
              ok and len(hist) == 2 and hist[0].get("file") == variant.name and hist[0].get("to_review", 0) >= 3 and hist[1].get("to_review") == 0
              and "Pass 2" in md and not (k2 / "side-by-side.mp4").exists())
    except Exception as e:
        check("review (stills, review)", "without error", f"error: {e}", False)

    # Long read of a video with timestamps rounded to the millisecond (files that came from YouTube, webm remuxed to mp4):
    # ffmpeg then writes an error line for one frame in three; if nobody reads these lines, the reading freezes.
    try:
        import threading

        from .common import Video

        long_v = tmp / "timestamps_ms.mp4"
        N_LONG, START, COUNT = 4200, 200, 3600
        ffmpeg("-y", "-f", "lavfi", "-i", "testsrc2=s=64x36:r=60", "-t", f"{N_LONG / 60:g}", "-c:v", "libx264", "-preset", "ultrafast",
               "-pix_fmt", "yuv420p", "-video_track_timescale", "1000", str(long_v))
        seen = []

        def _read():
            for i, _img in Video(long_v, 60.0, N_LONG, 64, 36).frames(START, START + COUNT):
                seen.append(i)

        th = threading.Thread(target=_read, daemon=True)
        th.start()
        th.join(40)
        stuck = th.is_alive()
        if stuck:  # do not leave the frozen reader behind
            subprocess.run(["pkill", "-P", str(os.getpid()), "ffmpeg"], check=False)
        check("long read without freezing (millisecond timestamps)", f"{COUNT} frames read from f{START} to f{START + COUNT - 1}",
              f"reading frozen after {len(seen)} frame(s)" if stuck else f"{len(seen)} frames, from f{seen[0]} to f{seen[-1]}" if seen else "no frame",
              not stuck and len(seen) == COUNT and seen[0] == START and seen[-1] == START + COUNT - 1)
    except Exception as e:
        check("long read without freezing (millisecond timestamps)", "without error", f"error: {type(e).__name__}: {e}", False)

    # a project file never runs a program nor writes outside the voices folder
    try:
        from . import explain_voice as ev
        refused = []
        for name, cfg in (("a command in script.json", {"provider": "command", "command": ["touch", "x"]}), ("a voice name that climbs out", {"provider": "qwen", "voice": "../../x"})):
            try:
                ev._command(cfg) if cfg["provider"] == "command" else ev._qwen(cfg["voice"], "fr")
            except SystemExit:
                refused.append(name)
        check("voice settings that a project cannot abuse", "a command in script.json and a voice name with ../ both refused", "refused: " + (", ".join(refused) or "none"), len(refused) == 2)
    except Exception as e:
        check("voice settings that a project cannot abuse", "without error", f"error: {type(e).__name__}: {e}", False)

    # the help of each command: a "%" not doubled in a help text makes `capy <command> --help` fail
    try:
        import argparse

        subs = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
        broken = []
        for cname, sp in sorted(subs.choices.items()):
            try:
                sp.format_help()
            except Exception as e:
                broken.append(f"{cname} ({type(e).__name__})")
        check("help of each command (--help)", f"{len(subs.choices)} commands, none failing",
              f"{len(subs.choices) - len(broken)} of {len(subs.choices)}" + (f"; failing: {', '.join(broken)}" if broken else ""), not broken)
    except Exception as e:
        check("help of each command (--help)", "without error", f"error: {type(e).__name__}: {e}", False)

    width = max(len(r[0]) for r in rows)
    print(f"\nself-test on a synthetic video ({video.name}, text font: {truth['font']})")
    for name, expected, got, ok in rows:
        print(f"  {'OK  ' if ok else 'FAIL'}  {name:<{width}}  expected: {expected}  ·  measured: {got}")
    n_ok = sum(1 for r in rows if r[3])
    print(f"\n{n_ok}/{len(rows)} checks passed" + (f" · failed steps: {', '.join(failed_steps)}" if failed_steps else ""))
    if args.keep:
        print(f"kept in {tmp}")
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0 if n_ok == len(rows) and not failed_steps else 1
