# Upstream tracking

Exact accepted revisions live in `configs/upstream.env`. Branch tips are not
runtime dependencies until this machine builds and validates them.

## Acceptance policy

1. Review changes since the current pin from the primary GitHub repositories.
2. Pay particular attention to Qwen3.8, MTP, Metal, projector, server tools,
   MCP, reasoning, and memory changes.
3. Run `make upgrade` to fetch branch tips and rebuild both engines.
4. Run `make preflight`, `make check`, `make proxy-test`, then live text,
   vision, tools, metrics, and context validation.
5. Record exact SHAs and results before changing `configs/upstream.env`.

The active TurboQuant branch is moving again, but current does not automatically
mean safer. Issue #308 reports increased Qwen3.8 VRAM use on newer builds. Pins
therefore move only when the full 262K Metal profile still fits and behaves.

Mainline exists as a same-artifact control. TurboQuant is the production engine
because the project depends on turbo3 V cache and the fork's adaptive/chained
MTP implementation.

## Isolated per-model engines (not upstream.env pins)

Profiles that need an architecture neither pinned engine carries run their own
build under ignored `.runtime/`, selected by `SERVER_BIN` in the profile env
file rather than by `configs/upstream.env`:

- **Inkling 2 Mini** — upstream llama.cpp v1.1.0 source build at
  `.runtime/llama.cpp-inkling` (commit `171527522610996f5f0acf12334e185156ca8f44`,
  Release, GGML_METAL=ON); provenance in `data/inkling2/artifacts.lock.json`.
- **Qwen4-35B-A3B (stock and Unbound)** — upstream llama.cpp v1.1.1 source
  build at `.runtime/llama.cpp-qwen4-v1.1.1` (commit
  `1579b02545274244eb159d204218d8dfab37baf0`, Release, GGML_METAL=ON);
  first stable release with `qwen4exp` support. See
  [qwen4-local.md](qwen4-local.md).
- **Nanbeige4.3-3B** — no new build: the pinned mainline checkout already
  carries the nanbeige architecture; see
  [nanbeige4-3b-local.md](nanbeige4-3b-local.md).

These builds are compiled separately and left untouched by `make upgrade`;
the acceptance policy above applies when their versions are deliberately
moved.
