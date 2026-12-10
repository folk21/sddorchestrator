---
type: GEN_CODE
title: MVP02-LP-T06 — Semantic Constants and Type Safety (Advisory)
description: Inventory semantic literals and introduce owner-local documented constants and closed-set types.
area: CODE
runType: DEVELOP
---
# MVP02-LP-T06 — Semantic Constants and Type Safety (Advisory)

- **Normative task:** [MVP02-LP-T06](subspec.md#mvp02-lp-t06).

## Implementation design and file scope

Inspect `src/sddorchestrator/MODULES.md`, all twelve owning `api.py`/`contract.md` pairs, and production Python in successive module-local batches. Start with `mo_handoff/{registry.py,verify.py}` and their tests; review `mo_models`, `mo_sdd`, `mo_context`, `mo_apatch`, `mo_project`, `mo_orchestration`, `mo_storage`, `mo_cli`, `mo_artifacts`, `mo_changes` and `mo_logging`. Read relevant focused tests per owner. Avoid loading all unrelated implementation into a single worker context. Existing source contracts and focused tests are the CODE-owned scope; do not change public formats or diagnostic semantics here.

## Procedure

- Inventory error/status/operation/event codes, wire fields, schema versions, limits, regular expressions, grammar delimiters and positional fields. Identify duplicate values that represent the same invariant, not merely equal literals with different meanings. Record reviewed categories and justified exceptions in the operator-facing result, not a new permanent registry.
- Use owner-local named constants with English comments specifying semantic meaning, units and purpose. Prefer `StrEnum` or existing closed-set types for stable codes and states; use public API exports for actual cross-module consumers. Preserve exact serialized strings and numeric limits, including character versus byte units. Do not move security ceilings into mutable target settings. Retain obvious arithmetic and language syntax where naming would obscure meaning.
- In registry validation, reuse one owner for invalid and duplicate errors. In commit-message validation, name the existing character limit, subject/body separator and allowed control characters. In the module map parser, name grammar/column semantics without changing the parser algorithm; structural decomposition belongs to T07. Do not move dated experiment code to a shared global constants file; retirement belongs to T02.
- Run module-local Ruff lint/format, Pyright strict and focused positive/negative tests on each changed group. Compare previously emitted error codes, status values and boundary conditions, including serialized reports. Consider targeted `PLR2004` review output but avoid repository-wide enforcement until exceptions are reviewed; do not weaken existing checks.

## Test inventory

Extend existing registry/ZIP, CLI, protocol, task selection, path-policy, evidence and lifecycle fixtures where needed. Assert byte/value compatibility, unchanged bounds and error codes, and that no module acquires a private cross-module import or dependency cycle. Report modules reviewed and remaining intentional literals with rationale.
