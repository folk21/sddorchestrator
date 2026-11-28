---
type: Module Contract
title: Model Execution Boundary Contract
description: Provider-neutral structured replies and fail-closed Codex CLI eligibility.
---
# Model Execution Boundary Contract

## Model replies and capabilities

`ModelExecutorProtocol.execute(ModelRequest)` returns a bounded `ModelResult`
for an already selected, source-pinned context. Executors cannot approve tasks,
change read/write scope, mutate the checkout or grant themselves tools.
`mo_models.codec` accepts exactly one UTF-8 JSON object containing `kind`,
`payload` and `base_commit`: `PATCH`, `NEEDS_CONTEXT` or `BLOCKED`. It rejects
missing/extra/duplicate fields, empty payloads, unsupported kinds, size excess
and mismatched base SHA. A `PATCH` remains untrusted until `mo_changes` validates
it. Captured transport failures, timeout and cancellation are distinguished
from successful replies; unavailable token usage remains unknown, not zero.

`ExecutorPlugin` exposes read-only `probe()` and `execute()` contracts.
Capability evidence distinguishes `SUPPORTED`, `UNSUPPORTED` and `UNKNOWN` for
modes, tool isolation, structured output, usage and exact model IDs. Missing or
conflicting observations remain `UNKNOWN`. Observed capabilities and installation
identity are not permissions or isolation attestations.

## Codex discovery and selection

`CodexCliProbe` invokes only `codex --version` and `codex exec --help` without
a shell, model call or repository working directory. Its bounded subprocess
transport uses a private temporary directory, restricted environment, no
interactive stdin and output/time limits. Cleanup failures (including group
signal `EPERM`) remain bounded unavailable outcomes; direct-child reaping does
not falsely confirm process-group cleanup.

The probe records UTC observation time and a stat-based executable fingerprint
(path, device, inode, size and modification time). Fingerprints detect drift,
not executable authenticity. Version/help evidence does not prove entitlement,
structured output, Agent Mode or tool-free isolation; uncertain evidence fails
closed with stable codes and without exposing CLI output or credentials.

`TrustedExecutorRegistry` accepts only trusted, explicitly injected plugins and
matching authorized task/context identity. It rejects unknown IDs, Agent Mode,
stale/future observations (over 60 seconds old), fingerprint drift, unsupported
model IDs or modes, and missing structured-output evidence. It has **no live
eligibility path**: even forged `SUPPORTED` capabilities return
`CONTROLLED_PROOF_NOT_AUTHORIZED`. `CodexCliExecutor.execute` returns `BLOCKED`
with `TOOL_FREE_ISOLATION_UNVERIFIED` without starting Codex. Selection does not
run models, mutate Git or grant `apatch` authority.

## Offline pilot boundaries

`PilotSecurityInspectorProtocol` and `default_pilot_security_inspector()`
expose a refusal-only preflight for claimed host containment. It checks pinned
task, `ISOLATED_AGENT` mode, workspace digest and at-most-60-second issuer,
policy and evidence claims. Claims are not authenticated isolation proof;
even consistent attestations return `PILOT_EXECUTION_NOT_AUTHORIZED`.

`RefusalOnlyCodexPilotTransport` always blocks without creating a workspace,
launching Codex, accessing credentials or calling a capture source.
`inspect_pilot_capture()` only classifies preexisting bounded JSONL: valid
UTF-8/JSON, unique fields, event order/type, single terminal turn, elapsed time,
output/workspace/event budgets and explicit exit/cleanup evidence. Missing
terminal or cleanup evidence remains `UNKNOWN`; failed/cancelled/timed-out and
blocked outcomes are distinct. Usage is recorded only from valid nonnegative
terminal token counts; missing usage is unknown and excessive counts fail.
Raw captures stay private; normal observations contain bounded diagnostics,
not prompts, source, paths, credentials or provider output. No pilot interface
authorizes live execution, applies changes or changes SDD acceptance.

## Batch profile and transport boundary

`parse_trusted_codex_profiles` validates bounded, explicitly host-supplied JSON
with exact model aliases, installed version/fingerprint, `codex_jsonl_v1`
protocol and finite attempt budgets. The caller must independently protect the
configuration source; parsing does not authenticate ownership, discover model
entitlement or trust model-authored configuration. `CodexBatchProfileResolver` verifies fresh
Codex identity and separately observed exact model, mode and output capability
evidence; `UNKNOWN`, installation drift and unsupported aliases fail closed.
Profile resolution is **not** permission to run a model.

`prepare_batch_codex_request` binds a pinned archive and selected budgets to
a typed, read-only transport request. `RefusalOnlyBatchCodexTransport` always
returns `TOOL_FREE_ISOLATION_UNVERIFIED` without launching Codex or touching a
workspace. Trusted fake transports are test seams, not production isolation
proof; usage remains unknown unless a real transport reports it.
