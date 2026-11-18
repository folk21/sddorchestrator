# MVP01-T07 — Implementation Plan (Draft)

- **Status:** DRAFT; not selected or authorized.
- **Task:** [Requirements](../tasks/task-07-apatch-recovery.md).
- **Sub-spec:** [MVP-01](../subspec.md).
- **Dependencies:** MVP01-T01, MVP01-T06.

## Implementation boundary

A local-only apatch adapter that distinguishes successful stages, failures, interrupted/unknown effects and safe continuation.

## Existing files and proposed ownership

- Proposed: `src/sddorchestrator/m_apatch/` with `api.py`, `contract.md`.
- Existing: `docs/APATCH.md` and target apatch version evidence.

All `m_*` modules added by this task must own `api.py` (`typing.Protocol` when a real replaceable boundary exists) and `contract.md`. Imports from peer modules must go through `api.py`. The paths above are proposals, **not claims that files/modules already exist**.

## Public contracts and integration design

Before implementation, inspect the listed existing code, its `api.py`/`contract.md` boundaries and tests. If this task introduces or modifies a public interface, define consumer-visible inputs, outputs, errors, side effects, dependency direction, and negative contract tests. Keep exact types in `api.py` and consumer-facing semantics in `contract.md`, without predetermining unrelated implementation details.

### Specific gates

- Correct ordering APL before BRN, then configured FMT and read-only CHK.
- On failure inspect STS; never reapply the same ZIP after confirmed APL.
- Follow-up ZIP on verified unfinished branch; remote steps forbidden by default.

## Test inventory and evidence

- Scripted fake CLI stages and recorded invocations.
- Failed CHK and ambiguous process failure prevent repeat APL.
- No remote operations invoked under default policy.

Use the task acceptance IDs as evidence labels. Add behavior-driven failing tests before the implementation where applicable; preserve architecture checks and run `sh ./run-tests.sh` plus approved task-specific checks. Record actual command output, limitations, and any required manual approval. No invented test passes.

## Execution and security policy

Local apatch operations only under explicit task authorization.

Do not change the umbrella, sub-spec, unrelated tasks, SDD acceptance or publication policy as a side effect of this task. A capability or contract inconsistency is a `BLOCKED` result requiring a separately reviewed decision.

## Completion rule

Task completion needs the applicable test evidence, a verified handoff/checkpoint and explicit developer acceptance as prescribed by the current SDD policy. This document is not evidence of completion.
