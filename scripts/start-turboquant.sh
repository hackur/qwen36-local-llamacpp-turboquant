#!/usr/bin/env bash
# Start the complete Qwen3.8 runtime on port 10501.
#
# Enabled by default: Q8_0 weights, q8_0/turbo3 KV, native 262K context,
# adaptive chained MTP, the BF16 vision projector, preserved reasoning,
# Prometheus metrics, WebUI MCP proxy, and all llama.cpp built-in agent tools.
# Use environment overrides from configs/defaults.env / configs/runtime.env
# only for controlled tests.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/.." && pwd)"
# MODEL_PROFILE selects the runtime profile (configs/models/<profile>.env).
# Unset (or qwen38) runs the built-in Qwen3.8 defaults from defaults.env plus
# the runtime.env layer. The
# launchd job carries it as an EnvironmentVariable (rendered by
# scripts/service.sh register from the checked-in template) so the server
# that survives reboots is always the profile last selected by
# scripts/switch-model.sh.
if [[ -n "${MODEL_PROFILE:-}" && "${MODEL_PROFILE}" != qwen38 && "${MODEL_PROFILE}" != 27b ]]; then
  [[ -f "$REPO/configs/models/$MODEL_PROFILE.env" ]] || die "unknown MODEL_PROFILE: $MODEL_PROFILE (no configs/models/$MODEL_PROFILE.env)"
  set -a
  # shellcheck disable=SC1090
  source "$REPO/configs/models/$MODEL_PROFILE.env"
  set +a
fi
source "$SCRIPT_DIR/_common.sh"

case "${1:-}" in
  -h|--help) print_help_from_header; exit 0 ;;
  --dry-run) DRY_RUN=1 ;;
  # Run the server as this script's direct child (exec, no pipeline/tee).
  # Used by the launchd agent: the job's PID is the llama-server itself, so
  # launchd owns its full lifecycle (SIGTERM/SIGKILL, restart, crash loops)
  # and nothing is left hanging. Log goes to the job's stderr (launchd.err).
  foreground|foreground*) MODE="foreground"; DRY_RUN=0 ;;
  "") DRY_RUN=0 ;;
  *) die "unknown argument: $1" ;;
esac

# Default engine is the TurboQuant fork (Qwen runtime). A profile env file may
# set SERVER_BIN to point at a different llama-server build (e.g. the
# Inkling upstream v1.1.0 runtime in .runtime/), which then skips the fork-only
# turbo3 KV cache requirement.
BIN="$TURBOQUANT_BIN"
if [[ -n "$SERVER_BIN" ]]; then
  BIN="$SERVER_BIN"
fi
ensure_executable "$BIN" "run: make build or set SERVER_BIN in the profile env"
ensure_artifacts
HELP_OUT="$(server_help "$BIN")"
if [[ -z "$SERVER_BIN" ]]; then
  require_help_flag "$HELP_OUT" "turbo3"
fi
append_runtime_features "$HELP_OUT" full
RUNTIME_FLAGS+=(--cache-type-k "$KV_K" --cache-type-v "$KV_V")

# Role-based log name; logs/qwen38.log remains a compat symlink so older
# tooling, docs and muscle memory keep working during the normalization window.
LOG="$REPO/logs/model-server.log"
mkdir -p "$REPO/logs"
[[ -e "$LOG" || -L "$LOG" ]] || ln -s qwen38.log "$LOG"
if [[ -n "$SERVER_BIN" ]]; then
  CMD=("$BIN" "${RUNTIME_FLAGS[@]}")
else
  CMD=(env TURBO_LAYER_ADAPTIVE=1 "$TURBOQUANT_BIN" "${RUNTIME_FLAGS[@]}")
fi

if (( DRY_RUN )); then
  print_command "${CMD[@]}"
  exit 0
fi

if [[ "${MODE:-}" == "foreground" ]]; then
  # The launchd job owns this server's lifecycle; the stop/switch scripts make
  # sure nothing else is running before (re)loading the job. The port check is
  # the guard (a crash-looping job gets throttled by launchd, not silent).
  ensure_port_free "$PORT"
  preflight_memory
  exec "${CMD[@]}" 2>&1
fi

ensure_no_other_llama_server
ensure_port_free "$PORT"
preflight_memory
mkdir -p "$REPO/logs"

log_banner "Starting model server ($MODEL_NAME) on http://127.0.0.1:$PORT" | tee -a "$LOG"
{
  echo "  model=$MODEL_FILE"
  echo "  context=$CTX kv=$KV_K/$KV_V mtp=$MTP_TYPE:$MTP_MIN-$MTP_MAX chain=$MTP_CHAIN"
  if [[ -n "$MMPROJ_FILE" ]]; then
    echo "  vision=on reasoning-preserve=$REASONING_PRESERVE metrics=$METRICS agent=$AGENT"
  else
    echo "  vision=off (no projector) reasoning-preserve=$REASONING_PRESERVE metrics=$METRICS agent=$AGENT"
  fi
  echo "  log=$LOG"
} | timestamp_logs | tee -a "$LOG"
exec "${CMD[@]}" 2>&1 | timestamp_logs | tee -a "$LOG"
