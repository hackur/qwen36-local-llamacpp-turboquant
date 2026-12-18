#!/usr/bin/env bash
# Manage the per-user macOS launchd agent for the Qwen3.8 model server.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# The launchd job always runs start-turboquant.sh foreground with the runtime
# profile selected by scripts/switch-model.sh (default: qwen38). switch-model.sh
# passes the selected profile here via MODEL_PROFILE before re-registering.
MODEL_PROFILE="${MODEL_PROFILE:-qwen38}"
source "$REPO/scripts/_common.sh"   # provides PORT, SERVICE_LABEL, SERVICE_LEGACY_LABEL
# The launchd job label comes from configs/service.env (family-free). On hosts
# still carrying the pre-rename plist/job, resolve against the legacy label so
# status/stop keep working and register performs a one-time migration.
if [[ -f "$HOME/Library/LaunchAgents/$SERVICE_LEGACY_LABEL.plist" ]] \
  && launchctl print "gui/$(id -u)/$SERVICE_LEGACY_LABEL" >/dev/null 2>&1 \
  && ! launchctl print "gui/$(id -u)/$SERVICE_LABEL" >/dev/null 2>&1; then
  LABEL="$SERVICE_LEGACY_LABEL"
else
  LABEL="$SERVICE_LABEL"
fi
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
TARGET="gui/$(id -u)/$LABEL"
DOMAIN="gui/$(id -u)"

# Migrate a pre-rename host to the family-free label: bootout the old job,
# remove its plist, then fall through to normal registration under SERVICE_LABEL.
# The server restarts briefly (RunAtLoad); the selected profile is preserved
# because it is carried over from the old plist's MODEL_PROFILE.
migrate_legacy_label() {
  [[ "$LABEL" == "$SERVICE_LEGACY_LABEL" ]] || return 0
  local old_profile=""
  old_profile="$(launchctl print "gui/$(id -u)/$SERVICE_LEGACY_LABEL" 2>/dev/null \
    | awk '/environment = \{/{inenv=1} inenv && /MODEL_PROFILE =>/{gsub(/.*=> |}/,""); print; exit}')"
  echo "migrating launchd job: $SERVICE_LEGACY_LABEL -> $SERVICE_LABEL (profile: ${old_profile:-$MODEL_PROFILE})"
  launchctl bootout "gui/$(id -u)/$SERVICE_LEGACY_LABEL" 2>/dev/null || true
  rm -f "$HOME/Library/LaunchAgents/$SERVICE_LEGACY_LABEL.plist"
  LABEL="$SERVICE_LABEL"
  PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
  TARGET="gui/$(id -u)/$LABEL"
  [[ -n "$old_profile" ]] && MODEL_PROFILE="$old_profile"
}

[[ "$(uname -s)" == Darwin ]] || { echo "launchd service management requires macOS" >&2; exit 1; }

loaded() { launchctl print "$TARGET" >/dev/null 2>&1; }

# True when the job is loaded AND the port actually has a listener. Used by
# register: bootstrapping while a server already owns $PORT would spawn a
# crashing KeepAlive loop (bind failure), so callers must stop it first.
job_owns_port() {
  loaded && [[ -n "$(port_pid)" ]]
}
port_pid() { lsof -nP -iTCP:$PORT -sTCP:LISTEN -t 2>/dev/null || true; }

# Healthcheck used by install: after loading, the KeepAlive job must bring up
# a healthy server on $PORT within the bounded wait. The 27B Q8_0 load on MTL0
# takes roughly 20-40 s, so allow 180 s before declaring failure.
wait_for_listener() {
  local pid
  if wait_for_health "$PORT" 180; then
    pid="$(port_pid)"
    echo "listener: port $PORT up (pid ${pid:-?})"
    return 0
  fi
  echo "ERROR: no healthy server on $PORT after 180 s" >&2
  echo "  check logs/launchd.err and logs/model-server.log" >&2
  return 1
}

# End-to-end bootstrap verification for a fresh checkout. Every step must
# pass or install fails with an actionable message; nothing is left half-set.
run_install_check() {
  local launcher="$REPO/scripts/start-turboquant.sh"
  if [[ ! -x "$REPO/vendor/llama-cpp-turboquant/build/bin/llama-server" ]]; then
    echo "ERROR: vendor/llama-cpp-turboquant/build/bin/llama-server not found" >&2
    echo "  run 'make build' first (or set TURBOQUANT_BIN)" >&2
    return 1
  fi
  if [[ ! -x "$launcher" ]]; then
    echo "ERROR: launcher not executable: $launcher" >&2
    return 1
  fi
  if [[ ! -f "$REPO/configs/launchd-plist.template" ]]; then
    echo "ERROR: configs/launchd-plist.template missing" >&2
    return 1
  fi
  "$0" register
  wait_for_listener
}

