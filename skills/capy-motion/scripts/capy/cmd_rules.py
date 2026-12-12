"""`capy rules`: the construction rules of a video, drawn from all its surveyed tableaux.

A card says what is in a tableau, its drawing gives the outlines. Neither says how to draw *in this style*: an agent
given three model drawings copies their overlay and scale, not their manner. This command rereads every surveyed
tableau and draws out what repeats:

1. shading: for a base tint, the tint of its shadow shape and that of its light shape, and on which side they sit;
2. overlay: the dimensions of labels, banners, pedestals (height, radius, letter height, margins, tints);
3. templates: for each family of tableaux, where each role sits in the frame;
4. detail density: how many shapes and tones for a character, an object, a tree, depending on its size;
5. shape vocabulary: the share of discs, pills, free shapes, the radii and thicknesses;
6. sheets per role: the elements of the same role side by side, at their original pixels.

Everything is measured on the shapes of the cards (`capy layers`); nothing is judged. The role of an element is the one the
analyst wrote in the survey (`"role"`), otherwise it is guessed from its name: the output says so.
"""
from __future__ import annotations

import math
import re
import unicodedata
from pathlib import Path

from .common import Workdir, add_workdir, die, hex_of, load_json, rgb_of_hex, save_image, save_json

# role → words of an element's name (lowercase, unaccented, singular; plurals in -es and irregular plurals are listed as such,
# since only a final s or x is stripped). The order matters: the first role that recognizes a word wins.
ROLES = [
    ("label", "label sub-label sublabel tag marker legend caption pennant"),
    ("banner", "banner streamer ribbon"),
    ("pedestal", "pedestal plinth socle"),
    ("frame", "frame margin border page"),
    ("text", "text title subtitle overline word inscription letter"),
    ("medallion", "medallion ring thumbnail vignette"),
    ("shadow", "shadow"),
    ("light", "halo glow sun moon ray flame fire hearth star lantern torch torches"),
    ("character", "character woman women man men walker inhabitant villager child children girl boy scribe fisherman fishermen shepherdess hunter warrior "
                  "gatherer harvester reaper ploughman plowman blacksmith smith explorer porter bearer family families silhouette passenger dancer "
                  "head torso arm hand leg face hair body loincloth"),
    ("animal", "goat sheep ox oxen bird fish dog cow horse vulture feline snake herd cattle livestock"),
    ("vegetation", "bush bushes shrub tree leaf leaves plant tuft clump grove palm flower forest trunk branch branches corn maize wheat wheat-ear reed hedge grass grasses "
                   "vegetable-garden field"),
    ("building", "house wall tent pillar temple ziggurat roof enclosure building hut village door ladder oven palisade fence scaffold scaffolding"),
    ("background", "sky skies background cloud swarm veil"),
    ("relief", "hill mountain rock cliff dune glacier relief island coast"),
    ("ground", "ground soil earth sand beach beaches sea water path plain ice lake river snow shore foam ripple"),
]
_WORDS = [(role, set(words.split())) for role, words in ROLES]
ROLE_NAMES = [r for r, _ in ROLES] + ["object", "overlay"]


def _plain(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(ch) != "Mn")


def role_of(element: dict, layer: str) -> tuple[str, bool]:
    """Role of an element → (role, written by the analyst?). Without a written role, it is read from its name."""
    r = _plain(element.get("role") or "")
    for name in ROLE_NAMES:
        if r and _plain(name) == r:
            return name, True
    toks = [t for t in re.split(r"[^a-z-]+", _plain(element.get("name", ""))) if t]
    for tok in toks:                                  # the first recognized word, in the order of the name: "label of the pedestal" is a label
        base = {tok, tok[:-1] if tok.endswith(("s", "x")) else tok}
        for role, words in _WORDS:
            if base & words:
                return role, False
    return ("overlay" if "overlay" in _plain(layer) else "object"), False


def register(sub):
    p = sub.add_parser("rules", help="the construction rules of a video, drawn from its surveyed tableaux: shading, overlay, templates, detail density, "
                                     "shapes, sheets per role → tableaux/rules/")
    add_workdir(p)
    p.add_argument("--min", type=int, default=3, help="number of examples from which a rule is stated (default 3)")
    p.add_argument("--no-sheets", action="store_true", help="does not assemble the sheets per role")
    p.set_defaults(func=cmd_rules)


def _lab(hexa, cache={}):
    import cv2
    import numpy as np

    if hexa not in cache:
        cache[hexa] = cv2.cvtColor(np.array([[rgb_of_hex(hexa)[::-1]]], np.uint8).astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)[0, 0].astype(float)
    return cache[hexa]


def _lch(hexa):
    L, a, b = _lab(hexa)
    return float(L), float(math.hypot(a, b)), float(math.degrees(math.atan2(b, a)) % 360)


def _stat(vals, digits=1):
    """Median and quartiles of a list, or None."""
    import numpy as np

    if not vals:
        return None
    q1, med, q3 = (float(v) for v in np.percentile(vals, [25, 50, 75]))
    return {"median": round(med, digits), "q1": round(q1, digits), "q3": round(q3, digits), "n": len(vals)}


def _cluster(counter: dict, gap: float = 6.0):
    """Merges the tints less than `gap` (ΔE) apart, the heaviest one giving its name → [(tint, weight, members)]."""
    import numpy as np

    out = []
    for hexa, wgt in sorted(counter.items(), key=lambda kv: -kv[1]):
        c = _lab(hexa)
        for e in out:
            if float(np.linalg.norm(c - e[3])) <= gap:
                e[1] += wgt
                e[2].append(hexa)
                break
        else:
            out.append([hexa, wgt, [hexa], c])
    return [(e[0], e[1], e[2]) for e in sorted(out, key=lambda e: -e[1])]


def _top(counter: dict, n=5):
    tot = sum(counter.values()) or 1
    return [{"tint": k, "share": round(v / tot, 3)} for k, v, _ in _cluster(counter)[:n]]


SECTORS = ["right", "bottom right", "bottom", "bottom left", "left", "top left", "top", "top right"]


