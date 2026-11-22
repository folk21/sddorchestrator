"""Public bounded artifact ownership and integrity contracts."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


class ArtifactError(ValueError):
    """Refuse unsafe storage or mismatched evidence using a bounded error code."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class ArtifactLimits:
    """Conservative per-artifact limits and an explicit retention deadline."""

    max_bytes: int = 131072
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
