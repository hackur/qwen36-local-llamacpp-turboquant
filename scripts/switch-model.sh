#!/usr/bin/env bash
# Switch the local runtime between model profiles by env file.
#
# Usage:
#   ./scripts/switch-model.sh crow-9b [--with-proxy]
#   ./scripts/switch-model.sh inkling2-mini
#   ./scripts/switch-model.sh qwen38      # default 27B profile (defaults.env + runtime.env)
#
# Profiles live in configs/models/<name>.env. The "qwen38" profile is the
# built-in default: it sources no env file and starts with defaults.env plus
# the runtime.env layer values.
#
# A switch guarantees that NOTHING from this repo keeps running except the
# newly selected profile: it stops the compaction proxy, the launchd job
# (booted out so its KeepAlive can't respawn a stale server), every repo
# llama-server process (vendor builds and isolated .runtime/ engines) and the
# models.py-managed sessions. The selected profile is then started under the
# launchd agent (re-registered from the template with MODEL_PROFILE set), so
# launchd owns the new server's lifecycle — crash restart, reboot survival,
# clean SIGTERM — and the machine comes back on the model you last switched to.
#
# Flags:
#   --restart     No-op: switching ALWAYS stops everything and starts the
#                 chosen profile. Accepted for explicitness.
#   --with-proxy  Also restart the compaction proxy after the model comes up
#                 (proxy.sh start). The proxy forwards to whatever serves
#                 :10501, but its configured summarizer model string and the
#                 client request's model field expect the running alias
#                 (qwen38 -> qwen3.8-local, crow-9b -> crow-9b-local, ...);
#                 update proxy/config.yaml when switching to another profile.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/.." && pwd)"

usage() {
  local profiles
  profiles="$(ls "$REPO/configs/models"/*.env 2>/dev/null | xargs -n1 basename | sed 's/\.env$//' | tr '\n' ' ')"
  echo "usage: $(basename "$0") <profile> [--restart] [--with-proxy]"
  echo "profiles: ${profiles}qwen38 (default 27B)"
}

PROFILE=""
WITH_PROXY=0
for arg in "$@"; do
  case "$arg" in
    --restart) ;;  # switching always stops everything and starts the profile
    --with-proxy) WITH_PROXY=1 ;;
    -h|--help) usage; exit 0 ;;
    *) [[ -z "$PROFILE" ]] || { usage; exit 2; }
       PROFILE="$arg" ;;
  esac
done
[[ -n "$PROFILE" ]] || { usage; exit 2; }

ENV_FILE="$REPO/configs/models/$PROFILE.env"
case "$PROFILE" in
  qwen38|27b)
    ENV_FILE="" ;;
  *)
    [[ -f "$ENV_FILE" ]] || { usage; exit 2; }
    ;;
esac

# PORT of the selected profile: for qwen38 it comes from defaults.env,
# for env profiles from the profile file itself (it is always set there).
if [[ -n "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
fi
source "$REPO/scripts/_common.sh"   # fills remaining defaults from defaults.env + runtime.env

log="Switching to profile: ${PROFILE}"
if [[ -n "$ENV_FILE" ]]; then
  log="$log ($ENV_FILE)"
fi

# 1) Stop EVERYTHING this repo runs: proxy, launchd job (booted out so
#    KeepAlive cannot respawn a stale server), and all repo llama-server
#    processes (vendor + isolated .runtime/ engines). The models.py session
#    registry owns processes launched through it, so stop them through it:
#    any session whose profile port matches the incoming profile's port would
#    otherwise survive (or collide on it) — everything else is already dead
#    from the process sweep, and the registry will show it as not-running.
"$REPO/scripts/stop-all.sh"
if [[ -x "$REPO/scripts/models.py" ]]; then
  # The registry CLI has no "unload-all"; unload each session bound to the
  # incoming profile's port (it would collide with the new server). State
  # files for already-dead sessions remain but report not-running, which is
  # the correct post-switch state.
  export PORT
  "$REPO/scripts/models.py" status 2>/dev/null | python3 -c "
import json, os, sys
target = int(os.environ.get('PORT', '0'))
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
for s in d.get('sessions', []):
    if s.get('port') == target:
        print(s['name'])
" | while IFS= read -r sess; do
    [[ -n "$sess" ]] || continue
    echo "  unloading session '$sess' (bound to :$PORT)"
    "$REPO/scripts/models.py" unload "$sess" >/dev/null 2>&1 || true
  done
fi

# 2) Start the chosen profile under launchd. Re-registering renders the
#    plist from the checked-in template with MODEL_PROFILE set, so the job's
#    EnvironmentVariables (and thus start-turboquant.sh at every boot/crash
#    restart) always match the profile selected here. RunAtLoad starts the
#    server immediately; launchd owns its lifecycle from this point on.
[[ "$(uname -s)" == "Darwin" ]] || { echo "ERROR: switching requires the macOS launchd agent" >&2; exit 1; }
mkdir -p "$REPO/logs"
MODEL_PROFILE="$PROFILE" "$REPO/scripts/service.sh" register

# 3) Wait (bounded) for the listener so failures surface immediately.
# The 27B load can take 20-40 s; allow 240 s to be safe. The server pid is
# looked up by port after health, not $! (the job re-parents the child).
if wait_for_health "$PORT" 240; then
  SERVER_PID="$(lsof -nP -iTCP:"$PORT" -sTCP:LISTEN -t 2>/dev/null | head -1 || true)"
  # 4) Optional: bring the compaction proxy back up against the new alias.
  if (( WITH_PROXY )); then
    if "$REPO/scripts/proxy.sh" start >/dev/null; then
      log="$log + proxy"
    else
      echo "WARNING: model switched but proxy failed to start; check logs/proxy-run.log" >&2
    fi
  fi
  echo "$log — up on http://127.0.0.1:$PORT (pid $SERVER_PID, launchd-owned)"
  exit 0
fi
echo "$log — ERROR: no healthy server on :$PORT within 240 s; check logs/launchd.err and logs/model-server.log" >&2
exit 1
