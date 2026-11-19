# MVP01-T09 — Run one task with bounded corrections and CLI status (Draft Task)

- **Status:** DRAFT — requirements approval PENDING; implementation authorization NOT GRANTED.
- **Workstream:** [`MVP-01`](subspec.md).
- **Task ID:** `MVP01-T09`.
- **Normative requirements:** `MVP01-R01`, `MVP01-R02`, `MVP01-R03`, `MVP01-R04`, `MVP01-R05`, `MVP01-R06`, `MVP01-R07`, `MVP01-R08`.
- **Dependencies:** `MVP01-T02`, `MVP01-T03`, `MVP01-T04`, `MVP01-T05`, `MVP01-T06`, `MVP01-T07`, `MVP01-T08`.
- **Implementation plan:** [task_impl_plan_09_task_loop.md](task_impl_plan_09_task_loop.md).

## Required outcome

Integrate the approved selection, context, executor, ChangeSet validation, apatch workflow and durable evidence behind a single CLI-facing task run with limited corrective attempts.

## Constraints

- On success report actual baseline, changed files, validated ZIP, checks, review requirements and run IDs.
- On failed checks collect bounded diagnostics and retry only within task policy, on the same verified workstream/branch.
- Halt on blocked scope, unknown external effect, exhausted budget or missing authorization without changing SDD acceptance.

## Non-goals

- No multi-task autonomous scheduling, parallelism, implicit Agent Mode escalation or remote publication.

## Acceptance oracles

- **MVP01-T09-A01:** An authorized task executes end-to-end on an isolated fixture with accurate status and evidence.
- **MVP01-T09-A02:** All correction paths remain bounded, crash-safe and gated by verified apatch/SDD state.
