# Independent local model profiles

Run commands from the repository root:

```bash
python3 scripts/experimental-models.py list
python3 scripts/experimental-models.py start crow-9b --dry-run
python3 scripts/experimental-models.py start crow-9b
```

Other foreground-launcher profiles: `mimo-9b`, `journalist-9b`,
`lfm3-1.7b`. Inkling 2 Mini, Qwen4 and Nanbeige are not foreground
experiments — they run through the managed session registry or the launchd
switch route (sections below and their setup guides).
Open http://127.0.0.1:10502/ for chat; the API base is
`http://127.0.0.1:10502/v1`. Ctrl+C stops the foreground experiment.
The launcher refuses occupied ports and never stops other services.
Use `--port 10503` for a deliberate parallel comparison, `--ctx 8192` for
longer context (maximum 32768), or `--engine /path/to/llama-server` for
an explicit compatible runtime.

LFM3 Q8_0 is downloaded and SHA-256 verified. Start it with:

```bash
python3 scripts/experimental-models.py start lfm3-1.7b
```

Its separate runtime and embedded chat template passed a bounded local
completion check. The launcher performs no downloads.

## Research and selected artifacts

Checked 2026-11-03 using [Liquid's model card](https://huggingface.co/LiquidAI/LFM3-1.7B),
[official GGUFs](https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF),
[deployment guide](https://docs.liquid.ai/deployment/on-device/llama-cpp),
and [llama.cpp v0.8.0 release](https://github.com/ggml-org/llama.cpp/releases/tag/v0.8.0).
LFM3 requires b11960 / v0.8.0 or newer; existing August engines predate
LFM3. A checksum-verified official Apple Silicon b11960 runtime is installed
separately in `vendor/llama.cpp-lfm3/bin` with its MIT license and provenance.
The existing engines and primary-service settings are preserved.

The inspected Mac is an M3 Max with 64 GiB unified memory. Selected LFM3
Q8_0 is 1,846,238,496 bytes, a small quality baseline for this machine.
Liquid recommends Q4_K_M for a size/quality balance; Q8_0 is the only
LFM checkpoint selected for download. NVFP4 targets NVIDIA Blackwell.

Crow, MiMo Ablitrated and abliterated Journalist 9B GGUFs are reused directly
from their existing locations under `~/.lmstudio/models`; no Qwen models or
projectors are copied or downloaded. These profiles use the existing
mainline engine. This experiment is text-only and uses embedded Jinja
chat templates with ordinary f16 KV cache, Metal offload, two CPU threads,
low process priority, one slot and 4096-token context. It enables no agent
or MCP tools, projectors, speculative decoding or YaRN overrides.
Inherited `LLAMA_ARG_*` settings are removed from the child environment.

LFM3 sampling follows Liquid's general guidance: temperature 0.1,
top-k 50, repetition penalty 1.1; top-p 1.0 and min-p 0 disable extra filters.
Liquid describes the 1.73B model as suited for extraction, local assistants,
tool use and specialization, and cautions about complex reasoning and
agentic coding. Short completion tests do not establish those capabilities
or assess publisher claims about Qwen derivative behavior.

## Verified LFM3 artifact

Pinned URLs, sizes and hashes are recorded in
`configs/experimental-models.lock.json`. The local model is
`models/experimental/LFM3-1.7B-Q8_0.gguf`, 1,846,238,496 bytes, SHA-256
`8f6b24182258205e9e01e21f1f24a1f208c1e8115578825d202ce39976af20b6`.
The existing partial download was resumed with the user's approval and
verified before being renamed; no second checkpoint was downloaded.

For recovery, check for a complete verified file and any active transfer
first. If a partial file exists, resume the pinned URL using curl
`--continue-at -` and verify the expected size and SHA-256 before enabling it.

The complete LFM Open License v1.0 is copied beside the model as
`LICENSE-LFM3.txt`. Local experimentation is covered; commercial use is
subject to the license's $10 million annual-revenue condition. Redistribution
requires the license and relevant notices; consult the full terms.
Crow's publisher lists Apache-2.0; MiMo's lists MIT. Journalist's upstream
page was unavailable during this review; preserve its local metadata.

## Checks

```bash
python3 -m unittest discover -s tests -p test_experimental_models.py
```

Local results live in `logs/lfm3-workstream/`. The initial profile verification passed 59 unit tests. The current full suite
still passes 75 (re-run clean on 2026-12-16); see [functional verification](functional-verification.md) for the
individual browser checks and current service state.
Each of the four profiles passed a bounded local arithmetic completion
check; all test servers exited cleanly. These are functional checks, not
performance benchmarks. No experiment is registered with launchd.

## Reasoning mode caveat

Keep LFM3's default thinking enabled for initial experiments. The bounded
default-mode arithmetic check returned `4`. With `enable_thinking: false`,
the same arithmetic probe returned `2`, and a capital-city probe emitted
`Paris</think>Paris`. These failures are preserved in the local check logs.
[LiquidAI's author describes disabling thinking as unreliable](https://huggingface.co/LiquidAI/LFM3-1.7B/discussions/20).
The launcher retains the native template and default reasoning behavior.
Functional integration is verified; this is not a broad quality evaluation.

## Inkling 2 Mini

The local `inkling2-mini-q3` profile is installed from Thinking Machines'
Apache-2.0 Inkling 2 Mini checkpoint and Unsloth's GGUF conversion. The model
is a 26.4B-parameter multimodal MoE with 3.4B routed active parameters and
about 5.4B effective active parameters per token after its looped layers.
The model card says Apple Silicon with at least 32 GB can run the original
approximately 20 GB mixed NVFP4/MXFP8 checkpoint. The Mac has 64 GiB unified
memory.

The pinned profile uses the 13.63 GB `UD-Q3_K_XL` GGUF plus its 639 MB F16
vision projector. It runs an isolated Metal build of upstream llama.cpp
v1.1.0 at `.runtime/llama.cpp-inkling`, preserving the older engine builds.
It serves at `http://127.0.0.1:10504` with one slot, 8192-token context,
Q8_0 K/V cache and all layers offered to Metal. This is a separate managed
session and does not replace the Qwen service. A 504 MB mainline-format DSpark
drafter is also downloaded and hash-verified, but speculative decoding is
disabled in the current profile.

Artifact URLs, Hub revision, exact sizes and SHA-256 hashes are in the ignored
`data/inkling2/artifacts.lock.json`; the GGUFs and runtime are local ignored
artifacts and are not published. The profile is `inkling2-mini-q3` in
`configs/model-sessions.json`, and the launchd primary route can run the same
weights through `./scripts/switch-model.sh inkling2-mini`
(`configs/models/inkling2-mini.env`). Operate the managed session with:

```bash
python3 scripts/models.py status
python3 scripts/models.py unload inkling-mini
python3 scripts/models.py load inkling2-mini-q3 --name inkling-mini
```

On 2026-11-28 the loaded model passed `/health`, returned `READY` for a text
prompt, and returned a visible one-sentence answer to an image prompt in the
OpenAI-compatible `content` field. The first low-token request stopped in the
model's reasoning trace; allow enough output tokens for its final answer.
This is a bounded functional check, not a quality or speed benchmark. A
warning about `special_eos_id` appeared during model load and is preserved in
the session log under `data/model-sessions/logs/`. The launchd switch route has
since loaded the same weights live repeatedly (logs under `logs/launchd.out`),
serving real inference at 8,192 context; requests larger than the loaded
context are rejected cleanly. Overlong prompts on that route surface as
`send_error ... exceeds the available context size`, so raise `CTX` in the env
file for long sessions.

### Quantization choices

The current Unsloth repository lists these full-model variants. Sizes are
decimal GB from the repository's file metadata; lower bits trade quality for
size. The publisher's small top-1/KLD table is not an independent quality
evaluation.

| Quant | File size | Unsloth top-1 retention | Notes |
| --- | ---: | ---: | --- |
| UD-IQ1_M | 8.02 GB | 90.2% | Smallest listed |
| UD-IQ2_XXS | 8.49 GB | 90.6% | Very compressed |
| UD-Q2_K_XL | 9.14 GB | 91.6% | Low-bit K quant |
| UD-IQ3_XXS | 11.66 GB | 94.7% | Compact IQ option |
| UD-Q3_K_XL | 13.63 GB | 96.3% | Installed choice |
| UD-IQ4_XS | 15.73 GB | 97.7% | Smaller 4-bit option |
| UD-Q4_K_M | 16.61 GB | 97.9% | Practical higher-quality upgrade |
| UD-Q4_K_XL | 17.63 GB | 98.0% | Marginal reported gain over Q4_K_M |
| UD-Q8_K_XL | 22.87 GB | reference | Largest listed GGUF |

Each full model also needs the projector (639 MB); an optional mainline DSpark
drafter adds 504 MB. The original mixed-precision HF checkpoint is 19.53 GB
plus processor/tokenizer metadata. With 64 GiB unified memory, Q4 and Q8 are
reasonable memory candidates at modest context, but available disk and other
running workloads matter. Q4_K_M needs about 17.8 GB for model and projector,
leaving little margin when only 19 GB is free. Q4_K_XL plus projector exceeds
that headroom, while Q8 needs about 23.5 GB before runtime/build files.

Other local options include the original Transformers checkpoint, supported
framework paths listed by the publisher (Transformers, vLLM and SGLang), and
the official GGUFs in llama.cpp-compatible apps such as LM Studio or Ollama.
The installed profile uses an isolated upstream llama.cpp v1.1.0 build to
retain the repo's explicit engine and lifecycle controls. It does not claim a
million-token local context: the managed session defaults to 8,192 tokens
(`max_ctx` guard 262,144) and the launchd switch profile runs 128,000.

For configurable named background instances, role groups and owned-session switching, use [model arrangements](model-arrangements.md). The foreground launcher here remains available.
