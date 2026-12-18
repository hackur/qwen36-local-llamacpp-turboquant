#!/usr/bin/env bash
# Restart the turboquant model server on :$PORT with launchd owning its
# lifecycle.
#
# The launchd agent (configs/launchd-plist.template) runs
# start-turboquant.sh foreground, which execs llama-server as the job's direct
# child: launchd sends SIGTERM/SIGKILL and restarts on crash, and no shell
# stays parent of the server, so no caller can be held open by the server's
# fd table. This script is a thin, fast (no 20-40 s server-side wait) wrapper:
#   1. stop the proxy + any loose repo server processes + the job,
#   2. (re)bootstrap the job — the job starts the server on its own,
#   3. bounded health wait on :$PORT.
#
# Requires the macOS login agent: run 'make service-register' once (or
# 'make install-launchd'). This script restarts a launchd-managed profile:
# with no PROFILE it restarts whichever profile the job already carries (the
# active profile); with PROFILE set it re-registers the job for that profile
# first (qwen38/27b use the built-in defaults; any configs/models/<name>.env
# name is accepted). For a whole-stack switch window prefer
# scripts/switch-model.sh <profile>; for a one-off manual start outside
# launchd:
#   source configs/models/crow-9b.env
#   ( ./scripts/start-turboquant.sh >> logs/model-server.log 2>&1 & disown ) >/dev/null 2>&1
#
# Usage: ./scripts/restart-turboquant.sh              # restart active profile
#        PROFILE=nanbeige4-3b-q8 ./scripts/restart-turboquant.sh
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/.." && pwd)"
source "$SCRIPT_DIR/_common.sh"   # PORT, wait_for_health, ...

# Default to the active profile (launchd job env / mirror / fallback). Track
# whether the caller named one explicitly: an explicit profile is rendered into
# the job before restart, while the implicit default keeps whatever profile the
# job already carries.
if [[ -n "${PROFILE:-}" ]]; then PROFILE_REQUESTED=1; else PROFILE_REQUESTED=""; fi
PROFILE="${PROFILE:-$("$REPO/scripts/active-profile.sh")}"
case "$PROFILE" in
  qwen38|27b) ;;
  *) [[ -f "$REPO/configs/models/$PROFILE.env" ]] || {
       echo "unknown profile: $PROFILE (no configs/models/$PROFILE.env)" >&2
       exit 2; } ;;
esac

[[ "$(uname -s)" == Darwin ]] || die "restart requires the macOS launchd agent (make service-register)"

# 1) Stop everything the job would race with: proxy, loose server processes,
#    and the launchd job itself (stop boots it out, plist retained).
"$REPO/scripts/stop-all.sh"

# 2) Re-bootstrap from the current template (register renders + plutil-lints
#    every time, so the plist always tracks the checked-in configuration).
#    RunAtLoad starts the server; the job owns its lifecycle from here.
#    If a server still owns :$PORT (e.g. stop-all could not reach it), refuse
#    to bootstrap a job that would crash-loop on the port bind.
mkdir -p "$REPO/logs"
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN -t >/dev/null 2>&1; then
  die "port $PORT is still in use after stop-all; investigate before restart"
fi
# When an explicit profile was requested, render it into the job first so the
# restarted server matches; without PROFILE the job keeps its current profile.
if [[ -n "$PROFILE_REQUESTED" ]]; then
  MODEL_PROFILE="$PROFILE" "$REPO/scripts/service.sh" register
else
  "$REPO/scripts/service.sh" register
fi

# 3) Bounded wait so load failures surface (27B load: 20-40 s).
if wait_for_health "$PORT" 240; then
  SERVER_PID="$(lsof -nP -iTCP:"$PORT" -sTCP:LISTEN -t 2>/dev/null | head -1 || true)"
  echo "profile $PROFILE restarted via launchd on http://127.0.0.1:$PORT (pid ${SERVER_PID:-?})"
  exit 0
fi
echo "ERROR: no healthy server on :$PORT within 240 s; check logs/model-server.log and logs/launchd.err" >&2
exit 1
