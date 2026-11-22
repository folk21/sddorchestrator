---
type: GEN_CODE
title: MVP01-T07 — Task Implementation Plan (Draft)
description: Advisory technical plan and test inventory for MVP01-T07.
area: CODE
runType: DEVELOP
---
# MVP01-T07 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Normative task:** [MVP01-T07](subspec.md#mvp01-t07).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T07-A01`, `MVP01-T07-A02`.

## Implementation design and file scope

### Existing and proposed files

**Inspect:** installed `apatch` operations/status schema from T01, `docs/APATCH.md`, `m_handoff/api.py`, `m_logging/api.py`, runtime evidence design. **Propose:** `src/sddorchestrator/m_apatch/{api.py,contract.md,client.py,recovery.py}` and `tests/test_apatch_lifecycle.py`. The public adapter must not import private `apatch` Python modules: use its supported external CLI and typed parsed results.

### Lifecycle outline

```text
First task only: verified base -> APL -> BRN -> FMT (if configured) -> CMT (explicit deferred-check policy) -> STS
Later DEVELOP tasks: verified same unfinished branch -> APL(followup=true) -> FMT -> CMT (deferred checks) -> STS
Final GEN_TESTS task: new follow-up -> FMT -> CHK -> CMT -> final clean-HEAD CHK; only then developer-authorized publishing
Failed final CHK: inspect STS -> return to owning CODE task with a NEW follow-up ZIP; do not replay APL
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

## Proposed v2 verification and external-effect boundary (inactive)

Once guidance is explicitly revised, the controller can run developer-approved
FAST/SCOPED candidate checks in a disposable workspace **before** final handoff,
while retaining canonical `apatch` operation ownership and final clean-HEAD CHK.
Never run a repository test script in an unreviewed worker sandbox: build and
test commands can execute arbitrary code. Record per-check command, isolation,
Git/source SHA, elapsed time and actual result. `apatch STS` remains authoritative
for recovery; a failed candidate check cannot justify reapplying a confirmed APL.
Suggested future tests cover a formatter changing bytes after prechecks, a
late failed CHK reopening a CODE task, stale STS, and an unverified executable.
No test execution is authorized in the current DEVELOP stage.

## Deferred execution rule

Write the tests listed above as real deterministic assertions during this DEVELOP task,
but do **not** execute, debug or tune them to implementation results. Do not run
`run-tests.sh`, pytest, unittest or canonical `apatch CHK`; the final GEN_TESTS
task MVP01-T11 owns verification. When a prerequisite cannot be established
without an executable local feasibility probe, record it as BLOCKED and request
explicit authorization for that bounded research probe (not a test-suite run).
