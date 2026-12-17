# Terminal chat

`make demo` connects to `qwen3.8-local` on `:10501`. The client supports
streaming, bounded history, thinking toggles, save/load, and clear/help
commands. Use the native WebUI for image attachments and agent tools.

The request body hardcodes the model string `qwen3.8-local`. After switching
to another profile the server still answers on `:10501`, and llama.cpp
single-model mode ignores the mismatched string, but verify with
`GET /v1/models` if behavior looks wrong; see [model selection](model-selection.md)
for the alias each profile advertises.
