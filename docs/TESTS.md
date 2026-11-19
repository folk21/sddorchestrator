# Verification

The scaffold separates the mutating formatter from read-only checks.

- `sh ./run-tests.sh` runs standard-library unittests, pytest, Ruff lint/format checks, and strict Pyright. Missing dev dependencies cause a failure rather than an implicit pass.
- `sh ./run-format.sh` runs Ruff automatic fixes and formatting. It may modify files and must not be substituted for `apatch CHK`.
- `PYTHONPATH=src python3 -B -m unittest discover -s tests -p 'test_*.py' -v` runs the standard-library tests without optional tools.

The tests cover actual bootstrap behavior, errors, module boundaries, SDD flat task/plan pairing, feature-ID traceability, and the formatter setup helper. They do not verify future model execution or `apatch` integration, which are not implemented.

The target repository's configured `apatch` checks remain authoritative during future handoffs.
