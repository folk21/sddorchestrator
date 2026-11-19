# MVP01-T03 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Task requirements:** [task_03_context_builder.md](task_03_context_builder.md).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T03-A01`, `MVP01-T03-A02`.

## Implementation design and file scope

### Existing and proposed paths

**Inspect:** the selected task/plan, `m_project/api.py`, `m_sdd/api.py` when implemented, relevant `AGENTS.md`, module `api.py`/`contract.md`, `docs/specs/AGENTS.md`. **Propose:** `src/sddorchestrator/m_context/{api.py,contract.md,builder.py,policy.py}` and `tests/test_context_builder.py`. A target-repository `.sddorchestrator/context.yaml` is a **candidate input**, not a file to auto-create in the orchestrator repository.

### Contract sketch

```python
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class ContextFile:
    repository_path: str
    sha256: str
    inclusion_reason: str
    content: str

class ContextBuilderProtocol(Protocol):
    def build(self, task_id: str, base_commit: str) -> tuple[ContextFile, ...]: ...
```

Apply a total byte/token budget and per-file caps. Treat model-reported tokens as authoritative only when observed; otherwise store estimates separately. Exact context-rule YAML schema remains a developer decision and must not weaken global allowlists.

### Algorithm and boundaries

1. Load selected task and plan first; select explicitly named owning files, then public `api.py`/`contract.md` of dependencies, then relevant implementations and tests.
2. Resolve and validate every path relative to a pinned repository root. Reject links, path escapes, binary/secret files and an inconsistent base Git revision before reading.
3. Sort deterministically, deduplicate by canonical path, hash content, and log inclusion reason and size (not full code).
4. `NEEDS_CONTEXT` is an explicit bounded request for a file, symbol or test name; validate it against the **read allowlist** and repeat without expanding the **change allowlist**. A missing required public contract is a blocker, not an invitation to guess.

### Test inventory

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_context_builder.py::test_selects_one_task_and_public_contracts` | `A01`: excludes other task plans and unrelated modules |
| `::test_manifest_order_and_hash_are_repeatable` | `A01`: same bytes/rules imply same manifest |
| `::test_read_allowlist_is_distinct_from_change_allowlist` | `A02`: reading a dependency cannot authorize edits |
| `::test_symlink_traversal_and_secret_paths_are_denied` | `A02`: reject dangerous paths before opening |
| `::test_budget_exhaustion_is_explicit` | `A02`: no silent truncation of critical interface/requirement text |
| `::test_context_request_has_bounded_attempts` | `A02`: repeated probing stops at configured limits |

Run selected tests, architecture imports and `sh ./run-tests.sh`.
