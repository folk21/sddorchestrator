# MVP01-T07 — Coordinate local apatch execution and recovery (Draft Task)

- **Status:** DRAFT — requirements approval PENDING; implementation authorization NOT GRANTED.
- **Workstream:** [`MVP-01`](subspec.md).
- **Task ID:** `MVP01-T07`.
- **Normative requirements:** `MVP01-R06`.
- **Dependencies:** `MVP01-T01`, `MVP01-T06`.
- **Implementation plan:** [task_impl_plan_07_apatch_recovery.md](task_impl_plan_07_apatch_recovery.md).

## Required outcome

Drive only approved local `apatch` operations, record observed stage results and safely recover after interrupted or failed checks without applying the same ZIP twice.

## Constraints

- Distinguish new-branch and existing-branch follow-up flows using live `STS` and branch identity.
- Never infer success from process exit alone when the external state is unknown.
- Keep remote publish/PR/merge disabled by default and never bypass apatch gates with raw Git commands.

## Non-goals

- No reimplementation of Git/apply/check logic; no unattended remote publication.

## Acceptance oracles

- **MVP01-T07-A01:** A clean local handoff uses validated operation ordering and records observed stage transitions.
- **MVP01-T07-A02:** Failed/unknown steps are reconciled by `STS` and cannot trigger blind replay or unauthorized publication.
