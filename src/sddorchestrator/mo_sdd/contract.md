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

Authorization and verified predecessor completion must come from independently
injected trusted operator evidence, not the model, task documents, ZIPs or
commits. Missing authorization, malformed or inconsistent references, DRAFT
tasks, incomplete dependencies, symlinks, excessive files, dirty/stale Git or
source drift fail with a stable `TaskSelectionError.code`.

Git inspection is read-only and checks canonical repository identity, including
safe ancestor path aliases. Selection neither persists approval nor executes
models/tests/`apatch`, changes Git, or authorizes subsequent tasks.

Batch task selection is a separate, read-only opt-in API. `BatchTaskSelector`
requires an activated `batch-task-implementation` checkpoint, clean pinned Git
identity, approved normative task/plan and full subject-and-body commit message.
Its `feature_branch` comes only from the sub-spec and must match independently
trusted authorization. Durable completed/interrupted task evidence is injected
through `BatchProgressSourceProtocol`; an interrupted or inconsistent history
blocks progression. Only the earliest incomplete, explicitly permitted task may
be returned. No model reply, CLI flag, commit or ZIP is authorization or proof
of completion; checkpoint changes remain external and never occur in selection.
