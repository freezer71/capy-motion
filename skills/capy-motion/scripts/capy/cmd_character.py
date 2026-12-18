"""`capy character`: new characters in the style of a reference, animated with verbs.

Three families share one style and one way of acting: humans (bricks), creatures (body plans of spheres), objects
(an exoskeleton on any drawing). The agent chooses and writes the beats; the engine does the geometry, the angles
and the physics. `check` refuses an animation whose body does not hold together (a sliding foot, a head that does not
follow the pelvis, a jump without a crouch).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .common import capy_home, die, info, need

SKILL = Path(__file__).resolve().parents[2]
KIT, RENDERER = SKILL / "assets" / "characters", SKILL / "assets" / "renderer"
ENGINE = ["engine.js", "bricks.js", "acting.js", "creature.js", "prop.js", "stage.js", "tools.mjs", "scene.html", "sheet.html"]
OWN = ["cast.js", "scene.js"]
STYLES = {"flat": "a basketball player dunks: flat illustration, real joint angles, braids and cloth that follow (human.js, player.js, dunk.js)",
          "ink": "a horse gallops: ink brush on rice paper (ink.js)",
          "riso": "a saxophonist plays: printed poster, halftone dots (riso.js)",
          "paper": "an elephant and its calf walk: cut paper, cast shadows (paper.js)",
          "pixel": "a dragon breathes fire on a knight: 16-bit game (dragon.js, pixel.js)",
          "real": "an old sailor notices us, laughs and waves: sculpted in volume, real light, hair strand by strand; needs a graphics card (real-look.js, real-act.js)"}


def register(sub):
    p = sub.add_parser("character", help="new characters in the style of a reference (humans, animals and fantastic creatures, objects that come alive), animated with verbs")
    s = p.add_subparsers(dest="what", metavar="bricks|init|sheet|check|render|pose|style", required=True)
    s.add_parser("bricks", help="everything that can be chosen: bodies, hair, clothes, body plans, wings, shapes, gestures, moods, verbs").set_defaults(func=cmd_bricks)
    q = s.add_parser("init", help="a folder ready to work in: the engine, cast.js (who plays) and scene.js (what happens), filled with an example")
    q.add_argument("folder")
    q.add_argument("--update", action="store_true", help="refreshes the engine of an existing folder; cast.js and scene.js are left alone")
    q.set_defaults(func=cmd_init)
    q = s.add_parser("sheet", help="one sheet per character, five angles and six moods → sheets/<name>.png: to have approved before animating")
    q.add_argument("folder")
    q.add_argument("names", nargs="*", help="characters (default: the whole cast)")
    q.set_defaults(func=cmd_sheet)
    q = s.add_parser("check", help="the movement, joint by joint: feet, pelvis, chest, head, hands, jumps; exits with an error if the body does not hold together")
    q.add_argument("folder")
    q.add_argument("--sabotage", choices=["head", "feet"], help="breaks the movement on purpose, to prove that the check sees it")
    q.set_defaults(func=cmd_check)
    q = s.add_parser("render", help="the scene → out/scene.mp4 (after `check`), or still frames")
    q.add_argument("folder")
    q.add_argument("-o", "--out")
    q.add_argument("--stills", help="frames to render as images instead of the video, e.g. 0,45,90")
    q.add_argument("--audio")
    q.add_argument("--samples", type=int, default=1, help="sub-frames of motion blur (default: 1, none, as in flat design)")
    q.add_argument("--no-check", action="store_true")
    q.set_defaults(func=cmd_render)
    q = s.add_parser("style", help="six finished scenes, each in its own style (flat, ink, riso, paper, pixel, real): without a name, the list; with a name and a folder, its source to adapt and its video")
    q.add_argument("name", nargs="?", choices=list(STYLES))
    q.add_argument("folder", nargs="?")
    q.add_argument("--stills", help="frames to render as images instead of the video, e.g. 0,30,60")
    q.add_argument("--duration", type=float, help="seconds (default: 2.8; for real, the sum of its beats)")
    q.set_defaults(func=cmd_style)
    q = s.add_parser("pose", help="one character in one pose, on a transparent background, for a slide or a page → .svg or .png")
    q.add_argument("folder")
    q.add_argument("name")
    q.add_argument("--do", default="{}", help='the pose, as an action: \'{"gesture": "point", "mood": "happy"}\'')
    q.add_argument("--facing", help="front, half-right, right, back, … or degrees")
    q.add_argument("-o", "--out", required=True)
    q.add_argument("--height", type=int, default=1200, help="height of the PNG in pixels")
    q.set_defaults(func=cmd_pose)


def _folder(value: str) -> Path:
    d = Path(value).expanduser().resolve()
    if not (d / "cast.js").exists():
        die(f"{d}: no cast.js here. Start with: capy character init {value}")
    return d


def _browser() -> dict:
    """Environment for the renderer: Playwright's own browser if it is there, otherwise one it left in its cache in another version."""
    env = dict(os.environ)
    if not env.get("CAPY_CHROME"):
        roots = [Path.home() / "Library/Caches/ms-playwright", Path.home() / ".cache/ms-playwright"]
        found = [f for r in roots if r.is_dir() for d in r.glob("chromium_headless_shell-*") for f in d.glob("*/*") if f.name in ("chrome-headless-shell", "headless_shell")]
        if found:
            env["CAPY_CHROME"] = str(max(found, key=lambda f: int(f.parents[1].name.rsplit("-", 1)[1])))
    return env


