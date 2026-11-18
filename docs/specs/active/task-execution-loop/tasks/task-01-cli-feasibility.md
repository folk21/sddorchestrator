# MVP01-T01 — Verify CLI capabilities and apatch contracts (Draft Task)

- **Workstream:** `mvp-01-task-loop` / `MVP-01`.
- **Task ID:** `MVP01-T01`.
- **Status:** DRAFT; not selected.
- **Requirements approval:** PENDING; no coding authorization.
- **Dependencies:** None.
- **Normative sub-spec:** [MVP-01](../subspec.md).
- **Individual plan:** [Implementation plan](../implementation_plans/task-01-cli-feasibility.md).

## Scope and observable result

A versioned, evidence-backed decision on the supported Codex CLI execution mode, structured output format, and installed apatch ZIP/lifecycle integration.

## Requirement links

`MVP01-R03`, `MVP01-R05`, `MVP01-R06`.

## Required behavior and boundaries

Research and contract decision only; no model invocation in production and no repository-code implementation.

The following are mandatory task-specific outcomes:
- Codex CLI identification, login/model availability, output-format and sandbox capabilities.
- Proof or explicit rejection of tool-free Controlled Mode; read-only must not be mistaken for no-tools.
- apatch help/STS, ZIP metadata, registry, FMT/CHK/REV behavior, failure and follow-up conditions.

## Out of scope

- Implement a coding agent or runtime integration.
- Copy source or bypass app/tool safety gates.

## Task acceptance oracles

- **MVP01-T01-A01:** The supported CLI and apatch contracts are documented with observed version-scoped evidence, not guessed.
- **MVP01-T01-A02:** If strict no-tools execution cannot be proved, Controlled Mode is marked blocked and the next task needs a developer decision.

## Authorization

This task and its proposed plan are available for developer review only. Neither task selection nor implementation permission is implied by the existence of this file.
