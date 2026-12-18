# Terminal chat

`make demo` connects to whatever profile serves `:10501`. The client supports
streaming, bounded history, thinking toggles, save/load, and clear/help
commands. Use the native WebUI for image attachments and agent tools.

The client reads the model alias from the live server's `GET /v1/models` at
startup and sends that identifier, so it follows profile switches without
editing anything; if the server is down or advertises nothing, startup fails
with an actionable message. See [model selection](model-selection.md) for the
alias each profile advertises.
