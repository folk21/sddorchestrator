---
type: Reference Guide
title: Verification
description: Actual local check scripts, test ownership and deferred acceptance gates.
---
# Verification

## Check commands

The repository has two different scripts. Run them from the checkout root
with the developer dependencies installed in the active Python environment:

```sh
sh ./run-format.sh
sh ./run-tests.sh
```

`run-format.sh` runs `ruff check --fix` and `ruff format` over `src`, `tests`
and `scripts`; it **modifies** files and invalidates prior canonical check
evidence. `run-tests.sh` is intended to be read-only and runs, in order:

1. Standard-library `unittest` discovery for `tests/test_*.py`.
2. `pytest` for `tests` with its cache plugin disabled.
3. Ruff lint (`check --no-cache`) and formatting (`format --check`).
4. Pyright strict type check using `pyproject.toml`.

Both scripts use `python3` and require installed tools in that interpreter's
environment. Missing Ruff, Pyright or other dev dependencies fail rather
than silently skip. For a focused read-only run:

```sh
PYTHONPATH=src python3 -B -m unittest discover -s tests -p 'test_*.py' -v
python3 -B tools/specs/validate_docs.py
python3 -B tools/specs/validate_state.py
```

The structural SDD validators are separate checks; their PASS does not imply
passing application tests or `apatch CHK`. A local `apatch` configuration
determines the canonical `CHK` commands, which must be verified on the
installed tool and **final intended HEAD**.

## Coverage present in source

Tests exist for CLI/doctor, SDD task and plan selection, context assembly and
export, model reply handling and the blocked Codex executor, ChangeSet and ZIP
validation, local apatch status/recovery, SQLite run persistence, private
artifacts and the dependency-injected single-task loop. The module contracts
and `docs/specs/feature-cross-ref.yaml` identify the owning fixtures.
Their existence does **not** demonstrate successful execution, local Codex
eligibility, real installed-apatch compatibility or MVP acceptance.

The task loop's fixture adapters can exercise proposal/evidence flow without
calling an actual model. There is no live `task run` CLI to test yet. Live
Codex CLI tool-free isolation, model entitlement, and the proposed v2
Luna/Sol profiles are **not verified** by these unit tests.

Additional focused regressions have been authored for the terminal `synced`
`apatch STS` read-only case (`tests/test_apatch_lifecycle.py`), rejection of
unfinished or unconfirmed SQLite attempt/review transitions
(`tests/test_run_persistence.py`), and stale or rebinding `NEEDS_CONTEXT`
responses (`tests/test_task_loop.py`). Their presence is not a passing check:
these follow-up changes have not received final clean-HEAD canonical `CHK`
evidence. The acceptance task must reconcile and execute these tests before
publication.

## Active SDD-stage testing policy

- `GEN_CODE/CODE` (`DEVELOP`) authors focused regression tests but does not
  execute/debug them or run canonical `CHK` as part of the task.
- `UPD_DOCS/DOCS` (`DEVELOP`, T10) reviews guide accuracy and links without
  running application tests, editing CODE-owned contracts or claiming acceptance.
- `GEN_TESTS/E2E_TESTS` (`ACCEPT`, T11) reconciles unit/integration coverage,
  runs the full suite and obtains a final clean-HEAD canonical `CHK` before an
  explicitly authorized merge. A failed check returns to the owning CODE
  task for a new follow-up change; changed source invalidates earlier evidence.

Developers may run checks independently for diagnosis, but a previously green
run cannot substitute for checks on the **final** revision. No commit, push,
mock-based test or ZIP means an SDD task or feature has been accepted. The
proposed FAST/SCOPED/FULL adaptive checks belong to an inactive v2
specification; they do not override this policy.

See [external apatch integration](APATCH.md) and the
[final acceptance plan](specs/active/task-execution-loop/task_impl_plan_11_acceptance_tests.md).
