# MVP01-T06 — Create and verify a compatible apatch ZIP (Draft Task)

- **Workstream:** `mvp-01-task-loop` / `MVP-01`.
- **Task ID:** `MVP01-T06`.
- **Status:** DRAFT; not selected.
- **Requirements approval:** PENDING; no coding authorization.
- **Dependencies:** MVP01-T01, MVP01-T05.
- **Normative sub-spec:** [MVP-01](../subspec.md).
- **Individual plan:** [Implementation plan](../implementation_plans/task-06-zip-handoff.md).

## Scope and observable result

A safe, independently validated ZIP with single repository root, full changed files, required metadata and evidence of its final SHA-256.

## Requirement links

`MVP01-R05`.

## Required behavior and boundaries

Producer of exact apatch archives from already accepted ChangeSets.

The following are mandatory task-specific outcomes:
- params.json schema, exact basename and feature branch; base_commit only when verified.
- delete_paths only for verified tracked removals and never included as placeholder.
- Only justified created_patches registry; archive limits, CRC, ZIP member types and final SHA.

## Out of scope

- Git commit, branch switching, push, review or merge.
- Invent application/registry history.

## Task acceptance oracles

- **MVP01-T06-A01:** A generated ZIP matches the installed apatch contract and can be independently inspected.
- **MVP01-T06-A02:** No unchanged payload, fake SHA, or unverified history appears in the archive.

## Authorization

This task and its proposed plan are available for developer review only. Neither task selection nor implementation permission is implied by the existence of this file.
