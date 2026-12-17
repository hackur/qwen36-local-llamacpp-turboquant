# One model, several instances, or role groups

The configuration source for managed instances is `configs/model-sessions.json`.
It can describe different model families and engines. The shipped presets are
examples using existing artifacts, not a required set of models. No command
below downloads a model or engine, discovers a paid provider, or activates routing.

For the WebUI, API IDs, individual selection and the optional LiteLLM design,
see [model selection](model-selection.md).

## Terms

| Term | Meaning |
| --- | --- |
| Profile | A model/engine recipe with artifacts, settings and resource bounds |
| Instance/session | One running server process with its own name, port and context |
| Role | The intended job, such as collector or reviewer; no implied tools or routing |
| Group | A configured arrangement of one or more role instances |

Loading starts a process and waits for health. Unloading stops its owned process;
this is not an in-process model-router API or an OS cache purge.

## Actual lifecycle commands

Inspect before loading:

```bash
python3 scripts/models.py list
python3 scripts/models.py status
python3 scripts/models.py load lfm3-1.7b --name fast --ctx 8192 --setting temp=0.2 --dry-run
```

A single managed background instance:

```bash
python3 scripts/models.py load lfm3-1.7b --name fast --ctx 8192
python3 scripts/models.py switch fast crow-9b --ctx 4096 --setting temp=0.4
python3 scripts/models.py unload fast
```

`switch NAME PROFILE` validates the new profile before stopping that named
instance, retains its port unless --port is specified, and uses the new profile's
default context unless --ctx is specified. If loading fails, it attempts to
restore the previous configuration and reports whether rollback succeeded.
A switch is not instantaneous: the old model unloads before the next loads.
It never unloads other named sessions or an external login service.

Independent instances can coexist on distinct ports when headroom permits:

```bash
python3 scripts/models.py load lfm3-1.7b --name collector --port 10502
python3 scripts/models.py load crow-9b --name reviewer --port 10503 --ctx 8192
python3 scripts/models.py unload reviewer
python3 scripts/models.py unload collector
```

Configured role groups provide the same operation explicitly:

```bash
python3 scripts/models.py load-group single-reviewer --dry-run
python3 scripts/models.py load-group collector-reviewer --dry-run
# After inspecting resources and the plan:
python3 scripts/models.py load-group collector-reviewer
python3 scripts/models.py unload-group collector-reviewer
```

Groups preflight all members and distinct ports, check aggregate estimated
memory, then load serially. A partial startup failure rolls back only members
started by that group operation. Roles are recorded on the instances; switching
a member retains its group role. Group settings and port/context overrides
belong in each member's configuration, not global CLI flags.

## Configuration and engine-specific settings

A profile declares argv (an executable plus separate arguments), artifacts,
default port/context, max_ctx, memory_gib, role, engine_family, capabilities and
optional settings/env. Feature labels describe intended capabilities; argv
and env determine the actual enabled behavior. `{repo}`, `{home}`, `{python}`, `{port}`, `{ctx}` and
profile setting names are substituted literally. There is no shell evaluation.
Use absolute executable paths after expansion. Supply a new profile and a
reviewed command for another family/engine without changing manager Python.
Its health endpoint must return HTTP 200 at localhost on the chosen port;
health_path defaults to /health and can be configured for another engine.
Its argv must actually honor the configured port and context placeholders.

`--setting KEY=VALUE` overrides only keys already declared by that profile.
The shipped independent profiles expose temperature (`temp`), top_k, top_p,
repeat_penalty, reasoning, gpu_layers and model_id. The API ID is included
in list, launch plans and new session status; changing it affects future starts. Qwen38 delegates to the existing
primary launcher and exposes its declared sampling, MTP, KV and agent settings.
The managed primary pins artifact identity and clears undeclared external MCP
configuration. Its unset_env list prevents inherited primary-runtime overrides
from leaking into the managed plan; declared env values then apply. The
existing login service configuration is untouched.
Native presets use a --help parse preflight; the primary uses its launcher
--dry-run. These do not load tensors and cannot prove model compatibility.
New engines must declare an appropriate non-loading dry_run_flag if available.

