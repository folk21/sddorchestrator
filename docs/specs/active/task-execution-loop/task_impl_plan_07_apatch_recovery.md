---
type: GEN_CODE
title: MVP01-T07 — Task Implementation Plan (Advisory)
description: Advisory technical plan and test inventory for MVP01-T07.
area: CODE
runType: DEVELOP
---
# MVP01-T07 — Task Implementation Plan (Advisory)

- **Normative task:** [MVP01-T07](subspec.md#mvp01-t07).

## Implementation design and file scope

### Existing and proposed files

**Inspect:** installed `apatch` operations/status schema from T01, `docs/APATCH.md`, `mo_handoff/api.py`, `mo_logging/api.py`, runtime evidence design. **Propose:** `src/sddorchestrator/mo_apatch/{api.py,contract.md,client.py,recovery.py}` and `tests/test_apatch_lifecycle.py`. The public adapter must not import private `apatch` Python modules: use its supported external CLI and typed parsed results.

### Local operation planner

Build an internal plan only after parsing a fresh `STS` result and the verified
branch/source identity. Choose the supported local `apatch` sequence from the
observed branch/patch phase and the [T07 constraints](subspec.md#mvp01-t07):

```text
source identity + STS + authorized operation
    -> classify NEW_BRANCH | FOLLOW_UP | RESUME | UNKNOWN
    -> generate fixed local argv sequence
    -> record operation intent -> invoke -> inspect new STS
    -> report confirmed stage or UNKNOWN with recovery evidence
```

Treat any already-confirmed external step as non-repeatable. Keep command
selection inside the adapter and expose the observed result to the caller.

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


**Recorded implementation evidence:** [T07 apatch integration evidence](implementation_evidence.md#t07-apatch-integration-evidence).

## Proposed v2 verification and external-effect boundary (inactive)

Once guidance is explicitly revised, the controller can run developer-approved
FAST/SCOPED candidate checks in a disposable workspace **before** final handoff,
while retaining canonical `apatch` operation ownership and final clean-HEAD CHK.
Design an isolated check adapter that records command, sandbox identity,
source SHA, elapsed time, exit code and actual result before classifying the
candidate. `apatch STS` remains the input for recovery decisions. Suggested
fixtures cover formatter-modified bytes, stale STS, failed post-commit CHK and
unknown executable identity.
