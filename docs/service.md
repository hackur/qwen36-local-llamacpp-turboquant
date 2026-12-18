# macOS model service

The model server can run as a per-user macOS LaunchAgent named
`com.local.model-harness` (label from `configs/service.env`; hosts registered
before the 2026-12-18 rename carry the legacy label
`com.local.qwen3-8.turboquant`, and `scripts/service.sh` migrates them on the
next register/status/stop). Its plist lives at
`~/Library/LaunchAgents/com.local.model-harness.plist`. The agent starts
at login and has `KeepAlive=true`, so launchd restarts it after a process exit.
It manages only the model server on `:10501`; the optional Node compaction
proxy on `:11500` is independent.

The job is profile-aware: registration renders `MODEL_PROFILE` into the plist's
`EnvironmentVariables` from `configs/launchd-plist.template`, and
`scripts/start-turboquant.sh` sources `configs/models/$MODEL_PROFILE.env` at
every boot or crash restart. `scripts/switch-model.sh <profile>` sets that
variable before re-registering, so whichever profile was last selected is the
one launchd brings back after a reboot or crash. The default is the built-in
profile (configs/defaults.env plus the runtime.env layer in
configs/runtime.env); every other profile must name an
existing env file. Profile-specific engines (a `SERVER_BIN` override) and
sampling live entirely in the env file — see the per-model guides linked from
the README.

Observed on 2026-11-04: the plist is registered, but the model job is not loaded;
the healthy :10501 server currently runs outside launchd. No migration/restart
was performed during verification. Use service-status to inspect current state
and coordinate a maintenance window before changing ownership. See
[functional verification](functional-verification.md).

## Lifecycle ownership

The plist runs `start-turboquant.sh foreground`, which `exec`s `llama-server`
as the job's direct child (no pipeline/tee wrappers). The job's PID *is* the
server, so launchd owns its full lifecycle: SIGTERM/SIGKILL delivery, crash
restarts, and exit accounting all apply to the real process. Nothing else
stays in the process tree as the server's parent, so no shell or tool session
can be held open by the server's fds. This is the canonical way to start,
stop, and restart the model.

| Command | Effect |
| --- | --- |
| `make service-install` | First-run bootstrap: verify the vendored `llama-server` build, launcher, and plist template exist, then register, load, and wait (up to 180 s) until the `:10501` listener answers. Fails with an actionable message at the first broken step. |
| `make service-status` | Show plist registration, launchd load state, and the `:10501` listener. |
| `make service-register` | Render the plist from the checked-in template (always, so it tracks script changes) and load it, with `MODEL_PROFILE` set to the current profile (default: built-in; `switch-model.sh` passes its choice). Starts the model. Refuses to load while a non-launchd server owns `:10501` (that would crash-loop on the port bind); `make stop` first. |
| `make service-stop` or `make stop` | Unload the job and stop this repository's model processes. Keep the plist, so you can start it later. |
| `make service-start` | Load the registered job again. |
| `make service-restart` | Stop and start the registered job, then wait for the `:10501` listener. |
| `make service-unregister` | Stop the job and delete the installed plist. It will no longer start at login. |

`make install-launchd` and `make uninstall-launchd` remain aliases for register
and unregister. Registration always re-renders the plist from
`configs/launchd-plist.template`, so an installed plist tracks checked-in
changes; edit the template (and re-run `make service-register`) to change the
job. To turn the service off only for this session, use `make service-stop`;
it stays off until `make service-start` or the next login.

## Recommended start / stop / restart matrix

| Server | Start | Stop | Restart | Status |
| --- | --- | --- | --- | --- |
| Model (turboquant, `:10501`) | `make service-start` (or `make start` for a non-launchd background process) | `make stop` / `make service-stop` | `make service-restart` / `make restart` | `make status` / `make info` |
| Baseline (mainline, `:10500`) | `make start-baseline` (fg) / `make restart-baseline` (bg) | `make stop` | `make restart-baseline` | `make status` |
| Compaction proxy (`:11500`) | `make proxy-start` (bg) | `make proxy-stop` | `make proxy-restart` | `make proxy-status` |
| Laya classifier (`:18000`) | `make laya-start` (launchd) | `make laya-stop` | `make laya-restart` | `make laya-status` |

Stack-level:

| Command | Effect |
| --- | --- |
| `make start-all [M=<profile>]` | Model + proxy, background (`LAYA=1` adds the classifier). |
| `make restart-all [M=<profile>]` | `make stop` first, then `make start-all`. |
| `make restart [M=<profile>]` | Restart the model profile via `scripts/restart-turboquant.sh`. The launchd-managed profile is whichever was last selected: it stops everything, re-registers from the template, and waits for health — the job owns the server from that point. Other profiles are restarted through `scripts/switch-model.sh <profile>` instead, which re-registers the job with that profile's `MODEL_PROFILE`; see the script header for the manual background pattern. |

`make start` (plain) starts a background process *outside* launchd; prefer the
service for anything long-lived. Check model readiness with `make status`;
loading the job does not mean the model has finished loading.
