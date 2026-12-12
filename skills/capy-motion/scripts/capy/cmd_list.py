"""`capy list`: what is already there. The analyses, their export packages, and the videos made from them.

Looks in `<root>/capy-motion/` (analyses/, reproductions/, transpositions/) and, for folders made before that
layout, in `<root>/analyses`, `<root>/reproductions`, `<root>/transpositions` (or `declinaisons`). Every path is printed absolute,
ready to give to `capy remake`, `capy review` or anything else.
"""
from __future__ import annotations

import json
from pathlib import Path

from .common import die

EXPORTS = ("export", "export-selection", "export-transposition")


def register(sub):
    p = sub.add_parser("list", help="lists the analyses, their export packages and the videos made from them, with absolute paths")
    p.add_argument("what", nargs="?", choices=("all", "analyses", "exports", "videos"), default="all",
                   help="analyses: the videos taken apart; exports: the packages (export/, export.zip…); "
                        "videos: the reproductions and transpositions. Default: all")
    p.add_argument("name", nargs="?", help="only the entries whose name contains this")
    p.add_argument("--root", default=".", help="folder holding ./capy-motion (default: current folder)")
    p.add_argument("--all", action="store_true", help="every video file of a production, not only the 3 most recent")
    p.add_argument("--json", action="store_true", help="prints JSON instead of text")
    p.set_defaults(func=cmd_list)


def _size(p: Path) -> int:
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def _mb(n: int) -> str:
    return f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{n / 1e3:.0f} kB"


def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


OLDER = {"transpositions": ("transpositions", "declinaisons")}  # names used before ./capy-motion/


def _bases(root: Path, kind: str) -> list[Path]:
    return [b for b in (root / "capy-motion" / kind, *(root / k for k in OLDER.get(kind, (kind,)))) if b.is_dir()]


def _analyses(root: Path) -> list[dict]:
    out = []
    for base in _bases(root, "analyses"):
        for d in sorted(base.iterdir()):
            if not (d.is_dir() and (d / "meta.json").exists() and (d / "data").is_dir()):
                continue
            meta = _read(d / "meta.json")
            v = meta.get("video") or {}
            plat = meta.get("platform") or {}
            card = _read(d / "export" / "card.json").get("source") or {}
            exports = []
            for e in EXPORTS:
                for p in (d / e, d / f"{e}.zip"):
                    if p.exists():
                        exports.append({"kind": e, "path": str(p), "zip": p.suffix == ".zip", "size": _size(p)})
            out.append({
                "name": d.name, "path": str(d),
                "title": card.get("title") or plat.get("title"),
                "source": plat.get("webpage_url") or meta.get("source"),
                "width": v.get("width"), "height": v.get("height"), "fps": v.get("fps"),
                "duration": v.get("duration") or (meta.get("container") or {}).get("duration"),
                "blueprint": (d / "BLUEPRINT.md").exists(), "analysis": (d / "ANALYSIS.md").exists(),
                "exports": exports,
            })
    return out


def _videos(root: Path) -> list[dict]:
    out = []
    for kind in ("reproductions", "transpositions"):
        for base in _bases(root, kind):
            for d in sorted(base.iterdir()):
                if not d.is_dir():
                    continue
                rm = _read(d / "remake.json")
                vids = sorted((d / "out").glob("*.mp4"), key=lambda f: f.stat().st_mtime, reverse=True) if (d / "out").is_dir() else []
                gifs = sorted((d / "out").glob("*.gif")) if (d / "out").is_dir() else []
                out.append({
                    "name": d.name, "path": str(d), "kind": kind[:-1],
                    "from": rm.get("analysis") or rm.get("source"),
                    "prompt": rm.get("prompt"),
                    "scenario": (d / "SCENARIO.md").exists() or (d / "modules" / "SCENARIO.md").exists(),
                    "videos": [{"path": str(f), "size": f.stat().st_size} for f in vids],
                    "gifs": [str(f) for f in gifs],
                })
    return out


def _dur(a: dict) -> str:
    bits = []
    if a.get("duration"):
        bits.append(f"{float(a['duration']):.1f} s")
    if a.get("width"):
        bits.append(f"{a['width']}×{a['height']}")
    if a.get("fps"):
        bits.append(f"{float(a['fps']):g} fps")
    return ", ".join(bits)


def cmd_list(args):
    root = Path(args.root).expanduser().resolve()
    if not _bases(root, "analyses") and not _bases(root, "reproductions") and not _bases(root, "transpositions"):
        die(f"nothing in {root / 'capy-motion'}: run `capy all <link>` here first, or give --root")
    keep = (lambda n: args.name.lower() in n.lower()) if args.name else (lambda n: True)
    analyses = [a for a in _analyses(root) if keep(a["name"])] if args.what in ("all", "analyses", "exports") else []
    videos = [v for v in _videos(root) if keep(v["name"])] if args.what in ("all", "videos") else []
    if args.what == "exports":
        analyses = [a for a in analyses if a["exports"]]

    if args.json:
        print(json.dumps({"root": str(root), "analyses": analyses, "videos": videos}, ensure_ascii=False, indent=1))
        return

    if args.what in ("all", "analyses", "exports"):
        print(f"Analyses ({len(analyses)})" + ("" if args.what != "exports" else ", with an export package"))
        for a in analyses:
            done = [w for w, ok in (("blueprint", a["blueprint"]), ("analysis", a["analysis"])) if ok]
            print(f"\n  {a['name']}" + (f" — {_dur(a)}" if _dur(a) else ""))
            if a["title"]:
                print(f"    {a['title']}")
            print(f"    {a['path']}")
            if args.what != "exports" and done:
                print(f"    written: {', '.join(done)}")
            if a["exports"]:
                for e in a["exports"]:
                    print(f"    {e['kind'] + (' (zip)' if e['zip'] else ''):<26} {_mb(e['size']):>9}  {e['path']}")
            elif args.what != "exports":
                print("    no export yet: capy export " + a["path"] + " --zip")
        if not analyses:
            print("  none")
    if args.what in ("all", "videos"):
        if args.what == "all":
            print()
        print(f"Videos made ({len(videos)})")
        for v in videos:
            print(f"\n  {v['name']} — {v['kind']}" + (f", from {Path(v['from']).name}" if v["from"] else ""))
            print(f"    {v['path']}")
            if v["prompt"]:
                print(f"    prompt: {v['prompt'][:100]}{'…' if len(v['prompt']) > 100 else ''}")
            shown = v["videos"] if args.all else v["videos"][:3]
            for f in shown:
                print(f"    {_mb(f['size']):>9}  {f['path']}")
            if len(shown) < len(v["videos"]):
                print(f"    … {len(v['videos']) - len(shown)} older video files (--all)")
            for g in v["gifs"]:
                print(f"    {'gif':>9}  {g}")
            if not v["videos"]:
                print("    no video yet" + (" (scenario written)" if v["scenario"] else ""))
        if not videos:
            print("  none")
