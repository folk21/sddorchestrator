---
type: Reference Guide
title: External apatch Integration
description: Incremental ZIP handoff, local recovery boundaries and Git lifecycle ownership.
---
# External apatch Integration

`apatch` is an independently installed, developer-controlled tool. It owns
applying ZIPs, formatting, canonical checks, Git branches/commits and remote
GitHub operations. SDD Orchestrator does **not** vendor or replace it.

## ZIP handoff and source identity

The initial starter archive is a complete repository starter, **not** an
`apatch` PATCH. A later incremental handoff is a ZIP containing only added or
modified complete regular files under one `sddorchestrator/` root and one
reserved `sddorchestrator/.apatch/params.json`. Its schema-v1 metadata names
the repository, feature branch, exact ZIP basename and full commit message.
Only verified tracked removals belong in optional `delete_paths`; there are no
placeholder deletion members. `base_commit` is optional and must never be
guessed. The ZIP's final SHA-256 is reported separately, not embedded in
`params.json`.

`mo_changes` validates a proposed ChangeSet against source identity, allowed
paths and complete file contents. `mo_handoff` creates and verifies the
incremental ZIP; it does **not** apply it or prove that a model or developer
accepted the task. The installed `apatch` version and existing local registry
remain authoritative; absence of `.apatch/created_patches.txt` in a ZIP is not
a way to bypass a populated local registry.

## Local branch and stage policy

The current MVP-01 workstream uses **one feature branch**. An initial
approved handoff uses `APL,BRN`, while later eligible handoffs use a **new**
ZIP with `APL` and `followup=true` on the same unfinished feature branch,
without another `BRN`. Existing committed changes must not be reapplied.
Confirm current branch, predecessor application and worktree status using the
installed tool before each operation:

```sh
apatch op=STS skipApproves=true
```

`FMT` is mutating and requires an applied, not-yet-committed PATCH. `CHK` is
the canonical read-only check stage. If `APL` reports `ALREADY_SATISFIED` and
`STS` reports `committed` with a clean tree, do **not** rerun `FMT` or `CMT`
for that same ZIP. If `FMT` or `CHK` fails after application, inspect `STS`
and resume the failed step from the existing applied state; never replay
`APL` merely to repeat a check.

The **currently operative** `DEVELOP` policy writes focused tests without
running/debugging them and defers canonical `CHK` until `MVP01-T11`.
Intermediate local commits require the installed tool's approved deferred-
check mechanism (for inspected reference versions,
`disabledWithoutChk=MRG`); it does not remove the final clean-HEAD `CHK`
requirement before any merge. `skipApproves=true` affects confirmation
prompts, **not** safety checks or publication authorization.

## What the partial programmatic adapter can do

`mo_apatch` has a typed client for status inspection, guarded follow-up
`APL` and restricted local `FMT`/`CHK`/`CMT` continuation, plus a bounded
subprocess transport. Its `STS` parser handles a known **human-readable**
status format, not a stable machine API. Exact compatibility with a local
installed `apatch` build has not been established in this project. A terminal
`synced` STS report may show `Current branch: main` while retaining its original
`Actual patch branch: feature/...`; a verified applied `synced` status is
readable for inspection, **not** eligible for another `APL` or local continuation.
Local `STS` output is not independent verification of GitHub publication.

The dependency-injected `mo_orchestration.TaskLoop` can optionally record an
operation intent in SQLite **before** invoking authorized local follow-up
stages. A missing or contradictory result is `UNKNOWN`, blocks further
actions and must be reconciled against actual `STS` and Git state after
restart. SQLite persistence alone does not provide automated safe retries.
The store refuses an attempt marked `COMPLETED` after a failed, blocked or
unresolved external operation. `REVIEW_REQUIRED` requires a completed latest
attempt and no unconfirmed external operations; neither database state is
proof of a successful remote action or developer acceptance.
The library does not expose an initial-branch creation runner, final CHK
pipeline or remote publication controller. The user-facing CLI has **no**
`apatch` execution command.

## Live Pilot review-only handoff (draft)

The [Live Codex Pilot draft](specs/planned/codex-live-pilot/subspec.md)
adds only **offline candidate review** boundaries. Its built-in security
preflight and process transport refuse live execution; no installed
`apatch` command is invoked by these pilot interfaces. The JSONL decoder
classifies already captured private data; it does not make an agent output
or workspace tree trusted.

`PilotProposalReviewer` can call the established independent ChangeSet
validator and ZIP producer only after a separately trusted positive security
gate and pinned task/source checks. The built-in gate always blocks; positive
fake gates exist for test isolation only. If a future authorized pilot emits
a ZIP, its result is `REVIEW_REQUIRED`, not applied, checked, committed,
published or accepted. The operator must validate the actual ZIP, its source
identity and the installed `apatch STS` before any separate `APL` decision.

If a subprocess, cleanup, ZIP, Git or `apatch` effect is uncertain, keep the
outcome `UNKNOWN`, preserve private evidence, reconcile the actual local
status and **do not replay a side-effecting operation blindly**. Neither
pilot observations nor the `--json` CLI flag grant Git or GitHub permissions.

## Publication and acceptance

Push, PR, merge and sync are **not** automatically performed by the current
orchestrator. A push alone is not a merge, successful task acceptance or
confirmation of canonical `CHK` for the final HEAD. The developer separately
reviews and authorizes publication through external `apatch`, only after the
required clean-HEAD checks. Changes to `docs/specs/STATE.json` or feature
acceptance require their own developer decision; `apatch` cannot infer it.

Do not overwrite existing `.apatch/config.yaml` keys blindly. The optional
`scripts/enable-apatch-fmt.py` helper updates a compatible, inspected local
configuration but does not create unknown settings. See
[verification policy](TESTS.md), [installation](INSTALLATION.md) and the
[`mo_apatch` contract](../src/sddorchestrator/mo_apatch/contract.md).
