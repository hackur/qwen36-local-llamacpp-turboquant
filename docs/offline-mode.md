# Offline mode

Use `make start-offline`. It launches the same Qwen3.8 weights, projector,
native context, KV cache, MTP, reasoning, and metrics with `AGENT=0` and an
empty `MCP_CONFIG`. Clear both values for a manual foreground launch too:

```bash
AGENT=0 MCP_CONFIG= make start-foreground
```

The distinction is deliberate:

- full mode: built-in tools and WebUI MCP proxy enabled;
- offline mode: inference features enabled, machine-acting/network proxy
  features disabled.

Verify after startup:

```bash
make audit-offline
```

The expected result is one localhost listening socket and no established
non-loopback socket owned by llama-server. Model and projector files must
already be local; build and model download are online preparation steps.

`make start-offline` runs the built-in Qwen3.8 defaults. To prove offline
behavior for another profile, switch to it first and launch with the same
clear overrides, e.g. `AGENT=0 MCP_CONFIG= MODEL_PROFILE=<profile>
./scripts/start-turboquant.sh`; the profile env file then supplies weights,
engine and sampling while agent tools and the MCP proxy stay off.
