# MVP01-T02 — Read and validate one selected SDD task (Draft Task)

- **Workstream:** `mvp-01-task-loop` / `MVP-01`.
- **Task ID:** `MVP01-T02`.
- **Status:** DRAFT; not selected.
- **Requirements approval:** PENDING; no coding authorization.
- **Dependencies:** MVP01-T01.
- **Normative sub-spec:** [MVP-01](../subspec.md).
- **Individual plan:** [Implementation plan](../implementation_plans/task-02-sdd-discovery.md).

## Scope and observable result

A validated immutable task selection containing exact workstream/task/plan identities, requirement references, dependency status and source SHA.

## Requirement links

`MVP01-R01`, `MVP01-R08`.

## Required behavior and boundaries

Deterministic task and plan reading; no LLM or Git mutations.

The following are mandatory task-specific outcomes:
- Canonical active scope directory and STATE.json selected task pointer.
- Matching task and plan stems; allowed scope and developer authorization separate from selection.
- Missing, duplicated, malformed, archive or cross-workstream pointers rejected.

## Out of scope

- Automatically select or approve draft tasks.
- Load unrelated task plans during execution.

## Task acceptance oracles

- **MVP01-T02-A01:** Task selection is precise and rejects unauthorized or malformed states.
- **MVP01-T02-A02:** Only the selected task and matching individual plan are read by the execution interface.

## Authorization

This task and its proposed plan are available for developer review only. Neither task selection nor implementation permission is implied by the existence of this file.
