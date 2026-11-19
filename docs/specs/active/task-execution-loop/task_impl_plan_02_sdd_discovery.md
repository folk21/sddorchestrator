# MVP01-T02 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Task requirements:** [task_02_sdd_discovery.md](task_02_sdd_discovery.md).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T02-A01`, `MVP01-T02-A02`.

## Implementation design and file scope

### Existing files to inspect

`src/sddorchestrator/m_project/{api.py,contract.md,inspector.py}`, `docs/specs/{STATE.json,state.schema.json,AGENTS.md}`, selected `subspec.md`, task pair, `tests/test_sdd_documents.py`; read actual parser and Git-access code before changing it.

### Proposed changes

- New `src/sddorchestrator/m_sdd/{__init__.py,api.py,contract.md,selection.py}`.
- Add `tests/test_sdd_selection.py`; adjust `tests/test_sdd_documents.py` only for the approved task naming contract.
- Do **not** modify `STATE.json` merely to make fixtures pass.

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
    task_path: Path
    plan_path: Path

class TaskSourceProtocol(Protocol):
    def select(self, repository: Path) -> SelectedTask: ...
```

Use an explicit failure result/typed error for missing selection, malformed documents, authorization, dirty or unidentified Git state. Do not silently interpret `DESIGN` as authorized. The selection service may read Git identity through a narrow read-only collaborator, never mutate it. Task text should be loaded only once selection and path validation pass.

### Steps

1. Validate `STATE.json` against schema and workstream membership; use canonical relative paths without traversing symlinks outside the repository.
2. Match `task_02_sdd_discovery.md`-style paths to `task_impl_plan_02_sdd_discovery.md`, validating ID, slug and links; avoid an unrestricted glob across other task directories.
3. Validate task dependencies and developer authorization separately from mere path selection.
4. Obtain the actual Git SHA from a read-only repository identity service; expose it with the selection to prevent stale context.

### Test inventory (write failing cases first)

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_sdd_selection.py::test_selected_task_maps_to_adjacent_plan` | `A01`: exact path, ID, workstream and base SHA |
| `::test_missing_or_wrong_plan_fails_closed` | `A02`: no fallback to an unrelated plan |
| `::test_cross_scope_and_traversal_are_rejected` | `A02`: archive and symlink/path traversal cannot escape scope |
| `::test_design_phase_cannot_authorize_execution` | `A02`: selecting a DRAFT task is not permission to run it |
| `::test_dependencies_must_have_verified_checkpoint` | `A02`: predecessor references alone do not prove completion |

Run relevant tests and then `sh ./run-tests.sh`. Report any tool not installed as unavailable, not passed.
