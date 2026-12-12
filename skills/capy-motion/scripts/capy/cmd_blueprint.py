"""`capy blueprint`: numeric skeleton of the reproduction blueprint → blueprint.json.

Gathers in a single file everything that was MEASURED and that a reproduction needs as is (music
grid, camera trajectories, texts, colors, sound events). The sections that need an eye
(`tokens`, `components`, `scenes`, `mechanics`, `timeline`, `media`, `effects`) are created empty: the agent
fills them during the study. Running the command again refreshes the measurements without touching what the agent wrote.

Three sections have a shape that `capy export` can read (see `layout_core.py`) — everything put in them goes into the
package, as tables, instead of staying in the prose of the blueprint:

    scenes      one entry per range with a single space: id, from, to, then either "space": "screen" (the camera does not move),
                or "trajectory" (name of a probes/campath_*.json: the space is the screen at its reference frame),
                and if needed "camera_keys" (keys surveyed by hand where the measurement is missing), "camera" (a sentence), "keyframes"
    components  by scene id, the elements dimensioned in the space of the scene: "rect" [x, y, width, height],
                "point" [x, y], "center" [x, y] with "size" or "diameter", or "points" [[x, y], …]; the rest is free
    mechanics   one entry per animated device: id, name, scene, from, to, principle, counts {what: value},
                tables [{title, columns, rows, note, source}], series [{title, columns, space, points}]
"""
from __future__ import annotations

from .common import Workdir, add_workdir, load_json, save_json

MANUAL_KEYS = {
    "concept": "In two sentences: what the video tells and through which visual device.",
    "tokens": {"_to_fill": "colors (hex) by role, radii, thicknesses, glows, shadows"},
    "fonts": {"_to_fill": "by role: nearest available font (capy font), weight, cap height, letter spacing"},
    "components": {"_to_fill": "by scene id, each drawn element: rect [x, y, width, height] (or point, center + size, points) in the space of the scene, then colors, radii, states"},
    "scenes": [{"_to_fill": "id, from, to, then \"space\": \"screen\" if the camera does not move, or \"trajectory\": name of the campath; \"camera_keys\" surveyed by hand, \"camera\" (a sentence), \"keyframes\""}],
    "mechanics": [{"_to_fill": "one animated device per entry: id, name, scene, from, to, principle, counts {what: value}, tables [{title, columns, rows, source}], series [{title, columns, space, points}]"}],
    "timeline": [{"_to_fill": "frame, element, property, from → to, duration in frames, curve; one event per line"}],
    "media": [{"_to_fill": "each embedded image or video: where, when, description of the content, dominant colors"}],
    "effects": {"_to_fill": "motion blur, grain, chromatic aberration, vignetting, glows: where and how much"},
    "priorities": ["_to_fill: what carries the identity of the video, in order of importance"],
}


def register(sub):
    p = sub.add_parser("blueprint", help="numeric skeleton of the reproduction blueprint (measurements ready to use) → blueprint.json")
    add_workdir(p)
    p.add_argument("--every", type=int, default=1, help="keeps one camera keyframe out of N in the exported trajectories (default 1)")
    p.set_defaults(func=cmd_blueprint)


def _r(x, nd=2):
    return None if x is None else round(float(x), nd)


