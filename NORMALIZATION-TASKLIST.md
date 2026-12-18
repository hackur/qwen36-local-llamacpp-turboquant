# Normalization task list — remaining refactor work

Companion to NORMALIZATION-PLAN.md (phases 0–5 complete on
`refactor/normalization`). This is the actionable backlog, ordered so each
step is independently verifiable and nothing depends on an unapproved action.
Check items off as they land; commit per step or per tight group with
descriptive messages.

## A. Finish the literal sweep (code paths still naming a family)

- [ ] **1. Default-profile resolution in restart/start-all.**
  `scripts/restart-turboquant.sh` and `scripts/start-all.sh` default
  `PROFILE=qwen38` and reject anything else ("restart supports the launchd-
  managed qwen38 profile"). Make both default to the *active* profile via
  `scripts/active-profile.sh`, and let restart accept any profile whose env
  file exists (the launchd job already carries whichever profile was last
  switched). Keep the `27b` alias working. Verify: dry-run + one live
  restart cycle on the current profile.

- [ ] **2. models.py built-in profile list.**
  `scripts/models.py` hardcodes `PROFILES = ('qwen38', 'lfm3-1.7b', ...)` and
  branches on `profile == 'qwen38'`. Derive the built-in/foreground set from
  configs (session config `primary_profile` + experimental-models registry) so
  adding a profile never requires editing code. Verify: `models.py profiles`,
  dry-run load for two profiles.

- [ ] **3. test_healthcheck model pin.**
  `tests/test_healthcheck.py` sends `model="qwen3.8-local"`; make the fake or
  the assertion alias-neutral (the health checker should not care about the
  alias at all — confirm and fix whichever side is wrong).

- [ ] **4. Preflight/list-models/stop-all audit.**
  Grep-audit `scripts/preflight.sh`, `list-models.sh`, `stop-all.sh`,
  `laya.sh`, `proxy.sh`, `healthcheck.sh`, `_wait.sh` for family literals and
  stale labels; fix or record as approved exceptions.

- [ ] **5. Proxy tests fixtures audit.**
  Grep `proxy/tests/` for pinned aliases used as *data* (fine) vs asserted
  *defaults* (must follow the neutral fallbacks introduced in 5728e4e). Fix
  any test that would break when config.yaml's summarizer model changes.

## B. Docs sweep (live docs still framing qwen38 as THE runtime)

- [ ] **6. Triage docs by class.** Classify every docs/*.md hit from the
  inventory: *frozen record* (script-audit, single-engine-consolidation,
  engine-normalization history sections — leave), *live doc* (fix framing),
  *per-model guide* (qwen4-local, nanbeige4-3b-local — keep literals).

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

- [ ] **11. Extend the no-family-literals guard test.** Add a repo-wide test
  (tests/test_no_family_literals.py) that greps scripts/, Makefile, proxy/src,
  tests/ for `qwen3[68]|qwen3\.8` outside an explicit allowlist file
  (configs/models/*.env, configs/runtime.env, the smoke-suite exception list,
  this tasklist). Wire it into make check via static-check or unittest
  discovery automatically.

- [ ] **12. render-client-configs --check in preflight.** Make
  `scripts/preflight.sh` (or make preflight) run
  `render-client-configs.sh --check` and fail with the remediation command, so
  stale client pins are caught before any publish window.

- [ ] **13. active-profile mirror freshness check.** status.sh should warn when
  data/active-profile disagrees with the launchd job's MODEL_PROFILE (drift
  detector for the phase-1 mirror).

## D. Verification hardening

- [ ] **14. Dry-run diff harness as a test.** Promote the manual "all eight
  profiles bit-identical" procedure into tests/test_profile_dryruns.py: clean
  env, fake server help, capture dry-run per profile, assert expected alias/
  KV/MTP flags per profile from its env file (no tmpdir noise). This locks the
  phase-3 acceptance permanently.

- [ ] **15. Switch-route end-to-end test.** Add a bounded integration test
  (marked slow/skip-by-default) that runs `switch-model.sh` to a cheap profile
  (nanbeige4-3b or crow), verifies health + alias + status output, then switch
  back — proving the whole normalized chain (plist label, mirror, client
  render hint) works live.

- [ ] **16. Proxy soak smoke through the normalized path.** One bounded
  tools-bearing request through :11500 asserting telemetry records the active
  alias and tool_filter selected/dropped sets name real harness tools.

## E. Merge and push window (needs your decisions)

- [ ] **17. Decide history scrub.** Push branch as-is vs rewrite ee1fe29/
  9e62124 (home-path strings in already-pushed history) + force-push. Record
  the decision in the handoff doc either way.

- [ ] **18. Merge refactor/normalization → main.** Fast-forward or merge commit
  after gates green on the merged result; resolve nothing silently — any conflict
  means re-run the phase verification for that file.

- [ ] **19. Pre-push gate + push.** make preflight, make check, make proxy-test,
  privacy scan (tree must pass; history verdict per step 17), then push main and
  the branch ref if kept.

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