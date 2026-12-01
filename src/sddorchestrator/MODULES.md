---
type: Architecture Index
title: Module Map
description: Direct dependencies of CODE modules and related test scopes.
---
# Module Map

This index lists `CODE` modules and their **direct** internal dependencies,
not transitive relationships or the complete repository file tree. Tests and
validators are listed separately for navigation. Module behavior and public
interfaces remain defined by each module's `api.py` and `contract.md`.

`CODE` is the SDD task area for application and CLI modules; test ownership is
governed separately by the selected task's `area` (`CODE` or `E2E_TESTS`).
This index does not assign task ownership or grant read/edit permissions.

## CODE

Production modules are located under `src/sddorchestrator/mo_*`.

`A -> B` means code in module `A` directly imports a public symbol from
`B.api` (including type-checking-only imports). The table excludes transitive
imports, standard-library dependencies, test imports and dependencies of the
package composition root. `None` means no direct `mo_*` imports.

| Module | Responsibility | Direct dependencies | Public API | Contract | Focused test entry |
| --- | --- | --- | --- | --- | --- |
| `mo_apatch` | Guarded local `apatch` status, operations and recovery | `mo_handoff` | [API](mo_apatch/api.py) | [Contract](mo_apatch/contract.md) | [test_apatch_lifecycle.py](../../tests/test_apatch_lifecycle.py) |
| `mo_artifacts` | Private, integrity-checked evidence artifacts | None | [API](mo_artifacts/api.py) | [Contract](mo_artifacts/contract.md) | [test_artifact_store.py](../../tests/test_artifact_store.py) |
| `mo_changes` | Validate proposed file changes against source and task scope | `mo_context`, `mo_models`, `mo_project`, `mo_sdd` | [API](mo_changes/api.py) | [Contract](mo_changes/contract.md) | [test_change_validation.py](../../tests/test_change_validation.py) |
| `mo_cli` | CLI parsing, diagnostics and guarded context export | `mo_context`, `mo_logging`, `mo_orchestration`, `mo_project`, `mo_sdd` | [API](mo_cli/api.py) | [Contract](mo_cli/contract.md) | [test_cli.py](../../tests/test_cli.py) |
| `mo_context` | Assemble source-pinned, bounded task context | `mo_project`, `mo_sdd` | [API](mo_context/api.py) | [Contract](mo_context/contract.md) | [test_context_builder.py](../../tests/test_context_builder.py) |
| `mo_handoff` | Verify and package review-only `apatch` ZIPs | `mo_changes`, `mo_context`, `mo_project`, `mo_sdd` | [API](mo_handoff/api.py) | [Contract](mo_handoff/contract.md) | [test_zip_handoff.py](../../tests/test_zip_handoff.py) |
| `mo_logging` | Minimal structured operational events | None | [API](mo_logging/api.py) | [Contract](mo_logging/contract.md) | [test_event_logging.py](../../tests/test_event_logging.py) |
| `mo_models` | Model requests, replies, capabilities and guarded adapters | `mo_context`, `mo_sdd` | [API](mo_models/api.py) | [Contract](mo_models/contract.md) | [test_codex_executor.py](../../tests/test_codex_executor.py) |
| `mo_orchestration` | Authorized task lifecycle, model coordination and evidence | `mo_apatch`, `mo_changes`, `mo_context`, `mo_handoff`, `mo_models`, `mo_project`, `mo_sdd`, `mo_storage` | [API](mo_orchestration/api.py) | [Contract](mo_orchestration/contract.md) | [test_task_loop.py](../../tests/test_task_loop.py) |
| `mo_project` | Project structure, path classification and environment inspection | None | [API](mo_project/api.py) | [Contract](mo_project/contract.md) | [test_project_path_policy.py](../../tests/test_project_path_policy.py) |
| `mo_sdd` | SDD task discovery, authorization and Git identity | `mo_project` | [API](mo_sdd/api.py) | [Contract](mo_sdd/contract.md) | [test_sdd_selection.py](../../tests/test_sdd_selection.py) |
| `mo_storage` | Durable SQLite runs, attempts and operation evidence | `mo_artifacts` | [API](mo_storage/api.py) | [Contract](mo_storage/contract.md) | [test_run_persistence.py](../../tests/test_run_persistence.py) |

`src/sddorchestrator/bootstrap.py` is the composition root, outside the
`mo_*` dependency graph. It may construct concrete module implementations;
ordinary `mo_*` modules must communicate through other modules' public APIs.
`__main__.py` only delegates to the bootstrap entry point.

## Test support

Tests are separate from production `mo_*` modules and may import concrete
implementations to verify their behavior. Their imports
are not edges in the CODE module graph.

| Scope | Purpose |
| --- | --- |
| `tests/test_*.py` | Focused module, architecture, CLI and SDD regression tests |
| `tests/integration/test_*.py` | Disposable cross-module integration and acceptance fixtures |
| `tests/integration/ollama_smoke.py` | Explicitly invoked local Ollama smoke test, excluded from normal test discovery |
| `tools/specs/` | Read-only SDD document and checkpoint validators |

## Using and updating this map

1. Choose the owning `CODE` module or a test scope for test-only work.
2. For `CODE` changes, inspect the owner's implementation and public contract;
   inspect direct dependencies through their public APIs and contracts. Do not
   treat this index as permission to read or edit other modules.
3. When a direct cross-module import or module is added or removed, update this
   map and check that the dependency graph remains acyclic. Keep only direct
   dependencies; never add automatically inferred transitive edges.
4. The source imports, module contracts, applicable `AGENTS.md` and selected SDD
   specification remain authoritative if this navigation index becomes stale.
