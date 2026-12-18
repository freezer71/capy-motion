"""`capy inspect`: the review of a drawn or animated video, body part by body part, with a close-up as proof.

Left alone, a reviewer looks at small thumbnails, says "no defect seen" of a head drawn with two mouths, and buries what
matters under twenty remarks. Here nothing is cleared without a close-up and a written description of what it shows:
`start` cuts the video into shots, `crops` makes the close-ups asked for in grid.json, `report` refuses an incomplete grid.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from . import stills_core as S
from .common import die, info, need

PARTS = {
    "living": ["mouth", "eyes-ears", "head-neck", "back-belly", "front-limbs", "back-limbs", "feet-ground", "gesture"],
    "again": ["mouth", "gesture"],  # a living subject already reviewed in full in an earlier shot
    "small": ["shape", "gesture"],  # far away or in a crowd
    "object": ["shape", "attachment", "gesture"],
    "text": ["letters", "placement"],
}
WIDE = {"back-belly", "gesture", "shape", "attachment", "letters", "placement"}  # the others are details: a close-up, not a view
MARKS = {"mouth", "eyes-ears", "head-neck", "front-limbs", "back-limbs"}  # where a reviewer explains a shape away instead of counting it
VERDICTS, LEVELS = ("ok", "defect", "unsure"), ("obvious", "visible", "minor")


def register(sub):
    p = sub.add_parser("inspect", help="review of a drawn or animated video, body part by body part, with a close-up as proof: anatomy, gestures, contacts, coherence")
    s = p.add_subparsers(dest="what", metavar="start|crops|report", required=True)
    q = s.add_parser("start", help="cuts the video into shots → shots/*.jpg and grid.json, to fill in")
    q.add_argument("video"); q.add_argument("-o", "--out", required=True); q.set_defaults(func=cmd_start)
    q = s.add_parser("crops", help="makes the close-ups asked for in grid.json → crops/*.jpg; refuses a missing part or a crop too wide to see")
    q.add_argument("folder"); q.set_defaults(func=cmd_crops)
    q = s.add_parser("report", help="refuses a grid with an empty answer, otherwise writes REPORT.md, the worst first")
    q.add_argument("folder"); q.set_defaults(func=cmd_report)


def _cuts(video: Path, n: int, fps: float) -> list[tuple[int, int]]:
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(video), "-an", "-vf", "scale=320:-2,select='gte(scene,0)',metadata=print:file=-", "-f", "null", "-"], text=True, capture_output=True)
    if r.returncode:
        die(f"{video.name}: ffmpeg cannot read it: {r.stderr.strip()[-300:]}")
    t, score = 0.0, {}
    for x in r.stdout.splitlines():
        if "pts_time:" in x:
            t = float(x.split("pts_time:")[1].split()[0])
        elif "scene_score=" in x:
            score[round(t * fps)] = float(x.split("=")[1])
    at = []
    for f, v in sorted(score.items()):  # a cut stands out from its neighbours; between two shots of the same place it is weak, so no fixed threshold
        near = sorted(score.get(f + k, 0) for k in range(-8, 9) if abs(k) > 1)
        if v > .18 or (v > .06 and v > 5 * near[len(near) // 2] and v > 2 * near[-1]):
            at.append(f)
    edges = [0]
    for c in at:
        if c - edges[-1] >= fps * .3 and n - c >= fps * .3:
            edges.append(c)
    out = []
    for a, b in zip(edges, [*edges[1:], n]):  # a long take is reviewed in pieces: animals enter and leave
        k = max(1, round((b - a) / fps / 5))
        out += [(a + (b - a) * i // k, a + (b - a) * (i + 1) // k - 1) for i in range(k)]
    return out


def _ruler(im, w: int):
    """The thumbnail inside a margin graduated in pixels of the video: a box is read off, not computed."""
    import cv2

    h0, w0 = im.shape[:2]; k = w0 / w; step = 100 if w <= 2000 else 200
    out = cv2.copyMakeBorder(im, 22, 0, 44, 0, cv2.BORDER_CONSTANT, value=(30, 30, 30))
    for v in range(0, int(w), step):
        x = 44 + round(v * k); cv2.line(out, (x, 16), (x, 21), (230, 230, 230), 1)
        cv2.putText(out, str(v), (x + 2, 13), cv2.FONT_HERSHEY_SIMPLEX, .36, (230, 230, 230), 1, cv2.LINE_AA)
    for v in range(0, int(h0 / k), step):
        y = 22 + round(v * k); cv2.line(out, (38, y), (43, y), (230, 230, 230), 1)
        cv2.putText(out, str(v), (2, y + 11), cv2.FONT_HERSHEY_SIMPLEX, .36, (230, 230, 230), 1, cv2.LINE_AA)
    return out


def cmd_start(args):
    need("ffmpeg")
    video, d = Path(args.video).expanduser().resolve(), Path(args.out).expanduser().resolve()
    if not video.is_file():
        die(f"{video}: no such file")
    if (d / "grid.json").exists():
        die(f"{d}: a review is already there (its grid.json would be lost); choose another folder")
    src = S.info(video)
    cuts, shots = _cuts(video, src["n"], src["fps"]), []
    wanted = [sorted({a + round((b - a) * (k + .5) / 6) for k in range(6)}) for a, b in cuts]
    got = S.read(video, [f for w in wanted for f in w], width=960, src=src)
    for i, (a, b) in enumerate(cuts):
        frames = wanted[i]; im = {f: _ruler(got[f], src["w"]) for f in frames if f in got}
        sheet = S.compose([[{"img": im[f], "label": f"{f / src['fps']:.2f} s"} for f in frames[j:j + 2] if f in im] for j in range(0, len(frames), 2)], title=f"shot {i}")
        S.save(sheet[0], d / "shots" / f"{i:02d}.jpg")
        shots.append({"shot": i, "from": round(a / src["fps"], 2), "to": round(b / src["fps"], 2), "subjects": []})
    (d / "grid.json").write_text(json.dumps({"video": str(video), "size": [src["w"], src["h"]], "fps": src["fps"], "shots": shots, "coherence": []}, indent=1, ensure_ascii=False))
    info(f"{d}\n  {len(shots)} shots in shots/, to open one by one (the rulers are in pixels of the video)\n  grid.json: list the subjects of each shot, then capy inspect crops {args.out}")


def _grid(value: str) -> tuple[Path, dict]:
    d = Path(value).expanduser().resolve()
    if not (d / "grid.json").exists():
        die(f"{d}: no grid.json here. Start with: capy inspect start <video> -o {value}")
    try:
        return d, json.loads((d / "grid.json").read_text())
    except ValueError as e:
        die(f"grid.json cannot be read: {e}")


def _walk(g: dict):
    for s in g["shots"]:
        for sub in s["subjects"]:
            for name, p in sub.get("parts", {}).items():
                yield s, sub, name, p


def _file(s: dict, sub: dict, name: str) -> str:
    return f"crops/{s['shot']:02d}_{''.join(c if c.isalnum() else '-' for c in sub['name'])}_{name}.jpg"


def cmd_crops(args):
    d, g = _grid(args.folder)
    (w, h), bad = g["size"], []
    for s in g["shots"]:
        if not s["subjects"] and not s.get("empty"):
            bad.append(f"shot {s['shot']}: no subject (or \"empty\": why there is nothing to check)")
        for sub in s["subjects"]:
            kind = sub.get("kind")
            if kind not in PARTS or not sub.get("name"):
                bad.append(f"shot {s['shot']}: a subject needs a name and a kind ({', '.join(PARTS)})"); continue
            for m in [x for x in PARTS[kind] if x not in sub.get("parts", {})]:
                bad.append(f"shot {s['shot']}, {sub['name']}: part \"{m}\" is missing")
    full = {sub.get("name") for s in g["shots"] for sub in s["subjects"] if sub.get("kind") == "living"}
    bad += [f"shot {s['shot']}, {sub.get('name')}: \"again\" needs a full review (\"living\") under the same name in another shot"
            for s in g["shots"] for sub in s["subjects"] if sub.get("kind") == "again" and sub.get("name") not in full]
    for s, sub, name, p in _walk(g):
        where = f"shot {s['shot']}, {sub.get('name')}, {name}"
        if p.get("hidden"):
            continue
        if not p.get("expected"):
            bad.append(f"{where}: write \"expected\" first (what a real one has, and how many)")
        at = p.get("at")
        if isinstance(at, dict):  # null = between its two neighbours
            known = sorted((float(t), b) for t, b in at.items() if isinstance(b, list) and len(b) == 4)
            for t in [t for t, b in at.items() if b is None and known]:
                a = max((k for k in known if k[0] <= float(t)), default=known[0]); b = min((k for k in known if k[0] >= float(t)), default=known[-1])
                u = (float(t) - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0
                at[t] = [round(x + (y - x) * u) for x, y in zip(a[1], b[1])]
        if not isinstance(at, dict) or not at or not all(isinstance(b, list) and len(b) == 4 and b[2] > 0 and b[3] > 0 for b in at.values()):
            bad.append(f"{where}: \"at\" is {{\"seconds\": [x, y, width, height], …}}, in pixels of the video"); continue
        if any(not s["from"] - .05 <= float(t) <= s["to"] + .05 for t in at):
            bad.append(f"{where}: a time is outside the shot ({s['from']} to {s['to']} s)")
        most = .3 if name in ("mouth", "eyes-ears", "feet-ground") else .45
        if name not in WIDE and max(b[2] for b in at.values()) > w * most:
            bad.append(f"{where}: {max(b[2] for b in at.values())} px wide, too wide to see a defect ({round(w * most)} at most); split it or move closer")
        if name in ("mouth", "gesture", "feet-ground") and len(at) < 4:
            bad.append(f"{where}: {len(at)} instant(s); a movement needs at least 4")
    if bad:
        die("the grid is not ready:\n  " + "\n  ".join(bad[:40]) + (f"\n  … and {len(bad) - 40} more" if len(bad) > 40 else ""))
    (d / "grid.json").write_text(json.dumps(g, indent=1, ensure_ascii=False))  # with the boxes filled in
    import cv2

    src, want, shown = S.info(g["video"]), {}, {}
    todo = [(_file(s, sub, name), sub["name"], name, sorted(p["at"].items(), key=lambda kv: float(kv[0]))) for s, sub, name, p in _walk(g) if not p.get("hidden")]
    for k, (_, _, _, at) in enumerate(todo):
        for j, (t, box) in enumerate(at):
            want.setdefault(min(src["n"] - 1, max(0, round(float(t) * src["fps"]))), []).append((k, j, box))
    cap = cv2.VideoCapture(g["video"])  # one pass over the film, whatever the number of close-ups
    for f in range(max(want) + 1 if want else 0):
        if not cap.grab():
            break
        if f in want:
            ok, im = cap.retrieve()
            for k, j, (x, y, bw, bh) in want[f] if ok else []:
                x, y = int(max(0, min(x, w - 8))), int(max(0, min(y, h - 8))); c = im[y:y + int(bh), x:x + int(bw)]
                shown[k, j] = cv2.resize(c, (900, max(2, round(900 * c.shape[0] / c.shape[1]))), interpolation=cv2.INTER_CUBIC)
    cap.release()
    pages = {}
    for k, (file, who, name, at) in enumerate(todo):
        cells = [{"img": shown.get((k, j)), "label": f"{t} s"} for j, (t, _) in enumerate(at)]
        S.save(S.compose([cells[i:i + 2] for i in range(0, len(cells), 2)], title=f"{who}: {name}")[0], d / file)
        pages.setdefault((file.split("/")[1].rsplit("_", 1)[0], who), []).append((name, cells))
    count = 0
    for (stem, who), parts in pages.items():  # what is opened: a few parts of one subject per page, still large enough to count shapes
        sheets, tall = [[]], 0
        for name, cells in parts:
            for i in range(0, len(cells), 3):
                row = cells[i:i + 3]; high = max((620 * c["img"].shape[0] / c["img"].shape[1] for c in row if c["img"] is not None), default=350) + 30
                if sheets[-1] and tall + high > 1900:
                    sheets.append([]); tall = 0
                sheets[-1].append((name, row)); tall += high
        for j, rows in enumerate(sheets):
            S.save(S.compose([x[1] for x in rows], tile_w=620, headers=[x[0] for x in rows], title=f"{who} ({j + 1}/{len(sheets)})")[0], d / "pages" / f"{stem}_{j + 1}.jpg"); count += 1
    info(f"{len(todo)} close-ups, gathered on {count} pages in {d / 'pages'}: open every page\n"
         f"then write in grid.json, for each part: \"marks\" ({', '.join(sorted(MARKS))}), \"seen\", \"verdict\" ({', '.join(VERDICTS)}); for a defect \"when\", \"level\" ({', '.join(LEVELS)}), \"fix\"; then capy inspect report {args.folder}")


def cmd_report(args):
    d, g = _grid(args.folder)
    bad, rows, cleared, hidden = [], [], 0, []
    for s, sub, name, p in _walk(g):
        where = f"shot {s['shot']}, {sub['name']}, {name}"
        if p.get("hidden"):
            hidden.append(f"{where}: {p['hidden']}"); continue
        if not (d / _file(s, sub, name)).exists():
            bad.append(f"{where}: no close-up (capy inspect crops)")
        if len(p.get("seen", "")) < 8:
            bad.append(f"{where}: \"seen\" must describe the close-up, in a sentence (8 characters at least)")
        if name in MARKS and not (isinstance(p.get("marks"), list) and p["marks"]):
            bad.append(f"{where}: \"marks\" is the list of the separate shapes on the close-up, by colour and place, without saying what they are")
        if p.get("verdict") not in VERDICTS:
            bad.append(f"{where}: verdict {', '.join(VERDICTS)}")
        elif p["verdict"] == "ok":
            cleared += 1
        elif p["verdict"] == "defect" and (p.get("level") not in LEVELS or not isinstance(p.get("when"), (int, float))):
            bad.append(f"{where}: a defect needs \"level\" ({', '.join(LEVELS)}) and \"when\", the second where it shows best")
        else:
            rows.append((LEVELS.index(p["level"]) if p["verdict"] == "defect" else 3, f"{p.get('when', min(p['at'], key=float))} s", sub["name"], name, p["seen"], p.get("fix", ""), _file(s, sub, name), p.get("cause")))
    for c in g["coherence"]:
        if c.get("level") not in LEVELS or not c.get("seen") or "at" not in c:
            bad.append(f"coherence: each entry needs at, seen and level ({', '.join(LEVELS)})"); continue
        rows.append((LEVELS.index(c["level"]), f"{c['at']} s", c.get("subject", "film"), "coherence", c["seen"], c.get("fix", ""), "", c.get("cause")))
    if not cleared and not rows:
        bad.append("nothing was reviewed")
    if bad:
        die("the review is not finished:\n  " + "\n  ".join(bad[:40]))
    merged, first = [], {}
    for x in sorted(rows, key=lambda x: (x[0], float(x[1].split()[0]))):  # one cause = one line, whatever the number of parts and shots
        if x[7] and x[7] in first:
            merged[first[x[7]]][8].append(f"{x[2]}, {x[3]}, {x[1]}"); continue
        if x[7]:
            first[x[7]] = len(merged)
        merged.append((*x, []))
    rows = [(*x[:4], x[4] + (f" (also: {'; '.join(x[8])})" if x[8] else ""), *x[5:7]) for x in merged]
    rows.sort(key=lambda r: (r[0], float(r[1].split()[0]))); esc = lambda x: str(x).replace("|", "/").replace("\n", " ")
    out = [f"# Review of {Path(g['video']).name}", "", f"{sum(r[0] < 3 for r in rows)} defect(s), {sum(r[0] == 3 for r in rows)} unsure, {cleared} part(s) cleared on a close-up, {len(hidden)} not visible.", ""]
    for i, title in enumerate(["Obvious: the viewer sees it", "Visible to a careful eye", "Minor", "Unsure: for the person to judge"]):
        L = [r for r in rows if r[0] == i]
        if L:
            out += [f"## {title}", "", "| When | Who | Part | What is seen | Correction | Close-up |", "|---|---|---|---|---|---|", *("| " + " | ".join(esc(x) for x in r[1:]) + " |" for r in L), ""]
    if hidden:
        out += ["## Not visible, not checked", "", *(f"- {x}" for x in hidden), ""]
    out += ["Not judged here: the rhythm in playback, the beauty of a movement, the sound."]
    import cv2

    cells = []
    for s, sub, name, p in _walk(g):  # reviewers explain a wrong face away, three times out of three on the same mouth: a person sees it at a glance
        im = cv2.imread(str(d / _file(s, sub, name))) if name == "mouth" and sub.get("kind") == "living" and not p.get("hidden") else None
        if im is not None:
            k = min(620 / im.shape[1], 620 / im.shape[0]); cells.append({"img": cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), "label": f"{sub['name']}: {p['verdict']}"})
    if cells:
        S.save(S.compose([cells[i:i + 3] for i in range(0, len(cells), 3)], title="the mouths, for a person to check")[0], d / "FACES.jpg")
        out += ["", "`FACES.jpg`: every mouth on one page. To be looked at by a person, whatever the verdicts above."]
    (d / "REPORT.md").write_text("\n".join(out) + "\n"); info("\n".join(out[2:3]) + f"\n{d / 'REPORT.md'}")
