#!/usr/bin/env bash
# Resolve the active runtime profile of the launchd-managed model server.
#
# The launchd job's MODEL_PROFILE environment variable is the source of truth
# (scripts/service.sh register renders it from the plist template, so reboots
# and crash restarts return to the last switched profile). This helper reads
# that value and mirrors it to gitignored data/active-profile so cheap
# consumers (status output, client-config renderers, tests) can read the name
# without invoking launchctl.
#
# Resolution order:
#   1. $MODEL_PROFILE when explicitly set by the caller (override).
#   2. The loaded launchd job's MODEL_PROFILE environment value.
#   3. The data/active-profile mirror written at register time.
#   4. Fallback: "qwen38" (the built-in default profile of start-turboquant.sh
#      when no profile env file is sourced).
#
# Usage:
#   scripts/active-profile.sh          # print the resolved profile name
#   scripts/active-profile.sh --write  # also refresh data/active-profile
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Service identity comes from configs/service.env (family-free label plus the
# pre-rename legacy label so hosts mid-migration still resolve).
LABEL=com.local.model-harness
LEGACY_LABEL=com.local.qwen3-8.turboquant
if [[ -f "$REPO/configs/service.env" ]]; then
  source "$REPO/configs/service.env"
fi
MIRROR="$REPO/data/active-profile"

write_mirror=false
[[ "${1:-}" == "--write" ]] && write_mirror=true

resolve() {
  if [[ -n "${MODEL_PROFILE:-}" ]]; then
    printf '%s\n' "$MODEL_PROFILE"
    return 0
  fi
  local candidate
  for candidate in "$LABEL" "$LEGACY_LABEL"; do
    if [[ "$(uname -s)" == "Darwin" ]] && launchctl print "gui/$(id -u)/$candidate" >/dev/null 2>&1; then
      local job_profile
      job_profile="$(launchctl print "gui/$(id -u)/$candidate" 2>/dev/null \
        | awk '/environment = \{/{inenv=1} inenv && /MODEL_PROFILE =>/{gsub(/.*=> |}/,""); print; exit}')"
      if [[ -n "$job_profile" ]]; then
        printf '%s\n' "$job_profile"
        return 0
      fi
    fi
  done
  if [[ -r "$MIRROR" ]]; then
    local mirrored
    mirrored="$(head -1 "$MIRROR" | tr -d '[:space:]')"
    if [[ -n "$mirrored" ]]; then
      printf '%s\n' "$mirrored"
      return 0
    fi
  fi
  printf 'qwen38\n'
}

PROFILE="$(resolve)"

if $write_mirror; then
  mkdir -p "$(dirname "$MIRROR")"
  printf '%s\n' "$PROFILE" > "$MIRROR"
fi

printf '%s\n' "$PROFILE"