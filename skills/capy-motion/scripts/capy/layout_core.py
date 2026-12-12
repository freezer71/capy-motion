"""Spaces, camera and layout: where each element is, in which space, at which frame.

A scene has a space. Either the screen itself (the camera does not move: the elements are what moves), or a
"world": the screen as it is at the reference frame of a trajectory measured by `capy campath`. In a world, the
camera is written `screen = zoom × world + (tx, ty)`. Everything is in pixels of the original frame, origin at top left.

This module measures nothing: it shapes what the analysis already has (trajectories in `probes/`, text tracks,
and the `scenes` and `components` sections of `blueprint.json`) so that the export states positions without ambiguity:
in which space, at which frame, hence at which zoom.

Conventions of `blueprint.json` read here:

    "scenes": [{"id": "title", "from": 0, "to": 60, "space": "screen", "camera": "none: the elements move"},
               {"id": "unit", "from": 61, "to": 376, "trajectory": "campath_f0061-f0375_ref0172",
                "camera_keys": [{"image": 376, "zoom": 3.7, "tx": -2592, "ty": -1458, "note": "≈"}],
                "camera": "free sentence", "keyframes": [76, 172]}]
    "components": {"unit": {"button": {"rect": [208, 154, 678, 126], "radius": 33,
                                       "badge": {"rect": [161, 937, 121, 45]}}}}

A scene whose camera is given only by `camera_keys` surveyed by hand says which screen is its world with
`"reference_frame": N`. A scene is in screen space when it says so (`"space": "screen"`: the camera does not move, the elements are what
moves). Without a trajectory, without keys and without this declaration, nothing is known of its camera, and the export reports it.
In `components`, the top-level key is the scene `id`; an element is a dict that carries a geometry: `rect` [x, y, width, height], `point` [x, y],
`center` [x, y] with `size` [width, height] or `diameter`, or `points` [[x, y], …]. Its other keys are
kept as they are (color, radius, text…). An element can contain sub-elements. `present` [[from, to], …] gives
the frames where the element is displayed at this place (a cursor once settled, a loading indicator): outside
these ranges it is not placed at the keyframes. Without `present`, it is placed as soon as it is in frame.
"""
from __future__ import annotations

import math
import re
import statistics

GEOM = ("rect", "point", "center", "points")
FIXED = 8.0  # world pixels: below this dispersion, a text is taken as fixed in the world
SCREEN = "screen"
UNDECLARED = "undeclared"


# ---------------------------------------------------------------- scenes and camera

def _is_scene(x):
    return isinstance(x, dict) and x.get("id") and x.get("from") is not None and x.get("to") is not None


def path_keys(path: dict):
    """Keys of a `capy campath` trajectory, with their reliability: a key linked to the reference by a chain that
    crosses a frame without measurement is wrong beyond that frame."""
    ref = path.get("reference_frame")
    bad = set(path.get("unreliable_frames") or [])
    out = []
    for k in path.get("keyframes") or []:
        f = int(k["frame"])
        src = str(k.get("source") or "")
        # a key matched directly (to the reference or to another key) goes through no intermediate frame; a "chained" key goes through all of them
        chained = src.startswith("chain")
        anchor = re.search(r"f(\d+)", src)
        end = int(anchor.group(1)) if anchor else ref
        crossed = chained and end is not None and any(min(f, end) < u <= max(f, end) for u in bad)
        out.append({"image": f, "zoom": float(k["zoom"]), "tx": float(k["tx"]), "ty": float(k["ty"]),
                    "source": "unreliable (beyond a frame without measurement)" if crossed else "measured"})
    return out


