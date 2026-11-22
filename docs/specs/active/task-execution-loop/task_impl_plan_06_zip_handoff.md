---
type: GEN_CODE
title: MVP01-T06 — Task Implementation Plan (Advisory)
description: Advisory technical plan and test inventory for MVP01-T06.
area: CODE
runType: DEVELOP
---
# MVP01-T06 — Task Implementation Plan (Advisory)

- **Normative task:** [MVP01-T06](subspec.md#mvp01-t06).

## Implementation design and file scope

### Files and dependencies

**Inspect:** `docs/APATCH.md`, installed `apatch` producer/parser and T01 findings, `mo_changes/api.py`, `scripts/enable-apatch-fmt.py` only if relevant to installed checks. **Propose:** `src/sddorchestrator/mo_handoff/{api.py,contract.md,zip_producer.py,verify.py}` and `tests/test_zip_handoff.py`.

### Container format (metadata is reserved, not committed source)

```text
<repo-name>/.apatch/params.json
<repo-name>/src/path/to/changed.py
<repo-name>/tests/test_changed.py
```

Populate the reserved metadata from independently validated `ChangeSet`, Git and developer-selected handoff inputs defined in [T06's normative contract](subspec.md#mvp01-t06). Serialize metadata deterministically; pass deletions as verified relative names and return the finalized archive digest separately. A missing local registry cannot be inferred from the archive itself.

### Producer sequence

1. Confirm a fresh unique ZIP filename and installed `apatch` limits. Require an immutable validated ChangeSet and known target repository identity.
2. Convert final files into ZIP regular members with safe POSIX paths, no symlinks/explicit directories, no unchanged members. Record tracked removals in metadata only.
3. Write `params.json`, then finalize ZIP; compute SHA-256 **after** finalization.
4. Reopen ZIP, check CRC, duplicates, member types, root, bytes, metadata schema and deletion overlap; compare exact bytes with the staged ChangeSet before advertising handoff.

### Test inventory

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_zip_handoff.py::test_roundtrip_matches_changeset` | `A01`: exactly full changed content under one root |
| `::test_metadata_basename_branch_and_commit_body` | `A01`: enforce handoff schema |
| `::test_symlink_traversal_duplicate_and_runtime_paths_rejected` | `A02`: malicious members cannot pass verification |
| `::test_untracked_delete_and_unverified_registry_rejected` | `A02`: no invented provenance |
| `::test_sha256_computed_after_zip_finalization` | `A01`: digest is external, not self-referential |
| `::test_existing_registry_prefix_must_match` | `A02`: can't bypass configured creation history |
