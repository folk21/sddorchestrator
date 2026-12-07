---
type: GEN_CODE
title: MVP02-BT-T03 — Codex Profiles and Transport Plan (Advisory)
description: Resolve trusted model aliases and require verified mode-specific protection before execution.
area: CODE
runType: DEVELOP
---
# MVP02-BT-T03 — Codex Profiles and Transport Plan (Advisory)

- **Normative task:** [MVP02-BT-T03](subspec.md#mvp02-bt-t03).

## Source and ownership

**Read:** `mo_models/{api.py,contract.md,codex_cli.py,codex_probe.py,registry.py,pilot_security.py,pilot_transport.py}`, `mo_context/{api.py,contract.md}`, `mo_orchestration/{api.py,contract.md}`, `tests/{test_codex_probe.py,test_executor_plugins.py,test_executor_selection.py}` and [Executor Foundation](../../archive/workstreams/executor-foundation/subspec.md) / [Live Pilot](../../active/codex-live-pilot/subspec.md). **Candidate CODE changes:** `mo_models` public DTOs/contracts, trusted profile resolver and an optional authorized transport; focused fake-process tests. No direct model API or implicit agent escalation.

## Candidate design

- Use trusted local configuration to map `workModel=luna` and `retryModel=sol` to exact installed Codex model identifiers, expected supported output protocol and bounded token/time budgets. Reject missing alias, capability `UNKNOWN`, unsupported model or installation drift before process launch. Record identity and observed usage as nullable evidence.
- Keep `ExecutorPlugin.probe()` separate from `execute()`. Reuse metadata-only probing for version/identity; do not reinterpret `codex --help` as evidence of model entitlement, tool denial or credential isolation.
- Define a transport adapter that accepts the verified immutable context artifact/request and yields a bounded structured candidate or explicit terminal failure. Only enable it when independently attested process/network/filesystem/credentials controls are supplied by a trusted host verifier and separately approved, or when proven tool-free containment is available. The proposed native mode in the Live Pilot may become an additional path only after its required evidence and separate batch integration approval; do not relax current gates. The existing refusal-only adapter remains the default.
- Avoid exposing the actual target repository or `apatch` to the model process. Preserve process cleanup/timeout diagnostics and the distinction between a completed model result and unknown external effects.
- Require explicit operator authorization for a disposable live canary; draft development tests use injected fake transports only.

## Verification inventory (to author, not to run in DEVELOP)

| Fixture | Expected result |
| --- | --- |
| `test_luna_sol_aliases_are_verified_configuration` | No model self-selection or silent fallback |
| `test_unknown_entitlement_and_isolation_refuse_spawn` | No coding process on unverified evidence |
| `test_workspace_scope_and_output_boundaries` | Fake transport receives only intended archive |
| `test_timeout_cleanup_and_usage_remain_explicit` | No false success or fabricated tokens |
| Existing Codex executor/probe regression tests | Refusal-only behavior preserved without approval |