def scenes(bp: dict, n_frames: int, paths: dict):
    """The scenes of the video and their camera → (list, declared?).

    `paths`: {file name without extension: content of a campath_*.json}. Without a written `scenes` section, a scene
    is deduced from each measured reference frame; the rest of the video then belongs to no scene.
    """
    declared = [s for s in (bp.get("scenes") if isinstance(bp.get("scenes"), list) else []) if _is_scene(s)]
    out = []
    if declared:
        for s in declared:
            names = s.get("trajectory") or s.get("trajectories") or []
            names = [names] if isinstance(names, str) else list(names)
            found = [n for n in names if n in paths]
            refs = list(dict.fromkeys(paths[n].get("reference_frame") for n in found))  # in the order in which the trajectories are cited
            keys = {}
            for n in found:  # a trajectory cited further on refines the previous one (same space)
                if paths[n].get("reference_frame") != refs[0]:
                    continue
                for k in path_keys(paths[n]):
                    keys[k["image"]] = k
            for k in s.get("camera_keys") or []:
                if isinstance(k, dict) and k.get("image") is not None and k.get("zoom") is not None:
                    keys[int(k["image"])] = {"image": int(k["image"]), "zoom": float(k["zoom"]), "tx": float(k.get("tx") or 0.0), "ty": float(k.get("ty") or 0.0),
                                             "source": "surveyed by the analyst" + (f" ({k['note']})" if k.get("note") else "")}
            ref_frame = refs[0] if refs else s.get("reference_frame")
            out.append({"id": str(s["id"]), "from": int(s["from"]), "to": int(s["to"]), "reference": int(ref_frame) if ref_frame is not None else None,
                        "screen": str(s.get("space") or "").lower() in ("screen",),
                        "trajectories": found, "not_found": [n for n in names if n not in paths], "several_references": len(refs) > 1,
                        "camera_keys": _in_range([keys[f] for f in sorted(keys)], int(s["from"]), int(s["to"])), "camera": s.get("camera") or None,
                        "keyframes": [int(f) for f in s.get("keyframes") or []], "note": s.get("note") or None})
        return out, True
    by_ref = {}
    for name, p in sorted(paths.items()):
        if p.get("reference_frame") is not None and p.get("keyframes"):
            by_ref.setdefault(int(p["reference_frame"]), []).append(name)
    for ref, names in sorted(by_ref.items()):
        keys = {}
        for n in names:
            for k in path_keys(paths[n]):
                keys[k["image"]] = k
        lo = min(paths[n]["range"][0] for n in names)
        hi = max(paths[n]["range"][1] for n in names)
        out.append({"id": f"world-f{ref:04d}", "from": int(lo), "to": int(hi), "reference": ref, "screen": False, "trajectories": names, "not_found": [], "several_references": False,
                    "camera_keys": [keys[f] for f in sorted(keys)], "camera": None, "keyframes": [], "note": None})
    return out, False


def _in_range(keys, a: int, b: int):
    """The keys of a scene: those of its range, plus the nearest one before and after when its bounds are not keys."""
    inside = [k for k in keys if a <= k["image"] <= b]
    before = [k for k in keys if k["image"] < a]
    after = [k for k in keys if k["image"] > b]
    if before and not any(k["image"] == a for k in inside):
        inside.insert(0, before[-1])
    if after and not any(k["image"] == b for k in inside):
        inside.append(after[0])
    return inside if len(inside) >= 1 else keys


def is_world(scene) -> bool:
    return bool(scene.get("camera_keys"))


def is_screen(scene) -> bool:
    return not is_world(scene) and bool(scene.get("screen"))


def space_of(scene) -> str:
    if not is_world(scene):
        return SCREEN if scene.get("screen") else UNDECLARED
    if scene.get("reference") is not None:
        return f"world: the screen as it is at f{scene['reference']}"
    return "world: the one of the keys surveyed by the analyst"


