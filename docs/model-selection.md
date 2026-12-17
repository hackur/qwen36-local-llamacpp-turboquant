# Selecting models, instances and groups

A profile selects the weights, engine and defaults. An instance name identifies
an owned process. A group name identifies an arrangement of role instances.
The API model ID is a separate value advertised by that server at /v1/models.

## Choose one model or switch an owned instance

Run from the project root:

```bash
python3 scripts/models.py list
python3 scripts/models.py status
python3 scripts/models.py load lfm3-1.7b --name fast --port 10502 --ctx 4096 --dry-run
python3 scripts/models.py load lfm3-1.7b --name fast --port 10502 --ctx 4096
./scripts/healthcheck.sh 10502
# Stop only fast, then start Crow at its retained port:
python3 scripts/models.py switch fast crow-9b --ctx 4096
python3 scripts/models.py unload fast
```

Open the UI at the instance's port, such as http://127.0.0.1:10502/.
The corresponding API base is http://127.0.0.1:10502/v1. Changing a request's
model string does not load different weights into a single-model server;
llama.cpp may ignore that string in single-model mode. Verify /v1/models
before sending work, especially after switching a port to another model.
The health checker discovers the advertised ID, refuses ambiguous selection,
and preserves the native thinking default. Use --model ID for a multi-model
endpoint, or --health-only to avoid inference. Requests have bounded timeouts.

## Named groups and mixed engines

```bash
python3 scripts/models.py load-group collector-reviewer --dry-run
python3 scripts/models.py load-group collector-reviewer
python3 scripts/models.py status
# Change one member, retaining its role and port:
python3 scripts/models.py switch collector-reviewer-collector mimo-9b --ctx 4096
python3 scripts/models.py unload-group collector-reviewer
# Choose another arrangement after unloading the old one:
python3 scripts/models.py load-group single-reviewer
```

There is no atomic switch-group command. Unload the previous group and load
the next explicitly. Individual switches attempt rollback on startup failure;
group startup rolls back only newly started members on partial failure.
Edit configs/model-sessions.json, or an ignored data/my-layout.json supplied
with --session-config, to name your own groups and configure members/engines.
Ports must be distinct and memory guards must pass. Engine-specific MTP,
KV types, tool support and projectors remain per-profile capabilities.

The collector-reviewer preset uses LFM3 on :10502 and Crow on :10503. The
single-reviewer preset uses Crow on :10502. They therefore conflict if loaded
unchanged at the same time. The launchd primary server at :10501 is external
to the manager and cannot be adopted, unloaded or switched by these commands.
See [arrangements and ownership](model-arrangements.md) before using the
`make switch` / `scripts/switch-model.sh` controls: a switch stops everything
this repo runs (including managed sessions bound to the incoming profile's
port) and restarts the chosen profile under launchd, while `make stop` tears
down the whole primary stack.

## Names and the current WebUI

| Profile | Default API model ID | Default engine | Default port |
| --- | --- | --- | --- |
| qwen38 | qwen3.8-local | TurboQuant fork | 10501 |
| lfm3-1.7b | lfm3-1.7b-local | Official LFM3-capable llama.cpp | 10502 |
| crow-9b | crow-9b-local | Pinned mainline | 10502 |
| mimo-9b | mimo-9b-local | Pinned mainline | 10502 |
| journalist-9b | journalist-9b-local | Pinned mainline | 10502 |
| inkling2-mini-q3 | inkling2-mini-q3-local | Isolated upstream v1.1.0 (`.runtime/`) | 10504 |
| qwen4-35b-a3b-q4km | qwen4-35b-a3b-q4km-local | Isolated upstream v1.1.1 Metal (`.runtime/`) | 10505 |
| qwen4-35b-a3b-unbound-q4km | qwen4-35b-a3b-unbound-q4km-local | Isolated upstream v1.1.1 Metal (`.runtime/`) | 10506 |
| nanbeige4-3b-q8 | nanbeige4-3b-q8-local | Pinned mainline (nanbeige arch) | 10507 |

