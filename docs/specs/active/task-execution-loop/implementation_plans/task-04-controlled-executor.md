# MVP01-T04 — Implementation Plan (Draft)

- **Status:** DRAFT; not selected or authorized.
- **Task:** [Requirements](../tasks/task-04-controlled-executor.md).
- **Sub-spec:** [MVP-01](../subspec.md).
- **Dependencies:** MVP01-T01, MVP01-T03.

## Implementation boundary

A process adapter that emits typed PATCH/NEEDS_CONTEXT/BLOCKED outcomes or reports an unsupported safe mode.

## Existing files and proposed ownership

- Proposed: `src/sddorchestrator/m_executors/` with `api.py`, `contract.md`.
- Proposed CLI adapter code owned by executor; public context input from `m_context/api.py`.
- Tests with fake CLI process; no real account needed in unit tests.

All `m_*` modules added by this task must own `api.py` (`typing.Protocol` when a real replaceable boundary exists) and `contract.md`. Imports from peer modules must go through `api.py`. The paths above are proposals, **not claims that files/modules already exist**.

## Public contracts and integration design

Before implementation, inspect the listed existing code, its `api.py`/`contract.md` boundaries and tests. If this task introduces or modifies a public interface, define consumer-visible inputs, outputs, errors, side effects, dependency direction, and negative contract tests. Keep exact types in `api.py` and consumer-facing semantics in `contract.md`, without predetermining unrelated implementation details.

### Specific gates

- No direct OpenAI API or homemade OAuth; existing ChatGPT CLI login only.
- Strict no-tool/read-only distinction; no writes or arbitrary workspace traversal.
- Timeout, cancellation, bounded output, missing fields, usage accuracy/unknown.

## Test inventory and evidence

- Valid PATCH and NEEDS_CONTEXT/BLOCKED parse.
- Malformed/truncated output, timeouts and denied mode.
- Proof of no protected-file access for a real live route, or documented unsupported verdict.

Use the task acceptance IDs as evidence labels. Add behavior-driven failing tests before the implementation where applicable; preserve architecture checks and run `sh ./run-tests.sh` plus approved task-specific checks. Record actual command output, limitations, and any required manual approval. No invented test passes.

## Execution and security policy

Controlled mode only if separately proven; no shell Git/editor tools delegated to LLM.

Do not change the umbrella, sub-spec, unrelated tasks, SDD acceptance or publication policy as a side effect of this task. A capability or contract inconsistency is a `BLOCKED` result requiring a separately reviewed decision.

## Completion rule

Task completion needs the applicable test evidence, a verified handoff/checkpoint and explicit developer acceptance as prescribed by the current SDD policy. This document is not evidence of completion.
