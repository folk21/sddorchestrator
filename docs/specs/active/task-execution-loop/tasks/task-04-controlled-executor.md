# MVP01-T04 — Implement a verified Codex CLI controlled route (Draft Task)

- **Workstream:** `mvp-01-task-loop` / `MVP-01`.
- **Task ID:** `MVP01-T04`.
- **Status:** DRAFT; not selected.
- **Requirements approval:** PENDING; no coding authorization.
- **Dependencies:** MVP01-T01, MVP01-T03.
- **Normative sub-spec:** [MVP-01](../subspec.md).
- **Individual plan:** [Implementation plan](../implementation_plans/task-04-controlled-executor.md).

## Scope and observable result

A process adapter that emits typed PATCH/NEEDS_CONTEXT/BLOCKED outcomes or reports an unsupported safe mode.

## Requirement links

`MVP01-R03`, `MVP01-R02`.

## Required behavior and boundaries

Single CLI model request with bounded content and structured result, only if strict isolation is proven.

The following are mandatory task-specific outcomes:
- No direct OpenAI API or homemade OAuth; existing ChatGPT CLI login only.
- Strict no-tool/read-only distinction; no writes or arbitrary workspace traversal.
- Timeout, cancellation, bounded output, missing fields, usage accuracy/unknown.

## Out of scope

- Agent Mode or privileged fallback.
- Automatic Git, network or apatch mutations.

## Task acceptance oracles

- **MVP01-T04-A01:** Structured outcomes and process errors are distinguishable in a reproducible fixture.
- **MVP01-T04-A02:** Without enforceable tool isolation the executor is unavailable, never silently run in agent mode.

## Authorization

This task and its proposed plan are available for developer review only. Neither task selection nor implementation permission is implied by the existence of this file.
