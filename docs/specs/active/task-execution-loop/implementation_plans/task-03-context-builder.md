# MVP01-T03 — Implementation Plan (Draft)

- **Status:** DRAFT; not selected or authorized.
- **Task:** [Requirements](../tasks/task-03-context-builder.md).
- **Sub-spec:** [MVP-01](../subspec.md).
- **Dependencies:** MVP01-T02.

## Implementation boundary

Reproducible context assembly from task references, module public contracts and relevant implementation/test files under a declared policy.

## Existing files and proposed ownership

- Proposed: `src/sddorchestrator/m_context/` with `api.py`, `contract.md`.
- Existing: public task metadata from `m_sdd/api.py`; tests under `tests/`.
- Proposed target-repository rules: `.sddorchestrator/context.yaml` (schema only if approved).

All `m_*` modules added by this task must own `api.py` (`typing.Protocol` when a real replaceable boundary exists) and `contract.md`. Imports from peer modules must go through `api.py`. The paths above are proposals, **not claims that files/modules already exist**.

## Public contracts and integration design

Before implementation, inspect the listed existing code, its `api.py`/`contract.md` boundaries and tests. If this task introduces or modifies a public interface, define consumer-visible inputs, outputs, errors, side effects, dependency direction, and negative contract tests. Keep exact types in `api.py` and consumer-facing semantics in `contract.md`, without predetermining unrelated implementation details.

### Specific gates

- Read scope distinct from change/execution scope.
- Stable ordering/deduplication; content hashes and reason for each included file.
- NEEDS_CONTEXT allow/deny policy and explicit exhaustion of context budget.

## Test inventory and evidence

- Small deterministic fixture selects expected contracts.
- Traversal/symlink/excluded file and oversized-context rejection.
- Repeated request budget and cross-repository access denial.

Use the task acceptance IDs as evidence labels. Add behavior-driven failing tests before the implementation where applicable; preserve architecture checks and run `sh ./run-tests.sh` plus approved task-specific checks. Record actual command output, limitations, and any required manual approval. No invented test passes.

## Execution and security policy

Read-only deterministic service; no model execution.

Do not change the umbrella, sub-spec, unrelated tasks, SDD acceptance or publication policy as a side effect of this task. A capability or contract inconsistency is a `BLOCKED` result requiring a separately reviewed decision.

## Completion rule

Task completion needs the applicable test evidence, a verified handoff/checkpoint and explicit developer acceptance as prescribed by the current SDD policy. This document is not evidence of completion.
