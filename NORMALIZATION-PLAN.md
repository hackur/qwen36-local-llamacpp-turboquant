# Normalization plan — from "Qwen harness" to a local AI tool stack

Drafted 2026-12-18. Goal: make the repository read as a general **local AI
tool harness** (model servers, compaction proxy, classifier routing, browser
and agent workflows) where any configured model profile is a first-class
citizen — instead of a Qwen3.8-centric project that grew other models by
attaching them at the edges.

**Status 2026-12-18 (branch `refactor/normalization`): phases 0–5 complete.**
Phase 6 (repo/directory rename) remains, blocked on explicit approval and the
history-scrub push decision. Every phase landed with its own commits, guard
tests where applicable, and the local gates green (unittest discover 89/89,
make proxy-test 154/154, diff-check clean).

This is a plan document, not a change record. Nothing below is done unless a
phase lists evidence of completion. Work phases in order; each phase is
independently shippable and reversible.

## Why now (the problem, concretely)

The Qwen3.8 lineage was hardcoded before the profile system existed, so today:

- **~204 references** to `qwen38` / `qwen3.8` / `qwen36` across scripts,
  configs, proxy source and tests (inventory taken 2026-12-18).
- `configs/runtime.env` is titled "Qwen3.8 runtime defaults" yet doubles as
  the global default layer every launcher sources; its Qwen-specific values
  (turbo3 KV, MTP chain, thinking-mode sampling) are only correct for one
  profile family.
- `scripts/service.sh` defaults `MODEL_PROFILE=qwen38`; error messages point
  at `logs/qwen38.log`; the launchd job label is
  `com.local.qwen3-8.turboquant`.
