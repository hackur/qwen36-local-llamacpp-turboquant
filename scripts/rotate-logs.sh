#!/usr/bin/env bash
# Rotate llama-server logs. Keeps last 7 days. Run from cron or launchd, or by hand.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOGDIR="$REPO/logs"
KEEP_DAYS="${KEEP_DAYS:-7}"

[[ -d "$LOGDIR" ]] || { echo "no logs/ dir"; exit 0; }

# Active model-server logs use role-based names (model-server*.log); the
# historical qwen38*.log names remain as compat symlinks for older tooling,
# docs and muscle memory during the normalization window.

# 1. Compress historical logs older than 1 day. Keep the two active log files
# writable for the running llama-server processes.
find "$LOGDIR" -type f -name "*.log" -mtime +0 \
  ! -name "qwen38.log" ! -name "qwen38-baseline.log" \
  -print -exec gzip -9 {} \;

# 2. Delete compressed logs older than KEEP_DAYS.
find "$LOGDIR" -type f -name "*.log.gz" -mtime "+$KEEP_DAYS" -print -delete

# 3. Truncate an active model-server log if it exceeds 100 MB. The copy
# preserves the complete pre-truncation record for the compression pass.
for f in "$LOGDIR/qwen38.log" "$LOGDIR/qwen38-baseline.log"; do
  [[ -f "$f" ]] || continue
  # `stat` flags differ between macOS BSD and GNU coreutils — `wc -c` is POSIX everywhere.
  size=$(wc -c < "$f" | tr -d ' ')
  if (( size > 100*1024*1024 )); then
    cp "$f" "$f.$(date +%Y-%m-%d-%H-%M-%S).log"
    : > "$f"
    echo "  truncated $f (was $((size/1024/1024)) MB)"
  fi
done

echo "✓ rotated"
ls -lh "$LOGDIR"/ | tail -n +2
