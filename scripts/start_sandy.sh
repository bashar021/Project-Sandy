#!/usr/bin/env bash
# Simple entry point for selecting Sandy's isolated database profile.
set -euo pipefail

SANDY_START_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SANDY_START_MODE="${1:-production}"

case "$SANDY_START_MODE" in
  production)
    exec "$SANDY_START_ROOT/scripts/launch_personal_sandy.sh"
    ;;
  development|dev)
    exec "$SANDY_START_ROOT/scripts/launch_development_sandy.sh"
    ;;
  --help|-h)
    printf '%s\n' \
      'Usage: ./scripts/start_sandy.sh [production|development]' \
      '' \
      'production  Start Sandy with the private production database.' \
      'development Start Sandy with the isolated development database.' \
      '' \
      'With no argument, production is selected.'
    ;;
  *)
    printf 'Unknown Sandy mode: %s\n' "$SANDY_START_MODE" >&2
    printf '%s\n' 'Use: ./scripts/start_sandy.sh [production|development]' >&2
    exit 2
    ;;
esac
