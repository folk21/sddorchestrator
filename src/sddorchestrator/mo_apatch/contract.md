---
type: Module Contract
title: Local apatch Workflow and Recovery Contract
description: Bounded local apatch stages, observed status parsing and non-replay recovery.
---
# Local apatch Workflow and Recovery Contract

## Local operations

`ApatchClientProtocol` accepts an independently verified `HandoffResult`, a pinned
Git repository, predecessor PATCH identity, task run type and explicit local
operation authorization. Caller authorization does not replace developer approval
or task policy. The adapter does not invoke a model, mutate Git directly, create
the initial feature branch or publish remotely (`PSH`, `PR`, `MRG`, `SYN`).

Follow-up `APL` requires a regular ZIP matching its SHA-256 and embedded metadata,
a clean expected HEAD/branch and fresh, conflict-free predecessor `STS` at
`committed`. An already applied or uncertain ZIP must not be replayed. Subsequent
`FMT`, `CHK` and `CMT` require fresh, matching status evidence. `DEVELOP` forbids `CHK` by default; a separately authorized batch check
can run `CHK` and requires a verified result before `CMT`. Otherwise, an
unchecked `CMT` requires the installed guarded `disabledWithoutChk=MRG` option. Final clean-HEAD `CHK` is not automated here.

## Status and failure semantics

`STS` parsing requires one recognized report, matching PATCH and verified branch
identities. A confirmed terminal `synced` status on `main` is readable but cannot
start a local continuation. Unknown formats, mismatched branches or ambiguous
phases block operations; installed CLI compatibility must be verified separately.

A stage is `CONFIRMED` only when process exit, explicit success evidence and
post-operation `STS` agree; otherwise its outcome is `UNKNOWN` or `BLOCKED`.
Unknown effects require external reconciliation before any further side effect.
An in-memory single-`APL` guard is not restart-safe; callers must durably record
operation intent before invoking the external tool.

Subprocess calls use fixed arguments, deadlines, bounded output, no interactive
stdin and process-group cleanup. Raw output remains private; normal diagnostics
expose bounded error codes and output digests, not source or credentials.

## Batch planning and diagnostics

`BatchApatchRecoveryPlanner` returns only advisory local stage order from
trusted Git, `STS`, authorization, installation-compatibility and operation
history evidence. Unknown effects, contradictory status, unsupported launcher
compatibility and remote actions block; initial `APL,BRN` is not executed by
this adapter. The separate batch check grant does not change legacy `DEVELOP`
semantics or authorize publication.

`classify_batch_check` recognizes a bounded failed `CHK` only when local
process evidence, fresh status and Git identity agree; all other failures
remain `UNKNOWN`. It exposes allowlisted issue IDs and digests, not raw output.
`JournaledBatchApatchClient` records intent before supported local follow-up
operations and records `UNKNOWN` when their results are unavailable. The journal
implementation must be durable and independently reconciled after a restart.
