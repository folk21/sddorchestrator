# MVP01-T05 — Implementation Plan (Draft)

- **Status:** DRAFT; not selected or authorized.
- **Task:** [Requirements](../tasks/task-05-change-validation.md).
- **Sub-spec:** [MVP-01](../subspec.md).
- **Dependencies:** MVP01-T01.

## Implementation boundary

Normalized safe additions, edits and deletions tied to explicit base-content identity.

## Existing files and proposed ownership

- Proposed: `src/sddorchestrator/m_changes/` with `api.py`, `contract.md`.
- Relevant test fixture files under `tests/`.

All `m_*` modules added by this task must own `api.py` (`typing.Protocol` when a real replaceable boundary exists) and `contract.md`. Imports from peer modules must go through `api.py`. The paths above are proposals, **not claims that files/modules already exist**.

## Public contracts and integration design

Before implementation, inspect the listed existing code, its `api.py`/`contract.md` boundaries and tests. If this task introduces or modifies a public interface, define consumer-visible inputs, outputs, errors, side effects, dependency direction, and negative contract tests. Keep exact types in `api.py` and consumer-facing semantics in `contract.md`, without predetermining unrelated implementation details.

### Specific gates

- Exact base contents/hash matching; no fuzzy hunks.
- Reject absolute/traversal paths, symlinks, binary/runtime secrets and .git/.apatch.
- Detect duplicate path conflicts, edit/delete overlap and scope expansion.

## Test inventory and evidence

- Apply exact valid patch to isolated in-memory/fake workspace.
- Stale hunk, rename/delete ambiguity, disallowed path/symlink cases.
- Unmodified files omitted and no writes on validation failure.

Use the task acceptance IDs as evidence labels. Add behavior-driven failing tests before the implementation where applicable; preserve architecture checks and run `sh ./run-tests.sh` plus approved task-specific checks. Record actual command output, limitations, and any required manual approval. No invented test passes.

## Execution and security policy

No external model or apatch execution.

Do not change the umbrella, sub-spec, unrelated tasks, SDD acceptance or publication policy as a side effect of this task. A capability or contract inconsistency is a `BLOCKED` result requiring a separately reviewed decision.

## Completion rule

Task completion needs the applicable test evidence, a verified handoff/checkpoint and explicit developer acceptance as prescribed by the current SDD policy. This document is not evidence of completion.
