---
type: Implementation Guide
title: MVP01-T05 — Task Implementation Plan (Draft)
description: Advisory technical plan and test inventory for MVP01-T05.
document_role: task_plan
parent: subspec.md
spec_status: draft
plan_status: advisory
task_id: MVP01-T05
task_type: GEN_CODE
area: CODE
rtype: DEVELOP
feature_ids:
- CHANGES.VALIDATION
---
# MVP01-T05 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Normative task:** [MVP01-T05](subspec.md#mvp01-t05).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T05-A01`, `MVP01-T05-A02`.

## Implementation design and file scope

### Files and ownership

**Inspect:** actual Codex response format decision from T01, repository path/sha utilities (`m_project/api.py`), `docs/APATCH.md`. **Propose:** `src/sddorchestrator/m_changes/{api.py,contract.md,validate.py,apply.py}`, `tests/test_change_validation.py`. The model executor does not own filesystem writes.

### Proposed internal values

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class FileChange:
    path: str
    action: str  # add | modify | delete
    old_sha256: str | None
    new_content: bytes | None

@dataclass(frozen=True)
class ChangeSet:
    base_commit: str
    files: tuple[FileChange, ...]
```

This is a boundary sketch, not a wire schema. For `modify`, require an exact old digest and produce complete new bytes in an isolated staging area; for `delete`, require a known tracked regular file. Reject duplicate/case-colliding names, reserved `.git/` and `.apatch/`, absolute/traversal names, symlinks, special types and source/deletion overlaps. Check hashes before side effects. A rename should be normalized to a full new path plus a verified old path deletion.

### Validation algorithm

1. Verify base Git identity and allowed-change globs before parsing edits.
2. Parse bounded structured edits or exact unified diffs with strict context matching (no fuzzy offsets).
3. Construct a candidate in temporary isolated storage; compare actual final bytes, sizes and hashes with the expected manifest.
4. Return immutable `ChangeSet` only after every path validates; abort the whole set otherwise. Do not write candidate bytes to the operator checkout.

### Test inventory

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_change_validation.py::test_exact_edit_has_stable_final_bytes` | `A01`: deterministic edit and hashes |
| `::test_add_modify_delete_and_rename_normalization` | `A01`: complete content + deletion identity |
| `::test_stale_hunk_or_wrong_base_rejected` | `A02`: stale changes cannot apply fuzzily |
| `::test_duplicate_path_traversal_and_symlink_rejected` | `A02`: complete path policy |
| `::test_reserved_and_unapproved_paths_fail` | `A02`: SDD/apatch runtime data remains protected |
| `::test_one_invalid_file_keeps_all_files_unchanged` | `A02`: atomic failure |

Write tests using a disposable sandbox fixture; do not execute them yet. No test may write to the real repository or infer Git status from a generated patch.

## Deferred execution rule

Write the tests listed above as real deterministic assertions during this DEVELOP task,
but do **not** execute, debug or tune them to implementation results. Do not run
`run-tests.sh`, pytest, unittest or canonical `apatch CHK`; the final GEN_TESTS
task MVP01-T11 owns verification. When a prerequisite cannot be established
without an executable local feasibility probe, record it as BLOCKED and request
explicit authorization for that bounded research probe (not a test-suite run).