def cmd_blueprint(args):
    wd = Workdir(args.workdir)
    fps = wd.fps
    v = wd.meta["video"]
    path = wd.root / "blueprint.json"
    old = load_json(path) if path.exists() else {}
    shots = wd.load_data("shots", required=False)
    motion = wd.load_data("motion", required=False)
    color = wd.load_data("color", required=False)
    text = wd.load_data("text", required=False)
    audio = wd.load_data("audio", required=False)
    rhythm = wd.load_data("rhythm", required=False)

    m = {"_note": "Section produced by `capy blueprint` from the measurements: do not edit by hand, run the command again.",
         "format": {"width": v["width"], "height": v["height"], "fps": v["fps"], "n_frames": v["n_frames"], "duration_s": v["duration"],
                    "conventions": "frames numbered from f0; time = frame / fps; pixels, origin at the top left; "
                                   "camera: screen = zoom × world + (tx, ty)"}}
    if shots:
        m["segments"] = [{"id": s["id"], "start_frame": s["start_frame"], "end_frame": s["end_frame"], "in": s["in"], "out": s["out"]} for s in shots["segments"]]
        m["cuts"] = [c["frame"] for c in shots["cuts"]]
        m["transitions"] = [{"start_frame": t["start_frame"], "end_frame": t["end_frame"], "peak_frame": t["peak_frame"], "motion_blur": t.get("motion_blur")} for t in shots["transitions"]]
        m["pops"] = [q["frame"] for q in shots.get("pops", [])]
        m["fades"] = shots.get("fades", [])
    if color:
        g = color["global"]
        m["color"] = {"look": g["look"], "background": g["background"]["hex"], "palette": [{"hex": c["hex"], "share": _r(c["share"], 3)} for c in g["palette"]],
                      "accents": [{"hex": c["hex"], "share_of_frame": _r(c["share_of_frame"], 4), "name": c["name"]} for c in g["accents"]],
                      "luma": {k: _r(g["stats"][k], 1) for k in ("luma_p01", "luma_p50", "luma_p99")}, "grain": color["grain"]["verdict"],
                      "edges": color["vignette"]["verdict"]}
    if motion:
        m["camera_moves"] = [{"kind": mv["kind"].split(" (")[0], "start_frame": mv["start_frame"], "end_frame": mv["end_frame"], "peak_frame": mv.get("peak_frame"),
                              "description": mv["description"], "net_zoom": _r(mv["net_scale"], 4), "net_dx_px": _r(mv["net_dx_px"], 1), "net_dy_px": _r(mv["net_dy_px"], 1),
                              "easing": (mv["easing"] or {}).get("best"), "cubic_bezier": (mv["easing"] or {}).get("bezier")} for mv in motion["moves"]]
        m["camera_model"] = motion["rotation"]["verdict"]
    paths = {}
    for f in sorted(wd.probes_dir.glob("campath_*.json")):
        d = load_json(f)
        if not d.get("keyframes"):
            continue
        keys = d["keyframes"][:: max(1, args.every)]
        if keys[-1] is not d["keyframes"][-1]:
            keys.append(d["keyframes"][-1])
        paths[f.stem] = {"world": f"the screen as it is at frame f{d['reference_frame']:04d}", "reference_frame": d["reference_frame"], "range": d["range"],
                         "unreliable_frames": d.get("unreliable_frames", []),
                         "keyframes": [{"frame": k["frame"], "t": _r(k["t"], 4), "zoom": _r(k["zoom"], 5), "tx": _r(k["tx"], 1), "ty": _r(k["ty"], 1)} for k in keys]}
    if paths:
        m["camera_paths"] = paths
    if text and text.get("tracks") is not None:
        def anim(x):
            if not x:
                return None
            out = {k: x[k] for k in ("type", "also", "duration_frames", "start_frame", "settled_frame", "end_frame", "confidence") if k in x}
            if "components" in x:
                out["components"] = x["components"]
            return out

        m["texts"] = [{"id": t.get("id"), "text": t.get("text"), "first_frame": t.get("first_frame"), "last_frame": t.get("last_frame"), "box": t.get("box"),
                       "cap_height_px": t.get("cap_height_px"), "color": t.get("color"), "background": t.get("background"), "case": t.get("case"),
                       "weight": (t.get("weight") or {}).get("class") if isinstance(t.get("weight"), dict) else t.get("weight"), "align": t.get("align"),
                       "letter_gap_ratio": t.get("letter_gap_ratio"), "style": t.get("style"), "enter": anim(t.get("enter")), "exit": anim(t.get("exit"))}
                      for t in sorted(text["tracks"], key=lambda t: t.get("first_frame", 0))]
        m["text_styles"] = text.get("styles")
    if audio:
        tp, hints = audio.get("tempo", {}), audio.get("synthesis_hints", {})
        m["audio"] = {"loudness": {k: audio.get("loudness", {}).get(k) for k in ("integrated_lufs", "lra_lu", "true_peak_dbtp")},
                      "tempo": {"bpm": tp.get("bpm"), "meter": tp.get("meter"), "bar_duration_s": tp.get("bar_duration_s"), "stable": tp.get("stable"),
                                "verdict": tp.get("verdict")},
                      "key": {k: (audio.get("key") or {}).get(k) for k in ("tonic", "mode", "confidence")},
                      "harmony": hints.get("harmony"), "drums": hints.get("drums"), "bass": hints.get("bass"),
                      "sections": [{k: s.get(k) for k in ("index", "frame0", "frame1", "loudness_lufs", "level_db", "centroid_hz", "chord", "events_per_s")} for s in audio.get("sections", [])],
                      "events": [{k: e.get(k) for k in ("id", "frame", "t", "kind", "duration", "strength", "why")} for e in audio.get("events", [])],
                      "content": {k: (audio.get("content") or {}).get(k, {}).get("estimate") for k in ("music", "voice", "sfx")}}
        if tp.get("downbeats"):
            beats = [b * fps for b in tp.get("beats", [])]
            downs = [b * fps for b in tp["downbeats"]]
            m["music_grid"] = {"bpm": tp.get("bpm"), "beat_frames": _r((beats[-1] - beats[0]) / (len(beats) - 1), 4) if len(beats) > 1 else None,
                               "bar_frames": _r((downs[-1] - downs[0]) / (len(downs) - 1), 4) if len(downs) > 1 else None,
                               "downbeat_frames": [_r(d, 2) for d in downs], "first_downbeat_frame": _r(downs[0], 2),
                               "note": "downbeat of each bar, in frames (decimal values: the music does not land exactly on the frames)"}
    if rhythm:
        m["sync"] = rhythm.get("sync")
        if rhythm.get("checked_events"):
            m["checked_events"] = rhythm["checked_events"]

    # a measurement added by hand in `measured` (reading of an on-demand tool) is not redone by this command: it is kept
    for k, val in (old.get("measured") or {}).items():
        if k not in m and not k.startswith("_"):
            m[k] = val
    out = {"measured": m}
    for k, tmpl in MANUAL_KEYS.items():
        out[k] = old.get(k, tmpl)
    for k, val in old.items():  # sections added by the agent: kept
        if k not in out:
            out[k] = val
    save_json(path, out, nd=5)
    todo = [k for k in MANUAL_KEYS if out[k] == MANUAL_KEYS[k]]
    print(f"{path}")
    print("  exported measurements: " + ", ".join(k for k in m if not k.startswith("_")))
    if paths:
        print("  camera trajectories: " + ", ".join(f"{name} ({len(p['keyframes'])} keys)" for name, p in paths.items()))
    else:
        print("  no camera trajectory: run `capy campath` on each scene with a moving camera, then run this command again")
    print("  sections to fill by the study: " + (", ".join(todo) if todo else "none (all filled)"))
    return 0
