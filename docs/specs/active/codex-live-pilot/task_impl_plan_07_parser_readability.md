---
type: GEN_CODE
title: MVP02-LP-T07 — Parser Readability and Responsibility (Advisory)
description: Make existing parser grammar and semantic stages independently testable without behavioral drift.
area: CODE
runType: DEVELOP
---
# MVP02-LP-T07 — Parser Readability and Responsibility (Advisory)

- **Normative task:** [MVP02-LP-T07](subspec.md#mvp02-lp-t07).

## Implementation design and file scope

Inspect `mo_context/archive.py` and `builder.py`, `mo_sdd/selection.py`, `mo_handoff/registry.py` and `verify.py`, `mo_models/pilot_security.py` and `pilot_transport.py`, `mo_apatch/recovery.py` and `client.py`, plus other parsing owners identified in T06. Read their public APIs/contracts and relevant focused tests; use the existing module map and dependency graph validation. Change only owning parser implementations, public contract clarifications and focused tests. Do not introduce a general Markdown/JSONL/parser framework.

## Procedure

- Start from the current named grammar values. For `module_map_edges()`, distinguish extracting the CODE section, parsing table rows/cells, interpreting dependency declarations and validating the graph. Verify actual column meanings against `MODULES.md`; reuse graph validation and preserve the accepted table syntax and rejection rules.
- Apply the same responsibility split only where needed to SDD task/table metadata, registry and commit metadata, JSONL and diagnostic parsing, and apatch status parsing. Keep version-specific adapters narrow. Separate interpretation from filesystem/process effects. Avoid mechanical function splitting or extra indirection where an existing function is already cohesive.
- Compare pre/post behavior on existing valid, malformed, duplicated, truncated, ambiguous and limit-boundary inputs. Preserve exact error codes and fail-closed behavior. Any actual defect needing different behavior must be reported for separate scoped correction, not hidden in a refactor.

## Test inventory

Use `tests/test_batch_context_archive.py`, `tests/test_context_builder.py`, `tests/test_sdd_documents.py`, `tests/test_sdd_selection.py`, `tests/test_zip_handoff.py`, `tests/test_codex_pilot_security.py`, `tests/test_codex_pilot_transport.py`, `tests/test_apatch_lifecycle.py` and other owner-local fixtures. Add focused equivalence cases for section boundaries, column grammar, duplicate entries and invalid terminal/status data. Run Ruff, Pyright and focused tests; validate SDD structure and architecture.
