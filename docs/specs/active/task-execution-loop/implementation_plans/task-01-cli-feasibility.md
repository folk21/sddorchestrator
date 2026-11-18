# MVP01-T01 — Implementation Plan (Draft)

- **Status:** DRAFT; not selected or authorized.
- **Task:** [Requirements](../tasks/task-01-cli-feasibility.md).
- **Sub-spec:** [MVP-01](../subspec.md).
- **Dependencies:** None.

## Implementation boundary

A versioned, evidence-backed decision on the supported Codex CLI execution mode, structured output format, and installed apatch ZIP/lifecycle integration.

## Existing files and proposed ownership

- Existing: `docs/APATCH.md`, `docs/specs/active/task-execution-loop/`.
- Proposed code: none; research evidence is private or historical decision-only.

All `m_*` modules added by this task must own `api.py` (`typing.Protocol` when a real replaceable boundary exists) and `contract.md`. Imports from peer modules must go through `api.py`. The paths above are proposals, **not claims that files/modules already exist**.

## Public contracts and integration design

Before implementation, inspect the listed existing code, its `api.py`/`contract.md` boundaries and tests. If this task introduces or modifies a public interface, define consumer-visible inputs, outputs, errors, side effects, dependency direction, and negative contract tests. Keep exact types in `api.py` and consumer-facing semantics in `contract.md`, without predetermining unrelated implementation details.

### Specific gates

- Codex CLI identification, login/model availability, output-format and sandbox capabilities.
- Proof or explicit rejection of tool-free Controlled Mode; read-only must not be mistaken for no-tools.
- apatch help/STS, ZIP metadata, registry, FMT/CHK/REV behavior, failure and follow-up conditions.

## Test inventory and evidence

- Document commands/versions and observed output without tokens/secrets.
- Record at least one negative/unsupported capability and selected fallback policy.

Use the task acceptance IDs as evidence labels. Add behavior-driven failing tests before the implementation where applicable; preserve architecture checks and run `sh ./run-tests.sh` plus approved task-specific checks. Record actual command output, limitations, and any required manual approval. No invented test passes.

## Execution and security policy

Design-only task, manual operator approval for external capability probes.

Do not change the umbrella, sub-spec, unrelated tasks, SDD acceptance or publication policy as a side effect of this task. A capability or contract inconsistency is a `BLOCKED` result requiring a separately reviewed decision.

## Completion rule

Task completion needs the applicable test evidence, a verified handoff/checkpoint and explicit developer acceptance as prescribed by the current SDD policy. This document is not evidence of completion.
