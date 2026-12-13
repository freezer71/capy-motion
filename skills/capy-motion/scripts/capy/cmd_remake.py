"""`capy remake`: the way back. From an analysis or an export package, prepares the folder where a video is made.

`all` takes a video apart; `remake` starts from what came out of it and sets up the production:
- with no prompt, a **reproduction** of the same video (the blueprint, the render engine, the fonts, the
  clean-room brief);
- with a prompt ("a video for my site, about …"), a **transposition**: the bricks that do not depend on the
  subject, the scenario to fill, the brief for whoever makes it, and the prompt kept word for word.

It only prepares: the scenario is written by the agent that runs the skill (and validated by the user), the
video by another agent that never sees the original. `NEXT.md` in the folder says what is left to do.
"""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path

from .common import capy_home, die, info, place, places

SKILL = Path(__file__).resolve().parents[2]
RENDERER = SKILL / "assets" / "renderer"
TEMPLATES = SKILL / "assets"
FONT_CACHE = Path.home() / ".cache" / "capy" / "fonts"
URL = re.compile(r"https?://[^\s)>\]\"']+")


def register(sub):
    p = sub.add_parser("remake", help="the way back: from an analysis or an export package, prepares the folder to make a video "
                                    "(no prompt: a reproduction; with a prompt: a transposition on your subject) → BRIEF.md, NEXT.md")
    p.add_argument("source", help="name of an analysis (searched in ~/capy-motion/analyses, then ./capy-motion/analyses and ./analyses), or the path of an analysis folder, "
                                  "of an export package (export/, export-transposition/) or of export.zip")
    p.add_argument("prompt", nargs="*", help="what the new video is about, in your words (URLs and folders it names are noted). "
                                             "Leave empty to reproduce the same video")
    p.add_argument("-o", "--out", help="production folder (default: ~/capy-motion/transpositions/<name> with a prompt, ~/capy-motion/reproductions/<name> without)")
    p.add_argument("--here", action="store_true", help="makes the production in ./capy-motion of the current folder")
    p.add_argument("--name", help="name of the production (default: derived from the prompt, or from the source)")
    p.add_argument("--product", help="project or brand folder of the product: its resources are inventoried into <out>/product (capy kit --copy)")
    p.add_argument("--root", default=".", help="project folder also searched for ./capy-motion/analyses when the source is a name, after the global folder (default: current folder)")
    p.add_argument("--force", action="store_true", help="writes into a production folder that already exists")
    p.set_defaults(func=cmd_remake)


# ---------------------------------------------------------------- finding what was given

def _kind(d: Path) -> str | None:
    if (d / "meta.json").exists() and (d / "data").is_dir():
        return "analysis"
    if (d / "SCENARIO.md").exists() and (d / "bricks").is_dir():
        return "transposition"
    if (d / "card.json").exists() and (d / "bricks").is_dir():
        return "export"
    return None


def _resolve(source: str, root: Path, scratch: Path):
    """→ (kind, folder, analysis folder or None)."""
    p = Path(source).expanduser()
    if p.exists():
        p = p.resolve()
        home = p.parent  # where the package was found: an analysis folder holds its own export/ and export.zip
        if p.is_file() and p.suffix == ".zip":
            dest = scratch / "package"
            with zipfile.ZipFile(p) as z:
                z.extractall(dest)
            inner = [d for d in [dest, *dest.iterdir()] if d.is_dir() and _kind(d)]
            if not inner:
                die(f"{p}: no export package found in this archive")
            p = inner[0]
        if not p.is_dir():
            die(f"{p}: neither a folder nor an export.zip")
        k = _kind(p)
        if not k:
            die(f"{p}: not an analysis (meta.json + data/), nor an export package (card.json + bricks/), "
                f"nor a transposition package (SCENARIO.md + bricks/)")
        parent = home if _kind(home) == "analysis" else None
        return k, p, (p if k == "analysis" else parent)
    bases = places("analyses", root)  # the global folder, then the project folder (and its older layout)
    if not bases:
        die(f"no folder {capy_home() / 'analyses'}: give the path of the analysis or of the package, or --root")
    cands = []
    for base in bases:
        exact = base / source
        found = [exact] if exact.is_dir() else sorted(d for d in base.iterdir() if d.is_dir() and source.lower() in d.name.lower())
        found = [d for d in found if _kind(d) == "analysis"]
        if exact.is_dir() and _kind(exact) == "analysis":
            cands = [exact]
            break
        cands += found
    if not cands:
        known = sorted(d.name for b in bases for d in b.iterdir() if d.is_dir())
        die(f"no analysis named like \"{source}\" in {' or '.join(map(str, bases))} ({', '.join(known) or 'empty'})")
    if len(cands) > 1:
        die(f"\"{source}\" matches several analyses: {', '.join(d.name for d in cands)}. Give the exact name")
    return "analysis", cands[0], cands[0]


