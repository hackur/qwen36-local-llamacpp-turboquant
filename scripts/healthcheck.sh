#!/usr/bin/env bash
# Bounded smoke check for any OpenAI-compatible local model profile.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$REPO/scripts/_common.sh"
HEALTHCHECK_PORT="$PORT" exec python3 "$REPO/scripts/healthcheck.py" "$@"
