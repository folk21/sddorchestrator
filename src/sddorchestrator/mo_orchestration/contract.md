---
type: Module Contract
title: Single-Task Orchestration Contract
description: Bounded selected-task composition, context export, and durable local handoff evidence.
---
# Single-Task Orchestration Contract

## Task loop

`TaskLoopProtocol` composes independently authorized task selection, bounded
context, an injected model executor, ChangeSet validation, ZIP handoff and
persistent run evidence. The selected task, plan, source SHA, branch, area,
feature IDs and change scope remain pinned across additional context requests.
All proposal routes share the task/context identity and completed-reply checks.
Single-task and batch model delivery require independently host-supplied
`approved_read_paths` on the trusted task scope, in addition to task authorization.
An exact file or explicit directory prefix (trailing slash) is required for every
actual fragment; requested and authorized extra reads may extend the scope.
Repository navigation metadata does not grant disclosure rights. Scope grants
are not inferred from the generated manifest. Empty grants refuse dispatch; local
manual export remains separate and does not authorize external sharing.
Single-task, batch and native fixture dispatch use the same guarded invocation
boundary; each caller supplies its own trusted identity checks and transport.
A known model-protocol failure is eligible for caller-specific handling only if
post-dispatch identity is still verified. A changed task or an uncertain dispatch
cannot publish a proposal or trigger a retry. Completed
replies must match the requested model and base and respect the output bound.
Mode-specific provider, usage and capability checks remain separate. Models
cannot approve tasks or widen write permission; stale responses or Git drift fail
before handoff.

Runs acquire a nonblocking checkout-directory lock in addition to the external
owner-private lock path. Cooperating local processes cannot bypass it by choosing
another lock filename. Unsupported POSIX locking fails closed; it does not lock
other Git worktrees, noncooperating tools or remote hosts. Runs allow at most
three model calls, two
allowlisted context rounds and one verified candidate ZIP. `NEEDS_CONTEXT`
accepts exactly a JSON `paths` array of up to eight unique authorized paths;
repeated keys, repeats and exhausted budgets block. Both single-task and batch
continuations preserve every prior context fragment and its identity; additions
must be requested and allowlisted. Failed model/validation/handoff operations
never yield a successful candidate. All proposal entry points use the shared
candidate validation and review-only publication transaction in `mo_handoff`.
All three routes recheck their task/source identity between validation and
publication and after publication; batch also independently checks injected
handoff observations. Contradictory returned artifact or post-publication identity
is `UNKNOWN`, not a retryable validation failure. Single and batch
usage evidence use the same reported/unknown accounting. A valid ZIP yields `REVIEW_REQUIRED`, not
applied, checked, committed or accepted code.

## External and operator boundaries

Local `apatch` integration is disabled by default. Explicitly authorized
DEVELOP follow-ups require verified predecessor identity, branch, ZIP and an
injected client. SQLite operation intent is recorded before every `APL`, `FMT`
or `CMT`. Single-task and batch share the confirmation rule for operation, exit
code, matching PATCH/branch/phase, conflict-free STS and status digest; uncertain
results stop with `UNKNOWN`, without automatic retry. Independent adapter and
batch Git evidence remain required.
Initial `BRN`, canonical `CHK`, remote publication and model-driven repairs are
not exposed by this loop.

`OperatorApprovalFile` reads an external owner-only JSON decision pinned to the
canonical repository, clean Git HEAD and branch in schema v2. It rechecks
the identity at assessment; independent SDD selection still rejects unapproved
or DRAFT tasks. `ContextPreparationProtocol` exports the same bounded source snapshot
to a new private file outside the checkout, without model, `apatch`, test or
Git side effects. There is no public live `task run` CLI.

## Offline pilot review

`PilotProposalReviewer` reviews already captured model evidence only. Its
default security inspector always blocks; injected positive claims alone do
not authorize host isolation or execution. Before review-only ZIP production,
it verifies approved task, source/manifest, clean branch, allowed change paths,
completed capture, matching model/base and safe external destination. Parent
path aliases may resolve canonically, but output-target changes or symlinks
are rejected. Independent ChangeSet and ZIP checks, plus post-handoff Git
identity checks, remain mandatory; uncertain effects return `UNKNOWN`.
The reviewer does not launch Codex, execute `apatch` or grant acceptance.

