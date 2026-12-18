# Local Model Harness

This repository is the source of truth for local model usage: llama.cpp
engines, model profiles, the compaction proxy, optional Laya classifier,
browser workflows and agent handoff conventions. Past, present and future
models belong here with explicit compatibility and validation records.

The built-in default primary profile is **Qwen3.8-27B Q8_0** on Apple Silicon
through the pinned TurboQuant llama.cpp fork; whichever profile was last
selected with `scripts/switch-model.sh` is what actually runs (check with
`./scripts/status.sh` or `scripts/active-profile.sh`). The model server listens
on `:10501`; an optional
Node compaction proxy can listen on `:11500` when started separately.
`scripts/switch-model.sh <profile>` replaces whatever runs on `:10501` with any
other configured profile (Qwen3.6 variants, Qwen4-35B-A3B and its Unbound
finetune, Inkling 2 Mini, Nanbeige4.3-3B, Crow 9B) under the same launchd job,
so the selected model survives reboots. See
[model selection](docs/model-selection.md) for the full profile table.

The default runtime on `http://127.0.0.1:10501` enables:

- native 262,144-token context;
- explicit q8_0 K / turbo3 V cache for Qwen3.8's 6:1 GQA layout;
- adaptive, chained embedded-MTP decoding (depth 3–8);
- the matching BF16 vision projector;
- Qwen3.8 thinking mode and preserved reasoning history;
- llama.cpp metrics, native WebUI, WebUI MCP CORS proxy, and all built-in agent tools.

Profiles have separate capabilities; Qwen-specific MTP, cache settings and
projectors must not be assumed to work with another model. See
[experimental models](docs/experimental-models.md) for LFM3 and existing 9B
Qwen derivatives, and the [agent harness contract](docs/agent-harness.md)
for the preferred OpenClaw browser route and source-preserving handoffs.
Routing is explicit; adding a model or tool does not activate it.
Use `python3 scripts/models.py list` for configured profiles and role groups.
`load`, `unload`, `switch`, `load-group` and `unload-group` manage explicitly
owned background instances; `start` retains the foreground compatibility path.
See [model selection and API names](docs/model-selection.md),
[one-model and multi-model arrangements](docs/model-arrangements.md). See the [engine normalization audit](docs/engine-normalization.md)
for source/build differences, safe unloading and upstream-port options.

## Quick start

```bash
brew install cmake jq
make model-link       # links existing LM Studio Qwen3.8 artifacts
make build            # builds the pinned Metal engines
make preflight        # checks Qwen3.8 artifacts, engine pins and required flags
make start            # background full runtime
make open             # native llama.cpp WebUI
```

If the model is managed by the macOS login agent, use `make service-status`,
`make service-stop`, and `make service-start`. The agent has `KeepAlive=true`,
so killing `llama-server` alone causes a restart. `make stop` also stops the
agent and leaves its registration in place. See [service controls](docs/service.md)
for registration, restart, and removal.

The plist runs the launcher in `foreground` mode with `MODEL_PROFILE` set to
the last switched profile, so the launchd job's PID is `llama-server` itself:
launchd owns the full lifecycle (signals, crash restarts) and no shell stays
parent of the server — reboots and crashes come back on that profile. Plain
`make start`/`make stop` bypass the job and always use the built-in Qwen3.8
defaults. Start/stop/restart for each
server:

| Server | Start | Stop | Restart |
| --- | --- | --- | --- |
| Model (`:10501`) | `make service-start` (or `make start`) | `make stop` | `make service-restart` / `make restart` |
| Baseline (`:10500`) | `make start-baseline` | `make stop` | `make restart-baseline` |
| Proxy (`:11500`) | `make proxy-start` | `make proxy-stop` | `make proxy-restart` |
| Laya (`:18000`) | `make laya-start` | `make laya-stop` | `make laya-restart` |

`make start-all [M=<profile>]` brings up model + proxy together (`LAYA=1`
adds the classifier); `make restart-all` is `make stop` + `make start-all`.
`make switch M=<profile>` (or `./scripts/switch-model.sh <profile>`) swaps
model profiles: it stops everything this repo runs — proxy, launchd job, all
repo llama-servers and port-colliding managed sessions — then starts the
chosen profile under the launchd agent with `MODEL_PROFILE` set, so crash
restarts and reboots come back on the model you last switched to. Add
`--with-proxy` to also bring the proxy back up against the new model alias.
Available profiles are every `configs/models/*.env` name plus the built-in
`qwen38` default; `scripts/switch-model.sh --help` lists them.

The Heretic variant (`qwen36-27b-heretic`) is a Qwen3.6-27B uncensored
code finetune with F32 vision projector, MTP disabled, reasoning-preserve
off. The 35B-A3B (`qwen36-35b-a3b`) retains MTP and full feature parity with
the primary profile. Both run on port 10501 via the TurboQuant engine.
`agents-a1-mtp-working` is a lightweight Tribbler Agents-A1 Q4_K_M profile
(LM Studio weights, text-only, MTP off). The Qwen4 profiles, Inkling 2 Mini
and Nanbeige4.3-3B use other engines and are documented in
[qwen4-local](docs/qwen4-local.md),
[experimental-models](docs/experimental-models.md) and
[nanbeige4-3b-local](docs/nanbeige4-3b-local.md).

