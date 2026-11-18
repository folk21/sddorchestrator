# MVP01-T09 — Implementation Plan (Draft)

- **Status:** DRAFT; not selected or authorized.
- **Task:** [Requirements](../tasks/task-09-task-loop.md).
- **Sub-spec:** [MVP-01](../subspec.md).
- **Dependencies:** MVP01-T02, MVP01-T03, MVP01-T04, MVP01-T05, MVP01-T06, MVP01-T07, MVP01-T08.

## Implementation boundary

One eligible task can be executed, validated and inspected with a bounded local correction loop and no unauthorized publication.

## Existing files and proposed ownership

- Existing: `m_cli` and bootstrap wiring, existing `m_project`.
- Proposed: `src/sddorchestrator/m_orchestration/` with `api.py`, `contract.md`.
- Other components through their public `api.py` only.

All `m_*` modules added by this task must own `api.py` (`typing.Protocol` when a real replaceable boundary exists) and `contract.md`. Imports from peer modules must go through `api.py`. The paths above are proposals, **not claims that files/modules already exist**.

## Public contracts and integration design

Before implementation, inspect the listed existing code, its `api.py`/`contract.md` boundaries and tests. If this task introduces or modifies a public interface, define consumer-visible inputs, outputs, errors, side effects, dependency direction, and negative contract tests. Keep exact types in `api.py` and consumer-facing semantics in `contract.md`, without predetermining unrelated implementation details.

### Specific gates

- Recovery reconciles apatch STS and confirms branch/patch identities.
- Limit attempts, context requests, elapsed time and log size.
- No SDD acceptance or unapproved Git state advance.

## Test inventory and evidence

- Successful fake model+apatch single task flow.
- Check failure, context request and accepted corrective ZIP.
- Restart with unknown APL state, no remote operation and no false DONE.

Use the task acceptance IDs as evidence labels. Add behavior-driven failing tests before the implementation where applicable; preserve architecture checks and run `sh ./run-tests.sh` plus approved task-specific checks. Record actual command output, limitations, and any required manual approval. No invented test passes.

## Execution and security policy

One authorized task only; local checks, no remote Git by default.

Do not change the umbrella, sub-spec, unrelated tasks, SDD acceptance or publication policy as a side effect of this task. A capability or contract inconsistency is a `BLOCKED` result requiring a separately reviewed decision.

## Completion rule

Task completion needs the applicable test evidence, a verified handoff/checkpoint and explicit developer acceptance as prescribed by the current SDD policy. This document is not evidence of completion.
