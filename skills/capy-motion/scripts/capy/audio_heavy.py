"""Launching of the heavy tools (standalone PEP 723 scripts in `scripts/heavy/`) and model lookup.

Each script declares its dependencies in its header: `uv run --script` installs them on first use in
an isolated environment, without touching the one of `capy`. Models go into the Hugging Face cache or into
`~/.cache/vre/models/`; every download is announced on stderr by the script itself.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .common import die, info, need

HEAVY_DIR = Path(__file__).resolve().parent.parent / "heavy"
MODELS_DIR = Path.home() / ".cache" / "capy" / "models"


def run_script(name: str, args: list[str], what: str) -> None:
    """Runs `heavy/<name>`; stops the command with a clear message if the script fails."""
    script = HEAVY_DIR / name
    if not script.is_file():
        die(f"script not found: {script}")
    need("uv")
    info(f"{what}: running heavy/{name} (isolated environment; the very first run installs its dependencies, "
         "this can take a few minutes)…")
    env = dict(os.environ, HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false", PYTHONWARNINGS="ignore")
    proc = subprocess.run(["uv", "run", "--quiet", "--script", str(script), *[str(a) for a in args]],
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    for line in (proc.stderr or "").splitlines():
        if line.startswith((what + ":", "tags:", "transcribe:", "stems:", "notes:", "music-id:")):
            info(line)
    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or "").strip().splitlines()[-12:])
        die(f"{what}: the script heavy/{name} failed (code {proc.returncode}).\n{tail}")


def find_whisper_model() -> Path | None:
    """ggml model for whisper.cpp: VRE_WHISPER_MODEL variable, then ~/.cache/vre/models/ggml-*.bin, then known models."""
    env = os.environ.get("VRE_WHISPER_MODEL")
    if env and Path(env).expanduser().is_file():
        return Path(env).expanduser()
    if MODELS_DIR.is_dir():
        found = sorted(MODELS_DIR.glob("ggml-*.bin"), key=lambda p: -p.stat().st_size)
        if found:
            return found[0]
    known = Path.home() / "Library/Application Support/Typeless/models/ggml-large-v3-turbo-q5_0.bin"
    return known if known.is_file() else None


def whisper_cli() -> str | None:
    return shutil.which("whisper-cli")
