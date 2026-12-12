"""`capy media`: makes stand-in images locally from descriptions (fast diffusion model).

Used for reproduction: the generated photos and shots of the original cannot be remade identically, but
equivalent ones can be generated from their description in the blueprint — never from the original's pixels.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from .common import die, info, need


def register(sub):
    p = sub.add_parser("media", help="stand-in images generated locally from descriptions (JSON of prompts) → image folder")
    p.add_argument("spec", help='JSON: {"style": "…", "items": [{"id": "lotus", "prompt": "…", "width": 768, "height": 432, "seed": 1}, …]}')
    p.add_argument("-o", "--out", required=True, help="output folder")
    p.add_argument("--model", default="SimianLuo/LCM_Dreamshaper_v7", help="diffusion model (Hugging Face), downloaded once")
    p.add_argument("--steps", type=int, default=6)
    p.add_argument("--force", action="store_true", help="redo the images already present")
    p.set_defaults(func=cmd_media)


def cmd_media(args):
    need("uv")
    script = Path(__file__).resolve().parent.parent / "heavy" / "gen_media.py"
    if not Path(args.spec).is_file():
        die(f"prompt file not found: {args.spec}")
    info("generating images locally (first use: installing the environment and downloading the model, several GB)…")
    cmd = ["uv", "run", "--quiet", "--script", str(script), str(args.spec), "-o", str(args.out), "--model", args.model, "--steps", str(args.steps)]
    if args.force:
        cmd.append("--force")
    return subprocess.run(cmd, stdin=subprocess.DEVNULL).returncode
