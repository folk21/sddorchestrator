# MVP01-T05 — Validate ChangeSet and exact edits (Draft Task)

- **Status:** DRAFT — requirements approval PENDING; implementation authorization NOT GRANTED.
- **Workstream:** [`MVP-01`](subspec.md).
- **Task ID:** `MVP01-T05`.
- **Normative requirements:** `MVP01-R04`.
- **Dependencies:** `MVP01-T01`.
- **Implementation plan:** [task_impl_plan_05_change_validation.md](task_impl_plan_05_change_validation.md).

## Required outcome

Normalize proposed additions, edits and deletions against a verified baseline, with strict path and content validation. Produce a complete, inspectable `ChangeSet` without mutating protected repository state.

## Constraints

- Reject stale base hashes, overlapping edits, fuzzy application, unexpected paths, special files and out-of-scope changes.
- Distinguish additions, modifications, deletions and moves with complete final file bytes.
- Ensure all validation failures leave the original workspace unchanged.

## Non-goals

- No Git commit, `apatch` packaging, heuristic patch repair or binary file handling.

## Acceptance oracles

- **MVP01-T05-A01:** A valid exact edit produces deterministic final bytes and correct added/modified/deleted paths.
- **MVP01-T05-A02:** Unsafe, ambiguous and stale edits are rejected atomically without modifying the target checkout.
