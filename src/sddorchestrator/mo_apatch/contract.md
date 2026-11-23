---
type: Module Contract
title: Local apatch Workflow and Recovery Contract
description: Bounded local apatch stages, observed status parsing and non-replay recovery.
---
# Local apatch Workflow and Recovery Contract

## Public boundary

`mo_apatch.api` defines immutable `ApatchStatus`, `GitState`, `CommandResult`,
`StepResult`, `ApatchLimits`, `LocalWorkflowRequest`, `StepOutcome`, error codes,
and injectable `CommandTransportProtocol`, `GitStateReaderProtocol`, and
`ApatchClientProtocol`. `mo_apatch.client.LocalApatchClient` implements local
stage execution using `mo_apatch.transport.SubprocessApatchTransport` and a read-only
`mo_apatch.transport.LocalGitStateReader`. `mo_apatch.recovery` parses and classifies observed STS
output without importing private apatch Python modules.

The executable must be the trusted external `apatch` CLI. The client never
calls direct Git mutations or remote publication. Read-only Git inspection
checks repository root, branch, HEAD and cleanliness. `apatch` alone owns APL,
FMT, CHK, CMT and Git lifecycle effects. No model is invoked.

## Caller inputs and authorization

`LocalWorkflowRequest` contains an independently verified `HandoffResult`
from the public `mo_handoff.api`, a Git repository root, the exact predecessor
PATCH basename for follow-ups, `DEVELOP` or `ACCEPT`, and an explicit trusted
`authorize_local_operations` flag. This flag does not grant developer approval
or elevate task policy; the outer orchestrator must enforce both gates.

Before applying a follow-up, the client checks the existing regular ZIP,
its SHA-256 and core embedded metadata, the clean pinned Git HEAD and branch,
and a fresh `apatch STS` showing the predecessor at `committed` with no conflict.
The APL command supplies the verified absolute ZIP path, not a potentially
ambiguous basename lookup; installed-tool compatibility must be probed.
Only one new `APL` is attempted per client instance. The in-memory non-replay
guard is not durable across restarts; T08 must persist an operation intent
before enabling unattended operation. Existing/same ZIPs are never replayed. First
patch `APL,BRN` is deliberately not auto-executed without a separately
verified base-branch and installed-tool preflight.

After APL, an explicit caller may continue with `FMT`, `CHK` or `CMT` only
when a fresh matching STS proves the relevant phase. `DEVELOP` refuses CHK
and permits deferred-check CMT only via the installed tool's guarded
`disabledWithoutChk=MRG` argument. `ACCEPT` requires a verified phase before
CMT; the required clean-HEAD CHK after commit remains a separate final gate
not automatically executed by this partial client. Branch mismatch, ambiguous phase, conflicting status, missing handoff,
unknown source identity and unapproved operations all fail closed.

## External result and recovery

`STS` is a human-readable display in the inspected reference version, not a
versioned JSON API. Parsing requires exactly one recognizable status block,
matching PATCH identity, known phase and verified current/actual feature branch.
A terminal `synced` report may identify the verified current checkout as `main`
while retaining the verified original feature branch, provided the patch is
recorded as applied. This permits read-only inspection only: a different current
branch still blocks all local continuations. Unknown shapes are rejected. The
adapter should be version-probed on the operator installation before being
enabled in a real task loop.

An action is `CONFIRMED` only when process exit, explicit operation-success
marker and observed post-operation STS all agree. Otherwise the result is
`UNKNOWN`, even when there may have been side effects. The caller MUST inspect
current STS and operator evidence before any continuation, and MUST NOT repeat
an uncertain APL. No remote state is inferred from STS, and `PSH`, `PR`,
`MRG`, `SYN` are never exposed as stage operations.

The subprocess adapter uses fixed argument vectors, a deadline, bounded
combined stdout/stderr, no interactive stdin and process-group cleanup.
Raw command output is private evidence; normal events and errors carry only
bounded error codes and cryptographic output digests. An unverified local
installation or unknown status shape remains an operational blocker, not an
accepted or completed SDD task.

## Verification inventory

`tests/test_apatch_lifecycle.py` provides deferred fake CLI/Git scenarios for
follow-up APL, preflight mismatch, unauthorized and remote operations, stale
or conflicting STS, CHK deferral, side-effect uncertainty, timeout and no
blind replay. These tests are NOT RUN in the active `DEVELOP` policy. Actual
installed `apatch` compatibility, live failure recovery and final clean-HEAD
canonical CHK remain independent acceptance evidence.