def _playwright(d: Path) -> None:
    """Gives the folder a node_modules: the one of an existing production, otherwise a shared install (announced)."""
    link = d / "node_modules"
    if (link / "playwright").exists():
        return
    if link.is_symlink():
        link.unlink()
    shared = Path.home() / ".cache" / "capy" / "renderer"
    for c in [shared / "node_modules", *sorted(capy_home().glob("*/*/node_modules"))]:
        if (c / "playwright").exists():
            link.symlink_to(c.resolve())
            return
    need("npm")
    info("installing Playwright once, shared by all the productions (network: npm)…")
    shared.mkdir(parents=True, exist_ok=True)
    shutil.copy(RENDERER / "package.json", shared / "package.json")
    if subprocess.run(["npm", "install", "--silent"], cwd=shared).returncode:
        die("npm install failed: see the message above")
    link.symlink_to(shared / "node_modules")


def _tools(*args: str, capture: bool = False) -> subprocess.CompletedProcess:
    need("node")
    folder = Path(args[1]) if len(args) > 1 else None
    tool = folder / "tools.mjs" if folder and (folder / "tools.mjs").exists() else KIT / "tools.mjs"
    return subprocess.run(["node", str(tool), *args], text=True, capture_output=capture)


def _render(d: Path, *args: str) -> None:
    _playwright(d)
    r = subprocess.run(["node", "render.mjs", *args], cwd=d, env=_browser(), text=True, capture_output=True)
    if r.returncode:
        die("rendering failed:\n" + (r.stderr or r.stdout)[-1500:])


def cmd_bricks(args):
    return _tools("bricks").returncode


def cmd_init(args):
    d = Path(args.folder).expanduser().resolve()
    if (d / "cast.js").exists() and not args.update:
        die(f"{d}: already a character folder (--update refreshes its engine and keeps cast.js and scene.js)")
    d.mkdir(parents=True, exist_ok=True)
    for f in ENGINE:
        shutil.copy(KIT / f, d / f)
    for f in ("render.mjs", "runtime.js", "package.json"):
        shutil.copy(RENDERER / f, d / f)
    for f in OWN:
        if not (d / f).exists():
            shutil.copy(KIT / f, d / f)
    info(f"{d}\n  cast.js   who plays\n  scene.js  what happens\nnext: capy character sheet {args.folder}  → have the sheets approved, then write scene.js, check, render")


