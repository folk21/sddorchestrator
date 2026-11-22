---
type: GEN_CODE
title: MVP01-T09 — Task Implementation Plan (Advisory)
description: Advisory technical plan and test inventory for MVP01-T09.
area: CODE
runType: DEVELOP
---
# MVP01-T09 — Task Implementation Plan (Advisory)

- **Normative task:** [MVP01-T09](subspec.md#mvp01-t09).

## Implementation design and file scope

### Integration files

**Inspect:** `mo_cli/{api.py,contract.md,runner.py}`, `bootstrap.py`, actual public contracts of `mo_sdd`, `mo_context`, `mo_models`, `mo_changes`, `mo_handoff`, `mo_apatch`, `mo_storage`. **Propose:** `src/sddorchestrator/mo_orchestration/{api.py,contract.md,runner.py,states.py}` and CLI wiring in the existing `mo_cli` implementation, plus `tests/test_task_loop.py`. Do not put worker logic in `bootstrap.py`.

### Deterministic state sketch

```text
SELECTED -> CONTEXT_READY -> MODEL_RESULT -> CHANGESET_VALIDATED
         -> ZIP_READY -> APATCH_PENDING -> CHECKED -> REVIEW_REQUIRED
Any stage -> BLOCKED / INTERRUPTED / UNKNOWN (never implicit ACCEPTED)
```

In the runner, persist operation intent before each external call and compare a new `apatch STS` with the pinned branch/base before choosing any correction ZIP. The applicable check and acceptance gates come from [T09](subspec.md#mvp01-t09) and the workstream policy.

### Execution sequence

1. Load one selected and authorized task/plan from `mo_sdd`; bind source SHA, project lock, deadline and per-task budgets.
2. Resolve bounded context and call approved tool-free executor. `NEEDS_CONTEXT` loops through allowlisted bounded Context Resolver; `BLOCKED` exits without patching.
3. Validate edits via `mo_changes` and stage/verify ZIP via `mo_handoff`.
4. Invoke permitted local `apatch` operations, persist observed checks and status, and inspect failures before proceeding.
5. For a fixable check failure, send only classified error, changed file context and task/plan to the executor. Limit total attempts and maintain baseline/branch provenance; otherwise stop for developer review.
6. Expose an independent `context export` operator CLI action using `mo_context` to write an inspectable compact concatenated snapshot **without** invoking Codex CLI or any other provider, modifying the source, or claiming approval. Preserve the same pinned task, area and read-scope validations.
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

Implement fake executor and `apatch` ports in disposable local Git fixtures; assert which external operations were observed, attempted or omitted.

**Recorded implementation evidence:** [T09 task loop evidence](implementation_evidence.md#t09-task-loop-evidence).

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
