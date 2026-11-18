# MVP01-T10 — Verify the entire MVP-01 execution boundary (Draft Task)

- **Workstream:** `mvp-01-task-loop` / `MVP-01`.
- **Task ID:** `MVP01-T10`.
- **Status:** DRAFT; not selected.
- **Requirements approval:** PENDING; no coding authorization.
- **Dependencies:** MVP01-T09.
- **Normative sub-spec:** [MVP-01](../subspec.md).
- **Individual plan:** [Implementation plan](../implementation_plans/task-10-acceptance-suite.md).

## Scope and observable result

A reproducible disposable-repository test suite for all MVP-01 acceptance oracles.

## Requirement links

`MVP01-R01`, `MVP01-R04`, `MVP01-R06`, `MVP01-R07`, `MVP01-R08`.

## Required behavior and boundaries

Integration verification and evidence package; no new feature scope.

The following are mandatory task-specific outcomes:
- Prove positive result with fake/local CLI and real ZIP contract.
- Prove stale/change-scope/symlink/failed CHK/retry defenses.
- Document live Codex/apatch smoke separately with evidence and explicit operator approval.

## Out of scope

- Approve the sub-spec in place of the developer.
- Unattended remote GitHub publishing.

## Task acceptance oracles

- **MVP01-T10-A01:** Each sub-spec acceptance ID has a test/evidence mapping; unknown checks are explicitly reported.
- **MVP01-T10-A02:** The final report distinguishes implementation evidence from developer acceptance.

## Authorization

This task and its proposed plan are available for developer review only. Neither task selection nor implementation permission is implied by the existence of this file.
