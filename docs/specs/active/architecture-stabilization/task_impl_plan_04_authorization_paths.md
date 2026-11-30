---
type: GEN_CODE
title: STAB-S04 — Unify authorization and protected path policy (Advisory)
description: Advisory implementation and verification approach for STAB-S04.
area: CODE
runType: DEVELOP
---
# STAB-S04 — Unify authorization and protected path policy (Advisory)

**Normative task:** [STAB-S04](subspec.md#stab-s04).

## Implementation design and file scope

Inspect mo_orchestration approval.py, mo_sdd api.py, mo_context policy.py, mo_changes source.py and validate.py, mo_handoff verify.py and contracts. Choose an existing appropriate policy owner and update consumers rather than duplicate rules. Test on synthetic repositories and case-equivalent paths.
