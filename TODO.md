# Current work

- [ ] First real load of the Qwen4-35B-A3B profiles (stock and Unbound):
      unload other sessions, load one at a time, record text/vision results
      separately, then decide on the optional MTP sidecar (see
      docs/qwen4-local.md).
- [x] Retarget `tool_filter.taxonomy` to this harness's actual tool names
      (done 2026-12-18: search/edit/shell/browse now map to read_file,
      grep_search, file_glob_search / write_file, edit_file /
      exec_shell_command / exec_shell_command; guard test in
      proxy/tests/tool-filter.test.js). Live replay confirms correct labels.
- [ ] Soak `tool_filter` in shadow mode and tune the confidence gate against
      real distributions — live classifier confidences run 0.04–0.24 on clear
      intents, so the 0.6 default never passes yet; then decide on `enforce`
      (see docs/laya.md, Tool-set routing).
- [ ] Record a cool-chassis N=5 adaptive-MTP versus no-MTP benchmark using
      `benchmarks/suites/qwen38-features.yaml`.
- [ ] Recheck the open TurboQuant Qwen3.8 VRAM-regression report before future
      upgrades; do not replace a known-good Metal pin solely because HEAD moved.
- [ ] Rename the public GitHub repository and local directory from the legacy
      qwen36 slug after explicit approval; internal runtime names are clean.
- [x] Normalize the project off its hardcoded Qwen3.8/qwen36 identity into a
      general local AI tool stack — phases 0–5 complete and merged to main
      2026-12-18 (active-profile resolver, launchd label rename, defaults split,
      client-config tracking, docs/tests sweep, guard tests, history scrub).
      Remaining: repo/directory rename (task 20, needs approval), compat symlink
      removal after one release cycle (task 21), handoff close-out (task 22).

There is deliberately no CI-workflow task. All validation runs locally.
