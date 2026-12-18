# Changelog

## Unreleased (branch refactor/normalization) — Normalization phases 0–5

Work toward the plan in `NORMALIZATION-PLAN.md`: make the harness a general
local AI tool stack instead of a Qwen3.8-centric project. Phases 0–5 are
complete on branch `refactor/normalization`; phase 6 (repo rename) awaits
approval.

### Proxy tool_filter taxonomy retargeted to real tools

- `proxy/config.yaml`'s `tool_filter.taxonomy` mapped labels to generic
  Claude-style names (Read/Grep/Bash/...) that never occur in this harness's
  requests, so the filter could only fail open. Values now map to the actual
tool names: search → read_file/grep_search/file_glob_search, edit →
write_file/edit_file, shell and browse → exec_shell_command. Live replay
confirms correct labels on all four intents; a guard test in
`proxy/tests/tool-filter.test.js` blocks drift back to legacy names.
- Observed and documented: the classifier reads criteria values as label
descriptions (an `"all"` value collapses every intent onto that label), and
this checkpoint's toolset confidences run ~0.04–0.24, so the 0.6 gate still
never passes — gate tuning remains pending soak data.

### Active-profile resolution (phase 1)

- New `scripts/active-profile.sh` resolves the running profile: override env →
  loaded launchd job's MODEL_PROFILE → gitignored `data/active-profile`
  mirror → qwen38 fallback. `service.sh register` writes the mirror; tests in
  `tests/test_active_profile.py`.

### Family-free service identity and labels (phase 2)

- Launchd job renamed `com.local.qwen3-8.turboquant` →
  `com.local.model-harness`; `configs/service.env` is the single source of
  truth, the plist template renders `__LABEL__`, and service.sh migrates
  pre-rename hosts (bootout old job, preserve MODEL_PROFILE, re-register).
  Migration executed live with the profile preserved.
- `status.sh`/`info.sh` report "Model server (<active profile>)" instead of a
  hardcoded family label; logs are role-based (`model-server.log`,
  `model-server-baseline.log`) with compat symlinks to the historical names;
  launcher banners, error messages and Makefile help text follow.

### Defaults layer split (phase 3)

- `configs/runtime.env` (which doubled as global defaults and the qwen38
  profile) split into family-neutral `configs/defaults.env` plus a qwen38-only
  `runtime.env` layer sourced after it. All eight profiles verified
  bit-identical in dry-run before/after; guard tests in
  `tests/test_defaults_split.py`.

### Client configs track the active profile (phase 4)

- New `scripts/render-client-configs.sh` re-renders the model pins in
  `configs/continue.json`, `configs/opencode.json` and the proxy summarizer
  from the active profile's alias; idempotent, with a `--check` staleness mode.
  Dedicated extra providers (crow-9b) are untouched. Tests in
  `tests/test_client_configs.py`. Run it after every profile switch.

### Runtime alias resolution and docs sweep (phase 5)

- bench.py, bench_runner.py, mini-eval.py, needle.py, quality-check.sh,
  test-vision.sh and demo-chat.py resolve the model alias from the live
  server's /v1/models instead of pinning qwen3.8-local; the proxy's same-model
  paths (Tier-3 summarizer, research synthesis, prose hook) follow the
  request's own alias with neutral fallbacks; synthesize-telemetry.py takes
  `--model`; managed sessions declare the primary via `primary_profile` in
  configs/model-sessions.json instead of a hardcoded profiles['qwen38'] lookup.
- New family-neutral benchmark suite `benchmarks/suites/active-profile-smoke.yaml`;
  every checked-in suite must validate (test guard), and the smoke suite must
  carry no family literals. README intro, AGENTS.md (no-family-literals rule
  with exceptions), benchmarking-discipline, usage, model-selection,
  troubleshooting and service docs updated accordingly.
- Test hygiene: launcher dry-run tests are env-hermetic (exported shell vars no
  longer leak into assertions); demo-chat fake server serves /v1/models.

## 2026-12-16 — Profile-aware launchd service and four new model profiles

- Make the macOS login agent profile-aware: `configs/launchd-plist.template`
  carries `MODEL_PROFILE`, `scripts/service.sh register` renders it into the
  plist, and `scripts/start-turboquant.sh` sources the matching
  `configs/models/<profile>.env` at every boot or crash restart. A profile
  may set `SERVER_BIN` to run an engine other than the TurboQuant fork
  (skipping the fork-only turbo3 help check accordingly).
- Rework `scripts/switch-model.sh`: a switch now stops everything this repo
  runs — proxy, launchd job, all vendor and `.runtime/` llama-servers, and
  managed sessions bound to the incoming profile's port — then starts the
  chosen profile under launchd with `MODEL_PROFILE` set, so reboots and crash
  restarts return to the last selected model. `_common.sh`'s process scan now
  covers isolated `.runtime/` engine builds.
