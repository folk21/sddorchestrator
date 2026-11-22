"""Private immutable evidence bytes with explicit retention and integrity checks."""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import stat
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sddorchestrator.mo_artifacts.api import ArtifactError, ArtifactLimits, ArtifactRef

_KIND = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,47}\Z")
_ID = re.compile(r"[0-9a-f]{32}\Z")


class LocalArtifactStore:
    """An explicit runtime directory; no source checkout or external CLI effects."""

    def __init__(self, directory: Path, limits: ArtifactLimits = ArtifactLimits()) -> None:
        if limits.max_bytes < 1 or not 1 <= limits.retention_days <= 365:
            raise ArtifactError("ARTIFACT_LIMITS_INVALID")
        if not directory.is_absolute() or directory.is_symlink():
            raise ArtifactError("ARTIFACT_DIRECTORY_INVALID")
        if not directory.exists():
            directory.mkdir(parents=True, mode=0o700)
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077:
            raise ArtifactError("ARTIFACT_DIRECTORY_NOT_PRIVATE")
        self._root = directory
        self._limits = limits

    def _location(self, reference: ArtifactRef) -> Path:
        if _ID.fullmatch(reference.artifact_id) is None:
            raise ArtifactError("ARTIFACT_ID_INVALID")
        if reference.filename != reference.artifact_id + ".bin":
            raise ArtifactError("ARTIFACT_REFERENCE_INVALID")
        if _KIND.fullmatch(reference.kind) is None:
            raise ArtifactError("ARTIFACT_REFERENCE_INVALID")
        return self._root / reference.filename

    def put(self, kind: str, contents: bytes) -> ArtifactRef:
        if _KIND.fullmatch(kind) is None or type(contents) is not bytes:
            raise ArtifactError("ARTIFACT_INPUT_INVALID")
        if len(contents) > self._limits.max_bytes:
            raise ArtifactError("ARTIFACT_TOO_LARGE")
        artifact_id = secrets.token_hex(16)
        filename = artifact_id + ".bin"
        target = self._root / filename
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        descriptor = os.open(target, flags, 0o600)
        try:
            remaining = memoryview(contents)
            while remaining:
                written = os.write(descriptor, remaining)
                if written == 0:
                    raise ArtifactError("ARTIFACT_WRITE_FAILED")
                remaining = remaining[written:]
            os.fsync(descriptor)
        except BaseException:
            os.close(descriptor)
            target.unlink(missing_ok=True)
            raise
        else:
            os.close(descriptor)
        created = datetime.now(timezone.utc)
        return ArtifactRef(
            artifact_id=artifact_id,
            kind=kind,
            filename=filename,
            sha256=hashlib.sha256(contents).hexdigest(),
            size_bytes=len(contents),
            created_at=created.isoformat(),
            expires_at=(created + timedelta(days=self._limits.retention_days)).isoformat(),
        )

    def get(self, reference: ArtifactRef) -> bytes:
        target = self._location(reference)
        flags = os.O_RDONLY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        try:
            descriptor = os.open(target, flags)
        except OSError as exc:
            raise ArtifactError("ARTIFACT_UNAVAILABLE") from exc
        try:
            info = os.fstat(descriptor)
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_mode & 0o077
                or info.st_size != reference.size_bytes
                or info.st_size > self._limits.max_bytes
            ):
                raise ArtifactError("ARTIFACT_INTEGRITY_FAILED")
            with os.fdopen(descriptor, "rb", closefd=False) as source:
                data = source.read(self._limits.max_bytes + 1)
        finally:
            os.close(descriptor)
        if len(data) != reference.size_bytes or (
            hashlib.sha256(data).hexdigest() != reference.sha256
        ):
            raise ArtifactError("ARTIFACT_INTEGRITY_FAILED")
        return data

    def remove_expired(self, reference: ArtifactRef) -> bool:
        target = self._location(reference)
        try:
            deadline = datetime.fromisoformat(reference.expires_at)
        except ValueError as exc:
            raise ArtifactError("ARTIFACT_REFERENCE_INVALID") from exc
        if deadline.tzinfo is None or deadline.utcoffset() is None:
            raise ArtifactError("ARTIFACT_REFERENCE_INVALID")
        if deadline > datetime.now(timezone.utc):
            return False
        self.get(reference)
        target.unlink()
        return True
