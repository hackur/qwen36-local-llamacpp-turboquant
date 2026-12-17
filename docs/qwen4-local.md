# Qwen4-35B-A3B local setup

## Required runtime

Use upstream llama.cpp **v1.1.1**, commit
`1579b02545274244eb159d204218d8dfab37baf0`. This is the first stable
release whose notes add Qwen4-35B-A3B support. Its model architecture is
`qwen4exp`; the model card requires llama.cpp's `qwen4_moe` support from
upstream PR #33626. The pinned TurboQuant and existing mainline builds in this
repository predate that support and must not be selected for Qwen4.

The isolated Metal build is at
`.runtime/llama.cpp-qwen4-v1.1.1/build/bin/llama-server`. Its version check
reports `1.1.1-dev (build 1, commit 1579b02)`, built for Darwin arm64. It was
compiled separately; existing engine builds and services were left alone.

## Profile and artifacts

The profile is `qwen4-35b-a3b-q4km` in `configs/model-sessions.json`. It uses
port 10505, starts at 262144 context, loads all layers to Metal, includes the
vision projector and enables llama.cpp's built-in agent tools. It has a 48 GiB
memory budget plus the configured 4 GiB reserve. Its maximum configured
context is 262144; this is an operator guard, not a claim that this context
fits or has been tested locally. The model's larger native context requires
separate memory and quality evaluation.

For the launchd-managed primary endpoint, the matching switch profile is
`configs/models/qwen4-35b-a3b-q4km.env`. It starts at 262144 tokens on port
10501 with built-in tools, localhost CORS, metrics and reasoning preservation.
If that context does not fit after other models have been stopped, set
`CTX=131072` when invoking `switch-model.sh`. MTP stays off, and K/V use standard `q8_0`;
the Qwen3.8 TurboQuant KV and adaptive MTP flags do not carry over.

The profile expects these official `ggml-org/Qwen4-35B-A3B-GGUF` files under
`models/qwen4-35b-a3b/`:

- `Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf` (entry shard; the loader follows
  the matching second and third shards)
- `Qwen4-35B-A3B-Q4_K_M-00002-of-00003.gguf`
- `Qwen4-35B-A3B-Q4_K_M-00003-of-00003.gguf`
- `mmproj-Qwen4-35B-A3B-Q8_0.gguf` (vision projector)

The model repository lists 32.9 GB for Q4_K_M and 614 MB for the projector.
It also lists optional MTP sidecars (Q4_0 1.09 GB, Q8_0 2.01 GB, BF16 3.76
GB). The prepared profile deliberately does not enable MTP. First validate
base text and image inference, then add and test the Q4_0 sidecar with
`--spec-type draft-mtp --spec-draft-model <sidecar> --spec-draft-n-max 3`.
Do not reuse the primary Qwen3.8 adaptive MTP or TurboQuant KV settings.

## Current readiness

The engine checkout/build, model, projector and both launch profiles are
prepared. All four stock artifacts match their pinned byte counts and
SHA-256 hashes in `models/qwen4-35b-a3b/artifacts.lock.json`. Both the
`switch-model.sh` env route and managed profile pass non-loading dry-runs.

The stock profile has since been loaded live through the launchd switch route
(logs under `logs/launchd.out`): it reached `model loaded` at 262,144 context
with the Q8_0 projector and served sustained inference (hundreds of timed
eval tasks) before being switched away. A bounded text/vision acceptance pass
and the managed-profile route remain pending; before a managed load, unload
other model sessions and recheck memory pressure — the profile enforces its
48 GiB estimate plus the configured 4 GiB reserve.

The bounded managed-profile commands are:

```bash
python3 scripts/models.py load qwen4-35b-a3b-q4km --name qwen4 --dry-run
python3 scripts/models.py load qwen4-35b-a3b-q4km --name qwen4
```

Then check `/health`, a bounded text completion and an image prompt on
`http://127.0.0.1:10505`. Record text and vision results separately. Keep
MTP disabled until the base model works; the Qwen4 post's M5 speed claim is
not a local benchmark.

## Qwen4-35B-A3B-Unbound

The Reddit post links the `nokeepai/Qwen4-35B-A3B-Unbound-GGUF` repository.
For this 64 GiB Apple Silicon Mac, Q4_K_M is the best-balanced option in that
release: the publisher labels it its recommended daily driver for 32–64 GB
RAM. Its main shard is 23.23 GB and its PLE/Engram shard is 14.08 GB. The
second shard is loaded automatically when the main shard is selected. Reuse
the already verified stock Q8_0 vision projector; the publisher says its
vision tower and PLE architecture are unchanged from stock Qwen4. BF16 is
listed at 106 GB, and Basalt NVFP4 targets NVIDIA Blackwell, so neither fits
this Mac/runtime as well. Publisher benchmark numbers are self-reported and
have not been independently reproduced here.

The switch profile is `qwen4-35b-a3b-unbound-q4km` in
`configs/models/qwen4-35b-a3b-unbound-q4km.env`; the managed profile uses
port 10506. Both use the same v1.1.1 Metal engine, 262144 context,
localhost-only built-in agent tools and standard q8_0 KV. The Q4_K_M files
include the updated MTP layer, but MTP speculative decoding remains off until
base text and image inference are checked.

The Unbound profile is the current live primary (switched 2026-12-15, still
running at last observation): it loads at 262,144 context with the reused Q8_0
projector and has served heavy sustained inference through `:10501`. Its
first-load shutdown also logged a benign-looking Metal teardown assert
(`GGML_ASSERT([rsets->data count] == 0)` in `ggml-metal-device.m`) during
process exit; the same assert appears on clean stops of every engine build here
and did not affect subsequent loads.

After its files are downloaded and verified, switch the launchd-managed
primary with:

```bash
./scripts/switch-model.sh qwen4-35b-a3b-unbound-q4km
```

The switch script stops everything this repo runs — proxy, launchd job, all
vendor and `.runtime/` llama-servers, and managed sessions bound to the
incoming profile's port — then starts the chosen profile under launchd with
`MODEL_PROFILE` set, so reboots and crash restarts return to it. Run it only
when a whole-stack switch window is intended; see [service controls](service.md).

The Reddit post's benchmark claims and architecture notes are in its [model
card](https://huggingface.co/nokeepai/Qwen4-35B-A3B-Unbound-GGUF). The model is
Apache-2.0. Its publisher explicitly notes that it follows harmful requests
declined by the stock model, so keep its endpoint private and localhost-bound.

## References

- [Qwen4 local inference post](https://huggingface.co/blog/qwen4)
- [Official Qwen4-35B-A3B GGUF repository and model card](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF)
- [llama.cpp v1.1.1 release](https://github.com/ggml-org/llama.cpp/releases/tag/v1.1.1)
- [Qwen4-Exp Transformers architecture notes](https://huggingface.co/docs/transformers/model_doc/qwen4_exp)