ensure_port_available() {
  local pid
  pid="$(port_pid)"
  [[ -z "$pid" ]] || { echo "port $PORT is already in use by pid(s) ${pid//$'\n'/,}; stop that server first" >&2; exit 1; }
}

case "${1:-}" in
  status)
    migrate_legacy_label
    if [[ -f "$PLIST" ]]; then echo "registered: $PLIST"; else echo "unregistered"; fi
    if loaded; then
      echo "loaded: $TARGET"
      launchctl list | awk -v label="$LABEL" '$3 == label {print "launchd pid=" $1 " last_exit=" $2}'
    else
      echo "stopped: launchd job is not loaded"
    fi
    if pids="$(port_pid)" && [[ -n "$pids" ]]; then
      echo "port $PORT listener pid(s): ${pids//$'\n'/,}"
    else
      echo "port $PORT: no listener"
    fi
    ;;
  install)
    run_install_check
    ;;
  register)
    migrate_legacy_label
    if [[ ! -f "$PLIST" ]]; then
      mkdir -p "$(dirname "$PLIST")" "$REPO/logs"
    fi
    # Always render from the template so the plist tracks script changes
    # (e.g. the `foreground` exec mode that gives launchd direct ownership of
    # the server process). Re-registering never accumulates stale arguments.
    # Escape sed replacement metacharacters in the checkout path.
    escaped_repo="$(printf '%s' "$REPO" | sed 's/[&|\\]/\\&/g')"
    # Escape sed replacement metacharacters in the profile name too (dots in
    # profile names would otherwise be treated as regex groups).
    escaped_profile="$(printf '%s' "$MODEL_PROFILE" | sed 's/[&|\\]/\\&/g')"
    sed -e "s|__REPO__|$escaped_repo|g" -e "s|__PROFILE__|$escaped_profile|g" -e "s|__LABEL__|$LABEL|g" "$REPO/configs/launchd-plist.template" > "$PLIST"
    plutil -lint "$PLIST" >/dev/null
    # Mirror the selected profile to gitignored data/active-profile so cheap
    # consumers can read it without launchctl. The job environment remains the
    # source of truth; scripts/active-profile.sh prefers it over this mirror.
    mkdir -p "$REPO/data"
    printf '%s\n' "$MODEL_PROFILE" > "$REPO/data/active-profile"
    echo "registered: $PLIST (profile: $MODEL_PROFILE)"
    if ! loaded; then ensure_port_available; launchctl bootstrap "$DOMAIN" "$PLIST"; fi
    echo "loaded: $TARGET"
    ;;
  start)
    [[ -f "$PLIST" ]] || { echo "service is unregistered; run 'make service-register'" >&2; exit 1; }
    if loaded; then
      service_pid="$(launchctl list | awk -v label="$LABEL" '$3 == label {print $1}')"
      if [[ -z "$service_pid" || "$service_pid" == "-" ]]; then launchctl kickstart "$TARGET"; fi
    else
      ensure_port_available
      launchctl bootstrap "$DOMAIN" "$PLIST"
    fi
    echo "started: $TARGET (model readiness may take time)"
    ;;
  stop)
    migrate_legacy_label
    if loaded; then launchctl bootout "$TARGET"; fi
    # A previous kill may have orphaned a server outside the launchd job.
    "$REPO/scripts/stop-all.sh" --processes-only
    loaded && { echo "service remained loaded" >&2; exit 1; }
    echo "stopped: $TARGET (plist retained)"
    ;;
  restart)
    "$0" stop
    "$0" start
    # stop/start only flips the job; wait so the caller knows the server is
    # actually back (27B load: 20-40 s).
    wait_for_listener
    ;;
  unregister|uninstall)
    "$0" stop
    if [[ -f "$PLIST" ]]; then rm "$PLIST"; fi
    echo "unregistered: $TARGET"
    ;;
  *)
    echo "usage: $0 {status|register|install|start|stop|restart|unregister}" >&2
    exit 2
    ;;
esac
