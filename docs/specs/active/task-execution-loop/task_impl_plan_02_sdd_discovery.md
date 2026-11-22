---
type: GEN_CODE
title: MVP01-T02 — Task Implementation Plan (Advisory)
description: Advisory technical plan and test inventory for MVP01-T02.
area: CODE
runType: DEVELOP
---
# MVP01-T02 — Task Implementation Plan (Advisory)

- **Normative task:** [MVP01-T02](subspec.md#mvp01-t02).

## Implementation design and file scope

### Existing files to inspect

`src/sddorchestrator/mo_project/{api.py,contract.md,inspector.py}`, `docs/specs/{STATE.json,state.schema.json,AGENTS.md}`, selected `subspec.md` task section and its companion plan, `tests/test_sdd_documents.py`; read actual parser and Git-access code before changing it.

### Proposed changes

- New `src/sddorchestrator/mo_sdd/{__init__.py,api.py,contract.md,selection.py}`.
- Add `tests/test_sdd_selection.py`; adjust `tests/test_sdd_documents.py` only for the approved one-normative-spec contract.
- Use a read-only `STATE.json` input in every selector fixture and compare its hash before/after resolution.

### Public boundary sketch (proposed, not implemented)

```python
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

@dataclass(frozen=True)
class SelectedTask:
    task_id: str
    workstream_id: str
    base_commit: str
    subspec_path: Path
    plan_path: Path

class TaskSourceProtocol(Protocol):
    def select(self, repository: Path) -> SelectedTask: ...
```

Use an explicit failure result/typed error for missing selection, malformed documents, authorization, dirty or unidentified Git state. Do not silently interpret `DESIGN` as authorized. The selection service may read Git identity through a narrow read-only collaborator, never mutate it. Task text should be loaded only once selection and path validation pass.

### Steps

1. Validate `STATE.json` against schema and workstream membership; use canonical relative paths without traversing symlinks outside the repository.
2. Resolve `STATE.json.selectedTaskId` to exactly one `### MVP01-T02`-style normative section in the selected `subspec.md`; link its advisory plan by the explicit task table, validate plan metadata and reject ambiguous IDs. Do not glob unrelated workstreams.
3. Validate task dependencies and developer authorization separately from mere path selection.
4. Obtain the actual Git SHA from a read-only repository identity service; expose it with the selection to prevent stale context.

### Test inventory (write assertions; execution deferred)

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_sdd_selection.py::test_selected_task_maps_to_advisory_plan` | `A01`: exact path, ID, workstream and base SHA |
| `::test_missing_or_wrong_plan_fails_closed` | `A02`: no fallback to an unrelated plan |
| `::test_cross_scope_and_traversal_are_rejected` | `A02`: archive and symlink/path traversal cannot escape scope |
| `::test_design_phase_cannot_authorize_execution` | `A02`: selecting a DRAFT task is not permission to run it |
| `::test_dependencies_must_have_verified_checkpoint` | `A02`: predecessor references alone do not prove completion |


## Proposed v2 task metadata handling (inactive)

After explicit approval, parse complexity (`LOW`, `NORMAL`, `HIGH`) and minimum
verification (`FAST`, `SCOPED`, `FULL`) from the **normative task section** as
independently reviewed properties; do not insert either into the YAML header
of `task_impl_plan`. Reject missing/contradictory values instead of assigning
unknown difficulty to a cheap model. Keep selected-task Git identity, SDD
approval and task-plan `type`/`area`/`runType` validation unchanged. Suggested
future tests: `test_invalid_complexity_blocks_selection`,
`test_plan_cannot_override_normative_verification`, and
`test_risk_escalation_does_not_authorize_new_scope`.
