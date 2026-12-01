---
type: Module Contract
title: SDD Task Selection Contract
description: Read-only task identity, scope, approval and Git-baseline guarantees for mo_sdd.
---
# SDD Task Selection Contract

`TaskSourceProtocol` resolves exactly one selected active-workstream task from
`STATE.json`, its normative `subspec.md` section and linked adjacent plan. It
returns pinned clean Git HEAD/branch, task classification, dependencies, feature
IDs and only the selected task/plan text. Plan `type`, `area` and `runType`
must match the normative task; a plan cannot override approval or requirements.
Runtime reads state, schema, spec and plan through the shared committed source
reader. Standalone structural validators intentionally read working documents;
synthetic parser fixtures may inject a trusted reader.

Both selectors interpret the same task table, sections, unique plan links and
full task identifiers. Dependencies are explicit comma-separated full IDs (or
`None`), referring only to earlier declared tasks; unknown, repeated, forward
or cyclic references and inconsistent table/section metadata are refused.
Execution prerequisites are separate policy gates, not dependency identifiers.
Duplicate JSON object keys and YAML mapping keys are refused. SDD YAML
metadata uses unique string keys without aliases or merge keys. Checkpoint
schemas are self-contained Draft 2020-12 documents; reference keywords (including
local references) are refused rather than resolved. Runtime and standalone
checkpoint validation share that offline restriction.

Authorization and verified predecessor completion must come from independently
injected trusted operator evidence, not the model, task documents, ZIPs or
commits. Each authorization binds the canonical repository, task or permitted
tasks, source commit and branch; the single-task source receives the observed
snapshot at assessment. Missing authorization, malformed or inconsistent references, DRAFT
tasks, incomplete dependencies, symlinks, excessive files, dirty/stale Git or
source drift fail with a stable `TaskSelectionError.code`.

Git inspection is read-only and checks canonical repository identity, including
safe ancestor path aliases. SDD reads use shared project path classification;
canonical operator metadata remains readable. Selection neither persists approval nor executes
models/tests/`apatch`, changes Git, or authorizes subsequent tasks.

Batch task selection is a separate, read-only opt-in API. `BatchTaskSelector`
requires an activated, eligible workstream checkpoint, clean pinned Git
identity, approved normative task/plan and full subject-and-body commit message.
Its `feature_branch` comes only from the sub-spec and must match independently
trusted authorization. Durable completed/interrupted task evidence is injected
through `BatchProgressSourceProtocol`; an interrupted or inconsistent history
blocks progression. Only the earliest incomplete, explicitly permitted task may
be returned. No model reply, CLI flag, commit or ZIP is authorization or proof
of completion; checkpoint changes remain external and never occur in selection.
