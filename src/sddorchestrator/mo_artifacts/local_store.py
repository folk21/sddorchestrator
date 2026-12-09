"""Private immutable evidence bytes with explicit retention and integrity checks."""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import stat
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sddorchestrator.mo_artifacts.api import (
    ArtifactError,
    ArtifactErrorCode,
    ArtifactLimits,
    ArtifactRef,
)

# Artifact category grammar: 1–48 ASCII characters, starting with a letter.
_KIND = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,47}\Z")

# Number of random bytes in an opaque ID; two hexadecimal characters per byte.
_ID_RANDOM_BYTES = 16

# Lowercase hexadecimal encoding of the opaque ID.
_ID = re.compile(rf"[0-9a-f]{{{_ID_RANDOM_BYTES * 2}}}\Z")

# Extension of stored opaque binary evidence filenames.
_ARTIFACT_SUFFIX = ".bin"

# Maximum allowed retention interval in days.
_MAX_RETENTION_DAYS = 365

# Owner-only read/write/search permissions for new directories.
_DIRECTORY_MODE = 0o700

# Owner-only read/write permissions for new evidence files.
_FILE_MODE = 0o600

# Reject any group or other permission bits on a directory or file.
_NON_OWNER_PERMISSION_MASK = 0o077


class LocalArtifactStore:
    """An explicit runtime directory; no source checkout or external CLI effects."""

    def __init__(self, directory: Path, limits: ArtifactLimits = ArtifactLimits()) -> None:
        if limits.max_bytes < 1 or not 1 <= limits.retention_days <= _MAX_RETENTION_DAYS:
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_LIMITS_INVALID.value)
        if not directory.is_absolute() or directory.is_symlink():
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_DIRECTORY_INVALID.value)
        if not directory.exists():
            directory.mkdir(parents=True, mode=_DIRECTORY_MODE)
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_mode & _NON_OWNER_PERMISSION_MASK:
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_DIRECTORY_NOT_PRIVATE.value)
        self._root = directory
        self._limits = limits

    def _location(self, reference: ArtifactRef) -> Path:
        if _ID.fullmatch(reference.artifact_id) is None:
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_ID_INVALID.value)
        if reference.filename != reference.artifact_id + _ARTIFACT_SUFFIX:
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_REFERENCE_INVALID.value)
        if _KIND.fullmatch(reference.kind) is None:
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_REFERENCE_INVALID.value)
        return self._root / reference.filename

    def put(self, kind: str, contents: bytes) -> ArtifactRef:
        if _KIND.fullmatch(kind) is None or type(contents) is not bytes:
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_INPUT_INVALID.value)
        if len(contents) > self._limits.max_bytes:
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_TOO_LARGE.value)
        artifact_id = secrets.token_hex(_ID_RANDOM_BYTES)
        filename = artifact_id + _ARTIFACT_SUFFIX
        target = self._root / filename
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        descriptor = os.open(target, flags, _FILE_MODE)
        try:
            remaining = memoryview(contents)
            while remaining:
                written = os.write(descriptor, remaining)
                if written == 0:
                    raise ArtifactError(ArtifactErrorCode.ARTIFACT_WRITE_FAILED.value)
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
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_UNAVAILABLE.value) from exc
        try:
            info = os.fstat(descriptor)
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_mode & _NON_OWNER_PERMISSION_MASK
                or info.st_size != reference.size_bytes
                or info.st_size > self._limits.max_bytes
            ):
                raise ArtifactError(ArtifactErrorCode.ARTIFACT_INTEGRITY_FAILED.value)
            with os.fdopen(descriptor, "rb", closefd=False) as source:
                data = source.read(self._limits.max_bytes + 1)
        finally:
            os.close(descriptor)
        if len(data) != reference.size_bytes or (
            hashlib.sha256(data).hexdigest() != reference.sha256
        ):
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_INTEGRITY_FAILED.value)
        return data

    def remove_expired(self, reference: ArtifactRef) -> bool:
        target = self._location(reference)
        try:
            deadline = datetime.fromisoformat(reference.expires_at)
        except ValueError as exc:
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_REFERENCE_INVALID.value) from exc
        if deadline.tzinfo is None or deadline.utcoffset() is None:
            raise ArtifactError(ArtifactErrorCode.ARTIFACT_REFERENCE_INVALID.value)
        if deadline > datetime.now(timezone.utc):
            return False
        self.get(reference)
        target.unlink()
        return True
