# MVP01-T01 — Verify local Codex CLI and apatch contracts (Approved Task)

- **Status:** APPROVED on 2026-11-19; execution authorization GRANTED for bounded feasibility research; acceptance PENDING.
- **Workstream:** [`MVP-01`](subspec.md).
- **Task ID:** `MVP01-T01`.
- **Normative requirements:** `MVP01-R03`, `MVP01-R05`, `MVP01-R06`.
- **Dependencies:** None.
- **Implementation plan:** [task_impl_plan_01_cli_feasibility.md](task_impl_plan_01_cli_feasibility.md).

## Required outcome

Produce a version-scoped decision record for invoking the installed Codex CLI and `apatch` safely. Determine whether a **tool-free** controlled invocation is actually enforceable, how structured replies/usage are exposed, and which `apatch` commands, follow-up rules and registry constraints the installed tool accepts.

## Constraints

- The decision is based on observed local help/output or inspected installed source, with command/version and sanitized evidence.
- Record the difference between read-only workspace permissions and a genuine prohibition on all tools.
- If strict controlled execution cannot be demonstrated, mark that mode unsupported and request a developer decision rather than invoking a privileged agent.

## Non-goals

- Do not build an executor, vendor tools, modify `apatch`, or run production coding tasks.
- Do not publish Git changes or expose authentication tokens.

## Acceptance oracles

- **MVP01-T01-A01:** A versioned compatibility matrix covers structured output, tool policy, model availability, usage, `apatch` ZIP/STS/FMT/CHK/REV/follow-up behavior.
- **MVP01-T01-A02:** An unsupported or ambiguous no-tools mechanism results in a recorded `BLOCKED` decision, not a claim of strict Controlled Mode.
