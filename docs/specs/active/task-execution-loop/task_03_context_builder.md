# MVP01-T03 — Assemble bounded task-scoped model context (Draft Task)

- **Status:** DRAFT — requirements approval PENDING; implementation authorization NOT GRANTED.
- **Workstream:** [`MVP-01`](subspec.md).
- **Task ID:** `MVP01-T03`.
- **Normative requirements:** `MVP01-R02`.
- **Dependencies:** `MVP01-T02`.
- **Implementation plan:** [task_impl_plan_03_context_builder.md](task_impl_plan_03_context_builder.md).

## Required outcome

Build reproducible, budgeted context from exactly the selected task/plan, applicable repository rules and minimal necessary public contracts, source code and tests. Support a bounded request for additional context through the orchestrator.

## Constraints

- Enforce separate read, change and execution scopes; never equate a readable path with an editable one.
- Provide stable ordering, content hashes and reasons for each included file.
- Refuse secret/protected/symlink paths, stale source revisions and oversized critical context without silent truncation.

## Non-goals

- No embeddings, RAG index, broad recursive repository dump or direct model filesystem tool.

## Acceptance oracles

- **MVP01-T03-A01:** Identical task revision and rules produce a stable, auditable ordered context manifest within the configured budget.
- **MVP01-T03-A02:** Denied, stale, cyclic/symlinked and over-budget requests fail closed with actionable diagnostics.
