---
type: GEN_CODE
title: STAB-S03 — Generalize target project layout and Git-pinned context (Advisory)
description: Advisory implementation and verification approach for STAB-S03.
area: CODE
runType: DEVELOP
---
# STAB-S03 — Generalize target project layout and Git-pinned context (Advisory)

**Normative task:** [STAB-S03](subspec.md#stab-s03).

## Implementation design and file scope

Inspect mo_context builder.py, archive.py, policy.py, exporter.py and mo_changes source.py; use mo_sdd Git identity contract. Replace hardcoded module roots/import prefix with a small validated layout contract; use pinned Git tree/blob reads or verified equivalents. Keep global security constraints independent of project config. Add focused fixture regressions.
