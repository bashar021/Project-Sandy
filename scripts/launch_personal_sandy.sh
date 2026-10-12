#!/usr/bin/env bash
# Start Sandy's deliberately limited private/local release profile.
# It never enables native sensors, remote devices, external integrations, or
# background voice. Configure GROQ_API_KEY and optionally MODEL_NAME before
# launch. Ollama is not part of the personal release provider path.
set -euo pipefail

SANDY_LAUNCH_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Never inherit SANDY_DATA_DIR from an acceptance/dev shell. Production gets a
# distinct root; SANDY_PERSONAL_DATA_DIR is the explicit override.
SANDY_RELEASE_DATA_DIR="${SANDY_PERSONAL_DATA_DIR:-$HOME/Library/Application Support/Sandy/production}"
case "$SANDY_RELEASE_DATA_DIR" in
  /tmp/*|/private/tmp/*|"$SANDY_LAUNCH_ROOT"/data/*)
    echo "Refusing an ephemeral or development data directory for personal Sandy: $SANDY_RELEASE_DATA_DIR" >&2
    exit 2
    ;;
esac

umask 077
mkdir -p "$SANDY_RELEASE_DATA_DIR"
chmod 700 "$SANDY_RELEASE_DATA_DIR"

export SANDY_DATA_DIR="$SANDY_RELEASE_DATA_DIR"
export SANDY_RELEASE_PROFILE="personal-local-voice-v1"
export MODEL_PROVIDER="${MODEL_PROVIDER:-groq}"
export MODEL_NAME="${MODEL_NAME:-llama-3.3-70b-versatile}"
export MODEL_TEMPERATURE="${MODEL_TEMPERATURE:-0.7}"
export MODEL_MAX_TOKENS="${MODEL_MAX_TOKENS:-1024}"
export MODEL_TIMEOUT="${MODEL_TIMEOUT:-30}"
export MODEL_MAX_RETRIES="${MODEL_MAX_RETRIES:-0}"

cd "$SANDY_LAUNCH_ROOT"
exec ./.venv/bin/python -m src.sandy.interfaces.cli
