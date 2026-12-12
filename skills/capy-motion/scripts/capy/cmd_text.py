"""`capy ocr` and `capy text`: read the text of a frame, and follow all the text of a video over time.

`capy text` works in four steps:
1. coarse pass: OCR of the whole frame every N frames;
2. refinement: rereading of every frame where something changes (appearance, disappearance, content,
   movement), then targeted, enlarged rereading of a track's area when the OCR missed it;
3. pixel measurements: ink and background colors, cap height, weight, then frame-by-frame
   measurements (ink, opacity, sharpness, position, size) around the entry and the exit of each track;
4. synthesis: classified entries/exits, styles, blocks and alignments, timeline, frame strips.
"""
from __future__ import annotations

import math
from collections import Counter

from .common import Workdir, add_workdir, color_name, die, hex_of, info, make_sheet, parse_box, parse_time, save_image, tc

CACHE_VERSION = 3


def register(sub):
    p = sub.add_parser("ocr", help="reads the text of a frame or a crop: text, box, height, confidence")
    add_workdir(p)
    p.add_argument("--t", required=True, help="time: seconds (12.5), m:ss (0:12.5) or frame number (f300)")
    p.add_argument("--crop", help="area x,y,w,h in pixels or in 0-1 fractions; enlarged before reading if it is small")
    p.add_argument("--scale", type=float, help="forced enlargement of the crop (default: automatic, between 1 and 4)")
    p.add_argument("--save", action="store_true", help="writes the annotated image (numbered boxes) and the JSON into probes/")
    p.add_argument("--min-height", type=float, default=0.0, help="ignores lines whose box is less than PX high")
    _engine_args(p)
    p.set_defaults(func=cmd_ocr)

    p = sub.add_parser("text", help="all the text over time: tracks, sizes, colors, entries/exits, styles → data/text.json")
    add_workdir(p)
    p.add_argument("--step", type=int, default=0, help="step of the coarse pass, in frames (default: ~1/6 s; 1 = read everything)")
    p.add_argument("--from", dest="t_from", help="start of the analysis (seconds, m:ss or f123)")
    p.add_argument("--to", dest="t_to", help="end of the analysis (seconds, m:ss or f123)")
    p.add_argument("--min-height", type=float, default=0.0,
                   help="minimum height (OCR line box, ≈ 1.5 × the cap height) a track must reach, in px (default: 1.5%% of the frame height)")
    p.add_argument("--max-gap", type=int, default=0, help="maximum gap, in frames, to join two readings of the same text (default: 0.5 s)")
    p.add_argument("--no-refine", action="store_true", help="stops after the coarse pass (fast, bounds within ±step)")
    p.add_argument("--fresh", action="store_true", help="ignores the readings cache (data/text_ocr.json)")
    p.add_argument("--no-strips", action="store_true", help="does not write the entry/exit frame strips")
    p.add_argument("--no-bands", action="store_true",
                   help="coarse pass on the full frame only (faster; Vision may then miss a thin isolated line)")
    _engine_args(p)
    p.set_defaults(func=cmd_text)


def _engine_args(p):
    p.add_argument("--engine", default="auto", choices=["auto", "vision", "tesseract"], help="OCR engine (default: Apple Vision, otherwise tesseract)")
    p.add_argument("--lang", help="comma-separated languages (default: en-US,fr-FR)")
    p.add_argument("--correction", action="store_true",
                   help="turns on dictionary correction (off by default: interface text is not prose)")


def _langs(args):
    from .text_ocr import DEFAULT_LANGS

    return [s.strip() for s in args.lang.split(",") if s.strip()] if args.lang else list(DEFAULT_LANGS)


def _frame_of(value, fps: float, n: int, default: int) -> int:
    if value is None:
        return default
    return max(0, min(n - 1, int(round(parse_time(value, fps) * fps))))


# ==========================================================================
# capy ocr
# ==========================================================================


