# MVP01-T09 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Task requirements:** [task_09_task_loop.md](task_09_task_loop.md).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T09-A01`, `MVP01-T09-A02`.

## Implementation design and file scope

### Integration files

**Inspect:** `m_cli/{api.py,contract.md,runner.py}`, `bootstrap.py`, actual public contracts of `m_sdd`, `m_context`, `m_models`, `m_changes`, `m_handoff`, `m_apatch`, `m_storage`. **Propose:** `src/sddorchestrator/m_orchestration/{api.py,contract.md,runner.py,states.py}` and CLI wiring in the existing `m_cli` implementation, plus `tests/test_task_loop.py`. Do not put worker logic in `bootstrap.py`.

### Deterministic state sketch

```text
SELECTED -> CONTEXT_READY -> MODEL_RESULT -> CHANGESET_VALIDATED
         -> ZIP_READY -> APATCH_PENDING -> CHECKED -> REVIEW_REQUIRED
Any stage -> BLOCKED / INTERRUPTED / UNKNOWN (never implicit ACCEPTED)
```

A successful `CHK` may permit subsequent authorized stages, but is not developer acceptance. Persist operation intent before calling external effects. Retry a model response or create a **new** correction ZIP only when its `apatch STS`/branch/base have been reconciled.

### Execution sequence

1. Load one selected and authorized task/plan from `m_sdd`; bind source SHA, project lock, deadline and per-task budgets.
2. Resolve bounded context and call approved tool-free executor. `NEEDS_CONTEXT` loops through allowlisted bounded Context Resolver; `BLOCKED` exits without patching.
3. Validate edits via `m_changes` and stage/verify ZIP via `m_handoff`.
4. Invoke permitted local `apatch` operations, persist observed checks and status, and inspect failures before proceeding.
5. For a fixable check failure, send only classified error, changed file context and task/plan to the executor. Limit total attempts and maintain baseline/branch provenance; otherwise stop for developer review.
6. Export report containing run ID, status, remaining gates and evidence paths; no automatic SDD acceptance or remote publication.

### Test inventory

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_task_loop.py::test_one_task_successful_local_path` | `A01`: validated changes + reports without fake acceptance |
| `::test_needs_context_requests_are_limited` | `A02`: bounded additional context |
| `::test_check_failure_uses_new_correction_zip` | `A02`: no duplicate APL; observed STS first |
| `::test_attempt_budget_exhaustion_blocks` | `A02`: no infinite LLM loops |
| `::test_interrupt_and_unknown_external_result_recover` | `A02`: no blind reapplication |
| `::test_draft_task_and_remote_ops_are_denied` | `A02`: developer and publication gates |

Use fake external executors + disposable Git fixture. Run architectural, module and full canonical checks. Live smoke is opt-in; do not call unapproved model or remote Git workflows in tests.
