---
type: Module Contract
title: ChangeSet Validation Contract
description: Exact read-only validation of model proposals against a pinned Git revision and task scope.
---
# ChangeSet Validation Contract

## Input and output

`ChangeSetValidatorProtocol.validate(context, reply)` accepts only a `PATCH`
reply pinned to the context's Git revision. Its UTF-8 JSON `payload` has exactly
one object containing a nonempty bounded `changes` array. Supported operations:

- `add`: `path`, `new_content`
- `modify`: `path`, `old_sha256`, and either `new_content` or `old_text`/`new_text`
- `delete`: `path`, `old_sha256`
- `rename`: `from_path`, `path`, `old_sha256`, `new_content`

Fragment replacement requires exactly one byte-for-byte match. Modifications,
deletions and rename sources require tracked stage-zero regular files and an
exact original SHA-256 and committed blob identity; additions must be absent
from the committed tree. A matching hash of a drifted working file is insufficient.
Rename becomes a verified deletion and full addition.
No fuzzy patching or binary content is supported. Success yields an immutable,
sorted `ChangeSet` containing complete final bytes, hashes and deletion paths;
validation never changes the checkout or produces a ZIP.

## Integrity and scope

The branch, clean HEAD, context identity and source content are checked before
and after validation. Writes require explicit `context.change_paths` within the
task area and shared project write policy; read access never grants write access.
The context's layout evidence (including committed absence) is independently
verified against the source commit before candidate normalization and validation.
A fabricated, omitted or mismatched committed layout does not expand scope.
Noncanonical, duplicate, case/Unicode-colliding paths and parent aliases, unsafe metadata/secrets, symlinks, untracked overwrites,
unexpected fields or Git drift reject the entire proposal with a stable code.

Default bounds are 32 changes, 128 KiB payload, 128 KiB per file and 512 KiB
combined final bytes. `BatchCandidateNormalizer` additionally accepts declared
structured JSON, strict unified diffs and bounded regular-file ZIP archives. Diffs must use exact
`a/`/`b/` paths and matching hunk offsets; extended Git headers are rejected.
Candidate ZIPs contain only complete final UTF-8 file bytes (no deletions or
metadata). All formats pass through the same ChangeSet validator with unchanged
read/write boundaries and Git identity checks. Unsupported layouts fail closed.

Validation is a read-only candidate check, not a lock or
permission to apply, commit, publish or accept changes. Later handoff and
external operations must independently recheck source identity.
