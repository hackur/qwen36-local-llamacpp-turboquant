# Normalization task list — remaining refactor work

Companion to NORMALIZATION-PLAN.md (phases 0–5 complete on
`refactor/normalization`). This is the actionable backlog, ordered so each
step is independently verifiable and nothing depends on an unapproved action.
Check items off as they land; commit per step or per tight group with
descriptive messages.

## A. Finish the literal sweep (code paths still naming a family)

- [x] **1. Default-profile resolution in restart/start-all.**
  `scripts/restart-turboquant.sh` and `scripts/start-all.sh` default
  `PROFILE=qwen38` and reject anything else ("restart supports the launchd-
  managed qwen38 profile"). Make both default to the *active* profile via
  `scripts/active-profile.sh`, and let restart accept any profile whose env
  file exists (the launchd job already carries whichever profile was last
  switched). Keep the `27b` alias working. Verify: dry-run + one live
  restart cycle on the current profile.

- [x] **2. models.py built-in profile list.**
  `scripts/models.py` hardcodes `PROFILES = ('qwen38', 'lfm3-1.7b', ...)` and
  branches on `profile == 'qwen38'`. Derive the built-in/foreground set from
  configs (session config `primary_profile` + experimental-models registry) so
  adding a profile never requires editing code. Verify: `models.py profiles`,
  dry-run load for two profiles.

- [x] **3. test_healthcheck model pin.**
  `tests/test_healthcheck.py` sends `model="qwen3.8-local"`; make the fake or
  the assertion alias-neutral (the health checker should not care about the
  alias at all — confirm and fix whichever side is wrong).

- [x] **4. Preflight/list-models/stop-all audit.** DONE: grep-audited
  preflight.sh, list-models.sh, stop-all.sh, laya.sh, proxy.sh, healthcheck.sh,
  healthcheck.py, _wait.sh — zero family literals remain; nothing to fix.

- [x] **5. Proxy tests fixtures audit.** DONE: no test asserts a family alias;
  remaining "qwen" hits are temp-dir prefixes and one fixture query string
  (data, not defaults). Summarizer tests use neutral stub models, so the
  5728e4e fallback change breaks nothing (154/154 green).

## B. Docs sweep (live docs still framing qwen38 as THE runtime)

- [x] **6. Triage docs by class.** DONE. Classification:
  - *Frozen record* (leave alone): script-audit-2026-10-26.md,
    single-engine-consolidation.md, engine-normalization.md,
    functional-verification.md, references.md, upstream-tracking.md.
  - *Per-model guide* (keep literals): qwen4-local.md, nanbeige4-3b-local.md,
    experimental-models.md, install-models.md (title says Qwen3.8 but content
    is about the built-in profile's artifacts — keep).
  - *Live doc* (fix framing): usage.md, api.md, multimodal.md, demo-chat.md,
    proxy.md, hooks-middleware.md, model-selection.md, service.md,
    system-info.md, troubleshooting.md, architecture.md, compaction-strategy.md,
    benchmarking-discipline.md, model-arrangements.md, laya.md, offline-mode.md,
    speculative-decoding.md, watermark-tuning.md, agent-harness.md,
    mcp-integration.md, offline-validation.md.
  - *Root docs*: README.md (fix), CONTRIBUTING.md (clean), SECURITY.md (1 hit,
    check context).

- [ ] **7. Fix live-doc framing.** docs/usage.md, api.md, multimodal.md,
  demo-chat.md, proxy.md, hooks-middleware.md, model-selection.md, service.md,
  system-info.md, troubleshooting.md: replace "the Qwen3.8 runtime/server"
  phrasing with profile-neutral language plus a pointer to
  `scripts/active-profile.sh` / status output for what actually runs.

- [ ] **8. README final pass.** Remaining 4 qwen hits in README: keep the
  built-in-default mention, neutralize anything implying qwen38 is permanently
  primary; ensure the profile table link and switch instructions read
  family-first.

- [ ] **9. Handoff doc refresh.** docs/next-steps-handoff.md still describes
  pre-normalization state in places (runtime table labels, defect list). Add a
  short "normalization branch" section or regenerate the affected sections so
  the next fresh conversation starts from truth.

- [ ] **10. CONTRIBUTING/SECURITY/api audit.** Grep and fix any workflow
  instructions that assume one family (e.g. "run make bench then compare to
  qwen38 numbers"); point at the smoke suite instead where appropriate.

## C. Guard rails so literals cannot creep back

- [x] **11. Extend the no-family-literals guard test.** DONE:
  tests/test_no_family_literals.py scans scripts/, Makefile, proxy/src, tests/
  against tests/family-literal-allowlist.txt (explicit path:line entries with
  reasons). Stale-entry detection ensures the allowlist cannot rot. Wired into
  make check via unittest discovery.

- [x] **12. render-client-configs --check in preflight.** DONE: preflight.sh
  runs render-client-configs.sh --check and fails with the remediation command.

- [x] **13. active-profile mirror freshness check.** DONE: status.sh warns when
  data/active-profile disagrees with the loaded launchd job's MODEL_PROFILE.

## D. Verification hardening

- [x] **14. Dry-run diff harness as a test.** DONE:
  tests/test_profile_dryruns.py runs every profile (built-in + all env files)
  through a clean-env dry-run with fake server/artifacts, asserts alias/ctx/KV/
  MTP/vision flags match the resolved knob values through the full layering
  chain (profile → runtime.env → defaults.env → _common.sh fallbacks).

- [x] **15. Switch-route end-to-end test.** DONE:
  tests/test_switch_route_e2e.py (skipped by default; RUN_SLOW_TESTS=1 to run)
  switches to crow-9b, verifies health/alias/mirror/status/render-check,
  switches back, restores all state.

- [x] **16. Proxy soak smoke through the normalized path.** DONE: one
  tools-bearing request through :11500 confirmed telemetry records model=
  qwen4-35b-a3b-unbound-q4km-local (active alias) and tool_filter selected=
  [read_file, write_file], dropped=[] (real harness tool names).

## E. Merge and push window (needs your decisions)

- [x] **17. History scrub — DONE 2026-12-18.** Rewrote eleven pre-existing
  commits via `git filter-branch --index-filter`: replaced home-directory LM
  Studio paths with `$HOME`, generalized handoff-doc absolute checkout paths,
  removed a stray Windows-path MoE report (unreferenced, tripped the scan's
  "Local copy:" pattern), and cleaned dirty NORMALIZATION-SUMMARY.md blobs from
  intermediate rebase commits. Both main and refactor/normalization verified
  clean across full histories. Privacy scan passes tree + history + identities
  + artifacts + gitleaks. Backup branches/tag deleted after verification.
  origin/main still at pre-scrub tip; force-push required.

- [ ] **18. Merge refactor/normalization → main.** All gates green including
  full privacy scan. Ready to merge and force-push.

- [ ] **19. Pre-push gate + push.** All gates green including privacy scan.
  Force-push main with lease, push refactor branch.

- [ ] **20. Repo/directory rename (phase 6).** After push: rename GitHub repo to
  a family-free slug, update remote, rename local directory, fix any absolute
  paths in ignored artifacts (data/, .runtime/ symlinks), re-run status + one
  bounded completion to prove the checkout still serves.

## F. Post-refactor cleanup

- [ ] **21. Remove compat symlinks after one release cycle.** logs/qwen38*.log
  symlinks and rotate-logs' historical names: drop when no tooling references
  them (grep first); keep CHANGELOG/handoff mentions as history.

- [ ] **22. Voice + handoff close-out.** Update the handoff doc's runtime table
  and cheat-sheet to post-normalization truth (new label, new log names,
  defaults split, renderer step in the switch workflow), and note the branch
  merge so the next session starts clean.