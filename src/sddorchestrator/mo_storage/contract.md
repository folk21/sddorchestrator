---
type: Module Contract
title: Durable Run Evidence Contract
description: Transactional SQLite evidence for task runs, attempts, external intents and usage.
---
# Durable Run Evidence Contract

## Public API and ownership

`mo_storage.api` exports immutable run, attempt, operation, usage, event, change-journal
and artifact-reference DTOs plus `RunStoreProtocol` and stable `EvidenceError` codes.
`mo_storage.sqlite_store.SqliteRunStore` is the local implementation. It never invokes
models, source-mutating Git commands or `apatch` and never updates `STATE.json`.
The caller chooses an **absolute private runtime database path** outside tracked
sources. The database, parent directory and stored artifacts must be restricted
to the current owner. Schema version 1 is explicit; unknown existing schemas fail
closed rather than being silently overwritten.

## Durable external operation intent

A task run is bound to a selected task, plan digest, Git base, branch and local run ID.
An attempt has a numbered identity and independently recorded result. Before
calling `apatch`, the caller MUST persist `OperationIntent` using `record_intent`.
The initial observed outcome is `UNKNOWN`: a crash or disconnect leaves a durable
recovery signal rather than permission to replay the operation. After confirmed
external evidence, `observe_operation` may record a result. `CONFIRMED` requires
exit code zero and a separately observed status-output SHA-256. These fields
are necessary but not sufficient: the caller MUST verify the actual matching STS,
branch and external stage before submitting a confirmed result. The persistence
layer cannot validate remote or tool-specific claims itself.

Duplicate identical run-attempt introductions and operation intents are idempotent;
conflicting records, previously reconciled operations and incompatible status
transitions are rejected. An attempt cannot become `COMPLETED` while any of its
external operations is `UNKNOWN`, `INTERRUPTED`, `FAILED`, or `BLOCKED`. The latter
two outcomes produce `OPERATION_NOT_CONFIRMED`; unresolved effects retain the
`OPERATION_UNRESOLVED` refusal. One PATCH basename can have only one recorded
`APL` intent across the database, including attempts that have no confirmed
result. A reopened process can query pending intents as `UNKNOWN` and must
reconcile with external STS before permitting another side effect.

`REVIEW_REQUIRED` requires a completed latest attempt, no active attempts, no
unresolved operation in the run, and only confirmed external operations in the
latest attempt. Otherwise `finish_run` refuses with `RUN_REVIEW_UNVERIFIED` and
keeps the run open. Earlier explicitly failed attempts may precede a successful
bounded correction; their `UNKNOWN` or `INTERRUPTED` effects still block review.
`run` and `attempt` statuses are distinct from developer acceptance; no API
marks a scope or feature accepted. `REVIEW_REQUIRED` is a local run outcome only.

## Usage, events and change journal

`UsageEvidence` stores nullable input/output/reasoning/cache counters with
`measured`, `estimated` or `unknown` provenance. Unknown counters remain SQL NULL;
zero is allowed only as an actual measurement or estimate. This is not an API
cost ledger and does not turn ChatGPT subscription use into dollar charges.
`EvidenceEvent` persists short identifier fields only, never raw prompts,
source contents, unredacted logs or free-form diagnostics. Full diagnostics may
be stored separately through `mo_artifacts` and referenced by opaque ID.
`ChangeJournalEntry` indexes sorted changed paths, pinned source revision,
optional resulting Git SHA and diff-artifact ID. Git remains the change history.

## Limits and failure behavior

The SQLite store uses foreign keys and `BEGIN IMMEDIATE` transactions for
mutations. Disk-full, locked-database or OS errors propagate rather than becoming
success. It does not hold a workspace lock across external subprocess execution.
The future T09 orchestrator must coordinate single-writer ownership, persist
intent before side effects, and reconcile STS after restart. A partial T08 store
alone does not implement crash-safe automated `apatch` recovery. Runtime SQLite,
journals and artifact files are not repository PATCH payloads.

Regression scenarios in `tests/test_run_persistence.py` are deferred under the
current `DEVELOP` task policy. They are not accepted verification evidence.
