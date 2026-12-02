---
type: Reference Guide
title: Verification
description: Actual local check scripts, test ownership and deferred acceptance gates.
---
# Verification

## Check commands

The repository has two different scripts. Run them from the checkout root
with the developer dependencies installed in the selected Python environment:

```sh
sh ./run-format.sh
sh ./run-tests.sh
```

`run-format.sh` runs `ruff check --fix` and `ruff format` over `src`, `tests`,
`scripts` and `tools/specs`; it **modifies** files and invalidates prior canonical check
evidence. `run-tests.sh` is intended to be read-only and runs, in order:

1. SDD document and checkpoint structural validation.
2. Ruff lint and formatting checks, including `tools/specs`.
3. Pyright strict type check using `pyproject.toml`.
4. A single `pytest` collection of unit, architecture and integration tests (including `unittest.TestCase`).

Both scripts use one interpreter: an explicitly supplied absolute `SDDO_PYTHON`
path, otherwise the active `VIRTUAL_ENV/bin/python3`, otherwise the repository's
`.venv/bin/python3`. They do not fall back to a global Python. A preflight prints
the selected interpreter and checks Python 3.12+ and required dependencies before
formatting or verification. Missing dependencies stop the command; activate the
intended environment and install `.[dev]` manually. For a focused read-only run:

```sh
python3 -B -m pytest -p no:cacheprovider tests/test_context_builder.py -q
python3 -B tools/specs/validate_docs.py
python3 -B tools/specs/validate_state.py
```

The structural SDD validators are separate checks; their PASS does not imply
passing application tests or `apatch CHK`. A local `apatch` configuration
determines the canonical `CHK` commands, which must be verified on the
installed tool and **final intended HEAD**.

## Manual local Ollama smoke test (explicit opt-in only)

The `tests/integration/ollama_smoke.py` script is intentionally **not** named
`test_*.py` and is excluded from both default `unittest` discovery and the
canonical `pytest` collection. Run it separately from the repository root only
when the developer explicitly wants to contact an installed local model:

```sh
python3 tests/integration/ollama_smoke.py --help
python3 tests/integration/ollama_smoke.py \
  --model qwen2.5:1.5b \
  --url http://127.0.0.1:11434 \
  --timeout 90
```

The equivalent environment defaults are `SDD_OLLAMA_MODEL`, `SDD_OLLAMA_URL`,
and `SDD_OLLAMA_TIMEOUT`. Only loopback HTTP origins are permitted. The script
creates an approved **synthetic** Git fixture under a private temporary directory,
passes a fixed synthetic prompt to Ollama without tools, then uses the actual
`TaskLoop`, `ChangeSetValidator`, `ChangeSetZipProducer` and SQLite store. A
correctly scoped proposal may yield `REVIEW_REQUIRED`; its ZIP is verified and
discarded with the fixture. Failed generation, transport errors and unsupported
paths are failures, not fallback-to-mock success. The script does not invoke
`apatch`, publish changes, execute generated code, read the real project as model
context, or authorize live Codex execution. A successful smoke test is not
proof of host isolation, accepted SDD state or safe agent tool use.

The real local model is an explicit external dependency; the canonical suite
remains deterministic and must not start Ollama implicitly.

## Stabilization acceptance coverage

The following test locations support the normative oracles in the
[stabilization specification](specs/archive/workstreams/architecture-stabilization/subspec.md).
They are navigation, not recorded execution or acceptance evidence.

| Oracle | Evidence locations |
| --- | --- |
| STAB-A01 | `test_sdd_documents.py`, `test_document_frontmatter.py`, `test_feature_traceability.py`, `test_check_launchers.py` |
| STAB-A02 | `test_sdd_selection.py`, `test_batch_task_selection.py` |
| STAB-A03 | `test_context_builder.py`, `test_batch_context_archive.py`, `integration/test_single_task_flow.py` |
| STAB-A04 | `test_project_path_policy.py`, `test_change_validation.py`, `test_zip_handoff.py`, `test_task_loop.py` |
| STAB-A05 | `test_architecture.py`, `test_task_loop.py`, `test_batch_coordinator.py`, `integration/test_single_task_flow.py`, `integration/test_codex_live_pilot.py` |
| STAB-A06 | All of the above plus the canonical suite on the final clean HEAD and independent developer acceptance |

All paths are relative to `tests/`. The external Kotlin fixture exercises
production selection and owner-private operator approval, explicit disclosure,
context, candidate validation, ZIP publication and durable evidence with only
the model transport replaced. It also tests denial before dispatch. It does
not compile Kotlin or prove live Codex or installed `apatch` compatibility.

Other coverage is indexed in [feature traceability](specs/feature-cross-ref.yaml)
and the [module map](../src/sddorchestrator/MODULES.md). Do not interpret an
existing test, earlier commit or saved STS checkpoint as a current pass.

## Verification policy

DEVELOP uses authorized static and focused regression checks; DOCS verifies
structure and links. ACCEPT reconciles coverage and runs the full canonical
suite. Record exact source identity, actual tool versions, commands and
outcomes; unavailable checks remain NOT_RUN. Final clean-HEAD CHK and separate
developer acceptance remain required. Live Codex and installed-apatch canaries
are separate explicitly authorized activities, never implicit suite steps.
