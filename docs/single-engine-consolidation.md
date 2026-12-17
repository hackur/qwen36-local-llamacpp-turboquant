# Single-engine consolidation plan: all profiles on upstream llama.cpp v0.9.0

Status: plan only, written 2026-11-07. Nothing in this document has been
built, downloaded or changed yet. Existing engine pins, binaries and
services stay as they are until the decision gate at the end is passed.

**Scope note (2026-12-16):** four profiles were added after this plan was
written and are outside its five-profile scope: `inkling2-mini-q3` (isolated
upstream v1.1.0 build), `qwen4-35b-a3b-q4km` and
`qwen4-35b-a3b-unbound-q4km` (isolated upstream v1.1.1 builds) and
`nanbeige4-3b-q8` (pinned mainline vendor build). They already run on newer
upstream engines than the v0.9.0 candidate, so a future consolidation should
evaluate them against whatever engine wins the gate rather than repointing
them blindly; see [upstream tracking](upstream-tracking.md) for the isolated
`.runtime/` builds.

## Goal

Run every model profile in this repo from one engine binary: the newest
upstream ggml-org llama.cpp, versioned release v0.9.0 (2026-11-04).
Nightly builds were already at b12183 on 2026-11-07; pin the versioned
release for the candidate, not a nightly.

Profiles in scope: `qwen38`, `lfm3-1.7b`, `crow-9b`, `mimo-9b`,
`journalist-9b`. Out of scope: the Laya classifier (a Python/Transformers
service, not llama.cpp) and the compaction proxy. OpenClaw's separate
bundled llama-cpp provider (:54088, b10809, embeddinggemma preset only)
is a follow-up in `~/.openclaw/openclaw.json`, not part of this repo.

## Current state: three engines for five profiles

| Profile | Engine today | Pin |
| --- | --- | --- |
| qwen38 | TheTom TurboQuant fork, `vendor/llama-cpp-turboquant` | cfd7bde3f4f740d08d68a2dfcf4200b24af988fd |
| crow-9b, mimo-9b, journalist-9b | Mainline llama.cpp, `vendor/llama.cpp-mainline` | 95b8e33e16bb9a60de780a70930ebf729db6a90a |
| lfm3-1.7b | Official release binary, `vendor/llama.cpp-lfm3/bin` | b11960 / v0.8.0, 8642541b255bfb5dc39cd351a178be09013a55d6 |

Pins are recorded in `configs/upstream.env` and
`configs/experimental-models.lock.json`. Profile definitions and argv
live in `configs/model-sessions.json`.

## What the research established (checked 2026-11-07)

- LFM3 is registered upstream since b11960 / v0.8.0, so any v0.9.0 build
  runs it. See `docs/experimental-models.md` for the local verification
  already done on the v0.8.0 binary.
- The TurboQuant fork does not solve this by upgrading. Its branch tip
  is still 643956891dfdf51aecdbd05ca508dd21e21e8195, the same commit the
  2026-11-04 audit in `docs/engine-normalization.md` read when it found
  LFM3 absent from the fork's `src/llama-arch.cpp`.
