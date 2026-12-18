# Architecture

The harness supports one foreground model, one managed background instance,
or multiple explicitly configured role instances/groups. The current
primary deployment has one model process and an optional lightweight proxy
and classifier. Independent experiments use :10502; see
[profiles](experimental-models.md) and [agent workflows](agent-harness.md).

The primary deployment is:

```text
clients ──────────────────────────────> TurboQuant llama-server :10501
   └─> optional compaction proxy :11500 ────────────────┘

TurboQuant llama-server loads Qwen3.8 Q8_0 + BF16 projector:
  - q8_0 K / turbo3 V
  - adaptive chained MTP
  - text + vision
  - preserved reasoning
  - native WebUI + agent tools + MCP
  - metrics
```

The optional proxy is a separate process and uses shadow mode with local Laya.

`configs/defaults.env` owns family-neutral runtime defaults and
`configs/runtime.env` layers the built-in profile values on top (both sourced by
`scripts/_common.sh`, environment first). `scripts/_common.sh` converts them
to one command array and validates every nonstandard flag against the selected
binary's `--help` output before launch. `scripts/start-turboquant.sh` adds the
TurboQuant cache and MTP flags — unless a profile env file sets `SERVER_BIN`,
which runs that build instead and skips the fork-only turbo3 requirement. The
launchd job carries `MODEL_PROFILE` (rendered by `scripts/service.sh register`
from `configs/launchd-plist.template`), so `start-turboquant.sh` sources the
matching `configs/models/<profile>.env` at every boot or crash restart;
`scripts/switch-model.sh` selects that profile and owns the stop-everything /
re-register cycle. `scripts/start-baseline.sh` uses the same model,
projector, feature flags, and sampling through mainline llama.cpp while removing
MTP and using f16 KV.

The q8_0/turbo3 split is explicit. TurboQuant's 6:1 GQA safety logic would make
the same K-cache rewrite automatically, but explicit configuration keeps logs
and benchmark labels honest.

The default `--agent` flag is upstream shorthand for the WebUI MCP proxy plus
all built-in tools. `--cors-origins localhost` and `--host 127.0.0.1` are also
explicit. `AGENT=0 MCP_CONFIG=` removes agent tools, the WebUI MCP proxy,
and configured external stdio MCP tools without changing model behavior.

The Node proxy is a separate HTTP hop: only clients targeting `:11500` use it.
It forwards to `:10501`, preserves tool calls, and rewrites chat history only
in `enforce` mode. Its optional summarizer, notes, session state, and hooks are
disabled in the checked-in config. The local JEV classifier call in
`proxy/src/rewrite.js` requires `jev.local_url` and a running compatible
service. `make laya-start` launches the pinned Laya service; see [Laya](laya.md).
`proxy/scripts/research.mjs` is a
standalone research script, not an automatically available model tool.

## Configurable arrangements

`configs/model-sessions.json` defines engine-specific launch argv, artifacts,
context and adjustable settings, estimated memory budgets, default ports and
role groups. `scripts/model_sessions.py` owns the named process registry and
checks ports, headroom and PID/start-time identity. The public entry point is
`scripts/models.py`. The manager is not tied to the current family list;
foreground `start` remains a compatibility path for the existing built-ins.

Each managed instance has its own localhost endpoint and context. The proxy
still targets one explicitly configured upstream; roles do not activate a router.
Classifier and browser-tool execution remain separate host services/workflows.
TurboQuant/MTP is a per-profile feature set, not a prerequisite for all models.
See [model arrangements](model-arrangements.md) for implemented behavior and limits.