Current presets deliberately use different compatible binaries: official LFM3,
pinned mainline for the 9B models and Nanbeige4.3-3B, TurboQuant for Qwen27B,
and isolated upstream builds under `.runtime/` for Inkling 2 Mini (v1.1.0) and
the two Qwen4 profiles (v1.1.1). MTP, turbo KV, projectors and agent tools are
enabled only by the profiles that declare them. The future merged
upstream/TurboQuant candidate remains blocked as recorded in
[the engine audit](engine-normalization.md); it is not used here.

For private/local overrides copy the configuration under ignored data/ and use
`--session-config data/my-layout.json` after the action. Keep secrets out of
tracked profiles. `list --verbose`, `status --verbose` and saved registry files
provide full settings; ordinary output avoids repeating complete argv/env.

## Resources, ownership and current services

Each profile has an operator-editable memory_gib estimate; reserve_gib defaults
to 4. Loading checks estimated available headroom (macOS memory_pressure, Linux
MemAvailable), and group loading checks the sum. These are conservative guards,
not exact KV/GPU allocation predictions. Context, quantization, reasoning,
projectors and concurrency affect actual memory. Lowering context does not
automatically lower the configured budget. Update budgets only after measuring.
No speed improvement or concurrent-fit guarantee is claimed.

Port conflicts fail before startup. Status reports owned sessions and known
occupied configured ports that the manager does not own. The launchd primary
server on :10501 is external: `unload`/`switch` cannot adopt it. Use its
service controls only in a coordinated window. `scripts/switch-model.sh`
(the `make switch` target) is a different operation: it stops everything this
repo runs — including managed sessions bound to the incoming profile's port —
and restarts the chosen profile under launchd; do not confuse it with
named-session switching.

The POSIX manager records PID, process-group identity and start time under
ignored data/model-sessions/, serializes mutations with a lock, and signals only
matching sessions it created. Per-launch logs and event history remain local;
stale identities are refused. Load waits for health with a bounded timeout and
cleans up its own failed starts. `start PROFILE` is the separate built-in
foreground compatibility path, stopped with Ctrl+C and absent from the registry.
It retains its underlying launcher checks rather than the managed memory budget.
`load PROFILE` now means a managed background session, not a foreground alias.

## Roles, browser collection and larger-model handoff

A collector role may serve a small LFM or 9B model at :10502/v1; a reviewer role
may serve another model at :10503/v1 or use the existing large-model endpoint.
The host chooses these endpoints explicitly. OpenClaw remains the preferred
browser execution route; a role label does not grant browser tools or run them.
The host still executes authorized tool calls, collects pagination/frames/data,
and archives complete supplied captures using collect-source.py. Give the small
model bounded readable evidence and retain raw sources, hashes and truncation
metadata for a larger-model handoff. Keep unresolved findings and retrieval paths.
See [agent/browser workflow](agent-harness.md); no hosted-agent fallback is enabled.

## Implemented versus not demonstrated

Named lifecycle, settings, role groups, port guards, ownership checks and failure
rollback are implemented and checked with tiny local HTTP stand-ins. Shipped
profile plans are inspected without tensor loading. Prior inference checks of
the underlying LFM3/9B engines remain documented separately. A bounded real group check also passed on 2026-11-04: LFM3 at 4K context and
Crow 9B at 8K loaded together, then the owned collector switched from LFM3 to
MiMo 9B at 4K while Crow remained loaded. Each answered one arithmetic probe
correctly; the group then unloaded. Original Qwen/poker process IDs remained
unchanged. Logs and exact plans are under ignored logs/model-arrangements/.

This establishes that particular lifecycle/configuration combination, not
sustained throughput, universal concurrency or exact memory budgets. Qwen 27B
takeover, other cross-engine combinations and the merged-engine candidate remain
untested here and require coordinated validation. The Inkling, Qwen4 and
Nanbeige managed profiles have passed plan/dry-run inspection only; their first
real loads are pending (see their setup guides). The full upstream transfer
remains paused.
