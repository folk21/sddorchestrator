---
type: Module Contract
title: apatch ZIP Handoff Contract
description: Verified, non-mutating-source ZIP packaging of bounded ChangeSet results.
---
# apatch ZIP Handoff Contract

## Verified packaging

`HandoffProducerProtocol` accepts a previously validated `ChangeSet`, pinned
context, external destination and full operator-supplied commit message. It
independently rechecks task/write scope, clean HEAD and branch, tracked file
modes, committed blob or absence, original/final hashes, size budgets, shared
write policy (including independently verified committed target layout or its
absence) and parent path collisions, registry identity
and destination safety. It does not modify source or invoke models, `apatch`,
checks, Git mutations or publication.

The ZIP contains complete regular-file additions/modifications under one
repository root, no deletion placeholders, and one reserved
`repository/.apatch/params.json`. Schema-v1 metadata binds verified base SHA,
repository, trusted target feature branch, exact ZIP basename, commit message
and tracked `delete_paths`. The target branch may differ from the observed
source branch for a first-task `APL,BRN`; observed Git identity is still checked
against the unchanged context branch.
Executable file mode is preserved where applicable. `patch_sha256` is never
embedded; final ZIP SHA-256 is computed after writing and returned separately.

`BatchCandidateHandoff` binds the selected SDD task ID, source identity,
workstream branch and entire commit message before invoking the existing
validator and ZIP producer. Untrusted candidate contents cannot supply or
overwrite reserved `.apatch` metadata.

An optional append-only `created_patches.txt` is emitted only if the existing
registry and applied-patch journal can be reconciled without gaps. A missing
registry is not invented; inconsistent or custom unverified history blocks
registry packaging.

## Result guarantee

Single-task, pilot and batch proposal consumers use `review_candidate` as the
same candidate transaction. It invokes the trusted validator/normalizer once,
checks the returned ChangeSet base, global write policy and explicit scope,
then publishes and verifies the returned destination, branch, source revision,
exact file/deletion partition, digest format and size. An optional trusted
in-process identity guard is checked after validation and again after publication;
it cannot be supplied by model output. A refusal before publication prevents the
producer call. A contradictory artifact observation or a failed post-publication
identity check is `HandoffObservationError` and must stop further operations as
`UNKNOWN`, even if a ZIP exists. This is not a substitute for the producer's
independent source and ZIP checks.

`HandoffErrorCode` names stable locally generated refusal codes. `HandoffError.code`
remains a plain string, including propagated dependency codes. Commit messages
require a nonblank subject and body separated by a blank line, at most 8192
Unicode characters, and no ASCII control characters below 32 except newline
and tab. The serialized metadata remains bounded to 65536 bytes.

The producer independently verifies member names/types, CRC, bytes, metadata
and committed source identity before exclusively publishing to a new destination.
Failures leave no final ZIP from that invocation. `HandoffResult` establishes
only local artifact integrity, not installed-tool compatibility, applied
changes, checks, Git publication or SDD acceptance.
