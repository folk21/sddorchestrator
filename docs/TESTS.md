---
type: Reference Guide
title: Verification
description: 'TESTS: current repository reference and usage guidance.'
---
# Verification

The scaffold separates the mutating formatter from read-only checks.

- `sh ./run-tests.sh` runs standard-library unittests, pytest, Ruff lint/format checks, and strict Pyright. Missing dev dependencies cause a failure rather than an implicit pass.
- `sh ./run-format.sh` runs Ruff automatic fixes and formatting. It may modify files and must not be substituted for `apatch CHK`.
- `PYTHONPATH=src python3 -B -m unittest discover -s tests -p 'test_*.py' -v` runs the standard-library tests without optional tools.

The tests cover actual bootstrap behavior, errors, module boundaries, SDD flat task/plan pairing, feature-ID traceability, and the formatter setup helper. They do not verify future model execution or `apatch` integration, which are not implemented.

The target repository's configured `apatch` checks remain authoritative during future handoffs.

## SDD stage test policy

During MVP-01, `GEN_CODE/CODE` tasks write focused regression tests but do **not** run,
debug or tune them. `UPD_DOCS/DOCS` synchronizes the guides without executing tests.
`GEN_TESTS/E2E_TESTS` (final MVP01-T11) reconciles all prior tests, runs the full
`run-tests.sh` suite and obtains canonical `apatch CHK` evidence on the final clean
feature HEAD before an explicitly approved merge. A failed final check returns to
an owning CODE task on the same feature branch and invalidates earlier evidence.
These rules govern the feature workflow; individual development commands above remain
available to the operator for explicitly authorized investigation.
