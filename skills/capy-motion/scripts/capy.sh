#!/usr/bin/env bash
# Launcher of the capy toolbox: creates the Python environment on the first call, then runs the command.
# Usage: capy.sh <command> [arguments]   (capy.sh --help for the list)
set -euo pipefail
SRC="${BASH_SOURCE[0]}"
while [ -L "$SRC" ]; do
  DIR="$(cd -P "$(dirname "$SRC")" && pwd)"
  SRC="$(readlink "$SRC")"
  [[ "$SRC" != /* ]] && SRC="$DIR/$SRC"
done
HERE="$(cd -P "$(dirname "$SRC")" && pwd)"
if ! command -v uv >/dev/null 2>&1; then
  echo "capy: uv is required (https://docs.astral.sh/uv/): brew install uv" >&2
  exit 127
fi
exec uv run --quiet --project "$HERE" capy "$@"
