# SDD Orchestrator — Specification Index

## Authority and current status

- [Umbrella specification](umbrella_spec_sddorchestrator.md): **DRAFT** broader roadmap; `MVP-01` is separately approved.
- [Checkpoint](STATE.json): `mvp-01-task-loop`, phase `READY_FOR_IMPLEMENTATION`, selected `MVP01-T01`, no accepted features.
- [Feature catalog](../FEATURES.md): stable capability IDs and brief descriptions, following the MelliAtlas pattern.
- [Feature cross-reference](feature-cross-ref.yaml): traceability for features in the active sub-spec (planned, partial or developer-verified), not a substitute for acceptance.
- [SDD guidance](AGENTS.md): authoritative layout, task/plan responsibility, feature traceability, approval and archive rules.

**MVP-01 requirements approval:** APPROVED on 2026-11-19. **Implementation authorization:** GRANTED for selected `MVP01-T01` feasibility research only. **Acceptance:** PENDING.

## Active workstream

The only active sub-spec is [`MVP-01 — Single Task Execution Loop`](active/task-execution-loop/subspec.md) with its [workstream integration plan](active/task-execution-loop/impl_plan.md).

Its directory contains both `task_<nn>_<slug>.md` and `task_impl_plan_<nn>_<slug>.md` **in the same folder**. The [sub-spec task index](active/task-execution-loop/subspec.md#task-decomposition) names each of the ten pairs and their dependencies. Read one selected task and its plan, not the complete set, when assembling coding context.

`STATE.json.selectedTaskPath` identifies [`MVP01-T01`](active/task-execution-loop/task_01_cli_feasibility.md), whose [individual plan](active/task-execution-loop/task_impl_plan_01_cli_feasibility.md) is approved. T02–T10 remain DRAFT and unauthorized; selecting a task does not itself establish completion or acceptance.

## History and archive

[`archive/engineering-history.md`](archive/engineering-history.md) records important dated design decisions; Git records exact file history. No superseded draft snapshot is created by default. After explicit developer acceptance, retired workstream documentation may move together under `archive/workstreams/<scope-name>/`; the task/plan pairs remain flat.

Archived material is not normative and is not the default context for coding tasks. Old `active/subspecs/` compatibility documents and the global `active/tasks/` placeholder are obsolete and should be removed when their tracked status has been confirmed.

## Checkpoint and acceptance

A generated document, passing check, ZIP, model response or Git commit does not approve requirements, authorize implementation or establish acceptance. Validate [state schema](state.schema.json), [cross-reference schema](feature-cross-ref.schema.json), feature IDs and file links before recording a checkpoint.
