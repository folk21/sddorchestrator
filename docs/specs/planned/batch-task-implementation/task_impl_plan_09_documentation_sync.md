---
type: UPD_DOCS
title: MVP02-BT-T09 — Documentation Synchronization Plan (Advisory)
description: Update operator guides and navigation only for observed batch implementation behavior.
area: DOCS
runType: DEVELOP
---
# MVP02-BT-T09 — Documentation Synchronization Plan (Advisory)

- **Normative task:** [MVP02-BT-T09](subspec.md#mvp02-bt-t09).

## Source and ownership

**Read:** `README.md`, `docs/{INSTALLATION.md,TESTS.md,APATCH.md,FEATURES.md}`, `docs/specs/README.md`, the selected batch task sub-spec/plans, and current `api.py`/`contract.md` of touched modules. **Candidate DOCS changes:** these user/developer guides and specification navigation as needed. Do not edit application code, CODE-owned contracts, runtime state or acceptance fixtures from this task.

## Candidate method

- Reconcile each documented CLI flag, status, authorization gate, model-profile resolution, context-archive format and `apatch` recovery command with implemented public APIs and operator-observed tests.
- Document the distinction between `iterations`, corrective `retryOnFail` and additional context rounds. Use actual run reports to explain pause, resume and `UNKNOWN` handling without recommending replay of `APL`.
- Explain `.sddo/` as ignored private runtime state, the boundaries of automatic checkpoint transitions and the separate developer-controlled GitHub publication and SDD feature acceptance stages.
- Keep `README.md` short and link to detailed reference guides. Fix relative links and remove claims unsupported by verified behavior; leave remaining live-Codex containment limitations visibly `BLOCKED` or `NOT_RUN`.

## Deferred checks

- Resolve newly added relative links and the `sddo` console command against implemented package scripts.
- Compare module contracts with actual code; send any semantic discrepancy back to the owning CODE task.
- Leave application suite and canonical `CHK` to T10 per the existing `DEVELOP` policy.
