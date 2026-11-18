# Specification Engineering Guidance

Extends `../../AGENTS.md`. Normative requirements, implementation plans, and execution checkpoints have different roles.

## Requirements and authorization

- The umbrella specification records the product roadmap. Only an explicitly selected and approved sub-spec is implementation-ready.
- Keep the current sub-spec and its linked `<spec_stem>_implementation_plan.md` under `active/subspecs/`; use a separate `active/tasks/<task-id>/task.md` and `task-plan.md` for a selected bounded task.
- Stable, approved requirements belong to the sub-spec; task files narrow their scope, while task plans record implementation decisions, dependency analysis, public contract design, and test inventories.
- Use stable requirement and acceptance identifiers; distinguish requirements approval, implementation authorization, and acceptance. Never infer approval from a generated ZIP, passing tests, or a Git commit.
- All committed SDD documentation must be in English. Developer discussion drafts may be maintained separately outside the repository.

## Task-level context

- Read the active task and its own plan rather than all tasks in the sub-spec. Include only necessary public APIs, module contracts, code, and tests.
- For every new or materially changed module boundary, review public types, expected errors, dependency direction, compatibility, and contract tests before implementation.
- Do not edit another task's requirements or silently relax approved constraints as an implementation convenience.
- Paths in `STATE.json` and `feature-cross-ref.yaml` are traceability declarations, not proof that a feature exists or has been accepted.

## State and history

- `STATE.json` reflects the authorized workstream and actual progress. Leave it in `DESIGN` until requirements and implementation are explicitly authorized.
- Maintain a concise implementation plan and evidence-linked cross-reference. Keep historical implementation detail out of active normative documents; Git provides full history.
- Archive a completed workstream only after explicit developer acceptance; record substantive superseded engineering decisions under `archive/` when needed.
