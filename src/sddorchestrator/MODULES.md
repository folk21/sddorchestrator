---
type: Architecture Index
title: Module and Area Map
description: Code-area navigation and direct internal module dependencies.
---
# Module and Area Map

This is a navigation index for choosing a code area and the minimum relevant
module context. It records **direct** internal dependencies, not transitive
relationships or the complete repository file tree. Module behavior and public
interfaces remain defined by each module's `api.py` and `contract.md`.

The area labels below describe **code ownership**, not the SDD task `area`
values (`CODE`, `DOCS`, `E2E_TESTS`) in task specifications.

| Area | Source scope | Current role |
| --- | --- | --- |
| `BACKEND` | `src/sddorchestrator/` | Python CLI, application services and infrastructure adapters |
| `FRONTEND` | None | No frontend implementation is present |
| `TESTS` | `tests/`, `tools/specs/` | Unit and integration fixtures, manual smoke checks, SDD validators |

## BACKEND

`A -> B` means code in module `A` directly imports a public symbol from
`B.api` (including type-checking-only imports). The table excludes transitive
imports, standard-library dependencies, test imports and dependencies of the
package composition root. `None` means no direct `mo_*` imports.

| Module | Responsibility | Direct dependencies |
| --- | --- | --- |
| `mo_apatch` | Guarded local `apatch` status, operations and recovery | `mo_handoff` |
| `mo_artifacts` | Private, integrity-checked evidence artifacts | None |
| `mo_changes` | Validate proposed file changes against source and task scope | `mo_context`, `mo_models`, `mo_sdd` |
| `mo_cli` | CLI parsing, diagnostics and guarded context export | `mo_context`, `mo_logging`, `mo_orchestration`, `mo_project`, `mo_sdd` |
| `mo_context` | Assemble source-pinned, bounded task context | `mo_sdd` |
| `mo_handoff` | Verify and package review-only `apatch` ZIPs | `mo_changes`, `mo_context`, `mo_sdd` |
| `mo_logging` | Minimal structured operational events | None |
| `mo_models` | Model requests, replies, capabilities and guarded adapters | `mo_context`, `mo_sdd` |
| `mo_orchestration` | Authorized task lifecycle, model coordination and evidence | `mo_apatch`, `mo_changes`, `mo_context`, `mo_handoff`, `mo_models`, `mo_sdd`, `mo_storage` |
| `mo_project` | Read-only project structure and environment inspection | None |
| `mo_sdd` | SDD task discovery, authorization and Git identity | None |
| `mo_storage` | Durable SQLite runs, attempts and operation evidence | `mo_artifacts` |

`src/sddorchestrator/bootstrap.py` is the composition root, outside the
`mo_*` dependency graph. It may construct concrete module implementations;
ordinary `mo_*` modules must communicate through other modules' public APIs.
`__main__.py` only delegates to the bootstrap entry point.

## FRONTEND

No frontend directories or modules exist in the current repository. Add a
separate frontend scope here when implementation is introduced; do not
classify the Python CLI as frontend code.

## TESTS

Test code is a separate area, not a set of production `mo_*` modules. Tests
may import concrete implementations to verify their behavior; their imports
are not edges in the BACKEND module graph.

| Scope | Purpose |
| --- | --- |
| `tests/test_*.py` | Focused module, architecture, CLI and SDD regression tests |
| `tests/integration/test_*.py` | Disposable cross-module integration and acceptance fixtures |
| `tests/integration/ollama_smoke.py` | Explicitly invoked local Ollama smoke test, excluded from normal test discovery |
| `tools/specs/` | Read-only SDD document and checkpoint validators |

## Using and updating this map

1. Choose the code area first, then the owning module or test scope.
2. For BACKEND changes, inspect the owner's implementation and public contract;
   inspect direct dependencies through their public APIs and contracts. Do not
   treat this index as permission to read or edit other modules.
3. When a direct cross-module import or module is added or removed, update this
   map and check that the dependency graph remains acyclic. Keep only direct
   dependencies; never add automatically inferred transitive edges.
4. The source imports, module contracts, applicable `AGENTS.md` and selected SDD
   specification remain authoritative if this navigation index becomes stale.