def _video_format(analysis: Path | None, package: Path | None) -> dict:
    if analysis and (analysis / "meta.json").exists():
        v = json.loads((analysis / "meta.json").read_text(encoding="utf-8")).get("video") or {}
        return {"width": v.get("width"), "height": v.get("height"), "fps": v.get("fps"), "frames": v.get("n_frames"), "duration": v.get("duration")}
    for name in ("SCENARIO.md", "CARD.md", "README.md"):
        f = package / name if package else None
        if f and f.exists():
            m = re.search(r"([\d.]+) s[,·] *(\d+) × (\d+) *[,·] *([\d.]+) fps *[,·] *(\d+) frames", f.read_text(encoding="utf-8"))
            if m:
                return {"duration": float(m[1]), "width": int(m[2]), "height": int(m[3]), "fps": float(m[4]), "frames": int(m[5])}
    if package and (package / "card.json").exists():
        v = json.loads((package / "card.json").read_text(encoding="utf-8")).get("source") or {}
        if isinstance(v, dict) and v.get("width"):
            return {"width": v["width"], "height": v["height"], "fps": v.get("fps"), "frames": v.get("images"), "duration": v.get("duration_s")}
    return {}


def _slug(text: str, fallback: str) -> str:
    site = URL.search(text)
    if site:
        host = re.sub(r"^www\.", "", re.sub(r"^https?://", "", site[0]).split("/")[0])
        return re.sub(r"[^a-z0-9]+", "-", host.rsplit(".", 1)[0].lower()).strip("-") or fallback
    import unicodedata
    plain = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    words = [w for w in re.findall(r"[a-z0-9]+", plain) if len(w) > 3][:4]
    s = "-".join(words)[:40]
    return s or fallback


def _copy(src: Path, dst: Path):
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True)
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _fonts(analysis: Path | None, out: Path) -> list[str]:
    """Copies the fonts the blueprint names, when the cache of `fonts-fetch` holds them."""
    if not analysis or not FONT_CACHE.is_dir():
        return []
    try:
        bp = json.loads((analysis / "blueprint.json").read_text(encoding="utf-8"))
    except Exception:
        return []
    names = json.dumps(bp.get("fonts") or {}).lower()
    got = []
    for f in FONT_CACHE.rglob("*"):
        if f.suffix.lower() in {".ttf", ".otf", ".woff2", ".woff"} and re.sub(r"[-_ ]", "", f.stem.split("-")[0].lower()) in re.sub(r"[-_ ]", "", names):
            _copy(f, out / "fonts" / f.name)
            got.append(f.name)
    return sorted(set(got))


def _fill(template: str, values: dict) -> str:
    for k, v in values.items():
        template = template.replace("{{" + k + "}}", str(v))
    return template


# ---------------------------------------------------------------- the command

