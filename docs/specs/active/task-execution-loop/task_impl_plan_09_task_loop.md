---
type: GEN_CODE
title: MVP01-T09 — Task Implementation Plan (Draft)
description: Advisory technical plan and test inventory for MVP01-T09.
area: CODE
runType: DEVELOP
---
# MVP01-T09 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Normative task:** [MVP01-T09](subspec.md#mvp01-t09).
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

Only the final acceptance task may run canonical `CHK`; its success is not developer acceptance. Persist operation intent before calling external effects. Retry a model response or create a **new** correction ZIP only when its `apatch STS`/branch/base have been reconciled.

### Execution sequence

1. Load one selected and authorized task/plan from `m_sdd`; bind source SHA, project lock, deadline and per-task budgets.
2. Resolve bounded context and call approved tool-free executor. `NEEDS_CONTEXT` loops through allowlisted bounded Context Resolver; `BLOCKED` exits without patching.
3. Validate edits via `m_changes` and stage/verify ZIP via `m_handoff`.
4. Invoke permitted local `apatch` operations, persist observed checks and status, and inspect failures before proceeding.
5. For a fixable check failure, send only classified error, changed file context and task/plan to the executor. Limit total attempts and maintain baseline/branch provenance; otherwise stop for developer review.
6. Expose an independent `context export` operator CLI action using `m_context` to write an inspectable compact concatenated snapshot **without** invoking Codex CLI or any other provider, modifying the source, or claiming approval. Preserve the same pinned task, area and read-scope validations.
7. Export report containing run ID, status, remaining gates and evidence paths; no automatic SDD acceptance or remote publication.

### Test inventory

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_task_loop.py::test_one_task_successful_local_path` | `A01`: validated changes + reports without fake acceptance |
| `::test_needs_context_requests_are_limited` | `A02`: bounded additional context |
| `::test_check_failure_uses_new_correction_zip` | `A02`: no duplicate APL; observed STS first |
| `::test_attempt_budget_exhaustion_blocks` | `A02`: no infinite LLM loops |
| `::test_interrupt_and_unknown_external_result_recover` | `A02`: no blind reapplication |
| `::test_draft_task_and_remote_ops_are_denied` | `A02`: developer and publication gates |
| `::test_manual_context_export_does_not_invoke_model` | `A02`: offline preview uses the same restricted snapshot |

Prepare fake external executors and disposable Git fixtures; defer architecture, module and full canonical checks to T11. Live smoke is opt-in; never invoke unapproved model or remote Git effects.

## Proposed v2 cost-aware routing and bounded repair (inactive)

A future approved orchestration revision should compose deterministic steps:
validate the selected task and complexity; resolve a verified executor profile;
choose scoped module context; probe the installed CLI and its permitted mode;
request a bounded candidate; independently validate `ChangeSet`; perform only
explicitly approved candidate checks; and hand off to the existing external
`apatch` workflow. Keep manual `context export` provider-independent and
available even when the Codex plugin is blocked. Defaults: one worker attempt
plus at most one same-profile repair; an escalation to Sol is separately
budgeted and authorized, not an automatic response to a nonzero exit code.
Inspect `apatch STS` before any retry with possible side effects. Model-supplied
code cannot change the execution policy or task complexity. New tests should
exercise normal->Luna/high->Sol decisions, missing model entitlement,
independent full-context calls versus confirmed session continuation,
quota exhaustion, risk-raised checks and no unauthorized remote operations.

## Deferred execution rule

Write the tests listed above as real deterministic assertions during this DEVELOP task,
but do **not** execute, debug or tune them to implementation results. Do not run
`run-tests.sh`, pytest, unittest or canonical `apatch CHK`; the final GEN_TESTS
task MVP01-T11 owns verification. When a prerequisite cannot be established
without an executable local feasibility probe, record it as BLOCKED and request
explicit authorization for that bounded research probe (not a test-suite run).
