"""`capy export`: condenses an analysis into a reusable package — compact card, documentation, prompts, resources.

A full analysis weighs hundreds of megabytes and dozens of pages. To reuse it (remake the video,
transpose it for another product, hand it to a generation model), one needs the essentials in a short form:

    export/
      README.md          what the package contains, where to start, what is authoritative
      card.json          the recipe, compact and machine-readable (format "vre.card/1")
      CARD.md            its summary, to read in two minutes
      prompts/           the reproduction brief (and the prompts of the embedded media)
      assets/            what fits in no brick: overall sheet, timeline, motion curve
      bricks/, sequences/   the modules: each piece of data and each file exists only once, there (see export_modules.py)

At the end, the package is proofread by `export_check.check`: it must not contradict itself, cut a text, or repeat itself.

What is measured comes from the data of the analysis. What is judged (theme, role of each sequence, motion
vocabulary, transposable rules) comes from a small file the agent writes: `notes/export.json` (`--init` creates
its skeleton). Without it, the export still works and lists what remains to be completed.
"""
from __future__ import annotations

import json
import re
import shutil
from collections import Counter
from pathlib import Path

from . import layout_core as L
from .common import Workdir, add_workdir, die, make_sheet, save_image, save_json, tc

FORMAT = "vre.card/1"


def register(sub):
    p = sub.add_parser("export", help="condenses the analysis into a reusable package: compact card, documentation, prompts, resources → export/")
    add_workdir(p)
    p.add_argument("-o", "--out", help="output folder (default: <analysis>/export)")
    p.add_argument("--level", choices=["mini", "standard", "full"], default="standard",
                   help="mini: card and prompts only · standard: + palette, sheet, keyframes, motion, sound (default) · full: + blueprint, analysis, blueprint.json")
    p.add_argument("--assets", action="store_true", help="with --level full: also copies the extracted resources (assets/), which can be heavy")
    p.add_argument("--zip", action="store_true", help="also builds an export.zip archive")
    p.add_argument("--only", help="exports only these bricks, separated by commas (theme, editing, transitions, camera, layout, mechanics, animation, style, "
                                  "drawing, typography, texts, music, sfx, rhythm, energy, recipe; shortcuts: sound, motion, content, reproduction) → export-selection/")
    p.add_argument("--sequence", help="exports only these sequences, by number (\"2,5\") → export-selection/")
    p.add_argument("--transpose", action="store_true", help="package for another subject: the bricks that do not depend on the subject and SCENARIO.md, the scenario to fill → export-transposition/")
    p.add_argument("--list", action="store_true", help="lists the available bricks and sequences, without writing anything")
    p.add_argument("--init", action="store_true", help="creates the skeleton of notes/export.json (the fields to write) and stops")
    p.add_argument("--check", action="store_true", help="rewrites nothing: checks the consistency of the package already exported (the one of -o, or <analysis>/export) and stops")
    p.set_defaults(func=cmd_export)


# ---------------------------------------------------------------- reading

def _opt(wd: Workdir, rel: str):
    p = wd.root / rel
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except Exception:
        return None


def _f(v, nd=2):
    try:
        return round(float(v), nd)
    except Exception:
        return None


def _notes_template(segs, fps, transitions=()):
    return {
        "_help": "Fields to write by the agent from their study (ANALYSIS.md). Everything is optional; what is missing is reported by `capy export`. "
                 "The sequences can reuse the measured segments (id) or define their own ranges (from, to, in frames).",
        "title": "",
        "in_one_sentence": "",
        "theme": {"subject": "", "promise": "", "tone": "", "audience": "", "references": []},
        "device": "",
        "sequences": [{"id": s.get("id"), "from": s.get("start_frame"), "to": s.get("end_frame"), "role": "", "description": "", "inner_life": "", "title_en": "", "prompt_en": ""} for s in segs],
        "transitions": [{"image": t.get("peak_frame"), "name": "", "description": "", "prompt_en": ""} for t in transitions],
        "texts": [{"_help": "corrections of the automatic reading, by track identifier (data/text.json): `text` replaces a misread content (\"V DONE\" for \"✓ DONE\", "
                            "a cut word); `values` gives the successive contents of a text that changes (a counter); `ignore` discards a false read",
                   "id": "", "text": "", "values": [{"text": "", "from": None, "to": None}], "ignore": False}],
        "motion_vocabulary": [{"name": "", "description": "", "when": "", "duration_frames": None, "curve": ""}],
        "effects": [],
        "style_rules": [],
        "sync_rules": [],
        "why_it_works": [],
        "transposition": {"storyline": [{"section": "", "content": ""}], "to_prepare": [], "does_not_transpose": []},
        "music": {"genre": "", "instruments": "", "mood": "", "prompt_en": ""},
        "video_ai": {"_help": "in English, for prompts/video-ai.md", "style_en": "", "principles_en": [], "locks_en": []},
        "production": "",
    }


# ---------------------------------------------------------------- card

def _grain(g: dict):
    """The grain told by its measurement: the same standard deviation must not read "no grain" here and "very fine grain" elsewhere."""
    s = g.get("sigma")
    if s is None:
        return g.get("verdict")
    word = ("no measurable grain" if s < 0.3 else "grain barely measurable, invisible to the naked eye: very clean picture" if s < 1.2 else "light grain or noise" if s < 3.0 else "marked grain")
    return f"{word} (standard deviation {s:.1f} levels out of 255, measured at full resolution, after the platform's compression)"


