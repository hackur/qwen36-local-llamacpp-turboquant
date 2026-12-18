# Next steps handoff — 2026-12-18

Snapshot for starting a fresh conversation. Everything below was verified live
on this date unless marked otherwise.

## Normalization status (2026-12-18)

Phases 0–5 of the normalization plan (NORMALIZATION-PLAN.md) are complete and
merged into main. The branch `refactor/normalization` carried tasks 1–17:
active-profile resolver, launchd label rename to `com.local.model-harness`,
defaults split into family-neutral + profile layers, client-config tracking via
`scripts/render-client-configs.sh`, proxy same-model paths following the request
alias, docs sweep, guard tests (no-family-literals, per-profile dry-runs,
switch-route e2e), preflight/status drift detectors, and a full history scrub.

History scrub (task 17): eleven pre-existing commits rewritten via
git filter-branch to replace home-directory paths with $HOME, generalize
handoff-doc absolute checkout paths, remove a stray Windows-path MoE report,
and clean dirty summary blobs from intermediate rebase commits. Both main and
refactor/normalization verified clean across full histories. Privacy scan passes
tree + history + identities + artifacts + gitleaks. Backup branches/tag deleted
after verification.

Gates on merged main: unittest 96/96 (3 skip), proxy-test 154/154, preflight
passed, privacy scan fully clean. Force-pushed main with lease; pushed
refactor/normalization branch. Local matches remote on both refs.

Remaining: repo/directory rename (phase 6, task 20, needs explicit approval),
compat symlink removal after one release cycle (task 21), handoff close-out
task 22.

## Project location and identity

- Repo: the `qwen36-local-llamacpp-turboquant` checkout on this machine (branch `main`).
- Local model harness: llama.cpp engines, model profiles, compaction proxy,
  Laya classifier, agent/browser workflows. Source-of-truth docs live in
  `docs/`; start with `README.md`, then `AGENTS.md` for working conventions.
- Hardware: Apple M3 Max, 64 GiB unified memory, macOS 27.2.1 (build 26B131).
- Voice summaries (optional): the sibling `local-voice-studio` checkout —
  `./voice say "..." --live`.

## Current runtime state (verified 2026-12-17)

| Service | Port | State |
| --- | --- | --- |
| Model server (`:10501`) | 10501 | UP — launchd job `com.local.model-harness` (renamed from `com.local.qwen3-8.turboquant` on the normalization branch), profile `qwen4-35b-a3b-unbound-q4km` (Qwen4-35B-A3B-Unbound Q4_K_M, isolated `.runtime/llama.cpp-qwen4-v1.1.1` engine), alias `qwen4-35b-a3b-unbound-q4km-local`, 262,144 ctx |
| Compaction proxy | 11500 | UP — mode `shadow`, JEV gate on (local-only → Laya). Started manually this session; see caveat below |
| Laya classifier | 18000 | UP — typed-decisions checkpoint, CPU |
| Baseline | 10500 | down (expected) |

- The launchd job is profile-aware: the plist carries `MODEL_PROFILE`, so
  reboots/crash restarts return to the last switched profile. Check with
  `scripts/service.sh status`.
- Proxy caveat: `./scripts/proxy.sh start` (and `make proxy-start`) detach via
  a subshell that died with its parent in this session's sandboxed shell; the
  working invocation was running `node src/index.js` from `proxy/` as a
  persistent background process. If the proxy is down at pickup time, just
  restart it and confirm with `curl http://127.0.0.1:11500/proxy/info`.

## Git state

