#!/usr/bin/env bash
# Link the primary Qwen artifacts without copying weights.
# Other models and symlinks are preserved. Existing real files are never replaced.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DRY_RUN=0
[[ "${1:-}" == "--dry-run" ]] && DRY_RUN=1

MODELS_ROOT="${MODELS_ROOT:-$HOME/.lmstudio/models}"
WEIGHT_REL="lmstudio-community/Qwen3.8-27B-GGUF/Qwen3.8-27B-Q8_0.gguf"
MMPROJ_REL="lmstudio-community/Qwen3.8-27B-GGUF/mmproj-Qwen3.8-27B-BF16.gguf"
WEIGHT_SRC="$MODELS_ROOT/$WEIGHT_REL"
MMPROJ_SRC="$MODELS_ROOT/$MMPROJ_REL"
WEIGHT_LINK="$REPO/models/qwen38-27b.gguf"
MMPROJ_LINK="$REPO/models/qwen38-27b.mmproj.gguf"

run() {
  if (( DRY_RUN )); then
    printf 'dry-run:'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

[[ -f "$WEIGHT_SRC" ]] || {
  echo "missing Qwen3.8 weights: $WEIGHT_SRC" >&2
  exit 1
}
[[ -f "$MMPROJ_SRC" ]] || {
  echo "missing Qwen3.8 projector: $MMPROJ_SRC" >&2
  exit 1
}

for target in "$WEIGHT_LINK" "$MMPROJ_LINK"; do
  if [[ -e "$target" && ! -L "$target" ]]; then
    echo "refusing to replace a real file or directory: $target" >&2
    exit 1
  fi
done
run mkdir -p "$REPO/models"

run ln -sfn "$WEIGHT_SRC" "$WEIGHT_LINK"
run ln -sfn "$MMPROJ_SRC" "$MMPROJ_LINK"

echo "Qwen3.8 project artifacts:"
echo "  models/qwen38-27b.gguf -> $WEIGHT_SRC"
echo "  models/qwen38-27b.mmproj.gguf -> $MMPROJ_SRC"
if (( DRY_RUN )); then echo "No files were changed."; fi
