---
type: Module Contract
title: Private Evidence Artifact Contract
description: Owner-only immutable artifacts with integrity and retention boundaries.
---
# Private Evidence Artifact Contract

`mo_artifacts.api` exports `ArtifactRef`, `ArtifactLimits`, `ArtifactLocation`,
`ArtifactError` and `ArtifactStoreProtocol`. `mo_artifacts.local_store.LocalArtifactStore`
implements bounded local UTF-8 or binary evidence byte storage; the caller decides
what is permitted to store. No artifact content is emitted to normal logging.

The directory is explicitly selected and owner-private (`0700`); each new artifact
is an exclusively created regular file (`0600`) with an opaque randomized ID.
Reads reject symlinks and non-private or multiply linked files, verify exact size
and SHA-256 and enforce a maximum byte budget. References include creation and
expiration timestamps; `remove_expired()` deletes one verified expired artifact.
The caller is responsible for supplying only trusted, persistently recorded
references, applying a redaction policy before storage and scheduling retention
cleanup. The SQLite run store can index these references, but file creation and
metadata insertion are not one cross-resource transaction; after an interrupted
handoff orphan files require operator-controlled cleanup. Artifact storage does
not imply any model execution, Git change or SDD task acceptance.

Focused tests in `tests/test_artifact_store.py` are deferred until the final
acceptance task by the currently effective `DEVELOP` policy.
