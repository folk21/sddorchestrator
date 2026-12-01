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

Use **one feature branch** for an unfinished workstream. Stabilization continues the existing native-policy branch after STS confirmation. An initial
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

Authorized `DEVELOP` work runs early static and focused checks; canonical
`CHK` may be run when explicitly authorized. Final clean-HEAD `CHK` remains
mandatory before separately authorized publication. `skipApproves=true` affects
confirmation prompts, **not** safety checks or publication authorization.

## What the partial programmatic adapter can do

The typed `mo_apatch` client supports status inspection and restricted local
follow-up `APL`, `FMT`, `CHK` and `CMT` with a bounded transport. It is not a
complete installed-tool integration: the current client assumes the
`sddorchestrator` ZIP naming/root convention, requires an existing feature
branch, and has no initial `BRN` or final clean-HEAD check runner. Do not use
it for automatic application in unrelated target repositories. No public CLI
invokes the adapter. The [module contract](../src/sddorchestrator/mo_apatch/contract.md)
owns the implemented boundary.

The upstream reference snapshot at commit
`9bb60d4d5bd0ecbead250a7b2ed8711915a59f31` (2026-11-25) provides the following
consumer contracts to verify against the actual installed tool before enabling
local automation:

| Boundary | Integration consideration |
| --- | --- |
| `op=STS patch=NAME.zip` | Select a specific patch; human-readable evidence, not a machine-stable status API. `Checks passed: YES [RECORDED]` is a saved checkpoint, not current byte verification. `Commit` displays a 12-character prefix; independently compare the actual full Git HEAD. |
| `op=AUD` | Read-only local history reconciliation; `verifyRemote=true` explicitly adds remote reads. Never use audit as authorization or automatic repair. |
| `goal=CHECKED` / `goal=COMMITTED`, `planOnly=true` | Upstream has guarded planning and commit-scope checks. Preview does not authorize execution; do not delegate without verifying exact planned effects and configured hooks. |
| `FMT`, `CHK`, `REV` | Formatting invalidates checks/review; CHK must be read-only; configured required review may block CMT. Never override gates to force progress. |
| ZIP and history | Upstream binds archive identity, planned/effective branch, application journal and predecessor history. Do not rewrite its private state or reconstruct a missing registry from guesses. |
| Result and recovery | Exit code, action marker and phase alone cannot establish the exact effect. Reconcile actual Git and selected-patch evidence; unknown effects stop. |

Keep this as an external CLI boundary. Do not import or vendor upstream private
Python modules, duplicate its state machine or assume the reference snapshot
is the locally installed build. `STS` may record tool-wide progress outside the
checkout even when it makes no Git/worktree changes. Verify installation,
configuration, diagnostics, required review and configured base before use.

## Batch planning and recovery

The offline coordinator owns task ordering, budgets and durable intent/outcome
records. Its injected local adapter must reconcile fresh Git and `apatch`
evidence before each authorized effect. It does not supply an installed-tool
adapter for the full initial-branch or recovery lifecycle.

| Observed state | Required handling |
| --- | --- |
| Confirmed `APL`, failed `FMT` or `CHK` | Inspect STS/Git, correct the existing applied checkout, then resume the failed stage without replaying APL. |
| New corrective ZIP | Use a unique follow-up on the verified unfinished branch, with compatible registry and source identity. |
| Unknown or interrupted effect | Stop; inspect actual state and journal before any additional mutation. |
| Confirmed `CHK` and `CMT` | Independently verify resulting clean HEAD and next task eligibility. |
| Terminal synchronized base | Inspection only; a new feature needs a new eligible branch lifecycle. |

A confirmed repairable check failure does not prove rollback. The batch
coordinator waits for separately authorized restoration of the original clean
pinned baseline before generating another candidate. It does not restore or
replay a failed ZIP itself. See [session status](INSTALLATION.md#session-evidence-status-and-resume).

## Live Pilot review-only handoff (draft)

The [Live Codex Pilot](specs/planned/codex-live-pilot/subspec.md) targets a
review-only ZIP through the existing candidate validation boundary. Offline
fixtures do not grant live or local-operation authority. Independently review
the actual ZIP, source identity and installed-tool evidence before any separate
application decision.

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
