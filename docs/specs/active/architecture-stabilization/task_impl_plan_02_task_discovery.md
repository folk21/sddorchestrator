---
type: GEN_CODE
title: STAB-S02 — Generalize SDD task discovery and dependencies (Advisory)
description: Advisory implementation and verification approach for STAB-S02.
area: CODE
runType: DEVELOP
---
# STAB-S02 — Generalize SDD task discovery and dependencies (Advisory)

**Normative task:** [STAB-S02](subspec.md#stab-s02).

## Implementation design and file scope

Inspect mo_sdd selection.py, batch.py, api.py and contract.md, tools/specs validators and focused selector fixtures. Replace overlapping parsing rather than add a third parser. Migrate normative metadata only where needed; retain unambiguous compatibility or remove it with tests. Inspect consumer interfaces.
