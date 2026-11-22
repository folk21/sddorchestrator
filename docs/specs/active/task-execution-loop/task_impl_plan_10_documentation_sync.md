---
type: UPD_DOCS
title: MVP01-T10 — Documentation Synchronization Plan (Advisory)
description: Advisory technical plan and test inventory for MVP01-T10.
area: DOCS
runType: DEVELOP
---
# MVP01-T10 — Documentation Synchronization Plan (Advisory)

**Normative task:** [MVP01-T10](subspec.md#mvp01-t10).

## Source inspection and file ownership

- Inspect current public module `api.py` and `contract.md` files plus evidence from the task's real implementation; do not assume plans equal implemented behavior.
- Update `README.md` as a concise entry point and link guide, not a changelog.
- Update `docs/INSTALLATION.md` with version-supported setup/authentication and environment prerequisites; do not paste credentials.
- Update `docs/APATCH.md` for the observed handoff, branch/follow-up, deferred-check and interrupted-step behavior, without inventing local registry history.
- Update `docs/TESTS.md` with the actual final test runner, ownership and acceptance commands. Update `docs/specs/README.md` / `docs/FEATURES.md` only if current links or stable feature descriptions need synchronization.
- Cross-check `docs/specs/feature-cross-ref.yaml` owner/test paths against observed files and report unresolved discrepancies to the owning task.
- Produce guide-only edits, with a separate review item when the source-owned module contract disagrees with observed behavior.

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


## Proposed v2 documentation sync (inactive)

When the replacement execution policy is explicitly approved and actually
implemented, synchronize the user-facing explanation of Codex CLI plugin
capability probes, logical Luna/Sol routing, manual full-context export,
context sessions and selected verification levels. Distinguish proposed modes
from installed and locally verified behavior; never claim tool-free execution,
cache hits, usage-based costs, or model availability from design documents.
Generate an implementation-to-guide correspondence table without editing the
CODE-owned contract files.
