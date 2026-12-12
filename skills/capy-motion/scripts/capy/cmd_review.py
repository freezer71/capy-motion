"""`capy review`: the review kit of a video against its reference.

You do not see the motion and you do not hear the sound. The measurement (`energy --against`) says where the video departs from the
reference; it does not say whether it shows, nor whether the rhythm is right. This kit prepares the judgment of the person who,
for their part, can watch and listen, so that it is quick and comes back to you precise:

  side-by-side.mp4       the reference and the reviewed video, synchronized frame by frame, frame numbers under each half
  sheets/                around each key moment and each measured gap, the reference above, the video below
  index.html             the page to open: side-by-side playback, jump and loop on each gap, slow motion, sound of one or
                         the other, and remarks dated to the frame, to copy and hand back to whoever makes the video
  REVIEW.md              the same content as text, for you: numbers, gaps in sentences, sheets to open
  review.json            the page data

The kit scores nothing: it shows and it locates. A video is judged by watching it.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from . import energy_core as E
from . import stills_core as S
from .cmd_energy import profile_of, signals_of
from .common import Workdir, die, info, need, save_json

FORMAT = "vre.review/1"
ASSETS = Path(__file__).resolve().parents[2] / "assets" / "review"
MARGIN = 12  # frames read before and after a range looped in the page
KINDS = {"missed": "Key moment missed", "smaller": "Smaller key moment", "extra": "Extra jolt", "freeze": "The picture stops",
         "less": "Moves less than the reference", "more": "Moves more than the reference", "sound_missed": "Sound hit missing", "sound_extra": "Extra sound hit"}


def register(sub):
    p = sub.add_parser("review", help="review kit of a video against the reference analysis: energy measurement, synchronized side-by-side video, "
                                      "sheets on each key moment and each gap, page to open to judge and write down remarks")
    p.add_argument("workdir", help="analysis folder of the reference")
    p.add_argument("video", help="the video to review (a transposition, a reproduction, a new pass)")
    p.add_argument("-o", "--out", help="kit folder (default: <analysis>/compare/review_<video name>/)")
    p.add_argument("--label", default="TRIAL", help="name given to the reviewed video in the kit (default: TRIAL)")
    p.add_argument("--no-video", action="store_true", help="does not make the side-by-side video (measurement, sheets and summary only)")
    p.add_argument("--open", action="store_true", help="opens the page at the end")
    p.set_defaults(func=cmd_review)


def _num(x, nd: int = 1) -> str:
    """Number with a decimal point and no trailing zeros: 2 → "2", 1.5 → "1.5"."""
    if x is None:
        return "—"
    s = f"{float(x):.{nd}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def _times(a, b) -> str:
    return f"{_num(a)} times" if a == b else f"{_num(a)} to {_num(b)} times"


def _span(from_: int, to: int) -> str:
    return f"f{from_}" if from_ == to else f"f{from_} → f{to}"


def _spread(a: int, b: int, k: int = 8) -> list[int]:
    if b - a + 1 <= k:
        return list(range(a, b + 1))
    return sorted({int(round(a + i * (b - a) / (k - 1))) for i in range(k)})


def _groups(frames, gap: int = 3):
    """Groups neighboring frames into ranges (two hits one frame apart are the same event)."""
    out = []
    for f in sorted(frames):
        if out and f - out[-1][1] <= gap:
            out[-1][1] = f
        else:
            out.append([f, f])
    return out


def build(prof: dict, m: dict, rows, alerts, tcmp: dict) -> dict:
    """What the review found, arranged to be shown: key moments one by one, points to review in sentences, headline numbers.

    All frame numbers are those of the reference (it is the scale of the side-by-side video); `video_image` gives the number
    in the reviewed video when it does not have the same number of frames.
    """
    n_ref, n = prof["images"], m["n_frames"]
    sc = n / n_ref
    tol = tcmp["tolerance_frames"]
    to_ref = lambda g: max(0, min(n_ref - 1, int(round(g / sc))))  # noqa: E731
    seqs = prof["sequences"]
    seq_of = lambda f: next((k for k, s in enumerate(seqs, 1) if s["from"] <= f <= s["to"]), None)  # noqa: E731
    mine = E.strong_moments(m)
    pc = m.get("changed_share") or []
    amp = {x["image"]: x for x in tcmp.get("key_moment_magnitude") or []}
    lost = set(tcmp["key_moments"]["missed"])

    key_moments = []
    for x in prof["cue_sheet"]["key_moments"]:
        f = x["image"]
        close = [g for g in mine if abs(f * sc - g) <= tol]
        g = min(close, key=lambda v: abs(v - f * sc)) if close else None
        pr, pv = x.get("share_of_frame"), (amp.get(f) or {}).get("share_of_frame_measured")
        state = "missed" if f in lost else "found"
        key_moments.append({"image": f, "sequence": x.get("sequence") or seq_of(f), "strength": x.get("strength"), "reference_share": pr, "video_share": pv, "state": state,
                            "smaller": bool(state == "found" and pr and pv is not None and pv < 0.5 * pr), "video_image": g,
                            "offset": None if g is None else int(round(g - f * sc))})
    extras = [{"image": to_ref(g), "video_image": g, "strength": mine.get(g), "video_share": round(pc[g], 1) if g < len(pc) else None, "sequence": seq_of(to_ref(g))}
              for g in tcmp["key_moments"]["extra"]]
    ref_tf = [x["image"] for x in prof["cue_sheet"]["key_moments"]]
    # "matched" as in the measurement: a reference key moment within reach, even if it has another one closer
    video_key_moments = [{"image": to_ref(g), "video_image": g, "strength": v, "matched": any(abs(f * sc - g) <= tol for f in ref_tf)} for g, v in sorted(mine.items())]

    items = []

    def add(kind, from_, to, text, **kw):
        items.append({"id": f"{kind}-{from_}" + (f"-{to}" if to != from_ else ""), "kind": kind, "title": KINDS[kind], "from": int(from_), "to": int(to), "sequence": seq_of(from_),
                      "text": text, "sheet": None, "loop": [max(0, int(from_) - MARGIN), min(n_ref - 1, int(to) + MARGIN)], **kw})

    for x in key_moments:
        f, pr, pv = x["image"], x["reference_share"], x["video_share"]
        if x["state"] == "missed":
            if pr is None or pv is None:
                txt = f"The reference has a key moment here; the video has none within ± {tol} frames."
            elif pv >= 0.8 * pr:  # as much screen, but no peak: the change is spread over the neighboring frames
                txt = (f"The reference has a key moment here ({_num(pr)}% of the screen changes at once). The video changes as much screen ({_num(pv)}%), "
                       "but without a clear peak: the change is spread over the neighboring frames.")
            else:
                txt = f"The reference has a key moment here: {_num(pr)}% of the screen changes at once. In the video, {_num(pv)}%."
            add("missed", f, f, txt)
        elif x["smaller"]:
            add("smaller", f, f, f"Found, but it changes only {_num(pv)}% of the screen, versus {_num(pr)}% in the reference.")
    for x in extras:
        add("extra", x["image"], x["image"], (f"The video changes at once here ({_num(x['video_share'])}% of the screen). " if x["video_share"] is not None else "The video changes at once here. ")
            + "The reference has no key moment at this point.", video_image=x["video_image"])
    calm = tcmp.get("reference_freezes") or []
    for s_ in tcmp.get("freezes") or []:
        from_, to = to_ref(s_["from"]), to_ref(s_["to"])
        near = next((c for c in calm if c["from"] <= to + tol and from_ - tol <= c["to"]), None)
        add("freeze", from_, to, f"{s_['to'] - s_['from'] + 1} almost still frames. "
            + (f"The reference stops only from f{near['from']} to f{near['to']}." if near else "The reference does not stop here."))
    for s_ in tcmp.get("gap_ranges") or []:
        from_, to = to_ref(s_["from"]), to_ref(s_["to"])
        add(s_["direction"], from_, to, f"Over this range, the video moves {_times(s_['factor_min'], s_['factor_max'])} {s_['direction']} than the reference.",
            factor=[s_["factor_min"], s_["factor_max"]])

    # sound: a strong hit of the reference must find an attack opposite it, and the other way round
    ref_att = prof["cue_sheet"].get("sound_attacks") or []
    vid_att = E.cue_sheet(m, [(int(round(s["from"] * sc)), int(round(s["to"] * sc)), s.get("name")) for s in seqs]).get("sound_attacks") or []
    sound = {"reference": bool(ref_att), "video": bool(vid_att), "reference_strong_hits": sum(1 for x in ref_att if x["strength"] == "strong"), "missing": 0, "extra": 0}
    if ref_att and vid_att:
        miss = [x["image"] for x in ref_att if x["strength"] == "strong" and not any(abs(x["image"] * sc - y["image"]) <= tol for y in vid_att)]
        more = [to_ref(y["image"]) for y in vid_att if y["strength"] == "strong" and not any(abs(x["image"] * sc - y["image"]) <= tol for x in ref_att)]
        sound.update(missing=len(miss), extra=len(more))
        for from_, to in _groups(miss):
            add("sound_missed", from_, to, f"The reference hits hard here. The video has no sound attack within ± {tol} frames.")
        for from_, to in _groups(more):
            add("sound_extra", from_, to, "The video hits hard here. The reference has no sound attack at this point.")
    items.sort(key=lambda x: (x["from"], x["to"]))

    ps = tcmp.get("per_second") or {}
    tf = tcmp["key_moments"]
    summary = {"key_moments": {"reference": tf["reference"], "found": tf["found"], "extra": len(tf["extra"])},
               "freezes": {"reference": len(calm), "video": len(tcmp.get("freezes") or [])},
               "activity": {"reference": (ps.get("activity") or {}).get("target_mean"), "video": (ps.get("activity") or {}).get("measured_mean"),
                            "similarity": (ps.get("activity") or {}).get("similarity")},
               "inner_life": {"reference": (ps.get("inner_life") or {}).get("target_mean"), "video": (ps.get("inner_life") or {}).get("measured_mean"),
                              "similarity": (ps.get("inner_life") or {}).get("similarity")},
               "gaps_by_sequence": len(alerts), "sound": sound}
    return {"key_moments": key_moments, "extra": extras, "video_key_moments": video_key_moments, "to_review": items, "summary": summary, "scale": sc, "tolerance_frames": tol,
            "sequences": [{"n": k, "name": s.get("name"), "from": s["from"], "to": s["to"]} for k, s in enumerate(seqs, 1)], "by_sequence": rows, "gaps_by_sequence": alerts,
            "reference_freezes": calm}


def _smooth(values, k: int):
    """Moving average centered on `k` frames (the edges are averaged over what exists)."""
    import numpy as np

    x = np.array([0.0 if v is None else v for v in values], float)
    x[np.isnan(x)] = 0.0
    if len(x) == 0:
        return []
    k = max(1, min(int(k), len(x)))
    num = np.convolve(x, np.ones(k), mode="same")
    den = np.convolve(np.ones(len(x)), np.ones(k), mode="same")
    return [round(float(v), 2) for v in num / den]


def strips(out: Path, ref_path: Path, vid_path: Path, fps: float, n_ref: int, n_vid: int, kit: dict, label: str) -> dict:
    """Writes the kit's sheets (reference above, reviewed video below) and records their path in the kit."""
    sc = n_vid / n_ref
    to_vid = lambda f: max(0, min(n_vid - 1, int(round(f * sc))))  # noqa: E731
    P = out / "sheets"
    if P.exists():
        for old in P.glob("*.jpg"):
            old.unlink()
    P.mkdir(parents=True, exist_ok=True)
    plans = []  # (file, frames, columns, marked frames, title)

    def around(f):
        return [g for g in range(f - 2, f + 4) if 0 <= g < n_ref]

    for x in kit["key_moments"]:
        f = x["image"]
        name = f"sheets/km_f{f:04d}.jpg"
        state = x["state"] + (", smaller" if x["smaller"] else "")
        plans.append((name, around(f), 6, {f}, f"Key moment f{f} · sequence {x['sequence']} · share of the screen that changes: reference {_num(x['reference_share'])}%, "
                                                f"{label.lower()} {_num(x['video_share'])}% · {state}"))
        x["sheet"] = name
    by_tf = {x["image"]: x["sheet"] for x in kit["key_moments"]}
    for it in kit["to_review"]:
        g, from_, to = it["kind"], it["from"], it["to"]
        if g in ("missed", "smaller"):
            it["sheet"] = by_tf.get(from_)
        elif g == "extra":
            it["sheet"] = f"sheets/extra_f{from_:04d}.jpg"
            plans.append((it["sheet"], around(from_), 6, {from_}, f"Extra jolt around f{from_} · sequence {it['sequence']} · {it['text']}"))
        elif g in ("freeze", "less", "more"):
            it["sheet"] = f"sheets/{'freeze' if g == 'freeze' else 'range'}_f{from_:04d}-f{to:04d}.jpg"
            frames = _spread(max(0, from_ - 1), min(n_ref - 1, to + 1)) if g == "freeze" else _spread(from_, to)
            plans.append((it["sheet"], frames, 8, set(), f"{it['title']} · {_span(from_, to)} · {it['text']}"))
    step = max(1, int(round(fps)))
    kit["sheets"] = {"overview": "sheets/overview.jpg", "key_moments": "sheets/key-moments.jpg" if kit["key_moments"] else None}
    plans.append(("sheets/overview.jpg", list(range(0, n_ref, step)), 8, set(), f"Overview: one frame per second · reference above, {label.lower()} below"))
    if kit["key_moments"]:
        tfs = [x["image"] for x in kit["key_moments"]]
        plans.append(("sheets/key-moments.jpg", tfs, min(10, len(tfs)), {x["image"] for x in kit["key_moments"] if x["state"] == "missed"},
                      "All the reference key moments, at their frame · outlined: those the video does not have"))
    want = sorted({f for _, frames, _, _, _ in plans for f in frames})
    A = S.read(ref_path, want, width=320)
    B = S.read(vid_path, [to_vid(f) for f in want], width=320)
    sizes = {}
    for name, frames, cols, marks, title in plans:
        rows, who, gaps = S.pair_rows(frames, A, lambda f: f"f{f:04d} · {f / fps:.3f} s", B, to_vid, lambda j: f"f{j:04d}", cols=cols, marks=marks)
        tile = min(320, (1960 - 70 - 6 * (cols + 1)) // cols)
        sheet, _ = S.compose(rows, tile_w=tile, headers=[("REF", label)[w] for w in who], title=title, gap_after=gaps)
        S.save(sheet, out / name, quality=88)
        sizes[name] = list(sheet.size)
    kit["sheet_sizes"] = sizes
    return sizes


def side_by_side(ref_path: Path, vid_path: Path, n_ref: int, fps: float, n_vid: int, dst: Path, name: str, label: str) -> tuple[int, int]:
    """Writes the silent video: reference on the left, reviewed video on the right, at the frame rate and over the duration of the reference. Returns (width, height)."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw

    need("ffmpeg")
    A, B = cv2.VideoCapture(str(ref_path)), cv2.VideoCapture(str(vid_path))
    wa, ha = int(A.get(cv2.CAP_PROP_FRAME_WIDTH)), int(A.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cw = 960 if wa >= ha else 540
    ch = int(round(cw * ha / wa / 2)) * 2
    gap, band = 8, 44
    W, H = 2 * cw + gap, ch + band
    ff = subprocess.Popen(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", f"{fps:.6f}", "-i", "-",
                           "-an", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                           # a keyframe every half second, no B-frames: the page jumps and steps frame by frame without waiting
                           "-g", str(max(2, int(round(fps / 2)))), "-bf", "0", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
                           "-movflags", "+faststart", str(dst)], stdin=subprocess.PIPE)
    font = S._font(17)
    base = Image.new("RGB", (W, band), S.SHEET_BG)
    d0 = ImageDraw.Draw(base)
    d0.text((12, 12), "REFERENCE", fill=S.INK, font=font)
    d0.text((cw + gap + 12, 12), f"{label} · {name}"[:60], fill=S.INK, font=font)
    canvas = np.full((H, W, 3), 16, np.uint8)
    sc = n_vid / n_ref

    def fit(im):
        h, w = im.shape[:2]
        k = min(cw / w, ch / h)
        nw, nh = max(2, int(round(w * k))), max(2, int(round(h * k)))
        box = np.full((ch, cw, 3), 16, np.uint8)
        x, y = (cw - nw) // 2, (ch - nh) // 2
        box[y:y + nh, x:x + nw] = cv2.resize(im, (nw, nh), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        return box

    jb, last_b, written = -1, None, 0
    try:
        for i in range(n_ref):
            ok, a = A.read()
            if not ok:
                break
            j = min(n_vid - 1, int(round(i * sc)))
            while jb < j:
                if jb + 1 < j:
                    okb = B.grab()
                else:
                    okb, fb = B.read()
                    if okb:
                        last_b = fb
                if not okb:
                    break
                jb += 1
            canvas[:ch, :cw] = fit(a)
            if last_b is not None:
                canvas[:ch, cw + gap:] = fit(last_b)
            strip = base.copy()
            d = ImageDraw.Draw(strip)
            t = f"f{i:04d} · {i / fps:.3f} s"
            d.text((cw - 12 - d.textlength(t, font=font), 12), t, fill=S.INK_DIM, font=font)
            t = f"f{j:04d}"
            d.text((W - 12 - d.textlength(t, font=font), 12), t, fill=S.INK_DIM, font=font)
            canvas[ch:] = np.asarray(strip)[:, :, ::-1]
            ff.stdin.write(canvas.tobytes())
            written += 1
    finally:
        A.release()
        B.release()
        ff.stdin.close()
    if ff.wait() != 0 or not written:
        die("the side-by-side video could not be encoded (ffmpeg)")
    return W, H


def mux(silent: Path, audio_src: Path, dst: Path, duration: float, tempo: float | None = None) -> bool:
    """Lays the sound of `audio_src` over the silent video. Returns False if the source has no sound."""
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(audio_src)],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    if not probe.stdout.strip():
        return False
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(silent), "-i", str(audio_src), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "192k"]
    if tempo:
        cmd += ["-af", f"atempo={tempo:.6f}"]
    cmd += ["-t", f"{duration:.6f}", "-movflags", "+faststart", str(dst)]
    return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE).returncode == 0


def history(out: Path, kit: dict) -> list:
    """Keeps in the kit folder one line per reviewed state of the video: reviewing a new pass in the same place builds the table of passes.

    A pass is a state of the file (name and modification date). Reviewing the same state twice counts only once.
    """
    path = out / "history.json"
    try:
        hist = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    except Exception:
        hist = []
    b = kit["summary"]
    entry = {"date": kit["date"], "file": kit["video"]["file"], "fingerprint": kit["id"], "key_moments": b["key_moments"]["found"],
             "reference_key_moments": b["key_moments"]["reference"], "extra": b["key_moments"]["extra"], "freezes": b["freezes"]["video"], "activity": b["activity"]["video"],
             "reference_activity": b["activity"]["reference"], "motion_similarity": b["activity"]["similarity"], "life_similarity": b["inner_life"]["similarity"],
             "gaps_by_sequence": b["gaps_by_sequence"], "to_review": len(kit["to_review"])}
    hist = [h for h in hist if isinstance(h, dict) and h.get("fingerprint") != entry["fingerprint"]] + [entry]
    path.write_text(json.dumps(hist, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return hist


HISTORY_ROWS = [("key_moments", "Key moments found", 0), ("extra", "Jolts the reference does not have", 0), ("freezes", "Ranges where the picture stops", 0), ("activity", "Mean activity", 2),
                ("motion_similarity", "Motion, second-by-second similarity", 2), ("life_similarity", "Life in the frame, same similarity", 2),
                ("gaps_by_sequence", "Gaps of more than 50% by sequence", 0), ("to_review", "Points to review", 0)]


def markdown(kit: dict) -> str:
    b, ref, vid = kit["summary"], kit["reference"], kit["video"]
    lab = vid["label"].lower()
    L = [f"# Review — {vid['file']} against {ref['title']}", "",
         f"Kit written on {kit['date']} by `capy review`. **Open `index.html` for the person who judges**: side-by-side playback, jump and loop on each gap, slow motion, "
         "and their remarks dated to the frame, to copy and hand back to you.", "",
         "This kit scores nothing. It says where the video departs from the reference; it does not say whether it shows, nor whether the rhythm is right.", "", "## Summary", "",
         f"| Measurement | Reference | {vid['label'].capitalize()} |", "|---|---|---|",
         f"| Key moments found (within ± {kit['tolerance_frames']} frames) | {b['key_moments']['reference']} | {b['key_moments']['found']} |",
         f"| Jolts the reference does not have | — | {b['key_moments']['extra']} |",
         f"| Ranges where the picture stops | {b['freezes']['reference']} | {b['freezes']['video']} |",
         f"| Mean activity | {_num(b['activity']['reference'], 2)} | {_num(b['activity']['video'], 2)} |",
         f"| Motion, second-by-second similarity (1 = same profile) | 1 | {_num(b['activity']['similarity'], 2)} |",
         f"| Life in the frame, same similarity | 1 | {_num(b['inner_life']['similarity'], 2)} |",
         f"| Gaps of more than 50% by sequence | 0 | {b['gaps_by_sequence']} |"]
    sound = b["sound"]
    if not sound["video"]:
        L.append(f"| Sound | {'present' if sound['reference'] else 'absent'} | **absent** |")
    elif sound["reference"]:
        L.append(f"| Strong reference hits with no attack opposite | {sound['reference_strong_hits']} strong hits | {sound['missing']} missing, {sound['extra']} extra |")
    if vid["images"] != ref["images"]:
        L += ["", f"The reviewed video has {vid['images']} frames and the reference {ref['images']}: all the numbers below are those of the reference (the scale of the side-by-side video)."]
    L += ["", "## To review, in video order", ""]
    if kit["to_review"]:
        L += ["| Frames | What | Detail | Sheet |", "|---|---|---|---|"]
        for it in kit["to_review"]:
            L.append(f"| {_span(it['from'], it['to'])} | {it['title']} | {it['text']} | {('`' + it['sheet'] + '`') if it['sheet'] else '— (to listen to)'} |")
        L += ["", "These lines say where and how much. It is up to you to translate them into staging words before handing them back to whoever makes the video (\"at f166 the pull-back changes only 5% of the screen: "
              "the columns must fill the frame\"), and to drop those the person who watched judges unimportant."]
    else:
        L.append("Nothing: no key moment missed or extra, no freeze, no range outside the reference. It remains to watch and listen.")
    L += ["", "## Key moments of the reference", "", f"| Frame | Sequence | Share of the screen that changes: reference | {vid['label'].capitalize()} | State | Sheet |", "|---|---|---|---|---|---|"]
    for x in kit["key_moments"]:
        L.append(f"| f{x['image']} | {x['sequence']} | {_num(x['reference_share'])}% | {_num(x['video_share'])}% | {x['state']}{' (smaller)' if x['smaller'] else ''}"
                 f"{'' if not x['offset'] else ', %+d frame(s)' % x['offset']} | `{x.get('sheet')}` |")
    L += ["", f"## By sequence ({lab} / reference)", "", "| Sequence | " + " | ".join(lb for _, lb, _, _ in E.METRICS) + " |", "|---|" + "---|" * len(E.METRICS)]
    for r in kit["by_sequence"]:
        cells = []
        for key, _, _, _ in E.METRICS:
            c = r.get(key) or {}
            cells.append(f"{_num(c.get('measured'), 2)} / {_num(c.get('target'), 2)}")
        L.append(f"| {r['name']} | " + " | ".join(cells) + " |")
    if kit["gaps_by_sequence"]:
        L += ["", "Gaps of more than 50%, from largest to smallest:", ""] + [f"- {a}" for a in kit["gaps_by_sequence"]]
    hist = kit.get("history") or []
    if len(hist) > 1:
        L += ["", "## From one pass to the next", "", "Each column is a reviewed state of the video, in review order. The last one is that of this kit.", "",
              "| Measurement | Reference | " + " | ".join(f"Pass {k}" for k in range(1, len(hist) + 1)) + " |", "|---|---|" + "---|" * len(hist)]
        ref_of = {"key_moments": hist[-1].get("reference_key_moments"), "extra": 0, "freezes": kit["summary"]["freezes"]["reference"], "activity": hist[-1].get("reference_activity"),
                  "motion_similarity": 1, "life_similarity": 1, "gaps_by_sequence": 0, "to_review": 0}
        for key, lab_, nd in HISTORY_ROWS:
            L.append(f"| {lab_} | {_num(ref_of.get(key), nd)} | " + " | ".join(_num(h.get(key), nd) for h in hist) + " |")
        L += ["", "Passes: " + "; ".join(f"{k}. `{h.get('file')}` ({h.get('date')})" for k, h in enumerate(hist, 1)) + "."]
    L += ["", "## What this kit does not judge", "",
          "- **the felt rhythm and pace**: two videos can have the same key moments and not give the same impression;",
          "- **the motion of the elements**: a character that slides, a jerk, a stiff trajectory cannot be read on any sheet;",
          "- **the sound**: its character, its felt level, the sync of a sound effect with the picture;",
          "- **legibility in motion**: a text that is sharp on a sheet may go by too fast to be read.", "",
          "All of this is judged in `index.html`. Do not present the video as successful until the person has watched it.", "", "## Files", "",
          "| File | Content |", "|---|---|", "| `index.html` | the review page |"]
    v = kit.get("videos") or {}
    if v.get("trial"):
        L.append(f"| `{v['trial']}` | reference on the left, {lab} on the right, synchronized; sound: {('that of the ' + lab) if v.get('trial_sound') else 'none'} |")
    if v.get("reference"):
        L.append(f"| `{v['reference']}` | the same picture, with the reference sound |")
    L += [f"| `{kit['sheets']['overview']}` | one frame per second, reference above, {lab} below |"]
    if kit["sheets"].get("key_moments"):
        L.append(f"| `{kit['sheets']['key_moments']}` | all the reference key moments at their frame |")
    L += ["| `sheets/km_f….jpg` | six consecutive frames around each key moment |", "| `sheets/range_…`, `freeze_…`, `extra_…` | each measured gap |",
          "| `review.json` | the page data |", "| `history.json` | one line per pass reviewed in this folder |"]
    return "\n".join(L) + "\n"


def page(kit: dict) -> str:
    tpl = ASSETS / "index.html"
    if not tpl.exists():
        die(f"page template not found: {tpl}")
    data = json.dumps(kit, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    title = f"Review — {kit['video']['file']}".replace("&", "&amp;").replace("<", "&lt;")
    return tpl.read_text(encoding="utf-8").replace("__TITLE__", title).replace("__DATA__", data)


def cmd_review(args):
    wd = Workdir(args.workdir)
    other = Path(args.video).expanduser().resolve()
    if not other.is_file():
        die(f"video not found: {other}")
    label = (args.label or "TRIAL").strip() or "TRIAL"
    out = Path(args.out).expanduser() if args.out else wd.sub("compare") / f"review_{other.stem}"
    out.mkdir(parents=True, exist_ok=True)

    prof = profile_of(wd)
    sig = signals_of(wd)
    info(f"measuring the energy of {other.name}…")
    m = E.measure(other)
    if not m["n_frames"]:
        die(f"unreadable video: {other}")
    rows, alerts = E.compare(prof, m)
    tcmp = E.compare_time(prof, m)
    save_json(wd.sub("compare") / f"energy_{other.stem}.json", {"reference": str(wd.root), "video": str(other), "sequences": rows, "gaps": alerts, "over_time": tcmp})

    kit = build(prof, m, rows, alerts, tcmp)
    n_ref, fps, n = prof["images"], float(wd.fps), m["n_frames"]
    notes = wd.root / "notes" / "export.json"
    title = None
    if notes.exists():
        try:
            title = json.loads(notes.read_text(encoding="utf-8")).get("title")
        except Exception:
            title = None
    title = title or (wd.meta.get("platform") or {}).get("title") or wd.root.name
    st = other.stat()
    kit = {"format": FORMAT, "id": f"{other.stem}-{int(st.st_mtime)}", "date": time.strftime("%Y-%m-%d %H:%M"),
           "reference": {"title": title, "folder": str(wd.root), "images": n_ref, "fps": fps, "duration_s": round(n_ref / fps, 3), "width": wd.size[0], "height": wd.size[1]},
           "video": {"file": other.name, "path": str(other), "label": label, "images": n, "fps": round(m["fps"], 3), "duration_s": round(n / m["fps"], 3)}, **kit}
    half = max(3, int(round(fps / 2)))
    sc = n / n_ref
    act_v = m["activity"]
    kit["curves"] = {"window_frames": half, "reference": _smooth(sig["activity"], half),
                     "video": _smooth([act_v[min(n - 1, int(round(i * sc)))] for i in range(n_ref)], half)}

    info("sheets around the key moments and the gaps…")
    strips(out, wd.video_path, other, fps, n_ref, n, kit, label)

    kit["videos"] = {"trial": None, "reference": None, "trial_sound": False, "width": None, "height": None}
    for stale in ("side-by-side.mp4", "side-by-side_reference-sound.mp4", "side-by-side.muted.mp4"):  # those of a previous review would show another pass
        if (out / stale).exists():
            (out / stale).unlink()
    if not args.no_video:
        info("side-by-side video…")
        silent = out / "side-by-side.muted.mp4"
        W, H = side_by_side(wd.video_path, other, n_ref, fps, n, silent, other.name, label)
        ratio = (n / m["fps"]) / (n_ref / fps)
        tempo = ratio if abs(ratio - 1) > 0.01 and 0.5 <= ratio <= 2 else None
        main = out / "side-by-side.mp4"
        has = mux(silent, other, main, n_ref / fps, tempo)
        if not has:
            silent.replace(main)
        ref_dst = out / "side-by-side_reference-sound.mp4"
        has_ref = mux(silent if has else main, wd.video_path, ref_dst, n_ref / fps)
        if has and silent.exists():
            silent.unlink()
        kit["videos"] = {"trial": main.name, "reference": ref_dst.name if has_ref else None, "trial_sound": bool(has), "width": W, "height": H,
                         "sound_stretched": round(tempo, 4) if (tempo and has) else None}

    kit["history"] = history(out, kit)
    save_json(out / "review.json", kit)
    (out / "REVIEW.md").write_text(markdown(kit), encoding="utf-8")
    (out / "index.html").write_text(page(kit), encoding="utf-8")

    b = kit["summary"]
    print(f"review of {other.name} against {title}")
    print(f"  key moments: {b['key_moments']['found']} of {b['key_moments']['reference']} found, {b['key_moments']['extra']} extra · "
          f"freezes: {b['freezes']['video']} (reference: {b['freezes']['reference']}) · motion, second-by-second similarity: {_num(b['activity']['similarity'], 2)} · "
          f"gaps by sequence: {b['gaps_by_sequence']}")
    if len(kit["history"]) > 1:
        prev = kit["history"][-2]
        print(f"  pass {len(kit['history'])} reviewed in this folder; the previous one ({prev.get('file')}, {prev.get('date')}): {prev.get('key_moments')} key moments found, "
              f"{prev.get('freezes')} freeze(s), motion similarity {_num(prev.get('motion_similarity'), 2)}")
    if kit["to_review"]:
        print(f"  {len(kit['to_review'])} point(s) to review:")
        for it in kit["to_review"]:
            print(f"    {_span(it['from'], it['to']):<14} {it['title']} — {it['text']}")
    else:
        print("  nothing to review according to the measurement; it remains to watch and listen")
    print(f"→ {out / 'index.html'}  (to open for the person who judges: side by side, loop on each gap, remarks to copy)")
    print(f"→ {out / 'REVIEW.md'}  (the same content as text) · sheets: {out / 'sheets'}")
    print("Motion and sound can only be judged by watching: this kit locates the gaps, it does not say whether the video is successful.")
    if args.open:
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        try:
            subprocess.run([opener, str(out / "index.html")], check=False)
        except OSError:
            pass
    return 0
