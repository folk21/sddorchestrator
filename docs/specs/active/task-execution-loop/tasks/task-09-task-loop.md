# MVP01-T09 — Coordinate one task, checks and bounded correction (Draft Task)

- **Workstream:** `mvp-01-task-loop` / `MVP-01`.
- **Task ID:** `MVP01-T09`.
- **Status:** DRAFT; not selected.
- **Requirements approval:** PENDING; no coding authorization.
- **Dependencies:** MVP01-T02, MVP01-T03, MVP01-T04, MVP01-T05, MVP01-T06, MVP01-T07, MVP01-T08.
- **Normative sub-spec:** [MVP-01](../subspec.md).
- **Individual plan:** [Implementation plan](../implementation_plans/task-09-task-loop.md).

## Scope and observable result

One eligible task can be executed, validated and inspected with a bounded local correction loop and no unauthorized publication.

## Requirement links

`MVP01-R01`, `MVP01-R02`, `MVP01-R03`, `MVP01-R04`, `MVP01-R05`, `MVP01-R06`, `MVP01-R07`, `MVP01-R08`.

## Required behavior and boundaries

Integrate approved components into one CLI-facing single-task lifecycle.

The following are mandatory task-specific outcomes:
- Recovery reconciles apatch STS and confirms branch/patch identities.
- Limit attempts, context requests, elapsed time and log size.
- No SDD acceptance or unapproved Git state advance.

## Out of scope

- Multi-task autonomous batching or multi-project scheduling.
- Silent controlled-to-agent fallback or push/merge.

## Task acceptance oracles

- **MVP01-T09-A01:** A verified demonstration changes permitted source code and gives a truthful CLI report.
- **MVP01-T09-A02:** Failures and retries stay within configured policy and SDD checkpoint remains gated.

## Authorization

This task and its proposed plan are available for developer review only. Neither task selection nor implementation permission is implied by the existence of this file.
