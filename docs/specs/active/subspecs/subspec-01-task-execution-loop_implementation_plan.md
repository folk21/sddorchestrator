# MVP-01 — Task Execution Loop Implementation Plan (Draft)

- **Status:** DRAFT — high-level preparation only.
- **Requirements approval:** PENDING.
- **Implementation authorization:** NOT GRANTED.
- **Acceptance:** PENDING.
- **Normative spec:** [MVP-01 draft sub-spec](subspec-01-task-execution-loop.md).

## Context and prerequisites

The initial scaffold supplies a typed CLI/project inspector, structured event sink, SDD checkpoint schemas, and tests. It **does not implement** task orchestration, Codex interaction, ZIP handoff, SQLite, checks, or scheduling.

Before selecting an implementation task, confirm the installed `apatch` and Codex CLI contracts, including failure recovery, tool isolation, structured outputs, and available usage telemetry. Requirements whose feasibility is not verified remain blocked design decisions, not presumed capabilities.

## Suggested task decomposition for later approval

1. Confirm task/task-plan document conventions and repository context policy.
2. Prototype and verify the strict controlled execution boundary against the installed CLI; select the safe output format.
3. Design the typed change set and exact patch validation boundary.
4. Define and test `apatch` external handoff, check evidence, and recovery transitions.
5. Add durable run state, bounded structured events, and result inspection.
6. Exercise one end-to-end task with negative/security scenarios and explicit acceptance gates.

The items above are **not selected or authorized tasks**. A selected task must get `active/tasks/<task-id>/task.md` and `task-plan.md` including public contracts, affected modules, exact checks, and acceptance evidence before implementation.

## Current module boundaries

- Existing: `m_cli`, `m_project`, `m_logging` (bootstrap only).
- Not yet created: context, executors, changes, `apatch` adapter, durable state, artifacts, checks, and orchestration modules. Introduce them only when the relevant approved task needs them.

## Verification approach

Preserve the existing architecture tests. Add contract-first positive, negative, and interrupted-run tests for each selected slice. Run the canonical read-only checks before claiming verified behavior. There is currently no claim of MVP-01 implementation or acceptance.
