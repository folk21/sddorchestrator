---
type: Module Contract
title: Private Evidence Artifact Contract
description: Owner-only immutable artifacts with integrity and retention boundaries.
---
# Private Evidence Artifact Contract

`ArtifactStoreProtocol` stores bounded immutable evidence bytes under a caller-
selected owner-private directory (`0700`). Each artifact is an exclusively
created regular file (`0600`) identified by an opaque random ID. Reads reject
symlinks, nonprivate or multiply linked files, incorrect sizes and SHA-256
mismatches. References carry creation and expiration timestamps; verified
expired artifacts may be removed.

`ArtifactErrorCode` names stable local refusal codes; `ArtifactError.code`
remains a plain string. Opaque IDs are 32 lowercase hexadecimal characters;
retention is configurable from 1 to 365 days.

Callers control content authorization, redaction, reference persistence and
retention scheduling. Artifact creation and external metadata persistence are
not one transaction; interrupted writes may require operator cleanup. The
store does not log artifact contents or imply model execution, Git changes or
task acceptance.
