# SDD Engineering History (Non-normative)

This is an append-only chronological summary of meaningful specification decisions, accepted changes, and retired designs. It is **not** a source of active requirements, a patch registry, a run log, or a replacement for Git history. Current normative requirements are in [`../umbrella_spec_sddorchestrator.md`](../umbrella_spec_sddorchestrator.md) and the selected workstream under `../active/`.

## 2026-11-18 — Bootstrap design and first workstream draft

- **Scope:** `MVP-01`, `mvp-01-task-loop`.
- **Previous position:** The starter scaffold contained one monolithic sub-spec draft and a high-level workstream plan at `active/subspecs/`; individual tasks were only an unapproved outline.
- **Decision now proposed for developer approval:** Each active sub-spec has its own `active/<scope-name>/` directory, and each bounded Task has a separate requirements document and individual implementation plan. A current workstream integration plan remains for cross-task dependencies. This is a documentation reorganization, not a change in implementation authorization or task acceptance.
- **Reason:** The orchestrator must select exactly one task and its matching plan without loading unrelated tasks, while retaining stable requirement references and an auditable SDD checkpoint.
- **Historical source:** [`superseded/2026-11-18-task-execution-loop/`](superseded/2026-11-18-task-execution-loop/) preserves the previous DRAFT sub-spec and outline, non-normatively.
- **Current source:** [`../active/task-execution-loop/subspec.md`](../active/task-execution-loop/subspec.md), [`../active/task-execution-loop/implementation_plan.md`](../active/task-execution-loop/implementation_plan.md), and [`../AGENTS.md`](../AGENTS.md).
- **Authorization/acceptance:** Still PENDING / NOT GRANTED / PENDING. No feature has been accepted.

Future records should link stable requirement/task IDs, explain material decisions and their rationale, and point to current contracts; do not append raw diffs, ChatGPT conversations or generated PATCH ZIPs.
