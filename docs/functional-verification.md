# Observed functional verification — 2026-11-04

> Dated record of the 2026-11-04 verification pass. The Inkling 2 Mini check
> (2026-11-28) is recorded in [experimental-models](experimental-models.md);
> the Qwen4 and Nanbeige profiles were prepared and dry-run verified but not
> yet live-loaded (see [qwen4-local](qwen4-local.md) and
> [nanbeige4-3b-local](nanbeige4-3b-local.md)); the profile-aware launchd job
> was exercised live on 2026-12-15/16 (see [system-info](system-info.md)).

These are bounded local checks of the installed engines and current harness.
They do not establish model quality, sustained performance or universal memory
fit. The running Qwen, poker and classifier processes were preserved. No source
checkout transfer, new model download, public push or PR was performed.

## Individual model browser checks

Each profile rendered its native UI and completed a real user chat. The smaller
models were loaded serially at 4096 context, each with a separate Chrome tab and
distinct localhost origin, using the installed OpenClaw browser gateway. These
are separate application/chat sessions in one Chrome profile, not a comparison
of Chrome, Safari and Firefox. Test tabs were closed and owned instances unloaded.

| Profile | Actual API model ID | Test port | Observed final UI reply | Result |
| --- | --- | --- | --- | --- |
| qwen38 | qwen3.8-local | 10501 | UI_OK | PASS |
| lfm3-1.7b | lfm3-1.7b-local | 10512 | LFM_UI_OK | PASS |
| crow-9b | crow-9b-local | 10513 | CROW_UI_OK | PASS |
| mimo-9b | mimo-9b-local | 10514 | MIMO_UI_OK | PASS |
| journalist-9b | journalist-9b-local | 10515 | JOURNALIST_UI_OK | PASS |

The existing primary retained its 262144 context. Its chat survived a reload;
Settings rendered without changing or saving values. Its model-information
dialog identified the Q8_0 27.32B model and current build. Each independent
server advertised the expected ID at /v1/models and displayed the matching model
in the UI. Crow, MiMo and Journalist model-information dialogs also showed the
matching ID/artifact. No page errors were reported for the tested tabs.

UI selection behavior differs by installed engine version. The current primary
and 9B UIs expose information about their single served model. The newer LFM3
UI opens a Models page with one local model. Neither view discovered the other
independent servers. LFM3's catalog displayed its 262144-token training context;
the API reported actual n_ctx=4096 and n_ctx_train=262144. Catalog capability
labels must not be mistaken for the active allocation. See
[selection and names](model-selection.md) for explicit instance/group commands.

A raw non-gzip request to the primary root returned HTTP 415. That is the
bundled compressed UI's Accept-Encoding requirement, not a browser outage:
curl --compressed returned HTTP 200 and the actual Chrome flows passed.
Initial automation attempts with stale/covered element references were retried
after fresh snapshots; no application change was needed for those attempts.

## Services and scripts

| Check | Observed result |
| --- | --- |
| Primary health, /v1/models, bounded chat | PASS; model ID qwen3.8-local; health-check reply Hello! |
| make status / info / service-status | PASS; accurate listener and registered/unloaded job states |
| Primary launchd plist syntax | PASS; plist exists, job not loaded; current server runs outside launchd |
| make audit-offline | PASS; current primary sockets were loopback-only at inspection time |
| Default proxy :11500 | Stopped before and after checks; left stopped |
| Isolated proxy :11509 start/status/restart/stop | PASS; streamed PROXY_OK and SSE [DONE]; restart changed PID; final listener gone |
| Live classifier :18000 | PASS; CPU typed-decisions health and real typed-decision/client smoke |
| make laya-verify | PASS; cached pinned checkpoint verified offline; no download or reload |
| Five managed profiles and two groups | All launch-plan/parser dry-runs PASS |
| Custom API IDs | LFM3 and Qwen plans PASS; actual defaults verified in individual browser tests |
| make preflight | PASS; installed pins, artifacts and required primary feature flags |
| make check | PASS; 75 Python tests, syntax and public tree/history/privacy checks |
| make proxy-test | PASS; 153 tests, zero failures |
| git diff --check and cached diff check | PASS |

OpenClaw's event loop/browser route worked. Its health output also reported old
message-delivery dead letters. Messaging was outside these browser checks and
was not changed or tested. Classifier health returned a null revision field;
the independent offline checkpoint verification supplies the artifact evidence.

The prior real group check also passed: LFM3 at 4K and Crow at 8K loaded
together, the owned collector switched from LFM3 to MiMo at 4K while Crow stayed
loaded, each answered one arithmetic probe correctly, then both unloaded. The
manager's ownership, failure cleanup, rollback, memory and port refusals also
have focused process tests. This supports those arrangements, not every possible
concurrent combination. Stopped registry records are history, not loaded models.

## Fixes made during verification

The health-check script previously forced qwen3.8-local and disabled thinking
for any port. It now discovers the actual advertised ID, requires an explicit
choice for multi-model listings, refuses an unadvertised ID, preserves native
thinking by default, bounds requests and reports empty final text as a failure.
A single smoke request's timings are labeled as such, not a benchmark.

Profiles now declare settings.model_id, passed to their native alias/launcher.
list, plans and new session status expose that ID. Overrides affect future
starts; the current Qwen alias and client configurations were not renamed.

## Untested or pending

Production stop/restart, login-agent takeover, baseline loading and legacy
whole-stack switch commands were not run because they could interrupt existing
services. Vision, file uploads, filesystem/shell/MCP tool actions, long-context
recall, broad quality evaluations and sustained benchmarks were not exercised.
Settings editing/saving was not tested. Other browser engines were not used.

The proposed LiteLLM front door and native router integration remain inactive.
No combined UI picker or automatic role routing has been implemented. The
merged upstream/TurboQuant/MTP candidate remains incomplete and unbuilt; its
complete-source transfer is still paused pending the separate size decision.
Public publication is also paused. These checks do not resolve those blockers.

Machine-readable results, screenshots, model metadata, exact plans and logs are
retained locally under ignored logs/live-functional/. The consolidated file is
functional-summary.json; proxy-service-result.json records the isolated proxy
cycle. Prior group evidence remains under ignored logs/model-arrangements/.
