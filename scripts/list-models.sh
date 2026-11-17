#!/usr/bin/env bash
# List configured model profiles/groups; --primary shows primary artifacts.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ "${1:-}" != "--primary" ]]; then
  exec python3 "$REPO/scripts/models.py" list "$@"
fi
shift
source "$REPO/scripts/_common.sh"

show_artifact() {
  local label="$1" path="$2"
  if [[ ! -e "$path" ]]; then
    printf '%-12s missing (%s)\n' "$label" "$path"
    return 1
  fi
  local real size
  real="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$path")"
  size="$(du -h "$real" | awk '{print $1}')"
  printf '%-12s %-8s %s\n' "$label" "$size" "$real"
}

echo "Qwen3.8-27B Q8_0 (primary profile)"
show_artifact "weights" "$MODEL_FILE"
show_artifact "projector" "$MMPROJ_FILE"
echo "configured   $CTX context tokens (check /props for the running server)"
echo "default      q8_0/turbo3 KV + adaptive chained MTP + vision + agent tools"