The launchd primary route (`scripts/switch-model.sh`, always port 10501)
additionally exposes the env-file profiles `qwen36-27b-heretic`,
`qwen36-35b-a3b`, `agents-a1-mtp-working`, `inkling2-mini`,
`nanbeige4-3b-q8`, `qwen4-35b-a3b-q4km` and
`qwen4-35b-a3b-unbound-q4km`; see [service controls](service.md) for the
switch mechanics and the per-model setup guides linked from the README.

Default ports are alternatives, not an instruction to load every profile.
Managed profile IDs are declared as settings.model_id and passed through to
--alias (or MODEL_NAME for the primary launcher). list, dry-run plans and new
session status expose the ID. You can set a distinct ID for a new instance:

```bash
python3 scripts/models.py load lfm3-1.7b --name collector --port 10502 \
  --setting model_id=research-collector --dry-run
```

This changes future launch plans, not running server aliases or existing
client bindings. Historical stopped registry entries may lack model_id.
An instance's --name does not automatically rename its API model ID.

On 2026-11-04 the running :10501 WebUI displayed qwen3.8-local and its 27.32B
model information, matching the API. In the current single-model mode the
model-name button opens Model Information. It does not discover other
servers or the Python session registry. The pinned UI's model service reads
relative /v1/models from its own server. It has a separate native router mode,
but that mode is not configured here. The newer LFM3 UI instead exposes a
Models page listing its one served model; it also does not discover other ports.
Compatibility with multiple
independently selected engine builds has not been demonstrated.

configs/opencode.json also currently lists only Qwen direct/proxy providers;
those Qwen labels do not rename the independent LFM3/9B profiles. The :11500
compaction proxy is optional, currently stopped, and is not a multi-model router.
While the qwen38 profile runs, its alias is retained to preserve client
bindings; after a switch, :10501 advertises the switched profile's alias and
clients must target that id (verify with GET /v1/models).

## Optional LiteLLM front door: proposed, not active

LiteLLM can map a friendly model_name to an OpenAI-compatible endpoint using
model: openai/BACKEND_ID and api_base ending in /v1. Its
[official endpoint guide](https://docs.litellm.ai/docs/providers/openai_compatible)
describes that mapping. The following is an inert design example for the
unchanged collector-reviewer preset, not an installed configuration:

```yaml
model_list:
  - model_name: local-lfm3-1p7
    litellm_params:
      model: openai/lfm3-1.7b-local
      api_base: http://127.0.0.1:10502/v1
      api_key: local-placeholder
  - model_name: local-crow-9b
    litellm_params:
      model: openai/crow-9b-local
      api_base: http://127.0.0.1:10503/v1
      api_key: local-placeholder
  - model_name: local-qwen38-27b
    litellm_params:
      model: openai/qwen3.8-local
      api_base: http://127.0.0.1:10501/v1
      api_key: local-placeholder
router_settings:
  model_group_alias:
    research-collector: local-lfm3-1p7
    research-reviewer: local-qwen38-27b
```

A client could then request local-crow-9b explicitly or research-collector
by role. A backend must already be running. The placeholder key is for the
local unauthenticated backend, not a gateway access policy. Any future gateway
must remain loopback-only and have its own reviewed client configuration.

LiteLLM's [load-balancing guide](https://docs.litellm.ai/docs/proxy/load_balancing)
explains that repeating model_name pools deployments and that
model_group_alias creates alternate names. That is request routing, not this
project's process-loading group. Do not pool small and large models unless
they are intentionally interchangeable for the workload. There is no current
coupling that loads/unloads servers, updates routes after a switch, or grants
browser tools. Switching :10502 from LFM3 to MiMo requires updating and checking
its gateway mapping; a stale name must not silently stand in for another model.

A separate local LiteLLM source checkout exists, but no LiteLLM integration is
started or enabled by this harness. No token or speed savings are claimed.
A gateway-capable client or separately validated UI/router integration would
be needed for one combined picker; pointing the existing :10501 page at it
has not been implemented. Browser execution continues through the host's
OpenClaw gateway and source-preserving handoff workflow.
