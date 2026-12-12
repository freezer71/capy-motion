"""`capy stills`: a sheet of numbered frames taken from any video file, without an analysis folder.

`strip`, `frame` and `zoom` work on the video under study (a folder created by `ingest`). A video just made,
a transposition delivered by an agent, a sequence of cut-out images have no analysis folder: this is for
them. With `--against`, the same frame from a second video is placed just below.

The core (`stills_core.py`) is self-contained: `export --transpose` ships it as `tools/sheet.py` to whoever builds.
"""
from __future__ import annotations

from . import stills_core as S


def register(sub):
    p = sub.add_parser("stills", help="sheet of numbered frames taken from any video file or image folder (no analysis folder); "
                                      "--against places the same frame from a second video below")
    S.add_arguments(p)
    p.set_defaults(func=S.run)