def _shading(ids, R):
    """Pairs (support, shape laid tone on tone) of an element → list of dicts."""
    out = []
    for rid in ids:
        r = R[rid]
        if r["area_px"] < 60:
            continue
        cand = r.get("on") if r.get("on") in ids else next((j for j in r.get("neighbors", []) if j in ids), None)
        if cand is None:
            continue
        c = R[cand]
        if c["area_px"] <= r["area_px"]:
            continue
        Lr, Cr, hr = _lch(r["fill"])
        Lc, Cc, hc = _lch(c["fill"])
        dh = ((hr - hc + 180) % 360) - 180
        dL = Lr - Lc
        if not ((min(Cr, Cc) < 8 or abs(dh) <= 30) and 3 <= abs(dL) <= 32 and abs(Cr - Cc) <= 28):
            continue
        vx, vy = (r["cx"] - c["cx"]) / max(c["w"] / 2, 1), (r["cy"] - c["cy"]) / max(c["h"] / 2, 1)
        sect = int(((math.degrees(math.atan2(vy, vx)) + 22.5) % 360) // 45) if math.hypot(vx, vy) >= 0.15 else None
        out.append({"support": cand, "shape": rid, "base": c["fill"], "tint": r["fill"], "dL": round(dL, 1), "dC": round(Cr - Cc, 1),
                    "dh": round(dh if min(Cr, Cc) >= 8 else 0.0, 1), "share": round(r["area_px"] / (r["area_px"] + c["area_px"]), 3), "sector": sect,
                    "area": r["area_px"]})
    return out


def _tip(c: dict) -> str:
    """The tip or stem of an overlay piece, or its two tips, in one table cell."""
    if c.get("appendage"):
        a = c["appendage"]
        return f"{a['kind']} {'at the ' if a['side'] in ('top', 'bottom') else 'on the '}{a['side']}, {a['width']} × {a['length']}"
    if c.get("tips"):
        t = c["tips"]
        return f"{len(t['sides'])} tip{'s' if len(t['sides']) > 1 else ''} of {t['length']} ({', '.join(t['sides'])})"
    return "—"


def _overlay_dims(el, ids, R, w, h):
    """Dimensions of an overlay element: its largest shape, the letters laid on it."""
    import numpy as np

    regs = sorted((R[i] for i in ids), key=lambda r: -r["area_px"])
    if not regs:
        return None
    m = regs[0]
    lm = _lab(m["fill"])
    letters = [r for r in regs[1:] if m["x"] - 2 <= r["x"] and r["x"] + r["w"] <= m["x"] + m["w"] + 2 and m["y"] - 2 <= r["y"] and r["y"] + r["h"] <= m["y"] + m["h"] + 2
               and float(np.linalg.norm(_lab(r["fill"]) - lm)) >= 25 and 6 <= r["h"] <= 0.9 * m["h"] and r["area_px"] >= 20]
    bx, by, bw_, bh_ = m.get("body") or [m["x"], m["y"], m["w"], m["h"]]     # the body, without the tip or stem sticking out of it
    app, tips = m.get("appendage"), m.get("tips")
    kind = (m.get("shape") or "") + (f" + {app['kind']}" if app else "")
    d = {"width": bw_, "height": bh_, "radius": m.get("corner_radius_px"), "silhouette": kind or None, "tint": m["fill"],
         "center_pct": [round(100 * (bx + bw_ / 2) / w, 1), round(100 * (by + bh_ / 2) / h, 1)], "letters": len(letters)}
    if app:
        d["appendage"] = {"kind": app["kind"], "side": app["side"], "width": app["w"], "length": app["len"]}
    if tips:
        d["tips"] = {"sides": tips["sides"], "length": tips["len"]}
    if len(letters) >= 3:
        hs = sorted(r["h"] for r in letters)
        x0, x1 = min(r["x"] for r in letters), max(r["x"] + r["w"] for r in letters)
        y0, y1 = min(r["y"] for r in letters), max(r["y"] + r["h"] for r in letters)
        cols = {}
        for r in letters:
            cols[r["fill"]] = cols.get(r["fill"], 0) + r["area_px"]
        d.update({"cap_height": int(np.percentile(hs, 90)), "median_letter_height": int(np.median(hs)),
                  "side_margin": round(((x0 - bx) + (bx + bw_ - x1)) / 2, 1), "vertical_margin": round(((y0 - by) + (by + bh_ - y1)) / 2, 1),
                  "text_tint": max(cols, key=cols.get)})
    return d


def cmd_rules(args):
    import cv2
    import numpy as np

    from .common import make_sheet

    wd = Workdir(args.workdir)
    idx_path = wd.root / "notes" / "tableaux" / "index.json"
    tdir = wd.root / "tableaux"
    cards = []
    if idx_path.exists():
        for t in load_json(idx_path).get("tableaux", []):
            if t.get("status") == "surveyed" and t.get("card"):
                fp = wd.root / t["card"].replace("CARD.md", "card.json")
                if fp.exists():
                    cards.append((fp.parent, load_json(fp)))
    else:                                                       # no list: every card in the folder
        cards = [(fp.parent, load_json(fp)) for fp in sorted(tdir.glob("*/card.json"))] if tdir.exists() else []
    if not cards:
        die("no surveyed tableau: run `capy layers` on at least one survey first")
    old = [d.name for d, f in cards if not any("shape_ids" in e for c in f["layers"] for e in c["elements"] if not e.get("empty"))]
    if old:
        die(f"{len(old)} card(s) from before the update do not give the shapes of their elements ({', '.join(old[:4])}…): run `capy layers <folder> --all` again")

    mn = args.min
    pairs, hab, dens, shapes_all, gab, tableaux = [], {}, {}, [], {}, []
    mot, mot_tabs = {}, {"measured": 0, "global_motion": 0, "real_camera": 0, "fixed_background": 0}
    guessed = total_el = 0
    sheets = {}
    for tpath, f in cards:
        w, h = f["size"]
        jp = wd.root / (f.get("files") or {}).get("shapes", "")
        if not jp.is_file():
            continue
        R = {r["id"]: r for r in load_json(jp)["regions"]}
        merged = set((f.get("drawing") or {}).get("merged_shapes", []))
        fam = re.split(r"[(,/]", _plain(f.get("family") or "no family"))[0].strip()
        t_el, t_pairs = [], []
        for c in f["layers"]:
            for e in c["elements"]:
                if e.get("empty"):
                    continue
                total_el += 1
                role, written = role_of(e, c["name"])
                guessed += not written
                ids = set(e["shape_ids"]) - merged
                ids = {i for i in ids if i in R}
                if not ids:
                    continue
                ps = _shading(ids, R)
                for p in ps:
                    p.update({"role": role, "tableau": tpath.name, "element": e["name"]})
                pairs += ps
                t_pairs += ps
                bx = e["box"]
                n_tones = e.get("tone_count") or 0
                dens.setdefault(role, []).append({"shapes": len(ids), "tones": n_tones, "height": bx[3], "width": bx[2], "tableau": tpath.name, "element": e["name"],
                                                  "height_pct": round(100 * bx[3] / h, 1), "layer": c["name"]})
                gab.setdefault(fam, {}).setdefault(tpath.name, {}).setdefault(role, []).append(
                    [100 * bx[0] / w, 100 * bx[1] / h, 100 * (bx[0] + bx[2]) / w, 100 * (bx[1] + bx[3]) / h, e.get("share_of_frame", 0), re.split(r"[(]", _plain(c["name"]))[0].strip()])
                if role in ("label", "banner", "pedestal"):
                    d = _overlay_dims(e, ids, R, w, h)
                    if d:
                        d.update({"tableau": tpath.name, "element": e["name"]})
                        hab.setdefault(role, []).append(d)
                for i in ids:
                    r = R[i]
                    if r["area_px"] >= 60:
                        shapes_all.append((role, r.get("shape") or "unclassified", r["w"], r["h"], r["area_px"], r.get("corner_radius_px") or 0.0, bx[3]))
                if e.get("detail") and (tpath / e["detail"]).is_file():
                    sheets.setdefault(role, []).append((bx[2] * bx[3], tpath / e["detail"], f"{tpath.name.split('-')[0]} {e['name'][:17]} · {bx[3]} px · {len(ids)} s, {n_tones} t"))
                t_el.append({"element": e["name"], "role": role, "role_written": written, "shapes": len(ids)})
        # what moves (`capy pieces`): per role, how an element enters, exits, lives, and what it is held by
        mvp = tpath / "motion.json"
        if mvp.is_file():
            mv = load_json(mvp)
            mot_tabs["measured"] += 1
            dec_ = mv.get("scenery") or {}
            mot_tabs["global_motion"] += bool(dec_.get("moves"))
            mot_tabs["real_camera"] += bool(dec_.get("real_camera"))
            mot_tabs["fixed_background"] += bool(dec_.get("moves")) and bool(dec_.get("background_fixed_on_screen")) and not dec_.get("real_camera")
            roles_ = {e["name"]: role_of(e, c["name"])[0] for c in f["layers"] for e in c["elements"] if not e.get("empty")}
            for me in mv.get("elements", []):
                d_ = mot.setdefault(roles_.get(me["name"], "other"), {"elements": 0, "screen": 0, "fixed": 0, "moving": 0, "unmeasured": 0, "entries": [], "exits": [], "pieces": []})
                d_["elements"] += 1
                d_["screen"] += me.get("attachment") == "screen" and me.get("attachment_sure") is not False
                g_ = (me.get("life") or {}).get("gesture")
                d_["fixed"] += g_ == "fixed"
                d_["unmeasured"] += g_ in ("not tracked", "camera", None)
                d_["moving"] += bool((me.get("life") or {}).get("pieces"))
                # under a real camera, an element that slides into the frame or is uncovered in it is often revealed by the camera: then only the gestures
                # read on the shape itself, in its place, are counted (it grows, opens, fades in, changes tint), and no moving piece
                cam_ = bool(dec_.get("real_camera"))
                for key, lst in (("entry", "entries"), ("exit", "exits")):
                    if me.get(key) and me[key].get("gesture") != "unknown" and (not cam_ or me[key]["gesture"] in ("scale", "width", "height", "fade", "tint")):
                        d_[lst].append(me[key] | {"tableau": tpath.name, "element": me["name"]})
                for pc in ((me.get("life") or {}).get("pieces", []) if not cam_ else []):
                    if pc.get("share_of_element", 0) >= 0.2 and pc["gesture"] not in ("quivers", "not tracked"):
                        d_["pieces"].append({k: v for k, v in pc.items() if k != "shapes"} | {"tableau": tpath.name, "element": me["name"]})
        # the shading of the tableau, element by element: for each base tint, its most widespread shadow and light
        trios = {}
        for p in t_pairs:
            k = (p["element"], p["base"])
            d = trios.setdefault(k, {"element": p["element"], "base": p["base"], "shadow": {}, "light": {}})
            side = d["shadow" if p["dL"] < 0 else "light"]
            side[p["tint"]] = side.get(p["tint"], 0) + p["area"]
        tableaux.append({"tableau": tpath.name, "image": f.get("image"), "family": f.get("family"), "elements": t_el,
                         "shading": [{"element": d["element"], "base": d["base"], "shadow": max(d["shadow"], key=d["shadow"].get) if d["shadow"] else None,
                                      "light": max(d["light"], key=d["light"].get) if d["light"] else None} for d in trios.values()]})

    # 1. shading
    def tone(sel):
        sh, li = [p for p in sel if p["dL"] < 0], [p for p in sel if p["dL"] > 0]
        d = {"pairs": len(sel), "shadows": len(sh), "lights": len(li)}
        for name, ps in (("shadow", sh), ("light", li)):
            if len(ps) >= mn:
                sect = [p["sector"] for p in ps if p["sector"] is not None]
                hist = np.bincount(sect, minlength=8) if sect else np.zeros(8, int)
                d[name] = {"lightness": _stat([p["dL"] for p in ps]), "saturation": _stat([p["dC"] for p in ps]), "hue_deg": _stat([p["dh"] for p in ps]),
                           "material_share": _stat([100 * p["share"] for p in ps]),
                           "side": {SECTORS[k]: round(float(hist[k]) / max(1, len(sect)), 3) for k in range(8)} if sect else None}
        return d

    shading = {"overall": tone(pairs), "by_role": {role: tone([p for p in pairs if p["role"] == role]) for role in ROLE_NAMES
                                                   if sum(1 for p in pairs if p["role"] == role) >= max(100, 3 * mn)}}
    # the materials: for each base tint that recurs, its most widespread shadow tint and light tint
    materials = {}
    for role in ROLE_NAMES:
        sel = [p for p in pairs if p["role"] == role]
        if len(sel) < 3 * mn:
            continue
        bases = {}
        for p in sel:
            bases[p["base"]] = bases.get(p["base"], 0) + p["area"]
        rows = []
        for base, _wgt, members in _cluster(bases)[:40]:
            mine = [p for p in sel if p["base"] in set(members)]
            tabs = {p["tableau"] for p in mine}
            if len(tabs) < mn:
                continue
            row = {"base": base, "tableaux": len(tabs), "pairs": len(mine)}
            for key, ps in (("shadow", [p for p in mine if p["dL"] < 0]), ("light", [p for p in mine if p["dL"] > 0])):
                cnt = {}
                for p in ps:
                    cnt[p["tint"]] = cnt.get(p["tint"], 0) + p["area"]
                if cnt:
                    best = _cluster(cnt)[0][0]
                    row[key] = {"tint": best, "dL": round(float(_lab(best)[0] - _lab(base)[0]), 1)}
            if "shadow" in row or "light" in row:
                rows.append(row)
        if rows:
            materials[role] = sorted(rows, key=lambda r: -r["tableaux"])[:8]
    shading["materials"] = materials

    # 2. overlay
    overlay = {}
    for role, items in hab.items():
        if len(items) < mn:
            continue
        with_txt = [d for d in items if d.get("cap_height")]
        tints, txt = {}, {}
        for d in items:
            tints[d["tint"]] = tints.get(d["tint"], 0) + 1
            if d.get("text_tint"):
                txt[d["text_tint"]] = txt.get(d["text_tint"], 0) + 1
        overlay[role] = {"examples": len(items), "height": _stat([d["height"] for d in items], 0), "width": _stat([d["width"] for d in items], 0),
                         "radius": _stat([d["radius"] for d in items if d.get("radius") is not None]),
                         "silhouettes": {k: sum(1 for d in items if d["silhouette"] == k) for k in sorted({d["silhouette"] for d in items if d["silhouette"]})},
                         "cap_height": _stat([d["cap_height"] for d in with_txt], 0),
                         "cap_over_height": _stat([d["cap_height"] / d["height"] for d in with_txt], 2),
                         "side_margin": _stat([d["side_margin"] for d in with_txt]), "vertical_margin": _stat([d["vertical_margin"] for d in with_txt]),
                         "center_y_pct": _stat([d["center_pct"][1] for d in items]), "tints": _top(tints), "text_tints": _top(txt, 3),
                         "by_kind": {}, "cases": sorted(items, key=lambda d: (d["tableau"], d["center_pct"][0]))}
        # a median that mixes a thumbnail label and a map marker holds for neither of them: the same measurement, per silhouette
        for sil_ in sorted({d["silhouette"] for d in items if d["silhouette"]}):
            sel = [d for d in items if d["silhouette"] == sil_]
            if len(sel) < mn:
                continue
            wt = [d for d in sel if d.get("cap_height")]
            overlay[role]["by_kind"][sil_] = {"examples": len(sel), "height": _stat([d["height"] for d in sel], 0), "width": _stat([d["width"] for d in sel], 0),
                                              "radius": _stat([d["radius"] for d in sel if d.get("radius") is not None]),
                                              "cap_height": _stat([d["cap_height"] for d in wt], 0),
                                              "cap_over_height": _stat([d["cap_height"] / d["height"] for d in wt], 2),
                                              "side_margin": _stat([d["side_margin"] for d in wt])}

    # 3. templates per family
    templates = {}
    for fam, tabs in gab.items():
        if len(tabs) < mn:
            continue
        rows = {}
        for role in ROLE_NAMES:
            per = [v[role] for v in tabs.values() if role in v]
            if len(per) < max(2, math.ceil(0.4 * len(tabs))):
                continue
            # the overall box of the role in each tableau (a character surveyed as three elements makes only one), and its most frequent layer
            uni = [[min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b)] for b in per]
            layers = {}
            for b in per:
                for x in b:
                    layers[x[5]] = layers.get(x[5], 0) + 1
            med = [float(np.median([u[k] for u in uni])) for k in range(4)]
            rows[role] = {"present_in": len(per), "count": _stat([len(b) for b in per], 0), "layer": max(layers, key=layers.get),
                          "box_pct": [round(med[0], 1), round(med[1], 1), round(med[2] - med[0], 1), round(med[3] - med[1], 1)],
                          "share_of_frame_pct": round(float(np.median([100 * sum(x[4] for x in b) for b in per])), 1)}
        if rows:
            templates[fam] = {"tableaux": len(tabs), "examples": sorted(tabs)[:4], "roles": rows}

    # 4. detail density
    classes = [("under 120 px", 0, 120), ("120 to 300 px", 120, 300), ("300 to 600 px", 300, 600), ("600 px and over", 600, 10 ** 6)]
    density = {}
    for role, items in dens.items():
        if len(items) < mn:
            continue
        d = {"elements": len(items), "shapes": _stat([x["shapes"] for x in items], 0), "tones": _stat([x["tones"] for x in items], 0),
             "height": _stat([x["height"] for x in items], 0), "by_size": {}}
        for name, a, b in classes:
            sel = [x for x in items if a <= x["height"] < b]
            if len(sel) >= mn:
                d["by_size"][name] = {"elements": len(sel), "shapes": _stat([x["shapes"] for x in sel], 0), "tones": _stat([x["tones"] for x in sel], 0)}
        density[role] = d

    # 5. shape vocabulary
    n_sh = len(shapes_all) or 1
    sil = {}
    for _, s, *_r in shapes_all:
        sil[s] = sil.get(s, 0) + 1
    rr = [(min(w_, h_), rad) for _, s, w_, h_, _, rad, _ in shapes_all if s == "rounded rectangle" and rad > 0]
    tubes = [(role, min(w_, h_), eh) for role, s, w_, h_, _, _, eh in shapes_all if s == "pill"]
    shapes = {"measured_shapes": len(shapes_all), "silhouettes": {k: round(v / n_sh, 3) for k, v in sorted(sil.items(), key=lambda kv: -kv[1])},
              "disc_diameter": _stat([w_ for _, s, w_, h_, _, _, _ in shapes_all if s == "disc"], 0),
              "rounded_rect_radius": _stat([rad for _, rad in rr]), "rounded_rect_radius_over_short_side": _stat([rad / m for m, rad in rr if m > 0], 2),
              "pill_thickness": _stat([t for _, t, _ in tubes], 0),
              "pill_thickness_over_character_height": _stat([t / eh for role, t, eh in tubes if role == "character" and eh > 0], 3)}

    # 7. motion: per role, the entry and exit gestures, what lives, what is held by the screen
    def gestures(items):
        by = {}
        for t in items:
            by.setdefault(t["gesture"], []).append(t)
        rows = {}
        for g_, ts in sorted(by.items(), key=lambda kv: -len(kv[1])):
            anc = {}
            for t in ts:
                a_ = t.get("anchor")
                parts = [x for x in (a_ if isinstance(a_, list) else [a_]) if x]
                a_ = "—" if not parts else (" ".join(x for x in parts if x != "center") or "center")
                anc[a_] = anc.get(a_, 0) + 1
            over = [t["overshoot"] for t in ts if t.get("overshoot")]
            rows[g_] = {"cases": len(ts), "images": _stat([t["images"] for t in ts], 0), "frames_until_stop": _stat([(t.get("in_place") or t["to"]) - t["from"] for t in ts], 0), "start_size": _stat([t["from_size"] for t in ts if t.get("from_size") is not None], 2),
                        "overshoot": _stat(over, 2), "overshoot_share": round(len(over) / len(ts), 2) if g_ == "scale" else None,
                        "distance_px": _stat([math.hypot(*t["from_offset"]) for t in ts if t.get("from_offset")], 0), "anchors": dict(sorted(anc.items(), key=lambda kv: -kv[1])[:3]),
                        "examples": [{"tableau": t["tableau"], "element": t["element"], "from": t["from"], "to": t["to"]} for t in sorted(ts, key=lambda t: t["tableau"])[:6]]}
            # the typical curve: the median, frame by frame from the first visible frame, of the surveyed curves; split by whether the piece clearly overshoots its size or not
            cs = [t["curve"]["values"] for t in ts if (t.get("curve") or {}).get("values")]
            types = []
            for label, grp in (("clearly overshoots its size (8% or more)", [c for c in cs if max(c) >= 1.08]), ("overshoots little or not at all", [c for c in cs if max(c) < 1.08])):
                if len(grp) >= 2:
                    med = []
                    for i in range(min(60, max(len(c) for c in grp))):          # a shorter curve has already settled: it counts as 1 after that
                        med.append(round(float(np.median([c[i] if i < len(c) else 1.0 for c in grp])), 2))
                    while len(med) > 3 and abs(med[-1] - 1) <= 0.015 and abs(med[-2] - 1) <= 0.015:
                        med.pop()
                    types.append({"kind": label, "cases": len(grp), "values": med, "peak": round(float(np.median([max(c) for c in grp])), 2)})
            rows[g_]["curve_types"] = types
        return rows

    motion = None
    if mot_tabs["measured"]:
        by_role = {}
        for role, d_ in sorted(mot.items(), key=lambda kv: -kv[1]["elements"]):
            life = {}
            for pc in d_["pieces"]:
                life.setdefault(pc["gesture"], []).append(pc)
            by_role[role] = {"elements": d_["elements"], "on_screen": int(d_["screen"]), "fixed": int(d_["fixed"]), "with_moving_piece": int(d_["moving"]),
                             "unmeasured": int(d_["unmeasured"]), "entries": gestures(d_["entries"]), "exits": gestures(d_["exits"]),
                             "moving_pieces": {g_: {"cases": len(ps), "period_frames": _stat([p_["period_frames"] for p_ in ps if p_.get("period_frames")], 0),
                                                    "angle_deg": _stat([p_["angle_deg"] for p_ in ps if p_.get("angle_deg")], 0),
                                                    "amplitude_px": _stat([p_["amplitude_px"] for p_ in ps if p_.get("amplitude_px")], 0),
                                                    "examples": [{"tableau": p_["tableau"], "element": p_["element"]} for p_ in ps[:5]]}
                                               for g_, ps in sorted(life.items(), key=lambda kv: -len(kv[1]))}}
        motion = {"fps": round(wd.fps, 2), "tableaux": mot_tabs, "by_role": by_role}

    out_dir = wd.sub("tableaux") / "rules"
    out_dir.mkdir(parents=True, exist_ok=True)
    # 6. sheets per role
    role_sheets = {}
    if not args.no_sheets:
        for old_png in out_dir.glob("sheet_*.png"):
            old_png.unlink()
        for role, items in sheets.items():
            if len(items) < mn or role in ("background", "ground", "shadow", "frame", "overlay"):
                continue
            items = sorted(items, key=lambda x: -x[0])
            # from the largest to the smallest; above 48 elements, one in k to cover every size
            pick = items[::max(1, math.ceil(len(items) / 48))][:48]
            files = []
            for k in range(0, len(pick), 24):
                tiles = []
                for _, pth, lab in pick[k:k + 24]:
                    im = cv2.imread(str(pth))
                    if im is None:
                        continue
                    z = min(320 / im.shape[1], 320 / im.shape[0])
                    im = cv2.resize(im, (max(1, int(im.shape[1] * z)), max(1, int(im.shape[0] * z))), interpolation=cv2.INTER_AREA if z < 1 else cv2.INTER_LANCZOS4)
                    box = np.full((320, 320, 3), 16, np.uint8)
                    oy, ox = (320 - im.shape[0]) // 2, (320 - im.shape[1]) // 2
                    box[oy:oy + im.shape[0], ox:ox + im.shape[1]] = im
                    tiles.append((box, lab))
                if not tiles:
                    continue
                sheet = make_sheet([t for t, _ in tiles], labels=[lab for _, lab in tiles], cols=6, tile_w=320,
                                   title=f"Role \"{role}\", sheet {k // 24 + 1}: from the largest to the smallest ({len(items)} elements in total; original pixels, the rest dimmed)")
                name = f"sheet_{_plain(role)}_{k // 24 + 1}.png"
                save_image(out_dir / name, sheet)
                files.append(name)
            if files:
                role_sheets[role] = {"files": files, "shown": len(pick), "total": len(items)}

    rules = {"tableaux": len(cards), "elements": total_el, "guessed_roles": guessed, "threshold": mn,
             "roles": {role: len(v) for role, v in sorted(dens.items(), key=lambda kv: -len(kv[1]))},
             "shading": shading, "overlay": overlay, "templates": templates, "density": density, "shapes": shapes, "sheets": role_sheets,
             "motion": motion, "by_tableau": tableaux}
    save_json(out_dir / "rules.json", rules)
    (out_dir / "RULES.md").write_text(_rules_md(rules), encoding="utf-8")
    e = shading["overall"]
    print(f"{len(cards)} tableaux, {total_el} elements ({guessed} roles guessed from the name) · {e['pairs']} tone-on-tone pairs ({e['shadows']} shadows, {e['lights']} lights) · "
          f"overlay: {', '.join(f'{k} ({v['examples']})' for k, v in overlay.items()) or 'none'} · {len(templates)} template(s) · {len(role_sheets)} sheet(s)"
          + (f" · motion measured on {mot_tabs['measured']} tableau(x)" if motion else " · motion: no tableau measured (`capy pieces --all`)"))
    print(f"→ {out_dir / 'RULES.md'} · rules.json" + (" · sheet_*.png" if role_sheets else ""))
    return 0


