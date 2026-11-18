# MVP01-T07 — Control local apatch lifecycle and recovery (Draft Task)

- **Workstream:** `mvp-01-task-loop` / `MVP-01`.
- **Task ID:** `MVP01-T07`.
- **Status:** DRAFT; not selected.
- **Requirements approval:** PENDING; no coding authorization.
- **Dependencies:** MVP01-T01, MVP01-T06.
- **Normative sub-spec:** [MVP-01](../subspec.md).
- **Individual plan:** [Implementation plan](../implementation_plans/task-07-apatch-recovery.md).

## Scope and observable result

A local-only apatch adapter that distinguishes successful stages, failures, interrupted/unknown effects and safe continuation.

## Requirement links

`MVP01-R06`.

## Required behavior and boundaries

Operator-authorized local subprocess integration and truthful recovery.

The following are mandatory task-specific outcomes:
- Correct ordering APL before BRN, then configured FMT and read-only CHK.
- On failure inspect STS; never reapply the same ZIP after confirmed APL.
- Follow-up ZIP on verified unfinished branch; remote steps forbidden by default.

## Out of scope

- Independent Git implementation duplicating apatch.
- Automatic PSH/PR/MRG/SYN without explicit policy.

## Task acceptance oracles

- **MVP01-T07-A01:** The adapter reports real stage outcomes, not just guessed success from exit codes.
- **MVP01-T07-A02:** A failed or unknown side effect requires STS reconciliation before resume.

## Authorization

This task and its proposed plan are available for developer review only. Neither task selection nor implementation permission is implied by the existence of this file.
