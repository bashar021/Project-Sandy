#!/usr/bin/env bash
# Development-only launcher: its data never shares the private release DB.
set -euo pipefail

SANDY_LAUNCH_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SANDY_DEVELOPMENT_ROOT="${SANDY_DEVELOPMENT_DATA_DIR:-$SANDY_LAUNCH_ROOT/data/development}"
mkdir -p "$SANDY_DEVELOPMENT_ROOT"

export SANDY_DATA_DIR="$SANDY_DEVELOPMENT_ROOT"
export SANDY_RELEASE_PROFILE="development"
export MODEL_PROVIDER="${MODEL_PROVIDER:-mock}"
export MODEL_NAME="${MODEL_NAME:-}"

cd "$SANDY_LAUNCH_ROOT"
exec ./.venv/bin/python -m src.sandy.interfaces.cli