def _fmt(s, unit=""):
    """median [first quartile – third quartile]"""
    if not s:
        return "—"
    f = (lambda v: f"{v:g}")
    return f"{f(s['median'])}{unit} [{f(s['q1'])} – {f(s['q3'])}]"


def _rules_md(g: dict, package: bool = False) -> str:
    """The rules document. `package`: the version that goes into an export package (it refers only to what the package contains)."""
    L = ["# Construction rules", "",
         f"Drawn from {g['tableaux']} surveyed tableaux ({g['elements']} elements). This document says what repeats in the video: it is for drawing a new tableau "
         "in the same style, where a card and its drawing give only one tableau. These are measurements, not judgments.", "",
         f"**Reading a number.** \"13 [4 – 25]\": the median, then the first and the third quartile; the \"cases\" column says over how many examples. "
         f"A rule is stated only from {g['threshold']} examples.", "",
         "**Using it.** To draw an element: (1) find its role; (2) open the sheet of this role and look at how they are made; (3) take from "
         "section 4 the number of shapes and tones that goes with its size on screen; (4) take its tints from section 1 (a base, its shadow shape, its light "
         "shape); (5) for a label, a banner, a pedestal, take the dimensions from section 2; (6) place it according to the template of its family, section 3.", ""]
    if g["guessed_roles"]:
        L += [f"**Roles.** The role of {g['guessed_roles']} elements out of {g['elements']} is guessed from their name, since the survey does not write it: a rule per role is worth what these names are worth.", ""]
    L += ["Roles found: " + ", ".join(f"{k} ({v})" for k, v in g["roles"].items()) + ".", ""]

    # 1. shading
    mo = g["shading"]
    L += ["## 1. Shading: a base tint, its shadow shape, its light shape", "",
          "Volume comes from a darker or lighter shape, of the same material, laid on the base or stuck to it: two flats with a sharp edge, without gradient or outline. "
          "Lightness in L* points (0 black, 100 white), saturation in chroma points, hue in degrees; a gap is that of the shape relative to its base.", "",
          "| Role | Shape | Lightness | Saturation | Hue | Share of the material (%) | Side where it sits | Cases |", "|---|---|---|---|---|---|---|---|"]

    def tone_rows(name, d):
        rows = []
        for key, label in (("shadow", "shadow"), ("light", "light")):
            t = d.get(key)
            if not t:
                continue
            side = sorted((t.get("side") or {}).items(), key=lambda kv: -kv[1])
            where = f"{side[0][0]} ({100 * side[0][1]:.0f}%)" if side and side[0][1] >= 0.25 else "no side dominates"
            rows.append(f"| {name} | {label} | {_fmt(t['lightness'])} | {_fmt(t['saturation'])} | {_fmt(t['hue_deg'], '°')} | {_fmt(t['material_share'])} | {where} | {t['lightness']['n']} |")
        return rows

    L += tone_rows("**all**", mo["overall"])
    for role, d in sorted(mo["by_role"].items(), key=lambda kv: -kv[1]["pairs"]):
        L += tone_rows(role, d)
    e = mo["overall"]
    L += ["", f"{e['pairs']} pairs surveyed: {e['shadows']} shadow shapes, {e['lights']} light shapes.", ""]
    if mo.get("materials"):
        L += ["**The recurring materials.** For each base tint seen in several tableaux, its most widespread shadow tint and light tint "
              "(in parentheses, the lightness gap).", "", "| Role | Base | Shadow shape | Light shape | Tableaux |", "|---|---|---|---|---|"]
        for role, rows in mo["materials"].items():
            for r in rows:
                om = f"`{r['shadow']['tint']}` ({r['shadow']['dL']:+g})" if r.get("shadow") else "—"
                lu = f"`{r['light']['tint']}` ({r['light']['dL']:+g})" if r.get("light") else "—"
                L.append(f"| {role} | `{r['base']}` | {om} | {lu} | {r['tableaux']} |")
        L += [""] + ([] if package else ["The shading of each tableau, element by element, is in `rules.json`, section `by_tableau`.", ""])

    # 2. overlay
    L += ["## 2. Overlay: labels, banners, pedestals", ""]
    if g["overlay"]:
        L += ["| Piece | Cases | Height (px) | Width (px) | Corner radius (px) | Capitals (px) | Capitals / height | Margin on each side of the text (px) | Vertical center (% of frame) |",
              "|---|---|---|---|---|---|---|---|---|"]
        for role, d in g["overlay"].items():
            L.append(f"| {role} | {d['examples']} | {_fmt(d['height'])} | {_fmt(d['width'])} | {_fmt(d['radius'])} | {_fmt(d['cap_height'])} | "
                     f"{_fmt(d['cap_over_height'])} | {_fmt(d['side_margin'])} | {_fmt(d['center_y_pct'])} |")
        L.append("")
        for role, d in g["overlay"].items():
            L.append(f"- **{role}**: silhouettes " + ", ".join(f"{k} ({v})" for k, v in d["silhouettes"].items()) + "; most frequent tints "
                     + ", ".join(f"`{t['tint']}` ({100 * t['share']:.0f}%)" for t in d["tints"])
                     + ("; text " + ", ".join(f"`{t['tint']}` ({100 * t['share']:.0f}%)" for t in d["text_tints"]) if d["text_tints"] else "") + ".")
        L += ["", "The dimensions are those of the largest shape of the piece, **without the tip or stem sticking out of it** (a label with a tip, a map bubble): "
              "that one is given separately in the list of pieces. \"Capitals\": the height of the tallest letters laid on it (ninth decile); "
              "a piece without readable letters does not count in these columns. A radius under 5 px is indistinguishable from a sharp corner softened by the image: "
              "read it as \"sharp or nearly sharp corner\" and look at the sheet. A \"two-tipped band\" is a banner whose two ends are tips: "
              "its margin is counted from the end of the tip to the text. Labels lined up side by side often all have the same width: the margin of a short text "
              "is then a leftover, not an intended dimension.", "",
              "**These medians mix pieces of different kinds** (a thumbnail label, a map marker, a banner with tips or in a pill): "
              "use them only for lack of anything better. Take instead the kind that matches your piece, or better, the nearest piece in the list that follows.", "",
              "| Piece | Silhouette | Cases | Height (px) | Width (px) | Radius (px) | Capitals (px) | Capitals / height | Margin on each side (px) |", "|---|---|---|---|---|---|---|---|---|"]
        for role, d in g["overlay"].items():
            for sil_, x in d.get("by_kind", {}).items():
                L.append(f"| {role} | {sil_} | {x['examples']} | {_fmt(x['height'])} | {_fmt(x['width'])} | {_fmt(x['radius'])} | {_fmt(x['cap_height'])} | "
                         f"{_fmt(x['cap_over_height'])} | {_fmt(x['side_margin'])} |")
        L += ["", "**The pieces one by one.** The tableau where it is, its name in the survey (its text is in quotes there), its dimensions.", "",
              "| Piece | Tableau | Name | Silhouette | Width × height (px) | Radius (px) | Tip or stem (px) | Capitals (px) | Margin (px) | Tint | Text |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        for role, d in g["overlay"].items():
            for c_ in d["cases"][:60]:
                L.append(f"| {role} | `{c_['tableau'].split('-')[0]}` | {c_['element'].replace('|', '/')} | {c_.get('silhouette') or '—'} | {c_['width']} × {c_['height']} | "
                         f"{c_['radius'] if c_.get('radius') is not None else '—'} | {_tip(c_)} | {c_.get('cap_height', '—')} | {c_.get('side_margin', '—')} | `{c_['tint']}` | "
                         + (f"`{c_['text_tint']}`" if c_.get("text_tint") else "—") + " |")
        L.append("")
    else:
        L += ["Not enough labels, banners or pedestals surveyed to state a rule.", ""]

    # 3. templates
    L += ["## 3. Templates: where each role sits, per family of tableaux", "",
          "For each family, the roles present in at least four tableaux out of ten. The box is that of all the elements of this role together "
          "(x, y, width × height, in % of the frame, medians); the layer is the one where this role sits most often.", ""]
    for fam, d in sorted(g["templates"].items(), key=lambda kv: -kv[1]["tableaux"]):
        L += [f"### {fam} ({d['tableaux']} tableaux, for example {', '.join('`' + x.split('-')[0] + '`' for x in d['examples'])})", "",
              "| Role | Layer | Present in | Elements | Overall box (% of frame) | Share of frame |", "|---|---|---|---|---|---|"]
        for role, r in sorted(d["roles"].items(), key=lambda kv: -kv[1]["share_of_frame_pct"]):
            b = r["box_pct"]
            L.append(f"| {role} | {r['layer']} | {r['present_in']} of {d['tableaux']} | {_fmt(r['count'])} | x {b[0]:g}, y {b[1]:g}, {b[2]:g} × {b[3]:g} | {r['share_of_frame_pct']:g}% |")
        L.append("")

    # 4. density
    L += ["## 4. Detail density: how many shapes and tones", "",
          "An element drawn with too few shapes shows at once next to the reference. Shapes and tones per element, by its height on screen.", "",
          "| Role | Height on screen | Shapes | Tones | Cases |", "|---|---|---|---|---|"]
    for role, d in sorted(g["density"].items(), key=lambda kv: -kv[1]["elements"]):
        L.append(f"| **{role}** | all sizes: {_fmt(d['height'], ' px')} | {_fmt(d['shapes'])} | {_fmt(d['tones'])} | {d['elements']} |")
        for name, sz in d["by_size"].items():
            L.append(f"| {role} | {name} | {_fmt(sz['shapes'])} | {_fmt(sz['tones'])} | {sz['elements']} |")
    L.append("")

    # 5. shapes
    fo = g["shapes"]
    L += ["## 5. Shape vocabulary", "",
          f"Over {fo['measured_shapes']} shapes of 60 pixels or more: " + ", ".join(f"{k} {100 * v:.0f}%" for k, v in list(fo["silhouettes"].items())[:8]) + ".", "",
          f"- Discs: diameter {_fmt(fo['disc_diameter'], ' px')}.",
          f"- Rounded rectangles: radius {_fmt(fo['rounded_rect_radius'], ' px')}, i.e. {_fmt(fo['rounded_rect_radius_over_short_side'])} of the short side.",
          f"- Pills (tubes with round ends): thickness {_fmt(fo['pill_thickness'], ' px')}"
          + (f"; in a \"character\" element, {_fmt(fo['pill_thickness_over_character_height'])} of the element's height." if fo.get("pill_thickness_over_character_height") else "."),
          "- Edges: the paths of the drawings are surveyed to the pixel on a video. A gap of less than one pixel between a path and a straight line or an arc is measurement noise, "
          "not an intended wobble: redraw the straight line or the arc.", ""]

    # 6. sheets
    if g["sheets"]:
        L += ["## 6. Sheets per role", "",
              "The elements of the same role side by side, at their original pixels (the rest of the frame dimmed), from the largest to the smallest; under each one, its tableau, its name, "
              "its height, its number of shapes (s) and tones (t). Open it before drawing an element of this role.", ""]
        for role, pl in g["sheets"].items():
            L.append(f"- {role}: " + ", ".join(f"`{x}`" for x in pl["files"]) + f" ({pl['shown']} elements shown of {pl['total']}).")
        L.append("")

    # 7. motion
    mv = g.get("motion")
    if mv:
        tb = mv["tableaux"]
        fps = mv["fps"]
        L += ["## 7. Motion: how a piece enters, what lives, what is held by the screen", "",
              f"Measured on {tb['measured']} tableaux, frame by frame around the surveyed frame, at {fps:g} frames per second (10 frames = {10 / fps:.2f} s)."
              + f" The whole scene moves in {tb['global_motion']} of them: a real camera in {tb['real_camera']}, "
              f"a group of elements sliding over a fixed background in {tb['fixed_background']}. An element \"held by the screen\" stays in place while the scene moves: "
              "it is an overlay, to be placed outside the scene layer.", "",
              "A still frame says nothing of all this: for a given tableau, read its motion notice and look at its sheet of states.", "",
              "| Role | Elements measured | Enter over the range | Exit | Fixed once settled | With a moving piece | Not measured | Held by the screen |", "|---|---|---|---|---|---|---|---|"]
        for role, d in mv["by_role"].items():
            ne, ns = sum(x["cases"] for x in d["entries"].values()), sum(x["cases"] for x in d["exits"].values())
            L.append(f"| {role} | {d['elements']} | {ne} | {ns} | {d['fixed']} | {d['with_moving_piece']} | {d['unmeasured']} | {d['on_screen']} |")
        name_in = {"scale": "grows from a small size", "width": "opens in width", "height": "opens in height", "slide": "slides into place", "fade": "fade",
                   "instant": "all at once", "mask": "is uncovered little by little (mask or path)", "tint": "already there, changes tint"}
        name_out = {"scale": "shrinks to a small size", "width": "closes in width", "height": "closes in height", "slide": "slides out of place", "fade": "fade",
                    "instant": "all at once", "mask": "is covered little by little (mask or path)", "tint": "stays there, changes tint"}
        rows = []
        for direction, key in (("entry", "entries"), ("exit", "exits")):
            for role, d in mv["by_role"].items():
                for g_, x in d[key].items():
                    if x["cases"] >= max(2, g["threshold"] // 2):
                        dep = (_fmt(x["overshoot"]) + f" ({100 * x['overshoot_share']:.0f}% of cases)") if x.get("overshoot") and x.get("overshoot_share") else "—"
                        anc = ", ".join(f"{k} ({v})" for k, v in x["anchors"].items() if k != "—") or "—"
                        ex = ", ".join(f"`{e_['tableau'].split('-')[0]}` {e_['element'][:30]}" for e_ in x["examples"][:3])
                        rows.append(f"| {role} | {direction} | {(name_in if direction == 'entry' else name_out).get(g_, g_)} | {x['cases']} | {_fmt(x['images'])} | {_fmt(x.get('frames_until_stop')) if direction == 'entry' else '—'} | {_fmt(x['start_size'])} | {dep} | {_fmt(x['distance_px'])} | {anc} | {ex} |")
        if rows:
            L += ["", "**Entry and exit gestures.** In a tableau where a real camera moves, only the gestures read on the piece itself, in its place, count "
                  "(it grows, opens, fades in, changes tint): what slides into the frame or is uncovered in it is often revealed by the camera there. Duration in frames, "
                  "until the piece reaches 90% of its size or of its place; \"until stop\": until it is fully in place, which matters to redo "
                  "a gesture that ends softly; \"start size\": the share of its final size the piece has at its first visible frame "
                  "(at the end for an exit); \"overshoot\": the size it reaches before coming back to its own; \"fixed point\": what does not move while it grows.", "",
                  "| Role | Direction | Gesture | Cases | Duration (frames) | Until stop (frames) | Start size (×) | Overshoot (×) | Distance (px) | Fixed point | Examples |", "|---|---|---|---|---|---|---|---|---|---|---|"] + rows
        rows = []
        for role, d in mv["by_role"].items():
            for g_, x in d["entries"].items():
                for ct in x.get("curve_types") or []:
                    rows.append(f"| {role} | {name_in.get(g_, g_)} | {ct['kind']} | {ct['cases']} | " + " ".join(f"{v:.2f}" for v in ct["values"]) + f" | ×{ct['peak']:.2f} |")
        if rows:
            L += ["", "**Entry curves.** For a piece that grows or opens: its size at each frame from its first visible frame, as a share of its settled size "
                  "(median of the surveyed curves, until the piece is in place). This is the curve to copy to redo the gesture; the curve of each piece is in the notice of its tableau.", "",
                  "| Role | Gesture | Kind | Cases | Size at each frame | Peak |", "|---|---|---|---|---|---|"] + rows
        rows = []
        name_life = {"rotates": "rotates around a pivot", "deforms": "changes silhouette in place (cloth, flame, patch)", "moves": "moves", "resizes": "changes size"}
        for role, d in mv["by_role"].items():
            for g_, x in d["moving_pieces"].items():
                if x["cases"] >= 2:
                    ex = ", ".join(f"`{e_['tableau'].split('-')[0]}` {e_['element'][:30]}" for e_ in x["examples"][:3])
                    rows.append(f"| {role} | {name_life.get(g_, g_)} | {x['cases']} | {_fmt(x['period_frames'])} | {_fmt(x['angle_deg'], '°')} | {_fmt(x['amplitude_px'])} | {ex} |")
        if rows:
            L += ["", f"**What lives while the tableau holds.** Counted on the {tb['measured'] - tb['real_camera']} tableaux without a real camera: elsewhere, parallax is mistaken for "
                  "the gesture of a piece. A piece is counted when it makes up at least one fifth of the tracked area of its element. "
                  "\"Loop\": the period when the gesture repeats.", "",
                  "| Role | Gesture | Cases | Loop (frames) | Angle | Displacement (px) | Examples |", "|---|---|---|---|---|---|---|"] + rows
        L += ["", "These numbers come from color tracking: it reads an overlay piece and a sharp flat well, a gradient, a tiny shape or a scene where the "
              "camera travels badly. The \"not measured\" column says how many elements it left aside.", ""]
    return "\n".join(L) + "\n"
