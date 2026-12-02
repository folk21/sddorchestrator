---
type: UPD_DOCS
title: STAB-S01 — Reconcile SDD state, architecture and engineering rules (Advisory)
description: Advisory implementation and verification approach for STAB-S01.
area: DOCS
runType: DEVELOP
---
# STAB-S01 — Reconcile SDD state, architecture and engineering rules (Advisory)

**Normative task:** [STAB-S01](subspec.md#stab-s01).

## Implementation design and file scope

Update root/spec AGENTS, STATE, umbrella and navigation; replace hardcoded structural validators and their snapshot-bound tests. Reorder canonical checks to fail fast and collect pytest once. Inspect prior workstreams for status conflicts; retain their requirements as suspended references until S06. No application execution change.