- Working tree clean; last commit `deaf7ef` (docs refresh).
- `main` is **9 commits ahead of origin/main**, unpushed:
  - `81a2dfe` feat(profiles): four new switch-model env files
    (inkling2-mini, nanbeige4-3b-q8, qwen4-35b-a3b-q4km,
    qwen4-35b-a3b-unbound-q4km)
  - `2e84ee4` feat(sessions): matching managed profiles in
    `configs/model-sessions.json` (:10504–:10507)
  - `54fab2b` feat(switch): profile-aware launchd service + stop-everything
    switch rewrite (`MODEL_PROFILE`, `SERVER_BIN`, `.runtime/` process scan)
  - `b79b16b` test: PyYAML-free proxy port parse; ignore `.runtime/`
  - `e34f226` docs: qwen4-local.md + nanbeige4-3b-local.md setup guides
  - `c077f98` chore: privacy scrub of tree files (home paths, sk- false positive)
  - `deaf7ef` docs: full documentation refresh across 32 files
  - plus pre-existing `ee1fe29`, `9e62124` (heretic profile commits)
- **Push decision pending:** `scripts/privacy-scan.sh` passes on the current
  tree but still flags home-directory path strings inside the already-pushed
  history commits `ee1fe29`/`9e62124`. Either push as-is or rewrite those two
  commits and force-push first. Do not force-push without explicit approval.
- Pre-push discipline (from CONTRIBUTING.md): `make preflight`, `make check`,
  `make proxy-test`, `git diff --check`, privacy scan.

## Proxy round-trip evidence (2026-12-17)

Two bounded requests through `:11500` using the live profile's alias:

1. Plain text: model returned exactly `PROXY_OK` in 3.5 s; telemetry record
   written to `~/.cache/qwen-compact/logs/2026-12-17.jsonl` (shadow mode,
   orig==rewritten tokens).
2. Tools-bearing request with a fake prior tool call: model emitted a proper
   `grep_search` tool_call with reasoning; classifier answered
   `jev_route=compact` (conf 0.07) and `tool_filter` choice `search`
   (conf 0.123, gate needs ≥0.6 → `passes:false`, recorded only).

Conclusion: proxy → upstream → model → telemetry path is fully functional in
shadow mode against a non-Qwen3.8 profile.

## What to do next, in priority order

### 1. Push (blocked on two decisions)

- Decide the history-scrub question above.
- Run the pre-push gate, then `git push origin main`.

### 2. First real managed loads of the new profiles

The launchd switch route has been exercised live for all four new models, but
the `scripts/models.py` managed-session routes are dry-run verified only:

```bash
cd "$REPO"   # the repository checkout root
python3 scripts/models.py load qwen4-35b-a3b-q4km --name qwen4 --dry-run
python3 scripts/models.py load qwen4-35b-a3b-q4km --name qwen4
# then /health, bounded text completion, image prompt on :10505; record
# text and vision results separately. Repeat for the unbound (:10506) and
# nanbeige (:10507) managed profiles.
```

Before each load: unload other sessions, recheck memory pressure (profiles
enforce their `memory_gib` + 4 GiB reserve). Afterwards decide on the optional
Qwen4 MTP sidecar (`--spec-type draft-mtp` with the Q4_0 sidecar) per
`docs/qwen4-local.md`. Update `TODO.md` and the readiness sections of
`docs/qwen4-local.md` / `docs/nanbeige4-3b-local.md` when done.

### 3. Proxy soak + tool_filter tuning (the live TODO item)

- Soak shadow mode against real traffic; telemetry lands in
  `~/.cache/qwen-compact/logs/<UTC-date>.jsonl`.
- ~~Retune `tool_filter.taxonomy`~~ DONE 2026-12-18: values now map to this
  harness's actual tool names (`read_file`, `grep_search`, `file_glob_search`
  / `write_file`, `edit_file` / `exec_shell_command` for both shell and
  browse). Guard test added in `proxy/tests/tool-filter.test.js`; live replay
  confirms correct labels on search/edit/shell/browse intents. Keep every
  label's value a concrete list — an `"all"` value collapsed all intents onto
  that label in replay (see docs/laya.md).
