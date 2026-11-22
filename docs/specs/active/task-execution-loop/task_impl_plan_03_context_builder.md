---
type: GEN_CODE
title: MVP01-T03 — Task Implementation Plan (Draft)
description: Advisory technical plan and test inventory for MVP01-T03.
area: CODE
runType: DEVELOP
---
# MVP01-T03 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Normative task:** [MVP01-T03](subspec.md#mvp01-t03).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T03-A01`, `MVP01-T03-A02`, `MVP01-T03-A03`.

## Implementation design and file scope

### Existing and proposed paths

**Inspect:** the one selected task section/plan, `mo_sdd/{api.py,contract.md}`,
`mo_project/{api.py,contract.md}`, applicable `AGENTS.md`, and the selected
feature mappings in `docs/specs/feature-cross-ref.yaml`. **Implement:**
`src/sddorchestrator/mo_context/{__init__.py,api.py,builder.py,policy.py,exporter.py,contract.md}`
and `tests/test_context_builder.py`. `mo_cli` will expose a convenient operator
command in T09; do not couple the builder to Codex CLI or any model API.

### Contract and selection

`ContextBuilder.build(repository, ContextRequest)` consumes a trusted, previously
selected `mo_sdd.api.SelectedTask` and a deterministic scoped read policy.
`ContextBundle` carries ordered `ContextFile` entries, file/content hashes, a
manifest digest, Git HEAD, area, feature IDs and an **independently supplied**
candidate change scope. `ManualContextExporter.render(bundle)` returns a compact
concatenation; `export(bundle, destination)` writes a new restricted-permission
UTF-8 file outside the checkout, only when explicitly requested.

1. Verify the exact Git revision and selected source before/after reads. Include
   the one task **section**, not the whole `subspec.md`; include its full plan and
   applicable root/ancestor `AGENTS.md`.
2. Select complete files in only the **owning module** as declared by the caller
   or verified `feature-cross-ref.yaml` owners; select other modules only by
   their `api.py` and `contract.md`. Keep focused tests explicit. The selected
   `area` controls owner paths: CODE (`src/`, `backend/`, `frontend/`), DOCS
   (named guide files), E2E_TESTS (`tests/`). No broad scans.
3. Apply strict path, regular-file, symlink, binary, secret-like name, per-file,
   file-count and total UTF-8 snapshot budgets; reject rather than truncate.
   Recheck source and Git identity and hash each included fragment.
4. Permit `NEEDS_CONTEXT` files only from an explicit separate read allowlist
   and within a bounded round count; extra context never widens write scope.
5. Render a portable exact UTF-8 snapshot with file delimiters, provenance,
   reasons and hashes. Protect operator-selected exports from overwriting
   existing files or writing inside the target repository.

The snapshot is a **developer-inspected manual handoff** to ChatGPT, not an
execution result or permission to transmit private code. It is also the
provider-neutral context representation for later Codex/other adapters.

### Test inventory

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_context_builder.py::test_selected_task_section_and_owning_module_only` | `A01`: no other task sections or dependency implementation |
| `::test_manifest_and_manual_snapshot_are_repeatable` | `A01/A03`: source hashes and manifest are deterministic |
| `::test_area_and_read_scope_are_separate_from_write_scope` | `A02`: wrong area and readable dependencies cannot become editable |
| `::test_symlink_secret_traversal_and_binary_are_denied` | `A02`: fail closed before external sharing |
| `::test_budget_and_git_drift_fail_explicitly` | `A02`: no truncated mandatory context or stale revision |
| `::test_extra_context_requires_allowlist_and_bounded_rounds` | `A02`: repeated probing is bounded |
| `::test_manual_export_is_private_and_cannot_overwrite` | `A03`: external output without model calls or repo writes |

Document the tests as deterministic assertions, but do not execute or debug
them in this DEVELOP task. Full test execution belongs to MVP01-T11.

## Proposed v2 context and session extension (inactive)

Retain the existing `ContextBundle` and manual UTF-8 export as stable inputs.
A future approved extension can build content-addressed reusable blocks for
`FULL_OWNER`, optional `FOCUSED` files and explicit `MULTI_OWNER` selections;
other modules contribute only verified public `api.py`/`contract.md` unless
separately granted owner scope. Keep stable ordering, file/selection-policy
hashes, task suffix, read scope and change scope distinct. Bind each task to
observed Git HEAD even when cached blocks are reused. For a new/ephemeral
Codex process always send a complete current context. Delta-only transmission
requires a verified surviving provider session and a full-refresh fallback.
Test concepts: deterministic block identity, no duplicate policy instructions,
correct invalidation after source/contract edits, and denial of implicit
cross-module edits. Never assume that apparent prompt reuse proves a provider
cache hit.

## Deferred execution rule

Write the tests listed above as real deterministic assertions during this DEVELOP task,
but do **not** execute, debug or tune them to implementation results. Do not run
`run-tests.sh`, pytest, unittest or canonical `apatch CHK`; the final GEN_TESTS
task MVP01-T11 owns verification. When a prerequisite cannot be established
without an executable local feasibility probe, record it as BLOCKED and request
explicit authorization for that bounded research probe (not a test-suite run).