- TurboQuant KV is not upstream and is not planned upstream. The feature
  request was closed as not planned on 2026-08-20 and the CPU TurboQuant
  PR closed unmerged on 2026-06-02. Upstream merged only the Hadamard
  rotation work (PR #21038, with fast WHT kernels in #22631 and later);
  rotation plus a stock q4_0 cache reproduces the rotation stage of
  turbo4. The PolarQuant codebook, norm extraction and the turbo2/3/4
  cache types themselves remain fork-only. A stock build rejects
  `--cache-type-v turbo3`.
- Adaptive chained MTP is not upstream either. `--spec-type
  draft-mtp-adaptive`, `--spec-draft-n-min-adaptive` and `--spec-chain`
  in the fork are backports of two still-open upstream PRs, #27210
  (adaptive depth) and #27173 (chained drafting), merged into the fork
  as its PR #306. Upstream v0.9.0 offers fixed-depth `draft-mtp` with
  `--spec-draft-n-max` only.
- Qwen3.8 itself is not the blocker. `scripts/start-baseline.sh` already
  runs the same weights and BF16 projector on mainline with vision,
  `--agent`, `--reasoning-preserve`, `--metrics`, `--jinja` and
  `--reasoning auto` passing the shared `append_runtime_features` help
  checks. Only the TurboQuant KV flags and the MTP block are removed
  there (mode `baseline`, f16 KV, 32K context on :10500).

## Per-model assessment against one v0.9.0 binary

| Profile | Work required | Notes |
| --- | --- | --- |
| lfm3-1.7b | Repoint argv at the new binary | Standard flags, f16 KV. Keep thinking enabled; the disabled-thinking failures in `docs/experimental-models.md` still apply. |
| crow-9b, mimo-9b, journalist-9b | Repoint argv at the new binary | Already mainline profiles with standard flags and f16 KV. |
| qwen38 | Repoint, plus the flag remap below | The only profile that loses features: turbo3 V cache and adaptive chained MTP. |

## Route 1: pure upstream candidate (recommended first)

No C++ work. The candidate runs beside the current engines and never
replaces a running service during evaluation.

### Step 1: obtain the candidate binary

- Download the official v0.9.0 macOS arm64 release, or build tag v0.9.0
  from source with the same CMake flags as `scripts/build-llama.sh`
  (GGML_METAL=ON, GGML_NATIVE=ON, Release, LLAMA_BUILD_SERVER=ON).
- Install it at `vendor/llama.cpp-v0.9.0/` with its license and a
  provenance note (release tag, commit, archive SHA-256), following the
  pattern already used for `vendor/llama.cpp-lfm3`.
- Record the exact build in a new lock entry before testing. Do not
  edit `configs/upstream.env` yet; those pins describe the working
  engines until promotion.

### Step 2: candidate profiles

- Copy `configs/model-sessions.json` to
  `data/single-engine-v090.json` (ignored, local) and edit only the
  copy: point the `lfm3-1.7b`, `crow-9b`, `mimo-9b` and `journalist-9b`
  artifacts/argv at `vendor/llama.cpp-v0.9.0`. Run them through
  `scripts/models.py --session-config data/single-engine-v090.json`.
- Leave the shipped `configs/model-sessions.json` untouched until
  promotion.
- Use test ports outside the live set (10520 and up). The manager's
  port and memory guards still apply.

### Step 3: Qwen flag remap (candidate only)

The Qwen candidate does not use `scripts/start-turboquant.sh`, whose
help check requires `turbo3`. Run the candidate binary directly (or a
candidate launcher script kept clearly separate) with:

| Current primary flag | Candidate replacement |
| --- | --- |
| `--cache-type-k q8_0` | Keep |
| `--cache-type-v turbo3` | `--cache-type-v q4_0` first; run a second pass with `q8_0` for comparison |
| `--spec-type draft-mtp-adaptive` | `--spec-type draft-mtp` |
| `--spec-draft-n-min-adaptive 3` | Remove (no upstream equivalent) |
| `--spec-draft-n-max 8` | Start at 3; sweep 1, 2, 3, 4 while recording acceptance |
| `--spec-chain 8` | Remove |
| `--spec-draft-p-min 0.0` | Keep if the candidate `--help` lists it |
| `TURBO_LAYER_ADAPTIVE=1` env | Remove |
| Help check for `turbo3` | Replace with checks for `draft-mtp`, `--agent`, `--reasoning-preserve`, `--metrics`, `--mmproj` |

Keep unchanged: `--flash-attn on`, `--jinja`, `--reasoning auto`,
`--reasoning-preserve`, `--metrics`, `--agent`, `--mmproj` with
`--image-min-tokens 1024`, the Qwen sampling defaults from
`configs/runtime.env`, `--gpu-layers all`, single parallel slot.

Memory expectation, to be verified not assumed: the current full
runtime is roughly 35 GiB RSS at 262,144 context, of which about 30 GiB
is the Q8_0 weights plus projector. Rotated q4_0 V should land near the
current q8_0/turbo3 mix; q8_0 V raises the KV share. Full-context
candidate tests need a coordinated window with the primary stopped,
because both cannot hold full context at once on a 64 GiB machine.
Short-context smoke tests (4096 to 32768) can run while the primary
stays up, subject to the manager's memory guard.

### Step 4: validation matrix

Run serially, one model loaded at a time, logs under
`logs/single-engine-v090/`:

- Every profile: `--help` flag preflight, load, `/health`,
  `/v1/models` shows the expected API id, one bounded chat probe,
  clean unload, no leftover process.
- lfm3-1.7b: the arithmetic probe from
  `logs/lfm3-workstream/lfm3-1.7b-result.json` must return 4 with
  default thinking.
- 9B profiles: repeat the bounded completion checks recorded in
  `docs/experimental-models.md`.
- qwen38 candidate, in order: text chat; vision smoke (equivalent of
  `make vision` against the candidate port); one agent-tools check;
  decode benchmark at each `--spec-draft-n-max` in the sweep, recorded
  next to a same-day run of the current primary configuration; the
  50K needle probe (`scripts/needle.py` equivalent); RSS measurement
  at 262,144 context for both V-cache variants; the ten-case mini
  evaluation (`scripts/mini-eval.py` equivalent).
- Group check after individual passes: candidate LFM3 (collector) and
  candidate Crow (reviewer) loaded together, mirroring the
  `collector-reviewer` group check of 2026-11-04.

### Step 5: promotion (only after the decision gate)

- Update `configs/model-sessions.json` so every profile names the
  v0.9.0 binary, and `configs/upstream.env` to record the new pin.
- Move the Qwen primary launcher to the remapped flags, or retire it
  in favour of the candidate launcher, in the same change.
- Keep the three old vendor builds on disk for at least one full
  validation cycle after promotion. Rollback is repointing the
  profiles and launcher at the previous pins and restarting through
  the normal service controls; no model files change at any point.

## Route 2: port the fork onto v0.9.0 (only if Route 1 fails its gate)

This keeps turbo3 and adaptive chained MTP. The 2026-11-04 probe in
`docs/engine-normalization.md` is the starting record: 7 unmerged
files, GGML type-ID collisions (upstream FP8 at 43 and file type 29
against the fork's TURBO2_0 and ConvRot Q8), TurboQuant Metal kernels
needing a port into upstream's split `ggml-metal/kernels/*.metal`
structure, and a source transfer of roughly 22 MB for a pruned
CPU/Metal selection (36 MB broad) that was the blocker under the data
constraint then in force.

Scoped variant, if this route is taken: port runtime KV types only.
Exclude the TQ3_1S/TQ4_1S weight formats and ConvRot, which no local
GGUF uses (the Qwen weights are plain Q8_0), preserve upstream
serialized type IDs, and design the turbo KV IDs as runtime-only.
Re-apply the adaptive/chain backports (fork PR #306) on top. Build
the quantization and backend test binaries that the current fork
build lacks (`test-quantize-fns`, `test-backend-ops`) and treat their
Metal write/read cases as a hard gate, then run the same validation
matrix as Route 1 before any pin changes.

## Risks and open questions

- KV quality at 262K with rotated q4_0 V versus turbo3 V is unproven
  locally. The needle probe and mini-eval are the evidence; do not
  promote on load success alone.
- Fixed-depth MTP throughput on Metal versus the fork's adaptive
  chain is unmeasured. The sweep in Step 4 produces the numbers; the
  RTX 5090 figures in fork PR #306 are not transferable to this Mac.
- `--agent` and `--reasoning-preserve` passed help checks on the
  August mainline pin. Re-verify against the v0.9.0 `--help` output
  before the first candidate load; upstream flag names move.
- OpenClaw caps `qwen3.8-local` at a 98,304 context window in
  `openclaw.json` even though the server loads 262,144. If the
  candidate only validates at reduced context, that cap bounds the
  practical impact, but the plan's target remains full context.
- The TurboQuant branch is still moving and upstream-tracking notes
  flag a VRAM regression report (issue #308) on newer fork builds.
  That matters only for Route 2 baseline selection.

## Decision gate

Route 1 is ready to build on the operator's go-ahead. Promotion out
of candidate status requires: all five profiles passing the matrix
above, Qwen needle and mini-eval passing at full context on at least
one V-cache variant, recorded decode numbers for fixed MTP, and an
explicit operator decision accepting the loss of turbo3 and adaptive
chained MTP (Route 1) or commissioning the port (Route 2).

## Sources

- Upstream release and architecture state: v0.9.0 release notes,
  summarised at https://unifiedmem.dev/models/
- TurboQuant status, upstream closure and rotation merge:
  https://github.com/thetom/turboquant_plus/blob/HEAD/README.md and
  https://vucense.com/dev-corner/turboquant-llama-cpp-install-benchmark-2026/
- Adaptive MTP upstream PR: https://github.com/ggml-org/llama.cpp/pull/27210
- Chained drafting upstream PR: https://github.com/ggml-org/llama.cpp/pull/27173
- Fork backport of both: https://github.com/TheTom/llama-cpp-turboquant/pull/306
- Fork tip and branch state: https://github.com/TheTom/llama-cpp-turboquant
- Local evidence: `docs/engine-normalization.md`,
  `docs/experimental-models.md`, `docs/functional-verification.md`,
  `scripts/start-baseline.sh`, `scripts/_common.sh`