def camera_at(scene, frame: int, size):
    """Camera of a scene at a frame → {"zoom", "tx", "ty", "source"}; None if no key brackets it.

    Between two keys: the zoom is interpolated on a logarithmic scale, and the world point aimed at the center of the screen in
    a straight line. A scene in screen space has by definition zoom 1 and zero offset.
    """
    if not (scene["from"] <= frame <= scene["to"]):
        return None
    keys = scene.get("camera_keys") or []
    if not keys:
        return {"zoom": 1.0, "tx": 0.0, "ty": 0.0, "source": "screen space"} if scene.get("screen") else None
    if frame < keys[0]["image"] or frame > keys[-1]["image"]:
        return None
    w, h = size
    for k0, k1 in zip(keys, keys[1:] + [keys[-1]]):
        if k0["image"] == frame:
            return {"zoom": k0["zoom"], "tx": k0["tx"], "ty": k0["ty"], "source": k0["source"]}
        if k0["image"] < frame < k1["image"]:
            u = (frame - k0["image"]) / (k1["image"] - k0["image"])
            z = math.exp(math.log(k0["zoom"]) + u * (math.log(k1["zoom"]) - math.log(k0["zoom"])))
            c0 = ((w / 2 - k0["tx"]) / k0["zoom"], (h / 2 - k0["ty"]) / k0["zoom"])
            c1 = ((w / 2 - k1["tx"]) / k1["zoom"], (h / 2 - k1["ty"]) / k1["zoom"])
            cx, cy = c0[0] + u * (c1[0] - c0[0]), c0[1] + u * (c1[1] - c0[1])
            worst = k0["source"] if k0["source"] != "measured" else k1["source"]
            return {"zoom": z, "tx": w / 2 - z * cx, "ty": h / 2 - z * cy, "source": f"interpolated between f{k0['image']} and f{k1['image']}" + ("" if worst == "measured" else f"; {worst}")}
    return None


def to_screen(box, cam):
    x, y, l, h = box
    return [cam["zoom"] * x + cam["tx"], cam["zoom"] * y + cam["ty"], cam["zoom"] * l, cam["zoom"] * h]


def to_world(box, cam):
    x, y, l, h = box
    return [(x - cam["tx"]) / cam["zoom"], (y - cam["ty"]) / cam["zoom"], l / cam["zoom"], h / cam["zoom"]]


def visibility(box, size) -> str:
    x, y, l, h = box
    w, hh = size
    if x >= w or y >= hh or x + l <= 0 or y + h <= 0:
        return "off frame"
    return "whole" if x >= 0 and y >= 0 and x + l <= w and y + h <= hh else "partial"


def coverage(scs, n_frames: int, size):
    """What is known of the camera over the whole duration: one row per range, scene by scene, then the frames outside any scene."""
    rows = []
    for s in scs:
        if not is_world(s):
            if s.get("screen"):
                rows.append({"scene": s["id"], "from": s["from"], "to": s["to"], "space": SCREEN, "camera": "no camera" + (f"; {s['camera']}" if s.get("camera") else ""), "camera_keys": 0})
            else:
                rows.append({"scene": s["id"], "from": s["from"], "to": s["to"], "space": UNDECLARED,
                             "camera": "not measured: no trajectory, no keys, no declared screen space" + (f"; {s['camera']}" if s.get("camera") else ""), "camera_keys": 0})
            continue
        keys = s["camera_keys"]
        spans = []  # (from, to, state)
        k_lo, k_hi = keys[0]["image"], keys[-1]["image"]
        if s["from"] < k_lo:
            spans.append((s["from"], min(s["to"], k_lo - 1), "no key"))
        lo, hi = max(s["from"], k_lo), min(s["to"], k_hi)
        if lo <= hi:
            inside = [k for k in keys if lo <= k["image"] <= hi]
            hand = [k["image"] for k in inside if k["source"].startswith("surveyed")]
            weak = [k["image"] for k in inside if k["source"].startswith("unreliable")]
            fr = lambda xs: ", ".join(f"f{x}" for x in xs[:6]) + (" …" if len(xs) > 6 else "")
            label = "keys surveyed by the analyst" if hand and len(hand) == len(inside) else "measured trajectory"
            if hand and len(hand) != len(inside):
                label += f", completed by the analyst at {fr(hand)}"
            if weak:
                label += f", including {len(weak)} unreliable key{'s' if len(weak) > 1 else ''} ({fr(weak)})"
            spans.append((lo, hi, label))
        if s["to"] > k_hi:
            spans.append((max(s["from"], k_hi + 1), s["to"], "no key"))
        for a, b, state in spans:
            if a > b:
                continue
            n_keys = len(keys) if not state.startswith("no key") else 0
            rows.append({"scene": s["id"], "from": a, "to": b, "space": space_of(s),
                         "camera": state + (f"; {s['camera']}" if s.get("camera") and state != "no key" else ""), "camera_keys": n_keys})
    covered = [False] * n_frames
    for s in scs:
        for f in range(max(0, s["from"]), min(n_frames - 1, s["to"]) + 1):
            covered[f] = True
    f = 0
    while f < n_frames:
        if not covered[f]:
            g = f
            while g + 1 < n_frames and not covered[g + 1]:
                g += 1
            rows.append({"scene": None, "from": f, "to": g, "space": None, "camera": "outside any scene: nothing is said about the camera", "camera_keys": 0})
            f = g
        f += 1
    return sorted(rows, key=lambda r: (r["from"], r["to"]))


