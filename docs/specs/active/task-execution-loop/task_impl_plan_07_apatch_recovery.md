# MVP01-T07 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Task requirements:** [task_07_apatch_recovery.md](task_07_apatch_recovery.md).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T07-A01`, `MVP01-T07-A02`.

## Implementation design and file scope

### Existing and proposed files

**Inspect:** installed `apatch` operations/status schema from T01, `docs/APATCH.md`, `m_handoff/api.py`, `m_logging/api.py`, runtime evidence design. **Propose:** `src/sddorchestrator/m_apatch/{api.py,contract.md,client.py,recovery.py}` and `tests/test_apatch_lifecycle.py`. The public adapter must not import private `apatch` Python modules: use its supported external CLI and typed parsed results.

### Lifecycle outline

```text
New branch: verified base -> APL -> BRN -> FMT (if configured) -> CHK -> STS
Follow-up: verified unfinished branch -> APL(followup=true) -> FMT -> CHK -> STS
Failed CHK: inspect STS -> fix existing worktree or create a NEW follow-up ZIP
```

`CMT` and remote operations are **separate policy gates**. Never use `BRN` on an unfinished branch; never run `APL` again on a ZIP already confirmed applied. The exact command syntax/ordering is determined by installed `apatch`, not illustrative text above.

### Public result design

Return a structured operation result with `operation`, `observed_state`, `exit_code`, `stdout_artifact`, `stderr_artifact`, `uncertainty_reason`, `branch` and `patch_name`. An interrupted process that cannot confirm a side effect must return `UNKNOWN` until reconciliation. Use bounded timeouts and child process cleanup.

### Test inventory

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_apatch_lifecycle.py::test_new_branch_uses_apl_before_brn` | `A01`: checked order and local-only policy |
| `::test_unfinished_followup_does_not_create_branch` | `A01`: known branch identity required |
| `::test_failed_chk_resumes_without_replaying_apl` | `A02`: no duplicate side effects |
| `::test_unknown_status_requires_reconciliation` | `A02`: nonzero/timeout is not proof of rollback |
| `::test_remote_operations_are_denied_by_default` | `A02`: no `PSH/PR/MRG/SYN` on operator-free run |
| `::test_branch_mismatch_blocks_followup` | `A02`: stale metadata cannot override live checkout |

Use fake apatch CLI for deterministic tests; live smoke only on disposable checkout and with explicit operator approval. Never claim actual remote state from fixture output.
