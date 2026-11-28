---
type: GEN_CODE
title: MVP02-BT-T06 — Durable Session Journal Plan (Advisory)
description: Persist batch cursors, attempts, external intents and protected diagnostics without altering SDD acceptance.
area: CODE
runType: DEVELOP
---
# MVP02-BT-T06 — Durable Session Journal Plan (Advisory)

- **Normative task:** [MVP02-BT-T06](subspec.md#mvp02-bt-t06).

## Source and ownership

**Read:** `mo_storage/{api.py,contract.md,schema.py,sqlite_store.py}`, `mo_artifacts/{api.py,contract.md}`, `mo_orchestration/{api.py,contract.md}`, `tests/{test_run_persistence.py,test_artifact_store.py}`, `.gitignore` and `docs/TESTS.md`. **Candidate CODE changes:** storage public DTOs/contracts, schema migration and focused evidence tests. The `.sddo/` path remains local runtime state, not committed source.

## Candidate design

- Extend the existing SQLite store with versioned sessions, task cursor, task IDs, expected branch/source revision, configuration hash, retries and terminal/operation states. Record immutable step/attempt identities and operation intent **before** calling an external operation.
- Keep operational task progress separate from the Git-tracked `docs/specs/STATE.json` pointer and `featureAcceptances`. On restart, reconcile each pending external step with authoritative `apatch STS` and Git facts before selecting a new task.
- Prefer `.sddo/runs.db` and `.sddo/artifacts/` behind an explicitly validated private runtime root, with owner-only permissions, symlink/traversal rejection and a reviewed `.gitignore` entry. Preserve or explicitly migrate the existing `.sddorchestrator-runtime/` convention rather than creating divergent state stores.
- Persist bounded sanitized diagnostic files, their SHA-256, origin/attempt linkage, optional usage provenance and a terminal summary reference. Unknown token/cost evidence remains nullable; raw prompts, credentials and repository source must not leak into routine text output.
- Define resume idempotence by exact session ID, task ID, step sequence, artifact hash and external observed state; never infer side-effect success from a SQLite flag alone.

## Verification inventory (to author, not to run in DEVELOP)

| Fixture | Expected result |
| --- | --- |
| `test_session_cursor_survives_restart` | Same task resumed without skipping |
| `test_pending_apatch_intent_requires_reconciliation` | UNKNOWN blocks advancement |
| `test_private_diagnostics_are_bounded_and_hashed` | Secure evidence and no secret leakage |
| `test_journal_cannot_accept_sdd_feature` | Operational completion does not set acceptance |
| Existing run/artifact persistence tests | Schema backward compatibility preserved |
