# Troubleshooting

## Preflight reports a missing artifact

Run `make model-link`. It expects the exact Q8_0 weights and BF16 projector
under LM Studio or `MODELS_ROOT`. Other quant filenames are not silently used.

## Required server flag is missing

The selected binary predates the feature set the profile needs. For the
Qwen3.8/TurboQuant route run `make upgrade`, then validate the candidate
before updating pins; do not remove the guard. For a profile with its own
engine, check `SERVER_BIN` in its env file points at an existing build (the
isolated `.runtime/` engines are gitignored and must be built separately);
non-TurboQuant engines skip only the fork-specific turbo3 check.

## Another llama-server is running

Run `make stop`. The 27B Q8_0 model, projector, full context, and MTP context
are intentionally single-process on this 64 GiB machine. `ALLOW_STACK=1` is
reserved for controlled short comparisons on a cool chassis. Note that the
process scan covers vendor builds and the isolated `.runtime/` engines alike,
so a stray Inkling or Qwen4 server is stopped by the same command.

## A switched model did not survive a reboot (or came back wrong)

The launchd job runs whatever `MODEL_PROFILE` its plist carries. Check it with
`scripts/service.sh status` and by reading
`~/Library/LaunchAgents/com.local.model-harness.plist` (legacy hosts: the
same path under the legacy label `com.local.qwen3-8.turboquant`); re-run
`./scripts/switch-model.sh <profile>` to re-register the job with the intended
profile. A profile whose `SERVER_BIN` engine or artifacts are missing fails at
boot — `logs/launchd.err` and `logs/model-server.log` name the missing path.

## Memory pressure or slow generation

Start with `CTX=131072 make start-foreground`. Disable MTP with `MTP=0` to
separate speculative-context memory from model/KV pressure. Check Activity
Monitor for compression and swap before attributing speed loss to the engine.

## Agent tools are unavailable

Confirm `AGENT=1` and check `/tools`. The server must advertise `--agent`; the
launcher refuses older builds. External MCP servers additionally require a
readable `MCP_CONFIG` file.

## Proxy or JEV classifier appears inactive

Run `make status`. The compaction proxy is a separate process and needs
`make proxy-start`; clients must send requests to `:11500`. Its default mode
is `shadow`. Start the classifier with `make laya-start` and query
`make laya-status`. JEV classification requires `jev.local_url` to point
to a running Laya-compatible service. `GET /proxy/info` reports `mode` and
`jev.enabled`. The demo script starts only fake classifier servers.

## Strict offline audit fails

Stop the server and launch `make start-offline`. Full agent mode intentionally
contains an MCP CORS proxy and is not the offline validation profile.

## Vision is inaccurate

Confirm the BF16 projector is the one from the same Qwen3.8 GGUF repository.
The launcher passes a 1024-token minimum for images. Run `make vision`; if a new
engine pin changed the result, return to the previous accepted SHA. The other
vision profiles carry their own projectors (Qwen4 Q8_0, Inkling F16); check
`MMPROJ_FILE` in the profile env file before blaming the weights.

## Benchmark TUI waits on a port

This is deliberate. Only one A/B side may listen at a time. Follow the launch
comments in the suite file (`benchmarks/suites/qwen38-features.yaml` or
`active-profile-smoke.yaml`), stop the current side,
and start the requested one.