def cmd_remake(args):
    import tempfile
    scratch = Path(tempfile.mkdtemp(prefix="capy-remake-"))
    try:
        return _make(args, scratch)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _make(args, scratch: Path):
    root = Path(args.root)
    prompt = " ".join(args.prompt).strip()
    mode = "transpose" if prompt else "reproduce"
    out_hint = Path(args.out).resolve() if args.out else None
    kind, pkg, analysis = _resolve(args.source, root, scratch)
    src_name = (analysis or pkg).name if kind != "transposition" else (analysis.name if analysis else pkg.parent.name)
    name = args.name or (_slug(prompt, src_name) if prompt else src_name)
    out = out_hint or (place("transpositions" if prompt else "reproductions", args.here) / name)
    if mode == "transpose" and kind == "export" and not analysis:
        die(f"{args.source} is an export package without its analysis: a transposition needs the analysis folder "
            f"(or a package made with `capy export --transpose`)")
    if out.exists() and any(out.iterdir()) and not args.force:
        die(f"{out} already exists and is not empty: choose another -o, or --force to write into it")
    out.mkdir(parents=True, exist_ok=True)
    fmt = _video_format(analysis, pkg)
    if not fmt.get("frames"):
        die(f"cannot read the format of the video (size, frame rate, frames) from {analysis or pkg}")
    notes = []

    # the render engine, the same for both modes
    for f in ("render.mjs", "runtime.js", "package.json"):
        _copy(RENDERER / f, out / f)
    (out / "src").mkdir(exist_ok=True)
    (out / "out").mkdir(exist_ok=True)

    if mode == "reproduce":
        if analysis:
            for f in ("BLUEPRINT.md", "blueprint.json"):
                if (analysis / f).exists():
                    _copy(analysis / f, out / f)
            for f in ("audio_cues.json",):
                if (analysis / f).exists():
                    _copy(analysis / f, out / f)
            synth = sorted((analysis / "audio").glob("*synth*.wav")) if (analysis / "audio").is_dir() else []
            if synth:
                _copy(synth[0], out / "audio.wav")
            else:
                notes.append("no resynthesized soundtrack: `capy synth <analysis>` makes one, otherwise the reproduction is silent")
            if not (out / "BLUEPRINT.md").exists():
                die(f"{analysis} has no BLUEPRINT.md: write the blueprint first (workflow, step 3), or give the export package")
        else:
            _copy(pkg, out / "package")
            notes.append("reproduction from the export package alone (no BLUEPRINT.md): the package's CARD.md and bricks are the blueprint")
        fonts = _fonts(analysis, out)
        if not fonts:
            notes.append("no font copied into fonts/: `capy fonts-fetch`, then copy the fonts the blueprint names")
        brief = _fill((TEMPLATES / "reproduction-brief.md").read_text(encoding="utf-8"), {})
        brief = brief.replace("[reproduction folder]", str(out)).replace("[analysis folder]", "the analysis folder")
        brief = (brief.replace("[width]", str(fmt["width"])).replace("[height]", str(fmt["height"]))
                 .replace("[frame rate]", f"{fmt['fps']:g}").replace("[number]", str(fmt["frames"])))
        brief = re.sub(r"^\*Template to adapt.*\n+---\n+", "", brief)
        if not (out / "audio.wav").exists():
            brief = re.sub(r"^- \[`audio_cues.json`.*\n", "", brief, flags=re.M).replace(" [--audio audio.wav]", "")
        else:
            brief = brief.replace("- [`audio_cues.json`", "- `audio_cues.json`").replace("final render.]", "final render.").replace("[--audio audio.wav]", "--audio audio.wav")
        if not (out / "BLUEPRINT.md").exists():
            brief = re.sub(r"^- `BLUEPRINT.md` — .*$", "- `package/` — the export package, which is the blueprint: start with `package/CARD.md`, then "
                           "`package/bricks/` (layout, camera, mechanics, timing…) and `package/sequences/` (one module per sequence).", brief, flags=re.M)
            brief = re.sub(r"^- `blueprint.json` — .*\n", "", brief, flags=re.M)
        if not fonts:
            brief = re.sub(r"^- `fonts/` — .*\n", "", brief, flags=re.M)
        (out / "BRIEF.md").write_text(brief, encoding="utf-8")
        steps = [
            "Launch a fresh agent with `BRIEF.md` (clean room: it never sees the original nor the analysis folder).",
            "Check the delivered file: `ffprobe`, then `capy stills <out/reproduction.mp4> --frames …`.",
            f"Compare: `capy compare {analysis or '<analysis>'} {out}/out/reproduction.mp4`, then correct the blueprint, not the video.",
        ]
    else:
        modules = out / "modules"
        if kind == "transposition":
            _copy(pkg, modules)
        elif analysis:
            from .cli import main as capy_main
            rc = capy_main(["export", str(analysis), "--transpose", "-o", str(modules)])
            if rc not in (0, None) or not (modules / "SCENARIO.md").exists():
                die(f"the transposition package could not be written from {analysis} (capy export --transpose)")
        else:
            die(f"{pkg} is an export package without its analysis: a transposition needs the analysis folder "
                f"(or a package made with `capy export --transpose`)")
        if args.product:
            from .cli import main as capy_main
            rc = capy_main(["kit", str(Path(args.product).expanduser()), "-o", str(out / "product"), "--copy"])
            if rc not in (0, None):
                notes.append(f"the inventory of {args.product} failed: run `capy kit` by hand")
        urls = URL.findall(prompt)
        paths = [w for w in prompt.split() if w.startswith(("/", "~/")) and Path(w).expanduser().exists()]
        lines = ["# The prompt", "", "Word for word, as the user gave it. The scenario is written from it, and from nothing invented.", "",
                 "> " + prompt.replace("\n", "\n> "), ""]
        if urls:
            lines += ["## Sites it names", "", "Read them before writing the scenario; note here what the product really does, with the page it comes from.", ""]
            lines += [f"- {u}" for u in urls] + [""]
        if paths:
            lines += ["## Folders it names", ""] + [f"- {p} (`capy kit {p} -o {out}/product --copy`)" for p in paths] + [""]
        lines += ["## Facts gathered", "", "(to fill: one line per fact, with its source)", ""]
        (out / "PROMPT.md").write_text("\n".join(lines), encoding="utf-8")
        brief = _fill((TEMPLATES / "make-brief.md").read_text(encoding="utf-8"),
                      {"width": fmt["width"], "height": fmt["height"], "fps": f"{fmt['fps']:g}", "frames": fmt["frames"],
                       "last": fmt["frames"] - 1, "duration": f"{fmt['frames'] / fmt['fps']:.1f}"})
        (out / "BRIEF.md").write_text(brief, encoding="utf-8")
        if not (out / "product").exists():
            notes.append("no product folder: ask once for the project or brand folder (`capy remake … --product <folder>` or `capy kit`); "
                         "otherwise the identity comes from the site and the prompt alone")
        steps = [
            "Read `PROMPT.md`, the sites and folders it names; fill its \"Facts gathered\".",
            "Fill `modules/SCENARIO.md` from those facts, on the grid and the key moments it carries (references/transposition.md, § 3).",
            "**Stop: show the scenario to the user and wait for their go.** A scenario corrected before the making costs nothing.",
            "Then launch a fresh agent with `BRIEF.md` (it never sees the reference).",
            f"Review: `capy review {analysis or '<analysis>'} {out}/out/video.mp4 -o {out}/review --open`, and hand the remarks back in staging words.",
        ]

    nxt = [f"# Next steps — {name}", "", f"Mode: **{'reproduction' if mode == 'reproduce' else 'transposition'}**, from `{pkg}`.",
           f"Format: {fmt['width']} × {fmt['height']}, {fmt['fps']:g} fps, {fmt['frames']} frames.", ""]
    nxt += [f"{i}. [ ] {s}" for i, s in enumerate(steps, 1)]
    if notes:
        nxt += ["", "## To know", ""] + [f"- {n}" for n in notes]
    nxt += ["", "The render engine needs Playwright: `npm install` in this folder (once).", ""]
    (out / "NEXT.md").write_text("\n".join(nxt), encoding="utf-8")
    json.dump({"format": "vre.remake/1", "mode": mode, "source": str(pkg), "analysis": str(analysis) if analysis else None,
               "prompt": prompt or None, "video": fmt, "name": name}, open(out / "remake.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    info(f"{'reproduction' if mode == 'reproduce' else 'transposition'} prepared in {out}")
    for line in nxt[5:]:
        if line:
            print(line)
    return 0
