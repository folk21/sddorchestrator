---
type: GEN_TESTS
title: MVP01-T11 — Final Acceptance Test Plan (Advisory)
description: Advisory technical plan and test inventory for MVP01-T11.
area: E2E_TESTS
runType: ACCEPT
---
# MVP01-T11 — Final Acceptance Test Plan (Advisory)

- **Normative task:** [MVP01-T11](subspec.md#mvp01-t11).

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

### Evidence output procedure

Execute focused fixture tests, `sh ./run-tests.sh` and any separately
approved installed-tool smoke check. Deliver a concise acceptance summary to
the developer containing command, source revision, tool version, exit code,
covered oracle and missing evidence. Use the sub-spec's
[MVP01-T11](subspec.md#mvp01-t11) gates to interpret results; retain logs in
the existing check tooling and do not create an evidence file by default.

## Proposed v2 acceptance matrix (inactive)

After approval of the new task/run policy, add controlled fixture tests for
plugin capability probes and failures, complexity routing, deterministic
context/session invalidation, multi-owner read/write separation, independent
Codex calls receiving full current context, staged FAST/SCOPED/FULL candidate
verification, bounded repair, accurate usage provenance and unchanged `apatch`
final gates. Real model/tool-isolation assertions need separately approved local
canaries; mock adapters are not proof of a live installed Codex capability.
Track these as future fixture targets against the draft v2 oracle IDs, not as
current MVP-01 acceptance outcomes.

## Final verification evidence procedure

1. Inventory the earlier focused tests against the sub-spec's `MVP01-A01`–`MVP01-A06` oracles; add disposable fixtures for uncovered behavior.
2. Capture targeted and complete check commands, exit status, source Git revision, and the installed tool versions; preserve failures rather than collapsing them to a boolean.
3. For any code defect, identify the implementing owner and prepare a scoped follow-up task; re-collect affected documentation and full-suite evidence after the correction.
4. Capture the exact clean-HEAD `apatch CHK` result after the last commit and include any live Codex/apatch capability gaps as `NOT_RUN` or `BLOCKED` in the developer-facing summary.
5. Deliver the final evidence matrix for independent developer review. Authorization and acceptance decisions remain in the normative [task section](subspec.md#mvp01-t11).
