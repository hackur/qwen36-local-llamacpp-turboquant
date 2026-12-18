#!/usr/bin/env bash
# Show the model servers, optional compaction proxy, and classifier gate.
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$REPO/scripts/_common.sh"   # provides PORT, PORT_BASELINE, PORT_PROXY, PORT_LAYA

probe() {
  local port="$1" label="$2"
  printf '%-28s :%-5s ' "$label" "$port"
  if ! curl -sf --max-time 1 "http://127.0.0.1:$port/health" >/dev/null 2>&1; then
    echo "down"
    return
  fi
  local pid model
  pid="$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null | head -1)"
  model="$(curl -sf --max-time 1 "http://127.0.0.1:$port/v1/models" | jq -r '.data[0].id // "?"')"
  echo "up pid=$pid model=$model"
}

# Primary label reflects the active profile (launchd job env / mirror), not a
# hardcoded model family; the live server's alias is printed per probe anyway.
ACTIVE_PROFILE="$("$REPO/scripts/active-profile.sh" 2>/dev/null || echo '?')"
probe "$PORT" "Model server ($ACTIVE_PROFILE)"
probe "$PORT_BASELINE" "Baseline runtime"

printf '%-28s :%-5s ' "Compaction proxy" "$PORT_PROXY"
if proxy_info="$(curl -sf --max-time 1 http://127.0.0.1:$PORT_PROXY/proxy/info 2>/dev/null)"; then
  proxy_pid="$(lsof -nP -iTCP:$PORT_PROXY -sTCP:LISTEN -t 2>/dev/null | head -1)"
  proxy_mode="$(jq -r '.mode // "?"' <<< "$proxy_info")"
  jev_enabled="$(jq -r '.jev.enabled // false' <<< "$proxy_info")"
  echo "up pid=$proxy_pid mode=$proxy_mode jev=$jev_enabled"
else
  echo "down"
fi

printf '%-28s :%-5s ' "Laya classifier" "$PORT_LAYA"
if laya_info="$(curl -sf --max-time 3 http://127.0.0.1:$PORT_LAYA/health 2>/dev/null)"; then
  echo "up $(jq -c '{loaded,device}' <<< "$laya_info")"
else
  echo "down"
fi

# Drift detector for the phase-1 active-profile mirror: data/active-profile is
# written at register time and must agree with the loaded launchd job's
# MODEL_PROFILE. A mismatch means something switched profiles behind the
# renderer's back (manual plist edit, stale register); surface it instead of
# letting cheap consumers read a wrong pointer.
mirror="$REPO/data/active-profile"
if [[ -r "$mirror" ]]; then
  mirrored="$(head -1 "$mirror" | tr -d '[:space:]')"
  job_profile=""
  for candidate in com.local.model-harness com.local.qwen3-8.turboquant; do
    if launchctl print "gui/$(id -u)/$candidate" >/dev/null 2>&1; then
      job_profile="$(launchctl print "gui/$(id -u)/$candidate" 2>/dev/null | awk '/environment = \{/{inenv=1} inenv && /MODEL_PROFILE =>/{gsub(/.*=> |}/,""); print; exit}')"
      [[ -n "$job_profile" ]] && break
    fi
  done
  if [[ -n "$job_profile" && "$mirrored" != "$job_profile" ]]; then
    printf '%s\n' "WARNING: active-profile mirror drift: data/active-profile='$mirrored' but launchd job carries '$job_profile' — run scripts/service.sh register to re-sync"
  fi
fi
