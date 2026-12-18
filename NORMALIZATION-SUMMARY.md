# Normalization summary — 2026-12-18

## What was done

Branch `refactor/normalization` completes phases 0–5 of the normalization plan
and tasks 1–16 of the tasklist. The repository now reads as a general local AI
tool harness where any configured model profile is a first-class citizen, rather
than a Qwen3.8-centric project with other models attached at the edges.

### Phase 0–5 completion (prior work, verified)

- **Phase 1:** Active-profile resolver (`scripts/active-profile.sh`) + register-time mirror to `data/active-profile`. Launchd job label renamed from `com.local.qwen3-8.turboquant` to `com.local.model-harness`.
- **Phase 2:** Role-based status labels and model-server log names (`logs/model-server.log` with compat symlink). Family-free launchd plist template.
- **Phase 3:** Defaults split into family-neutral layer (`configs/defaults.env`) + built-in profile layer (`configs/runtime.env`). Every other profile sources its own `configs/models/<profile>.env`.
- **Phase 4:** Client configs (continue.json, opencode.json, proxy summarizer) track the active profile alias via `scripts/render-client-configs.sh` with `--check` mode for staleness detection.
- **Phase 5:** Proxy same-model paths follow the request's alias instead of a hardcoded string. Benchmarks gained a family-neutral smoke suite. Scripts resolve model alias from the live server rather than pins.

### Tasks 1–5: Literal sweep (code paths)

- **Task 1:** `restart-turboquant.sh` and `start-all.sh` default to the active profile via `scripts/active-profile.sh` instead of hardcoding `qwen38`. Restart accepts any profile whose env file exists.
- **Task 2:** `models.py` derives the built-in foreground profile list from config (`primary_profile` + experimental-models registry) instead of a hardcoded tuple.
- **Task 3:** `test_healthcheck.py` uses an alias-neutral assertion; the health checker does not care about the model string.
- **Tasks 4–5:** Preflight/list-models/stop-all/proxy-tests audited — zero family literals remain outside allowlisted locations.

### Tasks 6–10: Docs sweep

- **Task 6:** All docs classified into frozen record (script-audit, single-engine-consolidation, engine-normalization history), per-model guides (qwen4-local, nanbeige4-3b-local, experimental-models, install-models), and live docs needing framing fixes.
- **Task 7:** Live-doc framing fixed across usage.md, api.md, multimodal.md, demo-chat.md, proxy.md, hooks-middleware.md, service.md, system-info.md, troubleshooting.md, architecture.md, benchmarking-discipline.md. Replaced "the Qwen3.8 runtime" phrasing with profile-neutral language + pointers to `scripts/active-profile.sh` / status output.
- **Task 8:** README neutralized — removed "qwen38 default" framing; built-in profile references are now family-neutral. Per-model guide links kept as legitimate references.
- **Task 9:** Handoff doc refreshed with normalization-branch status section at top describing phases 0–5 completion, gate results, and remaining work.
- **Task 10:** CONTRIBUTING.md and SECURITY.md audited — clean. api.md fixed in task 7 part 1.

### Tasks 11–13: Guard rails

- **Task 11:** `tests/test_no_family_literals.py` scans scripts/, Makefile, proxy/src, tests/ for `qwen3[68]|qwen3\.8` against an explicit allowlist file (`tests/family-literal-allowlist.txt`). Stale-entry detection ensures the allowlist cannot rot. Wired into `make check` via unittest discovery.
- **Task 12:** `scripts/preflight.sh` runs `render-client-configs.sh --check` and fails with the remediation command when client pins are stale.
- **Task 13:** `scripts/status.sh` warns when `data/active-profile` disagrees with the loaded launchd job's `MODEL_PROFILE` (drift detector for the phase-1 mirror).

### Tasks 14–16: Verification hardening

- **Task 14:** `tests/test_profile_dryruns.py` runs every profile (built-in + all env files) through a clean-env dry-run with fake server/artifacts. Asserts alias/ctx/KV/MTP/vision flags match the resolved knob values through the full layering chain (profile → runtime.env → defaults.env → _common.sh fallbacks). Locks the phase-3 acceptance permanently.
- **Task 15:** `tests/test_switch_route_e2e.py` (skipped by default; `RUN_SLOW_TESTS=1` to run) switches to crow-9b, verifies health/alias/mirror/status/render-check, switches back, restores all state. Proves the whole normalized chain works live.
- **Task 16:** One tools-bearing request through :11500 confirmed telemetry records `model=qwen4-35b-a3b-unbound-q4km-local` (active alias) and `tool_filter selected=[read_file, write_file], dropped=[]` (real harness tool names).

### Gate results (2026-12-18)

| Gate | Result |
| --- | --- |
| `make check` (unittest discover) | 96/96 pass, 1 skip (slow switch-route test) |
| `make proxy-test` | 154/154 pass |
| `./scripts/preflight.sh` | Passed (client configs fresh, all features present) |
| Privacy scan — current tree | Passed |
| Privacy scan — reachable history | Failed: home paths in pre-existing commits on main (task 17 decision pending) |

