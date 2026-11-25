---
type: GEN_CODE
title: MVP02-BT-T07 — Batch Coordination and Retry Plan (Advisory)
description: Sequence authorized tasks and bounded corrective attempts with authoritative recovery gates.
area: CODE
runType: DEVELOP
---
# MVP02-BT-T07 — Batch Coordination and Retry Plan (Advisory)

- **Normative task:** [MVP02-BT-T07](subspec.md#mvp02-bt-t07).

## Source and ownership

**Read:** `mo_orchestration/{api.py,contract.md,runner.py,states.py,approval.py,lock.py}`, `mo_sdd/{api.py,contract.md}`, `mo_context/{api.py,contract.md}`, `mo_models/{api.py,contract.md}`, `mo_changes/{api.py,contract.md}`, `mo_handoff/{api.py,contract.md}`, `mo_apatch/{api.py,contract.md}`, `mo_storage/{api.py,contract.md}`, `tests/test_task_loop.py`. **Candidate CODE changes:** `mo_orchestration` session coordinator, its API/contract and focused tests; dependency modules only through public interfaces.

## Candidate design

- Add a `BatchSessionRequest` with the trusted target root, task authorization, `iterations`, `retryOnFail`, work/retry profile aliases and separate per-request/context/session budgets. Return an immutable per-task outcome and session summary, never an `ACCEPTED` label derived from model output.
- Build a serial loop around the existing injected `TaskLoop` or its smaller trusted steps; avoid a second implementation of ChangeSet/ZIP validation. Before each new task, reconcile pending operations, current branch/HEAD, authorization and prerequisites.
- Allow at most `iterations` distinct selected tasks. Within one task, the first work-profile attempt plus at most `retryOnFail` corrective attempts are separate from bounded `NEEDS_CONTEXT` rounds. Route retry only for independently classified fixable model/validation/check failures and only if the retry profile is verified; never promote a permission failure or `UNKNOWN` into a retry.
- Feed the retry executor the task/plan identity, changed-file scope, current Git identity and bounded normalized diagnostics; revalidate candidate paths and base for each new attempt. No silent prompt widening, test weakening, unapproved executor fallback or automatic stronger-mode permission.
- After confirmed local evidence, advance the operational cursor. Any permitted normative `STATE.json` transition is a distinct controller-owned authorized and externally committed checkpoint step; if blocked, halt rather than dirtying the checkout and running the next task.

## Verification inventory (to author, not to run in DEVELOP)

| Fixture | Expected result |
| --- | --- |
| `test_iterations_count_distinct_tasks_not_retries` | Four-task cap independent of attempts |
| `test_retry_limit_two_additional_attempts` | Third failure terminates with evidence |
| `test_needs_context_budget_separate_from_retry` | No unbounded model calls |
| `test_unknown_apatch_and_unapproved_checkpoint_block` | No task skip, replay or dirty state |
| Existing single-task loop tests | One-task callers remain compatible |
