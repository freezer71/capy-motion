"""`capy world`: animals in their habitat, and a journey from the Earth to the nebula.

A folder holds an engine (species with real gaits, plants, clouds, a sky drawn by the graphics card, a sound kit), a trip.js
(where the journey goes) and one scene per stop. `check` refuses what can be seen wrong without rendering; `render` rebuilds
only the pieces whose sources changed, then joins them with the sound.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

from .cmd_character import _browser, _playwright
from .common import die, info, need

SKILL = Path(__file__).resolve().parents[2]
KIT, RENDERER = SKILL / "assets" / "world", SKILL / "assets" / "renderer"
LIB = ["gallop.js", "fauna.js", "decor.js", "penguin.js", "panda.js", "outback.js"]
def _lib(d: Path) -> list[str]:
    return [*(f"engine/{f}" for f in LIB), *(["species.js"] if (d / "species.js").exists() else [])]


HEAD = '<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#080A20;overflow:hidden}canvas,svg{position:absolute;left:0;top:0}</style>'
SVG = '<svg id="s" width="1920" height="1080"></svg>'


def register(sub):
    p = sub.add_parser("world", help="animals in their habitat and a journey over the Earth, out to the planets and the nebula: scenes, sky, sound, joined into one film")
    s = p.add_subparsers(dest="what", metavar="init|species|check|sound|render", required=True)
    q = s.add_parser("init", help="a folder ready to work in: the engine, trip.js (the journey) and an example scene")
    q.add_argument("folder"); q.add_argument("--update", action="store_true", help="refreshes the engine of an existing folder; trip.js and the scenes are left alone"); q.set_defaults(func=cmd_init)
    q = s.add_parser("species", help="one sheet of every animal of the library, standing, walking and running → sheets/species.png")
    q.add_argument("folder"); q.set_defaults(func=cmd_species)
    q = s.add_parser("check", help="planted feet, every scene drawn over its whole length, ids, legs against ground; exits with an error on a problem")
    q.add_argument("folder"); q.set_defaults(func=cmd_check)
    q = s.add_parser("sound", help="runs scenes/<id>.py where there is one, then mixes the scenes and the score of the sky → out/sound.wav")
    q.add_argument("folder"); q.set_defaults(func=cmd_sound)
    q = s.add_parser("render", help="the whole film → out/film.mp4, or one piece (a stop, to_<stop>, retreat)")
    q.add_argument("folder"); q.add_argument("piece", nargs="?", help="only this piece → out/parts/<piece>/v.mp4")
    q.add_argument("-o", "--out"); q.add_argument("--stills", help="with a piece: seconds to render as images instead, e.g. 0,1.5,4")
    q.add_argument("--no-gpu", action="store_true", help="draws the sky on the processor (about ten times slower)")
    q.add_argument("--no-check", action="store_true"); q.set_defaults(func=cmd_render)


def _folder(value: str) -> Path:
    d = Path(value).expanduser().resolve()
    if not (d / "trip.js").exists():
        die(f"{d}: no trip.js here. Start with: capy world init {value}")
    return d


def _tools(d: Path, what: str) -> subprocess.CompletedProcess:
    need("node")
    r = subprocess.run(["node", str(d / "engine" / "tools.mjs"), what, str(d)], text=True, capture_output=True)
    if r.returncode > 1 or (r.returncode and what != "check"):
        die((r.stderr or r.stdout).strip().removeprefix("error: ")[-1500:])
    return r


def _plan(d: Path) -> dict:
    return json.loads(_tools(d, "plan").stdout)


def cmd_init(args):
    d = Path(args.folder).expanduser().resolve()
    if (d / "trip.js").exists() and not args.update:
        die(f"{d}: already a journey folder (--update refreshes its engine and keeps trip.js and the scenes)")
    (d / "scenes").mkdir(parents=True, exist_ok=True)
    shutil.copytree(KIT / "engine", d / "engine", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    for f in ("render.mjs", "runtime.js", "package.json"):
        shutil.copy(RENDERER / f, d / f)
    if not (d / "trip.js").exists():
        shutil.copy(KIT / "trip.js", d / "trip.js"); shutil.copytree(KIT / "scenes", d / "scenes", dirs_exist_ok=True)
    info(f"{d}\n  trip.js   the journey\n  scenes/   one file per stop\nfour finished scenes to read: {KIT / 'examples'}\nnext: write the scenes, capy world check, render <stop> --stills, then render")


def _page(d: Path, p: dict) -> tuple[Path, str]:
    """Writes the page of a piece; a scene is seen through the clouds one dives into and climbs back to."""
    src = lambda *f: "".join(f'<script src="../{x}"></script>' for x in f)
    if p["kind"] == "sky":
        files = ["trip.js", "engine/map.js", "engine/sky.js", "engine/clouds.js", "engine/journey.js"]
        html = HEAD + '<canvas id="c" width="1920" height="1080"></canvas>' + SVG + src(*files) + f'<script>window.ready=ready();window.renderAt=t=>render("{p["id"]}",t);</script>'
    else:
        files = _lib(d) + [p["scene"], "engine/clouds.js"]
        html = HEAD + SVG + "<script>window.NOFADE=1</script>" + src(*files) + (
            f'<script>{{const z0={p["z"]},out={int(p["out"])},inn={int(p.get("in", True))},T1=window.TOTAL,S=x=>{{x=Math.min(1,Math.max(0,x));return x*x*(3-2*x)}},E=document.getElementById("s");'
            "window.renderAt=t=>{const k=inn?1-S((t-.04)/.41):0,e=out?S((t-T1+.45)/.41):0,K=Math.max(k,e),z=1+.28*k*k+.16*e*e;"
            "E.innerHTML='<g transform=\"translate('+(960-960*z)+' '+(540-540*z)+') scale('+z+')\">'+frame(t)+'</g>'+Clouds(K,k>e?z0+t*2.4:z0+.5+(T1-t)*2.4)}}</script>")
    page = d / "pages" / f"{p['id']}.html"
    page.parent.mkdir(exist_ok=True)
    page.write_text(html, encoding="utf-8")
    h = hashlib.sha256(f"{html}{p['frames']}".encode())
    for f in [*files, "render.mjs"]:
        h.update((d / f).read_bytes())
    return page, h.hexdigest()


def _node(d: Path, page: Path, out: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["node", "render.mjs", "--page", str(page), "--out", str(out), "--samples", "1", *args], cwd=d, env=_browser(), text=True, capture_output=True)


def _piece(d: Path, p: dict, fps: int, gpu: bool, stills: str | None = None) -> Path:
    page, key = _page(d, p)
    out = d / "out" / "parts" / p["id"] / "v.mp4"
    mark = out.with_name("key")
    key += "" if gpu or p["kind"] == "scene" else "-cpu"
    if stills is None and out.exists() and mark.exists() and mark.read_text() == key:
        info(f"  {p['id']}: unchanged")
        return out
    if stills is None:
        mark.unlink(missing_ok=True)
    args = ["--fps", str(fps), *(["--stills", stills] if stills else ["--frames", str(p["frames"])]), *(["--workers", "4"] if p["kind"] == "sky" else [])]
    r = _node(d, page, out, *args, *(["--gpu"] if gpu and p["kind"] == "sky" else []))
    if r.returncode and gpu and p["kind"] == "sky" and "WebGL2" in r.stderr + r.stdout:
        info("  no graphics card for the browser: drawing on the processor, about ten times slower")
        r = _node(d, page, out, *args)
    if r.returncode:
        die(f"{p['id']}: rendering failed\n" + (r.stderr or r.stdout)[-1500:])
    if not stills:
        n = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=nb_frames", "-of", "default=nk=1:nw=1", str(out)], text=True, capture_output=True).stdout or 0)
        if n != p["frames"]:
            die(f"{p['id']}: {n} frames rendered for {p['frames']} expected")
        mark.write_text(key)
        info(f"  {p['id']}: {n} frames")
    return out


def cmd_species(args):
    d = _folder(args.folder)
    js = ('const K=Object.keys(X),n0=K.length;window.renderAt=()=>{let o=rect(0,0,1920,1080,"#EBD9B4");K.forEach((k,i)=>{const A=X[k],s=250/Math.max(330,-Math.min(...A.top.map(p=>p[1]))+150),y=(i+1)*1080/n0-12,k2=1080/n0/300;'
          'o+=`<text x="20" y="${y-1080/n0+44}" font-family="Helvetica" font-size="26" fill="#3A1638">${k}</text>`;'
          '[{},{w:1,ph:.1},{w:1,ph:.45},{w:1,gait:"gallop",ph:.15},{w:1,gait:"gallop",ph:.6}].forEach((q,j)=>{if(q.gait&&!A.run)return;o+=F.draw(A,{x:250+j*365,y,s:s*k2,...q}).svg})});document.getElementById("s").innerHTML=o}')
    page = d / "pages" / "species.html"; page.parent.mkdir(exist_ok=True)
    page.write_text(HEAD + SVG + "".join(f'<script src="../{f}"></script>' for f in _lib(d)) + f"<script>{js}</script>", encoding="utf-8")
    _playwright(d)
    r = _node(d, page, d / "sheets" / "x.mp4", "--stills", "0")
    if r.returncode:
        die("rendering failed:\n" + (r.stderr or r.stdout)[-1500:])
    (d / "sheets" / "stills" / "f0000.png").replace(d / "sheets" / "species.png"); (d / "sheets" / "stills").rmdir()
    info(f"{d / 'sheets' / 'species.png'}\nalso in the engine: Penguin (emperor, chick), Panda (adult, cub), Roo (kangaroo, joey), Scorp (scorpion, cricket), played in the examples")


def cmd_check(args):
    r = _tools(_folder(args.folder), "check")
    print(r.stdout, end="")
    return r.returncode


def _sound(d: Path, plan: dict) -> Path:
    from . import world_sound

    for p in plan["pieces"]:
        own = d / "scenes" / f"{p['id']}.py"
        if p["kind"] == "scene" and own.exists():
            r = subprocess.run([sys.executable, str(own)], cwd=d, env={**_browser(), "PYTHONPATH": str(d / "engine")}, text=True, capture_output=True)
            if r.returncode:
                die(f"{own.name}:\n" + r.stderr[-1200:])
    out = d / "out" / "sound.wav"
    r = world_sound.mix(d, plan, out)
    if r["silent"]:
        info(f"  scene(s) without a sound of their own: {', '.join(r['silent'])}")
    return out


def cmd_sound(args):
    d = _folder(args.folder)
    info(str(_sound(d, _plan(d))))


def cmd_render(args):
    d = _folder(args.folder)
    plan = _plan(d)
    need("ffmpeg")
    _playwright(d)
    names = [p["id"] for p in plan["pieces"]]
    if args.piece and args.piece not in names:
        die(f"no piece \"{args.piece}\" ({', '.join(names)})")
    if args.stills:
        if not args.piece:
            die(f"--stills goes with a piece ({', '.join(names)})")
        try:
            frames = ",".join(str(round(float(x) * plan["fps"])) for x in args.stills.split(","))
        except ValueError:
            die("--stills: seconds separated by commas, e.g. 0,1.5,4")
        out = _piece(d, plan["pieces"][names.index(args.piece)], plan["fps"], not args.no_gpu, frames)
        info("\n".join(str(out.parent / "stills" / f"f{int(f):04d}.png") for f in frames.split(",")))
        return 0
    if not args.no_check:
        r = _tools(d, "check")
        if r.returncode:
            print("\n".join(x for x in r.stdout.splitlines() if not x.startswith("ok")), file=sys.stderr)
            die("the check does not pass: correct it (or --no-check to render anyway)")
    parts = [_piece(d, p, plan["fps"], not args.no_gpu) for p in plan["pieces"] if args.piece in (None, p["id"])]
    if args.piece:
        info(str(parts[0]))
        return 0
    wav = _sound(d, plan)
    out = Path(args.out).expanduser().resolve() if args.out else d / "out" / "film.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    lst = d / "out" / "parts" / "list.txt"
    lst.write_text("".join(f"file '{p.relative_to(lst.parent)}'\n" for p in parts))
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(out)], text=True, capture_output=True)
    if r.returncode:
        die("joining failed:\n" + r.stderr[-800:])
    n = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "default=nk=1:nw=1", str(out)], text=True, capture_output=True).stdout.strip()
    if n != str(plan["frames"]):
        die(f"the film has {n} frames for {plan['frames']} expected")
    info(f"{out}  ({n} frames, {plan['frames'] / plan['fps']:.1f} s)")
