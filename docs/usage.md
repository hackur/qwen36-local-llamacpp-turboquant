# Usage

## Native WebUI

```bash
make start
make open
```

The WebUI provides thinking controls, image attachments, built-in agent tools,
MCP server management, and conversation history. It is the supported browser
client because it tracks the server's features directly.

`make start` starts only the model server on `:10501` using the built-in
defaults layer, regardless of which profile the launchd job last ran (it does
not read `MODEL_PROFILE`; use `scripts/switch-model.sh` or the service targets
for profile-aware starts). Its default `AGENT=1` enables the WebUI MCP CORS
proxy and all eight built-in tools. The model chooses tools as needed during
agent sessions; enabling them does not run them on every request. External MCP
tools require `MCP_CONFIG`. Check the active set with:

```bash
curl -s http://127.0.0.1:10501/tools | jq -r '.[].tool'
```

`make restart [M=<profile>]` stops and restarts the model profile; the
launchd-managed profile is whichever was last selected (the launchd job owns
the server process). `make switch M=<profile>` (or
`scripts/switch-model.sh <profile>`) swaps to any configured profile — every
`configs/models/*.env` name plus the built-in default; run the script with
`--help` for the current list. A switch stops everything this repo runs and
restarts the chosen profile under launchd with `MODEL_PROFILE` set, so reboots
and crash restarts return to the last selected model. Adding `--with-proxy`
also brings the compaction proxy back up against the new model alias.

The independent context-compaction proxy starts with `make proxy-start` and
listens on `:11500`. Clients must explicitly use that URL to pass through it.
Its checked-in mode is `shadow` with local-only Laya classification; run
`make laya-start` first. See [Laya](laya.md) and [proxy](proxy.md) for setup and
`enforce` mode. `make status` shows the
model and proxy listeners, plus the proxy mode and JEV gate when running.
`make start-offline` removes llama.cpp agent tools and its WebUI MCP proxy; it
does not start or stop the Node proxy.

If the macOS login agent is registered, `make stop` stops that agent as well
as this repository's model processes. Use `make service-start` to turn the
registered agent back on. See [service controls](service.md).

## OpenAI-compatible text request

```bash
curl http://127.0.0.1:10501/v1/chat/completions \
  -H 'content-type: application/json' \
  -d '{
    "model":"<active-alias>",
    "messages":[{"role":"user","content":"Explain the current runtime."}],
    "max_tokens":1024
  }'
```

The model string must match what `:10501` currently advertises — check
`GET /v1/models` or `scripts/active-profile.sh`; the full alias table is in
[model selection](model-selection.md).

The built-in profile thinks by default and uses its official thinking sampling:
temperature 1.0, top-p 0.95, top-k 20, min-p 0.0, presence penalty 0.0. Other
profiles carry their own sampling defaults in their env files.

For direct non-thinking output on the built-in profile, use its instruct
sampling:

```json
{
  "temperature": 0.7,
  "top_p": 0.8,
  "top_k": 20,
  "min_p": 0.0,
  "presence_penalty": 1.5,
  "reasoning_effort": "none",
  "chat_template_kwargs": {"enable_thinking": false}
}
```

Preserved reasoning is enabled at the server. Disable it per request with
`chat_template_kwargs.preserve_thinking=false` when the client must not retain
historical thought blocks.

## Editor clients

`configs/continue.json` and `configs/opencode.json` point at the active
profile's alias on `:10501`; `scripts/render-client-configs.sh` re-renders
those pins (and the proxy summarizer's model string) after a profile switch,
and `--check` reports when they are stale. Their 262,144-token setting is a client
configuration, not proof of the active server context. Check `GET /props`
after launching with an override such as `CTX=98304`:

```bash
curl -s http://127.0.0.1:10501/props | jq '.default_generation_settings.n_ctx'
```

## Strict offline profile

```bash
make start-offline
```

This disables agent tools and the WebUI MCP proxy. MTP, vision, reasoning,
metrics, and the OpenAI-compatible API remain enabled.