def gaps(rows):
    """The ranges of the coverage where the camera is not known."""
    return [r for r in rows if r["camera"].startswith(("no key", "not measured", "outside any scene"))]


# ---------------------------------------------------------------- elements

def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _pair(v):
    return isinstance(v, (list, tuple)) and len(v) == 2 and all(_num(i) for i in v)


def geometry(node: dict):
    """(shape, box [x, y, width, height] or None, points or None) of an element; (None, None, None) if it has none."""
    r = node.get("rect")
    if isinstance(r, (list, tuple)) and len(r) == 4 and all(_num(i) for i in r):
        return "rectangle", [float(i) for i in r], None
    c = node.get("center")
    if _pair(c):
        t, d = node.get("size"), node.get("diameter")
        if _pair(t):
            return "rectangle", [c[0] - t[0] / 2, c[1] - t[1] / 2, float(t[0]), float(t[1])], None
        if _num(d):
            return "disc", [c[0] - d / 2, c[1] - d / 2, float(d), float(d)], None
        return "point", [float(c[0]), float(c[1]), 0.0, 0.0], None
    p = node.get("point")
    if _pair(p):
        return "point", [float(p[0]), float(p[1]), 0.0, 0.0], None
    pts = node.get("points")
    if isinstance(pts, (list, tuple)) and len(pts) >= 2 and all(_pair(q) for q in pts):
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        return "path", [float(min(xs)), float(min(ys)), float(max(xs) - min(xs)), float(max(ys) - min(ys))], [[float(q[0]), float(q[1])] for q in pts]
    return None, None, None


def elements(node, prefix: str = ""):
    """Flattens the elements of a scene: one per dict that carries a geometry, named by its path."""
    out = []
    if not isinstance(node, dict):
        return out
    shape, box, pts = geometry(node)
    if shape and prefix:
        details = {k: v for k, v in node.items() if k not in GEOM + ("size", "diameter", "present") and not isinstance(v, dict) and not str(k).startswith("_")}
        el = {"name": prefix, "shape": shape, "x": box[0], "y": box[1], "width": box[2], "height": box[3]}
        spans = [[int(q[0]), int(q[1])] for q in node.get("present") or [] if isinstance(q, (list, tuple)) and len(q) == 2]
        if spans:
            el["present"] = spans
        if pts:
            el["points"] = pts
        if details:
            el["details"] = details
        out.append(el)
    for k, v in node.items():
        if isinstance(v, dict) and not str(k).startswith("_"):
            out += elements(v, f"{prefix} · {k}" if prefix else str(k))
    return out


def is_present(el: dict, frame: int) -> bool:
    """Is the element displayed at this place at this frame? Yes by default; otherwise according to its `present` ranges."""
    spans = el.get("present")
    return True if not spans else any(a <= frame <= b for a, b in spans)


# ---------------------------------------------------------------- texts

def text_box_at(track: dict, frame: int):
    """Ink box [x, y, width, height] of a text track at a frame, from its frame-by-frame tracking; None if it is not there."""
    return next((box for f, box in _rows(track) if f == frame), None)


def posed_box(track: dict, a: int, b: int):
    """Median on-screen box over the range [a, b]; failing that, the one the tracking gives for its settled phase."""
    got = [box for f, box in _rows(track) if a <= f <= b]
    if len(got) >= 3:
        return [statistics.median(g[i] for g in got) for i in range(4)]
    bx = track.get("box") or {}
    return [float(bx[k]) for k in ("x", "y", "w", "h")] if all(k in bx for k in ("x", "y", "w", "h")) else None


