---
type: Implementation Guide
title: MVP01-T06 — Task Implementation Plan (Draft)
description: Advisory technical plan and test inventory for MVP01-T06.
document_role: task_plan
parent: subspec.md
spec_status: draft
plan_status: advisory
task_id: MVP01-T06
task_type: GEN_CODE
area: CODE
rtype: DEVELOP
feature_ids:
- CHANGES.ZIP_HANDOFF
---
# MVP01-T06 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Normative task:** [MVP01-T06](subspec.md#mvp01-t06).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T06-A01`, `MVP01-T06-A02`.

## Implementation design and file scope

### Files and dependencies

**Inspect:** `docs/APATCH.md`, installed `apatch` producer/parser and T01 findings, `m_changes/api.py`, `scripts/enable-apatch-fmt.py` only if relevant to installed checks. **Propose:** `src/sddorchestrator/m_handoff/{api.py,contract.md,zip_producer.py,verify.py}` and `tests/test_zip_handoff.py`.

### Container format (metadata is reserved, not committed source)

```text
<repo-name>/.apatch/params.json
<repo-name>/src/path/to/changed.py
<repo-name>/tests/test_changed.py
```

`params.json` contains `schema_version: 1`, actual `repository`, `feature_branch`, exact `patch_file` basename and a full subject/body `commit_message`. Include `delete_paths` **only after verifying tracked regular-file status**, and verified-only optional `base_commit`. Never embed `patch_sha256` inside the ZIP. An optional `.apatch/created_patches.txt` is permissible only if the installed version requires/permits it and the complete creation history reconciles with local applied history.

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

Prepare ZIP fixtures for the final acceptance task; no remote Git effects. Defer canonical checks and producer-specific test execution to T11.

## Deferred execution rule

Write the tests listed above as real deterministic assertions during this DEVELOP task,
but do **not** execute, debug or tune them to implementation results. Do not run
`run-tests.sh`, pytest, unittest or canonical `apatch CHK`; the final GEN_TESTS
task MVP01-T11 owns verification. When a prerequisite cannot be established
without an executable local feasibility probe, record it as BLOCKED and request
explicit authorization for that bounded research probe (not a test-suite run).