def cmd_sheet(args):
    d = _folder(args.folder)
    code = "const w=globalThis;w.window=w;const fs=require('fs'),vm=require('vm');for(const f of ['runtime.js','engine.js','bricks.js','acting.js','creature.js','prop.js','cast.js'])vm.runInThisContext(fs.readFileSync(f,'utf8'),{filename:f});console.log(JSON.stringify(Object.keys(CAST)))"
    r = subprocess.run([need("node") or "node", "--input-type=commonjs", "-e", code], cwd=d, text=True, capture_output=True)
    if r.returncode:
        msg = [x for x in r.stderr.splitlines() if "Error:" in x]
        die("cast.js: " + (msg[0].split("Error:", 1)[1].strip() if msg else r.stderr[-400:]))
    cast = json.loads(r.stdout)
    bad = [n for n in args.names if n not in cast]
    if bad:
        die(f"no \"{bad[0]}\" in cast.js ({', '.join(cast)})")
    names = args.names or cast
    _render(d, "--page", "sheet.html", "--fps", "1", "--stills", ",".join(str(cast.index(n)) for n in names), "--out", "sheets/x.mp4")
    for n in names:
        (d / "sheets" / "stills" / f"f{cast.index(n):04d}.png").replace(d / "sheets" / f"{n}.png")
        info(str(d / "sheets" / f"{n}.png"))
    shutil.rmtree(d / "sheets" / "stills", ignore_errors=True)


def cmd_check(args):
    return _tools("check", str(_folder(args.folder)), *(["--sabotage", args.sabotage] if args.sabotage else [])).returncode


def cmd_render(args):
    d = _folder(args.folder)
    r = _tools("check", str(d), capture=True)
    if r.returncode == 2:  # the scene cannot even be read: say why, rather than let the browser fail
        die(r.stderr.strip().removeprefix("error: "))
    if not args.no_check and not args.stills:
        if r.returncode:
            print(r.stdout + r.stderr, file=sys.stderr)
            die("the movement does not pass the check: correct scene.js (or --no-check to render anyway)")
    code = "const w=globalThis;w.window=w;const fs=require('fs'),vm=require('vm');for(const f of ['runtime.js','engine.js','bricks.js','acting.js','creature.js','prop.js','cast.js','scene.js'])vm.runInThisContext(fs.readFileSync(f,'utf8'),{filename:f});const S=SCENE;console.log(JSON.stringify([S.width||1920,S.height||1080,S.fps||30,S.duration]))"
    r = subprocess.run(["node", "--input-type=commonjs", "-e", code], cwd=d, text=True, capture_output=True)
    if r.returncode:
        die("scene.js: " + r.stderr[-500:])
    w, h, fps, dur = json.loads(r.stdout)
    out = Path(args.out).expanduser().resolve() if args.out else d / "out" / "scene.mp4"
    _render(d, "--page", "scene.html", "--width", str(w), "--height", str(h), "--fps", str(fps), "--samples", str(args.samples), "--out", str(out),
            *(["--stills", args.stills] if args.stills else ["--frames", str(round(dur * fps))]), *(["--audio", str(Path(args.audio).expanduser().resolve())] if args.audio else []))
    info(str(out.parent / "stills" if args.stills else out))