def cmd_ocr(args):
    import cv2

    from .text_measure import measure_line
    from .text_ocr import ocr_region, pick_engine
    from .text_track import clean_text, latin_only_for

    wd = Workdir(args.workdir)
    W, H = wd.size
    f = _frame_of(args.t, wd.fps, wd.n_frames, 0)
    video = wd.video()
    img = video.get(f)
    if img is None:
        die(f"frame {f} unreadable")
    box = parse_box(args.crop, W, H)
    engine = pick_engine(args.engine)
    langs = _langs(args)
    # whole frame: full frame + two overlapping bands (Vision sometimes misses a thin isolated line on the full frame)
    lines, scale, (ox, oy) = ocr_region(img, box, scale=args.scale, engine=engine, langs=langs, correction=args.correction,
                                        robust=not box)
    latin = latin_only_for(langs)
    rows = []
    for ln in lines:
        if ln["box"][3] < args.min_height:
            continue
        text = clean_text(ln["text"], latin)
        m = measure_line(img, ln["box"], text)
        rows.append({
            "text": text, "box": [round(v) for v in ln["box"]], "height": round(ln["box"][3], 1), "confidence": round(ln["conf"], 2),
            "cap_height": round(m["cap_h"], 1) if m else None, "color": hex_of(m["ink"]) if m else None,
            "background": hex_of(m["bg"]) if m else None, "angle": round(ln.get("angle", 0.0), 2),
            "words": [{"text": clean_text(w["text"], latin), "box": [round(v) for v in w["box"]]} for w in ln["words"]],
        })
    zone = f" · area {box[0]},{box[1]},{box[2]},{box[3]} enlarged ×{scale:.2f}" if box else ""
    print(f"frame {f} ({tc(f / wd.fps)}) · {W}×{H}{zone} · engine {engine} · {len(rows)} line(s)")
    if rows:
        tw = min(46, max(8, max(len(r["text"]) for r in rows)))
        print(f"  {'#':>2}  {'text':<{tw}}  {'x':>5} {'y':>5} {'w':>5} {'h':>4}  {'cap.h':>5}  {'conf':>4}  color")
        for i, r in enumerate(rows, 1):
            t = r["text"] if len(r["text"]) <= tw else r["text"][: tw - 1] + "…"
            b = r["box"]
            cap = f"{r['cap_height']:.0f}" if r["cap_height"] else "—"
            print(f"  {i:>2}  {t:<{tw}}  {b[0]:>5} {b[1]:>5} {b[2]:>5} {b[3]:>4}  {cap:>5}  {r['confidence']:>4.2f}  {r['color'] or '—'}")
        print("  (x, y, w, h: line box in pixels of the whole frame, origin at the top left; cap.h: measured cap height)")
    if args.save:
        from PIL import Image, ImageDraw

        from .common import bgr_to_pil, save_json, ui_font

        x, y, bw, bh = (box if box else (0, 0, W, H))
        x, y = max(0, x), max(0, y)
        sub = img[y:y + bh, x:x + bw]
        k = min(4.0, max(1.0, 1400.0 / max(sub.shape[1], 1))) if box else 1.0
        if sub.shape[1] * k > 2000:
            k = 2000.0 / sub.shape[1]
        if abs(k - 1.0) > 1e-3:
            sub = cv2.resize(sub, (int(round(sub.shape[1] * k)), int(round(sub.shape[0] * k))),
                             interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
        im = bgr_to_pil(sub).convert("RGB")
        margin = 22
        canvas = Image.new("RGB", (im.width, im.height + margin), (16, 16, 16))
        canvas.paste(im, (0, margin))
        draw = ImageDraw.Draw(canvas)
        font = ui_font(14)
        for i, r in enumerate(rows, 1):
            bx, by, bww, bhh = r["box"]
            x0, y0 = (bx - x) * k, (by - y) * k + margin
            x1, y1 = x0 + bww * k, y0 + bhh * k
            draw.rectangle([x0, y0, x1, y1], outline=(255, 64, 160), width=2)
            tag = str(i)
            tw_ = draw.textlength(tag, font=font) + 8
            ty = max(0, y0 - 18)
            draw.rectangle([x0, ty, x0 + tw_, ty + 18], fill=(255, 64, 160))
            draw.text((x0 + 4, ty + 1), tag, fill=(0, 0, 0), font=font)
        suffix = f"_{x}-{y}-{bw}-{bh}" if box else ""
        out = wd.probes_dir / f"ocr_f{f:06d}{suffix}.png"
        save_image(out, canvas)
        save_json(out.with_suffix(".json"), {"frame": f, "t": f / wd.fps, "engine": engine, "crop": list(box) if box else None,
                                             "scale": scale, "lines": rows})
        print(f"annotated image: {out}")
        print(f"detail:          {out.with_suffix('.json')}")
    return 0


# ==========================================================================
# capy text — reading (coarse pass, refinement, cache)
# ==========================================================================


def iter_frames(video, indices, gap: int = 24):
    """Iterates (index, frame) over scattered frames, reading nearby frames in one go."""
    idx = sorted({int(i) for i in indices if 0 <= int(i) < video.n})
    if not idx:
        return
    runs, cur = [], [idx[0]]
    for i in idx[1:]:
        if i - cur[-1] <= gap:
            cur.append(i)
        else:
            runs.append(cur)
            cur = [i]
    runs.append(cur)
    for r in runs:
        want = set(r)
        for i, img in video.frames(r[0], r[-1] + 1):
            if i in want:
                yield i, img


class OcrCache:
    """Raw OCR readings per frame (and per area), kept in data/text_ocr.json for reruns."""

    def __init__(self, wd: Workdir, engine: str, langs, correction: bool, fresh: bool):
        self.path = wd.data("text_ocr")
        vp = wd.video_path
        st = vp.stat()
        self.sig = {"version": CACHE_VERSION, "engine": engine, "langs": list(langs), "correction": bool(correction),
                    "video": vp.name, "size": st.st_size, "mtime": int(st.st_mtime)}
        self.full: dict[str, list] = {}
        self.bands: dict[str, list] = {}
        self.rois: dict[str, list] = {}
        self.dirty = False
        if not fresh and self.path.exists():
            try:
                from .common import load_json

                data = load_json(self.path)
                if data.get("signature") == self.sig:
                    self.full, self.bands, self.rois = data.get("frames", {}), data.get("bands", {}), data.get("zones", {})
            except Exception:
                pass

    @staticmethod
    def pack(lines):
        return [[ln["text"], round(ln["conf"], 2), [round(v, 1) for v in ln["box"]], round(ln.get("angle", 0.0), 2),
                 [[w["text"]] + [round(v, 1) for v in w["box"]] for w in ln.get("words", [])]] for ln in lines]

    @staticmethod
    def unpack(packed):
        return [{"text": p[0], "conf": p[1], "box": list(p[2]), "angle": p[3],
                 "words": [{"text": w[0], "box": list(w[1:5])} for w in p[4]]} for p in packed]

    def save(self):
        if not self.dirty:
            return
        from .common import save_json

        save_json(self.path, {
            "signature": self.sig,
            "note": "raw OCR readings; frames[frame] = lines [text, confidence, [x, y, w, h], angle, words] on the full frame, "
                    "bands = extra lines found by overlapping bands (coarse pass), zones = targeted rereadings of a track",
            "frames": self.full, "bands": self.bands, "zones": self.rois}, nd=2)
        self.dirty = False


class Reader:
    """Holds the detections per frame and can ask for new ones (whole frame or area)."""

    def __init__(self, wd, video, cache, engine, langs, correction, floor_h, frame_range):
        from .text_track import latin_only_for

        self.wd, self.video, self.cache = wd, video, cache
        self.engine, self.langs, self.correction = engine, langs, correction
        self.floor_h = floor_h
        self.start, self.end = frame_range
        self.W, self.H = wd.size
        self.latin = latin_only_for(langs)
        self.frames: dict[int, list[dict]] = {}
        self.full_done: set[int] = set()
        self.roi_done: set[tuple] = set()
        self.stats = Counter()
        self.small_texts = Counter()
        self.n_full_calls = 0
        self.n_roi_calls = 0

    def read_full(self, indices, label: str, bands: bool = False):
        """Reads whole frames. `bands`: adds the reading by overlapping bands (discovery pass)."""
        from .text_ocr import merge_lines, ocr_bands, ocr_image
        from .text_track import lines_to_dets

        todo = [i for i in sorted(set(indices)) if i not in self.full_done and self.start <= i < self.end]
        if not todo:
            return 0
        info(f"  {label}: {len(todo)} frame(s) to read" + (" (full frame + overlapping bands)" if bands else ""))
        for i, img in iter_frames(self.video, todo):
            key = str(i)
            if key in self.cache.full:
                lines = OcrCache.unpack(self.cache.full[key])
            else:
                lines = ocr_image(img, engine=self.engine, langs=self.langs, correction=self.correction)
                self.cache.full[key] = OcrCache.pack(lines)
                self.cache.dirty = True
                self.n_full_calls += 1
            if bands:
                if key in self.cache.bands:
                    extra = OcrCache.unpack(self.cache.bands[key])
                else:
                    extra = [ln for ln in ocr_bands(img, engine=self.engine, langs=self.langs, correction=self.correction)]
                    self.cache.bands[key] = OcrCache.pack(extra)
                    self.cache.dirty = True
                n0 = len(lines)
                lines = merge_lines(lines, extra)
                self.stats["band_lines"] += len(lines) - n0
            self.frames[i] = lines_to_dets(lines, img, i, self.floor_h, self.stats, self.small_texts, self.latin)
            self.full_done.add(i)
        return len(todo)

    def read_rois(self, requests: dict[int, list[tuple]], label: str) -> int:
        """requests[frame] = [(area (x0, y0, x1, y1), expected text, expected box)]. Returns the number of detections added."""
        from .text_ocr import ocr_region
        from .text_track import is_partial_of, lines_to_dets, same_but_numbers, text_sim

        if not requests:
            return 0
        n_req = sum(len(v) for v in requests.values())
        info(f"  {label}: {n_req} area(s) to reread on {len(requests)} frame(s)")
        added = 0
        for i, img in iter_frames(self.video, requests.keys()):
            for roi, expect, ebox in requests[i]:
                x0, y0, x1, y1 = roi
                key = f"{i}:{x0},{y0},{x1},{y1}"
                self.roi_done.add((i, x0 // 8, y0 // 8, x1 // 8, y1 // 8))
                if key in self.cache.rois:
                    lines = OcrCache.unpack(self.cache.rois[key])
                else:
                    scale = max(1.0, min(4.0, 56.0 / max(6.0, ebox[3])))
                    if (x1 - x0) * scale > 2600:
                        scale = max(1.0, 2600.0 / (x1 - x0))
                    lines, _, _ = ocr_region(img, (x0, y0, x1 - x0, y1 - y0), scale=scale, engine=self.engine, langs=self.langs,
                                             correction=self.correction)
                    self.cache.rois[key] = OcrCache.pack(lines)
                    self.cache.dirty = True
                    self.n_roi_calls += 1
                dets = lines_to_dets(lines, img, i, 0.8 * self.floor_h, Counter(), Counter(), self.latin, src="zone")
                best, best_s = None, 0.0
                ecx, ecy = ebox[0] + ebox[2] / 2, ebox[1] + ebox[3] / 2
                for d in dets:
                    sim = text_sim(d["text"], expect)
                    if is_partial_of(d["text"], expect) or is_partial_of(expect, d["text"]):
                        sim = max(sim, 0.8)
                    dcy = abs(d["box"][1] + d["box"][3] / 2 - ecy) / max(1.0, ebox[3])
                    dcx = abs(d["box"][0] + d["box"][2] / 2 - ecx) / max(1.0, ebox[2])
                    if same_but_numbers(d["text"], expect) or (len(expect) <= 6 and any(c.isdigit() for c in expect + d["text"])
                                                                and dcy < 0.4 and dcx < 0.6 and 0.7 < d["box"][3] / max(1.0, ebox[3]) < 1.4):
                        sim = max(sim, 0.6)  # another value of a counter, at the same place
                    if sim >= 0.55 and dcy < 1.5 and sim > best_s:
                        best, best_s = d, sim
                if best is None:
                    continue
                cur = self.frames.setdefault(i, [])
                clash = None
                for j, d in enumerate(cur):
                    if _iou(d["box"], best["box"]) > 0.35 or _inside(best["box"], d["box"]) > 0.6 or _inside(d["box"], best["box"]) > 0.6:
                        clash = j
                        break
                if clash is None:
                    cur.append(best)
                    added += 1
                elif text_sim(cur[clash]["text"], expect) + 0.05 < best_s:
                    cur[clash] = best
                    added += 1
        return added


def _iou(a, b) -> float:
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


def _inside(a, b) -> float:
    """Share of box a covered by box b."""
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    return inter / (a[2] * a[3]) if a[2] * a[3] > 0 else 0.0


def _changed(a: dict, b: dict) -> bool:
    """Between two readings of a track, has something changed (content, place, size)?"""
    if a["text"] != b["text"]:
        return True
    h = max(a["box"][3], b["box"][3])
    dcx = abs(a["box"][0] + a["box"][2] / 2 - b["box"][0] - b["box"][2] / 2)
    dcy = abs(a["box"][1] + a["box"][3] / 2 - b["box"][1] - b["box"][3] / 2)
    if max(dcx, dcy) > max(1.5, 0.03 * h):
        return True
    return abs(a["box"][2] - b["box"][2]) > max(2.0, 0.02 * a["box"][2])


def _worth(track, min_h: float) -> bool:
    from .text_track import is_symbol_noise

    return track.peak_height() >= 0.9 * min_h and not is_symbol_noise(track.mode_text)


def refine(reader: Reader, step: int, max_gap: int, min_h: float):
    """Refinement: rereads in full the frames where a track changes, then rereads the area of missed tracks."""
    from .text_anim import box_at
    from .text_measure import clip_box
    from .text_track import build_tracks

    closed_ends: set[tuple] = set()
    for it in range(8):
        tracks = [t for t in build_tracks(reader.frames, max_gap=max(max_gap, 3 * step)) if _worth(t, min_h)]
        # a) whole frames: around the bounds of each track, and between two readings that differ
        need = set()
        for t in tracks:
            obs = t.obs
            need.update(range(obs[0]["f"] - step, obs[0]["f"]))
            need.update(range(obs[-1]["f"] + 1, obs[-1]["f"] + step + 1))
            for a, b in zip(obs, obs[1:]):
                if b["f"] - a["f"] > 1 and _changed(a, b):
                    need.update(range(a["f"] + 1, b["f"]))
        if reader.read_full(need, f"refinement {it + 1}, whole frames"):
            continue
        # b) areas: gaps of a track (frame read but text missed) and extension at both ends
        req: dict[int, list] = {}

        def ask(t, f, obs, wide):
            if not (reader.start <= f < reader.end):
                return False
            b = box_at(obs, f)
            h = b[3]
            pad_x, pad_y = (1.2 * h + 0.12 * b[2], 1.0 * h) if wide else (0.7 * h + 0.05 * b[2], 0.6 * h)
            roi = clip_box(b, reader.W, reader.H, pad_x, pad_y)
            if roi[2] - roi[0] < 12 or roi[3] - roi[1] < 8:
                return False  # the expected box has left the frame
            if (f, roi[0] // 8, roi[1] // 8, roi[2] // 8, roi[3] // 8) in reader.roi_done:
                return False
            req.setdefault(f, []).append((roi, t.mode_text, b))
            return True

        for t in tracks:
            if len(t.obs) < 2:
                continue
            obs = t.obs
            have = {o["f"] for o in obs}
            for a, b in zip(obs, obs[1:]):
                for f in range(a["f"] + 1, b["f"]):
                    if f in reader.full_done and f not in have:
                        ask(t, f, obs, False)
            for side, edge, d in (("a", obs[0]["f"], -1), ("b", obs[-1]["f"], 1)):
                key = (t.mode_text, side, edge)
                if key in closed_ends:
                    continue
                asked = sum(1 for k in (1, 2, 3) if ask(t, edge + d * k, obs, True))
                if not asked:
                    closed_ends.add(key)
        if not req:
            break
        added = reader.read_rois(req, f"refinement {it + 1}, areas")
        if not added:
            break
    reader.cache.save()


# ==========================================================================
# capy text — tracks
# ==========================================================================


def _alnum(s: str) -> int:
    return sum(1 for c in s if c.isalnum())


def finalize_tracks(reader: Reader, fps: float, max_gap: int, min_h: float, dense: bool):
    """Raw tracks → kept tracks (dicts), miniature copies and counts of what is ignored."""
    from .text_measure import different_hue
    from .text_track import analyse_readings, build_tracks, is_partial_of, is_symbol_noise, text_sim

    H = reader.H
    ignored = Counter()
    kept = []
    for t in build_tracks(reader.frames, max_gap=max_gap):
        obs = sorted((dict(o, words=[dict(w) for w in o["words"]]) for o in t.obs), key=lambda o: o["f"])
        # tail (or head) that became too small to be read reliably: the track stops there (zoom out)
        big = [k for k, o in enumerate(obs) if o["box"][3] >= 0.75 * min_h]
        if big:
            obs = obs[big[0]:big[-1] + 1]
        if len(obs) < (3 if dense else 1):
            ignored["transient (seen in fewer than 3 frames)"] += 1
            continue
        infos = analyse_readings(obs, fps)
        text = infos["text"]
        hs = sorted(o["box"][3] for o in obs)
        peak = hs[min(len(hs) - 1, int(0.9 * len(hs)))]
        if is_symbol_noise(text):
            ignored["symbols"] += 1
            continue
        if peak < min_h:
            ignored["tracks too small"] += 1
            reader.small_texts[text] += len(obs)
            continue
        numeric = any(c.isdigit() for c in text)
        if _alnum(text) < 3 and not numeric and peak < 0.04 * H:
            ignored["fragments (fewer than 3 characters)"] += 1
            continue
        if infos["read_stability"] < 0.5 and len(obs) < 12:
            ignored["unstable reads"] += 1
            continue
        mid = obs[len(obs) // 2]
        kept.append({"obs": obs, "info": infos, "text": text, "F0": obs[0]["f"], "F1": obs[-1]["f"], "peak_h": peak,
                     "ink0": mid.get("ink"), "bg0": mid.get("bg")})

    # miniature copies: same text as a clearly larger track, same tint (repeated cards seen from afar)
    def lum(c):
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

    from rapidfuzz import fuzz

    def same_text(x, y):
        return fuzz.ratio(x, y) >= 85 or is_partial_of(x, y)

    # short-lived piece of a neighboring track (text cut by the edge as it enters): not a separate track
    frag = []
    for a in kept:
        short = a["F1"] - a["F0"] + 1 < 0.4 * fps
        for b in kept:
            if b is a or not is_partial_of(a["text"], b["text"]):
                continue
            if short and a["F0"] <= b["F1"] + max_gap and b["F0"] <= a["F1"] + max_gap:
                frag.append(a)
                break
            # piece reread inside the box of a more complete track, at the same time as it
            fb = {o["f"]: o for o in b["obs"]}
            both = [(o, fb[o["f"]]) for o in a["obs"] if o["f"] in fb]
            if len(both) >= 0.5 * len(a["obs"]) and sum(1 for x, y in both if _inside(x["box"], y["box"]) > 0.6) >= 0.6 * len(both):
                frag.append(a)
                break
    if frag:
        ignored["fragments (short-lived piece of another track)"] += len(frag)
        kept = [k for k in kept if not any(k is f for f in frag)]

    copies, tracks = [], []
    for a in kept:
        is_copy = False
        for b in kept:
            if b is a or a["peak_h"] > 0.62 * b["peak_h"]:
                continue
            # a miniature copy exists at the same time as the original (repeated cards seen from afar)
            lo, hi = max(a["F0"], b["F0"]), min(a["F1"], b["F1"])
            if hi - lo + 1 < 0.5 * (a["F1"] - a["F0"] + 1):
                continue
            same = same_text(a["text"], b["text"]) or any(same_text(a["text"], s["text"]) for s in b["info"]["states"])
            if not same:
                continue
            if a["ink0"] and b["ink0"] and a["bg0"] and b["bg0"]:
                if different_hue(a["ink0"], b["ink0"]) or (lum(a["ink0"]) > lum(a["bg0"])) != (lum(b["ink0"]) > lum(b["bg0"])):
                    continue
            is_copy = True
            break
        (copies if is_copy else tracks).append(a)
    tracks.sort(key=lambda t: (t["F0"], t["obs"][0]["box"][1], t["obs"][0]["box"][0]))
    return tracks, copies, ignored


def summarize_copies(copies: list[dict], fps: float) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for c in copies:
        groups.setdefault(c["text"], []).append(c)
    out = []
    for text, items in sorted(groups.items(), key=lambda kv: min(i["F0"] for i in kv[1])):
        f0, f1 = min(i["F0"] for i in items), max(i["F1"] for i in items)
        per_frame = Counter()
        for i in items:
            for o in i["obs"]:
                per_frame[o["f"]] += 1
        out.append({"text": text, "tracks": len(items), "max_simultaneous": max(per_frame.values()), "first_frame": f0, "last_frame": f1,
                    "t0": f0 / fps, "t1": (f1 + 1) / fps,
                    "height_px": [round(min(i["peak_h"] for i in items), 1), round(max(i["peak_h"] for i in items), 1)]})
    return out


# ==========================================================================
# capy text — pixel measurements
# ==========================================================================


def pick_reference(tracks: list[dict], video, fps: float):
    """For each track: best sharp frame, ink and background colors, metrics (cap height, weight…)."""
    from .text_measure import measure_line

    wanted: dict[int, list[tuple]] = {}
    for k, t in enumerate(tracks):
        good = [o for o in t["obs"] if o["text"] == t["text"]] or t["obs"]
        lo, hi = int(0.15 * len(good)), max(int(0.15 * len(good)) + 1, int(math.ceil(0.85 * len(good))))
        core = good[lo:hi] or good
        n = min(7, len(core))
        picks = [core[int(round(i * (len(core) - 1) / max(1, n - 1)))] for i in range(n)]
        for o in {id(p): p for p in picks}.values():
            wanted.setdefault(o["f"], []).append((k, o))
    cands: dict[int, list[tuple]] = {}
    for f, img in iter_frames(video, wanted.keys()):
        for k, o in wanted[f]:
            m = measure_line(img, o["box"], o["text"])
            if not m or not m.get("cap_h"):
                continue
            m.pop("alpha", None)
            cands.setdefault(k, []).append((o, m))
    best: dict[int, tuple] = {}
    for k, items in cands.items():
        # a half-transparent text (in the middle of a fade) can be read and measured, but its color is a mix with the
        # background: the reference frame is taken among those where the ink-background gap is close to the largest seen
        top = max(m.get("color_dist") or 0.0 for _, m in items) or 1.0
        # the cap height relative to the height of the read box is the same from one frame to the next, zoom
        # included: a frame that departs from it is polluted (reflection, element passing in front) and the score, which
        # favors large capitals, would pick it precisely for that
        ratios = sorted(m["cap_h"] / max(1.0, o["box"][3]) for o, m in items)
        usual = ratios[len(ratios) // 2] if len(ratios) >= 3 else None
        for o, m in items:
            faded = min(1.0, (m.get("color_dist") or top) / (0.85 * top)) ** 2
            odd = 0.1 if usual and abs(math.log(m["cap_h"] / max(1.0, o["box"][3]) / usual)) > 0.12 else 1.0
            score = m["sharpness"] * m["cap_h"] * (1.1 if m["mapped"] else 1.0) * faded * odd
            if k not in best or score > best[k][0]:
                best[k] = (score, o, m)
    for k, t in enumerate(tracks):
        if k in best:
            _, o, m = best[k]
            t["ref"] = dict(m)
            t["best_obs"] = o
        else:
            o = t["obs"][len(t["obs"]) // 2]
            t["ref"] = {"ink": o.get("ink") or [255, 255, 255], "bg": o.get("bg") or [0, 0, 0], "cap_h": o["box"][3] / 1.5,
                        "cap_basis": "OCR box ÷ 1.5 (measurement impossible)", "ink_box": list(o["box"])}
            t["best_obs"] = o
            t.setdefault("notes", []).append("colors and metrics not measurable (text too small or too low in contrast)")


def measure_rows(tracks: list[dict], video, fps: float, frame_range: tuple[int, int], W: int, H: int):
    """Frame-by-frame measurements of each track, from 0.5 s before its first reading to 0.5 s after the last."""
    import numpy as np

    from .text_anim import box_at, frame_measure, roi_for, static_ink

    start, end = frame_range
    pre = int(round(0.5 * fps))
    plan: dict[int, list[int]] = {}
    # before the first reading and after the last, nothing says where the text is: the known foreign ink is removed
    # there, the ink found at the same place, outside the read box, on two frames where the text was read:
    # the edge frame (first or last reading) and the reference frame. Two frames, because a first
    # reading is often partial (text in a whip pan, half read): the rest of the word overflows the read box there.
    edges: dict[int, list[tuple]] = {}
    for k, t in enumerate(tracks):
        t["rows"] = {}
        t["frame_size"] = (W, H)
        for f in range(max(start, t["F0"] - pre), min(end, t["F1"] + pre + 1)):
            plan.setdefault(f, []).append(k)
        for side, eo, fs in (("pre", t["obs"][0], range(max(start, t["F0"] - pre), t["F0"])),
                             ("post", t["obs"][-1], range(t["F1"] + 1, min(end, t["F1"] + pre + 1)))):
            rois = [roi_for(t["obs"], f, W, H) for f in fs]
            if rois:
                zone = (min(r[0] for r in rois), min(r[1] for r in rois), max(r[2] for r in rois), max(r[3] for r in rois))
                for o in (eo, t["best_obs"]):
                    edges.setdefault(o["f"], []).append((k, side, zone))
    edge_crops: dict[tuple, tuple] = {}
    for f, img in iter_frames(video, edges.keys(), gap=48):
        for k, side, z in edges[f]:
            edge_crops[(k, side, f)] = (z, img[z[1]:z[3], z[0]:z[2]].copy())
    statics: dict[tuple, tuple] = {}  # (track, side) → (area, map): a single map kept per side
    seen = [{o["f"]: o for o in t["obs"]} for t in tracks]
    for f, img in iter_frames(video, plan.keys(), gap=48):
        for k in plan[f]:
            t = tracks[k]
            roi = roi_for(t["obs"], f, W, H)
            b = box_at(t["obs"], f)
            k_open = int(max(9, 1.25 * b[3]))
            inner = core = static = None
            if t["F0"] <= f <= t["F1"]:
                inner = (b[0] - 0.12 * b[3], b[1] - 0.12 * b[3], b[0] + b[2] + 0.12 * b[3], b[1] + b[3] + 0.12 * b[3])
                core = b
            else:
                side = "pre" if f < t["F0"] else "post"
                if statics.get((k, side), (None, None))[0] != roi:
                    known = []
                    for o in ((t["obs"][0] if side == "pre" else t["obs"][-1]), t["best_obs"]):
                        z, ec = edge_crops.get((k, side, o["f"]), (None, None))
                        known.append(static_ink(ec[roi[1] - z[1]:roi[3] - z[1], roi[0] - z[0]:roi[2] - z[0]], roi,
                                                t["ref"]["ink"], t["ref"]["bg"], k_open, o["box"]) if ec is not None else None)
                    statics[(k, side)] = (roi, np.minimum(known[0], known[1]) if known[0] is not None and known[1] is not None else None)
                static = statics[(k, side)][1]
            row = frame_measure(img, roi, t["ref"]["ink"], t["ref"]["bg"], k_open=k_open, inner=inner, core=core, static=static)
            # last frame before the track, or last one after: its edge crops will no longer be needed
            done = "pre" if f == t["F0"] - 1 else "post" if f == min(end, t["F1"] + pre + 1) - 1 and f > t["F1"] else None
            if done:
                statics.pop((k, done), None)
                for o in (t["obs"][0], t["obs"][-1], t["best_obs"]):
                    edge_crops.pop((k, done, o["f"]), None)
            o = seen[k].get(f)
            row["seen"] = o is not None
            row["n"] = len(o["text"]) if o is not None else None
            t["rows"][f] = row


def _hexes(rgb):
    return hex_of(rgb) if rgb is not None else None


def build_track_records(tracks: list[dict], wd: Workdir, fps: float, frame_range, shots, strips: bool):
    """Classifies entries/exits, computes boxes, sizes, paths; returns the JSON records."""
    import numpy as np

    from .text_anim import classify_edge
    from .text_measure import case_of, color_delta, weight_class

    W, H = wd.size
    records = []
    for i, t in enumerate(tracks):
        tid = f"t{i + 1:02d}"
        t["id"] = tid
        ref = t["ref"]
        infos = t["info"]
        enter = classify_edge(t, "enter", fps, frame_range, tracks, shots)
        exit_ = classify_edge(t, "exit", fps, frame_range, tracks, shots)
        F0, F1 = t["F0"], t["F1"]
        first = enter.get("start_frame", F0) if enter.get("confidence", 0) >= 0.5 else F0
        last = exit_.get("end_frame", F1) if exit_.get("confidence", 0) >= 0.5 else F1
        first, last = min(first, F0), max(last, F1)
        t["first"], t["last"] = first, last
        s0 = max(F0, enter.get("settled_frame", F0)) if enter.get("type") not in (None, "unknown") else F0
        s1 = min(F1, exit_.get("start_frame", F1)) if exit_.get("type") not in (None, "unknown") else F1
        if s1 < s0:
            s0, s1 = F0, F1
        rows = t["rows"]
        settled = [rows[f] for f in range(s0, s1 + 1) if f in rows and rows[f].get("box")]
        if not settled:
            settled = [rows[f] for f in range(F0, F1 + 1) if f in rows and rows[f].get("box")]
        if settled:
            box = [float(np.median([r["box"][j] for r in settled])) for j in range(4)]
        else:
            box = list(ref.get("ink_box") or t["best_obs"]["box"])
        # size: cap height at the best frame, scaled by the ink height of the other frames
        cap_best = float(ref.get("cap_h") or box[3])
        best_f = t["best_obs"]["f"]
        hb = rows.get(best_f, {}).get("box")
        # only frames read by the OCR and sharp are compared: a whip pan inflates the ink box
        sh_med = float(np.median([r["sharp"] for r in settled if r.get("seen")] or [0.0]))
        sized = [r for r in settled if r.get("seen") and r["sharp"] >= 0.8 * sh_med] or settled
        scales = [r["box"][3] / hb[3] for r in sized] if (hb and hb[3] > 0) else []
        settled_all, settled = settled, sized
        if scales:
            # reference size: the "large" state of the held phase (a text that shrinks in a zoom out
            # keeps the size it had when it was readable), bounds = 5th and 95th percentiles
            hi_s = float(np.percentile(scales, 85))
            large = [k for k in scales if k >= 0.8 * hi_s]
            cap = cap_best * float(np.median(large))
            cap_range = [cap_best * float(np.percentile(scales, 5)), cap_best * float(np.percentile(scales, 95))]
            big_rows = [r for r, k in zip(settled, scales) if k >= 0.8 * hi_s]
            if len(big_rows) >= 3 and (cap_range[1] / max(1e-6, cap_range[0])) > 1.25:
                box = [float(np.median([r["box"][j] for r in big_rows])) for j in range(4)]
        else:
            cap, cap_range = cap_best, [cap_best, cap_best]
        settled = settled_all
        # path: ink box measured at each frame of the visible life
        p_ref = float(np.median([r["peak"] for r in settled])) if settled else 1.0
        path = []
        for f in range(first, last + 1):
            r = rows.get(f)
            if r and r.get("box"):
                b = r["box"]
                path.append([f, round(b[0], 1), round(b[1], 1), round(b[2], 1), round(b[3], 1), round(min(2.0, r["peak"] / (p_ref or 1.0)), 2)])
        cxs = [r["cx"] for r in settled if r["cx"] is not None]
        cys = [r["cy"] for r in settled if r["cy"] is not None]
        travel = (max(cxs) - min(cxs), max(cys) - min(cys)) if cxs else (0.0, 0.0)
        wname, wnum = weight_class(ref.get("stroke_ratio"))
        ink, bg = ref["ink"], ref["bg"]
        rec = {
            "id": tid, "text": t["text"],
            "first_frame": int(first), "last_frame": int(last), "t0": round(first / fps, 4), "t1": round((last + 1) / fps, 4),
            "n_frames": int(last - first + 1),
            "first_read_frame": int(F0), "last_read_frame": int(F1),
            "box": {"x": round(box[0], 1), "y": round(box[1], 1), "w": round(box[2], 1), "h": round(box[3], 1)},
            "box_norm": {"x": round(box[0] / W, 4), "y": round(box[1] / H, 4), "w": round(box[2] / W, 4), "h": round(box[3] / H, 4)},
            "center": [round(box[0] + box[2] / 2, 1), round(box[1] + box[3] / 2, 1)],
            "cap_height_px": round(cap, 1), "cap_height_pct": round(100.0 * cap / H, 2),
            "cap_height_range_px": [round(cap_range[0], 1), round(cap_range[1], 1)],
            "cap_basis": ref.get("cap_basis"),
            "x_height_ratio": round(ref["x_ratio"], 3) if ref.get("x_ratio") else None,
            "color": hex_of(ink), "color_name": color_name(ink), "background": hex_of(bg), "background_name": color_name(bg),
            "contrast_ratio": round(ref.get("contrast_ratio", 0.0), 2) if ref.get("contrast_ratio") else None,
            "polarity": ref.get("polarity"),
            "case": case_of(t["text"]),
            "weight": {"class": wname, "value": wnum, "stroke_ratio": round(ref["stroke_ratio"], 3) if ref.get("stroke_ratio") else None,
                       "stroke_px": round(ref["stroke"], 2) if ref.get("stroke") else None},
            "slant_deg": round(ref["slant_deg"], 1) if ref.get("slant_deg") is not None else None,
            "letter_gap_ratio": round(ref["gap_ratio"], 3) if ref.get("gap_ratio") is not None else None,
            "confidence": round(float(np.mean([o["conf"] for o in t["obs"]])) * (0.6 + 0.4 * infos["read_stability"]), 3),
            "ocr_confidence": round(float(np.mean([o["conf"] for o in t["obs"]])), 3),
            "read_stability": round(infos["read_stability"], 3),
            "read_coverage": round(len({o["f"] for o in t["obs"]}) / max(1, F1 - F0 + 1), 3),
            "motion": {"static": bool(max(travel) <= max(2.0, 0.06 * cap) and (cap_range[1] / max(1e-6, cap_range[0])) < 1.06),
                       "travel_px": [round(travel[0], 1), round(travel[1], 1)],
                       "scale_range": [round(cap_range[0] / cap, 3), round(cap_range[1] / cap, 3)] if cap else None},
            "enter": enter, "exit": exit_,
            "best_frame": int(best_f),
        }
        if len(infos["states"]) > 1:
            rec["kind"] = infos["kind"]
            rec["states"] = [{"frame": int(s["frame"]), "t": round(s["frame"] / fps, 4), "last_frame": int(s["last_frame"]), "text": s["text"]}
                             for s in infos["states"]]
        if infos["partials"]:
            rec["occlusions"] = [{"first_frame": int(p["frame"]), "last_frame": int(p["last_frame"]), "read": p["read"],
                                  "note": "partial reading: the text is masked or cut at this place"} for p in infos["partials"]]
        if infos["icon"]:
            rec["icon"] = {"side": infos["icon"]["side"], "read_as": infos["icon"]["variants"],
                           "note": "symbol stuck to the text, read by the OCR as a changing letter: removed from the text and the box"}
        # words of different colors in the same track (e.g. light gray + dark gray)
        words = [w for w in t["best_obs"].get("words", []) if w.get("ink")]
        if len(words) > 1 and max(color_delta(w["ink"], words[0]["ink"])["de"] for w in words[1:]) > 0.10:
            rec["spans"] = [{"text": w["text"], "color": hex_of(w["ink"])} for w in words]
        clipped = sum(1 for o in t["obs"] if o.get("clipped"))
        notes = list(t.get("notes", []))
        if clipped >= 0.6 * len(t["obs"]):
            rec["clipped_by_edge"] = True
            notes.append("touches the edge of the frame almost all the time: text probably cut")
        if abs(float(np.median([o.get("angle", 0.0) for o in t["obs"]]))) > 2.0:
            rec["angle_deg"] = round(float(np.median([o.get("angle", 0.0) for o in t["obs"]])), 1)
            notes.append("slanted text or text in perspective: sizes and weight approximate")
        if not ref.get("mapped", True):
            notes.append("letter-by-letter segmentation impossible (touching letters, symbol): cap height by grouping")
        if cap < 12:
            notes.append("small size (< 12 px cap height): weight and ink color approximate")
        if exit_.get("type") not in ("still present",) and t["obs"][-1]["box"][3] <= 1.35 * (t.get("floor_h") or 0):
            notes.append("the last reading is at the size threshold: the track stops because the text becomes too small")
        if notes:
            rec["notes"] = notes
        rec["path_columns"] = ["frame", "x", "y", "w", "h", "opacity"]
        rec["path"] = path
        t["rec"] = rec
        records.append(rec)
    return records


# ==========================================================================
# capy text — blocks, alignments, styles
# ==========================================================================


def assign_blocks(tracks: list[dict], W: int, H: int):
    """Groups the tracks into lines and blocks, and estimates the alignment (left, center, right)."""
    import numpy as np

    n = len(tracks)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def box_in(t, f):
        r = t["rows"].get(f)
        return r["box"] if r and r.get("box") else None

    same_line: dict[int, set[int]] = {i: set() for i in range(n)}
    common: dict[tuple, int] = {}
    for i in range(n):
        for j in range(i + 1, n):
            a, b = tracks[i], tracks[j]
            lo, hi = max(a["F0"], b["F0"]), min(a["F1"], b["F1"])
            if hi - lo + 1 < 0.5 * min(a["F1"] - a["F0"] + 1, b["F1"] - b["F0"] + 1):
                continue
            f = (lo + hi) // 2
            ba, bb = box_in(a, f), box_in(b, f)
            if not ba or not bb:
                continue
            ha, hb = ba[3], bb[3]
            hmax = max(ha, hb)
            dy_center = abs(ba[1] + ha / 2 - bb[1] - hb / 2)
            gap_x = max(ba[0], bb[0]) - min(ba[0] + ba[2], bb[0] + bb[2])
            gap_y = max(ba[1], bb[1]) - min(ba[1] + ha, bb[1] + hb)
            ov_x = min(ba[0] + ba[2], bb[0] + bb[2]) - max(ba[0], bb[0])
            if dy_center < 0.35 * hmax and max(ha, hb) / max(1e-6, min(ha, hb)) < 1.4 and gap_x < 1.6 * hmax:
                same_line[i].add(j)
                same_line[j].add(i)
                parent[find(i)] = find(j)
                common[(i, j)] = f
            elif 0 <= gap_y < 1.6 * hmax and ov_x > 0.3 * min(ba[2], bb[2]):
                parent[find(i)] = find(j)
                common[(i, j)] = f
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    bid = 0
    for members in groups.values():
        for i in members:
            rec = tracks[i]["rec"]
            b = rec["box"]
            cx = b["x"] + b["w"] / 2
            rec["align"] = "center" if abs(cx - W / 2) < 0.012 * W else None
            rec["align_basis"] = "centered in the frame" if rec["align"] else None
        if len(members) < 2:
            continue
        bid += 1
        name = f"b{bid}"
        # frame shared by the largest number of members
        lo = max(tracks[i]["F0"] for i in members)
        hi = min(tracks[i]["F1"] for i in members)
        f = (lo + hi) // 2 if hi >= lo else None
        lines: list[list[int]] = []
        for i in sorted(members, key=lambda k: tracks[k]["rec"]["box"]["y"]):
            placed = False
            for ln in lines:
                if any(i in same_line[k] for k in ln):
                    ln.append(i)
                    placed = True
                    break
            if not placed:
                lines.append([i])
        geo = []
        for ln in lines:
            bs = [(box_in(tracks[i], f) if f is not None else None) or
                  [tracks[i]["rec"]["box"][k] for k in ("x", "y", "w", "h")] for i in ln]
            x0, x1 = min(b[0] for b in bs), max(b[0] + b[2] for b in bs)
            geo.append((x0, (x0 + x1) / 2, x1, max(b[3] for b in bs)))
        align, basis = None, None
        if len(geo) >= 2:
            spreads = [float(np.std([g[k] for g in geo])) for k in range(3)]
            hmed = float(np.median([g[3] for g in geo]))
            k = int(np.argmin(spreads))
            widths = [g[2] - g[0] for g in geo]
            if spreads[k] < 0.3 * hmed and (max(widths) - min(widths)) > 0.5 * hmed:
                align = ("left", "center", "right")[k]
                basis = f"block {name}: {len(geo)} lines, standard deviation of the {('left edges', 'centers', 'right edges')[k]} {spreads[k]:.1f} px"
        for i in members:
            rec = tracks[i]["rec"]
            rec["block"] = name
            mates = sorted(same_line[i])
            if mates:
                order = sorted([i] + mates, key=lambda k: tracks[k]["rec"]["box"]["x"])
                rec["same_line"] = [tracks[k]["id"] for k in order if k != i]
                rec["line_text"] = " ".join(tracks[k]["text"] for k in order)
            if align:
                rec["align"], rec["align_basis"] = align, basis
    # counter or text being written: the edge that does not move gives the alignment
    for t in tracks:
        rec = t["rec"]
        if rec.get("align") and "block" in str(rec.get("align_basis")):
            continue
        st = t["info"]["states"]
        chain = t["info"]["reveal_in"]
        frames = [s["frame"] + (s["last_frame"] - s["frame"]) // 2 for s in st] if len(st) > 1 else [c["frame"] for c in chain]
        bs = [box_in(t, f) for f in frames]
        bs = [b for b in bs if b]
        if len(bs) >= 2:
            widths = [b[2] for b in bs]
            if max(widths) - min(widths) > 0.5 * bs[0][3]:
                sp = [float(np.std([b[0] for b in bs])), float(np.std([b[0] + b[2] / 2 for b in bs])), float(np.std([b[0] + b[2] for b in bs]))]
                k = int(np.argmin(sp))
                if sp[k] < 0.35 * max(sp) and sp[k] < 0.35 * bs[0][3]:
                    rec["align"] = ("left", "center", "right")[k]
                    rec["align_basis"] = "the content changes width: the " + ("left edge", "center", "right edge")[k] + " stays fixed"
    for t in tracks:
        t["rec"].setdefault("align", None)
        if t["rec"].get("align") is None:
            t["rec"]["align"] = "undetermined"
            t["rec"]["align_basis"] = "isolated line: nothing allows a decision"


ROLE_STEPS = [(8.0, "main title (very large)"), (4.0, "title"), (2.4, "subtitle / intertitle"),
              (1.3, "label / body"), (0.0, "small text / caption")]


def build_styles(records: list[dict], H: int) -> list[dict]:
    """Groups the tracks by typographic style (size, color, case, weight): the typographic system."""
    import numpy as np

    from .common import rgb_of_hex
    from .text_measure import color_delta

    def case_group(c):
        return "uppercase" if c == "uppercase" else "digits" if c.startswith("digits") else "lowercase"

    styles: list[dict] = []
    # long, well-read tracks first: they set the reference of each style
    for rec in sorted(records, key=lambda r: (-round(math.log(r["cap_height_px"]) / 0.47), -r["n_frames"] * r["read_stability"])):
        placed = None
        for st in styles:
            m = st["_members"][0]
            # the on-screen size depends on the framing (camera zoom): only a clear gap (× 1.6) separates two levels
            if abs(math.log(rec["cap_height_px"] / m["cap_height_px"])) > 0.47:
                continue
            ca, cb = case_group(rec["case"]), case_group(m["case"])
            if ca != cb and "digits" not in (ca, cb):
                continue
            wa, wb = rec["weight"]["value"], m["weight"]["value"]
            if wa and wb and abs(wa - wb) > 100:
                continue
            if color_delta(rgb_of_hex(rec["color"]), rgb_of_hex(m["color"]))["de"] > 0.10:
                continue
            if color_delta(rgb_of_hex(rec["background"]), rgb_of_hex(m["background"]))["de"] > 0.25:
                continue
            placed = st
            break
        if placed is None:
            placed = {"_members": []}
            styles.append(placed)
        placed["_members"].append(rec)
    out = []
    for i, st in enumerate(styles, 1):
        ms = st["_members"]
        cap = float(np.median([m["cap_height_px"] for m in ms]))
        pct = 100.0 * cap / H
        role = next(name for lim, name in ROLE_STEPS if pct >= lim)
        weights = [m["weight"]["value"] for m in ms if m["weight"]["value"]]
        ratios = [m["weight"]["stroke_ratio"] for m in ms if m["weight"]["stroke_ratio"]]
        wv = int(round(float(np.median(weights)) / 100.0) * 100) if weights else None
        cases = Counter(m["case"] for m in ms)
        sid = f"s{i}"
        for m in ms:
            m["style"] = sid
        xr = [m["x_height_ratio"] for m in ms if m.get("x_height_ratio")]
        caps = [m["cap_height_px"] for m in ms]
        out.append({
            "id": sid, "role": role, "cap_height_px": round(cap, 1), "cap_height_pct": round(pct, 2),
            "cap_height_range_px": [round(min(caps), 1), round(max(caps), 1)],
            "color": ms[0]["color"], "color_name": ms[0]["color_name"], "background": ms[0]["background"],
            "case": cases.most_common(1)[0][0],
            "weight": {"value": wv, "stroke_ratio": round(float(np.median(ratios)), 3) if ratios else None},
            "x_height_ratio": round(float(np.median(xr)), 3) if xr else None,
            "tracks": [m["id"] for m in ms], "examples": list(dict.fromkeys(m["text"] for m in ms))[:4],
        })
    from .text_measure import WEIGHT_STEPS

    for s in out:
        v = s["weight"]["value"]
        s["weight"]["class"] = next((name for _, name, num in WEIGHT_STEPS if num == v), None)
    return out


# ==========================================================================
# capy text — outputs: crops, strips, timeline, summary
# ==========================================================================


def save_crops_and_strips(tracks: list[dict], wd: Workdir, video, fps: float, strips: bool):
    """Writes frames/text/<id>.png (best sharp frame) and the entry/exit strips <id>_enter.png, <id>_exit.png."""
    from .text_anim import roi_for, strip_frames
    from .text_measure import clip_box

    W, H = wd.size
    out_dir = wd.frames_dir / "text"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("t[0-9]*"):
        try:
            old.unlink()
        except OSError:
            pass
    jobs: dict[int, list[tuple]] = {}
    plans = []
    for t in tracks:
        rec = t["rec"]
        bo = t["best_obs"]
        x0, y0, x1, y1 = clip_box(bo["box"], W, H, pad_x=0.45 * bo["box"][3], pad_y=0.45 * bo["box"][3])
        jobs.setdefault(bo["f"], []).append(("crop", t, (x0, y0, x1, y1), None))
        if not strips:
            continue
        for side in ("enter", "exit"):
            e = rec[side]
            if e.get("type") in (None, "unknown", "already present", "still present"):
                continue
            a = e["start_frame"] if side == "enter" else e["start_frame"]
            b = e["settled_frame"] if side == "enter" else e["end_frame"]
            lo, hi = max(0, min(a, b) - 2), min(wd.n_frames - 1, max(a, b) + 2)
            frames = strip_frames(lo, hi, limit=14, keep=(a, b))
            rois = [roi_for(t["obs"], f, W, H) for f in frames]
            zone = (min(r[0] for r in rois), min(r[1] for r in rois), max(r[2] for r in rois), max(r[3] for r in rois))
            plan = {"track": t, "side": side, "frames": frames, "zone": zone, "tiles": {}, "marks": (a, b)}
            plans.append(plan)
            for f in frames:
                jobs.setdefault(f, []).append(("strip", t, zone, plan))
    for f, img in iter_frames(video, jobs.keys(), gap=48):
        for kind, t, zone, plan in jobs[f]:
            x0, y0, x1, y1 = zone
            tile = img[y0:y1, x0:x1].copy()
            if kind == "crop":
                path = out_dir / f"{t['id']}.png"
                save_image(path, tile)
                t["rec"]["crop"] = wd.rel(path)
                t["rec"]["crop_box"] = [int(x0), int(y0), int(x1 - x0), int(y1 - y0)]
            else:
                plan["tiles"][f] = tile
    for plan in plans:
        t, side = plan["track"], plan["side"]
        frames = [f for f in plan["frames"] if f in plan["tiles"]]
        if not frames:
            continue
        a, b = plan["marks"]
        zw = plan["zone"][2] - plan["zone"][0]
        cols = min(len(frames), 7 if zw <= 700 else 4 if zw <= 1300 else 3)
        tile_w = int(min(zw, max(120, (1960 - 6 * (cols + 1)) // cols)))
        labels, colors = [], []
        for f in frames:
            mark = ""
            if side == "enter":
                mark = " start" if f == a else " held" if f == b else ""
            else:
                mark = " leaving" if f == a else " end" if f == b else ""
            labels.append(f"f{f}{mark}")
            colors.append((120, 230, 120) if mark else None)
        e = t["rec"][side]
        title = f"{t['id']} \"{t['text'][:60]}\" · {'entry' if side == 'enter' else 'exit'}: {e['type']}" \
                + (" + " + " + ".join(e["also"]) if e.get("also") else "") + f" · {e.get('duration_frames', 0)} fr · confidence {e.get('confidence')}"
        sheet = make_sheet([plan["tiles"][f] for f in frames], labels, cols=cols, tile_w=tile_w, title=title[: max(40, tile_w * cols // 9)],
                           label_colors=colors)
        path = out_dir / f"{t['id']}_{side}.png"
        save_image(path, sheet)
        e["strip"] = wd.rel(path)
        e["strip_frames"] = [int(f) for f in frames]


def draw_timeline(records: list[dict], copies: list[dict], wd: Workdir, frame_range) -> str | None:
    """viz/text_timeline.png: one row per track, axis in seconds (bottom) and in frame numbers (top)."""
    if not records:
        return None
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from .common import rgb_of_hex
    from .text_anim import describe_edge

    fps = wd.fps
    start, end = frame_range
    n = len(records)
    fig_h = min(40.0, 1.6 + 0.36 * n + (0.5 if copies else 0))
    fig, ax = plt.subplots(figsize=(18, fig_h), dpi=108)
    bg = "#121212"
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    for i, r in enumerate(records):
        y = n - 1 - i
        rgb = [c / 255.0 for c in rgb_of_hex(r["color"])]
        lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
        face = rgb if lum > 0.22 else [c / 255.0 for c in rgb_of_hex(r["background"])]
        x0, x1 = r["first_frame"] / fps, (r["last_frame"] + 1) / fps
        ax.barh(y, x1 - x0, left=x0, height=0.62, color=face, edgecolor="#555555", linewidth=0.6, zorder=3)
        # entry and exit: hatched area over the measured duration
        for side in ("enter", "exit"):
            e = r[side]
            if e.get("duration_frames") and e.get("type") not in ("already present", "still present", "unknown", "cut"):
                a = e["start_frame"] / fps
                b = (e["settled_frame"] if side == "enter" else e["end_frame"] + 1) / fps
                ax.barh(y, max(b - a, 1.0 / fps), left=a, height=0.62, color="none", edgecolor="#000000", hatch="////", linewidth=0, zorder=4)
        for s in r.get("states", [])[1:]:
            ax.plot([s["frame"] / fps] * 2, [y - 0.31, y + 0.31], color="#000000", linewidth=1.6, zorder=5)
        label = r["text"] if len(r["text"]) <= 44 else r["text"][:43] + "…"
        if r.get("states"):
            label = " → ".join(s["text"] for s in r["states"])
            label = label if len(label) <= 52 else label[:51] + "…"
        note = f"{r['id']}  {label}   [{r['cap_height_px']:.0f} px · {describe_edge(r['enter'])} → {describe_edge(r['exit'])}]"
        right = x1 + 0.08
        span = (end - start) / fps
        if right > start / fps + 0.62 * span:
            ax.text(x0 - 0.08, y, note, va="center", ha="right", color="#e6e6e6", fontsize=7.6, zorder=6)
        else:
            ax.text(right, y, note, va="center", ha="left", color="#e6e6e6", fontsize=7.6, zorder=6)
    ax.set_ylim(-0.8, n - 0.2)
    ax.set_xlim(start / fps, end / fps)
    ax.set_yticks([])
    ax.set_xlabel("time (s)", color="#cccccc")
    ax.tick_params(colors="#cccccc", labelsize=8)
    ax.grid(axis="x", color="#2c2c2c", linewidth=0.6, zorder=0)
    for sp in ax.spines.values():
        sp.set_color("#444444")
    top = ax.secondary_xaxis("top", functions=(lambda s: s * fps, lambda f: f / fps))
    top.set_xlabel("frame", color="#cccccc")
    top.tick_params(colors="#cccccc", labelsize=8)
    ax.set_title(f"On-screen text — {n} track(s) · hatching = entry / exit duration · black line = content change",
                 color="#e6e6e6", fontsize=10, pad=26)
    fig.tight_layout()
    out = wd.viz_dir / "text_timeline.png"
    fig.savefig(out, facecolor=bg)
    plt.close(fig)
    return wd.rel(out)


def print_summary(records, styles, copies, ignored, reader, wd, outputs, elapsed):
    from .text_anim import describe_edge

    fps = wd.fps
    print(f"text: {len(records)} track(s) · {len(styles)} style(s) · {len(reader.full_done)} frame(s) read in full, "
          f"{reader.n_roi_calls + len(reader.cache.rois) if False else len(reader.roi_done)} area(s) reread · {elapsed:.0f} s")
    if records:
        tw = 40
        print(f"  {'id':<4} {'start':>7} {'end':>7}  {'frames':>9}  {'text':<{tw}}  {'cap px':>6}  {'color':<8} entry → exit")
        for r in records:
            label = r["text"]
            if r.get("states"):
                label = " → ".join(s["text"] for s in r["states"])
            label = label if len(label) <= tw else label[: tw - 1] + "…"
            print(f"  {r['id']:<4} {r['t0']:>7.2f} {r['t1']:>7.2f}  {r['first_frame']:>4}-{r['last_frame']:<4}  {label:<{tw}}  "
                  f"{r['cap_height_px']:>6.1f}  {r['color']:<8} {describe_edge(r['enter'])} → {describe_edge(r['exit'])}")
    if styles:
        print("styles:")
        for s in styles:
            ex = " · ".join(f"\"{e[:28]}\"" for e in s["examples"][:2])
            w = s["weight"].get("class") or "?"
            lo, hi = s["cap_height_range_px"]
            size = f"{s['cap_height_px']:.0f} px" if hi - lo < 2 else f"{lo:.0f}-{hi:.0f} px"
            print(f"  {s['id']:<3} {s['role']:<30} {size:>10} ({s['cap_height_pct']:.1f}%)  {s['color']} on {s['background']}  {s['case'][:12]:<12} {w:<10} {len(s['tracks'])} track(s)  {ex}")
    if copies:
        print("miniature copies (same text as a larger track, not detailed): "
              + " · ".join(f"\"{c['text'][:24]}\" ×{c['tracks']}" for c in copies[:6]) + (" …" if len(copies) > 6 else ""))
    ign = [f"{v} {k}" for k, v in ignored.items() if v]
    if reader.stats["small"]:
        ign.append(f"{reader.stats['small']} readings of tiny text (under {reader.floor_h:.0f} px)")
    if reader.stats["symbols"]:
        ign.append(f"{reader.stats['symbols']} readings of symbols with no letter or digit")
    if ign:
        print("ignored: " + " · ".join(ign))
    for k, v in outputs.items():
        print(f"{k:<12}: {v}")


# ==========================================================================
# capy text — command
# ==========================================================================


def cmd_text(args):
    import time

    from .text_ocr import pick_engine

    t_start = time.time()
    wd = Workdir(args.workdir)
    video = wd.video()
    W, H = wd.size
    fps, n = wd.fps, wd.n_frames
    start = _frame_of(args.t_from, fps, n, 0)
    end = _frame_of(args.t_to, fps, n, n - 1) + 1
    if end - start < 2:
        die("--from/--to interval too short")
    step = args.step if args.step and args.step > 0 else max(1, int(round(fps / 6.0)))
    min_h = args.min_height if args.min_height and args.min_height > 0 else max(12.0, round(0.015 * H))
    floor_h = 0.6 * min_h
    max_gap = args.max_gap if args.max_gap and args.max_gap > 0 else int(round(0.5 * fps))
    engine = pick_engine(args.engine)
    langs = _langs(args)
    cache = OcrCache(wd, engine, langs, args.correction, args.fresh)
    reader = Reader(wd, video, cache, engine, langs, args.correction, floor_h, (start, end))

    info(f"text: frames {start}-{end - 1} · engine {engine} · coarse pass every {step} frame(s) · "
         f"threshold {min_h:.0f} px (readings under {floor_h:.0f} px ignored)")
    coarse = list(range(start, end, step))
    if (end - 1) not in coarse:
        coarse.append(end - 1)
    reader.read_full(coarse, "coarse pass", bands=not args.no_bands)
    if not args.no_refine and step > 1:
        refine(reader, step, max_gap, min_h)
    elif not args.no_refine:
        refine(reader, 1, max_gap, min_h)
    cache.save()
    dense = not args.no_refine or step == 1
    tracks, copies_raw, ignored = finalize_tracks(reader, fps, max_gap if dense else max(max_gap, 3 * step), min_h, dense)
    for t in tracks:
        t["floor_h"] = floor_h

    shots = wd.load_data("shots", required=False)
    outputs = {}
    records, styles = [], []
    if tracks:
        info(f"  measurements: {len(tracks)} track(s) kept, colors and metrics")
        pick_reference(tracks, video, fps)
        # measured too small to be described reliably (lucky reading of a tiny text)
        tiny = [t for t in tracks if (t["ref"].get("cap_h") or 0) < 0.45 * min_h]
        if tiny:
            ignored["tracks too small"] += len(tiny)
            for t in tiny:
                reader.small_texts[t["text"]] += len(t["obs"])
            tracks = [t for t in tracks if not any(t is x for x in tiny)]
        info("  measurements: frame by frame (ink, opacity, sharpness, position)")
        measure_rows(tracks, video, fps, (start, end), W, H)
        records = build_track_records(tracks, wd, fps, (start, end), shots, not args.no_strips)
        assign_blocks(tracks, W, H)
        styles = build_styles(records, H)
        info("  outputs: crops" + ("" if args.no_strips else " and frame strips"))
        save_crops_and_strips(tracks, wd, video, fps, not args.no_strips)
    copies = summarize_copies(copies_raw, fps)
    timeline = draw_timeline(records, copies, wd, (start, end))

    ignored_out = {k: int(v) for k, v in ignored.items()}
    ignored_out["tiny text reads"] = int(reader.stats["small"])
    ignored_out["symbol reads"] = int(reader.stats["symbols"])
    data = {
        "meta": {
            "engine": engine, "languages": langs, "language_correction": bool(args.correction),
            "frame_size": [W, H], "fps": fps, "n_frames": n, "range": [start, end - 1],
            "coarse_step": step, "refined": bool(not args.no_refine), "min_height_px": min_h, "floor_height_px": floor_h,
            "max_gap_frames": max_gap, "frames_read_full": len(reader.full_done), "zones_reread": len(reader.roi_done),
            "shots_used": bool(shots),
            "conventions": {
                "frames": "first_frame and last_frame are included; t0 = first_frame / fps; t1 = (last_frame + 1) / fps (end of the last frame)",
                "first_frame": "first frame where the text leaves a visible trace (start of the entry animation); first_read_frame = first frame readable by the OCR",
                "box": "median ink box during the held phase, in pixels, origin at the top left; box_norm = fractions of the frame; "
                       "it is the ink of the letters alone (neither the font's sidebearings, nor the card or button carrying the text)",
                "cap_height_px": "cap height (baseline → top of the capitals) during the held phase; cap_height_pct = % of the frame height",
                "color": "ink color (pixels farthest from the background), background = background pixels in the box",
                "enter/exit": "type = main component, also = simultaneous components; direction of a slide = direction of the on-screen movement; measures = frame-by-frame series (1 = held state)",
                "path": "one row per frame: [frame, x, y, w, h, opacity] of the measured ink box",
            },
        },
        "tracks": records,
        "styles": styles,
        "repeated": copies,
        "ignored": {"counts": ignored_out,
                    "small_text_samples": [{"text": t, "reads": int(c)} for t, c in reader.small_texts.most_common(12)]},
    }
    out = wd.save_data("text", data, nd=4)
    outputs["data"] = out
    if timeline:
        outputs["timeline"] = wd.root / timeline
    if records:
        outputs["crops"] = wd.frames_dir / "text"
    outputs["OCR cache"] = cache.path
    print_summary(records, styles, copies, ignored, reader, wd, outputs, time.time() - t_start)
    return 0