- Tune the confidence gate (default 0.6) once real distributions exist;
  live classifier confidences run ~0.04–0.24 on clear intents, so nothing
  passes the gate yet — this is now the blocking half of the item;
  `scripts/analyze-watermarks.py` + `make analyze-watermarks` for watermark
  work after a full week of traffic. Only then consider `enforce`, gated by
  `proxy/eval/replay.py` and `proxy/eval/needle.py`.
- See `docs/laya.md` (Tool-set routing) and `docs/compaction-strategy.md`.

### 4. Remaining backlog (TODO.md)

- Cool-chassis N=5 adaptive-MTP vs no-MTP benchmark using
  `benchmarks/suites/qwen38-features.yaml` (requires switching back to qwen38).
- Recheck TurboQuant VRAM-regression issue #308 before any engine upgrade.
- Rename repo/directory off the legacy `qwen36` slug (needs explicit approval).

### 5. Known small defects worth fixing opportunistically

- `tests/test_launchers.py` is not env-hermetic: exported shell vars
  (`MODEL_PROFILE`, `SERVER_BIN`, ...) leak into dry-runs and fail tests.
  ~~Fix by clearing/locking the environment inside `run_launcher`.~~ FIXED on
  the normalization branch (commit ef7be28): run_launcher clears a defined set
  of runtime keys before injecting test values.
- ~~`scripts/status.sh` / `info.sh` stale "Qwen3.8 full runtime" label~~
  FIXED on the normalization branch: both resolve the active profile through
  scripts/active-profile.sh.
- ~~Editor configs pinned to `qwen3.8-local`~~ FIXED on the normalization
  branch: `scripts/render-client-configs.sh` re-renders continue/opencode/root
  opencode pins and the proxy summarizer model from the active profile
  (`--check` mode for staleness); tests/test_client_configs.py guards it.
  Run the renderer after every profile switch.
- `scripts/proxy.sh start` detach fragility noted above (works in a normal
  terminal; died under this session's sandboxed shell).

## Key paths cheat-sheet

| What | Path |
| --- | --- |
| Profile env files (switch route) | `configs/models/*.env` |
| Managed sessions registry | `configs/model-sessions.json`, state in ignored `data/model-sessions/` |
| Runtime defaults | `configs/defaults.env` (family-neutral) + `configs/runtime.env` (qwen38 layer) |
| Engine pins | `configs/upstream.env`; isolated builds under `.runtime/` (gitignored) |
| launchd template / service | `configs/launchd-plist.template`, `scripts/service.sh` |
| Switch script | `scripts/switch-model.sh` (`make switch M=<profile>`) |
| Proxy | `proxy/` (config `proxy/config.yaml`, tests `proxy/tests/`, evals `proxy/eval/`) |
| Proxy telemetry | `~/.cache/qwen-compact/logs/*.jsonl`; rehydration store `~/.cache/qwen-compact/tool-results/` |
| Laya service | `scripts/laya.sh`, `scripts/laya-server.py`, logs `logs/laya.log` |
| Model server logs | `logs/model-server.log` (manual starts; compat symlink `logs/qwen38.log`), `logs/launchd.out` / `logs/launchd.err` (launchd job) |
| Docs index | `README.md` → `docs/`; per-model guides: `docs/qwen4-local.md`, `docs/nanbeige4-3b-local.md`, `docs/experimental-models.md` |
| Validation gates | `make check`, `make proxy-test`, `make preflight`, `scripts/privacy-scan.sh` |

## Working conventions (from AGENTS.md)

- Read `docs/agent-harness.md`, `docs/experimental-models.md`,
  `docs/service.md` before changing or switching runtimes.
- Preserve existing uncommitted work, models, captured sources and services;
  do not restart Qwen/poker/Laya services just to test changes.
- Keep per-model architecture, MTP, KV and projector capabilities explicit;
  never assume one profile's flags carry over to another.
- No hosted CI; all validation is local. Publish only reviewed changes and
  scan history for secrets before pushing.