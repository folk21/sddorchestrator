# MVP01-T10 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Task requirements:** [task_10_acceptance_suite.md](task_10_acceptance_suite.md).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T10-A01`, `MVP01-T10-A02`.

## Implementation design and file scope

### Existing and proposed paths

**Inspect:** `tests/test_architecture.py`, `tests/test_sdd_documents.py`, `docs/specs/STATE.json`, selected task outcomes, `run-tests.sh` and public module contracts. **Propose:** `tests/integration/test_single_task_flow.py`, `tests/integration/test_failures_and_recovery.py` and small text-only disposable repository fixtures. Keep live test scripts opt-in and outside canonical local checks unless their environment is guaranteed.

### Test inventory and evidence mapping

| Sub-spec oracle | Test or gate | What must be verified |
| --- | --- | --- |
| `MVP01-A01` | `test_successful_approved_task_produces_zip` | Real final file bytes + validated apatch metadata in a disposable fixture |
| `MVP01-A02` | `test_only_selected_pair_and_allowlisted_files` | Unrelated task files and protected paths absent from context |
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
