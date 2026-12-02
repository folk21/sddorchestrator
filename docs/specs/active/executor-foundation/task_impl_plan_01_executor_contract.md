---
type: GEN_CODE
title: MVP02-EF-T01 — Executor Plugin Contract (Advisory)
description: Define plugin DTOs at a single public boundary without enabling live execution.
area: CODE
runType: DEVELOP
---
# MVP02-EF-T01 — Executor Plugin Contract (Advisory)

- **Normative task:** [MVP02-EF-T01](subspec.md#mvp02-ef-t01).

## Implementation design and file scope

**Inspect:** `src/sddorchestrator/mo_models/{api.py,contract.md,codec.py,codex_cli.py}` and `src/sddorchestrator/mo_context/{api.py,contract.md}`. Inspect `mo_orchestration/api.py` for the model protocol consumer only. **Propose:** `src/sddorchestrator/mo_models/{api.py,contract.md,plugins.py}` and `tests/test_executor_plugins.py`.

### Suggested public shapes

Use an immutable `ExecutorIdentity` containing the plugin ID and verified executable identity, an explicit `CapabilityState` (`SUPPORTED`, `UNSUPPORTED`, `UNKNOWN`), and a version-bound `ExecutorCapabilities` with mode/structured-output/usage/model evidence. Define `ExecutorPlugin(Protocol)` with `probe` and `execute` while retaining `ModelExecutorProtocol` and the existing `ModelRequest`/`ModelResult` wire-compatible behavior. Keep unknown values out of boolean truthiness and avoid defaulting missing telemetry to zero.

### Integration outline

Keep plugin configuration from trusted code composition, not model replies or repository-discovered modules. Do not add an alternate Codex process-launch path. Preserve the existing `TOOL_FREE_ISOLATION_UNVERIFIED` refusal. Avoid import cycles and new top-level module directories until public ownership requires one.

### Test inventory

| Candidate test | Expected observation |
| --- | --- |
| `tests/test_executor_plugins.py::test_protocol_fake_preserves_request_and_result` | Identity, context, model and budgets survive an injectable fake |
| `::test_unknown_capability_never_becomes_supported` | No implicit success when evidence is absent |
| `::test_terminal_results_remain_distinct` | Completed, blocked, failed, timeout and cancelled stay distinct |
| `tests/test_codex_executor.py` regression inventory | Existing blocked Codex adapter still never spawns a process |
