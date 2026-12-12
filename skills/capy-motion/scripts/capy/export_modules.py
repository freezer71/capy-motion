"""Modular split of an export: one brick per dimension of the video, one module per sequence.

    export/
      index.json          the catalogue: which bricks, which sequences, where, what they depend on
      bricks/<name>/      brick.json (format "vre.brick/1"), BRICK.md, and its files (prompt, images, sound…)
      sequences/NN-<name>/ sequence.json (format "vre.sequence/1"), SEQUENCE.md, prompt-video.md, images, sound excerpt

Each folder is **self-contained**: it restates the source, the frame rate and the conventions, and can be copied as is into
another project. So one can take only the transitions, only the music, or a single sequence.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import unicodedata
from pathlib import Path

from . import layout_core as L
from .common import Workdir, ffmpeg, load_json, make_sheet, save_image, save_json

FORMAT_BRICK, FORMAT_SEQ, FORMAT_INDEX = "vre.brick/1", "vre.sequence/1", "vre.index/1"

# name → (title, what it is for, how to reuse it on its own, bricks it depends on)
BRICKS = {
    "theme": ("Theme and content", "what the video says, to whom, in what tone, and through what device", "starting point of a brief; depends on nothing", []),
    "editing": ("Editing", "the structure: sequences, durations, cuts, share of each part", "reuse the storyline for another subject while keeping the proportions", []),
    "transitions": ("Transitions", "each passage from one sequence to the next: type, camera move, duration, curve, sync with the sound",
                    "reuse a single transition in another edit; the frames before, at the peak and after are attached", ["camera", "rhythm"]),
    "camera": ("Camera", "the camera path over the whole duration: what is known of it scene by scene, every move with its curves, and the trajectories key by key",
               "replay a trajectory or a curve in another project", []),
    "layout": ("Layout", "where each element is: the space of each scene (the screen or a world), the elements dimensioned in that space, "
                         "and at the keyframes the on-screen box of each element and each text",
               "place the elements back to the pixel in a reproduction; the dimensioned plans (`plan_fNNNN.jpg`) show the boxes on the frame", ["camera", "texts"]),
    "mechanics": ("Mechanics", "what happens, in numbers: for each animated device, its counts (how many elements, how many per cycle), its tables (start and end frames, "
                               "values before and after) and its paths frame by frame",
                  "rebuild a device without guessing it from keyframes", ["layout", "camera"]),
    "animation": ("Animation", "the named gestures (entries, push-ins, drifts…) and the effects (glows, blurs, backgrounds)", "library of gestures to apply to other elements", []),
    "style": ("Visual style", "palette, accents, background, style tokens, grain, vignetting, rules", "set the visual identity of another project (tokens.css attached)", []),
    "drawing": ("Drawing and construction rules", "how the video is drawn: the rules drawn from all its surveyed tableaux (shading by material, overlay dimensions, templates, "
                                                  "detail density, shape vocabulary), a sheet of examples per role, and a few model tableaux with their vector drawing",
                "draw a new tableau in the same style: `DIRECTION.md` says in what order to use it and which source prevails when two contradict each other; "
                "`prompt-tableau.md` is the brief to fill", ["style"]),
    "typography": ("Typography", "recognized fonts, roles, sizes, weights, colors", "reuse the typographic system", ["style"]),
    "texts": ("On-screen texts", "each text: what it shows and when (content, appearance, disappearance, entry and exit, successive values), and where it is "
                                 "(the frames where it is settled, its box and its cap height, on screen or in the world of its scene)",
              "reuse the timing and placement of the texts while changing the words", ["typography", "layout"]),
    "music": ("Music", "tempo, key, progression, structure, direction, resynthesis cue sheet", "remake or commission the music alone (prompt and cue sheet attached)", []),
    "sfx": ("Sound effects", "each sound event: type, instant, duration, place in the bar", "remake the sound design over another piece of music at the same tempo", ["rhythm"]),
    "rhythm": ("Rhythm and sync", "the bar grid, the points where picture and sound land together, the sync rules", "sync another edit to the same grid", ["music"]),
    "energy": ("Energy", "what makes the impression of rhythm, written as a cue sheet: the visual key moments frame by frame, what lives in the frame second by second, "
                         "the sound attacks and their strength, the calm ranges",
               "place the same key moments and the same density in another video (`CUE_SHEET.md`); the numeric measurement is done at review, with `capy review <analysis> your_video.mp4`",
               ["editing", "rhythm"]),
    "recipe": ("Transposable recipe", "why it works, the storyline stripped of the subject, what needs to be prepared", "transpose the video for another product (prompt attached)", ["theme", "editing"]),
}
# what does not depend on the subject: the bricks of a transposition package (`capy export --transpose`)
TRANSPOSABLES = ["animation", "transitions", "camera", "rhythm", "energy", "music", "sfx", "style", "drawing", "typography"]
ALIAS = {"sound": ["music", "sfx"], "sounds": ["music", "sfx"], "audio": ["music", "sfx"], "motion": ["camera", "animation"], "motions": ["camera", "animation"],
         "transition": ["transitions"], "text": ["texts"], "typo": ["typography"], "color": ["style"], "colors": ["style"], "palette": ["style"],
         "content": ["theme", "texts"], "sync": ["rhythm"], "plan": ["layout"], "arrangement": ["layout"], "mechanic": ["mechanics"],
         "reproduction": ["layout", "mechanics", "camera", "texts"], "rules": ["drawing"], "drawings": ["drawing"], "tableaux": ["drawing"],
         "all": list(BRICKS)}
# what the package cites without containing it
CITED_SOURCES = {"blueprint": "the reproduction blueprint of the analysis (`BLUEPRINT.md`): \"blueprint § 5\" cites its section 5. It says where a value comes from; "
                              "it is in the package only if the export attached it (folder `docs/`, with `capy export --level full`)",
                 "blueprint.json": "the measurements of the analysis, which some tables come from; attached under the same conditions"}
EXTERNAL_TOOLS = {"capy": "toolkit of the `capy-motion` skill: it is not in this package. Without it, everything reads as is (JSON, Markdown, images); "
                         "the sound cue sheet is data to replay with your own synthesizer, and the review commands (`capy review`, `capy stills`) "
                         "only concern the person who reviews, on the machine where the skill is installed"}


def _slug(s, n=40):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > n:  # stop at the end of a word
        s = s[:n + 1].rsplit("-", 1)[0] if "-" in s[:n + 1] else s[:n]
    return s.strip("-")


def resolve(only):
    """"camera, sound" → ['camera', 'music', 'sfx']; raises ValueError on an unknown name."""
    out = []
    for raw in re.split(r"[,+ ]+", only or ""):
        k = _slug(raw)
        if not k:
            continue
        names = [k] if k in BRICKS else ALIAS.get(k)
        if not names:
            raise ValueError(f"unknown brick: \"{raw}\". Available: {', '.join(BRICKS)} (or: sound, motion, all)")
        out += [n for n in names if n not in out]
    return out


# ---------------------------------------------------------------- readable rendering, generic

# a JSON key reads as words once its underscores become spaces; the keys below need a unit, a symbol or a fuller wording
_LABELS = {"see_transition": "described under transition #", "prompt_en": "prompt (in English)", "title_en": "title (in English)", "drift_px": "drift (px)",
           "level_db": "level (dB)", "level_lufs": "level (LUFS)", "duration_s": "duration (s)", "cap_height_pct": "cap height (% of the height)",
           "world_box": "box in the world", "cap_height_px": "cap height (px)", "dispersion_px": "dispersion (px)", "max_gap_px": "max gap (px)", "n": "#", "t": "t (s)",
           "fade_before_from": "fade before, from", "fade_after_to": "fade after, up to", "downbeat_offset_frames": "downbeat offset (frames)",
           # `fonts` section of the blueprint
           "similarity_iou": "measured similarity", "display": "display (titles)", "ui": "interface (ui)", "logo_wordmark": "logo",
           # measurement of `capy shots`: a segment runs from one cut or transition to the next; it is not a sequence of the analyst
           "mean_segment_duration_s": "mean time between two cuts or transitions (s)",
           # "drawing" brick
           "height_px": "height (px)"}


def _label(k):
    k = str(k)
    if k in _LABELS:
        return _LABELS[k]
    if k.endswith("_rel"):  # from_rel, to_rel, image_rel: quoted as is in the conventions
        return k
    words = k.split("_")
    if k == "measured_types":
        return "measured types"
    return " ".join(words)


def _s(x):
    """A value on one line, whole: nothing is cut."""
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, float):
        t = str(x)
        return t[:-2] if t.endswith(".0") else t
    if isinstance(x, dict):
        return " · ".join(f"{_label(k)} {_s(v)}" for k, v in x.items() if not _empty(v))
    if isinstance(x, (list, tuple)):
        if all(not isinstance(i, (dict, list, tuple)) for i in x):
            return ", ".join(_s(i) for i in x)
        return "; ".join(("(" + _s(i) + ")") if isinstance(i, dict) else ("[" + _s(i) + "]") if isinstance(i, (list, tuple)) else _s(i) for i in x)
    return str(x)


def _cell(x):
    return "—" if _empty(x) else _s(x).replace("|", "/").replace("\n", " ")


def _empty(x):
    return x is None or x == "" or x == [] or x == {}


def _table(rows, keys=None):
    """Markdown table of a list of records, every column and every cell whole."""
    if keys is None:
        keys = []
        for i in rows:
            keys += [k for k in i if k not in keys and not _empty(i[k])]
    return ["| " + " | ".join(_label(k) for k in keys) + " |", "|" + "---|" * len(keys)] + ["| " + " | ".join(_cell(i.get(k)) for k in keys) + " |" for i in rows]


def _records(rows):
    """A list of records: as a table if it stays readable, otherwise one card per record — never a column left out nor a cell cut."""
    keys = []
    for i in rows:
        keys += [k for k in i if k not in keys and not _empty(i[k])]
    if not keys:
        return []
    widest = max(len(_cell(i.get(k))) for i in rows for k in keys)
    if (len(keys) <= 14 and widest <= 120) or (len(keys) <= 7 and widest <= 400):  # few columns: a sentence fits in a cell
        return _table(rows, keys)
    L = []
    for i in rows:
        # the title of a card: its name if it has one, otherwise its first short field, completed with a frame number
        short = [k for k in keys if not _empty(i.get(k)) and not isinstance(i[k], (dict, list)) and len(_s(i[k])) <= 60]
        named = next((k for k in ("name", "title", "text") if k in short), None)
        head = [named] if named else short[:1]
        if head and head[0] != "image" and "image" in short:
            head.append("image")
        title = " · ".join(_s(i[k]) if k == named else f"{_label(k)} {_s(i[k])}" for k in head) if head else "—"
        L += ["", f"**{title}**", ""]
        L += [f"- {_label(k)}: {_s(i[k])}" for k in keys if k not in head and not _empty(i.get(k))]
    return L[1:] if L and L[0] == "" else L


def _md(v, depth=0):
    L = []
    if isinstance(v, dict):
        for k, x in v.items():
            if _empty(x):
                continue
            label = _label(k)
            nested = isinstance(x, dict) or (isinstance(x, list) and any(isinstance(i, (dict, list)) for i in x))
            if nested and depth <= 1:
                body = _md(x, depth + 1)
                L += ([""] if L and L[-1] != "" else []) + [f"{'##' if depth == 0 else '###'} {label[0].upper() + label[1:]}", ""] + (body[1:] if body and body[0] == "" else body) + [""]
            elif isinstance(x, list) and len(x) > 1 and any(len(_s(i)) > 60 for i in x):  # sentences: one per line
                L += [f"- **{label}**:"] + [f"  - {_s(i)}" for i in x]
            else:
                L.append(f"- **{label}**: {_s(x)}")
    elif isinstance(v, list):
        if v and all(isinstance(i, dict) for i in v):
            L += _records(v)
        else:
            L += [f"- {_s(i)}" for i in v]
    else:
        L.append(_s(v))
    return L


# ---------------------------------------------------------------- shared data

def real_blueprint(bp):
    """The numeric blueprint, without the sections left at their template value ("to fill"): a template is not data."""
    from .cmd_blueprint import MANUAL_KEYS

    def filled(v):
        if isinstance(v, dict):
            return not any(str(k).startswith("_to_fill") for k in v)
        if isinstance(v, list):
            return not any((isinstance(i, dict) and any(str(k).startswith("_to_fill") for k in i)) or (isinstance(i, str) and i.startswith("_to_fill")) for i in v)
        return True
    return {k: v for k, v in (bp or {}).items() if MANUAL_KEYS.get(k) != v and filled(v)} if isinstance(bp, dict) else {}


class _Ctx:
    def __init__(self, wd: Workdir, card: dict, notes: dict):
        self.wd, self.card, self.notes, self.fps = wd, card, notes, wd.fps
        opt = lambda rel: (json.loads((wd.root / rel).read_text(encoding="utf-8")) if (wd.root / rel).exists() else {})
        self.shots, self.rhythm, self.cues = opt("data/shots.json"), opt("data/rhythm.json"), opt("audio_cues.json")
        self.bp, self.text = real_blueprint(opt("blueprint.json")), opt("data/text.json")
        self.seqs = card["editing"].get("sequences") or []
        self.moves = card["motion"].get("moves") or []
        # grid: the exact (decimal) position of the downbeat of each whole bar. The pickup has no downbeat.
        self.bars = [(b.get("bar"), float(b["t0"]) * self.fps if b.get("t0") is not None else float(b.get("start_frame")))
                     for b in self.rhythm.get("bars") or [] if not b.get("pickup") and (b.get("t0") is not None or b.get("start_frame") is not None)]
        pick = next((b for b in self.rhythm.get("bars") or [] if b.get("pickup")), None)
        self.pickup = int(round(self.bars[0][1])) if pick and self.bars else None
        # a single list of sound events in the whole package: the measured one (the resynthesis cue sheet is a transcription of it, with its own names)
        self.events = [dict(e) for e in card["sound"].get("events") or []]
        self.paths = {}
        for cp in sorted(wd.probes_dir.glob("campath_*.json")):
            try:
                d = load_json(cp)
                if d.get("keyframes"):
                    self.paths[cp.stem] = d
            except Exception:
                pass
        s = card["source"]
        self.source = {"title": s.get("title"), "url": s.get("url"), "fps": s.get("fps"), "images": s.get("images"),
                       "width": s.get("width"), "height": s.get("height"), "duration_s": s.get("duration_s")}
        self.size = (float(s.get("width") or wd.size[0]), float(s.get("height") or wd.size[1]))
        self.scenes, self.scenes_declared = L.scenes(self.bp, wd.n_frames, self.paths)
        if self.scenes_declared:  # a global move measured in a scene without a camera is a move of the elements
            for m in self.moves:
                if m.get("from") is not None:
                    nat = self.nature(m["from"], m["to"])
                    if nat:
                        m["nature"] = nat
        self.conventions = ("instants as frame numbers (first frame = 0); positions and boxes in pixels of the original frame, origin at the top left, "
                            "a box is written [x, y, width, height]; camera: screen = zoom × world + (tx, ty); dx, dy of a move: displacement of the content on screen "
                            "(positive dx: the content goes right, so the camera goes left); \"from_rel / to_rel\" = frames counted from the start of the module and clamped to its range "
                            "(an element that extends beyond it keeps its absolute bounds \"from / to\")")

    def nature(self, a, b):
        """What a global move measured from a to b is: the camera's, or the elements' when the scene has no camera. None if the scenes do not say."""
        parts = []
        for sc in self.scenes:
            n = min(b, sc["to"]) - max(a, sc["from"]) + 1
            if n > 0 and (L.is_world(sc) or L.is_screen(sc)):
                parts.append((n, "camera" if L.is_world(sc) else "elements", sc["id"]))
        if not parts:
            return None
        span = max(1, b - a + 1)
        kinds = {k for n, k, _ in parts if 3 * n >= span} or {max(parts)[1]}
        if kinds == {"camera"}:
            return "camera"
        if kinds == {"elements"}:
            return "elements (scene without camera)"
        cam = next(i for n, k, i in sorted(parts, reverse=True) if k == "camera")
        els = next(i for n, k, i in sorted(parts, reverse=True) if k == "elements")
        return f"straddling: camera in \"{cam}\", elements in \"{els}\""

    def downbeat(self, frame):
        """(bar number, offset in frames) at the nearest downbeat; the offset is counted from its exact position."""
        if not self.bars or frame is None:
            return None, None
        n, st = min(self.bars, key=lambda b: abs(b[1] - frame))
        return n, round(frame - st, 1)

    def seq_at(self, frame):
        hit = [q for q in self.seqs if q["from"] <= frame <= q["to"]]
        return hit[-1] if hit else None

    def moves_in(self, a, b):
        return [m for m in self.moves if m.get("from") is not None and m["from"] <= b and m["to"] >= a]

    def keys_in(self, a, b):
        """Camera keys of each scene in a "world" space, within the range [a, b]: {scene: [[image, zoom, tx, ty, source], …]}, all keys."""
        out = {}
        for sc in self.scenes:
            ks = [k for k in sc["camera_keys"] if a <= k["image"] <= b]
            if len(ks) >= 2:
                out[sc["id"]] = [[k["image"], round(k["zoom"], 4), round(k["tx"], 1), round(k["ty"], 1), k["source"]] for k in ks]
        return out


def _transitions(c: _Ctx):
    from .cmd_export import _move_en

    cuts = [x.get("frame") for x in c.shots.get("cuts") or []]
    auth = [t for t in c.notes.get("transitions") or [] if t.get("image") is not None]
    rows = []
    src = [(t.get("start_frame"), t.get("end_frame"), t.get("peak_frame"), bool(t.get("motion_blur")), "measured") for t in c.shots.get("transitions") or []]
    for a, b, pk, blur, origin in src:
        # a measured transition that the analyst looked at: their bounds and their verdict on the blur prevail over the measurement
        # (the measurement takes for a blur anything that loses sharpness: a white flash, a cross-fade during a zoom)
        au = next((t for t in auth if abs(t["image"] - pk) <= 3), None)
        if au:
            a2 = au["from"] if isinstance(au.get("from"), int) else a
            b2 = au["to"] if isinstance(au.get("to"), int) else b
            blur2 = bool(au["motion_blur"]) if "motion_blur" in au else blur
            if (a2, b2, blur2) != (a, b, blur):
                a, b, blur, origin = a2, b2, blur2, "measured, refined by the analyst"
        rows.append([a, b, pk, blur, origin])
    for k, t in enumerate(auth):
        if not any(abs(t["image"] - r[2]) <= 3 for r in rows):
            # the analyst can give the bounds they surveyed (`from`, `to`) and say whether there is motion blur; otherwise ± 4 frames around the peak, and an assumed blur
            a_ = t["from"] if isinstance(t.get("from"), int) else max(0, t["image"] - 4)
            b_ = t["to"] if isinstance(t.get("to"), int) else min(c.wd.n_frames - 1, t["image"] + 4)
            rows.append([a_, b_, t["image"], bool(t.get("motion_blur", True)), "surveyed by the analyst"])
    for cf in cuts:
        if not any(r[0] - 2 <= cf <= r[1] + 2 for r in rows):
            rows.append([cf, cf, cf, False, "measured"])
    out = []
    rows = sorted(rows, key=lambda r: r[2])
    # a long move can cover several transitions: it is described once, under the one it overlaps most, and the others refer to it
    strongest = lambda a, b: sorted(c.moves_in(a - 2, b + 2), key=lambda m: -(abs((m.get("zoom") or 1) - 1) * 1000 + abs(m.get("dx") or 0) + abs(m.get("dy") or 0)))
    owner = {}
    for n, (a, b, pk, blur, origin) in enumerate(rows, 1):
        for m in strongest(a, b)[:3]:  # the same three moves as those that will be listed under this transition
            ov = min(b + 2, m["to"]) - max(a - 2, m["from"])
            if (m["from"], m["to"]) not in owner or ov > owner[(m["from"], m["to"])][0]:
                owner[(m["from"], m["to"])] = (ov, n)
    for n, (a, b, pk, blur, origin) in enumerate(rows, 1):
        cut = next((cf for cf in cuts if a - 2 <= cf <= b + 2), None)
        mv = strongest(a, b)
        au = next((t for t in auth if abs(t["image"] - pk) <= 3), {})
        nat = c.nature(a, b) if c.scenes_declared else None
        who = "the elements" if nat and nat.startswith("elements") else "the camera and the elements" if nat and nat.startswith("straddling") else "the camera"
        kind = au.get("type") or ("hard cut" if a == b and cut is not None else f"cut hidden in a move of {who}" if cut is not None
                                  else f"carried by a move of {who}" if blur else "change of state without movement")
        bar, off = c.downbeat(pk)
        before, after = c.seq_at(max(0, a - 1)), c.seq_at(min(c.wd.n_frames - 1, b + 1))
        sound = [e for e in c.events if e.get("image") is not None and abs(e["image"] - pk) <= 3]
        out.append({"n": n, "image": pk, "t": round(pk / c.fps, 2), "from": a, "to": b, "duration_frames": b - a + 1, "type": kind, "name": au.get("name"), "description": au.get("description"),
                    "cut_at_frame": cut, "motion_blur": blur, "origin": origin,
                    "from_sequence": before and before["n"], "to_sequence": after and after["n"],
                    "camera": [{k: m.get(k) for k in ("from", "to", "type", "zoom", "dx", "dy", "curve", "cubic_bezier", "nature", "reliability") if m.get(k) is not None}
                               if owner[(m["from"], m["to"])][1] == n else {"from": m["from"], "to": m["to"], "see_transition": owner[(m["from"], m["to"])][1]} for m in mv[:3]],
                    "bar": bar, "downbeat_offset_frames": off, "sound": [{"image": e["image"], "type": e.get("type")} for e in sound],
                    "prompt_en": au.get("prompt_en") or ("Transition: " + (f"{_move_en(mv[0])}, {mv[0].get('curve') or 'ease in-out'}, " if mv else "")
                                                         + f"{b - a + 1} frame{'s' if b > a else ''} at {c.fps:g} fps" + (", strong motion blur" if blur else "") + (", hard cut hidden inside the move" if cut is not None and a != b else ""))})
    for f_ in c.shots.get("fades") or []:
        # the measurement dates the solid frames (all black or all white) and counts the ramp frames before and after: the fade is the ramp
        a, b = f_.get("start_frame"), f_.get("end_frame")
        if a is None or b is None:
            continue
        col = f_.get("color") or "black"
        en = f_.get("color") or "black"
        # the measurement counts the passages from one frame to the next where the light changes: n passages before the solid frame are n − 1 fade frames
        # (the first frame of the count is the last solid frame)
        before, after = max(0, int(f_.get("fade_out_frames_before") or 0) - 1), max(0, int(f_.get("fade_in_frames_after") or 0) - 1)
        hold = b - a + 1
        if before:
            out.append({"n": len(out) + 1, "image": a - before, "t": round((a - before) / c.fps, 2), "from": a - before, "to": a - 1, "duration_frames": before, "type": f"fade to {col}",
                        "solid_from": a, "solid_to": b, "origin": "measured", "prompt_en": f"Fade to {en} over {before} frames, then hold {en} for {hold} frame{'s' if hold > 1 else ''}"})
        if after:
            out.append({"n": len(out) + 1, "image": b + 1, "t": round((b + 1) / c.fps, 2), "from": b + 1, "to": b + after, "duration_frames": after, "type": f"fade from {col}",
                        "solid_from": a, "solid_to": b, "origin": "measured", "prompt_en": f"Hold {en} for {hold} frame{'s' if hold > 1 else ''}, then fade in from {en} over {after} frames"})
        if not before and not after:
            out.append({"n": len(out) + 1, "image": a, "t": round(a / c.fps, 2), "from": a, "to": b, "duration_frames": hold, "type": f"solid frame ({col}), no fade", "origin": "measured",
                        "prompt_en": f"Hard switch to {en} for {hold} frame{'s' if hold > 1 else ''}"})
    return out


# ---------------------------------------------------------------- layout and mechanics

PLAN_W = 960
C_ELEMENT, C_TEXT = (40, 170, 255), (255, 150, 40)  # RGB: blue for dimensioned elements, orange for measured texts


def _r(v, nd=1):
    return None if v is None else round(float(v), nd)


def _seq_frames(c, a, b):
    """The three frames of a sequence (start, middle, end), never on a uniform frame: a fade black shows nothing, and two blacks are twice the same file.

    A frame is called uniform when the standard deviation of its luma (`shots.json → signals.luma_std`) is below 2 levels out of 255. The first frame moves forward, the last one
    moves back, the middle one takes the nearest that is not uniform; a sequence that is uniform throughout has no frame.
    """
    off = min(4, (b - a) // 2)
    want = [a + off, (a + b) // 2, b - off]
    std = (c.shots.get("signals") or {}).get("luma_std") or []
    if not std:
        return sorted(set(want))
    flat = lambda f: f < len(std) and std[f] < 2.0
    ok = [f for f in range(a, b + 1) if not flat(f)]
    if not ok:
        return []
    first = next((f for f in ok if f >= want[0]), ok[-1])
    last = next((f for f in reversed(ok) if f <= want[2]), ok[0])
    mid = min(ok, key=lambda f: abs(f - want[1]))
    return sorted({first, mid, last})


def _key_frames(sc):
    """Keyframes of a scene: those the analyst named; otherwise its reference frame and three spread-out frames."""
    a, b = sc["from"], sc["to"]
    if sc["keyframes"]:
        return sorted({f for f in sc["keyframes"] if a <= f <= b})
    fr = {a + min(4, (b - a) // 2), (a + b) // 2, b - min(4, (b - a) // 2)}
    if sc.get("reference") is not None and a <= sc["reference"] <= b:
        fr.add(sc["reference"])
    return sorted(fr)


def _layout(c: _Ctx):
    """"layout" brick: spaces, dimensioned elements, on-screen boxes at the keyframes, dated text boxes."""
    comps = c.bp.get("components") if isinstance(c.bp.get("components"), dict) else {}
    tracks = [t for t in c.text.get("tracks") or [] if len(str(t.get("text") or "")) >= 3]
    said = {t.get("id"): t.get("text") for t in c.card["typography"].get("texts") or [] if t.get("id")}
    tracks = [t for t in tracks if t.get("id") in said] if said else tracks  # without the false reads discarded by the analyst
    values = {t.get("id"): t.get("values") or [] for t in c.card["typography"].get("texts") or [] if t.get("id")}

    def name(t, f=None):
        """What the text shows: at frame f if its content changes, otherwise its content."""
        if f is not None:
            hit = next((v["text"] for v in values.get(t.get("id")) or [] if v["from"] <= f <= v["to"]), None)
            if hit:
                return hit
        return said.get(t.get("id")) or t.get("text")

    spaces, elems, keyfr, todo = [], [], [], []
    # each text: its scene, its settled phase, and its box in the world when the scene has a camera (the same computations as the texts brick, which is its home)
    info = {}
    for t in tracks:
        a, b = t.get("first_frame"), t.get("last_frame")
        sc = L.scene_of(c.scenes, a, b) if a is not None and b is not None else None
        pa, pb = L.posed_range(t, sc, c.size)
        info[id(t)] = (sc, pa, pb, L.text_in_world(t, sc, c.size) if sc is not None and L.is_world(sc) else None)
    for sc in c.scenes:
        els = L.elements(comps.get(sc["id"]) or {})
        ks = sc["camera_keys"]
        cam = (f"{len(ks)} keys, from f{ks[0]['image']} to f{ks[-1]['image']}" + (f"; {sc['camera']}" if sc.get("camera") else "")) if ks else \
              ("no camera" + (f"; {sc['camera']}" if sc.get("camera") else "") if L.is_screen(sc) else (sc.get("camera") or "not specified"))
        spaces.append({"scene": sc["id"], "from": sc["from"], "to": sc["to"], "space": L.space_of(sc), "camera": cam, "dimensioned_elements": len(els), "note": sc.get("note")})
        if sc.get("not_found"):
            todo.append(f"scene \"{sc['id']}\": trajectory not found in probes/ ({', '.join(sc['not_found'])})")
        if sc.get("several_references"):
            todo.append(f"scene \"{sc['id']}\": its trajectories do not have the same reference frame; only the first one is kept")
        for e in els:
            row = {"scene": sc["id"], "name": e["name"], "shape": e["shape"], "x": _r(e["x"]), "y": _r(e["y"])}
            if e["shape"] != "point":
                row |= {"width": _r(e["width"]), "height": _r(e["height"])}
            if e.get("points"):
                row["points"] = e["points"]
            if e.get("present"):
                row["present"] = ", ".join(f"f{a_} → f{b_}" for a_, b_ in e["present"])
            if e.get("details"):
                row["details"] = e["details"]
            elems.append(row)
        if not L.is_world(sc) and not L.is_screen(sc):
            todo.append(f"scene \"{sc['id']}\" (f{sc['from']} → f{sc['to']}): no trajectory, no keys, no `\"space\": \"screen\"`: its space is not known, nothing is placed in it")
            continue
        for f in _key_frames(sc):
            cam_f = L.camera_at(sc, f, c.size)
            if cam_f is None:
                todo.append(f"keyframe f{f} of scene \"{sc['id']}\": no camera key brackets it")
                continue
            row = {"image": f, "scene": sc["id"], "zoom": round(cam_f["zoom"], 4), "tx": _r(cam_f["tx"]), "ty": _r(cam_f["ty"]), "camera": cam_f["source"], "elements": [], "texts": []}
            named = f in sc["keyframes"]
            for e in els:
                if not L.is_present(e, f):  # the analyst dated its presence: at this frame it is not shown in this place
                    continue
                box = L.to_screen([e["x"], e["y"], e["width"], e["height"]], cam_f)
                if e["shape"] == "point":
                    if not (0 <= box[0] < c.size[0] and 0 <= box[1] < c.size[1]):
                        continue
                    row["elements"].append({"name": e["name"], "x": _r(box[0]), "y": _r(box[1]), "in_frame": "whole"})
                    continue
                vis = L.visibility(box, c.size)
                if vis != "off frame":
                    row["elements"].append({"name": e["name"], "x": _r(box[0]), "y": _r(box[1]), "width": _r(box[2]), "height": _r(box[3]), "in_frame": vis})
            for t in tracks:
                t_sc, pa, pb, world = info[id(t)]
                if not (t.get("first_frame", 0) <= f <= t.get("last_frame", -1)) or (t_sc is not None and t_sc is not sc and not (t_sc["from"] <= f <= t_sc["to"])):
                    continue
                # a text fixed to the world, in its settled phase: its box is computed (the measurement of a single frame can be aberrant); otherwise it is read on the frame
                if world and t_sc is sc and world["fixed"] and pa <= f <= pb:
                    bx = L.to_screen(world["box"], cam_f)
                    if L.visibility(bx, c.size) != "off frame":
                        row["texts"].append({"text": name(t, f), "x": _r(bx[0]), "y": _r(bx[1]), "width": _r(bx[2]), "height": _r(bx[3]), "source": "computed"})
                    continue
                bx = L.text_box_at(t, f)
                if bx:
                    source = "measured"
                    if world and t_sc is sc:  # does the measurement of this frame stray from the text's box in the world?
                        wb, ref = L.to_world(bx, cam_f), world["box"]
                        far = math.hypot(wb[0] + wb[2] / 2 - ref[0] - ref[2] / 2, wb[1] + wb[3] / 2 - ref[1] - ref[3] / 2)
                        ratio = wb[2] / max(1e-6, ref[2])
                        posed = pa <= f <= pb
                        # in its settled phase: far from its place or its size; during its entry or its exit, where it may move: only a size out of all proportion
                        if (posed and (far > max(3 * L.FIXED, 3 * world["dispersion"]) or not (0.7 <= ratio <= 1.4))) or not (0.5 <= ratio <= 2.0):
                            source = "measured, aberrant on this frame (tracking lost part of the text there)"
                    row["texts"].append({"text": name(t, f), "x": _r(bx[0]), "y": _r(bx[1]), "width": _r(bx[2]), "height": _r(bx[3]), "source": source})
            if named or row["elements"] or row["texts"]:  # a frame chosen by default where nothing is dimensioned teaches nothing
                keyfr.append(row)
    if not c.scenes_declared:
        todo.insert(0, "blueprint.json → scenes: the space and the camera of each scene (without this section, only the ranges of the measured trajectories are known)")
    if not elems:
        todo.append("blueprint.json → components: the dimensioned elements, grouped by scene (rect, point, center and size, or points)")
    return {"note": "Each scene has its space: the screen itself, or a \"world\" (the screen as it is at a reference frame), in which the camera is written "
                    "screen = zoom × world + (tx, ty). A box reads x, y (top left corner), width, height, in pixels. \"At keyframes\" gives the box of each element "
                    "on screen, computed with the camera of that frame; \"in frame\" says whether that box fits in the frame, not whether the element is shown. An element whose "
                    "presence the analyst dated (\"present\") appears only at the frames where it is shown in that place; the others appear as soon as they are in frame, and it is "
                    "the mechanics that say when they appear. A text box is \"computed\" there when the text is fixed to the world "
                    "and settled at that frame (its box in the world, passed through the camera), \"measured\" otherwise (read on the frame itself); a text whose content changes carries "
                    "the content it shows at that frame. The dimensioned plans draw these boxes on the frame: elements in blue, texts in orange. The box of each text in its space, "
                    "the frames where it is settled, its entry and its exit are in `bricks/texts/`.",
            "spaces": spaces, "elements": elems, "at_keyframes": keyfr, "to_complete": todo}


def _layout_md(ct):
    out = []
    if ct.get("to_complete"):
        out += ["", "**To complete in the analysis** (the package cannot say it in its place):", ""] + [f"- {x}" for x in ct["to_complete"]]
    if ct.get("spaces"):
        out += ["", "## Spaces", ""] + _table(ct["spaces"])
    by = {}
    for e in ct.get("elements") or []:
        by.setdefault(e["scene"], []).append(e)
    if by:
        out += ["", "## Elements, in the space of their scene", ""]
        for sc, els in by.items():
            rep = next((r["space"] for r in ct.get("spaces") or [] if r["scene"] == sc), "")
            out += [f"### Scene \"{sc}\" — {rep}", ""] + _table([{k: v for k, v in e.items() if k not in ("scene", "points")} for e in els]) + [""]
            out += [f"- **{e['name']}**, points: " + " → ".join(f"({q[0]:g}, {q[1]:g})" for q in e["points"]) for e in els if e.get("points")]
            out += [""]
    if ct.get("at_keyframes"):
        out += ["## At keyframes — boxes on screen", ""]
        for r in ct["at_keyframes"]:
            out += [f"### Frame f{r['image']} — scene \"{r['scene']}\"", "",
                    f"zoom {_s(r['zoom'])} · tx {_s(r['tx'])} · ty {_s(r['ty'])} · camera: {r['camera']}" + (f" · plan: `{r['plan']}`" if r.get("plan") else ""), ""]
            if r.get("elements"):
                out += _table(r["elements"], ["name", "x", "y", "width", "height", "in_frame"]) + [""]
            if r.get("texts"):
                out += ["Texts:", ""] + _table(r["texts"], ["text", "x", "y", "width", "height", "source"]) + [""]
            if not r.get("elements") and not r.get("texts"):
                out += ["No dimensioned element and no measured text on this frame.", ""]
    return out


def _plan(img, row, size):
    """The dimensioned plan of a keyframe: the frame, with the box of each element (blue) and of each text (orange)."""
    from PIL import ImageDraw

    from .common import bgr_to_pil, ui_font

    im = bgr_to_pil(img).convert("RGB")
    k = im.width / size[0]
    d = ImageDraw.Draw(im)
    font = ui_font(12)

    def tag(x, y, text, col):
        w = d.textlength(text, font=font)
        y0 = y - 16 if y >= 18 else y + 3
        x0 = max(0, min(im.width - w - 6, x))
        d.rectangle([x0, y0, x0 + w + 6, y0 + 14], fill=(12, 12, 12))
        d.text((x0 + 3, y0), text, fill=col, font=font)

    def frame(e, col):
        x0, y0 = e["x"] * k, e["y"] * k
        if e.get("width") is None:  # a point: a cross
            d.line([x0 - 7, y0, x0 + 7, y0], fill=(0, 0, 0), width=4)
            d.line([x0, y0 - 7, x0, y0 + 7], fill=(0, 0, 0), width=4)
            d.line([x0 - 6, y0, x0 + 6, y0], fill=col, width=2)
            d.line([x0, y0 - 6, x0, y0 + 6], fill=col, width=2)
        else:
            x1, y1 = (e["x"] + e["width"]) * k, (e["y"] + e["height"]) * k
            d.rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], outline=(0, 0, 0), width=1)
            d.rectangle([x0 - 1, y0 - 1, x1 + 1, y1 + 1], outline=col, width=2)
        return x0, y0

    for e in row.get("elements") or []:
        frame(e, C_ELEMENT)
    for t in row.get("texts") or []:
        frame(t, C_TEXT)
    for e in row.get("elements") or []:  # the names over the lines
        tag(e["x"] * k, e["y"] * k, e["name"], C_ELEMENT)
    return im


def _text_paths(c: _Ctx):
    """The ink box of each text frame by frame, as tracking measured it. A range where it does not move (within 1 pixel) is reduced to its two ends."""
    kept = {t.get("id"): t.get("text") for t in c.card["typography"].get("texts") or [] if t.get("id")}
    out = {}
    for t in c.text.get("tracks") or []:
        if t.get("id") not in kept or not t.get("path"):
            continue
        rows, last = [], None
        path = t["path"]
        for i, row in enumerate(path):
            cur = [int(row[0])] + [round(float(v), 1) for v in row[1:6]]
            moved = last is None or any(abs(cur[k] - last[k]) > 1 for k in range(1, 5))
            if moved or i == len(path) - 1:
                if rows and i > 0 and rows[-1][0] != int(path[i - 1][0]):  # the last still frame before the movement
                    prev = path[i - 1]
                    rows.append([int(prev[0])] + [round(float(v), 1) for v in prev[1:6]])
                rows.append(cur)
                last = cur
        out[t["id"]] = {"text": kept[t["id"]], "points": rows}
    return out


_TXT_WHAT = ("id", "text", "read", "from", "to", "from_rel", "to_rel", "entry", "exit", "values", "color")
_TXT_WHERE = ("id", "text", "scene", "settled_from", "settled_to", "box", "world_box", "cap_height_px", "dispersion_px", "max_gap_px", "attachment", "confidence")


def _texts_md(texts, level: int = 2):
    """The texts in two tables: what they say and when; where they are. Nothing else is in their records."""
    if not texts:
        return []
    h = "#" * level
    extra = sorted({k for t in texts for k in t if k not in _TXT_WHAT + _TXT_WHERE and not _empty(t[k])})
    used = lambda keys: [k for k in keys if any(not _empty(t.get(k)) for t in texts)]
    out = [f"{h} Texts: what they say, and when", ""] + _table(texts, used(_TXT_WHAT + tuple(extra))) + [""]
    out += [f"{h} Texts: where they are", ""] + _table(texts, used(_TXT_WHERE)) + [""]
    return out


def _mechanics(c: _Ctx):
    """"mechanics" brick: the animated devices as the analyst put them in tables in `blueprint.json → mechanics`."""
    raw = c.bp.get("mechanics") if isinstance(c.bp.get("mechanics"), list) else []
    mecs = [m for m in raw if isinstance(m, dict) and (m.get("name") or m.get("id")) and not any(str(k).startswith("_") for k in m)]
    return {"note": "One device per section: its principle, its counts, its tables (one row per event or per element, the columns \"image\", \"from\", \"to\" are "
                    "frame numbers) and its paths frame by frame. The positions are in the space of the named scene (`bricks/layout/`). "
                    "Nothing is rounded or summarized: these are the values surveyed by the analysis. \"source\" says where a table comes from in the analysis (a section of its reproduction "
                    "blueprint, a measurement of its `blueprint.json`): these two documents are part of the package only if the export attached them, in a `docs/` folder.",
            "mechanics": mecs,
            "to_complete": [] if mecs else ["blueprint.json → mechanics: for each animated device, its principle, its counts and its tables (columns, rows), "
                                            "instead of a description in prose"]}


_MEC_KEYS = ("id", "name", "scene", "from", "to", "principle", "counts", "tables", "series", "source")


def _mechanics_md(ct):
    out = []
    if ct.get("to_complete"):
        out += ["", "**To complete in the analysis**:", ""] + [f"- {x}" for x in ct["to_complete"]]
    for m in ct.get("mechanics") or []:
        out += ["", f"## {m.get('name') or m.get('id')}", ""]
        meta = [x for x in (f"f{m['from']} → f{m['to']}" if m.get("from") is not None and m.get("to") is not None else None,
                            f"scene \"{m['scene']}\"" if m.get("scene") else None, f"source: {m['source']}" if m.get("source") else None) if x]
        if meta:
            out += [" · ".join(meta), ""]
        if m.get("principle"):
            out += [str(m["principle"]), ""]
        counts = m.get("counts")
        if isinstance(counts, dict) and counts:
            out += [f"- **{k}**: {_s(v)}" for k, v in counts.items()] + [""]
        elif counts:
            out += _md(counts, 2) + [""]
        for tb in m.get("tables") or []:
            cols = tb.get("columns") or []
            out += [f"### {tb.get('title') or 'Table'}", "", "| " + " | ".join(_cell(x) for x in cols) + " |", "|" + "---|" * len(cols)]
            out += ["| " + " | ".join(_cell(v) for v in row) + " |" for row in tb.get("rows") or [] if isinstance(row, list)]
            tail = [str(x) for x in (tb.get("note"), f"Space: {tb['space']}." if tb.get("space") else None, f"Source: {tb['source']}." if tb.get("source") else None) if x]
            rest = {k: v for k, v in tb.items() if k not in ("title", "columns", "rows", "note", "space", "source")}
            out += [""] + ([" ".join(tail), ""] if tail else []) + (_md(rest, 2) + [""] if rest else [])
        if m.get("series"):
            out += ["### Paths, frame by frame", ""]
            for sr in m["series"]:
                cols = sr.get("columns") or ["image", "x", "y"]
                pts = " → ".join(f"f{q[0]:g} (" + ", ".join(_s(v) for v in q[1:]) + ")" for q in sr.get("points") or [] if isinstance(q, list) and q)
                out.append(f"- **{sr.get('title') or 'path'}** ({', '.join(str(x) for x in cols)}" + (f"; space {sr['space']}" if sr.get("space") else "") + f"): {pts}"
                           + (f" — {sr['note']}" if sr.get("note") else ""))
            out += [""]
        rest = {k: v for k, v in m.items() if k not in _MEC_KEYS}
        if rest:
            out += _md(rest, 1) + [""]
    return out


def _pickup(c: _Ctx):
    """The pickup, told from the grid: the frames before the downbeat of bar 1, and the beats that fall in it."""
    if not c.pickup or len(c.bars) < 2:
        return ""
    first = c.bars[0][1]
    beat = c.card["editing"].get("rhythm", {}).get("beat_frames")
    hits = []
    if beat:
        k = 1
        while first - k * beat >= 0:
            hits.append(first - k * beat)
            k += 1
    return (f"; before bar 1, a pickup: the first {c.pickup} frames"
            + (f", where {len(hits)} beat{'s fall' if len(hits) > 1 else ' falls'} (at frame {', '.join(f'{h:.2f}' for h in sorted(hits))})" if hits else ""))


def _sync_points(c: _Ctx, points):
    """The sync points, as the measurement names them — except for two touch-ups: a text that the measurement cut gets its whole form back, and in a scene
    without a camera a measured "camera move" is called what it is, a global move of the elements."""
    texts = [t.get("text") for t in c.card["typography"].get("texts") or [] if t.get("text")]
    out = []
    for h in points or []:
        h = dict(h)
        lab = str(h.get("visual") or "")
        m = re.match(r"^text \"(.*?)\s*\"$", lab)
        if m:
            cut = m.group(1).strip()
            full = [t for t in texts if t != cut and t.startswith(cut)]
            if len(cut) >= 12 and len(set(full)) == 1:
                lab = f"text \"{full[0]}\""
        nat = c.nature(h["image"], h["image"]) if c.scenes_declared and h.get("image") is not None else None
        if nat and nat.startswith("elements") and "camera" in lab and not lab.endswith("(scene without camera)"):
            lab = re.sub(r"\s*\(camera [^)]*\)", "", lab)
            lab = lab.replace("camera start", "start of a global move").replace("camera speed peak", "speed peak of a global move")
            lab = lab.replace("landing at speed", "landing at speed of a global move") + " — elements (scene without camera)"
        h["visual"] = lab
        out.append(h)
    return out


def _blank(content):
    return all(_empty(v) for k, v in content.items() if k not in ("note", "to_complete", "convention", "font_files", "rule", "review", "cue_sheet"))


def _drawing(c: _Ctx):
    """The "drawing" brick: what is needed to draw in the style of the video. Empty as long as its tableaux are not surveyed and their rules not drawn.

    The files to copy (sheets, model tableaux) are kept in `c.drawing_src`; `write_modules` writes them according to the level.
    """
    root = c.wd.root
    rdir = root / "tableaux" / "rules"
    c.drawing_src = None
    if not (rdir / "rules.json").exists():
        return {"note": "Empty: no construction rule was drawn from the tableaux of this video.",
                "to_complete": ["construction rules: survey the tableaux of the video (`capy layers`), then run `capy rules`"]}
    g = load_json(rdir / "rules.json")
    med = lambda st: None if not st else st.get("median")
    mo = (g.get("shading") or {}).get("overall") or {}
    # the model tableaux: those the analyst named (notes/export.json → model_tableaux), otherwise one per family, the richest in roles and with a faithful drawing
    ip = root / "notes" / "tableaux" / "index.json"
    roles = {t["tableau"]: {e["role"] for e in t.get("elements") or []} for t in g.get("by_tableau") or []}
    cand = []
    for t in (load_json(ip).get("tableaux", []) if ip.exists() else []):
        if t.get("status") != "surveyed" or not t.get("card"):
            continue
        d = root / str(t["card"]).rsplit("/", 1)[0]
        if not ((d / "card.json").exists() and (d / "drawing.svg").exists() and (d / "CARD.md").exists()):
            continue
        fi = load_json(d / "card.json")
        dz = fi.get("drawing") or {}
        cand.append({"id": t["id"], "dir": d, "card": fi, "family": re.split(r"[(,/]", str(fi.get("family") or "no family").lower())[0].strip(),
                     "roles": len(roles.get(d.name, ())), "fid": dz.get("same_tint") or 0, "size_bytes": dz.get("size_bytes") or 0})
    want = [str(x).lower() for x in (c.notes.get("model_tableaux") or [])]
    if want:
        pick = [x for w_ in want for x in cand if x["id"].lower() == w_ or x["dir"].name.lower() == w_ or x["dir"].name.lower().startswith(w_ + "-")]
    else:
        fams, pick = {}, []
        for x in cand:
            fams.setdefault(x["family"], []).append(x)
        for _fam, xs in sorted(fams.items(), key=lambda kv: -len(kv[1])):
            ok = [x for x in xs if x["fid"] >= 0.95 and x["size_bytes"] <= 260_000] or xs
            pick.append(max(ok, key=lambda x: (x["roles"], x["fid"])))
            if len(pick) >= 4:
                break
    sheets = [(role, pl) for role, pl in (g.get("sheets") or {}).items() if all((rdir / fn).exists() for fn in pl.get("files") or [])]
    c.drawing_src = {"dir": rdir, "rules": g, "models": pick, "sheets": sheets}
    return {"note": "Three kinds of pieces: the rules (what repeats from one end of the video to the other), the sheets (elements of the same role side by side) and the model "
                    "tableaux (a whole frame, its card and its vector drawing; when it was measured, its motion notice, the sheet of its states and strips "
                    "of its moving pieces). Read the direction page before the others.",
            "direction": "DIRECTION.md", "rules": "RULES.md", "brief_to_fill": "prompt-tableau.md",
            "surveyed_tableaux": g.get("tableaux"), "surveyed_elements": g.get("elements"), "roles_guessed_from_name": g.get("guessed_roles"),
            "summary": {"shadow_shape_lightness": med((mo.get("shadow") or {}).get("lightness")), "light_shape_lightness": med((mo.get("light") or {}).get("lightness")),
                        "free_shape_share": ((g.get("shapes") or {}).get("silhouettes") or {}).get("free shape")},
            "detail_density": [{"role": r, "elements": d_["elements"], "shapes": med(d_["shapes"]), "tones": med(d_["tones"]), "height_px": med(d_["height"])}
                               for r, d_ in sorted((g.get("density") or {}).items(), key=lambda kv: -kv[1]["elements"])[:10]],
            "models": [{"tableau": x["id"], "name": x["card"].get("name"), "family": x["card"].get("family"),
                        "elements": sum(len(co["elements"]) for co in x["card"]["layers"]), "shapes": (x["card"].get("drawing") or {}).get("shapes"),
                        "same_tint_as_frame": x["fid"], "card": f"models/{x['dir'].name}.md", "drawing": f"models/{x['dir'].name}.svg",
                        "image": f"models/{x['dir'].name}.jpg"}
                       | ({"motion": f"models/{x['dir'].name}-motion.md"} if (x["dir"] / "MOTION.md").exists() else {}) for x in pick],
            "sheets": [{"role": role, "files": [f"sheets/{Path(fn).stem}.jpg" for fn in pl["files"][:1]], "elements_total": pl.get("total")} for role, pl in sheets]}


def _direction_md(c: _Ctx, g: dict) -> str:
    """The direction page: in what order to use the brick, and which prevails between the brief, the project and the reference."""
    side = sorted((((g.get("shading") or {}).get("overall") or {}).get("shadow") or {}).get("side", {}).items(), key=lambda kv: -kv[1]) if g else []
    lum = (f"the side where shadow shapes sit most often: {side[0][0]} ({100 * side[0][1]:.0f}% of cases)" if side and side[0][1] >= 0.25
           else "no side stands out in the measurements: the reference does not impose one")
    pers = ((g.get("density") or {}).get("character") or {}).get("shapes") if g else None
    return "\n".join([
        "# Direction: in what order to use it, and which prevails", "",
        f"This brick gives the drawing manner of: {c.source.get('title') or 'the reference video'}. Whoever draws a new tableau usually receives three "
        "directions at once: a brief (what must be shown), the elements of the project (its character, its colors, its texts) and this reference (how one draws). "
        "They contradict each other in places, and a draftsman left alone settles each contradiction their own way. This page settles them in advance.", "",
        "## Which prevails", "",
        "1. **The brief**, for what is shown: the subject, the list of elements, the exact texts, the requested framing.",
        "2. **The elements of the project**, for what belongs to it: the shape and tints of its character, its colors, its font if it has one. They are not brought closer to the reference.",
        "3. **The reference**, for everything else: the construction of a shape, a material, a shadow, a label; the detail density; the scale in the frame.", "",
        "Within the reference: a model tableau of the same family prevails over a rule; a rule for one kind of piece prevails over a rule for all kinds "
        "together; a measurement prevails over a sentence.", "",
        "## What is decided once for the whole project", "",
        "To fill before the first drawing, then to give as is to each person who draws. A line left empty will be settled differently by each of them.", "",
        "| Decision | What the reference says | Value chosen for the project |", "|---|---|---|",
        f"| Where the light comes from, the same for the whole tableau | {lum} | |",
        "| The tints of the project that take precedence over those of the reference | it says nothing | |",
        "| A color named twice (the blue of a flag and that of a garment; the white of a text and that of a fabric; the tint of a banner of the reference "
        "and that of the character): one tint or two, and which | it says nothing | |",
        "| The materials of objects the reference does not show (a stone, a wood, a metal): their base tint | to take from the recurring materials, section 1 of the rules | |",
        "| The place of each group in the frame, and what is reduced first when everything does not fit (the scale of the character, the size of the labels, the gap between two objects) "
        "| the template of the family, section 3 of the rules | |",
        "| The overlay pieces taken from a model (the edge of a banner, the shadow of a label): do they follow the light of the project, or stay as in the model. "
        "A thickness of the drawing (an edge, the lining of a patch) is not a cast shadow | it says nothing | |",
        "| The overlay pieces the project already has (its labels, its banners, its markers): are they set to the dimensions of the reference, or kept as they are. "
        "The dimensions that count are ratios: the height of the box for a given cap height, the margins, the radius, the tip, the shadow or its absence; "
        "the text keeps the size the project gives it | section 2 of the rules, the nearest piece of the same kind | |",
        "| An element of the project that comes back in several tableaux (a material, an object, a motif): a single way to draw it, written once, or one per tableau "
        "| it says nothing | |",
        "| What moves in the tableau: which pieces are separate (what rotates, what waves, what enters alone), where each joint goes, and what a piece "
        "uncovers when it moves | the motion notice of the model and its strips; section 7 of the rules | |",
        "| How an overlay piece enters (it grows, opens, slides, fades in), over how many frames, with or without overshoot | section 7 of the rules, "
        "the most frequent gesture of its role | |",
        "| What holds on screen and what follows the scene when it slides or the camera moves | the motion notice of the model | |",
        "| The character of the project: stick to its sheet, or add folds and shadow shapes to it according to the rules | "
        + (f"a character there has {pers['median']:g} shapes as a median" if pers else "see the detail density of the rules") + " | |",
        "| The case of the on-screen texts (a capital on each word, or only on the first) | to read on the \"label\" and \"banner\" sheets | |", "",
        "## The order of work", "",
        "1. Read the brief; list the elements to draw and give each its role (character, object, label, banner, pedestal, background…).",
        "2. Read the rules document in full, once.",
        "3. Open the sheet of each role you are going to draw: it is the one that shows the manner.",
        "4. Choose the model tableau of the nearest family, render its vector drawing and keep it in view; reuse its overlay pieces, adapting them. "
        "If its card says the drawing is not very faithful or made of color fields, trust the image for the shapes.",
        "5. For each element: the number of shapes and tones for its size, a base tint with its shadow shape and its light shape, free shapes rather than "
        "rectangles and discs.",
        "6. If the tableau must move: read the motion notice of the model and look at the sheet of its states. Draw separately, and in full, each piece that moves, "
        "including what another piece hides of it; a fabric or a flame is drawn flat, it is the editing that deforms it.",
        "7. Render your drawing and look at it next to the model and the sheets.", "",
        "## Before handing in", "",
        "- The light comes from the same side on all elements.",
        "- The same named color has only one tint in the whole tableau.",
        "- Each element has a number of shapes within the range of its role and its size; otherwise, say why.",
        "- No element of the project was redrawn \"in the manner of\" the reference.",
        "- Each text reads on its support, viewed at the size of the whole frame and not on an enlarged detail.",
        "- An overlay piece set to the dimensions of the reference keeps the text size of the project: it is its box that changes.",
        "- Each piece that must move is a separate group, drawn in full, with its attachment point or its pivot noted.", "",
        "## To report", "",
        "Everything you had to settle without this page saying so, and every rule that contradicted a model tableau: these are the lines to add here for the next drawing.", ""])


def _prompt_tableau_md(c: _Ctx) -> str:
    w_, h_ = (int(round(v)) for v in (c.size if getattr(c, "size", None) else (1920, 1080)))
    return "\n".join([
        "# Brief to fill: have a new tableau drawn in the style of the reference", "",
        "To give, once filled, to whoever draws, with this folder and the one with the elements of the project. What is between brackets is to be replaced; "
        "first fill the table of decisions of the direction page.", "", "---", "",
        f"You are drawing a still image of {w_} × {h_} pixels for [the project, in one sentence]. It must look like it comes from the same hand as a reference video. "
        "You do not have that video: you have its construction rules, sheets of examples and a few of its tableaux as vector drawings.", "",
        "## What you have", "",
        "- The direction page, to read first: the order of work, which prevails between this brief, the elements of the project and the reference, and the decisions taken for the whole project.",
        "- The rules document: the shading by material, the overlay dimensions, the templates by family of tableaux, the number of shapes and tones of an element according to its size.",
        "- The sheets folder: for each role, elements of the reference side by side, at their original pixels.",
        "- The models folder: for each model tableau, its image, its card and its vector drawing (each shape as a path, grouped by layer then by element, the palette at the top); "
        "when it was measured, its motion notice, the sheet of its states and strips of its moving pieces.",
        "- [The folder of the elements of the project: the construction sheet of the character, the colors, the texts.]", "",
        "## The tableau to draw", "",
        "[Its title.] [What it shows, element by element, with the exact texts in quotes.] [The nearest family of tableaux, taken from section 3 of the rules.]", "",
        "## What you do not do", "",
        "- You copy no scene from the models; you may reuse a path from a model when it is the same layout piece (a banner, a pedestal, a label) and adapt it.",
        "- You open nothing other than these folders. [Say here what must not be opened.]", "",
        "## What you produce", "",
        "1. The drawing, in SVG, with no embedded image: one group per layer and inside it one group per element, like the models. A text converted to paths is filled letter by letter "
        "with the \"nonzero\" rule: the even-odd rule of the models punches holes where the outlines of a letter overlap.",
        "2. Its render as an image, which you look at next to the model and the sheets before handing in.",
        "3. Your notes: for each element its role, the rules applied with their numbers, what you invented; then everything you settled without the direction page "
        "saying so, and the rules that contradicted a model.", ""])


def build_bricks(c: _Ctx):
    f, r = c.card, c.rhythm
    m, mv, st, ty, so = f["editing"], f["motion"], f["style"], f["typography"], f["sound"]
    ry = m.get("rhythm") or {}
    ev = []
    for e in c.events:
        bar, off = c.downbeat(e.get("image"))
        q = c.seq_at(e["image"]) if e.get("image") is not None else None
        ev.append(dict(e, bar=bar, downbeat_offset_frames=off, sequence=q and q["n"]))
    summary = ry.get("checked_events") or {}
    B = {
        "theme": {"in_one_sentence": f.get("in_one_sentence"), **(f.get("theme") or {}), "device": f.get("device"), "production": f.get("production")},
        "editing": {"note": "the sequences are the parts of the story; two neighboring sequences can overlap by a few frames around the transition that links them, "
                            "which belongs to both. What lives in the frame of each sequence is in `bricks/energy/`",
                    "type": m.get("type"), "cuts": m.get("cuts"), "fades": m.get("fades"), "mean_segment_duration_s": m.get("mean_segment_duration_s"),
                    "held_frame_share": m.get("held_frame_share"),
                    "sequences": [{k: q.get(k) for k in ("n", "from", "to", "duration_s", "share", "role", "description")} for q in c.seqs]},
        "transitions": {"note": "one row per passage, measured or surveyed by the analyst; `camera` lists the global moves that carry the transition, from the widest to the "
                                "narrowest (their \"nature\" says whether it is the camera or the elements). A fade is dated on its ramp: from the first frame whose light has dropped "
                                "to the last one before the solid frame; \"solid from / solid to\" give the frames that are entirely black or white",
                        "transitions": _transitions(c)},
        "camera": {**(mv.get("camera") or {}),
                   "convention": "zoom: scale ratio over the duration of the move (more than 1: zoom in); dx, dy: displacement of the content on screen, in pixels "
                                 "(positive dx: the content goes right, so the camera goes left; positive dy: the content goes down, so the camera goes up)"
                                 + ("; nature \"elements\": the scene has no camera, the measurement took the movement of the elements for a global move; "
                                    "two scenes can overlap for the length of a cross-fade" if c.scenes_declared else ""),
                   "coverage": L.coverage(c.scenes, c.wd.n_frames, c.size) if c.scenes else [],
                   "measured_types": mv.get("measured_types"), "moves": c.moves,
                   "trajectories": "trajectories.json" if any(L.is_world(sc) for sc in c.scenes) else None},
        "layout": _layout(c),
        "mechanics": _mechanics(c),
        "animation": {"gestures": mv.get("vocabulary"), "effects": mv.get("effects")},
        "style": {"note": "palette: the color groups of the whole frame, with their share; accents: the saturated tints, with the share of the frame they cover on average "
                          "over the video (a flash frame can go well beyond it) — these two shares do not measure the same thing. These colors are group averages; "
                          "the tokens, when there are any, are the values surveyed by the analyst on the flats: to remake a flat, the token is authoritative",
                  **{k: st.get(k) for k in ("look", "background", "median_luma", "palette", "accents", "grain", "vignetting", "rules", "tokens")}},
        "drawing": _drawing(c),
        "typography": {"note": "fonts: the font of each use (display, interface…), recognized by comparison. styles: one style per text size and color encountered; "
                               "its role is deduced from its size (a \"title\" is a large text), it does not say which font it uses. These sizes are those seen on screen: "
                               "in a scene with a camera they change with the zoom, and the same text can appear there twice. The cap height of each text in its space "
                               "is in `bricks/texts/`",
                       "fonts": ty.get("fonts"),
                       "font_files": "not included: to download from their official source" if ty.get("fonts") else None, "styles": ty.get("styles")},
        "texts": {"note": "Two tables. The first says what each text shows and when: \"entry\", \"exit\" are the gesture recognized by tracking and its frames; \"read\" is "
                          "what automatic reading had given, when the analyst corrected it; \"values\" gives the successive contents of a text that changes. The second says where it is. "
                          "\"settled from / settled to\": the frames between which its box stays in place (after its entry, before its exit, outside the frames where it is still pushed). "
                          "In a scene without a camera, \"box\" is its ink box on screen, median over that range. In a scene with a camera, its on-screen box changes at every frame: "
                          "it is its \"world box\" that is given (the world of its scene: the screen at its reference frame), with its \"dispersion\", median distance of the text to "
                          f"that box in world pixels — under {L.FIXED:g}, and if three quarters of the frames stay under {3 * L.FIXED:g}, it is considered fixed to the world. "
                          "\"cap height (px)\" is the cap height in the same space as the box: it is what the font size is set from. "
                          + ("`paths.json` gives its on-screen box frame by frame, measured; the opacity there is relative to the settled state (1: as settled; more than 1: brighter, "
                             "a flash). " if _text_paths(c) else "")
                          + "The spaces of the scenes and the on-screen boxes at the keyframes are in `bricks/layout/`.",
                  "texts": ty.get("texts")},
        "music": {"note": "sound-cue-sheet.json transcribes measured attacks (every low attack is noted \"kick\" there): it is a grid to replay, "
                          "not musical writing. It does not take up all the events measured as sound effects (a cut-off becomes an automation dip there) and names them "
                          "in its own way: the list of sound events that is authoritative is the one in `bricks/sfx/`. music-resynthesis.m4a is this cue sheet replayed by a "
                          "simple synthesizer: a witness of the tempo, the structure and the sync, not the original music nor music to deliver",
                  "content": so.get("content"), "voice": so.get("voice"), "spoken_text": so.get("spoken_text"), "bpm": so.get("bpm"), "meter": so.get("meter"), "key": so.get("key"),
                  "progression": so.get("progression"), "level_lufs": so.get("level_lufs"), "tags": so.get("tags"), "direction": so.get("music"),
                  "sections": so.get("sections")},
        "sfx": {"note": "downbeat_offset_frames: frames between the event and the nearest downbeat (negative = before); level_db: level of the event, "
                        "in decibels below full level (0 = maximum). The section levels of the music brick are in LUFS, mean perceived loudness: they are not the same units",
                "events": ev},
        "rhythm": {"bpm": ry.get("bpm"), "bar_frames": ry.get("bar_frames"), "beat_frames": ry.get("beat_frames"),
                   "note": "downbeats: \"image\" is the exact position of the downbeat (decimal: the music does not land exactly on a frame); "
                           "\"nearest_frame\" is the whole frame where to place an event" + _pickup(c),
                   "downbeats": [{"bar": n, "image": round(s_, 2), "nearest_frame": min(c.wd.n_frames - 1, int(round(s_)))} for n, s_ in c.bars],
                   "events_per_second": ry.get("events_per_second"),
                   "checked_events_summary": ({"count": summary.get("n"), "on_downbeat": summary.get("on_downbeat"), "on_beat": summary.get("on_beat"),
                                               "expected_on_downbeat_by_chance": round((summary.get("downbeat_chance") or 0) * (summary.get("n") or 0), 1)} if summary.get("n") else None),
                   "checked_events": [{"image": e.get("frame"), "what": e.get("label"), "bar": e.get("bar"), "downbeat_offset_frames": e.get("downbeat_offset_frames")}
                                      for e in r.get("checked_events") or []],
                   "sync_points": _sync_points(c, ry.get("sync_points")), "sync_rules": m.get("sync_rules")},
        "energy": {"reading": (f.get("energy") or {}).get("reading"),
                   "what_lives_in_frame": [{"sequence": q["n"], "role": q.get("role"), "inner_life": q.get("inner_life")} for q in c.seqs if q.get("inner_life")],
                   "rule": "an embedded media is a shot that plays, never a still image; a repeated element lives its own life, offset from its neighbors",
                   "by_sequence": (f.get("energy") or {}).get("sequences"),
                   "key_moments": [dict(x, bar=c.downbeat(x["image"])[0], downbeat_offset_frames=c.downbeat(x["image"])[1])
                                   for x in ((f.get("energy") or {}).get("cue_sheet") or {}).get("key_moments") or []],
                   "calm_ranges": ((f.get("energy") or {}).get("cue_sheet") or {}).get("calm_ranges"),
                   "cue_sheet": "energy-cue-sheet.json (second by second, sound attacks) and CUE_SHEET.md",
                   "review": "the numeric measurement is not done during production: each key moment is an event to place, not a number to reach. "
                             "At the end, whoever reviews runs `capy review <analysis> your_video.mp4`"},
        "recipe": {"why_it_works": f.get("why_it_works"), **(f.get("transposition") or {}), "priorities": f.get("priorities")},
    }
    return B


_BARS = "▁▂▃▄▅▆▇█"


def _share(x):
    p = x.get("share_of_frame")
    return "—" if p is None else f"{p:g}%"


def cue_sheet_md(c: _Ctx):
    """The energy cue sheet, readable: what the reference does, when — without saying anything of what it shows."""
    en = c.card.get("energy") or {}
    pt = en.get("cue_sheet") or {}
    L = ["# Energy cue sheet", "", f"Reference: {c.source.get('title') or 'video'} ({c.source.get('duration_s')} s, {c.source.get('fps')} fps, {c.source.get('images')} frames).", "",
         "What gives the impression of rhythm does not depend on the subject: it is **key moments** (the picture changes all at once: entry, flash, cut, camera hit), "
         "what **lives in the frame** between two key moments, and an equally dense sound. This cue sheet says where they are. It can be replayed with other pictures.", "",
         "Each key moment is an **event to place**, not a number to reach: put something there that really happens in your story. "
         "Add nothing whose only reason would be to fill a slot.", "", "## Visual key moments", "",
         "| Frame | Second | Sequence | Strength | Share of the screen that changes | Nearest downbeat | At the same instant in the reference |", "|---|---|---|---|---|---|---|"]
    trans = _transitions(c)
    for x in pt.get("key_moments") or []:
        f_ = x["image"]
        bar, off = c.downbeat(f_)
        what = [f"transition #{t['n']} ({t['type']})" for t in trans if t.get("from") is not None and t["from"] - 1 <= f_ <= (t.get("to") or t["from"]) + 1]
        what += [f"sound: {e.get('type')}" for e in c.events if e.get("image") is not None and abs(e["image"] - f_) <= 2 and e.get("type")]
        strength = "very strong" if x["strength"] >= 6 else "strong" if x["strength"] >= 3.5 else "clear"
        L.append(f"| f{f_} | {f_ / c.fps:.2f} | {x.get('sequence') or '—'} | {strength} (× {x['strength']:g}) | {_share(x)} | "
                 + ("—" if bar is None else f"bar {bar}, {'right on it' if abs(off) < 0.75 else f'{abs(off):g} frames ' + ('before' if off < 0 else 'after')}") + f" | {'; '.join(what[:3]) or '—'} |")
    L += ["", "Strength: the magnitude of the change of picture, relative to the median of the video. Share of the screen that changes: the area touched at this frame. "
          "**A key moment shows from afar**: it changes a sixth to a third of the screen at once (a title that snaps in, a panel that lands, a cut, a camera hit). "
          "A character being typed, a counter that changes or a line being added is not one, even placed at the right frame.", "", "## By sequence", "",
          "| Sequence | Frames | Key moments | Share of the frame moving apart from the camera | Held frames | Sound attacks per second |", "|---|---|---|---|---|---|"]
    for q in en.get("sequences") or []:
        L.append(f"| {q.get('name')} | f{q.get('from')} → f{q.get('to')} | {len(q.get('key_moments') or [])}: {', '.join('f%d' % i for i in q.get('key_moments') or []) or '—'} | "
                 f"{q.get('live_area')}% | {q.get('held_frame')}% | {q.get('attacks_per_s')} |")
    L += ["", "\"Share of the frame moving apart from the camera\": at each instant, the share of the screen that changes once the camera move is removed. "
          "A few percent continuously is a frame where something is always happening; zero is a still image being carried around.", "", "## Second by second", "",
          "| Second | Frames | Life in the frame | Key moments | Sound attacks | of which strong |", "|---|---|---|---|---|---|"]
    for s_ in pt.get("per_second") or []:
        r = s_.get("ratio_to_mean")
        bar_ = "—" if r is None else _BARS[max(0, min(7, int(round(r * 3.5))))] + f" {s_['life_in_frame']}"
        L.append(f"| {s_['second']} | f{s_['from']} → f{s_['to']} | {bar_} | {', '.join('f%d' % i for i in s_['key_moments']) or '—'} | {s_['sound_attacks']} | "
                 f"{', '.join('f%d' % i for i in s_['strong_attacks']) or '—'} |")
    L += ["", "Life in the frame: relative to the mean of the video (calm: less than 70%; strong: more than 130%). The profile counts as much as the mean: "
          "a video that moves equally everywhere has no calm moments to make the key moments stand out.", ""]
    calm = pt.get("calm_ranges") or []
    L += ["## Calm ranges", "", (", ".join(f"f{x['from']} → f{x['to']}" for x in calm) if calm else "No range of three or more still frames: the reference never stops."), "",
          "## Review", "", "The numeric measurement of the energy is not done during production. At the end, whoever reviews compares the video with the reference "
          "(`capy review <analysis> your_video.mp4`): by sequence, second by second, key moments found, and a kit to watch the two videos side by side. "
          "Motion and sound are judged there, in playback."]
    return "\n".join(L) + "\n"


LONG_SECTIONS, LONG_KEYS, LONG_KEYS_SEQ = 24, 40, 12  # beyond that, the scenario to fill summarizes instead of listing


def _keys_of(q, e, pt):
    """The key moments of a sequence to carry into the scenario: all of them if they fit on one line, otherwise the strongest."""
    frames = e.get("key_moments") or []
    if len(frames) <= LONG_KEYS_SEQ:
        return ", ".join("f%d" % i for i in frames) or "—"
    strength = {x["image"]: x.get("strength", 0) for x in pt.get("key_moments") or []}
    top = sorted(sorted(frames, key=lambda i: -strength.get(i, 0))[:LONG_KEYS_SEQ])
    return ", ".join("f%d" % i for i in top) + f" (the {LONG_KEYS_SEQ} strongest out of {len(frames)})"


def scenario_template(c: _Ctx):
    """The scenario of a transposition, to fill: the grid, the key moments and the transitions of the reference, without its subject."""
    f = c.card
    s, m, so, tr = c.source, f["editing"], f["sound"], f.get("transposition") or {}
    en = f.get("energy") or {}
    pt = en.get("cue_sheet") or {}
    trans = _transitions(c)
    L = ["# Scenario — template to fill for another subject", "",
         f"Video of {s.get('duration_s')} s, {s.get('width')} × {s.get('height')}, {s.get('fps')} fps, {s.get('images')} frames. "
         "For another duration, scale the frame numbers proportionally, then realign them on the grid of the music.", "",
         "This template keeps from the reference what does not depend on the subject: the grid of the sound, the place of the key moments, the density of each sequence, the transition types. "
         "Everything between `{{…}}` is written from the product. Once filled, it is the only staging document given to whoever produces, along with the bricks.", "",
         "## Before writing", "",
         "1. **Take the inventory of the product's resources**: `capy kit <project folder> -o product/`. Ask for the project folder and the brand folder, not just the public website: "
         "animations, sample photos, fonts and demo figures are often there, and not on the website. Read `product/INVENTORY.md` in full, including \"where it is used\": "
         "that is where the role of each resource can be read.",
         "2. **Write what the product really does**, step by step, from the product itself (its pages, its code, its screens). Nothing invented: texts, figures and examples come from the product.",
         "3. **Give each resource the place where its role makes sense.** A brand animation placed as decoration shows; the same one, at the step it illustrates, tells.", "",
         "## The subject", "", "{{What the product does, in two sentences. Its promise, in its own words.}}", "", "## The thread", ""]
    if f.get("device"):
        L += [f"In the reference (to understand the principle, not to copy it): {f['device']}", ""]
    L += ["Here: {{the single object that travels from start to end, and its successive states}}.", "", "## Run-through, synced to the grid of the music", ""]
    if c.bars:
        step = (c.bars[-1][1] - c.bars[0][1]) / (len(c.bars) - 1) if len(c.bars) > 1 else None
        L += ["Downbeats, at the nearest whole frame: " + ", ".join(str(int(round(b))) for _, b in c.bars)
              + f" (exact positions: {c.bars[0][1]:.2f}" + (f", then one bar every {step:.2f} frames" if step else "") + ")."
              + (f" Tempo {so.get('bpm')} BPM." if so.get("bpm") else ""), ""]
    secs = [x for x in so.get("sections") or [] if x.get("from") is not None]
    if len(secs) > LONG_SECTIONS:  # long video: hundreds of sections do not make a readable line
        L += [f"Structure of the sound: {len(secs)} measured sections, too many to fit here; they are in `bricks/music/`.", ""]
    elif secs:
        L += ["Structure of the sound (level of each section): " + "; ".join(
            f"f{x['from']} → f{x['to']}" + (f" {x.get('name') or x.get('label')}" if x.get("name") or x.get("label") else "") + (f" at {x['level_lufs']:g} LUFS" if x.get("level_lufs") is not None else "")
            for x in secs) + ". A louder section is a lift, a quieter one a dip: put your scene changes on them.", ""]
    L += [f"- {x}" for x in m.get("sync_rules") or []]
    L += ["", "| # | Frames | Share | Role in the reference | Key moments to carry | Density | Real step of the product | What is seen | Product resources | Exit transition |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    cdf = {k: x.get("content") for k, x in enumerate(tr.get("storyline") or [], 1) if x.get("content")}
    for k, q in enumerate(c.seqs):
        e = next((x for x in en.get("sequences") or [] if x.get("from") == q["from"] and x.get("to") == q["to"]), {})
        nxt = c.seqs[k + 1]["from"] if k + 1 < len(c.seqs) else q["to"]
        # sequences often overlap by a few frames around a transition: look around the junction
        out_t = sorted((t for t in trans if t.get("image") is not None and min(q["to"], nxt) - 10 <= t["image"] <= max(q["to"], nxt) + 10), key=lambda t: abs(t["image"] - q["to"]))
        exit_ = "—" if not out_t else "; ".join(f"f{t['from']} → f{t['to']}: {t.get('name') or t['type']} (`bricks/transitions/`, #{t['n']})" for t in out_t[:1])
        dens = (f"{e.get('live_area')}% of the frame moving, {e.get('attacks_per_s')} sound attacks/s" if e else "—")
        role = q.get("role") or "sequence"
        L.append(f"| {q['n']} | f{q['from']} → f{q['to']} | {int(100 * (q.get('share') or 0))}% | {role}" + (f" — {cdf[q['n']]}" if cdf.get(q["n"]) and cdf[q["n"]] != role else "")
                 + f" | {_keys_of(q, e, pt)} | {dens} | {{{{…}}}} | {{{{…}}}} | {{{{…}}}} | {exit_} |")
    L += ["", "## Each key moment carries an event", "",
          "The reference has a key moment at each of these frames. Write next to it what happens in your story at that instant (an entry, a click, a verdict, a cut). "
          "A key moment without an event is moved or removed, and you note it; it is not filled with an effect.", "",
          "Look at the \"screen that changes\" column: it is the size your event must have. A quarter of the screen is a whole panel popping up or the camera moving, "
          "not a word being added.", "",
          "| Frame | Sequence | Strength | Screen that changes | Nearest downbeat | In the reference | Here |", "|---|---|---|---|---|---|---|"]
    keys = pt.get("key_moments") or []
    if len(keys) > LONG_KEYS:  # long video: the scenario keeps the strongest, the cue sheet has them all
        head = L[-2:]
        del L[-2:]
        L += [f"The reference has {len(keys)} key moments: only the {LONG_KEYS} strongest are here, in order; the full list is in `bricks/energy/CUE_SHEET.md`.", ""] + head
        keys = sorted(sorted(keys, key=lambda x: -x.get("strength", 0))[:LONG_KEYS], key=lambda x: x["image"])
    for x in keys:
        f_ = x["image"]
        bar, off = c.downbeat(f_)
        what = [f"transition #{t['n']}" for t in trans if t.get("from") is not None and t["from"] - 1 <= f_ <= (t.get("to") or t["from"]) + 1]
        what += [f"sound: {e_.get('type')}" for e_ in c.events if e_.get("image") is not None and abs(e_["image"] - f_) <= 2 and e_.get("type")]
        L.append(f"| f{f_} | {x.get('sequence') or '—'} | × {x['strength']:g} | {_share(x)} | " + ("—" if bar is None else f"bar {bar} ({off:+g})") + f" | {'; '.join(what[:2]) or 'event in the frame'} | {{{{…}}}} |")
    L += ["", "## Rules", "",
          "- **Nothing invented about the product.** If a grid or a list needs more examples than the product provides, say so in the scenario and decide: fewer elements, or variants flagged as such.",
          "- **The identity is the product's** (colors, fonts, logo, characters, illustrations), not the reference's. `bricks/style/` reads as a lesson in restraint "
          "(how many colors, what share of the frame for the accent, how many fonts), whose values are replaced by those of the product.",
          "- **The objects and the interface are the product's.** Take no object from the reference (its buttons, its cards, its emblems): take what they do in the story.","- **Everything lives.** An embedded media is a shot that plays, never a still image; a repeated element lives its own life, offset from its neighbors.",
          "- **The camera takes up types of move, their durations and their curves** (`bricks/camera/`, `bricks/transitions/`), not the trajectories: the layout has changed.",
          "- **Calm moments between the key moments.** A video that moves equally everywhere no longer has key moments (`bricks/energy/CUE_SHEET.md`, \"second by second\")."]
    L += [f"- Not to be taken as is: {x}" for x in tr.get("does_not_transpose") or []]
    if f.get("why_it_works"):
        L += ["", "## What the reference gets right — to translate into your subject, not to copy", ""] + [f"- {x}" for x in f["why_it_works"]]
    L += ["", "## Review", "",
          "Whoever produces does not measure the energy of their video and does not tune it on any counter. At delivery, whoever reviews:", "",
          "1. runs `capy review <analysis> the_video.mp4`: the measurement against the reference (by sequence, second by second, key moments found) and the review kit;",
          "2. checks the scenario on sheets pulled from the file, at the frames of the scenario (`capy stills the_video.mp4 --frames …`): texts, events, resources in their place;",
          "3. opens `index.html` of the kit for the person who commissioned the video. They judge motion and sound **in playback**, and their remarks, dated to the frame, "
          "go back to whoever produces. No still image shows a rhythm."]
    return "\n".join(L) + "\n"


def _css(st):
    css = [":root {", "  /* measured: group averages over the whole video */", f"  --background: {st.get('background')};"]
    css += [f"  --accent-{k + 1}: {x['hex']};" for k, x in enumerate(st.get("accents") or [])]
    css += [f"  --palette-{k + 1}: {x['hex']};" for k, x in enumerate(st.get("palette") or [])]
    tok = st.get("tokens") or {}
    named = [f"  --{n.replace('_', '-')}: {v};" for n, v in (tok.get("colors") or {}).items() if isinstance(v, str)]
    for grp in [k for k in tok if k.startswith("radii")]:
        named += [f"  --radius-{n.replace('_', '-')}: {v}px;" for n, v in tok[grp].items() if isinstance(v, (int, float))]
    if named:
        css += ["  /* surveyed by the analyst on the flats: authoritative */"] + named
    return "\n".join(css + ["}"]) + "\n"


def _aac(src: Path, dst: Path, start=None, dur=None):
    args = (["-ss", f"{start:.4f}", "-t", f"{dur:.4f}"] if start is not None else []) + ["-i", str(src), "-c:a", "aac", "-b:a", "112k", str(dst)]
    try:
        ffmpeg(*args)
        return dst.exists()
    except SystemExit:
        return False


def catalogue(wd, card, notes):
    c = _Ctx(wd, card, notes)
    B = build_bricks(c)
    lines = ["bricks:"]
    for name, (title, used_for, _, dep) in BRICKS.items():
        lines.append(f"  {name:<12} {title} — {used_for}" + ("  [empty: nothing measured or written]" if _blank(B[name]) else ""))
    lines.append("sequences:")
    lines += [f"  {q['n']:>2}  f{q['from']} → f{q['to']}  {q.get('role') or ''}" for q in c.seqs]
    lines.append("shortcuts for --only: sound (music + sfx), motion (camera + animation), content (theme + texts), "
                 "reproduction (layout + mechanics + camera + texts), all")
    return "\n".join(lines)


def write_modules(wd: Workdir, card: dict, notes: dict, out: Path, level: str = "standard", only=None, sequences=None):
    """Writes bricks/ and sequences/ into `out`. `only`: brick names (None = all, [] = none); `sequences`: numbers (None = all, [] = none).

    Each file exists only once in the package, in the module it serves.
    """
    from .cmd_export import prompt_music, prompt_video_ai

    c = _Ctx(wd, card, notes)
    B = build_bricks(c)
    names = list(BRICKS) if only is None else [n for n in BRICKS if n in only]
    seqs = c.seqs if sequences is None else [q for q in c.seqs if q["n"] in sequences]
    media = level != "mini"
    resynth = wd.root / "audio" / "resynth.wav"
    # a single video read pass for all the frames of the modules
    want = set()
    trans = B["transitions"]["transitions"] if "transitions" in names else []
    if media:
        for t in trans:
            if t.get("image") is not None and "fade" not in t["type"] and "solid" not in t["type"]:
                want |= {max(0, t["image"] - 3), t["image"], min(wd.n_frames - 1, t["image"] + 3)}
        for q in seqs:
            want |= set(_seq_frames(c, q["from"], q["to"]))
    got = wd.video().get_many(sorted(want), width=640) if want else {}
    index = {"format": FORMAT_INDEX, "source": c.source, "conventions": c.conventions,
             "usage": "each folder is self-contained: copy `bricks/<name>/` or `sequences/<NN-name>/` alone, it contains its description, its data and its files",
             "authority": "a piece of data has a home, its brick (the JSON, which the Markdown file of the same folder renders readable in full); the module of a sequence takes from it "
                          "what falls within its range, and the card summarizes it: in case of a gap, the brick",
             "external_tools": EXTERNAL_TOOLS, "cited_sources": CITED_SOURCES,
             "outside_package": [] if level == "full" else ["BLUEPRINT.md", "blueprint.json", "docs/"], "bricks": [], "sequences": []}
    if only is not None or sequences is not None:
        # a partial package sometimes refers to a module it does not contain: it says so
        index["missing"] = {"bricks": [n for n in BRICKS if n not in names], "sequences": [q["n"] for q in c.seqs if q not in seqs]}

    for name in names:
        title, used_for, reuse, dep = BRICKS[name]
        d = out / "bricks" / name
        d.mkdir(parents=True, exist_ok=True)
        files = []
        if name == "camera" and B[name].get("trajectories"):
            save_json(d / "trajectories.json", {
                "note": "one row per key: [image, zoom, tx, ty, source]; screen = zoom × world + (tx, ty); between two keys, interpolate the zoom on a logarithmic scale "
                        "and the world point aimed at the center of the screen in a straight line; a scene absent from here is in screen space (no camera). The keys of a scene are "
                        "those of its range, plus the nearest one on each side to interpolate up to its bounds"
                        + (". An \"unreliable\" key is kept as measured: the \"camera\" sentence of its scene says what to take instead"
                           if any(k["source"].startswith("unreliable") for sc in c.scenes for k in sc["camera_keys"]) else ""),
                "scenes": {sc["id"]: {"space": L.space_of(sc), "from": sc["from"], "to": sc["to"], **({"camera": sc["camera"]} if sc.get("camera") else {}),
                                      "camera_keys": [[k["image"], round(k["zoom"], 5), round(k["tx"], 1), round(k["ty"], 1), k["source"]] for k in sc["camera_keys"]]}
                           for sc in c.scenes if L.is_world(sc)}}, nd=5)
            files.append("trajectories.json")
        if name == "layout" and media:
            rows = B[name].get("at_keyframes") or []
            frames = sorted({r_["image"] for r_ in rows})
            pics = wd.video().get_many(frames, width=PLAN_W) if frames else {}
            for r_ in rows:
                if r_["image"] not in pics:
                    continue
                twice = sum(1 for x in rows if x["image"] == r_["image"]) > 1
                fn = f"plan_f{r_['image']:04d}" + (f"_{_slug(r_['scene'], 24)}" if twice else "") + ".jpg"
                save_image(d / fn, _plan(pics[r_["image"]], r_, c.size), quality=88)
                r_["plan"] = fn
                files.append(fn)
        if name == "texts":
            paths = _text_paths(c)
            if paths:
                save_json(d / "paths.json", {"note": "the ink box of each text, frame by frame, measured on screen by tracking (not computed): this is where an entry, "
                                                     "an overshoot, a push can be read. A range where the box does not move, within 1 pixel, is reduced to its first and last frame.",
                                             "columns": ["image", "x", "y", "width", "height", "opacity"], "texts": paths}, nd=2)
                files.append("paths.json")
        if name == "style":
            (d / "tokens.css").write_text(_css(card["style"]), encoding="utf-8")
            files.append("tokens.css")
            if media and (wd.root / "viz" / "palette.png").exists():
                shutil.copy(wd.root / "viz" / "palette.png", d / "palette.png")
                files.append("palette.png")
        if name == "music":
            cues_path = wd.root / "audio_cues.json"
            if cues_path.exists():
                cues = load_json(cues_path)
                fps_ = float(cues.get("fps") or c.fps)
                # the audio analysis notes the frame shown at the instant of the downbeat; the package gives the nearest whole frame everywhere
                for b_ in (cues.get("grid") or {}).get("bars") or []:
                    if b_.get("t") is not None:
                        b_["frame"] = int(round(float(b_["t"]) * fps_))
                if isinstance(cues.get("grid"), dict) and cues["grid"].get("bars"):
                    cues["grid"]["note"] = (str(cues["grid"].get("note") or "") + " \"frame\": the whole frame nearest to the downbeat, as in the rhythm brick.").strip()
                if isinstance(cues.get("source"), dict):  # the path of the analysis file it comes from means nothing in the package
                    cues["source"].pop("analysis", None)
                if cues.get("note"):  # the original note refers to files of the analysis and of the toolkit
                    cues["note"] = ("Resynthesis cue sheet (grid, drums, bass, automation, sound effects), transcribed from the sound measurements. Times in seconds, \"frame\" = video frame. "
                                    "The fields listed in an \"assumed\" are default values, not measurements.")
                (d / "sound-cue-sheet.json").write_text(json.dumps(cues, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                files.append("sound-cue-sheet.json")
            (d / "prompt.md").write_text(prompt_music(card, notes, cue_sheet=cues_path.exists()), encoding="utf-8")
            files.insert(0, "prompt.md")
            if media and resynth.exists() and _aac(resynth, d / "music-resynthesis.m4a"):
                files.append("music-resynthesis.m4a")
        if name == "energy" and (card.get("energy") or {}).get("cue_sheet"):
            save_json(d / "energy-cue-sheet.json", dict(card["energy"]["cue_sheet"], source=c.source))
            (d / "CUE_SHEET.md").write_text(cue_sheet_md(c), encoding="utf-8")
            files += ["energy-cue-sheet.json", "CUE_SHEET.md"]
        if name == "recipe":
            (d / "scenario-template.md").write_text(scenario_template(c), encoding="utf-8")
            files.append("scenario-template.md")
        if name == "drawing" and getattr(c, "drawing_src", None):
            import cv2

            from .cmd_rules import _rules_md

            src, g = c.drawing_src, dict(c.drawing_src["rules"])
            (d / "DIRECTION.md").write_text(_direction_md(c, g), encoding="utf-8")
            (d / "prompt-tableau.md").write_text(_prompt_tableau_md(c), encoding="utf-8")
            files += ["DIRECTION.md", "prompt-tableau.md"]
            # the sheets: the first of each role (all of them at the full level), as JPEG for the size; none at the mini level
            kept = {}
            for role, pl in (src["sheets"] if media else []):
                for fn in (pl["files"] if level == "full" else pl["files"][:1]):
                    im = cv2.imread(str(src["dir"] / fn))
                    if im is None:
                        continue
                    (d / "sheets").mkdir(exist_ok=True)
                    out_fn = f"sheets/{Path(fn).stem}.jpg"
                    save_image(d / out_fn, im, quality=86)
                    kept.setdefault(role, []).append(out_fn)
                    files.append(out_fn)
            B[name]["sheets"] = [{"role": role, "files": fns, "elements_total": dict(src["sheets"])[role].get("total")} for role, fns in kept.items()]
            # the model tableaux: the image, the card and the drawing, under the name of the tableau (a single file of each name in the package)
            mods_ = []
            for x, row in zip(src["models"] if media else [], B[name]["models"]):
                (d / "models").mkdir(exist_ok=True)
                nm = x["dir"].name
                shutil.copy(x["dir"] / "drawing.svg", d / "models" / f"{nm}.svg")
                files.append(f"models/{nm}.svg")
                if (x["dir"] / "image.jpg").exists():
                    shutil.copy(x["dir"] / "image.jpg", d / "models" / f"{nm}.jpg")
                    files.append(f"models/{nm}.jpg")
                else:
                    row = {k: v for k, v in row.items() if k != "image"}
                txt = "\n".join(ln for ln in (x["dir"] / "CARD.md").read_text(encoding="utf-8").split("\n") if not ln.startswith("Files: "))
                txt = re.sub(r"\s*\(`drawing_render\.png`\)", "", txt.replace("`drawing.svg`", f"`{nm}.svg`"))
                # what moves in this model: its notice, the sheet of its states, and strips of its pieces (all of them at the full level, four otherwise)
                mvj = x["dir"] / "motion.json"
                if (x["dir"] / "MOTION.md").exists() and mvj.exists():
                    mv_ = load_json(mvj)
                    note = (x["dir"] / "MOTION.md").read_text(encoding="utf-8")
                    els_ = [e_ for e_ in mv_.get("elements", []) if e_.get("sheet") and (x["dir"] / e_["sheet"]).exists()]
                    els_.sort(key=lambda e_: (not (e_.get("life") or {}).get("pieces"), -((e_.get("box") or [0, 0, 0, 0])[2] * (e_.get("box") or [0, 0, 0, 0])[3])))
                    # outside the full level, four strips: first one overlay entry per gesture (a label that grows, a banner that opens), then the largest moving pieces
                    seen_g, first = set(), []
                    for e_ in els_:
                        g_ = (e_.get("entry") or {}).get("gesture")
                        if "overlay" in (e_.get("layer") or "").lower() and g_ and g_ not in seen_g:
                            seen_g.add(g_)
                            first.append(e_)
                    keep_ = els_ if level == "full" else (first[:2] + [e_ for e_ in els_ if e_ not in first[:2]])[:4]
                    names_ = {}
                    for e_ in keep_:
                        im = cv2.imread(str(x["dir"] / e_["sheet"]))
                        if im is None:
                            continue
                        fn = f"models/{nm}-strip-{Path(e_['sheet']).stem}.jpg"
                        save_image(d / fn, im, quality=80)
                        names_[e_["sheet"]] = Path(fn).name
                        files.append(fn)
                    im = cv2.imread(str(x["dir"] / "motion.jpg")) if (x["dir"] / "motion.jpg").exists() else None
                    if im is not None:
                        if level != "full" and im.shape[1] > 1800:
                            z = 1800 / im.shape[1]
                            im = cv2.resize(im, (1800, int(round(im.shape[0] * z))), interpolation=cv2.INTER_AREA)
                        save_image(d / "models" / f"{nm}-motion.jpg", im, quality=80)
                        files.append(f"models/{nm}-motion.jpg")

                    def strips(mt):
                        # "`pieces/` (one strip per element that …)": the strips that travel with the model, under their new name
                        placed = "place" in mt.group(0)
                        return (f"`{nm}-strip-….jpg` (a strip for a few elements that enter or move, brought back to their place)" if placed
                                else f"`{nm}-strip-….jpg` (a strip for a few elements that enter or move)")

                    def rename(t):
                        for old_, new_ in names_.items():
                            t = t.replace(f"`{old_}`", f"`{new_}`")
                        t = re.sub(r"`pieces/[^`]+\.jpg`", "not included", t)
                        t = t.replace("`motion.jpg`", f"`{nm}-motion.jpg`" if im is not None else "the sheet of states (not included)").replace("`MOTION.md`", f"`{nm}-motion.md`")
                        t = re.sub(r"`pieces/` \([^)]*\)", strips, t)
                        return t.replace("`drawing.svg`", f"`{nm}.svg`")

                    (d / "models" / f"{nm}-motion.md").write_text(rename(note), encoding="utf-8")
                    files.append(f"models/{nm}-motion.md")
                    txt = rename(txt)
                else:
                    row = {k: v for k, v in row.items() if k != "motion"}
                (d / "models" / f"{nm}.md").write_text(re.sub(r"\n{3,}", "\n\n", txt), encoding="utf-8")
                files.append(f"models/{nm}.md")
                mods_.append(row)
            B[name]["models"] = mods_
            # the rules: the document, with no reference outside the package, and its numbers (without the tableau-by-tableau detail)
            g["sheets"] = {role: {"files": fns, "shown": min(24 * len(fns), dict(src["sheets"])[role].get("shown") or 0),
                                  "total": dict(src["sheets"])[role].get("total")} for role, fns in kept.items()}
            g.pop("by_tableau", None)
            (d / "RULES.md").write_text(_rules_md(g, package=True), encoding="utf-8")
            save_json(d / "rules.json", g)
            files[:0] = ["RULES.md", "rules.json"]
        if name == "transitions":
            for t in trans:
                fr = [x for x in (max(0, (t.get("image") or 0) - 3), t.get("image"), min(wd.n_frames - 1, (t.get("image") or 0) + 3)) if x in got]
                if len(fr) == 3 and "fade" not in t["type"] and "solid" not in t["type"]:
                    fn = f"t{t['n']:02d}-f{t['image']:04d}.jpg"
                    save_image(d / fn, make_sheet([got[x] for x in fr], [f"f{x:04d}" for x in fr], cols=3), quality=84)
                    t["images"] = fn
                    files.append(fn)
        doc = {"format": FORMAT_BRICK, "brick": name, "title": title, "used_for": used_for, "reuse": reuse, "depends_on": dep, "source": c.source,
               "conventions": c.conventions, "files": files, "content": B[name]}
        save_json(d / "brick.json", doc)
        md = [f"# {title}", "", f"Brick \"{name}\" of: {c.source.get('title') or 'video'} ({c.source.get('duration_s')} s, {c.source.get('fps')} fps).", "",
              f"**What it contains.** {used_for[0].upper() + used_for[1:]}.", "", f"**To reuse it on its own.** {reuse[0].upper() + reuse[1:]}.", ""]
        if dep:
            md += [f"**Best understood with**: {', '.join(f'`bricks/{x}/`' for x in dep)}.", ""]
        if files:
            md += ["**Files**: `brick.json` (the data), " + ", ".join(f"`{x}`" for x in files) + ".", ""]
        md += [f"Conventions: {c.conventions}.", ""]
        if name == "layout":
            md += [B[name]["note"], ""] + _layout_md(B[name])
        elif name == "texts":
            md += [B[name]["note"], ""] + _texts_md(B[name]["texts"] or [], 2)
        elif name == "mechanics":
            md += [B[name]["note"], ""] + _mechanics_md(B[name])
        else:
            md += _md(B[name])
        (d / "BRICK.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        index["bricks"].append({"name": name, "title": title, "used_for": used_for, "folder": f"bricks/{name}/", "depends_on": dep, "files": ["brick.json", "BRICK.md"] + files,
                                "empty": _blank(B[name])})

    all_trans = _transitions(c)
    for q in seqs:
        a, b = q["from"], q["to"]
        slug = f"{q['n']:02d}-{_slug(q.get('role') or 'sequence', 32) or 'sequence'}"
        d = out / "sequences" / slug
        d.mkdir(parents=True, exist_ok=True)
        rel = lambda x: None if x is None else x - a
        files = []
        texts = [dict(t, from_rel=max(0, rel(t["from"])), to_rel=min(b - a, rel(t["to"]))) for t in card["typography"].get("texts") or []
                 if t.get("from") is not None and t["from"] <= b and t["to"] >= a]
        moves = [dict(m, from_rel=max(0, rel(m["from"])), to_rel=min(b - a, rel(m["to"]))) for m in c.moves_in(a, b)]
        tin = [t for t in all_trans if t.get("image") is not None and abs(t["image"] - a) <= 4]
        tout = [t for t in all_trans if t.get("image") is not None and abs(t["image"] - b) <= 4 and t not in tin]
        tmid = [t for t in all_trans if t.get("image") is not None and a + 4 < t["image"] < b - 4]
        brief = lambda t: {k: t.get(k) for k in ("n", "image", "type", "name", "duration_frames")} | {"image_rel": rel(t["image"])}
        ev = [dict(e, image_rel=rel(e["image"])) for e in c.events if e.get("image") is not None and a <= e["image"] <= b]
        bars = [{"bar": n, "image": round(s_, 2), "image_rel": round(s_ - a, 2)} for n, s_ in c.bars if a <= s_ <= b]
        sections = [s for s in card["sound"].get("sections") or [] if s.get("from") is not None and s["from"] <= b and s["to"] >= a]
        if media:
            imgs = _seq_frames(c, a, b)
            for x in imgs:
                if x in got:
                    save_image(d / f"f{x:04d}.jpg", got[x], quality=84)
                    files.append(f"f{x:04d}.jpg")
            if resynth.exists() and _aac(resynth, d / "sound.m4a", a / c.fps, (b - a + 1) / c.fps):
                files.append("sound.m4a")
        one = dict(card, editing=dict(card["editing"], sequences=[q]))
        (d / "prompt-video.md").write_text(prompt_video_ai(one, notes, level, images=[x for x in files if x.endswith(".jpg")]), encoding="utf-8")
        files.append("prompt-video.md")
        cam_scenes = [{"scene": sc["id"], "from": max(a, sc["from"]), "to": min(b, sc["to"]), "space": L.space_of(sc)} for sc in c.scenes if sc["from"] <= b and sc["to"] >= a]
        doc = {"format": FORMAT_SEQ, "sequence": q["n"], "role": q.get("role"), "description": q.get("description"), "source": c.source, "conventions": c.conventions,
               "from": a, "to": b, "offset_frames": a, "images": b - a + 1, "duration_s": q.get("duration_s"), "share": q.get("share"),
               "transitions": {"entry": [brief(t) for t in tin], "internal": [brief(t) for t in tmid], "exit": [brief(t) for t in tout]},
               "texts": texts, "camera": {"scenes": cam_scenes, "moves": moves, "trajectories": c.keys_in(a, b)},
               "sound": {"bpm": card["sound"].get("bpm"), "key": card["sound"].get("key"), "bars": bars, "sections": sections, "events": ev,
                         "excerpt": "sound.m4a" if "sound.m4a" in files else None},
               "energy": dict(next((s for s in (card.get("energy") or {}).get("sequences") or [] if s.get("from") == a and s.get("to") == b), {}), inner_life=q.get("inner_life"),
                              key_moments=[dict(x, image_rel=rel(x["image"])) for x in ((card.get("energy") or {}).get("cue_sheet") or {}).get("key_moments") or [] if a <= x["image"] <= b]),
               "style": {"background": card["style"].get("background"), "accents": [x.get("hex") for x in card["style"].get("accents") or []], "see": "bricks/style/"},
               "files": files}
        save_json(d / "sequence.json", doc)
        md = [f"# Sequence {q['n']} — {q.get('role') or ''}", "", f"f{a} → f{b} ({b - a + 1} frames, {q.get('duration_s')} s, {int(100 * (q.get('share') or 0))}% of the video) · "
              f"{c.source.get('title') or ''}", ""]
        if q.get("description"):
            md += [q["description"], ""]
        if q.get("inner_life"):
            md += [f"**What lives in the frame, apart from the camera.** {q['inner_life']}", ""]
        md += ["Self-contained module: `sequence.json` contains everything that happens in this range — texts, camera, transitions, sound — in absolute frames and frames relative to the start of the sequence. "
               "`prompt-video.md` is the prompt ready to paste for a video model"
               + ("; the images" + (" and `sound.m4a` (resynthesized soundtrack)" if "sound.m4a" in files else "") + " serve as references." if [x for x in files if x.endswith(".jpg")] else "."), "",
               f"Conventions: {c.conventions}.", ""]
        md += _md({"transitions": doc["transitions"]})
        if doc["transitions"]["entry"] or doc["transitions"]["internal"] or doc["transitions"]["exit"]:
            md += ["The detail of each transition (camera, sync on the bar, prompt) is in the transitions brick, under the same number.", ""]
        md += _texts_md(texts, 2)
        md += _md({"camera": {"scenes": cam_scenes, "moves": [{k: m_.get(k) for k in ("from_rel", "to_rel", "from", "to", "type", "zoom", "dx", "dy", "curve", "cubic_bezier", "nature", "reliability")} for m_ in moves]}})
        for sc_id, keys in doc["camera"]["trajectories"].items():
            md += [f"### Camera keys — scene \"{sc_id}\"", "", "| image | zoom | tx | ty | source |", "|---|---|---|---|---|"]
            md += ["| " + " | ".join(_cell(v) for v in k) + " |" for k in keys] + [""]
        md += _md({"sound": {"bars": bars, "sections": sections, "events": ev},
                   "energy": {k: v for k, v in doc["energy"].items() if k != "inner_life"}})
        (d / "SEQUENCE.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        index["sequences"].append({"n": q["n"], "role": q.get("role"), "from": a, "to": b, "folder": f"sequences/{slug}/", "files": ["sequence.json", "SEQUENCE.md"] + files})

    save_json(out / "index.json", index)
    has_sources = any(m_.get("source") or any(t_.get("source") for t_ in m_.get("tables") or []) for m_ in B["mechanics"].get("mechanics") or []) and "mechanics" in names
    readme = ["", "## Modules — take only what interests you", "",
              "Each folder below is self-contained (it restates the source, the frame rate and the conventions) and can be copied alone. `index.json` is its catalogue.", ""]
    if index["bricks"]:
        readme += ["| Brick | Contains | Folder |", "|---|---|---|"] + [f"| {b['title']} | {b['used_for']}" + (" — **empty**: the analysis did not fill it" if b["empty"] else "")
                                                                     + f" | `{b['folder']}` |" for b in index["bricks"]] + [""]
    if index["sequences"]:
        readme += ["| Sequence | Frames | Role | Folder |", "|---|---|---|---|"]
        readme += [f"| {s['n']} | f{s['from']} → f{s['to']} | {s.get('role') or '—'} | `{s['folder']}` |" for s in index["sequences"]] + [""]
    readme += ["To export only some modules: `capy export <analysis> --only transitions,sound` or `--sequence 2,5` (`--list` shows what is available).", "",
               "## What is not in the package", "",
               "- `capy`: " + EXTERNAL_TOOLS["capy"] + ".",
               "- The original video and its soundtrack: the attached frames are references, the sound is a resynthesis.",
               ("- The reproduction blueprint and the `blueprint.json` of the analysis, which some tables cite as their source (\"blueprint § 5\"): they say where a value comes from. "
                + ("They are attached to this package, in `docs/`." if level == "full" else
                   "They are not in this package; the export can attach them, in a `docs/` folder, when asked to (`capy export --level full`).")) if has_sources else None,
               "- The font files: `bricks/typography/` says which ones, and with what certainty." if "typography" in names else None]
    readme = [x for x in readme if x is not None]
    todo = []
    if "transitions" in names and trans and not any(t.get("description") for t in trans):
        todo.append("transitions[].description")
    for n_ in ("layout", "mechanics", "drawing"):
        if n_ in names:
            todo += B[n_].get("to_complete") or []
    gaps = L.gaps(B["camera"]["coverage"]) if "camera" in names else []
    if gaps:
        todo.append("camera unknown over " + ", ".join(f"f{g['from']} → f{g['to']}" for g in gaps[:8]) + (" …" if len(gaps) > 8 else "") + " (blueprint.json → scenes)")
    return {"index": index, "readme": readme, "to_complete": todo}
