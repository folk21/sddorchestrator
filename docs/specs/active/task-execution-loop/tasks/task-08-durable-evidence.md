# MVP01-T08 — Persist run state, logs and change evidence (Draft Task)

- **Workstream:** `mvp-01-task-loop` / `MVP-01`.
- **Task ID:** `MVP01-T08`.
- **Status:** DRAFT; not selected.
- **Requirements approval:** PENDING; no coding authorization.
- **Dependencies:** MVP01-T02.
- **Normative sub-spec:** [MVP-01](../subspec.md).
- **Individual plan:** [Implementation plan](../implementation_plans/task-08-durable-evidence.md).

## Scope and observable result

Durable Job/Run/Attempt records with bounded, correlatable logs and a minimal documentation change journal.

## Requirement links

`MVP01-R07`.

## Required behavior and boundaries

SQLite and private artifact persistence for the single-task workflow.

The following are mandatory task-specific outcomes:
- Separate normative Git/SDD/apatch state from local derived status.
- Unknown usage != zero; output truncation and hashes recorded.
- Passwords, raw private prompts and source content absent from ordinary events.

## Out of scope

- Distributed job queues or long-lived server.
- Storing secrets or full sources in SQLite.

## Task acceptance oracles

- **MVP01-T08-A01:** Attempt state survives process restart and can be correlated with actual check outcomes.
- **MVP01-T08-A02:** A basic append-only task change journal can be exported for later docs synchronization.

## Authorization

This task and its proposed plan are available for developer review only. Neither task selection nor implementation permission is implied by the existence of this file.
