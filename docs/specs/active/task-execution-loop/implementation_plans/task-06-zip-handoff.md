# MVP01-T06 — Implementation Plan (Draft)

- **Status:** DRAFT; not selected or authorized.
- **Task:** [Requirements](../tasks/task-06-zip-handoff.md).
- **Sub-spec:** [MVP-01](../subspec.md).
- **Dependencies:** MVP01-T01, MVP01-T05.

## Implementation boundary

A safe, independently validated ZIP with single repository root, full changed files, required metadata and evidence of its final SHA-256.

## Existing files and proposed ownership

- Proposed: `src/sddorchestrator/m_handoff/` with `api.py`, `contract.md`.
- Existing: `docs/APATCH.md`, `scripts/enable-apatch-fmt.py` as reference only.

All `m_*` modules added by this task must own `api.py` (`typing.Protocol` when a real replaceable boundary exists) and `contract.md`. Imports from peer modules must go through `api.py`. The paths above are proposals, **not claims that files/modules already exist**.

## Public contracts and integration design

Before implementation, inspect the listed existing code, its `api.py`/`contract.md` boundaries and tests. If this task introduces or modifies a public interface, define consumer-visible inputs, outputs, errors, side effects, dependency direction, and negative contract tests. Keep exact types in `api.py` and consumer-facing semantics in `contract.md`, without predetermining unrelated implementation details.

### Specific gates

- params.json schema, exact basename and feature branch; base_commit only when verified.
- delete_paths only for verified tracked removals and never included as placeholder.
- Only justified created_patches registry; archive limits, CRC, ZIP member types and final SHA.

## Test inventory and evidence

- Inspect ZIP names and byte-for-byte contents.
- Untrusted paths, special entries and duplicates rejected.
- Filename/schema mismatch and incomplete registry detected.

Use the task acceptance IDs as evidence labels. Add behavior-driven failing tests before the implementation where applicable; preserve architecture checks and run `sh ./run-tests.sh` plus approved task-specific checks. Record actual command output, limitations, and any required manual approval. No invented test passes.

## Execution and security policy

Local artifact construction only; never use APL implicitly.

Do not change the umbrella, sub-spec, unrelated tasks, SDD acceptance or publication policy as a side effect of this task. A capability or contract inconsistency is a `BLOCKED` result requiring a separately reviewed decision.

## Completion rule

Task completion needs the applicable test evidence, a verified handoff/checkpoint and explicit developer acceptance as prescribed by the current SDD policy. This document is not evidence of completion.
