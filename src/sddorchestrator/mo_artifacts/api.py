"""Public bounded artifact ownership and integrity contracts."""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol


class ArtifactErrorCode(StrEnum):
    """Stable refusal codes originating in the artifact store."""

    # The evidence directory is relative or a symbolic link.
    ARTIFACT_DIRECTORY_INVALID = "ARTIFACT_DIRECTORY_INVALID"

    # The location is not a directory or permits group/other access.
    ARTIFACT_DIRECTORY_NOT_PRIVATE = "ARTIFACT_DIRECTORY_NOT_PRIVATE"

    # The opaque ID is not a lowercase hexadecimal 128-bit identifier.
    ARTIFACT_ID_INVALID = "ARTIFACT_ID_INVALID"

    # The artifact kind or content type is invalid.
    ARTIFACT_INPUT_INVALID = "ARTIFACT_INPUT_INVALID"

    # The file type, permissions, link count, size or digest is invalid.
    ARTIFACT_INTEGRITY_FAILED = "ARTIFACT_INTEGRITY_FAILED"

    # The byte limit or retention period is outside the admitted range.
    ARTIFACT_LIMITS_INVALID = "ARTIFACT_LIMITS_INVALID"

    # A reference contains an invalid filename, kind or expiration time.
    ARTIFACT_REFERENCE_INVALID = "ARTIFACT_REFERENCE_INVALID"

    # The artifact exceeds its byte budget.
    ARTIFACT_TOO_LARGE = "ARTIFACT_TOO_LARGE"

    # The referenced file could not be opened.
    ARTIFACT_UNAVAILABLE = "ARTIFACT_UNAVAILABLE"

    # A write made no progress.
    ARTIFACT_WRITE_FAILED = "ARTIFACT_WRITE_FAILED"


class ArtifactError(ValueError):
    """Refuse unsafe storage or mismatched evidence using a bounded error code."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class ArtifactLimits:
    """Conservative per-artifact limits and an explicit retention deadline."""

    # Default maximum bytes stored in one evidence artifact.
    max_bytes: int = 131072
    # Default retention interval in days.
    retention_days: int = 30


@dataclass(frozen=True)
class ArtifactRef:
    """Safe opaque relative identity; never contains protected artifact contents."""

    artifact_id: str
    kind: str
    filename: str
    sha256: str
    size_bytes: int
    created_at: str
    expires_at: str


class ArtifactStoreProtocol(Protocol):
    """Write private bytes and verify integrity without exposing them in logs."""

    def put(self, kind: str, contents: bytes) -> ArtifactRef: ...

    def get(self, reference: ArtifactRef) -> bytes: ...

    def remove_expired(self, reference: ArtifactRef) -> bool: ...


@dataclass(frozen=True)
class ArtifactLocation:
    """Trusted runtime storage directory, separate from Git sources."""

    directory: Path
