---
type: Module Contract
title: apatch ZIP Handoff Contract
description: Verified, non-mutating-source ZIP packaging of bounded ChangeSet results.
---
# apatch ZIP Handoff Contract

## API and ownership

`mo_handoff.api` exports `HandoffRequest`, `HandoffResult`, `HandoffLimits`,
`HandoffError`, and `HandoffProducerProtocol`.
`mo_handoff.zip_producer.ChangeSetZipProducer` consumes public
`mo_changes.api.ChangeSet`, `mo_context.api.ContextBundle`,
`mo_sdd.api.GitRevisionReaderProtocol`, and
`mo_changes.api.GitIndexReaderProtocol`. Composition is external; this module
never invokes a model, `apatch`, Git mutations, project checks, or publication.

## Producer rules

A request supplies a task-scoped context, a previously validated complete
ChangeSet, an external destination, and the operator's full commit subject/body.
The producer **independently** checks canonical allowed paths and task area,
verified clean Git branch and forty-character HEAD, source SHA-256 and stage-zero
tracked regular-file modes, final content SHA-256, exact file and byte budgets,
path collisions, and safe non-symlink destinations. Modification and deletion
must refer to tracked, unchanged source bytes; additions must not exist. A
renamed file is represented as one verified deletion plus one complete addition.
The source checkout is never modified.

The ZIP contains complete final bytes for additions/modifications, no deletion
placeholders, and exactly one reserved `repository/.apatch/params.json`.
Its schema-v1 metadata includes verified `base_commit`, exact ZIP basename,
repository, feature branch, and full commit message. Tracked deletes appear
only in `delete_paths`. No `patch_sha256` is embedded: the digest is calculated
and returned after ZIP finalization. Regular file modes are explicit, preserving
tracked executable mode for modifications.

An optional `created_patches.txt` is emitted only after reading the **existing**
local registry and standard `applied_patches.txt` journal, validating their
formats, and proving that each registered predecessor is recorded as applied.
The original registry is preserved as an exact ordered name prefix; the new
basename is appended once. Missing or contradictory applied-history evidence
blocks publication. If the registry does not exist, no registry is invented.
Projects using a custom journal filename require a verified integration
adapter before registry packaging; this MVP implementation fails closed.

The producer writes a temporary ZIP outside the source repository, independently
verifies member types, names, content, CRC, metadata and size, rechecks source
and registry identities, and publishes to a new basename with an exclusive
hard link. Failures leave no final ZIP from this invocation. The external
`apatch` installation may enforce a stricter archive limit or its own registry
and state rules; this module does not claim to substitute for those checks.

## Acceptance and testing

`HandoffResult` proves only that a local ZIP was created and checked against
inputs and observed state. It does not prove `APL`, `FMT`, `CHK`, commit, merge,
SDD authorization or acceptance. `tests/test_zip_handoff.py` contains deferred
T06 round-trip, error and registry-history regression scenarios. No automated
test execution is authorized before the T11 acceptance task.
