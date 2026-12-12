"""Consistency check of an export package: it must not contradict itself, cut a text, or repeat itself.

Each rule comes from a defect really met by an agent who had only the package:

    truncated      a description cut in the readable file while the JSON has it whole; a malformed table;
                   a text of the video quoted and cut before its end
    contradiction  the same fact told in two ways (bar grid, tempo, sequence bounds, key moments,
                   transitions, sound events),
                   or a number restated in a sentence that no longer matches the measurement
    repetition     the same file in two places, two files with the same name, the same block of text copied
    reference      a reference to a file the package does not contain; a tool cited without saying it is not delivered
    structure      a mechanics table with a row lacking its columns, a frame number outside the video

`check(folder)` reads only the package: it also works for a package edited by hand. The `errors` reject the
package; the `to_check` points are hints (a property denied here and asserted there, a range with no known camera,
a camera described in a scene declared without a camera).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

FORMAT = "vre.check/1"
KINDS = {"truncated": "cut", "contradiction": "contradiction", "repetition": "repetition", "reference": "dangling reference", "structure": "malformed data",
         "polarity": "denied here, asserted there", "coverage": "unknown camera", "camera": "camera described where there is none"}
# names expected in each module: they repeat by construction
STD_NAMES = {"brick.json", "BRICK.md", "sequence.json", "SEQUENCE.md", "prompt-video.md", "sound.m4a"}
PACKAGE_DIRS = ("bricks", "sequences", "assets", "prompts", "tools", "docs")
EXTS = ("json", "md", "css", "png", "jpg", "jpeg", "m4a", "wav", "mp4", "py", "ttf", "otf", "html", "zip")
MIN_TEXT, MIN_BLOCK = 24, 140
PURE_PATH = re.compile(r"^[\w.\-\[\]]+(?:/[\w.\-\[\],]+)*/?$")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).replace("|", "/")).strip().lower()


def _leaves(o, key=None, skip=("url", "format", "files")):
    """(key, string) for all the strings of a JSON document."""
    if isinstance(o, str):
        yield key, o
    elif isinstance(o, dict):
        for k, v in o.items():
            if k in skip:
                continue
            yield from _leaves(v, k, skip)
    elif isinstance(o, list):
        for v in o:
            yield from _leaves(v, key, skip)


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _float(x: str):
    try:
        return float(str(x).replace(",", "."))
    except ValueError:
        return None


def _get(o, *path, default=None):
    for p in path:
        if isinstance(o, dict):
            o = o.get(p)
        elif isinstance(o, list) and isinstance(p, int) and -len(o) <= p < len(o):
            o = o[p]
        else:
            return default
        if o is None:
            return default
    return o


class _Pack:
    def __init__(self, root: Path):
        self.root = root
        self.files = sorted(p for p in root.rglob("*") if p.is_file() and not p.name.startswith("."))
        self.rel = {p: p.relative_to(root).as_posix() for p in self.files}
        self.json, self.md, self.broken = {}, {}, []
        for p in self.files:
            if p.suffix == ".json":
                try:
                    self.json[self.rel[p]] = json.loads(p.read_text(encoding="utf-8"))
                except Exception as e:
                    self.broken.append((self.rel[p], str(e)))
            elif p.suffix == ".md":
                self.md[self.rel[p]] = p.read_text(encoding="utf-8")
        self.names = {self.rel[p] for p in self.files}
        self.dirs = {d.relative_to(root).as_posix() for d in root.rglob("*") if d.is_dir()}

    def exists(self, rel: str, base: str = "") -> bool:
        """Does a cited path exist, from the root of the package or from the folder of the file that cites it? (Or is it announced missing by a partial package?)"""
        rel = rel.strip()
        idx = self.json.get("index.json") or {}
        if rel in (idx.get("outside_package") or []):  # cited as a source of the analysis, which the package says it does not contain at this level
            return True
        missing = idx.get("missing") or {}
        if any(rel.startswith(f"bricks/{n}/") or rel == f"bricks/{n}" for n in missing.get("bricks") or []):
            return True
        if missing.get("sequences") and rel.startswith("sequences/"):
            return True
        for cand in (rel, f"{base}/{rel}" if base else rel):
            c = cand.rstrip("/")
            if c in self.names or c in self.dirs:
                return True
        return False


def check(out) -> dict:
    root = Path(out)
    P = _Pack(root)
    errors, hints = [], []

    def err(kind, rule, file, detail, other=None):
        errors.append({"kind": kind, "rule": rule, "file": file, "detail": detail, **({"other": other} if other else {})})

    def hint(kind, rule, file, detail, other=None):
        hints.append({"kind": kind, "rule": rule, "file": file, "detail": detail, **({"other": other} if other else {})})

    for rel, why in P.broken:
        err("structure", "unreadable json", rel, why[:160])

    src = next((d.get("source") for d in P.json.values() if isinstance(d, dict) and isinstance(d.get("source"), dict) and d["source"].get("images")), {}) or {}
    n_frames = src.get("images")

    _whole_text(P, err)
    _quotes(P, err)
    _tables(P, err, n_frames)
    _facts(P, err, n_frames)
    _sentences(P, err)
    _polarity(P, hint)
    _repetitions(P, err)
    _references(P, err)
    _camera(P, hint)
    _camera_told(P, hint)
    return {"format": FORMAT, "folder": str(root), "files": len(P.files), "errors": errors, "to_check": hints}


# ---------------------------------------------------------------- cut

def _whole_text(P: _Pack, err):
    """Every string of a module (brick, sequence) is found whole in its readable file."""
    for rel, doc in P.json.items():
        name = rel.rsplit("/", 1)[-1]
        if name not in ("brick.json", "sequence.json"):
            continue
        md_rel = rel[: -len(name)] + ("BRICK.md" if name == "brick.json" else "SEQUENCE.md")
        if md_rel not in P.md:
            err("truncated", "module without a readable file", rel, f"{md_rel} is missing")
            continue
        text = _norm(P.md[md_rel])
        seen = set()
        for key, s in _leaves(doc):
            n = _norm(s)
            if len(n) < MIN_TEXT or n in seen:
                continue
            seen.add(n)
            if n not in text:
                k = 0  # longest common beginning found: says where the text stops
                while k < len(n) and n[: k + 1] in text:
                    k += 1
                err("truncated", "text cut or missing from the readable file", md_rel,
                    f"\"{s[:70]}…\" ({len(s)} characters in {name}, key \"{key}\")" + (f": stops after {k} characters" if k >= 12 else ": missing"), rel)


def _quotes(P: _Pack, err):
    """A text of the video quoted, but cut before its end (a label shortened upstream), can be recognized: it is the beginning of a known text, without being one."""
    known = set()
    for rel in ("bricks/texts/brick.json", "card.json"):
        d = P.json.get(rel) or {}
        for t in _get(d, "content", "texts", default=None) or _get(d, "typography", "texts", default=[]) or []:
            if isinstance(t, dict):
                known |= {str(t.get("text") or "").strip()} | {str(v.get("text") or "").strip() for v in t.get("values") or [] if isinstance(v, dict)}
    known = {k for k in known if len(k) >= 16}
    if not known:
        return
    seen = set()
    sources = [(rel, t) for rel, t in P.md.items() if not rel.startswith("docs/") and "/models/" not in rel]
    for rel, d in P.json.items():
        if not rel.startswith("docs/"):
            sources += [(rel, x) for _, x in _leaves(d, skip=("url",)) if "\"" in x]
    for rel, text in sources:
        for m in re.finditer(r"\"\s*([^\"]{12,}?)\s*\"", text):
            q = m.group(1).rstrip(" …").strip()
            if len(q) < 12 or q in known or (rel, q) in seen:
                continue
            full = [k for k in known if k.startswith(q) and len(k) > len(q)]
            if full:
                seen.add((rel, q))
                err("truncated", "quoted text of the video incomplete", rel, f"\"{q}\" is the beginning of \"{full[0]}\"")


def _tables(P: _Pack, err, n_frames):
    """Well-formed Markdown tables; mechanics tables: as many cells as columns, frames within the video."""
    for rel, text in P.md.items():
        head = None
        for i, line in enumerate(text.splitlines(), 1):
            t = line.strip()
            if not (t.startswith("|") and t.endswith("|")):
                head = None
                continue
            cells = len(t.strip("|").split("|"))
            if head is None:
                head = cells
            elif cells != head:
                err("truncated", "malformed table", rel, f"line {i}: {cells} cells for {head} columns")
    for rel, doc in P.json.items():
        if not rel.endswith("brick.json"):
            continue
        for m in _get(doc, "content", "mechanics", default=[]) or []:
            for tb in m.get("tables") or []:
                cols = tb.get("columns") or []
                for k, row in enumerate(tb.get("rows") or [], 1):
                    if not isinstance(row, list) or len(row) != len(cols):
                        err("structure", "incomplete table row", rel, f"\"{tb.get('title')}\", row {k}: {len(row) if isinstance(row, list) else 0} cells for {len(cols)} columns")
                        continue
                    if n_frames:
                        for c, v in zip(cols, row):
                            if str(c).lower() in ("image", "from", "to", "start", "end") and _num(v) and not (0 <= v < n_frames):
                                err("structure", "frame outside the video", rel, f"\"{tb.get('title')}\", row {k}, column \"{c}\": {v:g} (the video runs from 0 to {n_frames - 1})")


# ---------------------------------------------------------------- contradiction

def _facts(P: _Pack, err, n_frames):
    """The same fact, read in all the files that give it, must have the same value."""
    def same(name, vals, tol=0.0, rule="values differ from one file to another"):
        vals = [(f, v) for f, v in vals if v is not None]
        if len(vals) < 2:
            return
        f0, v0 = vals[0]
        for f, v in vals[1:]:
            bad = abs(v - v0) > tol if _num(v) and _num(v0) else v != v0
            if bad:
                err("contradiction", rule, f, f"{name}: {v} here, {v0} in {f0}", f0)
                return

    # source: frame rate, number of frames, size, duration
    for k in ("fps", "images", "width", "height", "duration_s"):
        same(f"source.{k}", [(rel, _get(d, "source", k)) for rel, d in P.json.items() if isinstance(d, dict)], 1e-6)
    # tempo
    bpm = []
    for rel, d in P.json.items():
        if not isinstance(d, dict):
            continue
        for path in (("editing", "rhythm", "bpm"), ("sound", "bpm"), ("content", "bpm"), ("grid", "bpm")):
            v = _get(d, *path)
            if _num(v):
                bpm.append((rel, float(v)))
    same("tempo (BPM)", bpm, 0.05)
    # grid: downbeat of each bar, in frames
    bars = {}
    for rel, d in P.json.items():
        if not isinstance(d, dict):
            continue
        for row in _get(d, "content", "downbeats", default=[]) or []:
            if _num(row.get("bar")) and _num(row.get("image")):
                bars.setdefault(int(row["bar"]), []).append((rel, float(row["image"])))
        for row in _get(d, "sound", "bars", default=[]) or []:
            if _num(row.get("bar")) and _num(row.get("image")):
                bars.setdefault(int(row["bar"]), []).append((rel, float(row["image"])))
        for row in _get(d, "grid", "bars", default=[]) or []:
            if _num(row.get("n")) and _num(row.get("frame")):
                bars.setdefault(int(row["n"]), []).append((rel, float(row["frame"])))
    for n in sorted(bars):
        same(f"downbeat of bar {n} (frame)", bars[n], 0.5, "the bar grid is not the same everywhere")
    # sequence bounds
    seqs = {}
    for rel, d in P.json.items():
        if not isinstance(d, dict):
            continue
        rows = []
        if rel.endswith("index.json"):
            rows = [(q.get("n"), q.get("from"), q.get("to")) for q in d.get("sequences") or []]
        elif rel.endswith("sequence.json"):
            rows = [(d.get("sequence"), d.get("from"), d.get("to"))]
        elif rel.endswith("card.json"):
            rows = [(q.get("n"), q.get("from"), q.get("to")) for q in _get(d, "editing", "sequences", default=[]) or []]
        elif rel.endswith("editing/brick.json"):
            rows = [(q.get("n"), q.get("from"), q.get("to")) for q in _get(d, "content", "sequences", default=[]) or []]
        for n, a, b in rows:
            if n is not None:
                seqs.setdefault(n, []).append((rel, (a, b)))
    for n in sorted(seqs):
        same(f"bounds of sequence {n}", seqs[n], rule="the sequences do not have the same bounds everywhere")
    # key moments
    tf = []
    for rel, d in P.json.items():
        if not isinstance(d, dict):
            continue
        for path in (("content", "key_moments"), ("key_moments",), ("energy", "key_moments"), ("energy", "cue_sheet", "key_moments")):
            rows = _get(d, *path)
            if not isinstance(rows, list) or not rows or rel.startswith("sequences/"):
                continue
            if isinstance(rows[0], dict) and "image" in rows[0]:
                tf.append((rel, tuple(sorted(int(x["image"]) for x in rows))))
            elif all(_num(x) for x in rows):
                tf.append((rel, tuple(sorted(int(x) for x in rows))))
    same("list of key moments", tf, rule="the key moments are not the same everywhere")
    if tf:
        ref = set(tf[0][1])
        for rel, d in P.json.items():
            if rel.endswith("sequence.json"):
                extra = [x["image"] for x in _get(d, "energy", "key_moments", default=[]) or [] if x.get("image") not in ref]
                if extra:
                    err("contradiction", "key moment unknown to the cue sheet", rel, f"{', '.join('f%d' % i for i in extra)} missing from {tf[0][0]}", tf[0][0])
    # transitions and sound events: the card and the brick give the same list
    card = P.json.get("card.json") or {}
    for name, in_card, brick, in_brick in (("transitions", ("editing", "transitions"), "bricks/transitions/brick.json", ("content", "transitions")),
                                           ("sound events", ("sound", "events"), "bricks/sfx/brick.json", ("content", "events"))):
        a = _get(card, *in_card)
        b = _get(P.json.get(brick) or {}, *in_brick)
        if isinstance(a, list) and isinstance(b, list):
            fa, fb = sorted(x.get("image") for x in a if isinstance(x, dict) and _num(x.get("image"))), sorted(x.get("image") for x in b if isinstance(x, dict) and _num(x.get("image")))
            if fa != fb:
                err("contradiction", "the card and the brick do not give the same list", "card.json",
                    f"{name}: {len(fa)} in the card, {len(fb)} in {brick}" + (f" (frames added or missing: {', '.join('f%d' % i for i in sorted(set(fa) ^ set(fb))[:8])})" if set(fa) ^ set(fb) else ""), brick)
    # frame numbers within the video
    if n_frames:
        def walk(o, rel, trail=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k in ("image", "from", "to") and _num(v) and not (0 <= v < n_frames):
                        err("structure", "frame outside the video", rel, f"{trail}{k} = {v:g} (the video runs from 0 to {n_frames - 1})")
                    else:
                        walk(v, rel, f"{trail}{k}.")
            elif isinstance(o, list):
                for v in o:
                    walk(v, rel, trail)
        for rel, d in P.json.items():
            if rel.endswith(("brick.json", "sequence.json", "card.json", "index.json")):
                walk(d, rel)


def _sentences(P: _Pack, err):
    """A number restated in a sentence must be the measured one: tempo, length of the bar, synced events."""
    card = P.json.get("card.json") or {}
    ry = _get(P.json.get("bricks/rhythm/brick.json") or {}, "content", default={}) or {}
    mu = _get(P.json.get("bricks/music/brick.json") or {}, "content", default={}) or {}
    bpm = ry.get("bpm") or mu.get("bpm") or _get(card, "sound", "bpm") or _get(card, "editing", "rhythm", "bpm")
    bar = ry.get("bar_frames") or _get(card, "editing", "rhythm", "bar_frames")
    checked = ry.get("checked_events")
    summary = ry.get("checked_events_summary") or _get(card, "editing", "rhythm", "checked_events")
    summary = summary if isinstance(summary, dict) else {}
    n_rep = len(checked) if isinstance(checked, list) and checked else summary.get("count") or summary.get("n")
    on = summary.get("on_downbeat") if summary.get("on_downbeat") is not None else summary.get("on_downbeat")
    texts = [(rel, t) for rel, t in P.md.items()]
    for rel, d in P.json.items():
        texts += [(rel, s) for _, s in _leaves(d, skip=("url",)) if len(s) >= 12]
    done = set()

    def bad(rel, what, got, exp, around):
        key = (what, got)
        if key in done:
            return
        done.add(key)
        err("contradiction", "number in a sentence contradicted by the measurement", rel, f"{what}: \"{around.strip()}\" says {got}, the measurement gives {exp}")

    for rel, t in texts:
        if bpm:
            for m in re.finditer(r"(\d{2,3}(?:[.,]\d+)?)\s*BPM\b", t):
                v = _float(m.group(1))
                if v is not None and min(abs(v - bpm), abs(v - bpm / 2), abs(v - 2 * bpm)) > 0.6:
                    bad(rel, "tempo", m.group(1), f"{bpm:g} BPM", t[max(0, m.start() - 40): m.end() + 10])
        if bar:
            for m in re.finditer(r"one bar\s*=\s*(\d+(?:[.,]\d+)?)\s*frames", t):
                v = _float(m.group(1))
                if v is not None and abs(v - bar) > 0.6:
                    bad(rel, "length of the bar", m.group(1), f"{bar:g} frames", t[max(0, m.start() - 30): m.end() + 10])
        if n_rep:
            for m in re.finditer(r"(\d+)\s+of\s+(\d+)\s+checked\s+events?", t):
                a, b = int(m.group(1)), int(m.group(2))
                if b != n_rep or (on is not None and a != on):
                    bad(rel, "synced events", f"{a} of {b}", f"{on if on is not None else '?'} of {n_rep}", t[max(0, m.start() - 30): m.end() + 30])


def _polarity(P: _Pack, hint):
    """Hint: a property measured as "absent" and described elsewhere as present (or the reverse)."""
    style = _get(P.json.get("bricks/style/brick.json") or {}, "content", default={}) or _get(P.json.get("card.json") or {}, "style", default={}) or {}
    neg = re.compile(r"\b(no|not|none|without|absence)\b", re.I)
    # the word alone is not enough: "thumbnails" are not a vignetting, and "bowl of grain" is not an image grain.
    # A grain counts only in a clause that talks about the picture (film stock, texture, visible, fine…) or that denies it.
    grain_ctx = re.compile(r"image|picture|film|texture|noise|visible|measurable|analog|digital|\bfine\b|light|marked|pronounced|"
                           r"(no|without|not any) grain", re.I)
    for prop, stem, ctx in (("grain", re.compile(r"\bgrain\b", re.I), grain_ctx), ("vignetting", re.compile(r"\bvignett(?:ing|ed)\b", re.I), None)):
        measured = style.get(prop)
        if not isinstance(measured, str):
            continue
        m_neg = bool(neg.search(measured))
        said = set()  # a sentence repeated in several modules (a sequence and a brick) is reported only once
        for rel, d in P.json.items():
            if not rel.endswith(("brick.json", "sequence.json")):
                continue
            for key, s in _leaves(d):
                if s == measured or key in (prop, "used_for", "reuse", "conventions", "title", "note"):
                    continue
                for clause in re.split(r"[.;:(),]", s):
                    # an assertion, not the word alone in an enumeration
                    if stem.search(clause) and (ctx is None or ctx.search(clause)) and len(clause.split()) >= 2 and bool(neg.search(clause)) != m_neg:
                        if _norm(clause) in said:
                            break
                        said.add(_norm(clause))
                        hint("polarity", "property denied here, asserted there", rel, f"{prop}: measured \"{measured}\", elsewhere \"{clause.strip()[:90]}\"")
                        break
                else:
                    continue
                break


# ---------------------------------------------------------------- repetition

def _repetitions(P: _Pack, err):
    by_hash, by_name = {}, {}
    for p in P.files:
        rel = P.rel[p]
        if p.stat().st_size == 0:
            continue
        by_hash.setdefault(hashlib.sha1(p.read_bytes()).hexdigest(), []).append(rel)
        if p.name not in STD_NAMES and not re.fullmatch(r"(plan_)?f\d+\.(jpg|png)", p.name) and p.name != "README.md":
            by_name.setdefault(p.name, []).append(rel)
    for rels in by_hash.values():
        if len(rels) > 1:
            err("repetition", "the same file in two places", rels[1], f"identical to {rels[0]}" + (f" (and {len(rels) - 2} other(s))" if len(rels) > 2 else ""), rels[0])
    same_bytes = {r for rels in by_hash.values() if len(rels) > 1 for r in rels}
    for name, rels in by_name.items():
        rels = [r for r in rels if r not in same_bytes]
        if len(rels) > 1:
            err("repetition", "two files with the same name", rels[1], f"\"{name}\" also exists in {rels[0]} with a different content: which one is authoritative?", rels[0])
    # the same block of text copied from one readable file to another (except self-contained prompts and the reminder of the conventions)
    seen = {}
    for rel, text in P.md.items():
        if (rel.endswith("prompt-video.md") or rel == "CARD.md" or rel.startswith("docs/") or rel.rsplit("/", 1)[-1] in ("scenario-template.md", "SCENARIO.md")
                or "/models/" in rel):  # the card of a model tableau: one analysis document per tableau, all built on the same template
            # a self-contained prompt carries its locks; CARD.md is the declared summary of the bricks; docs/ contains the documents of the analysis, copied as is;
            # the scenario to fill is given alone to whoever produces: it restates the sync rules and what the reference gets right (the package README declares it)
            continue
        lines = text.splitlines()
        for i, line in enumerate(lines):
            n = _norm(line)
            if len(n) < MIN_BLOCK or n.startswith("conventions:"):
                continue
            if i + 1 < len(lines) and re.fullmatch(r"\|(\s*:?-{3,}:?\s*\|)+", lines[i + 1].strip()):
                continue  # the header of a table: two tables with the same columns are not a copied text
            seen.setdefault(n, []).append(rel)
    for n, rels in seen.items():
        if len(rels) < 2:
            continue
        where = sorted(set(rels))
        kinds = {r.rsplit("/", 1)[-1] for r in where}
        if len(where) == len(rels) and len(kinds) == 1 and kinds <= {"BRICK.md", "SEQUENCE.md"}:
            continue  # the introduction sentence shared by all the modules of the same kind
        err("repetition", "the same block of text copied", where[-1],
            f"\"{n[:80]}…\" ({len(n)} characters) " + (f"also in {where[0]}" if len(where) > 1 else f"{len(rels)} times in the same file"), where[0])


# ---------------------------------------------------------------- references

def _references(P: _Pack, err):
    cmd = re.compile(r"`capy [a-z]")
    cites_tool = []
    for rel, text in P.md.items():
        base = rel.rsplit("/", 1)[0] if "/" in rel else ""
        if cmd.search(text):
            cites_tool.append(rel)
        if rel.startswith("docs/"):
            continue  # the documents of the analysis cite the files of the analysis
        for m in re.finditer(r"`([^`\n]+)`", text):
            tok = m.group(1).strip()
            if not PURE_PATH.match(tok) or tok.startswith(("capy", "http")):
                continue
            first = tok.split("/", 1)[0]
            is_file = "." in tok.rsplit("/", 1)[-1] and tok.rsplit(".", 1)[-1].lower() in EXTS
            if "/" in tok and first in PACKAGE_DIRS:
                if not P.exists(tok, base):
                    err("reference", "reference to a file missing from the package", rel, f"`{tok}` does not exist in the package")
            elif "/" not in tok and is_file:
                if not P.exists(tok, base) and not any(r.rsplit("/", 1)[-1] == tok for r in P.names) and tok not in ((P.json.get("index.json") or {}).get("outside_package") or []):
                    # a bare file name: it can designate a file to create (the_video.mp4); only those that carry a module name are kept
                    if tok in STD_NAMES or tok.lower().endswith((".json", ".css")):
                        err("reference", "reference to a file missing from the package", rel, f"`{tok}` exists nowhere in the package")
    for rel, d in P.json.items():
        base = rel.rsplit("/", 1)[0] if "/" in rel else ""
        if rel.startswith("docs/"):
            continue  # the documents of the analysis cite the files of the analysis
        for key, s in _leaves(d, skip=("url", "format", "files")):
            if cmd.search(s):
                cites_tool.append(rel)
            tok = s.strip()
            if len(tok) > 120 or not PURE_PATH.match(tok) or " " in tok:
                continue
            ext_ok = "." in tok.rsplit("/", 1)[-1] and tok.rsplit(".", 1)[-1].lower() in EXTS
            is_dir = tok.endswith("/") and tok.split("/", 1)[0] in PACKAGE_DIRS
            if (ext_ok or is_dir) and not P.exists(tok, base):
                err("reference", "reference to a file missing from the package", rel, f"key \"{key}\": `{tok}` does not exist in the package")
    for rel, d in P.json.items():  # the `files` list of a module, read from its folder
        base = rel.rsplit("/", 1)[0] if "/" in rel else ""
        for f in (d.get("files") or []) if isinstance(d, dict) and isinstance(d.get("files"), list) else []:
            if isinstance(f, str) and f"{base}/{f}".lstrip("/") not in P.names:
                err("reference", "file announced by a module and missing", rel, f"`{f}`")
    idx = P.json.get("index.json") or {}
    for entry in (idx.get("bricks") or []) + (idx.get("sequences") or []):  # the catalogue: each announced file exists in the announced folder
        folder = str(entry.get("folder") or "").rstrip("/")
        for f in entry.get("files") or []:
            if f"{folder}/{f}" not in P.names:
                err("reference", "file announced by the catalogue and missing", "index.json", f"`{folder}/{f}`")
    if cites_tool:
        idx = P.json.get("index.json") or {}
        readme = P.md.get("README.md", "")
        if not _get(idx, "external_tools", "capy") or "`capy`" not in readme:
            err("reference", "tool cited without saying it is not in the package", sorted(set(cites_tool))[0],
                "`capy …` commands are cited: `index.json` (external_tools.capy) and the README must say that the toolkit is not delivered and what can be done without it")


# ---------------------------------------------------------------- camera

def _camera(P: _Pack, hint):
    rows = _get(P.json.get("bricks/camera/brick.json") or {}, "content", "coverage", default=[]) or []
    for r in rows:
        cam = str(r.get("camera") or "")
        if cam.startswith(("no key", "not measured", "outside any scene")):
            hint("coverage", "camera unknown over a range", "bricks/camera/brick.json",
                 f"f{r.get('from')} → f{r.get('to')}" + (f" (scene \"{r['scene']}\")" if r.get("scene") else "") + f": {cam.split(';')[0]}")


def _camera_told(P: _Pack, hint):
    """Hint: a transition whose frame falls in a scene declared in screen space (without a camera) and whose name, type or description talk about a camera."""
    cov = _get(P.json.get("bricks/camera/brick.json") or {}, "content", "coverage", default=[]) or []
    screens = [(r.get("from"), r.get("to"), r.get("scene")) for r in cov if str(r.get("camera") or "").startswith("no camera") and _num(r.get("from")) and _num(r.get("to"))]
    worlds = [(r.get("from"), r.get("to")) for r in cov if str(r.get("space") or "").startswith("world") and _num(r.get("from")) and _num(r.get("to"))]
    if not screens:
        return
    for t in _get(P.json.get("bricks/transitions/brick.json") or {}, "content", "transitions", default=[]) or []:
        f = t.get("image")
        if not _num(f) or any(a <= f <= b for a, b in worlds):
            continue
        sc = next((n for a, b, n in screens if a <= f <= b), None)
        if sc is None:
            continue
        for key in ("type", "name", "description", "prompt_en"):
            v = str(t.get(key) or "")
            if re.search(r"\bcamera\b", v, re.I):
                hint("camera", "camera described in a scene without a camera", "bricks/transitions/brick.json",
                     f"transition at f{f} (scene \"{sc}\", screen space): its key \"{key}\" talks about a camera (\"{v[:90]}\")")
                break


def report(res: dict, limit: int = 40) -> str:
    """The result of the check, to read."""
    L = []
    if not res["errors"]:
        L.append(f"consistency check: no gap over {res['files']} files")
    else:
        L.append(f"consistency check: {len(res['errors'])} gap(s) — the package contradicts itself, cuts a text or repeats itself")
        for e in res["errors"][:limit]:
            L.append(f"  [{KINDS.get(e['kind'], e['kind'])}] {e['file']} — {e['rule']}: {e['detail']}")
        if len(res["errors"]) > limit:
            L.append(f"  … and {len(res['errors']) - limit} other(s)")
    if res["to_check"]:
        L.append(f"  to check ({len(res['to_check'])}):")
        for e in res["to_check"][:limit]:
            L.append(f"  [{KINDS.get(e['kind'], e['kind'])}] {e['file']} — {e['detail']}")
    return "\n".join(L)
