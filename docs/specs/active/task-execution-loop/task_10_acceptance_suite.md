# MVP01-T10 — Verify the MVP-01 integration boundary (Draft Task)

- **Status:** DRAFT — requirements approval PENDING; implementation authorization NOT GRANTED.
- **Workstream:** [`MVP-01`](subspec.md).
- **Task ID:** `MVP01-T10`.
- **Normative requirements:** `MVP01-R01`, `MVP01-R04`, `MVP01-R06`, `MVP01-R07`, `MVP01-R08`.
- **Dependencies:** `MVP01-T09`.
- **Implementation plan:** [task_impl_plan_10_acceptance_suite.md](task_impl_plan_10_acceptance_suite.md).

## Required outcome

Produce an executable acceptance suite for MVP-01 on a disposable repository, including successful single-task implementation, rejected edits, failed checks and crash recovery, with a truthful summary for developer review.

## Constraints

- Map every sub-spec acceptance oracle to a named test or explicitly outstanding manual evidence.
- Never treat mocked CLI/apatch output as proof of live product capability.
- The report distinguishes verified implementation facts, missing evidence and developer acceptance.

## Non-goals

- No new product feature scope, automatic approval, or unattended remote Git publishing.

## Acceptance oracles

- **MVP01-T10-A01:** Every `MVP01-A01`–`MVP01-A06` has a deterministic test and/or identified manual gate with observed evidence.
- **MVP01-T10-A02:** The final report explicitly identifies still-unapproved features, unavailable live checks and acceptance ownership.
