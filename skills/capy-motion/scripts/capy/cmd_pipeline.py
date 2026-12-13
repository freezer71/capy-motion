"""`capy all`: chains the whole automatic extraction on a video, step by step.

Each step is independent: if one fails (missing dependency, video without sound…), the others go on
and the final summary says what is missing.
"""
from __future__ import annotations

import time
from pathlib import Path

from .common import Workdir, info

# (name, arguments, file expected in the working folder, required?)
STEPS = [
    ("shots", ["shots"], "data/shots.json", True),
    ("sheets", ["sheets"], "frames/sheets/overview_01.png", False),
    ("keyframes", ["keyframes"], "data/keyframes.json", False),
    ("motion", ["motion"], "data/motion.json", True),
    ("color", ["color"], "data/color.json", True),
    ("audio", ["audio"], "data/audio.json", False),
    ("text", ["text"], "data/text.json", False),
    ("rhythm", ["rhythm"], "data/rhythm.json", False),
    ("overview", ["overview"], "OVERVIEW.md", False),
]


def register(sub):
    p = sub.add_parser("all", help="full automatic extraction: ingest → shots → sheets → keyframes → motion → color → audio → text → rhythm → overview")
    p.add_argument("source", help="URL, video file, or existing analysis folder")
    p.add_argument("-o", "--out", help="root folder of the analyses (default: ~/capy-motion/analyses, or $CAPY_HOME/analyses)")
    p.add_argument("--here", action="store_true", help="keeps the analysis in ./capy-motion/analyses of the current folder")
    p.add_argument("--name", help="name of the analysis folder")
    p.add_argument("--workdir", help="exact analysis folder")
    p.add_argument("--force", action="store_true", help="redo the steps already done")
    p.add_argument("--skip", default="", help="steps to skip, comma-separated (e.g. text,audio)")
    p.add_argument("--only", default="", help="run only these steps")
    p.set_defaults(func=cmd_all)


def run_step(parser, argv) -> tuple[bool, str]:
    """Runs a subcommand in the same process; returns (success, error message)."""
    try:
        args = parser.parse_args(argv)
        code = args.func(args)
        return (code in (0, None)), "" if code in (0, None) else f"code {code}"
    except SystemExit as e:  # `die()` or argument error
        return (e.code in (0, None)), f"stopped (code {e.code})"
    except Exception as e:  # a step must never bring down the following ones
        return False, f"{type(e).__name__}: {e}"


def cmd_all(args):
    from .cli import build_parser

    parser = build_parser()
    commands = parser.capy_commands

    src = Path(args.source).expanduser()
    if src.is_dir() and (src / "meta.json").exists():
        wd = Workdir(src)
    else:
        argv = ["ingest", args.source] + (["-o", args.out] if args.out else []) + (["--here"] if args.here else [])
        if args.name:
            argv += ["--name", args.name]
        if args.workdir:
            argv += ["--workdir", args.workdir]
        # `ingest` chooses the folder name: let it, then read back the path it announces
        import contextlib
        import io

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok, err = run_step(parser, argv)
        print(buf.getvalue(), end="")
        if not ok:
            print(f"ingest failed: {err}")
            return 1
        line = next((ln for ln in buf.getvalue().splitlines() if ln.startswith("folder:")), None)
        wd = Workdir(line.split(":", 1)[1].strip())

    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    only = {s.strip() for s in args.only.split(",") if s.strip()}
    report = []
    for name, argv, expect, required in STEPS:
        if name in skip or (only and name not in only):
            report.append((name, "skipped", ""))
            continue
        if argv[0] not in commands:
            report.append((name, "unavailable", "command missing from this installation"))
            continue
        target = wd.root / expect
        if target.exists() and not args.force:
            report.append((name, "already done", ""))
            continue
        info(f"\n━━ {name} ━━")
        t0 = time.time()
        ok, err = run_step(parser, argv + [str(wd.root)])
        report.append((name, "ok" if ok else "FAILED", f"{time.time() - t0:.1f}s" + (f" — {err}" if err else "")))

    print("\n━━ summary ━━")
    for name, status, detail in report:
        print(f"  {name:<10} {status:<12} {detail}")
    print(f"\nanalysis folder: {wd.root}")
    if (wd.root / "OVERVIEW.md").exists():
        print(f"read first: {wd.root / 'OVERVIEW.md'}")
    failed = [n for n, s, _ in report if s == "FAILED" and any(n == st[0] and st[3] for st in STEPS)]
    return 1 if failed else 0