- `scripts/status.sh` / `info.sh` label :10501 "Qwen3.8 full runtime" no
  matter which profile is live (known defect, handoff item #5).
- Client configs (`configs/continue.json`, `configs/opencode.json`, root
  `opencode.json`, proxy summarizer model) pin the alias `qwen3.8-local`, so
  they only work while the qwen38 profile runs.
- Benchmark suite is named `qwen38-features.yaml`; tests hardcode its path.
- Repo/directory slug is still `qwen36-local-llamacpp-turboquant` (rename
  pending explicit approval — tracked in TODO.md).

The profile machinery itself (`configs/models/*.env`,
`scripts/switch-model.sh`, `scripts/models.py`, managed sessions) is already
model-agnostic and should be kept as the spine. The normalization is mostly
about **defaults, labels, names, and one active-profile pointer** — not a
rewrite.

## Target state

1. One command answers "what is this stack running?" without knowing model
   family names: `scripts/status.sh` reports the *active profile* by reading
   the live server's alias/props, never a hardcoded label.
2. No script, config or test contains a model-family literal except:
   - profile env files themselves (`configs/models/*.env` — their job),
   - historical docs and changelogs (frozen records),
   - explicitly approved exceptions listed in this file's appendix.
3. The active profile is resolved through one mechanism: the launchd job's
   `MODEL_PROFILE`, mirrored to a gitignored `data/active-profile` pointer
   that scripts, status output and client configs can read cheaply.
4. Client configs (continue/opencode/proxy summarizer) either track the
   active profile automatically or are documented as qwen38-only — decided
   once, not per-file ad hoc.
5. Names follow function: service label, log files, benchmark suites and
   eventually the repo slug describe roles ("local model server"), with the
   model family appearing only as data.

## Phases

### Phase 0 — Freeze the baseline (no behavior change) — DONE 2026-12-18

- Full gate on a clean tree: `make proxy-test` 154/154; unittest discover
  75/75 OK; privacy scan passes on the tree after scrubbing four private
  paths from docs/next-steps-handoff.md (commit 4815f91). History scan still
  flags ef7be28c98a1-era handoff content — resolved by the same scrub for
  future pushes; the ee1fe29/9e62124 rewrite decision remains open.
- Inventory appendix below: every hardcoded reference, classified as
  *rename*, *derive-at-runtime*, *keep-as-data*, or *approved exception*.
- Work happens on branch `refactor/normalization`.

### Phase 1 — Active-profile pointer (the keystone) — DONE 2026-12-18

- `scripts/service.sh register` mirrors the selected profile to gitignored
  `data/active-profile` (switch-model.sh routes through register, so both
  paths are covered). Verified live: re-registering the current job rewrote
  the mirror with `qwen4-35b-a3b-unbound-q4km`.
- New helper `scripts/active-profile.sh`: resolves override env → loaded
  launchd job's MODEL_PROFILE → mirror file → `qwen38` fallback; `--write`
  refreshes the mirror. Verified against the live job (correct profile) and
  with the mirror removed (job path wins).
- Tests: `tests/test_active_profile.py` (override, mirror write/read,
  documented fallback string). 3/3 OK.
- Nothing consumes it yet; phases 2–4 switch over one at a time.

### Phase 2 — Status/labels/log names (user-visible lies first) — DONE 2026-12-18

- `scripts/status.sh` / `info.sh`: primary line now reads "Model server
  (<active profile>)" resolved through scripts/active-profile.sh; info header
  is "Local Model Harness — Info" with a new `profile` row (fixes handoff
  defect). Verified live: status shows the unbound-q4km profile correctly.
- Log names: launchers write `logs/model-server.log` and
  `logs/model-server-baseline.log`; compat symlinks `qwen38*.log` created in
  logs/ (gitignored) and auto-created by the launchers. rotate-logs.sh keeps
  rotating the real files under their historical names; error messages in
  service.sh, switch-model.sh, restart-turboquant.sh and Makefile targets now
  name the role-based paths. Launcher banners use `$MODEL_NAME` instead of a
  hardcoded family. Docs (troubleshooting, handoff cheat-sheet) updated.
- launchd label renamed to `com.local.model-harness` in its own follow-up
  commit (1229c1c): `configs/service.env` is the single source of truth for
  SERVICE_LABEL/SERVICE_LEGACY_LABEL, the plist template renders `__LABEL__`,
  and service.sh migrates pre-rename hosts (bootout old job, preserve its
  MODEL_PROFILE, re-register). Migration executed live: profile preserved,
  server healthy, active-profile.sh resolves via the new job.

### Phase 3 — Defaults layer split — DONE 2026-12-18

- Split executed: `configs/defaults.env` now holds the family-neutral layer
  (ports, feature switches, sampling fallbacks, MCP config);
  `configs/runtime.env` keeps only the qwen38 profile layer (alias, CTX, KV
  pair, MTP chain, projector tokens, rope escape hatches) and is sourced after
  defaults by `_common.sh`, so environment and profile values still win.
- Acceptance met: dry-run commands for all eight profiles are bit-identical
  before/after the split (modulo the per-run tmpdir path), verified with a
  clean environment and the old combined defaults file replayed side by side.
- Guard tests in `tests/test_defaults_split.py`: neutral layer carries no
  family variables, sourcing order is defaults→runtime, runtime keeps the
  qwen38 layer, profile env files use only `:=` defaults.
- Docs updated: README runtime-controls section, docs/architecture.md,
  docs/service.md, handoff cheat-sheet; launcher/switch comments now name both
  layers.

### Phase 4 — Client configs track the active profile — DONE 2026-12-18

- Policy decided: TRACK. `scripts/render-client-configs.sh` rewrites the model
  pins in `configs/continue.json`, `configs/opencode.json`, root
  `opencode.json` and the proxy summarizer's `model:` from the active profile's
  alias (resolved via scripts/active-profile.sh + the profile env file).
  Dedicated extra providers (crow-9b) are left untouched; agent model strings
  whose provider no longer resolves are repointed at the re-keyed primary.
  `--check` mode exits 1 when any file is stale; rendering is idempotent.
- tests/test_client_configs.py: idempotency + check-mode, every model reference
  resolves against existing provider blocks, active alias present after render,
  crow-9b block survives unchanged.
- Docs updated: README runtime controls, docs/usage.md editor-clients section,
  docs/model-selection.md, handoff defect list (items #5 second/third bullets
  and the launcher-env bullet marked fixed). Closes handoff defect #5's third
  bullet.

### Phase 5 — Tests, benchmarks, docs sweep — DONE except README framing + AGENTS.md rule, 2026-12-18

- `qwen38-features.yaml` kept as-is (it genuinely tests qwen38 features); new
  family-neutral `benchmarks/suites/active-profile-smoke.yaml` benchmarks the
  active :10501 profile against the mainline baseline with generic labels.
- tests/test_bench_orchestration.py: every checked-in suite must validate, and
  the smoke suite must contain no family literals in jobs/labels.
- Makefile: `bench` derives its label from the live server's advertised alias;
  bench-suite/bench-tui/needle help text de-Qwenified.
- Docs updated: benchmarking-discipline.md (smoke suite), troubleshooting.md
  (suite comments reference); README intro now states the built-in default
  profile plus what actually runs; AGENTS.md carries the no-family-literals
  rule with its exception list.
- Runtime alias resolution sweep (commits 4654191, 9b76b86, 2ef9f4e, 5728e4e,
  554e404): bench.py, bench_runner.py, mini-eval.py, needle.py,
  quality-check.sh, test-vision.sh and demo-chat.py read the model alias from
  the live server's /v1/models instead of pinning qwen3.8-local; the proxy's
  same-model paths (Tier-3 summarizer, research synthesis, prose hook) follow
  the request's own alias with neutral fallbacks; synthesize-telemetry.py takes
  --model; model_sessions.py declares the primary via
  `primary_profile` in configs/model-sessions.json instead of a hardcoded
  profiles['qwen38'] lookup. All live-verified against the running profile.
- Phase 5 complete: unittest discover 89/89, make proxy-test 154/154.

### Phase 6 — Repo/directory rename (blocked on approval)

- GitHub repo `hackur/qwen36-local-llamacpp-turboquant` → family-free slug;
  local directory rename + remote update; privacy scan of full history first
  (the pending `ee1fe29`/`9e62124` scrub decision from the handoff should be
  resolved in the same push window).

## Verification per phase

- Dry-run command diffs for every profile (before/after must be identical
  except intentional label changes).
- `make check`, `make proxy-test`, privacy scan green at each phase boundary.
- One live round trip through the stack per phase that touches runtime:
  switch route reload + bounded completion, or managed-session load where
  relevant. Do not restart services merely to test (AGENTS.md rule).

## Risks and guardrails

- **Do not break the launchd contract**: the job must keep returning to the
  last switched profile across reboots; the pointer file is a mirror, never
  the source of truth for launchd itself.
- **Bit-identical flags under switch route**: phase 3's acceptance test is a
  dry-run diff, not a vibe check.
- **Preserve ignored artifacts**: models/, .runtime/, data/ untouched by any
  rename; git mv only tracked paths.
- Each phase lands as its own commit(s) so rollback is one revert.

## Appendix — inventory (2026-12-18 snapshot)

Files carrying family literals (204 matches total), classified:

| Area | Files | Class |
| --- | --- | --- |
| Profile env files | `configs/models/*.env` (8) | keep-as-data |
| Runtime defaults | `configs/runtime.env` | phase 3 split |
| Service/labels | `scripts/service.sh`, plist template, `logs/qwen38.log` refs | phase 2 |
| Status labels | `scripts/status.sh`, `scripts/info.sh` | phase 2 |
| Client configs | `configs/continue.json`, `configs/opencode.json`, root `opencode.json`, `proxy/config.yaml` summarizer model | phase 4 |
| Launchers | `start-turboquant.sh`, `start-baseline.sh`, `_common.sh`, `switch-model.sh`, `restart-turboquant.sh`, `start-all.sh` | phase 3 (defaults) + message scrub |
| Tooling | `models.py`, `model_sessions.py`, `list-models.sh`, `bench*.py`, `needle.py`, `mini-eval.py`, `demo-chat.py`, `quality-check.sh`, `preflight.sh`, `test-vision.sh`, `rotate-logs.sh`, `synthesize-telemetry.py`, `symlink-models.sh` | derive-at-runtime where they assume qwen38; keep literal only where the tool is genuinely qwen38-specific |
| Benchmarks/tests | `benchmarks/suites/qwen38-features.yaml`, `tests/test_bench_orchestration.py`, `tests/test_healthcheck.py` | phase 5 |
| Proxy source | `proxy/src/research.js`, `config.js`, `summarizer.js`, `hooks/prose-summarize.js` | mostly comments/defaults; scrub labels, keep behavior |
| Docs/records | README, docs/*, CHANGELOG, handoff | phase 5 (README framing) + frozen history |

Approved exceptions (may keep literals forever): per-model setup guides,
CHANGELOG entries, the heretic-profile commits' content, and anything inside
`vendor/`.