- Add four switch profiles (`configs/models/*.env`) and matching managed
  sessions (`configs/model-sessions.json`): Inkling 2 Mini UD-Q3_K_XL on an
  isolated upstream v1.1.0 build (:10504 managed), stock Qwen4-35B-A3B Q4_K_M
  and its Unbound finetune on an isolated upstream v1.1.1 Metal build
  (:10505/:10506 managed, 256K context), and Nanbeige4.3-3B Q8_0 on the
  pinned mainline vendor build (:10507 managed). All also run as launchd
  primaries on :10501 through the switch script.
- Document the new profiles in `docs/qwen4-local.md` and
  `docs/nanbeige4-3b-local.md`; extend `docs/experimental-models.md` with the
  Inkling switch route. Update README, model-selection (full profile table),
  service, usage, architecture, troubleshooting, api, demo-chat, multimodal,
  speculative-decoding, offline-mode, install-models, benchmarking,
  system-info, references and upstream-tracking for the profile-aware service
  and the new engines; note the post-plan profiles in the single-engine
  consolidation status.
- Tests: `test_stop_scripts.py` parses `proxy/config.yaml`'s listen port
  without importing PyYAML. `.gitignore` adds `.runtime/` for the isolated
  per-model engine builds.

## 2026-11-07 — Single-engine consolidation plan

- Add `docs/single-engine-consolidation.md`: research and a two-route plan
  for running all five profiles (Qwen3.8, LFM3, Crow, MiMo, Journalist)
  from one upstream llama.cpp v0.9.0 binary. Route 1 is a pure-upstream
  candidate with a Qwen flag remap (rotated q4_0/q8_0 V in place of
  turbo3, fixed `draft-mtp` in place of adaptive chained MTP) and a
  five-model validation matrix; Route 2 scopes the fork port already
  probed in `docs/engine-normalization.md`. Plan only: no engine, pin,
  profile or service changed.

## 2026-11-04 — Configurable model arrangements

- Add data-driven engine profiles, per-instance context and settings, estimated
  resource budgets, and role groups without automatic task routing.
- Add named background load/unload/switch operations with owned-process checks,
  bounded readiness, failure cleanup and rollback. Existing login services stay
  external; foreground compatibility commands remain available.
- Document one-model and multi-model workflows, browser-collector/reviewer
  roles, the verified LFM3/Crow concurrent arrangement and LFM3-to-MiMo member
  switch, and limits of the pending merged engine.
- Expose per-profile API model IDs without renaming running services; explain
  native UI selection and a proposed, inactive LiteLLM front door.
- Make health checks discover the server model ID, preserve native thinking
  defaults and use bounded timeouts; record live UI/proxy/classifier checks.
- Preserve other models' symlinks and refuse replacement of real artifacts when
  linking primary Qwen files. No source or model download is performed.

## 2026-11-04 — Local model harness

- Broaden the project contract to model profiles, proxy, classifier, browser
  tools and source-preserving handoffs; prefer the installed OpenClaw CLI.
- Add a common foreground model entry point, preserving per-engine features
  and the working Qwen/LFM3/9B builds; document upstream-port options.
- Archive complete supplied browser captures with provenance, hashes, readable
  views and explicit handoff truncation. Mark bounded research previews.
- Include the pending service/lifecycle improvements and experimental profiles;
  fix baseline defaults, text-only projector handling and model-switch helpers.
- Keep private artifacts ignored and scan feature-branch history before pushes.


## Unreleased

### Proxy tool-set routing (Phase 7)

