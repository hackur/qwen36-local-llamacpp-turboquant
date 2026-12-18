#!/usr/bin/env bash
# Render client-config model aliases from the active profile.
#
# The editor/agent client configs (configs/continue.json, configs/opencode.json,
# root opencode.json) and the proxy summarizer's model string pin a model alias
# that only matches while one fixed profile runs. This script rewrites those
# pins to the alias of the currently active profile (resolved by
# scripts/active-profile.sh), so clients keep working across switches without
# manual edits. See NORMALIZATION-PLAN.md phase 4.
#
# Rules:
#   - The primary provider (the one whose models contain the previous primary
#     alias, or simply the first when none matches) is re-keyed to the active
#     profile and its model entry renamed to the active alias.
#   - Other providers (e.g. a dedicated crow-9b block) are left untouched.
#   - Top-level "model" and agent models keep their provider prefix and swap
#     only the trailing alias when that provider was re-keyed.
#
# Usage:
#   scripts/render-client-configs.sh          # render in place
#   scripts/render-client-configs.sh --check  # exit 1 if any file is stale
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CHECK=false
[[ "${1:-}" == "--check" ]] && CHECK=true

PROFILE="$("$REPO/scripts/active-profile.sh")"
ENV_FILE="$REPO/configs/models/$PROFILE.env"

# Resolve the alias for the active profile. The built-in qwen38 profile has no
# env file; its values live in defaults.env + runtime.env.
if [[ -f "$ENV_FILE" ]]; then
  ALIAS="$(bash -c "set -a; source '$ENV_FILE'; set +a; echo \"\${MODEL_NAME:-}\"")"
else
  ALIAS="$(bash -c "source '$REPO/scripts/_common.sh' >/dev/null 2>&1; echo \"\${MODEL_NAME:-}\"")"
fi

if [[ -z "$ALIAS" ]]; then
  echo "error: could not resolve MODEL_NAME for profile '$PROFILE'" >&2
  exit 1
fi

render() {
  local file="$1"
  python3 - "$file" "$PROFILE" "$ALIAS" <<'PYEOF'
import json, re, sys

path, profile, alias = sys.argv[1], sys.argv[2], sys.argv[3]
text = open(path, encoding="utf-8").read()

def dump(obj):
    open(path, "w", encoding="utf-8").write(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")

if path.endswith("continue.json"):
    data = json.loads(text)
    for block in (data.get("models") or []):
        if block.get("provider") == "openai":
            block["model"] = alias
            block["title"] = f"{profile} local runtime"
    tab = data.get("tabAutocompleteModel")
    if tab and tab.get("provider") == "openai":
        tab["model"] = alias
        tab["title"] = f"{profile} local autocomplete"
    dump(data)

elif path.endswith("opencode.json"):
    data = json.loads(text)
    providers = data.get("provider") or {}
    # Primary provider: the one referenced by the top-level "model" string
    # (provider/alias form); fall back to the first provider whose name looks
    # like the primary runtime, else the first block.
    primary = None
    top = data.get("model") or ""
    if "/" in top:
        candidate = top.split("/", 1)[0]
        if candidate in providers:
            primary = candidate
    if primary is None:
        for pname, pv in providers.items():
            name = (pv.get("name") or "").lower()
            if "full" in name or "runtime" in name or pname.endswith("-local"):
                primary = pname
                break
    if primary is None and providers:
        primary = next(iter(providers))
    if primary:
        pv = providers[primary]
        models = pv.get("models") or {}
        new_models = {alias: mv for _, mv in models.items()}
        pv["models"] = new_models
        # Re-key the provider itself when its name encodes the old family.
        if primary != f"{profile}-local" and not primary.startswith(profile):
            providers[f"{profile}-local"] = pv
            del providers[primary]
            primary = f"{profile}-local"
        pv["name"] = re.sub(r"^.*?·\s*", f"{profile} local · ", pv.get("name", ""), count=1)
        data["provider"] = providers
        # Top-level model string follows the re-keyed primary provider.
        if top:
            data["model"] = f"{primary}/{alias}"
        # Agent model strings keep their provider (e.g. the proxy block) and
        # swap only the trailing alias — but when the referenced provider is a
        # secondary block that still pins an old alias, point it at the
        # re-keyed primary instead so the reference resolves.
        for agent in (data.get("agent") or {}).values():
            m = agent.get("model")
            if not m:
                continue
            prov, _, rest = m.partition("/")
            pv2 = providers.get(prov) or {}
            if rest not in (pv2.get("models") or {}):
                agent["model"] = f"{primary}/{alias}"
            else:
                agent["model"] = re.sub(r"/[^/]+$", f"/{alias}", m)
    dump(data)

else:
    # proxy/config.yaml: rewrite only the summarizer's model line.
    new = re.sub(r'^(\s*model:\s*)"[^"]*"', rf'\1"{alias}"', text, count=1, flags=re.M)
    open(path, "w", encoding="utf-8").write(new)
PYEOF
}

targets=(
  "$REPO/configs/continue.json"
  "$REPO/configs/opencode.json"
  "$REPO/opencode.json"
  "$REPO/proxy/config.yaml"
)

stale=0
for f in "${targets[@]}"; do
  before="$(cat "$f")"
  render "$f"
  after="$(cat "$f")"
  if [[ "$before" != "$after" ]]; then
    echo "rendered: ${f#"$REPO"/} (alias -> $ALIAS)"
    stale=1
  fi
done

if $CHECK && (( stale )); then
  echo "client configs are stale for profile '$PROFILE' — run scripts/render-client-configs.sh" >&2
  exit 1
fi
exit 0