`review_native_fixture` accepts a trusted `PilotNativeReviewRequest` and a
separately injected selected-task source and native fixture transport. It does
not accept detached native candidate and capture pairs through the isolated
review entry point. The exact task and plan, approved dependencies, Git identity,
manifest, change scope, native workspace evidence and external destination are
pinned before a single fixture call. The approved manifest digest must match
recomputed fragment hashes and canonical single-task identity, not merely an
asserted digest field. The default preflight refuses before
transport dispatch. Missing adapters, mismatched identity or an unsafe scope
block; source or destination drift and uncertain effects after dispatch prevent
handoff. Only the candidate returned with the completed observation by that
trusted fixture transport enters the existing ChangeSet and ZIP checks. Model
refusals, missing or invalid proposals, timeouts and cancellation do not publish
a ZIP; no retry or workspace-copy fallback occurs. The result is review-only,
not a live execution authorization. No production native transport, CLI or
batch integration is composed.

## Offline batch coordination

`BatchCoordinatorProtocol` accepts one independently authorized target and an
immutable session envelope. All collaborators are trusted composition inputs;
there is no built-in live worker or initial-branch execution adapter. The public
batch CLI exposes read-only preview and status; its default run path refuses
with `BATCH_LIVE_EXECUTION_UNAVAILABLE`. An independently authorized host may
compose the coordinator with trusted adapters; CLI arguments do not grant
execution authority. The worker must independently enforce isolation and its
profile's resource limits; profile resolution and an offline fixture do not
prove them.

A session uses the same checkout-directory and owner-private lock boundary, the same
SQLite journal for task attempts and operation intents, and unique external ZIP
destinations. It selects one eligible CODE/DEVELOP task at a time through the
batch selector and independently checks the current Git identity and operation
authorization. The authorized scope and profile policy are pinned to the session;
new revisions require fresh authorization. The work and retry aliases must
resolve to the same execution mode. A model call receives one validated context
archive and only bounded controller-classified diagnostic codes. This boundary
uses the structured PATCH reply format; the independent candidate normalizer
retains its other explicitly declared formats. The coordinator never widens
write scope, edits tests directly or changes executor/mode.

`iterations` counts distinct committed task outcomes, not attempts. Each task
has one work-profile attempt and at most `retry_on_fail` additional attempts.
Only known fixable transport-decoding, candidate-validation and independently
classified check failures may use the retry profile. Additional-context rounds
use their own per-attempt limit, keep the same profile and write scope, and are
also covered by the durable session model-call budget. A reserved call slot
counts even if interruption leaves actual dispatch uncertain. The session time
budget is enforced at stage boundaries; an in-flight local operation remains
subject to the adapter's independently bounded timeout. Unknown usage is not
zero. Failure diagnostics use the existing private artifact writer.

The local workflow adapter must use fresh recovery-planning evidence and
preflight its required configured stages before starting `APL`. It must
independently revalidate the exact ZIP, authorization, Git identity, STS and current
changed paths against the approved write scope before each side effect. Only `APL`, initial `BRN`, optional `FMT`, `CHK` and
`CMT` may be invoked, in that order; no remote operations or direct Git mutation.
The coordinator persists each intent before calling the adapter and checks
observed stage identity and Git state before recording confirmation. It advances
the operational cursor only after confirmed `CHK`, `CMT` and a clean resulting
feature HEAD. It does not advance `STATE.json`; the next task must independently
pass the selector's checkpoint and dependency gates.

A confirmed fixable check failure may wait for separately authorized external
recovery. Until the adapter verifies restoration of the original clean pinned
baseline, predecessor status and compatible patch registry, the report is `BLOCKED` with a still-running
journal session; the failed attempt and diagnostics are durable. A correction
requires a new ZIP and fresh context, never replay of the failed ZIP. The
coordinator performs no rollback or dirty-worktree context construction. No
concrete recovery adapter for this restoration is provided by the offline
foundation. A restart at a fully journaled boundary rechecks the predecessor;
a partially recorded attempt stops as `UNKNOWN` after read-only inspection,
without inventing missing confirmation or repeating an effect. Terminal sessions
are read-only. Normative acceptance and final clean-HEAD verification remain
separate developer decisions.
