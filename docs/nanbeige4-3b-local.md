# Nanbeige4.3-3B local setup

## Required runtime

Use the pinned mainline build at `vendor/llama.cpp-mainline/build/bin/llama-server`
(checkout commit `95b8e33e16bb9a60de780a70930ebf729db6a90a`, Release,
`GGML_METAL=ON`). Its binary statically links the `nanbeige` architecture
(`src/models/nanbeige.cpp`; the arch string and `llama_model_nanbeige` symbols
are present in the executable). The official model card requires llama.cpp with
nanbeige support; this build satisfies it, so no new engine was compiled. The
TurboQuant fork also carries nanbeige symbols but is not needed here: the model
has no MTP draft weights and uses standard KV cache types.

## Profile and artifacts

Two profiles were added:

- `nanbeige4-3b-q8` in `configs/models/nanbeige4-3b-q8.env` — the
  launchd-managed primary route used by `scripts/switch-model.sh`. It serves on
  port 10501 with the alias `nanbeige4-3b-q8-local`, 480,000-token context (the
  env file's `CTX`; lower it toward the publisher's 65,536 example if memory is
  tight), all layers on Metal, built-in agent tools, metrics and reasoning
  preservation.
- `nanbeige4-3b-q8` in `configs/model-sessions.json` — a managed background
  session for `scripts/models.py`. It uses port 10507, 65,536 context and the
  same alias, so it can run next to the primary without colliding.

Both use the official `Nanbeige/Nanbeige4.3-3B-GGUF` Q8_0 file under
`models/nanbeige4-3b/`:

- `Nanbeige4.3-3B-Q8_0.gguf` (4,434,786,912 bytes)

Pinned repository revision, URL and hashes are recorded in
`models/nanbeige4-3b/artifacts.lock.json`. The model is text-only: no vision
projector exists for Nanbeige4.3-3B, so `MMPROJ_FILE` is empty and the server
runs without multimodal input.

## Model facts (from the publisher cards)

Nanbeige4.3-3B is a compact agentic model built on Nanbeige4.2-3B with a
Looped Transformer architecture and 3B non-embedding parameters. It supports up
to 524,288 tokens of context, thinking mode controlled by the template flag
`enable_thinking`, multi-turn reasoning retention via `preserve_thinking`, and
tool calling (`tool_call_format="xml"` recommended). The official GGUF repo
lists BF16, Q8_0, Q6_K and Q4_K_M tiers; Q6_K is the publisher's recommended
balanced tier, while Q8_0 is the highest-precision local tier verified with
q8_0/q8_0 KV cache. This profile installs Q8_0 for this 64 GiB machine.

Recommended sampling from the model card:

| Scenario | Temperature | Top_p | Top_k |
|---|---:|---:|---:|
| Agentic and tool-use tasks | 1.0 | 0.95 | 20 |
| Reasoning and chat tasks | 0.6 | 0.95 | 20 |

The profile defaults to the reasoning/chat row (temp 0.6). For agentic runs,
override per request or edit the env file.

## KV cache

Q8_0 tier is publisher-verified with `-ctk q8_0 -ctv q8_0`; standard f16 KV
also works. The profiles use q8_0/q8_0 to match the other recent profiles and
keep long context cheap.

## Usage

Switch the launchd-managed primary (stops everything this repo runs, then
starts the profile under launchd):

```bash
./scripts/switch-model.sh nanbeige4-3b-q8
```

Run it as a managed background session instead, next to other models:

```bash
python3 scripts/models.py load nanbeige4-3b-q8 --name nanbeige
python3 scripts/models.py status
python3 scripts/models.py unload nanbeige
```

Then check `http://127.0.0.1:10501/health` (primary route) or
`http://127.0.0.1:10507/health` (managed session) and a bounded chat completion
against the OpenAI-compatible endpoint with model `nanbeige4-3b-q8-local`.

## Observed state

The launchd switch route has been exercised live (logs under `logs/launchd.out`):
the profile loaded repeatedly at both 65,536 and 480,000 context and served
real inference — including an 80K-token prompt processed at ~13.9 ms/token with
a 127-token generation at ~135 ms/token on the 480K load. Requests larger than
the loaded context are rejected cleanly (`send_error ... exceeds the available
context size`). Clean stops log the same benign Metal teardown assert seen on
the other engine builds here. The managed-session route remains dry-run verified
only.

## References

- [Nanbeige4.3-3B model card](https://huggingface.co/Nanbeige/Nanbeige4.3-3B)
- [Official GGUF repository](https://huggingface.co/Nanbeige/Nanbeige4.3-3B-GGUF)