def settled_range(track: dict):
    """(first, last) frame of the settled phase of a text: after its entry, before its exit."""
    a = (track.get("enter") or {}).get("settled_frame")
    b = (track.get("exit") or {}).get("start_frame")
    a = track.get("first_frame") if a is None else a
    b = track.get("last_frame") if b is None else b - 1
    return (int(a), int(b)) if a is not None and b is not None and a <= b else (track.get("first_frame"), track.get("last_frame"))


def _rows(track: dict):
    cols = track.get("path_columns") or ["frame", "x", "y", "w", "h", "opacity"]
    try:
        i_f, i_x, i_y, i_w, i_h = (cols.index(c) for c in ("frame", "x", "y", "w", "h"))
    except ValueError:
        return []
    return [(int(r[i_f]), [float(r[i_x]), float(r[i_y]), float(r[i_w]), float(r[i_h])]) for r in track.get("path") or []]


def posed_range(track: dict, scene=None, size=None):
    """(first, last) frame where the text is really settled.

    The tracking dates the end of the entry and the start of the exit; but a text can still move between the two (pushed
    by another one, catching up with its place). Starting from this range, the median box is taken, then each end is
    tightened as long as the box is far from it. In a scene with a camera, the comparison is made in the world.
    """
    a, b = settled_range(track)
    if a is None or b is None:
        return a, b
    world = scene is not None and is_world(scene) and size is not None
    got = []
    for f, box in _rows(track):
        if not (a <= f <= b):
            continue
        if world:
            cam = camera_at(scene, f, size)
            if not cam:
                continue
            box = to_world(box, cam)
        got.append((f, box))
    if len(got) < 4:
        return a, b
    med = [statistics.median(g[1][i] for g in got) for i in range(4)]
    tol = FIXED + 0.02 * max(med[2], med[3])
    near = lambda box: math.hypot(box[0] + box[2] / 2 - med[0] - med[2] / 2, box[1] + box[3] / 2 - med[1] - med[3] / 2) <= tol
    i, j = 0, len(got) - 1
    while i < j and not near(got[i][1]):
        i += 1
    while j > i and not near(got[j][1]):
        j -= 1
    if j - i + 1 < max(3, len(got) // 4):  # a track too noisy to be tightened: the tracking range is kept
        return a, b
    return got[i][0], got[j][0]


def text_in_world(track: dict, scene, size):
    """Box of a text in the world of its scene: median, over its settled phase, of its on-screen box brought back by the camera.

    → {"box", "dispersion", "p75", "max_gap", "images", "fixed"} or None. The dispersion is the median distance
    from the center to this box, in world pixels; "p75", the distance under which three quarters of the frames
    fall. When both are small, the text is fixed in the world and the box is reliable, even if a few frames
    are outliers (motion blur, masked text, nearby copy of the same text). Otherwise the text moves in the world,
    changes width, or the tracking is disturbed: the box is worth no more than a hint.
    """
    a, b = posed_range(track, scene, size)
    if a is None:
        return None
    got = []
    for f, box in _rows(track):
        if not (a <= f <= b):
            continue
        cam = camera_at(scene, f, size)
        if cam:
            got.append(to_world(box, cam))
    if not got:
        return None
    med = [statistics.median(g[i] for g in got) for i in range(4)]
    cx, cy = med[0] + med[2] / 2, med[1] + med[3] / 2
    dist = sorted(math.hypot(g[0] + g[2] / 2 - cx, g[1] + g[3] / 2 - cy) for g in got)
    disp, q3 = statistics.median(dist), dist[min(len(dist) - 1, int(0.75 * len(dist)))]
    return {"box": med, "dispersion": disp, "p75": q3, "max_gap": dist[-1], "images": len(got), "fixed": disp <= FIXED and q3 <= 3 * FIXED}


def scene_of(scs, a: int, b: int):
    """The scene that best covers the frame range [a, b]."""
    best, most = None, 0
    for s in scs:
        n = min(b, s["to"]) - max(a, s["from"]) + 1
        if n > most:
            best, most = s, n
    return best
