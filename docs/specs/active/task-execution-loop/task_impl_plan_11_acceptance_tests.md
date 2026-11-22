---
type: GEN_TESTS
title: MVP01-T11 — Final Acceptance Test Plan (Advisory)
description: Advisory technical plan and test inventory for MVP01-T11.
area: E2E_TESTS
runType: ACCEPT
---
# MVP01-T11 — Final Acceptance Test Plan (Advisory)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Normative task:** [MVP01-T11](subspec.md#mvp01-t11).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T11-A01`, `MVP01-T11-A02`.

## Implementation design and file scope

### Existing and proposed paths

**Inspect:** `tests/test_architecture.py`, `tests/test_sdd_documents.py`, `docs/specs/STATE.json`, selected task outcomes, `run-tests.sh` and public module contracts. **Propose:** `tests/integration/test_single_task_flow.py`, `tests/integration/test_failures_and_recovery.py` and small text-only disposable repository fixtures. Keep live test scripts opt-in and outside canonical local checks unless their environment is guaranteed.

### Test inventory and evidence mapping

| Sub-spec oracle | Test or gate | What must be verified |
| --- | --- | --- |
| `MVP01-A01` | `test_successful_approved_task_produces_zip` | Real final file bytes + validated apatch metadata in a disposable fixture |
| `MVP01-A02` | `test_only_selected_pair_and_allowlisted_files` | Unrelated task files and protected paths absent from context |
| `MVP01-A02` | `test_offline_manual_snapshot_matches_provider_context` | Compact concatenated export is deterministic, source-hashed, private, and invokes no model |
| `MVP01-A03` | `test_stale_symlink_and_scope_edits_rejected` | Complete fail-closed edit validation |
| `MVP01-A04` | `test_failed_chk_not_reapplied_after_restart` | External operation reconciliation before correction |
| `MVP01-A05` | `test_evidence_and_usage_survive_restart` | Durable run statuses and hashes, unknown usage if absent |
| `MVP01-A06` | `test_no_remote_or_sdd_acceptance_without_gate` | No publication or checkpoint advance in an unapproved run |

### Approach

1. Build temporary local Git repos with deterministic tracked input files and no network. Fake model output and apatch CLI are injected behind actual public protocols.
2. Exercise both valid and adversarial paths; validate emitted ZIP via the installed `apatch` format parser only when safely available. Ensure canonical check scripts do not mutate files.
3. Optionally run **separately approved** Codex and real `apatch` smoke tests in a disposable environment. Label unavailable checks rather than masking them with mocks.
4. Produce an evidence summary keyed by oracle: test command, observed PASS/FAIL/SKIP/NOT_RUN, source SHA, ZIP identity and approval still required.

### Completion gate

Run `sh ./run-tests.sh`, targeted integration tests and independent schema/ZIP checks. A green suite provides evidence, not scope acceptance. The developer controls final state/feature acceptance records; this task must not write false `verified` statuses.

## Observed local fixture evidence (not final acceptance)

The [T11 local acceptance evidence](acceptance_evidence.md) records the
source/test manifest, disposable Git integration tests under
`tests/integration/`, observed unittest/pytest results, and remaining live
Codex, installed apatch and final clean-HEAD check gates. This is a partial
verification report and does not change task authorization or completion.

## Proposed v2 acceptance matrix (inactive)

After approval of the new task/run policy, add controlled fixture tests for
plugin capability probes and failures, complexity routing, deterministic
context/session invalidation, multi-owner read/write separation, independent
Codex calls receiving full current context, staged FAST/SCOPED/FULL candidate
verification, bounded repair, accurate usage provenance and unchanged `apatch`
final gates. Real model/tool-isolation assertions need separately approved local
canaries; mock adapters are not proof of a live installed Codex capability.
Do not replace or weaken existing MVP01-A01-A06 tests. Until policy activation,
this addendum is future coverage planning only; the current final task retains
its original full `CHK` responsibility and current T01 blocker.

## Final verification and merge gate

1. Inventory tests written during T02–T09 without executing them earlier. Review assertions against normative acceptance oracles, remove only objectively obsolete/redundant cases and fill integration gaps. Keep unit tests in CODE ownership: reopen an owning GEN_CODE task if they need changes for application bugs.
2. Execute focused tests, `sh ./run-tests.sh`, architecture/type checks and the project's canonical `apatch CHK` on the final intended source revision. Record exact versions, commands, exit codes, test names and failures; a missing tool is NOT_RUN, not PASS.
3. For any failed test, record a precise diagnostic and route required implementation changes back to a new follow-up ZIP in the appropriate CODE area on the same branch. Repeat T10 docs reconciliation if interfaces change and then rerun the complete final test gate.
4. Once the final changes are committed, execute the required clean-HEAD `CHK` before an explicitly authorized `PSH,PR,MRG,SYN` workflow. `disabledWithoutChk=MRG` cannot waive the final merge gate. Do not imply successful publication or acceptance until externally verified and explicitly approved.
5. Provide the requirement-to-test matrix covering `MVP01-A01`–`MVP01-A06`, including local probe gaps, safety-blocked capabilities and the developer acceptance decision still required.
