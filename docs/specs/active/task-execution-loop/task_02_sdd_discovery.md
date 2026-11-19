# MVP01-T02 — Select and validate one SDD task (Draft Task)

- **Status:** DRAFT — requirements approval PENDING; implementation authorization NOT GRANTED.
- **Workstream:** [`MVP-01`](subspec.md).
- **Task ID:** `MVP01-T02`.
- **Normative requirements:** `MVP01-R01`, `MVP01-R08`.
- **Dependencies:** `MVP01-T01`.
- **Implementation plan:** [task_impl_plan_02_sdd_discovery.md](task_impl_plan_02_sdd_discovery.md).

## Required outcome

Resolve the active `STATE.json` workstream and a single selected task to a stable, read-only task identity, exact task/plan pair, requirement links, dependency status and verified source Git identity.

## Constraints

- Accept only a task file inside the selected active workstream with its uniquely named sibling plan.
- Reject missing/ambiguous pointers, conflicting task IDs, incomplete prerequisites and an unapproved execution gate.
- Never read other task files as routine context; separate deliberate design selection from permission to execute.

## Non-goals

- No automatic task selection, approval, Git mutation, model call or archive scanning.

## Acceptance oracles

- **MVP01-T02-A01:** Valid developer-authorized selection resolves to exactly one canonical task and matching plan at one Git revision.
- **MVP01-T02-A02:** Malformed, cross-workstream, unauthorized or unmatched selection fails closed without reading unrelated tasks.
