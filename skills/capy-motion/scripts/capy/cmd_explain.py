"""`capy explain`: films that explain (what a thing is made of, how it works, figures that move).

A folder holds the kit (flat drawing, labels, zoom across scales, building from pieces, charts) and film.js, the film itself.
A genre (calm, punch, story, notebook) and a format are chosen at the start. `check` plays every frame and says what can be seen wrong; `render` makes
the video, with the soundtrack built from the cues the film declares.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from .cmd_character import _browser, _playwright
from .common import die, info, need

SKILL = Path(__file__).resolve().parents[2]
KIT, RENDERER = SKILL / "assets" / "explain", SKILL / "assets" / "renderer"
FORMATS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}
GENRES = {"world": "a place invented for the subject, in volume: light, depth, one camera. The way to make a film", "calm": "a lesson: diagrams, names, charts, a few seconds per idea", "punch": "a hook, a social post, an ad: the camera on the thing, huge words, impacts on the beat, sound",
          "story": "someone lives the problem and we understand with them: people who act, a place, the sentences of a book, sound",
          "notebook": "a hand draws the explanation step by step, then the drawing comes alive: a tutorial, a method, a why"}
KITS = {"world": ["three.js", "world.js"], "calm": [], "punch": ["punch.js"], "story": ["punch.js", "story.js"], "notebook": ["notebook.js"]}  # what each genre loads on top of kit.js
ENGINE = [KIT / "kit.js", KIT / "check.mjs", RENDERER / "render.mjs", RENDERER / "package.json"]


def register(sub):
    p = sub.add_parser("explain", help="films that explain: what a thing is made of, a zoom across scales, how it works, animated charts with their sources")
    s = p.add_subparsers(dest="what", metavar="init|voices|voice|closeups|check|sound|render", required=True)
    q = s.add_parser("init", help="a folder ready to work in: the kit, the page and a film.js to replace")
    q.add_argument("folder"); q.add_argument("--genre", choices=list(GENRES), default="world", help="default world. " + "; ".join(f"{k}: {v}" for k, v in GENRES.items())); q.add_argument("--format", choices=list(FORMATS), default="16:9")
    q.add_argument("--update", action="store_true", help="refreshes the kit of an existing folder; film.js and page.html are left alone"); q.set_defaults(func=cmd_init)
    from .explain_voice import PROVIDERS, cmd_voices
    q = s.add_parser("voices", help="samples to listen to, so that the user chooses who speaks → a page with one player per voice")
    q.add_argument("--lang", required=True, help="fr, en, es…"); q.add_argument("--provider", action="append", choices=list(PROVIDERS), help="can be repeated; default: those on this machine, and ElevenLabs if its key is set. " + "; ".join(f"{k}: {v}" for k, v in PROVIDERS.items()))
    q.add_argument("--voice", action="append", help="only this voice; can be repeated"); q.add_argument("--text", help="the sentence to say, best a line of the film"); q.add_argument("--limit", type=int, default=8, help="voices per provider (8)")
    q.add_argument("--describe", action="append", metavar="NAME=DESCRIPTION", help="qwen: invents a voice from a description (age, timbre, tone, pace) and keeps it under this name")
    q.add_argument("--spend", action="store_true", help="ElevenLabs says the sentence itself, which uses the user's credits; without it, its own free samples"); q.add_argument("-o", "--out", default="voices"); q.set_defaults(func=cmd_voices)
    q = s.add_parser("voice", help="the voice of the film: voice/script.json → one sound per line and the second of every word; only the lines that changed are spoken again")
    q.add_argument("folder"); q.add_argument("--pick", help="provider:voice, as written under a sample"); q.add_argument("--again", action="store_true", help="speaks every line again"); q.set_defaults(func=cmd_voice)
    q = s.add_parser("check", help="plays every frame: first frame, empty screens, words cut or over one another, flashes, unsourced figures; exits with an error on a problem")
    q.add_argument("folder"); q.set_defaults(func=cmd_check)
    q = s.add_parser("closeups", help="a film in volume: every named thing alone, from four sides → out/closeups-1.jpg…; look at each before rendering")
    q.add_argument("folder"); q.add_argument("things", nargs="*", help="only these names"); q.add_argument("--at", type=float, default=0, help="at this second (0)"); q.set_defaults(func=cmd_closeups)
    q = s.add_parser("sound", help="the soundtrack alone, from the cues of the film → out/sound.wav"); q.add_argument("folder"); q.set_defaults(func=cmd_sound)
    q = s.add_parser("render", help="the film → out/film.mp4 (after `check`), or still images")
    q.add_argument("folder"); q.add_argument("-o", "--out"); q.add_argument("--fps", type=int, help="default: what the film asks (30, punch 60)"); q.add_argument("--samples", type=int, help="sub-frames of motion blur (world 5, calm 1, punch 3); 1 for a quick draft"); q.add_argument("--audio", help="a soundtrack to join instead of the one built from the cues")
    q.add_argument("--stills", help="seconds to render as images instead of the video, e.g. 0,1.5,4"); q.add_argument("--sheet", action="store_true", help="with --stills: all of them on one numbered sheet → out/sheet.png"); q.add_argument("--no-check", action="store_true"); q.set_defaults(func=cmd_render)


def _folder(value: str) -> Path:
    d = Path(value).expanduser().resolve()
    if not (d / "page.html").exists() or not (d / "check.mjs").exists():
        die(f"{d}: not an explained film. Start with: capy explain init {value}")
    need("node")
    _playwright(d)
    return d


def _check(d: Path) -> subprocess.CompletedProcess:
    r = subprocess.run(["node", "check.mjs", "page.html"], cwd=d, env=_browser(), text=True, capture_output=True)
    if not r.stdout.strip():
        die("the check could not run:\n" + r.stderr[-1200:])
    return r


def _about(d: Path) -> dict:
    """What the page says of itself: length, size, frames a second, motion blur, cues and music."""
    r = subprocess.run(["node", "check.mjs", "page.html", "--info"], cwd=d, env=_browser(), text=True, capture_output=True)
    if r.returncode or not r.stdout.strip():
        die("the film does not open:\n" + r.stderr[-800:])
    a = {"speech": [], **json.loads(r.stdout)}  # a folder made before films could speak says nothing of it
    return a if a["seconds"] else die("film.js gives no duration: film(seconds, (t) => …)")


def _sound(d: Path, a: dict) -> Path:
    from .explain_sound import GROOVES, SOUNDS, build

    out = d / "out" / "sound.wav"
    unknown = build(a["seconds"], a["cues"], a["music"], out, [(x["t"], d / "voice" / f"{x['id']}.wav") for x in a["speech"]])
    if unknown:
        die(f"unknown sound(s): {', '.join(unknown)}\n  sounds: {', '.join(SOUNDS)}\n  grooves: {', '.join(GROOVES)}")
    return out


def cmd_sound(args):
    d = _folder(args.folder)
    a = _about(d)
    if not a["cues"] and not a["music"] and not a["speech"]:
        die("the film declares no sound: say(\"line\", second), hit(second, power, \"hit\"), sound(second, \"whoosh\"), music([[from, to]])")
    info(f"{_sound(d, a)}  ({len(a['cues'])} cues)")


def _sheet(files: list[Path], seconds: list[float], out: Path) -> Path:
    """The stills side by side, the second written on each: to look at moments and transitions in one go."""
    import cv2
    import numpy as np

    cols = min(4, max(1, round(len(files) ** .5)))
    h0, w0 = cv2.imread(str(files[0])).shape[:2]
    k = 800 / max(w0, h0 * 16 / 9 if w0 > h0 else h0)
    w, h = round(w0 * k), round(h0 * k)
    if w0 < h0:
        cols = min(6, len(files))
    sheet = np.full((-(-len(files) // cols) * (h + 8), cols * (w + 8), 3), 60, np.uint8)
    for i, (f, t) in enumerate(zip(files, seconds)):
        im = cv2.resize(cv2.imread(str(f)), (w, h), interpolation=cv2.INTER_AREA)
        cv2.rectangle(im, (w - 112, 0), (w, 30), (40, 40, 40), -1)
        cv2.putText(im, f"{t:g} s", (w - 102, 22), cv2.FONT_HERSHEY_SIMPLEX, .65, (255, 255, 255), 2, cv2.LINE_AA)
        y, x = i // cols * (h + 8), i % cols * (w + 8)
        sheet[y:y + h, x:x + w] = im
        f.unlink()
    cv2.imwrite(str(out), sheet)
    return out


def cmd_init(args):
    d = Path(args.folder).expanduser().resolve()
    if (d / "film.js").exists() and not args.update:
        die(f"{d}: already an explained film (--update refreshes its kit and keeps film.js)")
    d.mkdir(parents=True, exist_ok=True)
    page = d / "page.html"
    kits = [k for ks in KITS.values() for k in ks if f'src="{k}"' in page.read_text()] if page.exists() else KITS[args.genre]
    for f in [*ENGINE, *(KIT / k for k in dict.fromkeys(kits))]:
        shutil.copy(f, d / f.name)
    if not (d / "film.js").exists():
        shutil.copy(KIT / ("film.js" if args.genre == "calm" else f"starters/{args.genre}.js"), d / "film.js")
    if not (d / "page.html").exists():
        w, h = FORMATS[args.format]
        page = (KIT / "page.html").read_text().replace('width="1920" height="1080"', f'width="{w}" height="{h}"')
        (d / "page.html").write_text(page.replace('<script src="film.js">', "".join(f'<script src="{k}"></script>' for k in KITS[args.genre]) + '<script src="film.js">'))
    flat = f"  kit.js and the genre's kit: their comments say what each call does\nfinished flat films to read: {KIT / 'examples'}\nnext: references/explain-flat.md; choose the look from the subject, write film.js"
    info(f"{d}\n  film.js   a bare example: replace all of it\n" + (flat if "world.js" not in (d / "page.html").read_text() else "  world.js   the stage: its comments say what each call does\nnext: references/explain.md; write WORLD.md (the place, the matter, the light, the journey), then film.js") + "\n  capy explain render --stills 0,… --sheet to look, closeups, check, render")


def cmd_voice(args):
    from .explain_voice import cmd_voice as run
    return run(_folder(args.folder), args)


def cmd_closeups(args):
    import cv2
    import numpy as np
    import tempfile

    d = _folder(args.folder)
    (d / "out").mkdir(exist_ok=True)
    for f in (d / "out").glob("closeups-*.jpg"):
        f.unlink()
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run(["node", "check.mjs", "page.html", "--closeups", tmp, "--at", str(args.at), *(["--only", ",".join(args.things)] if args.things else [])], cwd=d, env=_browser(), text=True, capture_output=True)
        if r.returncode:
            die("no close-ups: " + r.stderr.strip()[-600:])
        rows = [x.split("\t") for x in r.stdout.splitlines() if "\t" in x]
        for n in range(0, len(rows), 16):  # four things a sheet
            tiles = []
            for f, name in rows[n:n + 16]:
                im = cv2.imread(f)
                k = 640 / max(im.shape[:2])
                im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
                cv2.putText(im, name.encode("ascii", "replace").decode(), (12, 28), cv2.FONT_HERSHEY_SIMPLEX, .8, (20, 20, 20), 2, cv2.LINE_AA)
                tiles.append(im)
            out = d / "out" / f"closeups-{n // 16 + 1}.jpg"
            cv2.imwrite(str(out), np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)]))
            print(out)


def cmd_check(args):
    r = _check(_folder(args.folder))
    print(r.stdout, end="")
    return r.returncode


def cmd_render(args):
    d = _folder(args.folder)
    out = Path(args.out).expanduser().resolve() if args.out else d / "out" / "film.mp4"
    a = _about(d)
    fps = args.fps or a["fps"]
    cmd = ["node", "render.mjs", "--page", "page.html", "--out", str(out), "--fps", str(fps), "--width", str(a["width"]), "--height", str(a["height"]), *(["--gpu", "--workers", "3"] if a.get("volume") else [])]
    if args.stills:
        for f in (out.parent / "stills").glob("f*.png"):
            f.unlink()  # those of another time would mix with these
        try:
            frames = ",".join(str(round(float(x) * fps)) for x in args.stills.split(","))
        except ValueError:
            die("--stills: seconds separated by commas, e.g. 0,1.5,4")
        r = subprocess.run([*cmd, "--stills", frames], cwd=d, env=_browser(), text=True, capture_output=True)
        if r.returncode:
            die("rendering failed:\n" + r.stderr[-1200:])
        if not args.sheet:
            print(r.stdout, end="")
            return 0
        print(_sheet([Path(x) for x in r.stdout.split()], [float(x) for x in args.stills.split(",")], out.parent / "sheet.png"))
        return 0
    if not args.no_check:
        info("checking every frame first (--no-check if it has just passed)…")
        r = _check(d)
        if r.returncode:
            info("\n".join(x for x in r.stdout.splitlines() if x.startswith("FAIL")))
            die("the check does not pass: correct it (or --no-check to render anyway)")
    need("ffmpeg")
    frames = round(a["seconds"] * fps)
    info(f"rendering {frames} frames, {args.samples or a['blur']} picture(s) each…")
    wav = Path(args.audio).expanduser().resolve() if args.audio else _sound(d, a) if a["cues"] or a["music"] or a["speech"] else None
    r = subprocess.run([*cmd, "--samples", str(args.samples or a["blur"]), "--frames", str(frames), *(["--audio", str(wav)] if wav else [])], cwd=d, env=_browser(), text=True, capture_output=True)
    if r.returncode:
        die("rendering failed:\n" + r.stderr[-1500:])
    # the renderer keeps every frame whole, to join its parts: far too heavy to send
    light = out.with_name(f".{out.stem}-light.mp4")
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(out), "-c:v", "libx264", "-preset", "medium", "-crf", "21" if a.get("volume") else "18", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                        "-color_range", "tv", "-c:a", "copy", "-movflags", "+faststart", str(light)], text=True, capture_output=True)
    if r.returncode:
        die("compressing failed:\n" + r.stderr[-800:])
    light.replace(out)
    n = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "default=nk=1:nw=1", str(out)], text=True, capture_output=True).stdout.strip()
    if n != str(frames):
        die(f"the film has {n} frames for {frames} expected")
    info(f"{out}  ({n} frames, {frames / fps:.1f} s)")
