---
type: UPD_DOCS
title: MVP02-LP-T04 — Pilot Documentation Sync (Advisory)
description: Document observed pilot gates and limitations without advertising an unauthorized runner.
area: DOCS
runType: DEVELOP
---
# MVP02-LP-T04 — Pilot Documentation Sync (Advisory)

- **Normative task:** [MVP02-LP-T04](subspec.md#mvp02-lp-t04).

## Implementation design and file scope

**Inspect:** `README.md`, `docs/{INSTALLATION.md,TESTS.md,APATCH.md}`, `docs/specs/README.md`, source module contracts and actual CLI/operator evidence. **Candidate changes after authorization:** only general operator-facing documentation, links and navigation in those guides. Changes to module `contract.md` belong to CODE tasks, not this plan.

### Sync procedure

Write the actual supported command syntax only after it has been verified on the installed CLI and authorized host boundary. Clearly separate library fixtures, non-executing capability discovery, explicitly authorized native proposal execution and final review-only ZIP handoff. Describe how the operator observes refusal, sanitizes private evidence and stops after unknown effects; avoid implying supported local `task run`, automatic retries, accepted SDD state or remote Git actions where none exist. Document native file protections, residual risks and required operator approval; add troubleshooting for missing protections and authentication without teaching a bypass.

Reconcile the suspended MVP-01 sub-spec and adjacent plans against the current AGENTS guidance and canonical section-plus-plan structure. Remove obsolete test-deferral statements or label historical decisions accurately; do not activate MVP-01 or silently change its approved requirements. Inspect related links and feature mappings. Keep effective policy in the normative Live Pilot specification and historical observations in engineering history.

### Review inventory

| Guide | Focus |
| --- | --- |
| `README.md` | Current capability and explicit unsupported paths |
| `docs/INSTALLATION.md` | Verified preflight and optional private runtime setup |
| `docs/TESTS.md` | Actual check coverage, deferred versus run tests |
| `docs/APATCH.md` | Continued separation of handoff and Git lifecycle |