- The `tool_filter` section in `proxy/config.yaml` (checked in as `shadow`)
  adds a `toolset` choice question to the SAME single Laya `/v1/systemone`
  pass that answers route classification, so the classifier hot path costs
  one call per request regardless of how many consumers are active. Its
  `local_url` / `model` (empty = reuse the `jev` section's) apply to the
  shared call, and the timeout is the max of both sections' timeouts.
- The `taxonomy` maps each label to a list of tool names to keep (or the
  string `all` = never filter). Tune the labels and names to your harness's
  actual tool names; labels unknown to the taxonomy never pass the gate.
- Gate: choice is `all`, the label maps to `all`, or the label is in the
  taxonomy with confidence >= `tool_filter.confidence` (default 0.6).
  `enforce` mode then forwards the request with ONLY that set's tools; the
  checked-in `shadow` mode records the decision instead. Per-request
  telemetry gains a `rewrite.tool_filter` entry
  `{choice, confidence, passes, mode, selected, dropped}`.
- Fails open everywhere: classifier down, timeout, low confidence, unknown
  label, or a request with no tools leaves the forwarded tool list
  unchanged.
- `proxy/src/jev.js`: `routeLocalRequest` now accepts `toolsetCriteria` and
  returns `toolset` / `toolsetConfidence`; the question builder is exported
  as `buildRouteQuestions` so callers and tests share one taxonomy source.
- New `proxy/tests/tool-filter.test.js`: shadow, enforce, low-confidence,
  unknown-label, `all`, no-tools, and classifier-down (fail-open) cases.
- `scripts/laya-server.py` exits with an actionable message when the pinned
  checkpoint cache is missing or incomplete (`make laya-download` first),
  instead of a raw huggingface_hub traceback inside the LaunchAgent.
- `docs/laya.md` gains a Tool-set routing section; `docs/proxy.md` notes the
  shared pass and the `tool_filter` capability.

### Local Laya classifier service

- Added `scripts/laya.sh`, `scripts/laya-server.py`, and
  `scripts/laya-download.py`: a pinned local Laya typed-decisions
  classifier served on `127.0.0.1:18000` through a `com.local.qwen.laya`
  login agent. The checkpoint (`convaiinnovations/laya-typed-decisions`
  @ `e929ae5c`) is hash-verified at download time, served offline with
  `HF_HUB_OFFLINE=1`, and unpinned/`jev-latest` requests are pinned to the
  installed checkpoint.
- The proxy's JEV gate now points at the local service: `jev.local_url` is
  `http://127.0.0.1:18000`, `jev.model` is `typed-decisions`, and the mode
  is `local-only` so a dead classifier is a hard local miss rather than a
  TypeSafe cloud fallback. Requests carry the model pin in the
  `/v1/systemone` body, and `/proxy/info` plus the per-request rewrite
  telemetry expose `jev.model`, `jev.local_url`, `jev_route`, and
  `jev_confidence`.
- The checked-in proxy mode is now `shadow`: the classifier and candidate
  rewrite are evaluated and logged while the ORIGINAL request is forwarded
  upstream. `enforce` remains opt-in behind the replay + needle quality
  gates in `docs/compaction-strategy.md`.
- New Makefile targets: `laya-install`, `laya-download`, `laya-start`,
  `laya-stop`, `laya-status`, `laya-smoke`; `make status` reports the
  `:18000` listener. Setup and acceptance evidence are in `docs/laya.md`.

### Service and stop controls

- Added `scripts/service.sh` and Makefile targets `service-status`,
  `service-register`, `service-start`, `service-stop`, `service-restart`,
  and `service-unregister` for the `com.local.qwen3-8.turboquant` login
  agent. Registration preserves an existing installed plist; stop unloads
  the job but retains it. `install-launchd`/`uninstall-launchd` remain as
  aliases.
- `make stop` now stops the compaction proxy, the launchd agent, and the
  repo's model servers. Added `make proxy-stop` (port-anchored stop of the
  `:11500` proxy) and a `--processes-only` escape hatch on
  `scripts/stop-all.sh`. The model-server scan now uses `ps -axww` plus an
  anchored vendor-path match because `pgrep -f` cannot see the llama-server
  700+ character command line.
- `make info` distinguishes a registered-but-stopped agent from an
  unregistered one.

### Proxy and operator guidance

- Documented the separate llama.cpp WebUI MCP proxy and optional Node
  compaction proxy, including direct client routing and default passthrough.
- Added the optional JEV/Laya classifier integration and standalone research
  script. The classifier gate stays disabled until `jev.local_url` is set;
  Laya is not launched by this project.
- Exposed proxy mode and classifier-gate state through `make status` and
  `/proxy/info`; clarified current versus configured context.
- Cleared inherited external MCP configuration in `make start-offline`.
- Updated the Node proxy's `js-yaml` dependency to 5.4.2.

### Qwen3.8-only runtime

- Removed every legacy model alias, sidecar, symlink, launcher, template, and
  benchmark suite. The project now accepts only Qwen3.8-27B Q8_0 and its BF16
  projector.
- Replaced distributed model defaults with `configs/runtime.env`.
- Unified text and vision on `:10501` with explicit q8_0/turbo3 KV.
- Enabled preserved reasoning, metrics, native agent tools, and the WebUI MCP
  proxy by default; added `make start-offline` for the restricted profile.
- Enabled the fork's Metal-validated adaptive chained MTP implementation with
  a 3-token floor and 8-token ceiling.
- Fixed baseline `--dry-run` and added behavioral launcher tests.
- Replaced the benchmark TUI spawn stub with a real detached runner and a
  Qwen3.8-only controlled-comparison suite.
- Removed the external supergateway bridges and small summarizer sidecar. The
  current server has native tools/direct MCP support; the proxy can summarize
  through the same Qwen3.8 upstream.
- Removed the orphan root npm lock; the proxy still supports Node 20+.
- Kept all testing local; no hosted CI workflow is present or planned.
- Refreshed the locally built engine pins to llama.cpp `95b8e33e16` and
  TurboQuant `cfd7bde3f` after full-feature runtime checks and a prior-pin
  throughput control.
- Made `make quality` fail when the full runtime is unavailable instead of
  silently emitting empty baseline output, and made `make bench` default to the
  documented five runs.
- Passed the accepted build's 50K recall probe at 44,486 actual prompt tokens
  while the native 262,144-token window was loaded.
- Added a failing ten-case model acceptance gate with Qwen3.8's official
  thinking/non-thinking sampling profiles; the accepted build passes 10/10.

## v0.0.2 — 2026-05-07

Historical multi-model release. Superseded by the Qwen3.8-only architecture;
see tag `v0.0.2` for its exact documentation and implementation.

## v0.0.1 — 2026-04-29

Initial local llama.cpp/TurboQuant proof of concept. See tag `v0.0.1`.
