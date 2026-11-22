---
type: Module Contract
title: SDD Task Selection Contract
description: Read-only task identity, scope, approval and Git-baseline guarantees for mo_sdd.
---
# SDD Task Selection Contract

## Public API

`mo_sdd.api` defines immutable `SelectedTask`, `GitSnapshot`, `TaskAuthorization`,
`TaskSelectionError`, `TaskSourceProtocol`, `GitRevisionReaderProtocol` and
`TaskAuthorizationSourceProtocol`.

`TaskSelector.select(repository)` resolves exactly one `STATE.json.selectedTaskId`
from the selected active workstream's normative `subspec.md` and its explicitly
linked adjacent advisory plan. It returns the selected task section (not the
other tasks' text), plan text, classification, dependencies, feature IDs and the
observed clean Git HEAD and branch. The `type`, `area` and `runType` fields
are read from the selected plan's front matter and must exactly match the
normative sub-spec task classification; no plan header can override approved
requirements or task authorization.

## Authorization boundary

The caller must inject a **trusted, independent** `TaskAuthorizationSourceProtocol`.
It must obtain developer approvals and verified predecessor completion from
operator-controlled evidence, not from the model, task documents, planned
feature cross-references or the mere presence of a ZIP/commit. This module
neither persists approvals nor infers them from `STATE.json`. A missing,
mismatched or insufficient decision raises `TaskSelectionError`; no executor
should run after such a failure. The current project checkpoint still selects
T01 and its local feasibility evidence is incomplete.

## Read-only and failure behavior

The selector validates the JSON Schema, exact workstream selection, unique task
heading/table entry, approved task status, plan link and role-specific Markdown
metadata, including strict plan-to-sub-spec classification consistency. It rejects a symlink in any referenced path, missing or oversized
files, ambiguous task identifiers, stale Git revisions, dirty worktrees,
incomplete dependencies, and unauthorized selections. `LocalGitRevisionReader`
uses bounded read-only Git invocations with optional locks disabled, verifies
the canonical checkout root against the canonical caller path (including
OS-level aliases of ancestor directories), and observes HEAD, branch and
worktree state. The selector
rechecks the Git snapshot after reading files to detect drift.

No operation writes repository files, changes the Git index/branch, executes
model code, runs tests, invokes `apatch`, or authorizes a later task. All
failures use a stable `TaskSelectionError.code` without echoing source content
or credentials. Git cleanliness is a selection prerequisite, not a claim of
complete security against concurrent modifications.
