# System info (captured 2026-08-23; OS row re-captured 2026-12-16)

| | |
|---|---|
| Chip | Apple M3 Max |
| Cores | 16 (12 Performance + 4 Efficiency) |
| Memory | 64 GB unified |
| OS | macOS 27.2.1 (build 26B131); was 26.6.1 (build 25G76) at first capture |
| Xcode | `/Applications/Xcode.app/Contents/Developer` |
| cmake | 4.4.2 (`/opt/homebrew/bin/cmake`) |
| brew | `/opt/homebrew/bin/brew` |
| git | 2.55.0 (`/opt/homebrew/bin/git`); system Apple Git 2.54.0 also present |
| Node.js | 25.9.0 declared in `.tool-versions` and active on PATH (2026-12-16) |
| LM Studio | `~/.lmstudio/` (do not modify) |

## Runtime observed 2026-09-25

The local TurboQuant server answered `GET /health` on `:10501` and reported
`n_ctx=98304` from `GET /props`; its process arguments included `--agent`.
`GET /tools` listed the eight built-in tools and no external MCP tools. There
was no listener on the optional Node proxy port `:11500`. These are observations
of the running session, not changes to the checked-in `CTX=262144` default.
No Laya-compatible classifier listener was found on the example `:8000` port.

## Laya observed 2026-10-03

The pinned typed-decisions checkpoint is downloaded, hash-verified, and served
on `127.0.0.1:18000` by a persistent login service. Port `8000` is occupied by
Docker. The Node proxy on `:11500` uses local-only Laya classification in shadow
mode, and Qwen is healthy on `:10501` with `n_ctx=98304`. Real classifier and
Qwen round-trip acceptance passed; see [Laya setup and evidence](laya.md).

## Runtime observed 2026-12-16

The launchd job (historically labeled `com.local.qwen3-8.turboquant`; renamed to
`com.local.model-harness` on 2026-12-18) is loaded and runs the
Qwen4-35B-A3B-Unbound Q4_K_M profile (switched via
`scripts/switch-model.sh`, plist carries that `MODEL_PROFILE`) on `:10501`
from the isolated `.runtime/llama.cpp-qwen4-v1.1.1` engine, 262,144 context,
advertising `qwen4-35b-a3b-unbound-q4km-local`. The Laya classifier is up on
`:18000`; the compaction proxy on `:11500` is stopped. This demonstrates the
profile-aware launchd job end to end: reboot or crash restart returns to the
last switched profile, not necessarily Qwen3.8.

## Re-capture

```sh
sysctl -n machdep.cpu.brand_string
system_profiler SPHardwareDataType | grep -E "Chip|Memory|Cores"
sw_vers
```
