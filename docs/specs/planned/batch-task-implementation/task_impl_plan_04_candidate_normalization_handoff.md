---
type: GEN_CODE
title: MVP02-BT-T04 — Candidate Normalization and ZIP Plan (Advisory)
description: Validate structured model proposals, exact diffs and archives before trusted apatch packaging.
area: CODE
runType: DEVELOP
---
# MVP02-BT-T04 — Candidate Normalization and ZIP Plan (Advisory)

- **Normative task:** [MVP02-BT-T04](subspec.md#mvp02-bt-t04).

## Source and ownership

**Read:** `mo_changes/{api.py,contract.md,validate.py,apply.py,source.py}`, `mo_handoff/{api.py,contract.md,zip_producer.py,verify.py,registry.py}`, `mo_sdd/{api.py,contract.md}`, `tests/{test_change_validation.py,test_zip_handoff.py}`, `docs/APATCH.md`. **Candidate CODE changes:** corresponding `mo_changes` and `mo_handoff` public contracts, narrowly scoped input adapters and tests; keep cross-module imports on public `api.py` boundaries.

## Candidate design

- Normalize recognized reply kinds into one source-hashed candidate: complete structured edit, exact unified diff, or verified untrusted archive. Bound compressed/uncompressed size, member count, compression ratio and parse time; reject duplicate/case-colliding paths, traversal, symlinks, special files, nested archive surprises and protected metadata.
- Resolve exact old/new contents against pinned source and the task's allowed changes; reject fuzzy patching, unexplained file removals, policy changes and mismatched hashes. Never extract directly into the target checkout.
- Convert the validated `ChangeSet` into a **new** incremental `apatch` ZIP with the workstream's trusted feature branch and the selected task's entire subject-and-body commit message. Strip all model-authored `.apatch` members; reserved metadata belongs exclusively to the trusted producer.
- Independently reopen the result ZIP and verify normalized member types, exact final file bytes, deletion list, `params.json`, SHA-256 and compatibility with the installed `apatch` archive contract. Treat unavailable patch-history registry state as a block, not an opportunity to reset history.

## Verification inventory (to author, not to run in DEVELOP)

| Fixture | Expected result |
| --- | --- |
| `test_valid_diff_and_archive_normalize_to_same_changeset` | Final bytes and paths equal verified candidate |
| `test_stale_fuzzy_and_out_of_scope_candidates_rejected` | No target mutations or forged approval |
| `test_zip_bomb_symlink_and_duplicate_members_rejected` | No unsafe extraction |
| `test_handoff_metadata_comes_only_from_sdd` | Full commit body and branch match trusted selection |
| Existing ChangeSet/ZIP tests | Producer remains independently verifiable |
