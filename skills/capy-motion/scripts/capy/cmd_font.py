"""`capy font`: closest font to a text seen on screen; `capy fonts-fetch`: set of free fonts for comparison.

`capy font` does not claim to identify a font: it ranks the fonts AVAILABLE on the machine (system +
`~/.cache/vre/fonts` + given folders) by shape similarity with the crop, and gives alongside typographic
measurements that depend on no font (weight, width, x-height, slant, letter-spacing).
Many videos use a commercial font missing from the machine: the useful result is then
"the closest available" + the measured description.
"""
from __future__ import annotations

from pathlib import Path

from .common import Workdir, die, hex_of, info, make_sheet, parse_box, parse_time, save_image, save_json


def register(sub):
    p = sub.add_parser("font", help="closest available font for an on-screen text + typographic measurements")
    p.add_argument("workdir", nargs="?", help="analysis folder (not needed with --image)")
    p.add_argument("--t", help="time: seconds, m:ss or frame number (f300)")
    p.add_argument("--box", help="text area x,y,w,h in pixels or in 0-1 fractions (a single line of text)")
    p.add_argument("--track", help="id of a track of data/text.json (e.g. t05): takes its text and its ink box on a "
                                   "held frame (or at time --t), with a background margin")
    p.add_argument("--image", help="already saved crop (png/jpg) instead of --t/--box")
    p.add_argument("--text", help="exact text of the line (default: read by OCR)")
    p.add_argument("--top", type=int, default=8, help="number of candidates shown (default 8)")
    p.add_argument("--fonts-dir", action="append", default=[], help="additional font folder (repeatable)")
    p.add_argument("--all-scripts", action="store_true", help="also includes fonts of other scripts (CJK…) that have Latin letters")
    p.add_argument("--italics", action="store_true", help="includes italics even if the text looks upright")
    p.add_argument("--refresh-index", action="store_true", help="rereads all font files (ignores the cached index)")
    p.add_argument("--out", help="output folder (default: probes/ of the analysis folder, or next to the image)")
    p.set_defaults(func=cmd_font)

    p = sub.add_parser("fonts-fetch", help="downloads a set of free fonts (google/fonts) into ~/.cache/vre/fonts — network action")
    p.add_argument("--set", default="all", choices=["motion", "ui", "all"],
                   help="motion = display type and motion design, ui = interface and body text (default: all)")
    p.add_argument("--dir", help="destination folder (default: ~/.cache/vre/fonts)")
    p.add_argument("--dry-run", action="store_true", help="lists what would be downloaded, without downloading anything")
    p.set_defaults(func=cmd_fonts_fetch)


# ==========================================================================
# fonts-fetch
# ==========================================================================


