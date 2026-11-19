# MVP01-T06 — Produce a verified apatch-compatible ZIP (Draft Task)

- **Status:** DRAFT — requirements approval PENDING; implementation authorization NOT GRANTED.
- **Workstream:** [`MVP-01`](subspec.md).
- **Task ID:** `MVP01-T06`.
- **Normative requirements:** `MVP01-R05`.
- **Dependencies:** `MVP01-T01`, `MVP01-T05`.
- **Implementation plan:** [task_impl_plan_06_zip_handoff.md](task_impl_plan_06_zip_handoff.md).

## Required outcome

Turn a validated `ChangeSet` into exactly one safe incremental archive accepted by the installed external `apatch` contract, with full files, reserved metadata and separately declared tracked deletions.

## Constraints

- Use one target-repository root and one `params.json`, exact ZIP basename, verified branch/provenance and final SHA-256.
- Never package unchanged files, secrets, symlinks, runtime directories or placeholder deletions.
- Preserve registry ordering only when complete local history is verified.

## Non-goals

- No Git application, branch creation, publishing or self-referential archive hash.

## Acceptance oracles

- **MVP01-T06-A01:** A valid produced archive passes independent content/metadata/integrity checks and matches the `ChangeSet`.
- **MVP01-T06-A02:** Unsafe entries, missing provenance, incorrect registry/history or invalid deletions fail before handoff.
