---
type: GEN_CODE
title: MVP02-EF-T03 — Fail-Closed Executor Selection (Advisory)
description: Define deterministic selection that refuses unverified privilege or model requests.
area: CODE
runType: DEVELOP
---
# MVP02-EF-T03 — Fail-Closed Executor Selection (Advisory)

- **Normative task:** [MVP02-EF-T03](subspec.md#mvp02-ef-t03).

## Implementation design and file scope

**Inspect:** `mo_models/{api.py,contract.md}`, `mo_orchestration/{api.py,contract.md}`, `mo_sdd/{api.py,contract.md}` and `bootstrap.py` for composition boundaries only. **Propose:** `src/sddorchestrator/mo_models/registry.py`, selected public DTOs/contracts and `tests/test_executor_selection.py`.

### Selection outline

Maintain an explicit trusted plugin registry constructed by the application, initially only `codex_cli`. Selection accepts a separate verified SDD/operator authorization decision, a requested model and execution mode, and fresh installation-bound capabilities; it does not derive privileges from the model reply. Reject an unregistered ID, stale or ambiguous installation, unknown model support, and any mode without independently verified safety. Never retry via direct API, agent mode or a different plugin.

`CONTROLLED_PROPOSAL` continues to refuse live execution without proven tool denial. Selection results contain a bounded refusal code; do not turn a selected plugin into an automatic `execute()` call or expose a live `task run` command in this task.

### Test inventory

| Candidate test | Expected observation |
| --- | --- |
| `tests/test_executor_selection.py::test_unknown_plugin_is_refused` | No dynamic loading or fallback |
| `::test_unapproved_task_is_refused_before_execution` | Missing external authorization blocks selection |
| `::test_stale_probe_and_unverified_model_are_refused` | No capabilities reused across changed versions |
| `::test_controlled_mode_remains_blocked_without_proof` | Read-only sandbox is not tool-free proof |
| `::test_registry_never_invokes_agent_or_api_fallback` | No privilege escalation or model call |
