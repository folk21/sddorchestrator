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
Models cannot approve tasks or widen write permission; stale responses or Git
drift fail before handoff.

Runs require an external private lock path, at most three model calls, two
allowlisted context rounds and one verified candidate ZIP. `NEEDS_CONTEXT`
accepts exactly a JSON `paths` array of up to eight unique authorized paths;
repeats and exhausted budgets block. Failed model/validation/handoff operations
never yield a successful candidate. A valid ZIP yields `REVIEW_REQUIRED`, not
applied, checked, committed or accepted code.

## External and operator boundaries

Local `apatch` integration is disabled by default. Explicitly authorized
DEVELOP follow-ups require verified predecessor identity, branch, ZIP and an
injected client. SQLite operation intent is recorded before every `APL`, `FMT`
or `CMT`; uncertain results stop with `UNKNOWN`, without automatic retry.
Initial `BRN`, canonical `CHK`, remote publication and model-driven repairs are
not exposed by this loop.

`OperatorApprovalFile` reads an external owner-only JSON decision pinned to the
clean Git HEAD; independent SDD selection still rejects unapproved or DRAFT
tasks. `ContextPreparationProtocol` exports the same bounded source snapshot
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
