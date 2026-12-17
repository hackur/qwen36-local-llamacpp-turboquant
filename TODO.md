# Current work

- [ ] First real load of the Qwen4-35B-A3B profiles (stock and Unbound):
      unload other sessions, load one at a time, record text/vision results
      separately, then decide on the optional MTP sidecar (see
      docs/qwen4-local.md).
- [ ] Soak `tool_filter` in shadow mode; tune `tool_filter.taxonomy` to this
      harness's actual tool names and the confidence gate, then decide on
      `enforce` (see docs/laya.md, Tool-set routing).
- [ ] Record a cool-chassis N=5 adaptive-MTP versus no-MTP benchmark using
      `benchmarks/suites/qwen38-features.yaml`.
- [ ] Recheck the open TurboQuant Qwen3.8 VRAM-regression report before future
      upgrades; do not replace a known-good Metal pin solely because HEAD moved.
- [ ] Rename the public GitHub repository and local directory from the legacy
      qwen36 slug after explicit approval; internal runtime names are clean.

There is deliberately no CI-workflow task. All validation runs locally.
