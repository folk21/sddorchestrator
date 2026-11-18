# SDD Orchestrator — Specification Index

## Authority and current status

- [Umbrella specification](umbrella_spec_sddorchestrator.md): **DRAFT** product goals, invariants, and staged roadmap; reviewed against the broader Russian planning draft.
- [Checkpoint](STATE.json): `mvp-01-task-loop`, phase `DESIGN`, no selected task and no accepted features.
- [Feature cross-reference](feature-cross-ref.yaml): remains empty until concrete approved feature tracking exists.
- [Feature catalog](../FEATURES.md): planned capabilities and actual scaffold functionality.
- [SDD guidance](AGENTS.md): authoritative task/plan layout, approval gates, and archival rules.

**Requirements approval:** PENDING. **Implementation authorization:** NOT GRANTED. **Acceptance:** PENDING.

## Active workstream

The only current workstream is [`MVP-01 — Task Execution Loop`](active/task-execution-loop/subspec.md) with its [integration plan](active/task-execution-loop/implementation_plan.md).

Tasks are under [`active/task-execution-loop/tasks/`](active/task-execution-loop/tasks/), and matching individual plans under [`active/task-execution-loop/implementation_plans/`](active/task-execution-loop/implementation_plans/). All ten task pairs are **drafts for review, not selected/authorized tasks**. The sub-spec contains a complete task/plan/dependency index; inspect a task pair only when it is selected for design or implementation.

`STATE.json.selectedTaskPath` is intentionally absent until developer selection. The state schema restricts the canonical `specPath` and task path to the new per-sub-spec layout.

## History and archive

[`archive/engineering-history.md`](archive/engineering-history.md) holds significant dated SDD decisions, while [`archive/superseded/`](archive/superseded/) preserves the prior draft. The original `active/subspecs/` filenames are retained **only as compatibility pointers** and must not be selected as normative workstreams.

After explicit developer acceptance, a retired workstream's documents move together under `archive/workstreams/<scope-name>/`; its task IDs and plan pairings remain intact. Archived content never overrides active requirements. Full source diffs and run evidence remain in Git and the appropriate private runtime storage, not the SDD archive.

## Checkpoint and acceptance discipline

A generated document, passing check, ZIP, model result, or Git commit does not approve requirements, authorize implementation, or establish acceptance. Use the [state schema](state.schema.json) and [cross-reference schema](feature-cross-ref.schema.json) to validate machine-readable references before changing a checkpoint.