Finder users can double-click `Qwen3.8.command`.

The expected local artifacts are:

- `lmstudio-community/Qwen3.8-27B-GGUF/Qwen3.8-27B-Q8_0.gguf`
- `lmstudio-community/Qwen3.8-27B-GGUF/mmproj-Qwen3.8-27B-BF16.gguf`

Set `MODELS_ROOT=/path/to/ggufs` when they are not under LM Studio's default
cache. See [install-models](docs/install-models.md).

## Security profile

`make start` deliberately uses llama.cpp `--agent`, which enables its WebUI MCP
proxy and built-in read, search, shell, write, edit, time, and info tools. These
are available to agent sessions; a text API request does not invoke every tool.
External MCP tools appear only when configured. The separate compaction proxy
is not started by `make start` and uses shadow mode with local Laya classification.
Run `make laya-start` for the classifier; see [Laya setup](docs/laya.md). The
server binds only to `127.0.0.1` and restricts CORS to localhost, but tool use
still grants the model local-machine capabilities. Do not expose this port.

Use `make start-offline` to keep MTP, vision, reasoning, and metrics while
disabling agent tools and the MCP proxy. See [SECURITY.md](SECURITY.md).

## Runtime controls

Family-neutral defaults live in [`configs/defaults.env`](configs/defaults.env);
the built-in qwen38 profile layers its values from
[`configs/runtime.env`](configs/runtime.env), and every other profile from its
`configs/models/<profile>.env`. Environment
overrides are intentionally temporary:

```bash
MTP=0 make start-foreground                 # same model, no speculative decode
CTX=131072 make start-foreground            # smaller memory footprint
AGENT=0 MCP_CONFIG= make start-foreground   # strict local inference profile
MCP_CONFIG=/abs/path/mcp.json make start-foreground
```

After switching profiles, re-render the client configs so editor/agent bindings
follow the new alias:

```bash
scripts/render-client-configs.sh          # rewrite pins from the active profile
scripts/render-client-configs.sh --check  # exit 1 when stale (CI-style gate)
```

`make start-baseline` runs the same weights and projector through mainline
llama.cpp with f16 KV and no MTP. It exists only as a controlled comparison.
It inherits the `AGENT` default unless overridden. It runs in the foreground
by default; `scripts/start-baseline.sh background [port] [ctx]` (used by
`make restart-baseline`) backgrounds it with a bounded health wait so it can
run alongside the turboquant primary for parallel A/B benchmarks.

## Local validation

```bash
make check            # shell/Python syntax + unit tests + privacy scan
make proxy-test       # compaction proxy tests
make quality          # deterministic text checks against a running model
make eval             # ten-case pass/fail model acceptance gate
make vision           # multimodal request against the same :10501 server
make needle           # 50K long-context recall probe
make bench            # current endpoint throughput
make bench-tui        # queued A/B feature suite
```

There are intentionally no hosted CI workflows. Validation is local because
the meaningful tests require this Mac, these GGUFs, Metal, and a cool chassis.

## Documentation

- [Model selection, names and optional LiteLLM design](docs/model-selection.md)
- [Model arrangements, roles and lifecycle](docs/model-arrangements.md)
- [Observed functional verification](docs/functional-verification.md)
- [Agent harness and OpenClaw browser workflow](docs/agent-harness.md)
- [Experimental model profiles](docs/experimental-models.md)
- [Qwen4-35B-A3B local setup](docs/qwen4-local.md)
- [Qwen4 Unbound local setup](docs/qwen4-local.md#qwen4-35b-a3b-unbound)
- [Nanbeige4.3-3B local setup](docs/nanbeige4-3b-local.md)
- [Single-engine consolidation plan: all profiles on upstream v0.9.0](docs/single-engine-consolidation.md)
- [Architecture and feature flags](docs/architecture.md)
- [Usage and API examples](docs/usage.md)
- [HTTP API surface](docs/api.md)
- [Terminal chat client](docs/demo-chat.md)
- [macOS service controls](docs/service.md)
- [Vision](docs/multimodal.md)
- [MTP](docs/speculative-decoding.md)
- [Agent tools and MCP](docs/mcp-integration.md)
- [Offline mode and validation](docs/offline-mode.md) / [offline validation procedure](docs/offline-validation.md)
- [Benchmarking](docs/benchmarking-discipline.md)
- [Compaction proxy](docs/proxy.md)
- [Compaction strategy and watermarks](docs/compaction-strategy.md) / [watermark tuning](docs/watermark-tuning.md)
- [Proxy hook/middleware contract](docs/hooks-middleware.md)
- [Upstream pins and research](docs/upstream-tracking.md)
- [System info and observed runtime state](docs/system-info.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Primary sources](docs/references.md)
- [Next-steps handoff snapshot](docs/next-steps-handoff.md)
- Historical: [script & lifecycle audit 2026-10-26](docs/script-audit-2026-10-26.md)

## Hardware

Verified on an Apple M3 Max with 64 GiB unified memory. Full native context
needs roughly 35 GiB of process RSS with the current Q8_0 weights, projector,
KV cache, and MTP context. The server is localhost-only and macOS/Metal-tuned.