## What still needs to be done

### Task 17: History scrub — DONE 2026-12-18

The privacy scan had flagged home-directory and volume-path strings in eleven
pre-existing commits (seven touching the qwen36 profile env files, four touching
the handoff doc), all already on origin/main. Decision: scrub.

Rewritten via `git filter-branch --index-filter`, mirroring the wording of the
earlier tree-level scrub commit 4815f91: the home-directory LM Studio path
prefix became `$HOME/.lmstudio/` in comment lines, and the handoff doc's
absolute checkout paths became checkout-relative descriptions. Commit messages, authors and dates
are preserved; only blob content changed. Both main and refactor/normalization
were rewritten and verified clean across their full histories. The refactor
branch was then rebased onto the scrubbed main (one redundant commit, the old
handoff scrub, dropped because its changes are now in main's history).

Backups kept locally as `backup/pre-scrub-2026-12-18` and
`backup/pre-scrub-2026-12-18-refactor` plus tag `pre-scrub-2026-12-18`.
origin/main still points at the pre-scrub tip, so the next push of main must be
a force-push (use `--force-with-lease`).

### Task 18: Merge refactor/normalization → main

After the scrub decision: fast-forward or merge commit after gates green on the
merged result. Resolve nothing silently — any conflict means re-run the phase
verification for that file.

### Task 19: Pre-push gate + push

Re-run `make preflight`, `make check`, `make proxy-test`, privacy scan (tree
must pass; history verdict per task 17). Then push main and the branch ref if
kept.

### Task 20: Repo/directory rename (phase 6)

After push: rename GitHub repo to a family-free slug, update remote, rename
local directory from `qwen36-local-llamacpp-turboquant`, fix any absolute paths
in ignored artifacts (`data/`, `.runtime/` symlinks), re-run status + one bounded
completion to prove the checkout still serves. **Needs explicit approval.**

### Task 21: Remove compat symlinks after one release cycle

`logs/qwen38*.log` symlinks and rotate-logs' historical names: drop when no
tooling references them (grep first); keep CHANGELOG/handoff mentions as history.
Deferred until after merge + rename settle.

### Task 22: Voice + handoff close-out

Handoff doc already has normalization status section. After merge: update runtime
table to post-merge truth, note branch merge, confirm cheat-sheet paths still
valid.

## Passoff instructions

### Starting a fresh conversation on this repo

1. Read `NORMALIZATION-TASKLIST.md` for the full backlog with evidence markers.
2. Read `docs/next-steps-handoff.md` for the live runtime state snapshot and
   working conventions.
3. Check current branch: `git branch --show-current` should be
   `refactor/normalization` (or `main` if merged).
4. Verify gates: `make check && make proxy-test && ./scripts/preflight.sh`.
5. The active profile is whatever `scripts/active-profile.sh` reports; the live
   server alias is at `GET http://127.0.0.1:10501/v1/models`.

### Key files for understanding the normalization

| File | Purpose |
| --- | --- |
| `NORMALIZATION-PLAN.md` | Original phased plan (phases 0–6) |
| `NORMALIZATION-TASKLIST.md` | Actionable backlog with completion evidence |
| `tests/family-literal-allowlist.txt` | Explicit allowlist of approved family literals in code paths |
| `tests/test_no_family_literals.py` | Guard test preventing literal creep-back |
| `tests/test_profile_dryruns.py` | Per-profile dry-run harness locking phase-3 acceptance |
| `scripts/active-profile.sh` | Single mechanism for resolving the active profile |
| `scripts/render-client-configs.sh` | Re-renders client config pins from active profile |
| `configs/defaults.env` | Family-neutral defaults layer |
| `configs/runtime.env` | Built-in profile layer (only fills what defaults leave unset) |

### Working conventions (from AGENTS.md / handoff doc)

- Read `docs/agent-harness.md`, `docs/experimental-models.md`,
  `docs/service.md` before changing or switching runtimes.
- Preserve existing uncommitted work, models, captured sources and services.
- All validation runs locally; no hosted CI workflow is present or planned.
- Runtime changes must add or update a behavioral dry-run test.
- Performance claims must include the exact model artifact, engine SHA, context,
  K/V types, and sampling parameters.

### If the merge hasn't happened yet

The branch is ready to merge once task 17 (history scrub decision) is made. All
gates are green except the privacy scan's historical check, which is a pre-existing
condition on main, not introduced by this work. The current tree passes cleanly.

### If the rename hasn't happened yet

The local directory is still `qwen36-local-llamacpp-turboquant`. After explicit
approval: rename GitHub repo, update remote, rename local directory, fix absolute
paths in ignored artifacts, re-run status + one bounded completion.

### Voice summaries

Optional sibling checkout: the `local-voice-studio` directory next to this one.
`./voice say "..." --live`. Not required for any task above.