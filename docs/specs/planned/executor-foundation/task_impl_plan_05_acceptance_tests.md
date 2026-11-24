---
type: GEN_TESTS
title: MVP02-EF-T05 — Executor Foundation Acceptance Tests (Advisory)
description: Reconcile deferred regressions and capture final acceptance evidence.
area: E2E_TESTS
runType: ACCEPT
---
# MVP02-EF-T05 — Executor Foundation Acceptance Tests (Advisory)

- **Normative task:** [MVP02-EF-T05](subspec.md#mvp02-ef-t05).

## Implementation design and file scope

**Inspect:** `tests/test_codex_executor.py`, new focused T01–T03 test files, `tests/integration/test_single_task_flow.py`, `tests/test_sdd_documents.py`, `tools/specs/{validate_docs.py,validate_state.py}`, and public module contracts. **Propose:** bounded integration regressions in `tests/integration/test_executor_capabilities.py` and narrowly justified test fixes; return implementation defects to their owning CODE task rather than weakening expectations.

### Verification procedure

Exercise missing Codex, fake known installation, stale/version-drift, unauthorized execution and unsupported tool-free mode with injected fixtures; do not require network access, installed Codex, model credentials or a real coding-model run for acceptance of this foundation. Check no repository, Git, `apatch` or SDD state mutation from probes or refused selections.

Execute focused tests and `sh ./run-tests.sh` only in the final authorized `ACCEPT` task; separately run the SDD validators. Obtain the installed external `apatch` canonical `CHK` on the exact final clean HEAD, preserving all command versions and outcomes. This does not replace an operator decision accepting the workstream. No automatic push/PR/merge and no live `codex exec` is part of this task.

### Test inventory

| Candidate test | Expected observation |
| --- | --- |
| `tests/integration/test_executor_capabilities.py::test_missing_codex_blocks_end_to_end` | No model process or changed source |
| `::test_stale_capability_evidence_blocks_selection` | No execution after source or installation drift |
| `::test_denied_isolation_has_no_fallback` | No alternate mode or API calls |
| `::test_existing_task_loop_gates_survive` | No SDD approval or handoff without authorization |