def cmd_pose(args):
    d, out = _folder(args.folder), Path(args.out).expanduser().resolve()
    if out.suffix not in (".svg", ".png"):
        die("-o must end in .svg or .png")
    try:
        json.loads(args.do)
    except ValueError as e:
        die(f"--do is not JSON: {e}")
    r = _tools("pose", str(d), args.name, args.do, *([args.facing] if args.facing else []), capture=True)
    if r.returncode:
        die((r.stderr or r.stdout).strip())
    _playwright(d)
    out.parent.mkdir(parents=True, exist_ok=True)
    js = ("import{chromium}from'playwright';import fs from'node:fs';const[o,h]=process.argv.slice(1),g=fs.readFileSync(0,'utf8');const b=await chromium.launch(process.env.CAPY_CHROME?{executablePath:process.env.CAPY_CHROME}:{});"
          "const p=await b.newPage();await p.setContent(`<style>*{margin:0}svg{display:block}</style><svg xmlns='http://www.w3.org/2000/svg' id='s'><g id='g'>${g}</g></svg>`);"
          "const s=await p.evaluate(h=>{const b=g.getBBox(),m=12,v=[b.x-m,b.y-m,b.width+2*m,b.height+2*m],k=h/v[3],w=Math.round(v[2]*k);s.setAttribute('viewBox',v.map(x=>x.toFixed(1)).join(' '));s.setAttribute('width',w);s.setAttribute('height',h);return{w,svg:s.outerHTML}},+h);"
          "if(o.endsWith('.svg'))fs.writeFileSync(o,s.svg);else{await p.setViewportSize({width:s.w,height:+h});await p.screenshot({path:o,omitBackground:true})}await b.close()")
    q = subprocess.run(["node", "--input-type=module", "-e", js, str(out), str(args.height)], cwd=d, env=_browser(), input=r.stdout, text=True, capture_output=True)
    if q.returncode:
        die("pose: " + q.stderr[-600:])
    info(str(out))


def _story(d: Path) -> float:
    """Length of the realistic film: the sum of the beats written in real-act.js."""
    r = subprocess.run(["node", "-e", "const v=require('vm'),f=require('fs'),c=v.createContext({});v.runInContext(f.readFileSync(process.argv[1],'utf8')+';this.D=DUR',c);console.log(c.D)", str(d / "real-act.js")], text=True, capture_output=True)
    if r.returncode:
        die("real-act.js:\n" + r.stderr[-800:])
    return round(float(r.stdout), 3)


def cmd_style(args):
    if not args.name:
        for k, v in STYLES.items():
            print(f"{k:7} {v}")
        return
    if not args.folder:
        die(f"give a folder: capy character style {args.name} <folder>")
    d, src, world = Path(args.folder).expanduser().resolve(), KIT / "styles", SKILL / "assets" / "world"
    d.mkdir(parents=True, exist_ok=True)
    real = args.name == "real"
    if real:
        src = src / "real"
    files = [*src.glob("*.js"), RENDERER / "render.mjs"] if real else [f for f in src.glob("*.js")] + [world / "engine" / f for f in ("gallop.js", "fauna.js", "decor.js")] + [world / "examples" / "species-takhi.js", RENDERER / "render.mjs"]
    for f in files:
        if not (d / f.name).exists():  # what was adapted in the folder is never overwritten
            shutil.copy(f, d / f.name)
    page = d / f"{args.name}.html"
    if not page.exists():
        page.write_text((src / "page.html").read_text().replace('STYLE="flat"', f'STYLE="{args.name}"'))
    out = d / "out" / f"{args.name}.mp4"
    out.parent.mkdir(exist_ok=True)
    gpu = ["--gpu", "--workers", "2"] if real else []
    if args.stills:
        _render(d, "--page", page.name, "--out", str(out), "--fps", "30", "--samples", "1", "--stills", args.stills, *gpu)
        info(f"{out.parent / 'stills'}")
        return
    _render(d, "--page", page.name, "--out", str(out), "--fps", "30", "--samples", "1", "--duration", str(args.duration or (_story(d) if real else 2.8)), *gpu)
    if args.name == "pixel":  # 320 x 180, 40 colors, no smoothing: that is what makes it a game
        need("ffmpeg")
        raw = out.with_name("pixel_full.mp4")
        out.rename(raw)
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(raw), "-filter_complex", "fps=15,scale=320:180:flags=area,split[a][b];[a]palettegen=max_colors=40:reserve_transparent=0[p];[b][p]paletteuse=dither=none,scale=1920:1080:flags=neighbor,fps=30,format=yuv420p", "-crf", "15", str(out)], text=True, capture_output=True)
        if r.returncode:
            die("reduction to pixels failed:\n" + r.stderr[-800:])
    info(str(out))
