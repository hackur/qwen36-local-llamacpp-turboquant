# Primary sources

- [Nanbeige4.3-3B official model card](https://huggingface.co/Nanbeige/Nanbeige4.3-3B):
  looped-transformer agentic 3B model, 512K context, thinking controls and
  recommended sampling.
- [Nanbeige4.3-3B official GGUF repository](https://huggingface.co/Nanbeige/Nanbeige4.3-3B-GGUF):
  BF16/Q8_0/Q6_K/Q4_K_M tiers, llama.cpp requirements and KV cache guidance.
- [Inkling 2 Mini source model card](https://huggingface.co/thinkingmachines/Inkling-2-Mini):
  Thinking Machines' looped-layer multimodal MoE; hardware guidance and
  recommended sampling used by the inkling2-mini profile.
- [Unsloth Inkling-2-Mini GGUF repository](https://huggingface.co/unsloth/Inkling-2-Mini-GGUF):
  UD quant tiers, F16 vision projector and mainline DSpark drafter files;
  pinned revision and hashes live in `data/inkling2/artifacts.lock.json`.
- [Qwen4 local inference post](https://huggingface.co/blog/qwen4):
  the Qwen4-35B-A3B announcement and local-inference notes behind
  [qwen4-local.md](qwen4-local.md).
- [Official Qwen4-35B-A3B GGUF repository](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF):
  Q4_K_M split shards and the Q8_0 vision projector used by the stock
  qwen4-35b-a3b-q4km profile.
- [Qwen4-35B-A3B-Unbound GGUF repository](https://huggingface.co/nokeepai/Qwen4-35B-A3B-Unbound-GGUF):
  the Unbound finetune's Q4_K_M split (main + PLE/Engram) shards; Apache-2.0,
  publisher notes on the unchanged vision tower and declined-request behavior.
- [llama.cpp v1.1.1 release](https://github.com/ggml-org/llama.cpp/releases/tag/v1.1.1):
  first stable release with Qwen4-35B-A3B support; the engine both Qwen4
  profiles run on.
- [Qwen4-Exp Transformers architecture notes](https://huggingface.co/docs/transformers/model_doc/qwen4_exp):
  the qwen4exp architecture reference behind the model-card requirements.
- [Qwen3.8-27B official model card](https://huggingface.co/Qwen/Qwen3.8-27B):
  architecture, native 262K context, MTP training, vision, thinking controls,
  preserved reasoning, sampling, and YaRN guidance.
- [Qwen3.8-27B GGUF mirror](https://huggingface.co/lmstudio-community/Qwen3.8-27B-GGUF):
  Q8_0 weights and matching BF16 projector used here.
- [TurboQuant active branch](https://github.com/TheTom/llama-cpp-turboquant/tree/feature/turboquant-kv-cache):
  Apple Metal runtime and TurboQuant cache implementation.
- [Adaptive/chained MTP PR #306](https://github.com/TheTom/llama-cpp-turboquant/pull/306):
  flags, algorithm, performance data, and Metal validation.
- [Effective KV reporting PR #301](https://github.com/TheTom/llama-cpp-turboquant/pull/301):
  Qwen3.8 6:1 GQA safety rewrite from symmetric turbo cache to q8_0 K.
- [TurboQuant VRAM issue #308](https://github.com/TheTom/llama-cpp-turboquant/issues/308):
  open upgrade risk tracked before replacing known-good pins.
- [llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md):
  projector, image-token, metrics, agent tools, MCP, reasoning, and API flags.
- [js-yaml npm registry](https://www.npmjs.com/package/js-yaml) and
  [pino npm registry](https://www.npmjs.com/package/pino): proxy dependencies.
- [Textual](https://pypi.org/project/textual/) and
  [PyYAML](https://pypi.org/project/PyYAML/): benchmark TUI dependencies.
