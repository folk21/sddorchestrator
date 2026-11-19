# MVP01-T04 — Invoke tool-restricted Codex and decode structured edits (Draft Task)

- **Status:** DRAFT — requirements approval PENDING; implementation authorization NOT GRANTED.
- **Workstream:** [`MVP-01`](subspec.md).
- **Task ID:** `MVP01-T04`.
- **Normative requirements:** `MVP01-R03`.
- **Dependencies:** `MVP01-T01`, `MVP01-T03`.
- **Implementation plan:** [task_impl_plan_04_controlled_executor.md](task_impl_plan_04_controlled_executor.md).

## Required outcome

Execute one bounded coding request with the installed Codex CLI only if Stage-0 evidence confirms tool-free isolation. Return an explicit `PATCH`, `NEEDS_CONTEXT` or `BLOCKED` result without writing repository files.

## Constraints

- Validate the model response schema, bounded size, timeout and declared base revision.
- Do not claim a read-only agent is a tool-free controlled executor.
- Persist CLI version, model and measured/unknown usage evidence without credentials or raw secrets.

## Non-goals

- No direct OpenAI API, homemade OAuth gateway, shell access granted to the model or automatic agent-mode fallback.

## Acceptance oracles

- **MVP01-T04-A01:** A supported tool-free CLI invocation returns a schema-validated result without modifying source or running model tools.
- **MVP01-T04-A02:** Unsupported capabilities, invalid replies, timeouts or model unavailability yield explicit failure and no changes.