def build_card(wd: Workdir, notes: dict):
    meta = wd.meta
    v = meta.get("video", {})
    fps = wd.fps
    shots = _opt(wd, "data/shots.json") or {}
    motion = _opt(wd, "data/motion.json") or {}
    color = _opt(wd, "data/color.json") or {}
    audio = _opt(wd, "data/audio.json") or {}
    text = _opt(wd, "data/text.json") or {}
    rhythm = _opt(wd, "data/rhythm.json") or {}
    tags = _opt(wd, "data/audio_tags.json") or {}
    speech = _opt(wd, "data/speech.json") or {}
    from .export_modules import real_blueprint

    bp = real_blueprint(_opt(wd, "blueprint.json") or {})
    bm = bp.get("measured", {}) if isinstance(bp, dict) else {}
    missing = []

    def authored(key, default=None):
        val = notes.get(key)
        if val in (None, "", [], {}):
            missing.append(key)
            return default
        return val

    plat = meta.get("platform", {}) or {}
    card = {"format": FORMAT,
            "source": {"title": notes.get("title") or plat.get("title"), "url": plat.get("webpage_url"), "author": plat.get("uploader"),
                       "width": v.get("width"), "height": v.get("height"), "fps": v.get("fps"), "images": v.get("n_frames"),
                       "duration_s": _f(v.get("duration"), 3), "aspect": v.get("aspect")},
            "in_one_sentence": authored("in_one_sentence", bp.get("concept") if isinstance(bp.get("concept"), str) else None),
            "theme": authored("theme", {}),
            "device": authored("device")}
    if card["in_one_sentence"] and "in_one_sentence" in missing:
        missing.remove("in_one_sentence")

    # ---- editing
    st = shots.get("stats", {})
    segs = shots.get("segments", [])
    seqs_n = notes.get("sequences") or []
    tracks = text.get("tracks", [])

    # corrections of the analyst on the automatic reading of the texts: misread content, text that changes, false read
    fixes = {x.get("id"): x for x in notes.get("texts") or [] if isinstance(x, dict) and x.get("id")}
    tracks = [t for t in tracks if not (fixes.get(t.get("id")) or {}).get("ignore")]

    def said(t):
        return (fixes.get(t.get("id")) or {}).get("text") or t.get("text") or ""

    def values(t):
        return [v for v in (fixes.get(t.get("id")) or {}).get("values") or [] if isinstance(v, dict) and v.get("text") and v.get("from") is not None and v.get("to") is not None]

    def texts_in(a, b):
        seen, out = set(), []
        for t in tracks:
            if t.get("first_frame", 0) <= b and t.get("last_frame", 0) >= a and len(t.get("text", "")) >= 3:
                for txt in ([v["text"] for v in values(t) if v["from"] <= b and v["to"] >= a] or [said(t)]):
                    if txt not in seen:
                        seen.add(txt)
                        out.append(txt)
        return out
    sequences = []
    src = [s for s in seqs_n if s.get("from") is not None and s.get("to") is not None] or [
        {"id": s.get("id"), "from": s.get("start_frame"), "to": s.get("end_frame")} for s in segs]
    by_id = {s.get("id"): s for s in seqs_n if s.get("id") is not None}
    for k, s in enumerate(src, 1):
        a, b = int(s["from"]), int(s["to"])
        extra = by_id.get(s.get("id"), {}) if not s.get("role") else s
        sequences.append({"n": k, "from": a, "to": b, "t0": _f(a / fps, 2), "duration_s": _f((b - a + 1) / fps, 2),
                          "share": _f((b - a + 1) / max(1, wd.n_frames), 2), "role": extra.get("role") or None, "description": extra.get("description") or None, "inner_life": extra.get("inner_life") or None,
                          "texts": texts_in(a, b)})
    if not any(s["role"] for s in sequences):
        missing.append("sequences[].role")
    if not any(s["inner_life"] for s in sequences):
        missing.append("sequences[].inner_life (what moves in the frame apart from the camera)")
    sync = rhythm.get("sync", {})
    card["editing"] = {
        "type": st.get("kind"), "cuts": [c.get("frame") for c in shots.get("cuts", [])],
        "transitions": [{"image": t.get("peak_frame"), "t": _f(t.get("peak_frame", 0) / fps, 2), "by_motion": bool(t.get("motion_blur"))} for t in shots.get("transitions", [])],
        # the measurement dates the solid frames and counts the ramp frames: the fade itself is the ramp
        "fades": [{"color": f_.get("color"), "solid_from": f_.get("start_frame"), "solid_to": f_.get("end_frame"),
                   # n frame-to-frame passages where the light changes are n − 1 fade frames: the first of the count is the last solid frame
                   "fade_before_from": (f_["start_frame"] - int(f_["fade_out_frames_before"]) + 1) if int(f_.get("fade_out_frames_before") or 0) > 1 else None,
                   "fade_after_to": (f_["end_frame"] + int(f_["fade_in_frames_after"]) - 1) if int(f_.get("fade_in_frames_after") or 0) > 1 else None}
                  for f_ in shots.get("fades", []) if f_.get("start_frame") is not None and f_.get("end_frame") is not None],
        "mean_segment_duration_s": _f(st.get("segment_length_mean"), 2), "held_frame_share": _f(st.get("still_ratio"), 2),
        "sequences": sequences,
        "rhythm": {"bpm": _f(sync.get("bpm"), 1), "bar_frames": _f(sync.get("bar_frames"), 2), "beat_frames": _f(sync.get("beat_frames"), 2),
                   "events_per_second": _f((rhythm.get("pace") or {}).get("events_per_second"), 2), "sync": sync.get("verdict"),
                   "checked_events": rhythm.get("checked_summary"),
                   "sync_points": [{"image": h.get("frame"), "visual": h.get("visual"), "sound": h.get("audio"), "gap_frames": h.get("offset")}
                                   for h in (rhythm.get("hit_points") or {}).get("list") or []]},
        "sync_rules": authored("sync_rules", [])}

    # ---- motion
    moves = bm.get("camera_moves") or motion.get("moves") or []

    def norm(mv):
        # the raw moves (data/motion.json) and those of the blueprint (blueprint.json) do not have quite the same fields
        e = mv.get("easing")
        if isinstance(e, dict):
            mv = dict(mv, easing=e.get("name") or e.get("best") or e.get("label"), cubic_bezier=mv.get("cubic_bezier") or e.get("cubic_bezier") or e.get("bezier"))
        if mv.get("net_zoom") is None and mv.get("net_scale") is not None:
            mv = dict(mv, net_zoom=mv.get("net_scale"))
        return mv
    moves = [norm(mv) for mv in moves]
    groups = {}
    for m in moves:
        groups.setdefault(m.get("kind", "move"), []).append(m)
    vocab_auto = []
    for kind, ms in groups.items():
        durs = sorted(int(m.get("end_frame", 0)) - int(m.get("start_frame", 0)) + 1 for m in ms)
        eas = Counter(m.get("easing") for m in ms if m.get("easing"))
        bez = [m["cubic_bezier"] for m in ms if m.get("cubic_bezier")]
        vocab_auto.append({"type": kind, "count": len(ms), "median_duration_frames": durs[len(durs) // 2], "most_frequent_curve": (eas.most_common(1) or [[None]])[0][0],
                           "cubic_bezier_type": [round(sum(b[i] for b in bez) / len(bez), 3) for i in range(4)] if bez else None})
    shaky = [(int(r["start_frame"]), int(r["end_frame"])) for r in motion.get("unreliable_ranges") or [] if r.get("start_frame") is not None and r.get("end_frame") is not None]

    def trust(m):
        hit = [r for r in shaky if m.get("start_frame") is not None and m["start_frame"] <= r[1] and m["end_frame"] >= r[0]]
        return ("uncertain: the move crosses frames without a reliable measurement (" + ", ".join(f"f{a} → f{b}" for a, b in hit) + "); the camera keys are authoritative") if hit else None

    card["motion"] = {
        "camera": {"model": bm.get("camera_model") or (motion.get("rotation") or {}).get("verdict"), "stability": (motion.get("shake") or {}).get("verdict"),
                   "cadence": (motion.get("cadence") or {}).get("verdict"), "motion_blur": (bp.get("tokens") or {}).get("motion_blur")},
        "vocabulary": authored("motion_vocabulary", []),
        "measured_types": vocab_auto,
        "moves": [{"from": m.get("start_frame"), "to": m.get("end_frame"), "type": m.get("kind"), "zoom": _f(m.get("net_zoom"), 3), "dx": _f(m.get("net_dx_px"), 0),
                   "dy": _f(m.get("net_dy_px"), 0), "curve": m.get("easing"), "cubic_bezier": m.get("cubic_bezier"), **({"reliability": trust(m)} if trust(m) else {})} for m in moves],
        "effects": authored("effects", [])}

    # ---- style
    g = color.get("global", {})
    card["style"] = {
        "look": g.get("look"), "background": (g.get("background") or {}).get("hex"),
        "palette": [{"hex": c.get("hex"), "share": _f(c.get("share"), 3), "name": c.get("name")} for c in (g.get("palette") or [])[:6]],
        # mean share: the share of the frame the accent covers, averaged over the whole video (a flash frame can go well beyond it)
        "accents": [{"hex": c.get("hex"), "mean_share_of_frame": _f(c.get("share_of_frame"), 4), "name": c.get("name")} for c in (g.get("accents") or [])[:3]],
        "median_luma": _f((g.get("stats") or {}).get("luma_p50"), 0), "grain": _grain(color.get("grain") or {}), "vignetting": (color.get("vignette") or {}).get("verdict"),
        "tokens": (bp.get("tokens") or None), "rules": authored("style_rules", [])}

    # ---- typography
    # a style is only worth its texts: one whose reads are all discarded (false reads, texts too short to be listed) does not go into the package
    kept_ids = {t.get("id") for t in tracks if len(t.get("text", "")) >= 3}
    styles = [s for s in text.get("styles", []) if not s.get("tracks") or kept_ids & set(s["tracks"])]

    def anim(x, end):
        if not x or not x.get("type"):
            return None
        return x["type"] + (" + " + ", ".join(x["also"]) if x.get("also") else "") + (f", f{x['start_frame']} → f{x[end]}" if x.get("start_frame") is not None and x.get(end) is not None else "")

    # the settled phase of a text is judged in the space of its scene: the scenes and their trajectories are needed
    campaths = {}
    for cp in sorted(wd.probes_dir.glob("campath_*.json")):
        try:
            d_ = json.loads(cp.read_text(encoding="utf-8"))
            if d_.get("keyframes"):
                campaths[cp.stem] = d_
        except Exception:
            pass
    scs, _ = L.scenes(bp, wd.n_frames, campaths)
    size = (float(v.get("width") or wd.size[0]), float(v.get("height") or wd.size[1]))

    def text_row(t):
        sc = L.scene_of(scs, t.get("first_frame"), t.get("last_frame")) if t.get("first_frame") is not None and t.get("last_frame") is not None else None
        pa, pb = L.posed_range(t, sc, size)
        row = {"id": t.get("id"), "text": said(t)}
        if said(t) != t.get("text"):
            row["read"] = t.get("text")
        row |= {"from": t.get("first_frame"), "to": t.get("last_frame"), "scene": sc["id"] if sc else None, "settled_from": pa, "settled_to": pb}
        cap = t.get("cap_height_px")
        seen_h = (t.get("box") or {}).get("h")  # height of the ink box that tracking measured with this cap height, at the same zoom
        if sc is not None and L.is_world(sc):
            # a scene with a camera: the on-screen box changes at every frame, it is in the world that the text has a place
            world = L.text_in_world(t, sc, size)
            if world:
                if cap and seen_h:  # the cap / box ratio does not depend on the zoom: it gives the cap height in the world
                    row["cap_height_px"] = round(world["box"][3] * float(cap) / float(seen_h), 1)
                row |= {"world_box": [round(x, 1) for x in world["box"]], "dispersion_px": round(world["dispersion"], 1), "max_gap_px": round(world["max_gap"], 1),
                        # a judgment on a handful of frames is worth less: we say so
                        "attachment": ("fixed in the world" + (f" (judged on {world['images']} frames only)" if world["images"] < 10 else "")) if world["fixed"] else
                                      "scattered measurement: the text moves in the world, changes width, or tracking is hampered (small text, motion blur, masked text)"}
        else:
            bx = L.posed_box(t, pa, pb) if pa is not None and pb is not None else None
            row["box"] = [round(x) for x in bx] if bx else None
            if cap:
                row["cap_height_px"] = round(float(cap), 1)
        row |= {"confidence": _f(t.get("confidence"), 2),
                "color": t.get("color"), "entry": anim(t.get("enter"), "settled_frame"), "exit": anim(t.get("exit"), "end_frame")}
        if values(t):
            row["values"] = [{"text": v["text"], "from": v["from"], "to": v["to"]} for v in values(t)]
        return row

    fonts = bp.get("fonts") if isinstance(bp.get("fonts"), dict) else None
    if fonts:  # the path of a font file of the analysis means nothing in the package, which does not deliver the fonts
        fonts = {role: ({k: v for k, v in p.items() if k != "file"} if isinstance(p, dict) else p) for role, p in fonts.items()}
    card["typography"] = {
        "fonts": fonts or None,
        "styles": [{"role": s.get("role"), "cap_height_pct": _f(s.get("cap_height_pct"), 2), "color": s.get("color"), "case": s.get("case"),
                    "weight": (s.get("weight") or {}).get("value") if isinstance(s.get("weight"), dict) else s.get("weight")} for s in styles],
        "texts": [text_row(t) for t in tracks if len(t.get("text", "")) >= 3]}
    if not card["typography"]["fonts"]:
        missing.append("fonts (blueprint.json → fonts, from `capy font`)")

    # ---- sound
    ba = bm.get("audio", {})
    key = ba.get("key") or audio.get("key") or {}
    music_tags = {}
    for cat, items in (tags.get("music") or {}).items():
        if isinstance(items, list):
            music_tags[cat] = [i.get("label") for i in items[:3] if isinstance(i, dict)]
    events = audio.get("events") or ba.get("events") or []  # the measurement first: it carries the duration and level of each event
    content = ba.get("content")
    if isinstance(content, dict) and events:  # the overall estimate ("likely sound effects") is no longer relevant when the events are dated
        content = dict(content, sfx=f"{len(events)} dated events")
    card["sound"] = {
        "content": content, "voice": bool(speech.get("speech_detected")) if speech else None, "spoken_text": (speech.get("text") or None) if speech else None,
        "level_lufs": _f((audio.get("loudness") or {}).get("integrated_lufs"), 1), "bpm": _f((audio.get("tempo") or {}).get("bpm"), 1),
        "meter": (ba.get("tempo") or {}).get("meter"), "key": (f"{key.get('tonic')} {key.get('mode')}" if key.get("tonic") else None),
        "progression": (ba.get("harmony") or {}).get("progression"), "tags": music_tags or None,
        "sections": [{"from": s.get("frame0"), "to": s.get("frame1"), "level_lufs": _f(s.get("loudness_lufs"), 1), "chord": s.get("chord"),
                      "events_per_s": _f(s.get("events_per_s"), 2)} for s in (ba.get("sections") or [])],
        "events": [{"image": e.get("frame"), "t": _f(e.get("t"), 2), "type": e.get("kind"), "duration_s": _f(e.get("duration"), 2), "level_db": _f(e.get("level_db"), 1)} for e in events],
        "music": authored("music", {})}

    card["why_it_works"] = authored("why_it_works", [])
    card["transposition"] = authored("transposition", {})
    card["production"] = authored("production")
    card["priorities"] = bp.get("priorities") or None
    return card, sorted(set(missing))


# ---------------------------------------------------------------- texts

def _move_en(m):
    """A global move, in English. In a scene without a camera, it is the content that moves: no talk of a camera."""
    content = str(m.get("nature") or "").startswith("elements")
    parts = []
    z = m.get("zoom")
    if z and abs(z - 1) > 0.02:
        parts.append(f"content scales {'up' if z > 1 else 'down'} ×{z:.2f}" if content else f"zoom {'in' if z > 1 else 'out'} ×{z:.2f}")
    dx, dy = m.get("dx") or 0, m.get("dy") or 0
    if abs(dx) > 30:
        parts.append(f"content moves {'right' if dx > 0 else 'left'} ({abs(dx):.0f} px)" if content else f"camera travels {'left' if dx > 0 else 'right'} ({abs(dx):.0f} px)")
    if abs(dy) > 30:
        parts.append(f"content moves {'down' if dy > 0 else 'up'} ({abs(dy):.0f} px)" if content else f"camera travels {'up' if dy > 0 else 'down'} ({abs(dy):.0f} px)")
    if not parts:
        parts.append("slow drift")
    return ", ".join(parts)


def card_md(f):
    s, L = f["source"], []
    L += [f"# Card — {s.get('title') or 'video'}", ""]
    if f.get("in_one_sentence"):
        L += [f"**In one sentence.** {f['in_one_sentence']}", ""]
    L += [f"**Format.** {s.get('duration_s')} s · {s.get('width')} × {s.get('height')} · {s.get('fps')} fps · {s.get('images')} frames"
          + (f" · {s['url']}" if s.get("url") else ""), ""]
    th = f.get("theme") or {}
    if th:
        from .export_modules import _label

        cap = lambda k: _label(k)[0].upper() + _label(k)[1:]
        L += ["## Theme and content", ""] + [f"- **{cap(k)}**: {', '.join(v) if isinstance(v, list) else v}" for k, v in th.items() if v]
        if f.get("device"):
            L += [f"- **Device**: {f['device']}"]
        L += [""]
    m = f["editing"]
    L += ["## Editing", "", f"- Type: {m.get('type')}", f"- Hard cuts: {len(m.get('cuts') or [])}"
          + (f" (frames {', '.join(str(c) for c in m['cuts'])})" if m.get("cuts") else ""),
          f"- Transitions: {len(m.get('transitions') or [])}" + (" — " + ", ".join(f"f{t['image']}" + (f" ({t['type']})" if "fade" in str(t.get("type")) else "")
                                                                                for t in m["transitions"]) if m.get("transitions") else ""),
          f"- Held frame: {int(100 * (m.get('held_frame_share') or 0))}% of the time"]
    r = m.get("rhythm") or {}
    if r.get("bpm"):
        cs = r.get("checked_events") or {}
        cal = (f"{cs.get('on_downbeat')} of {cs.get('n')} checked events fall on a downbeat ({100 * (cs.get('downbeat_chance') or 0):.0f}% expected by chance)"
               if cs.get("n") else r.get("sync"))
        L += [f"- Rhythm: {r['bpm']} BPM, one bar = {r.get('bar_frames')} frames; {r.get('events_per_second')} events per second; {cal}"]
    L += ["", "| # | Frames | Duration | Share | Role | On-screen texts |", "|---|---|---|---|---|---|"]
    for q in m.get("sequences") or []:
        L.append(f"| {q['n']} | f{q['from']} → f{q['to']} | {q['duration_s']} s | {int(100 * (q.get('share') or 0))}% | {q.get('role') or '—'} | {' · '.join(q.get('texts') or []).replace('|', '/')} |")
    for q in m.get("sequences") or []:
        if q.get("description"):
            L += ["", f"**{q['n']}. {q.get('role') or ''}** — {q['description']}"]
            if q.get("inner_life"):
                L += ["", f"*What lives in the frame*: {q['inner_life']}"]
    if m.get("sync_rules"):
        L += ["", "Sync rules:"] + [f"- {x}" for x in m["sync_rules"]]
    mv = f["motion"]
    L += ["", "## Motion", ""]
    cam = mv.get("camera") or {}
    L += [f"- Camera: {cam.get('model')}; {cam.get('stability')}; {cam.get('cadence')}"]
    if cam.get("motion_blur"):
        from .export_modules import _s

        L += [f"- Motion blur: {_s(cam['motion_blur'])}"]
    for x in mv.get("vocabulary") or []:
        if x.get("name"):
            L.append(f"- **{x['name']}**: {x.get('description', '')}" + (f" — {x['when']}" if x.get("when") else "") + (f" ({x['duration_frames']} frames, {x.get('curve')})" if x.get("duration_frames") else ""))
    if mv.get("measured_types"):
        L += ["", "| Measured type | Count | Median duration | Most frequent curve | typical cubic-bezier |", "|---|---|---|---|---|"]
        for t in mv["measured_types"]:
            L.append(f"| {t['type']} | {t['count']} | {t['median_duration_frames']} frames | {t.get('most_frequent_curve') or '—'} | {t.get('cubic_bezier_type') or '—'} |")
    if mv.get("effects"):
        L += ["", "Effects:"] + [f"- {x}" for x in mv["effects"]]
    st = f["style"]
    L += ["", "## Style", "", f"- Look: {st.get('look')}", f"- Background: `{st.get('background')}` · median luma {st.get('median_luma')}/255",
          "- Palette: " + " · ".join(f"`{c['hex']}` {int(100 * (c.get('share') or 0))}%" for c in st.get("palette") or []),
          "- Accents: " + " · ".join(f"`{c['hex']}` ({c.get('name')}, {100 * (c.get('mean_share_of_frame') or 0):.1f}% of the frame on average over the video)" for c in st.get("accents") or []),
          f"- Grain: {st.get('grain')}", f"- Vignetting: {st.get('vignetting')}"]
    if st.get("rules"):
        L += ["", "Style rules:"] + [f"- {x}" for x in st["rules"]]
    ty = f["typography"]
    L += ["", "## Typography", ""]
    for role, p in (ty.get("fonts") or {}).items():
        if isinstance(p, dict) and p.get("family"):
            L.append(f"- **{role}**: {p['family']}" + (f" {p['weight']}" if p.get("weight") else "") + (f", {p['case']}" if p.get("case") else "") + (f" — {p['verdict']}" if p.get("verdict") else ""))
    if ty.get("styles"):
        L += ["", "| Role | Cap height | Color | Case | Weight |", "|---|---|---|---|---|"]
        for x in ty["styles"]:
            L.append(f"| {x.get('role')} | {x.get('cap_height_pct')}% of the frame height | `{x.get('color')}` | {x.get('case')} | {x.get('weight')} |")
    so = f["sound"]
    from .export_modules import _s as _plain

    L += ["", "## Sound", "", f"- Content: {_plain(so.get('content')) if so.get('content') else '—'} · voice: {'yes' if so.get('voice') else 'no'}",
          f"- {so.get('bpm')} BPM · {so.get('meter') or ''} · {so.get('key') or 'key not surveyed'} · {so.get('level_lufs')} LUFS",
          f"- Progression: {so.get('progression') or '—'}"]
    if so.get("tags"):
        L.append("- Tags: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in so["tags"].items() if v))
    mu = so.get("music") or {}
    for k in ("genre", "instruments", "mood"):
        if mu.get(k):
            L.append(f"- {k.capitalize()}: {mu[k]}")
    if so.get("sections"):
        L += ["", "| Section | Frames | Level | Chord | Events per s |", "|---|---|---|---|---|"]
        for k, x in enumerate(so["sections"], 1):
            L.append(f"| {k} | f{x['from']} → f{x['to']} | {x.get('level_lufs')} LUFS | {x.get('chord')} | {x.get('events_per_s')} |")
    if f.get("why_it_works"):
        L += ["", "## Why it works", ""] + [f"- {x}" for x in f["why_it_works"]]
    tr = f.get("transposition") or {}
    if tr:
        L += ["", "## Transposable recipe", ""]
        for x in tr.get("storyline") or []:
            if x.get("content"):
                L.append(f"- **{x.get('section')}**: {x['content']}")
        if tr.get("to_prepare"):
            L += ["", "To prepare for another subject:"] + [f"- {x}" for x in tr["to_prepare"]]
        if tr.get("does_not_transpose"):
            L += ["", "Does not transpose as is:"] + [f"- {x}" for x in tr["does_not_transpose"]]
    if f.get("production"):
        L += ["", "## Probable production", "", f["production"]]
    return "\n".join(L) + "\n"


def energy_md(f):
    """"Energy to hold" section of the brief: the principle, and where the cue sheet is. The table itself is only in the brick."""
    en = f.get("energy") or {}
    if not en.get("sequences"):
        return []
    n = len(((en.get("cue_sheet") or {}).get("key_moments")) or [])
    return ["", "## Energy to hold — what makes the impression of rhythm", "",
            "Reproducing the cutting, the camera and the tempo is not enough: a video that carries still images around at the right rhythm feels limp. "
            "What gives the energy is **key moments** (the picture changes all at once), what moves **in the frame apart from the camera** between two key moments, and an equally dense sound. "
            f"`bricks/energy/CUE_SHEET.md` gives the {n} key moments of the reference frame by frame, what lives in the frame second by second, and the calm ranges.", "",
            "An embedded media is a **shot that plays** (movement in the picture, changes of shot), never a still image; a repeated element (box, thumbnail) lives its own life, offset from its neighbors.", "",
            "Each key moment is an event to place, not a number to reach: the energy is measured **at review**, on the finished video. "
            "Tune nothing on a counter and add nothing whose only reason would be a number."]


def prompt_reproduce(f, level, index=None):
    """The reproduction brief: the task, the reading order, what is authoritative. It copies no table: each piece of data is in its brick."""
    s = f["source"]
    empty = {b["name"] for b in (index or {}).get("bricks") or [] if b.get("empty")}
    state = lambda name, otherwise: f" **Empty here**: {otherwise}" if name in empty else ""
    L = ["# Brief — remake the video from this package", "",
         f"You are going to remake a video of {s.get('duration_s')} s ({s.get('width')} × {s.get('height')}, {s.get('fps')} frames per second, {s.get('images')} frames), "
         "without ever seeing the original: everything you need is in this package.", ""]
    if f.get("in_one_sentence"):
        L += [f"**What it is.** {f['in_one_sentence']}", ""]
    L += ["## What to deliver", "",
          f"A video file of exactly {s.get('images')} frames, same size and same frame rate, with the sound, and the list of what you had to guess.", "",
          "## Where to read, in this order", "",
          "1. `CARD.md`: the video in two minutes.",
          "2. `bricks/editing/`, then `sequences/`: the run-through. Each sequence has its folder" + (" with three frames," if level != "mini" else ",") + " its texts, its camera and its sound.",
          "3. `bricks/layout/`: where each element is, in which space, and its on-screen box at the keyframes"
          + (" (the dimensioned plans show it on the frame)." if level != "mini" else ".") + state("layout", "the positions are deduced from the frames and the text boxes, and you note it."),
          "4. `bricks/camera/`: the camera path over the whole duration, scene by scene"
          + ("; the keys are in `bricks/camera/trajectories.json`." if any("trajectories.json" in (b.get("files") or []) for b in (index or {}).get("bricks") or [] if b.get("name") == "camera")
             else " (no trajectory measured in this analysis: only moves, with their magnitude and their curve)."),
          "5. `bricks/mechanics/`: what happens, in numbers — counts, start and end frames, values before and after, paths."
          + state("mechanics", "the devices are described in sentences in the sequences; what you deduce from them, you note."),
          "6. `bricks/style/`, `bricks/typography/`, `bricks/texts/`, `bricks/animation/`, `bricks/transitions/`.",
          "7. `bricks/music/`, `bricks/sfx/`, `bricks/rhythm/`: the sound and its sync with the picture.", "",
          "**What is authoritative.** A piece of data has a home, its brick (`brick.json`, which `BRICK.md` renders readable in full); the module of a sequence takes from it what falls within its range, "
          "`CARD.md` and `card.json` summarize it. In case of a gap, the brick; and between a written sentence and a table of measurements, the table."
          + (" The blueprint `docs/BLUEPRINT.md`, when attached, is authoritative on everything." if level == "full" else "")]
    if f.get("priorities"):
        L += ["", "## Priorities, in order", ""] + [f"{k}. {x}" for k, x in enumerate(f["priorities"], 1)]
    L += energy_md(f)
    L += ["", "## Method", "",
          "Deliver a complete first draft early, measure it (size, duration, texts at the right frames, colors in the right places), then refine. "
          "Work in frame numbers. Do not replace a measured value with an impression."]
    return "\n".join(L) + "\n"


def prompt_video_ai(f, notes, level, images=()):
    """One block per sequence. `images`: the frames attached to the module of the sequence (empty at the mini level)."""
    s, m, st = f["source"], f["editing"], f["style"]
    seqs = m.get("sequences") or []
    en = {q.get("from"): q for q in notes.get("sequences") or []}
    via = notes.get("video_ai") or {}
    acc = (st.get("accents") or [{}])[0].get("hex")
    share = (st.get("accents") or [{}])[0].get("mean_share_of_frame")
    fps = float(s.get("fps") or 24)
    style_en = via.get("style_en") or "motion design, clean vector shapes, virtual camera"
    L = ["# Prompts for a video generation model", "",
         "One block per sequence, in the order the models follow best: header, context and style, references, shot, locks, animation principles. "
         "The prompt is in English, the language these models follow most faithfully. "
         + (f"Attach as references a frame of the sequence ({', '.join(f'`{x}`' for x in images)}, in this folder) and the palette of the video (`palette.png`, in the style brick). "
            if images else "Attach as references a frame of the sequence and the palette of the video, if you have them. ")
         + "The music is laid in at the edit: this prompt does not ask for any.", ""]
    if not via.get("style_en"):
        L += ["> Style, principles and locks specific to this video: to write in English in `notes/export.json` → `video_ai`.", ""]
    moves = f["motion"].get("moves") or []
    texts = f["typography"].get("texts") or []
    trans = m.get("transitions") or []
    for q in seqs:
        a, b = q["from"], q["to"]
        e = en.get(a) or {}
        desc = e.get("prompt_en") or q.get("description") or q.get("role") or "(describe what happens)"
        title = e.get("title_en") or q.get("role") or f"sequence {q['n']}"
        inside = [mv for mv in moves if mv.get("from") is not None and mv["from"] <= b and mv["to"] >= a]
        cams = [mv for mv in inside if not str(mv.get("nature") or "").startswith("elements")]  # in a scene without a camera, a global move is that of the elements
        kind = lambda t: ("fade" if "fade" in str(t.get("type")) else "cut" if str(t.get("type")).startswith("hard cut") else
                          "transition by camera move and element motion" if "camera and the elements" in str(t.get("type")) else
                          "transition carried by the elements" if "elements" in str(t.get("type")) else "transition by camera move" if t.get("by_motion") else "transition")
        cues = sorted({(t["from"], f'text "{t["text"]}" appears') for t in texts if t.get("from") is not None and a < t["from"] <= b}
                      | {(t["image"], kind(t)) for t in trans if a < t["image"] <= b})
        shown = lambda t, f: next((v["text"] for v in t.get("values") or [] if v["from"] <= f <= v["to"]), t["text"])  # a counter: what it shows at this frame
        first = [shown(t, a) for t in texts if t.get("from") is not None and t["from"] <= a <= t["to"]]
        L += [f"## Sequence {q['n']} — {q.get('role') or ''} (f{a} → f{b}, {q['duration_s']} s)", "", "```",
              f"[HEADER] {style_en}; 1 continuous shot, no hard cut; real time, no slow motion; {s.get('width')}x{s.get('height')}, "
              f"{s.get('fps')} fps, {q['duration_s']} s.", "",
              f"[SCENE & STYLE] {desc}",
              f"Background {st.get('background')}; accent colour {acc}" + (f", about {100 * share:.0f}% of the frame on average over the whole video (single frames can go well above)" if share else "")
              + "; everything else in neutral greys." if acc else f"Background {st.get('background')}.", "",
              "[ACTIVE REFERENCES]",
              "<<<image_1>>> — STYLE FRAME of this sequence" + (f" ({images[len(images) // 2]})" if images else "") + ": palette, typography, glow and layout match it 100%.",
              "<<<image_2>>> — COLOUR PALETTE of the video: no colour outside it.", "",
              f"[SHOT 1 — {title.upper()} ({q['duration_s']} s)]",
              f"Shot job: {title}.",
              "CAMERA: " + ("; then ".join(f"{max(0, mv['from'] - a) / fps:.2f}–{max(0, mv['to'] - a) / fps:.2f} s: {_move_en(mv)}, {mv.get('curve') or 'ease in-out'}" for mv in cams)
                            if cams else "no camera move: the elements move, the frame does not" if inside else "no camera move"),
              "FIRST FRAME: " + ("on-screen text: " + " / ".join(f'"{t}"' for t in first) if first else "no text yet"),
              "ACTION TIMING: " + ("; ".join(f"{(fr - a) / fps:.2f} s: {what}" for fr, what in cues) if cues else "continuous, no hold"), "",
              "[LOCKS & CONSTRAINTS]",
              "Camera lock: the camera adds no move of its own (no shake, no extra push or pan) beyond what is described here.",
              "Text lock: only the on-screen texts of this sequence (" + " / ".join(f'"{t}"' for t in q.get("texts") or []) + "), spelled exactly; no other text, no subtitles, no watermark."
              if q.get("texts") else "Text lock: no on-screen text, no subtitles, no watermark.",
              "Colour lock: the accent colour never changes hue."]
        L += list(via.get("locks_en") or [])
        L += ["No music — it is added in the edit.", "", "[ANIMATION PRINCIPLES]"]
        L += list(via.get("principles_en") or []) or ["Slow in / slow out on every move; arrivals decelerate; nothing moves linearly."]
        L += ["```", ""]
    return "\n".join(L) + "\n"


def prompt_music(f, notes, cue_sheet=False):
    so, s = f["sound"], f["source"]
    mu = so.get("music") or {}
    tagsg = ", ".join((so.get("tags") or {}).get("genre", []) or [])
    en = mu.get("prompt_en") or f"{mu.get('genre') or tagsg}, {so.get('bpm')} BPM, {so.get('key') or ''}, instrumental, no vocals, {mu.get('mood') or ''}, {s.get('duration_s')} seconds".replace(" ,", ",")
    L = ["# Music and sound effects", "", "## Prompt for a music generator", "", "```", en, "```", "",
         "## What must be respected", "",
         f"- Tempo: **{so.get('bpm')} BPM** exactly — the whole video is cut into bars of {(f['editing'].get('rhythm') or {}).get('bar_frames')} frames.",
         f"- Key: {so.get('key') or '—'}; progression: {so.get('progression') or '—'}.",
         f"- Level: {so.get('level_lufs')} LUFS integrated.", f"- Voice: {'yes — ' + (so.get('spoken_text') or '') if so.get('voice') else 'none'}."]
    for k in ("genre", "instruments", "mood"):
        if mu.get(k):
            L.append(f"- {k.capitalize()}: {mu[k]}.")
    if so.get("sections"):
        L += ["", "## Structure", "", "| Section | Frames | Time | Level | Chord |", "|---|---|---|---|---|"]
        fps = float(s.get("fps") or 24)
        for k, x in enumerate(so["sections"], 1):
            L.append(f"| {k} | f{x['from']} → f{x['to']} | {tc(x['from'] / fps)} → {tc(x['to'] / fps)} | {x.get('level_lufs')} LUFS | {x.get('chord')} |")
    if so.get("events"):
        L += ["", "## Sound effects and accents", "", f"{len(so['events'])} sound events are to be synced to the frame: their list (frame, type, duration, level, place in the bar) "
              "is in the sound effects brick."]
    if cue_sheet:
        L += ["", "## Local reconstruction", "",
              "`sound-cue-sheet.json`, in this folder, is the full cue sheet (grid, drums, bass, automation, sound effects). On the machine where the skill is installed, "
              "`capy synth <analysis>` replays it without downloading anything; elsewhere, it reads as data to replay with your own synthesizer."]
    return "\n".join(L) + "\n"


def prompt_images(mp):
    L = ["# Media to generate", "", "The images or shots embedded in the video, described for an image generator (the same descriptions, for a machine: `assets/media.json`). "
         "On the machine where the skill is installed, `capy media <media.json> -o <folder>` builds stand-ins locally.", ""]
    if mp.get("style"):
        L += [f"**Shared style**: {mp['style']}", ""]
    if mp.get("negative"):
        L += [f"**To exclude**: {mp['negative']}", ""]
    L += ["| Identifier | Size | Prompt |", "|---|---|---|"]
    for it in mp.get("items") or []:
        L.append(f"| `{it.get('id')}` | {it.get('width')} × {it.get('height')} | {it.get('prompt')} |")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- command

def _verdict(out: Path) -> int:
    """Proofreads the written package: it must not contradict itself, cut a text, or repeat itself. Returns the exit code."""
    from . import export_check as XC

    res = XC.check(out)
    print(XC.report(res))
    if res["errors"]:
        print("  the package is written, but it is rejected: fix the analysis (or the tool) and run the export again.")
        return 1
    return 0


def cmd_export(args):
    import cv2

    wd = Workdir(args.workdir)
    fps = wd.fps
    shots = _opt(wd, "data/shots.json") or {}
    notes_path = wd.root / "notes" / "export.json"
    if args.init:
        if notes_path.exists():
            die(f"{notes_path} already exists: complete it, or delete it to start again from the skeleton")
        notes_path.parent.mkdir(parents=True, exist_ok=True)
        notes_path.write_text(json.dumps(_notes_template(shots.get("segments", []), fps, shots.get("transitions", [])), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"skeleton written: {notes_path}\nWrite it from ANALYSIS.md (theme, role of each sequence, motion vocabulary, rules), then run `capy export`.")
        return 0
    selective = bool(args.only or args.sequence or args.transpose)
    out = Path(args.out).expanduser() if args.out else wd.root / ("export-transposition" if args.transpose else "export-selection" if selective else "export")
    if args.check:
        if not (out / "index.json").exists():
            die(f"{out} is not an export package (no index.json): run `capy export` first")
        print(f"package checked: {out}")
        return _verdict(out)
    from . import export_modules as XM

    notes = _opt(wd, "notes/export.json") or {}
    card, missing = build_card(wd, notes)
    level = args.level
    if args.list:
        print(XM.catalogue(wd, card, notes))
        return 0
    from .cmd_energy import profile_of

    prof = profile_of(wd)
    keys = [x["image"] for x in prof["cue_sheet"]["key_moments"]]
    # in the package: what can be described (where the key moments are, what density). The full numeric profile stays in data/energy.json, for the review.
    card["energy"] = {"reading": prof["cue_sheet"]["reading"], "cue_sheet": prof["cue_sheet"],
                      "sequences": [{"name": q["name"], "from": q["from"], "to": q["to"], "key_moments": [i for i in keys if q["from"] <= i <= q["to"]],
                                     "live_area": q["live_area"], "held_frame": q["held_frame"], "attacks_per_s": q["attacks_per_s"]} for q in prof["sequences"]]}
    # the card counts the transitions like the brick: those the measurement found, those the analyst surveyed, and the fades
    ctx = XM._Ctx(wd, card, notes)
    card["editing"]["transitions"] = [{"image": t["image"], "t": t["t"], "type": t["type"], "name": t.get("name"), "origin": t.get("origin"),
                                       "by_motion": bool(t.get("motion_blur"))} for t in XM._transitions(ctx)]
    # the sync points are the same in the card and in the brick: whole texts, and no "camera" in a scene that has none
    card["editing"]["rhythm"]["sync_points"] = XM._sync_points(ctx, card["editing"]["rhythm"].get("sync_points"))
    if selective:
        # partial export: only the requested modules, each self-contained
        try:
            only = XM.resolve(args.only) if args.only else list(XM.TRANSPOSABLES) if args.transpose else []
            seq_n = [int(x) for x in re.split(r"[,+ ]+", args.sequence) if x.strip()] if args.sequence else []
        except ValueError as e:
            die(str(e))
        known = {q["n"] for q in card["editing"]["sequences"]}
        if [n for n in seq_n if n not in known]:
            die(f"unknown sequence: {[n for n in seq_n if n not in known]} (available: {sorted(known)}; `--list` describes them)")
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        mods = XM.write_modules(wd, card, notes, out, level, only=only, sequences=seq_n)
        head = [f"# Partial export — {card['source'].get('title') or 'video'}", "",
                "A selection of modules. A module can refer to another one that is not here: `index.json` → `missing` names them, the full export contains them."]
        if args.transpose:
            (out / "SCENARIO.md").write_text(XM.scenario_template(XM._Ctx(wd, card, notes)), encoding="utf-8")
            # the sheet tool travels with the package: whoever produces checks their file on frames, without rewriting anything (and without an energy counter)
            (out / "tools").mkdir(exist_ok=True)
            shutil.copyfile(Path(__file__).with_name("stills_core.py"), out / "tools" / "sheet.py")
            head = [f"# Transposition package — {card['source'].get('title') or 'video'}", "",
                    "To make a video on **another subject** with the same type of animation, the same rhythm and the same sound. It contains nothing of the reference's story.", "",
                    "1. `capy kit <project folder> -o product/`: the inventory of the product's resources (animations, photos, fonts, sample figures);",
                    "2. fill `SCENARIO.md`: the real steps of the product, laid on the grid and the key moments of the reference;",
                    "3. produce, with the scenario, `product/` and the bricks below; check the rendered file on sheets, "
                    "`uv run tools/sheet.py the_video.mp4 --frames 1,7,15,300-312 -o sheet.png` (the frame numbers are those of the scenario);",
                    "4. review: `capy review <analysis> the_video.mp4` measures the energy against the reference and prepares the review kit "
                    "(side-by-side video, sheets on each key moment and each gap, page to write down remarks). Motion and sound are judged there, in playback.", "",
                    "`tools/sheet.py` is self-contained (it only needs `uv`). It measures nothing: the energy measurement stays at review, not with whoever produces.", "",
                    "For the drawing: `bricks/drawing/` gives the drawing manner of the reference (its rules, sheets of examples, model tableaux). "
                    "Fill the table of decisions of its direction page before the first drawing, and prepare in `product/` the construction sheet of your character."]
        (out / "README.md").write_text("\n".join(head + mods["readme"]) + "\n", encoding="utf-8")
        size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
        print(f"{'transposition package' if args.transpose else 'partial export'} ({level}) → {out}")
        print("  bricks: " + (", ".join(b["name"] for b in mods["index"]["bricks"]) or "none") + " · sequences: " + (", ".join(str(q["n"]) for q in mods["index"]["sequences"]) or "none"))
        print(f"  {size / 1e6:.2f} MB · {sum(1 for p in out.rglob('*') if p.is_file())} files")
        code = _verdict(out)
        if args.zip:
            z = shutil.make_archive(str(out), "zip", root_dir=out)
            print(f"  archive: {z} ({Path(z).stat().st_size / 1e6:.2f} MB)")
        return code
    if out.exists():
        shutil.rmtree(out)
    (out / "prompts").mkdir(parents=True)
    manifest = []

    def put(rel, why):
        manifest.append({"file": rel, "role": why})

    # ---- overall resources: only what fits in no brick (palette, tokens, trajectories, cue sheet and sequence frames are in their module)
    mp = _opt(wd, "media_prompts.json")
    if level != "mini":
        A = out / "assets"
        A.mkdir()
        for src, dst, why in (("viz/timeline.png", "timeline.png", "picture and sound on the bar grid"), ("viz/motion.png", "motion.png", "camera motion over time")):
            if (wd.root / src).exists():
                shutil.copy(wd.root / src, A / dst)
                put(f"assets/{dst}", why)
        frames = sorted({(q["from"] + q["to"]) // 2 for q in card["editing"]["sequences"]} | {q["from"] + min(4, (q["to"] - q["from"]) // 2) for q in card["editing"]["sequences"]})
        frames = [f_ for f_ in frames if 0 <= f_ < wd.n_frames]
        if frames:
            got = wd.video().get_many(frames, width=384)
            tiles, labels = [], []
            for f_ in frames:
                im = got.get(f_)
                if im is None:
                    continue
                seq = next((q for q in card["editing"]["sequences"] if q["from"] <= f_ <= q["to"]), None)
                tiles.append(cv2.resize(im, (384, int(384 * im.shape[0] / im.shape[1]))))
                labels.append(f"f{f_:04d} · {f_ / fps:.2f}s" + (f" · {seq['n']}. {(seq.get('role') or '')[:22]}" if seq else ""))
            if tiles:
                save_image(A / "sheet.png", make_sheet(tiles, labels, cols=4, title=(card["source"].get("title") or "video")[:80]))
                put("assets/sheet.png", "the video at a glance: two thumbnails per sequence, in order (the large frames are in `sequences/`)")
    if mp:
        (out / "assets").mkdir(exist_ok=True)
        shutil.copy(wd.root / "media_prompts.json", out / "assets" / "media.json")
        put("assets/media.json", "descriptions of the embedded media (the same, to read: `prompts/images.md`)")
    if level == "full":
        (out / "docs").mkdir()
        for name in ("BLUEPRINT.md", "ANALYSIS.md", "OVERVIEW.md", "blueprint.json"):
            if (wd.root / name).exists():
                shutil.copy(wd.root / name, out / "docs" / name)
                put(f"docs/{name}", {"BLUEPRINT.md": "detailed reproduction blueprint (authoritative)", "ANALYSIS.md": "analysis: why it works, style, recipe",
                                     "OVERVIEW.md": "numeric overview", "blueprint.json": "all the measurements"}[name])
        if args.assets and (wd.root / "assets").exists():
            shutil.copytree(wd.root / "assets", out / "assets" / "excerpts")
            put("assets/excerpts/", "resources isolated from the original video (embedded shots, objects, backgrounds, logo) — to use only if you have the right to")

    # ---- modules, then card, documentation, brief
    mods = XM.write_modules(wd, card, notes, out, level)
    card["resources"] = manifest
    missing = sorted(set(missing) | set(mods["to_complete"]))
    if missing:
        card["to_complete"] = missing
    en = card.get("energy") or {}
    slim = dict(card, energy={"reading": en.get("reading"), "sequences": en.get("sequences"),
                              "key_moments": [x["image"] for x in (en.get("cue_sheet") or {}).get("key_moments") or []],
                              "cue_sheet": "bricks/energy/energy-cue-sheet.json"})
    save_json(out / "card.json", slim)
    (out / "CARD.md").write_text(card_md(card), encoding="utf-8")
    P = out / "prompts"
    (P / "reproduce.md").write_text(prompt_reproduce(card, level, mods["index"]), encoding="utf-8")
    if mp:
        (P / "images.md").write_text(prompt_images(mp), encoding="utf-8")
    has = lambda rel: (out / rel).exists()
    empty = {b["name"] for b in mods["index"]["bricks"] if b.get("empty")}
    readme = [f"# Export package — {card['source'].get('title') or 'video'}", "",
              "Everything needed to reuse this video without the original: remake it, transpose it, or hand it to a generation model.", "",
              "| You want… | Open |", "|---|---|",
              "| to understand the video in two minutes | `CARD.md` |",
              "| to have a coding agent remake it | `prompts/reproduce.md`: the task and the reading order |",
              "| to know where each element is on screen | `bricks/layout/`" + (" (empty: the analysis did not dimension the elements)" if "layout" in empty else ": spaces, dimensions, boxes at the keyframes") + " |",
              "| to rebuild an animated device without guessing it | `bricks/mechanics/`" + (" (empty: the analysis did not put it in tables)" if "mechanics" in empty else ": counts, tables, paths") + " |",
              "| to draw a new tableau in the same style | `bricks/drawing/`" + (" (empty: the tableaux of the video are not surveyed, or their rules not drawn)" if "drawing" in empty
                                                                              else ": the direction page first, then the rules, the sheets and the model tableaux") + " |",
              "| the same recipe for another product | `bricks/recipe/scenario-template.md` (the scenario to fill); `capy export <analysis> --transpose` builds the package without the reference's story |",
              "| to generate it shot by shot with a video model | the `prompt-video.md` of each folder of `sequences/`" + (", with the frames of the same folder" if level != "mini" else "") + " |",
              "| to remake the music and the sound effects | `bricks/music/prompt.md`" + (", `bricks/music/sound-cue-sheet.json`" if has("bricks/music/sound-cue-sheet.json") else "") + ", `bricks/sfx/` |",
              "| to hold the same energy in your video | `bricks/energy/CUE_SHEET.md` (the key moments to place); the measurement is done at review: `capy review <analysis> your_video.mp4` |"]
    if mp:
        readme.append("| to generate the embedded media | `prompts/images.md` (and `assets/media.json`) |")
    readme += ["| to plug the recipe into a tool | `card.json` (format `" + FORMAT + "`) |", "",
               "## What is authoritative", "",
               "Each file exists only once. A piece of data has a home: its brick (`bricks/<name>/brick.json`, which `BRICK.md` renders readable in full). "
               "It is taken up in three places, always from the same source: in the module of each sequence, for what falls within its range (it must be copyable alone); "
               "in `card.json`, which gathers the editing, the motion, the style, the typography and the sound in a single file, for a machine; and in `CARD.md`, the summary to read. "
               "The scenario to fill (`bricks/recipe/scenario-template.md`) also restates the sync rules and what the reference gets right, because it is given alone to whoever produces. "
               "Start with `CARD.md`, then go into the bricks; open `card.json` and the sequences only if you need them. In case of a gap, the brick is authoritative. "
               "When a written sentence (a description, a rule) and a table of measurements do not say the same thing, the table is authoritative.", "",
               "Conventions: instants are **frame numbers** (first frame = 0); positions are in pixels of the original frame, origin at the top left, "
               "and a box is written [x, y, width, height]; \"measured\" comes from a tool, the rest is a reading by the analyst."]
    if manifest:
        readme += ["", "## Outside the modules", ""] + [f"- `{m_['file']}` — {m_['role']}" for m_ in manifest]
        if level == "full":
            readme += ["", "The files of `docs/` are the documents of the analysis, copied as is: they cite files of the analysis (fonts, probes, measurements) that are not in the package."]
    readme += mods["readme"]
    (out / "README.md").write_text("\n".join(readme) + "\n", encoding="utf-8")

    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    core = sum((out / n).stat().st_size for n in ("card.json", "CARD.md")) + sum(p.stat().st_size for p in P.glob("*.md"))
    print(f"export ({level}) → {out}")
    print(f"  card and brief: {core / 1024:.0f} KB · whole package: {size / 1e6:.1f} MB · {sum(1 for p in out.rglob('*') if p.is_file())} files")
    code = _verdict(out)
    if args.zip:
        z = shutil.make_archive(str(out), "zip", root_dir=out)
        print(f"  archive: {z} ({Path(z).stat().st_size / 1e6:.1f} MB)")
    if missing:
        print("  to complete in the analysis (notes/export.json: `capy export --init` creates its skeleton; blueprint.json for the scenes, the elements and the mechanics): " + "; ".join(missing))
    return code
