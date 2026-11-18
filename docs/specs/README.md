# SDD Orchestrator Specification Index

## Authority and current status

- [Umbrella specification](umbrella_spec_sddorchestrator.md): **DRAFT** product goals, invariants, and staged roadmap.
- [Checkpoint](STATE.json): the selected workstream is `mvp-01-task-loop`, currently `DESIGN`.
- [Feature cross-reference](feature-cross-ref.yaml): empty until features are approved and tracked; no accepted features are recorded.
- [Feature catalog](../FEATURES.md): planned features and observed scaffold functionality.

**Requirements approval:** PENDING.

**Implementation authorization:** NOT GRANTED for the task execution loop. The initial repository scaffold is an infrastructure baseline only.

**Acceptance:** PENDING. The bootstrap CLI check is operational but does not imply any MVP acceptance.

## Active design workstream

- [Task Execution Loop sub-spec](active/subspecs/subspec-01-task-execution-loop.md) (draft, not approved).
- [Task Execution Loop implementation plan](active/subspecs/subspec-01-task-execution-loop_implementation_plan.md) (draft outline; no authorized task list).

Task pairs will be created under `active/tasks/<task-id>/` only after task selection and approval. The selected task pointer is deliberately absent from `STATE.json`.

## Completion discipline

Code generation, successful checks, ZIP handoff, task completion, and developer acceptance are separate facts. Update the state only from verified evidence and explicit authority. The [state schema](state.schema.json) and [cross-reference schema](feature-cross-ref.schema.json) define the machine-readable document shapes. The non-normative `archive/` holds only significant superseded decisions when justified.
