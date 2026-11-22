---
type: Module Contract
title: ChangeSet Validation Contract
description: Exact read-only validation of model proposals against a pinned Git revision and task scope.
---
# ChangeSet Validation Contract

## Public API

`mo_changes.api` exports `ChangeSet`, `FileChange`, `ChangeAction`, `ChangeLimits`,
`ChangeValidationError`, `GitIndexReaderProtocol`, and
`ChangeSetValidatorProtocol`. `mo_changes.validate.ChangeSetValidator` accepts
injected `mo_sdd.api.GitRevisionReaderProtocol` and `GitIndexReaderProtocol`;
`mo_changes.source.LocalGitIndexReader` is a bounded, read-only implementation of the latter.
`validate(context: ContextBundle, reply: ModelReply)` returns immutable,
path-sorted `ChangeSet` data or rejects the entire request using a stable code.
No file changes, Git mutations, external tool execution, or ZIP packaging occur.

## Proposed PATCH payload

The outer model response is handled by `mo_models`; the `PATCH` response's
`payload` string contains exactly one JSON object with key `changes`, whose
value is a nonempty bounded array. Each entry must use one supported shape:

- `{"action":"add","path":"...","new_content":"..."}`
- `{"action":"modify","path":"...","old_sha256":"...","new_content":"..."}`
- `{"action":"modify","path":"...","old_sha256":"...","old_text":"...","new_text":"..."}`
- `{"action":"delete","path":"...","old_sha256":"..."}`
- `{"action":"rename","from_path":"...","path":"...","old_sha256":"...","new_content":"..."}`

All content strings use UTF-8. Exact fragment replacement requires one and
only one matching byte sequence. `rename` normalizes to a verified tracked
removal and a complete new-file addition; it never copies unspecified bytes.
`modify` and `delete` require stage-zero tracked regular-file entries and the
exact pre-edit SHA-256. No fuzzy diff application or binary content is supported.

## Scope and integrity

A valid request requires a `PATCH` reply with the same Git revision as its
`ContextBundle`, an observed clean working tree on the same branch, and an
explicit nonempty `context.change_paths` allowlist. Read-only context files
are not automatically writable. The task `area` restricts paths to CODE owner
source/focused tests, DOCS files, or E2E_TESTS respectively; denied paths,
secret-like names, agent instructions, runtime metadata and symlinks are never
eligible. Every operation must match a canonical, allowlisted relative path.
Colliding case-folded names, duplicate JSON keys, unexpected fields, unsupported
index modes and untracked overwrites fail the whole proposal.

Limits default to 32 operations, 128 KiB of JSON, 128 KiB per source/final file,
and 512 KiB of combined final-file bytes. Validation builds candidates in
memory and rereads their sources before returning, with Git HEAD/branch/
cleanliness checked before and after. This is a checked candidate, not a lock
against concurrent writers; the future ZIP producer and `apatch` must still
recheck current source identity at their own side-effect boundaries. No
`base_commit` may be invented from a context or a proposal.

`ChangeSet.files` contains complete final bytes for additions/modifications and
only verified deletion paths for removals. `FileChange.new_sha256` is the digest
of final bytes; `ChangeSet.delete_paths` is the sorted deletion list. Neither a
successful candidate nor a test establishes SDD acceptance, a committed Git
change or a publishable ZIP.
