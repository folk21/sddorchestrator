# MVP01-T05 — Normalize and validate a base-bound ChangeSet (Draft Task)

- **Workstream:** `mvp-01-task-loop` / `MVP-01`.
- **Task ID:** `MVP01-T05`.
- **Status:** DRAFT; not selected.
- **Requirements approval:** PENDING; no coding authorization.
- **Dependencies:** MVP01-T01.
- **Normative sub-spec:** [MVP-01](../subspec.md).
- **Individual plan:** [Implementation plan](../implementation_plans/task-05-change-validation.md).

## Scope and observable result

Normalized safe additions, edits and deletions tied to explicit base-content identity.

## Requirement links

`MVP01-R04`.

## Required behavior and boundaries

Pure transformation and safety validation of candidate file edits.

The following are mandatory task-specific outcomes:
- Exact base contents/hash matching; no fuzzy hunks.
- Reject absolute/traversal paths, symlinks, binary/runtime secrets and .git/.apatch.
- Detect duplicate path conflicts, edit/delete overlap and scope expansion.

## Out of scope

- Directly commit or publish Git changes.
- Trust model-declared success or filenames.

## Task acceptance oracles

- **MVP01-T05-A01:** Invalid or stale changes are rejected without touching the target repo.
- **MVP01-T05-A02:** Every accepted change is bound to the verified base and allowed change scope.

## Authorization

This task and its proposed plan are available for developer review only. Neither task selection nor implementation permission is implied by the existence of this file.
