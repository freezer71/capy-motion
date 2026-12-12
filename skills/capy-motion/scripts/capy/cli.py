"""`capy` entry point: discovers the `cmd_*.py` modules and their subcommands.

Each `cmd_xxx.py` module exposes `register(sub)`, which adds one or more
subcommands to the argument parser (`sub.add_parser(...)`) and attaches
`set_defaults(func=...)` to them.
"""
from __future__ import annotations

import argparse
import importlib
import pkgutil
import sys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="capy",
        description="Video reverse engineering: extracts the shots, motion, color, text, typography, audio and rhythm of a video, locally.",
    )
    sub = parser.add_subparsers(dest="command", metavar="command")
    import capy

    for mod in sorted(pkgutil.iter_modules(capy.__path__), key=lambda m: m.name):
        if not mod.name.startswith("cmd_"):
            continue
        module = importlib.import_module(f"capy.{mod.name}")
        if hasattr(module, "register"):
            module.register(sub)
    parser.capy_commands = set(sub.choices)  # names of the available subcommands (used by `capy all` and `capy compare`)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        result = args.func(args)
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    sys.exit(main())
