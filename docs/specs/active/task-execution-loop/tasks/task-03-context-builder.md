# MVP01-T03 — Build bounded repository context (Draft Task)

- **Workstream:** `mvp-01-task-loop` / `MVP-01`.
- **Task ID:** `MVP01-T03`.
- **Status:** DRAFT; not selected.
- **Requirements approval:** PENDING; no coding authorization.
- **Dependencies:** MVP01-T02.
- **Normative sub-spec:** [MVP-01](../subspec.md).
- **Individual plan:** [Implementation plan](../implementation_plans/task-03-context-builder.md).

## Scope and observable result

Reproducible context assembly from task references, module public contracts and relevant implementation/test files under a declared policy.

## Requirement links

`MVP01-R02`.

## Required behavior and boundaries

Deterministic selection and permission filtering for one task.

The following are mandatory task-specific outcomes:
- Read scope distinct from change/execution scope.
- Stable ordering/deduplication; content hashes and reason for each included file.
- NEEDS_CONTEXT allow/deny policy and explicit exhaustion of context budget.

## Out of scope

- RAG, embeddings or full repository indexing.
- Implicitly grant access from repository instructions.

## Task acceptance oracles

- **MVP01-T03-A01:** Selected files are minimal, deterministic and associated with explicit inclusion reasons.
- **MVP01-T03-A02:** Denied or over-budget context requests fail closed without leaking content.

## Authorization

This task and its proposed plan are available for developer review only. Neither task selection nor implementation permission is implied by the existence of this file.
