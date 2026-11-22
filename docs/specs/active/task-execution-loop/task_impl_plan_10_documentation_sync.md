---
type: UPD_DOCS
title: MVP01-T10 — Documentation Synchronization Plan (Advisory)
description: Advisory technical plan and test inventory for MVP01-T10.
area: DOCS
runType: DEVELOP
---
# MVP01-T10 — Documentation Synchronization Plan (Advisory)

**Normative task:** [MVP01-T10](subspec.md#mvp01-t10) · **Dependency:** Implemented behavior of T01–T09, with unresolved limitations preserved.

## Source inspection and file ownership

- Inspect current public module `api.py` and `contract.md` files plus evidence from the task's real implementation; do not assume plans equal implemented behavior.
- Update `README.md` as a concise entry point and link guide, not a changelog.
- Update `docs/INSTALLATION.md` with version-supported setup/authentication and environment prerequisites; do not paste credentials.
- Update `docs/APATCH.md` for the observed handoff, branch/follow-up, deferred-check and interrupted-step behavior, without inventing local registry history.
- Update `docs/TESTS.md` with the actual final test runner, ownership and acceptance commands. Update `docs/specs/README.md` / `docs/FEATURES.md` only if current links or stable feature descriptions need synchronization.
- Update `docs/specs/feature-cross-ref.yaml` when verified existing owners/tests can be attributed; never promote a feature to `verified` without explicit acceptance evidence.
- Do **not** edit `src/**/contract.md`, runtime code, tests or approval state as part of this DOCS task. Source contracts are maintained by their GEN_CODE owners.

## Method and failure handling

1. Build a compact observed-behavior-to-document table. Unverified Codex flags, tool restrictions and remote operations must be labeled unknown or blocked.
2. Resolve local Markdown links after edits; ensure the target exists and update links when files move.
3. Avoid duplicate requirements and historical timelines in user-facing guides; link to the active normative sub-spec and owning contracts.
4. Stop and reopen an owning CODE task if documented behavior disagrees with actual implementation; do not silently change application code.

## Deferred test inventory

| Proposed check | Intent |
| --- | --- |
| `tests/test_document_frontmatter.py::test_all_markdown_has_metadata` | Detect missing or mismatched current front matter before final acceptance. |
| `tests/test_sdd_documents.py::test_active_task_links_are_resolvable` | Verify that the SDD index and normative task/plan links are coherent. |
| Markdown local-link audit | Confirm that updated user/developer guides reference existing files or anchors. |

This DEVELOP task does not execute or debug tests or canonical CHK. Record any link/metadata inspection as documentation review, not full verification. Final full tests belong to MVP01-T11.

## Proposed v2 documentation sync (inactive)

When the replacement execution policy is explicitly approved and actually
implemented, synchronize the user-facing explanation of Codex CLI plugin
capability probes, logical Luna/Sol routing, manual full-context export,
context sessions and selected verification levels. Distinguish proposed modes
from installed and locally verified behavior; never claim tool-free execution,
cache hits, usage-based costs, or model availability from design documents.
Keep CODE-owned module `contract.md` outside this DOCS task. The current
DEVELOP deferral continues until the protected guidance is separately revised.

## Deferred execution rule

Write the tests listed above as real deterministic assertions during this DEVELOP task,
but do **not** execute, debug or tune them to implementation results. Do not run
`run-tests.sh`, pytest, unittest or canonical `apatch CHK`; the final GEN_TESTS
task MVP01-T11 owns verification. When a prerequisite cannot be established
without an executable local feasibility probe, record it as BLOCKED and request
explicit authorization for that bounded research probe (not a test-suite run).
