---
type: Module Contract
title: Durable Run Evidence Contract
description: Transactional SQLite evidence for task runs, attempts, external intents and usage.
---
# Durable Run Evidence Contract

## Run and operation state

`RunStoreProtocol` persists task/run/attempt identities pinned to a plan,
repository revision and branch in schema-versioned SQLite at a caller-chosen,
owner-private external path. Unknown schemas fail closed; writes are
transactional (`BEGIN IMMEDIATE`) with foreign keys. The store never runs
models, `apatch` or Git and never changes the SDD checkpoint.

`record_intent` must precede every external operation. Intents begin as
`UNKNOWN`; repeated identical records are idempotent, while conflicting or
illegal transitions fail. Only one `APL` intent is allowed per PATCH basename.
`observe_operation` accepts independently verified confirmation evidence,
including successful exit and a status-output digest, but the caller must
validate matching `STS` and branch. Unknown/interrupted effects block replay
and require reconciliation after restart.

An attempt cannot complete with unconfirmed operations. `REVIEW_REQUIRED`
requires a completed latest attempt, no active or unresolved attempts and
confirmed latest external operations; otherwise `finish_run` refuses without
closing the run. Run outcomes never constitute task/feature acceptance.

## Evidence guarantees

Usage counters are nullable with measured/estimated/unknown provenance; missing
counts are not zero or inferred monetary costs. Events contain bounded
identifiers, never raw prompts, source or secrets. Change-journal entries
index source-bound changed paths and optional artifact references; Git remains
the change history. Private full diagnostics belong in `mo_artifacts`.

Database failures propagate; SQLite does not lock the checkout across external
calls or make separate artifact writes atomic with database commits.

## Batch sessions

The schema-v2 extension retains and migrates schema-v1 task evidence without
resetting existing runs. Batch session records pin workstream, Git source,
feature branch and configuration digest; attempt records pin task order, context
and profile evidence. The operational cursor advances transactionally only
after a recorded completed attempt and confirmed local `CHK`/`CMT` evidence.
Unresolved external intents and mismatched source identity block further
progress. These records never update `STATE.json` or establish SDD acceptance;
actual Git and `apatch STS` observations remain the caller's responsibility.

`batch_runtime_paths` selects ignored `.sddo/` state and refuses symlinks,
nonprivate directories and concurrent legacy `.sddorchestrator-runtime/` state
until explicitly migrated. `BatchDiagnosticWriter` writes allowlisted status
codes and output digests through the injected private artifact store, without
raw logs. Interrupted artifact/database writes may leave private orphan files.

Read-only batch inspection uses `batch_runtime_paths(create=False)` and
`SqliteRunStore(read_only=True)` to access an existing private schema-v2
rollback-mode database in one read transaction. It does not create directories,
initialize or migrate a schema, recover a journal, or allow database writes.
Unexpected journal/WAL sidecars or unsupported schema/mode block inspection.
`read_batch_terminal_report` returns an existing private report only if its
bytes match the observed terminal journal snapshot; missing or contradictory
reports are not recreated by inspection.
