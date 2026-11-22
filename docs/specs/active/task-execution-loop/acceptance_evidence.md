---
type: Verification Report
title: MVP-01 T11 — Local Acceptance Evidence
description: Observed disposable-fixture checks and unresolved final acceptance gates.
---
# MVP-01 T11 — Local Acceptance Evidence

## Scope and identity

This is a **partial local verification report**, not feature acceptance or a
final checked Git revision. The test source is the cumulative MVP-01 virtual
repository after the T10 documentation handoff and the T11 integration tests.
Its source provenance starts from the `c058fba88e2b2435980315532631111f77ef0b39`
repository snapshot and the ordered incremental follow-up handoffs. The
current developer checkout's final HEAD is **not observed here**.

The source-and-test manifest covers 84 regular files below `src/` and `tests/`.
For each sorted repository-relative path, concatenate `path`, a NUL byte,
its lowercase SHA-256 digest and a newline; the SHA-256 of the resulting
UTF-8 manifest is:

`f9789b1ee2d73f68890e70d179746777640a3a709eac6c46018901e0ed29f819`

## Observed checks

| Command or gate | Observed result | Limit |
| --- | --- | --- |
| `PYTHONPATH=src python3 -B -m unittest discover -s tests -p 'test_*.py' -q` | PASS: 113 tests | Disposable fixture; not Codex or installed apatch |
| `PYTHONPATH=src python3 -B -m pytest -p no:cacheprovider tests -q` | PASS: 113 tests, 60 subtests | Same suite under a second runner |
| `python3 -B tools/specs/validate_docs.py` | PASS: 11 tasks and 11 plans | SDD structure only |
| `python3 -B tools/specs/validate_state.py` | PASS: checkpoint remains T01 | SDD state only |
| `sh ./run-tests.sh` | FAIL (exit 1): `No module named ruff` | The unittest and pytest phases passed before Ruff was reached |
| Ruff lint / format | NOT_RUN to completion | Ruff unavailable in this environment |
| Pyright strict | NOT_RUN | Pyright unavailable in this environment |
| Installed `apatch CHK` | NOT_RUN | No compatible installed apatch launcher here |
| Live Codex capability / subscription probe | NOT_RUN | Existing strict tool isolation gate remains blocked |
| Post-commit canonical clean-HEAD check | NOT_RUN | Developer checkout and HEAD not available |

Environment: CPython 3.13.5 and Git 2.47.3. No remote operations were
performed. The test suite creates only disposable local Git fixtures.

## Requirement-to-evidence matrix

| Oracle | Deterministic fixture evidence | Unverified boundary |
| --- | --- | --- |
| `MVP01-A01` | `test_successful_approved_task_produces_zip` uses real selector, context builder, ChangeSet validator, ZIP producer and SQLite | Executor is a fixture; no live Codex or real CLI `task run` |
| `MVP01-A02` | `test_only_selected_pair_and_allowlisted_files`, `test_no_remote_or_sdd_acceptance_without_gate`, existing `test_context_builder.py` | Live tool isolation remains unproven |
| `MVP01-A03` | `test_scope_edits_rejected`, `test_stale_base_and_symlinked_source_rejected`, existing `test_change_validation.py` and `test_zip_handoff.py` | Installed apatch archive parser not exercised |
| `MVP01-A04` | `test_unconfirmed_apl_survives_restart_without_continuation` and existing `test_apatch_lifecycle.py` preserve `UNKNOWN` and avoid fixture replay | A real failed canonical `CHK` and installed apatch recovery are NOT_RUN |
| `MVP01-A05` | `test_successful_approved_task_produces_zip` verifies SQLite reopen and unknown token usage; existing `test_run_persistence.py` | No observed provider token telemetry or live process-restart recovery |
| `MVP01-A06` | `test_no_remote_or_sdd_acceptance_without_gate` in both integration files; `STATE.json` unchanged | Developer acceptance and publication are separate decisions |

## Decision and remaining gates

`MVP01-T11-A01` is partially evidenced by fixtures but is not satisfied for
live integration. `MVP01-T11-A02` is evidenced by this explicit report.
`MVP01-T11-A03` is **BLOCKED** until the full canonical `CHK` passes on the
final committed feature HEAD with all required tools. Run the complete checks
again after formatting or any source correction; do not merge an unchecked
commit. A failure in application code must return to its owning CODE task,
not be hidden by weakening test assertions.

All T02–T11 feature and task approvals remain as recorded in the normative
sub-spec and `STATE.json`; no acceptance or feature status is promoted by this
report. The inactive v2 plugin, Luna/Sol routing, adaptive verification and
repair proposals are not included in MVP-01 acceptance evidence.