def _http_get(url: str, timeout: float = 60.0) -> bytes:
    import urllib.request

    req = urllib.request.Request(url, headers={"User-Agent": "capy-fonts-fetch"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def cmd_fonts_fetch(args):
    import json
    import urllib.error
    import urllib.parse

    from .font_match import FONTS_DIR, build_index
    from .font_sets import FONT_SETS, REPO_API, REPO_RAW

    dest = Path(args.dir).expanduser() if args.dir else FONTS_DIR
    names = ["motion", "ui"] if args.set == "all" else [args.set]
    jobs = []
    for n in names:
        for folder, files in FONT_SETS[n].items():
            for f in files:
                jobs.append((folder, f))
    todo = [(folder, f) for folder, f in jobs if not (dest / folder.split("/")[1] / f).exists()
            or (dest / folder.split("/")[1] / f).stat().st_size == 0]
    print(f"network: {len(todo)} file(s) to download from github.com/google/fonts ({len(jobs) - len(todo)} already there) → {dest}")
    if args.dry_run:
        for folder, f in todo:
            print(f"  {REPO_RAW}{urllib.parse.quote(folder + '/' + f)}")
        return 0
    ok, failed, size = 0, [], 0
    listed: dict[str, list] = {}
    for i, (folder, f) in enumerate(todo, 1):
        fam_dir = dest / folder.split("/")[1]
        fam_dir.mkdir(parents=True, exist_ok=True)
        url = REPO_RAW + urllib.parse.quote(f"{folder}/{f}")
        try:
            data = _http_get(url)
        except urllib.error.HTTPError as e:
            data = None
            if e.code == 404:
                # file renamed in the repository: reread the family's folder and take its upright .ttf files
                try:
                    if folder not in listed:
                        listed[folder] = json.loads(_http_get(REPO_API + urllib.parse.quote(folder)).decode("utf-8"))
                    for ent in listed[folder]:
                        nm = ent.get("name", "")
                        if nm.lower().endswith(".ttf") and "italic" not in nm.lower() and ent.get("download_url"):
                            if not (fam_dir / nm).exists():
                                blob = _http_get(ent["download_url"])
                                (fam_dir / nm).write_bytes(blob)
                                size += len(blob)
                                ok += 1
                    info(f"  {folder}/{f} not found: folder reread through the API, current files taken instead")
                    continue
                except Exception as e2:  # noqa: BLE001
                    failed.append((folder, f, f"404 then {type(e2).__name__}"))
                    continue
            failed.append((folder, f, f"HTTP {e.code}"))
            continue
        except Exception as e:  # noqa: BLE001
            failed.append((folder, f, type(e).__name__))
            continue
        if not data or data[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf"):
            failed.append((folder, f, "unexpected content (not a font)"))
            continue
        (fam_dir / f).write_bytes(data)
        size += len(data)
        ok += 1
        if i % 20 == 0:
            info(f"  {i}/{len(todo)}…")
    print(f"downloaded: {ok} file(s), {size / 1e6:.1f} MB" + (f" · failures: {len(failed)}" if failed else ""))
    for folder, f, why in failed[:12]:
        print(f"  failed {folder}/{f}: {why}")
    faces = build_index(extra=[str(dest)] if args.dir else (), quiet=True)
    mine = [x for x in faces if str(dest) in x["path"]]
    print(f"comparison fonts: {len({x['family'] for x in mine})} families in {dest} · {len(faces)} Latin faces indexed in total")
    return 1 if failed and not ok else 0


# ==========================================================================
# font
# ==========================================================================


def _weight_text(ratio):
    from .text_measure import weight_class

    name, num = weight_class(ratio)
    return f"{name} (≈ {num})" if name else "not measured"


def _track_zone(tr: dict, frame: int | None, W: int, H: int) -> tuple[int, tuple[int, int, int, int]]:
    """Frame and area compared for a track: its ink box, widened by a background margin. Returns (frame, (x, y, w, h)).

    It is what a `--box` drawn by hand tight around the text would give. The crop saved by `capy text`
    (`crop_box`: the OCR box widened by 45%) is for seeing the text in its context; it may contain a
    glow, the edge of a card or a second line, and anything that is not the background would count there as
    ink: the silhouette compared to the fonts would no longer be the text's.

    `frame` imposed (--t): ink box measured at that frame (`path`), failing that the track's held box (`box`).
    Otherwise the frame is chosen in the held phase (after the entry, before the exit, full opacity): the one whose
    measured box is closest to the held box, and among equivalent ones the closest to `best_frame`.
    The track's best frame is not always held (end of an entry, text still enlarged), and its box
    may have picked up a neighbor that time: the held box, median of the whole phase, serves as a safeguard.
    """
    import math

    b = tr["box"]
    posed = (float(b["x"]), float(b["y"]), float(b["w"]), float(b["h"]))
    rows = {int(r[0]): [float(v) for v in r[1:6]] for r in tr.get("path") or []}
    if frame is not None:
        x, y, w, h = (rows[int(frame)] if int(frame) in rows else posed)[:4]
    else:
        frame = int(tr["best_frame"])
        lo = (tr.get("enter") or {}).get("settled_frame", tr.get("first_frame", 0))
        hi = (tr.get("exit") or {}).get("start_frame", tr.get("last_frame", 10 ** 9))

        def gap(r):
            return sum(abs(r[i] - posed[i]) for i in range(4)) / max(1.0, posed[3])

        steady = {f: r for f, r in rows.items() if lo <= f <= hi and (len(r) < 5 or r[4] >= 0.9)} or rows
        if steady:
            least = min(gap(r) for r in steady.values())
            frame = min((f for f, r in steady.items() if gap(r) <= least + 0.05), key=lambda f: (abs(f - frame), f))
            # this frame's box if it has the size of the held box, otherwise the held box itself
            r = steady[frame]
            same = abs(r[2] - posed[2]) <= max(3.0, 0.03 * posed[2]) and abs(r[3] - posed[3]) <= max(2.0, 0.05 * posed[3])
            x, y, w, h = r[:4] if same else posed
        else:
            x, y, w, h = posed
    # margin: enough for the crop's border to be background (it is used to measure its color), not enough to
    # reach the neighboring line
    m = max(6.0, 0.15 * h)
    x0, y0 = max(0, int(math.floor(x - m))), max(0, int(math.floor(y - m)))
    x1, y1 = min(W, int(math.ceil(x + w + m))), min(H, int(math.ceil(y + h + m)))
    return int(frame), (x0, y0, max(1, x1 - x0), max(1, y1 - y0))


def _read_target(args):
    """Returns (BGR crop, text, label, output folder, origin)."""
    import cv2

    wd = Workdir(args.workdir) if args.workdir else None
    if args.image:
        path = Path(args.image).expanduser()
        if not path.is_absolute() and wd and not path.exists():
            path = wd.root / args.image
        crop = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if crop is None:
            die(f"unreadable image: {path}")
        out_dir = Path(args.out).expanduser() if args.out else (wd.probes_dir if wd else path.parent)
        return crop, args.text, path.stem, out_dir, {"image": str(path)}
    if not wd:
        die("give an analysis folder with --t/--box or --track, or else --image")
    W, H = wd.size
    if args.track:
        data = wd.load_data("text", hint="text")
        tr = next((t for t in data.get("tracks", []) if t.get("id") == args.track), None)
        if not tr:
            die(f"track {args.track} missing from data/text.json")
        frame = max(0, min(wd.n_frames - 1, int(round(parse_time(args.t, wd.fps) * wd.fps)))) if args.t else None
        frame, box = _track_zone(tr, frame, W, H)
        text = args.text or tr["text"]
        label = f"{args.track}_f{frame:06d}"
        info(f"font: track {args.track}, frame f{frame}, area {box[0]},{box[1]},{box[2]},{box[3]} (the track's ink box + margin)")
    else:
        if not args.t or not args.box:
            die("--t and --box are required (or --track, or --image)")
        frame = max(0, min(wd.n_frames - 1, int(round(parse_time(args.t, wd.fps) * wd.fps))))
        box = parse_box(args.box, W, H)
        text = args.text
        label = f"f{frame:06d}_{box[0]}-{box[1]}-{box[2]}-{box[3]}"
    img = wd.video().get(frame)
    if img is None:
        die(f"frame {frame} unreadable")
    x, y, bw, bh = [int(v) for v in box]
    x, y = max(0, x), max(0, y)
    crop = img[y:y + bh, x:x + bw]
    if crop.size == 0:
        die("empty area: check --box")
    out_dir = Path(args.out).expanduser() if args.out else wd.probes_dir
    origin = {"frame": frame, "box": [x, y, bw, bh]}
    if args.track:
        origin["track"] = args.track
    return crop, text, label, out_dir, origin


def cmd_font(args):
    import time

    import cv2
    import numpy as np

    from .font_match import H0, best_for_face, build_index, face_label, target_from_crop, width_reference
    from .text_ocr import ocr_region

    t_start = time.time()
    crop, text, label, out_dir, origin = _read_target(args)
    if not text:
        lines, _, _ = ocr_region(crop, (0, 0, crop.shape[1], crop.shape[0]))
        lines.sort(key=lambda l: -l["box"][2] * l["box"][3])
        if not lines:
            die("no text read in this area: give it with --text")
        text = " ".join(lines[0]["text"].split())
        if len(lines) > 1:
            info(f"several lines in the area: only the largest is compared (\"{text}\"). Tighten --box on one line.")
            x, y, w, h = lines[0]["box"]
            pad = 0.35 * h
            y0, y1 = int(max(0, y - pad)), int(min(crop.shape[0], y + h + pad))
            x0, x1 = int(max(0, x - pad)), int(min(crop.shape[1], x + w + pad))
            crop = crop[y0:y1, x0:x1]
    text = " ".join(text.split())
    target = target_from_crop(crop, text)
    if target is None:
        die("cannot separate the text from the background in this area (contrast too low?)")
    T = target["T"]

    faces = build_index(extra=args.fonts_dir, refresh=args.refresh_index)
    slanted = target.get("slant_deg") is not None and abs(target["slant_deg"]) >= 5.0
    needed = {c for c in text if not c.isspace()}
    pool = []
    for f in faces:
        if not needed.issubset(set(f["chars"])):
            continue
        if f["cjk"] and not args.all_scripts:
            continue
        if f["italic"] and not (slanted or args.italics):
            continue
        if f["family"].startswith(".") and "SF" not in f["family"]:
            continue
        pool.append(f)
    if not pool:
        die("no available font contains all the characters of this text")
    info(f"font: \"{text}\" compared to {len(pool)} faces ({len({f['family'] for f in pool})} families)…")
    results = []
    for i, f in enumerate(pool, 1):
        try:
            r = best_for_face(f, text, target)
        except Exception:
            r = None
        if r:
            r["face"] = f
            results.append(r)
        if i % 250 == 0:
            info(f"  {i}/{len(pool)}…")
    if not results:
        die("no font could be rendered")
    results.sort(key=lambda r: -r["score"])
    # at most two settings per family in the ranking, to see different families
    top, per_family = [], {}
    for r in results:
        fam = r["face"]["family"]
        if per_family.get(fam, 0) >= 2:
            continue
        per_family[fam] = per_family.get(fam, 0) + 1
        top.append(r)
        if len(top) >= max(1, args.top):
            break

    wref = width_reference(text, target)
    best = top[0]
    # thresholds calibrated on texts rendered in a known font then degraded (blur, noise, JPEG): the right
    # family comes out between 77 and 90, a related family around 78-80, another family below 62
    second = next((r for r in top[1:] if r["face"]["family"] != best["face"]["family"]), None)
    gap = best["score"] - second["score"] if second else 0.0
    verdict = ("very close: same family or a clone" if best["score"] >= 85 else
               "close: possibly the same family, or a close relative (good substitute)" if best["score"] >= 75 else
               "moderate similarity: the original font is probably not on this machine (commercial?)" if best["score"] >= 62 else
               "no available font really looks alike: rely on the measurements above")
    if second:
        verdict += f" · gap to the next family: {gap:.1f} point(s)" + (" (clear)" if gap >= 8 else " (several families are on a par)" if gap < 3 else "")
    serif_votes = [r["face"]["serif"] for r in top[:5] if r["face"]["serif"] is not None]
    serif = None
    if serif_votes:
        serif = sum(1 for v in serif_votes if v) > len(serif_votes) / 2

    # ---- comparison sheet: the original on top, then each candidate overlaid on the original
    def gray_tile(a):
        g = (np.clip(a, 0, 1) * 255).astype(np.uint8)
        return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)

    def overlay_tile(a, b):
        # original in red, candidate in cyan: white where they coincide
        ta, tb = (np.clip(a, 0, 1) * 255).astype(np.uint8), (np.clip(b, 0, 1) * 255).astype(np.uint8)
        return np.dstack([tb, tb, ta])

    pad = 10
    def padded(tile):
        return cv2.copyMakeBorder(tile, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0))

    # the original, framed like the silhouettes (ink box + same margin) so that all rows line up to the eye
    bx0, by0, bx1, by1 = target["ink_box_src"]
    m = pad * (by1 - by0) / float(H0)
    sx0, sy0 = int(max(0, round(bx0 - m))), int(max(0, round(by0 - m)))
    sx1, sy1 = int(min(crop.shape[1], round(bx1 + m))), int(min(crop.shape[0], round(by1 + m)))
    src = crop[sy0:sy1, sx0:sx1] if (sx1 - sx0 > 4 and sy1 - sy0 > 4) else crop
    k = (T.shape[1] + 2 * pad) / float(src.shape[1])
    src_tile = cv2.resize(src, (T.shape[1] + 2 * pad, max(8, int(round(src.shape[0] * k)))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    tiles = [src_tile, padded(gray_tile(T))]
    labels = ["original (crop)", f"original, silhouette · \"{text[:60]}\""]
    colors = [None, None]
    for i, r in enumerate(top, 1):
        name, setting = face_label(r["face"], r.get("variation"))
        ov = r.get("overlay")
        tiles.append(padded(overlay_tile(T, ov if ov is not None else np.zeros_like(T))))
        labels.append(f"{i}. {name}" + (f" [{setting}]" if setting else "") + f" · score {r['score']:.1f} · IoU {r['iou']:.2f} · letter-spacing {r['tracking_em'] * 1000:+.0f}/1000 em")
        colors.append((120, 230, 120) if i == 1 else None)
    tile_w = min(1960, max(700, T.shape[1] + 2 * pad))
    sheet = make_sheet(tiles, labels, cols=1, tile_w=tile_w, label_h=22, label_colors=colors,
                       title="red = original · cyan = candidate · white = identical")
    out_dir.mkdir(parents=True, exist_ok=True)
    sheet_path = out_dir / f"font_{label}.png"
    save_image(sheet_path, sheet)

    def r2(v, n=3):
        return round(float(v), n) if v is not None else None

    measures = {
        "cap_height_px": r2(target["cap_h"], 1), "cap_basis": target["cap_basis"], "ink_height_px": r2(target["ink_h_px"], 1),
        "x_height_ratio": r2(target["x_ratio"]), "stroke_ratio": r2(target["stroke_ratio"]),
        "weight_class": _weight_text(target["stroke_ratio"]), "stroke_contrast": r2(target["stroke_contrast"], 2),
        "slant_deg": r2(target["slant_deg"], 1), "letter_gap_ratio": r2(target["gap_ratio"]),
        "width_vs_reference": {"reference": wref["reference"], "ratio": r2(wref["ratio"]), "class": wref["class"]} if wref else None,
        "serif": {"value": serif, "basis": "ranking of the best candidates (not measured on the pixels)"},
        "ink_color": hex_of(target["ink"]), "background": hex_of(target["bg"]),
    }
    cands = []
    for i, r in enumerate(top, 1):
        name, setting = face_label(r["face"], r.get("variation"))
        cands.append({"rank": i, "font": name, "family": r["face"]["family"], "style": r["face"]["style"], "setting": setting or None,
                      "variation": r.get("variation"), "score": r2(r["score"], 1), "iou": r2(r["iou"]), "chamfer": r2(r["chamfer"], 4),
                      "tracking_em": r2(r["tracking_em"], 4), "natural_width_ratio": r2(r.get("natural_width")),
                      "path": r["face"]["path"], "index": r["face"]["index"], "serif": r["face"]["serif"]})
    json_path = sheet_path.with_suffix(".json")
    save_json(json_path, {"text": text, "origin": origin, "measures": measures, "candidates": cands, "verdict": verdict,
                          "compared_faces": len(pool), "compared_families": len({f["family"] for f in pool}),
                          "note": "similarity ranking among the fonts available on this machine; this is not an identification"})

    # ---- summary
    print(f"font: \"{text}\" · {len(pool)} faces compared ({len({f['family'] for f in pool})} families) · {time.time() - t_start:.0f} s")
    print("measurements (independent of any font):")
    cap = f"{target['cap_h']:.0f} px ({target['cap_basis']})" if target["cap_h"] else "not measured"
    print(f"  cap height: {cap}")
    if target["x_ratio"]:
        print(f"  x-height / cap height: {target['x_ratio']:.2f}")
    if target["stroke_ratio"]:
        print(f"  stroke thickness / cap height: {target['stroke_ratio']:.3f} → weight {_weight_text(target['stroke_ratio'])}"
              + (f" · thick/thin stroke contrast {target['stroke_contrast']:.2f}" if target["stroke_contrast"] else ""))
    if wref:
        print(f"  width: ×{wref['ratio']:.2f} relative to {wref['reference']} at the same height → {wref['class']} (letter-spacing included)")
    if target["slant_deg"] is not None:
        print(f"  slant: {target['slant_deg']:.1f}° → {'italic / oblique' if slanted else 'upright'}")
    if target["gap_ratio"] is not None:
        print(f"  median gap between letters: {target['gap_ratio']:.3f} × cap height")
    print(f"  serifs: {'yes' if serif else 'no' if serif is not None else 'undetermined'} (from the best candidates, not measured on the pixels)")
    if target["ink_h_px"] < 20:
        print("  warning: text less than 20 px high, weight and shape details unreliable")
    print("closest candidates (among the available fonts — this is not an identification):")
    print(f"  {'#':>2}  {'score':>5}  {'IoU':>4}  {'chamf.':>6}  {'lsp.':>8}  font")
    for c in cands:
        print(f"  {c['rank']:>2}  {c['score']:>5.1f}  {c['iou']:>4.2f}  {c['chamfer']:>6.4f}  {c['tracking_em'] * 1000:>+5.0f}/1000  "
              f"{c['font']}" + (f" [{c['setting']}]" if c['setting'] else ""))
    print(f"verdict: {verdict}")
    print(f"sheet:  {sheet_path}")
    print(f"detail: {json_path}")
    return 0
