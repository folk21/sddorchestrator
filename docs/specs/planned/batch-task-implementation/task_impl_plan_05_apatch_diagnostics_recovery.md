---
type: GEN_CODE
title: MVP02-BT-T05 — apatch Recovery and Diagnostics Plan (Advisory)
description: Plan safe installed-apatch local operations and classify bounded diagnostic evidence.
area: CODE
runType: DEVELOP
---
# MVP02-BT-T05 — apatch Recovery and Diagnostics Plan (Advisory)

- **Normative task:** [MVP02-BT-T05](subspec.md#mvp02-bt-t05).

## Source and ownership

**Read:** `mo_apatch/{api.py,contract.md,client.py,recovery.py,transport.py}`, `mo_handoff/{api.py,contract.md}`, `mo_storage/{api.py,contract.md}`, `docs/APATCH.md`, `tests/test_apatch_lifecycle.py`, and inspected installed `apatch` help/`STS` in a disposable fixture. **Candidate CODE changes:** `mo_apatch` public DTOs/contracts, status/recovery planner and focused fake-tool tests. Never vendor or implement Git logic.

## Candidate design

- Read fresh installed `STS` plus independent Git/branch evidence before selecting local operations. Distinguish fresh clean-base `APL,BRN` from valid same-branch follow-up `APL` and from continuation after prior `APL`/`FMT`/failed `CHK`. The next action must be an explicit legal transition, never a speculative replay.
- Confirm the installed launcher, argument grammar, `followup` behavior, status format and configured formatter/check commands before enabling mutation. No assumption that `apatch.sh` and `apatch` resolve identically.
- Journal operation intent before the subprocess call and capture bounded exit/status/output after it. When a check fails, extract a bounded redacted diagnostic summary and artifact references for the controller's retry decision. If an installed tool supports a stable structured report, validate its schema; otherwise classify captured text conservatively.
- Distinguish `CHECK_FAILED` from malformed ZIP, Git conflict, authorization denied, timeout, interrupted process and `UNKNOWN` side effect. Reconcile after interruption; block attempts where authoritative results disagree. A model cannot invoke `apatch` or request remote operations.
- Preserve separate publication permission: batch local operation policy does not authorize `PSH`, `PR`, `MRG` or `SYN`.

## Verification inventory (to author, not to run in DEVELOP)

| Fixture | Expected result |
| --- | --- |
| `test_apatch_initial_then_followup_operation_order` | No wrong branch or duplicate `BRN` |
| `test_failed_chk_generates_sanitized_diagnostics` | Fixable check failure classified accurately |
| `test_unknown_apl_effect_blocks_retry` | No repeated application |
| `test_status_mismatch_and_remote_actions_refuse` | No unauthorized side effect |
| Existing `test_apatch_lifecycle.py` | Prior recovery behavior retained |
