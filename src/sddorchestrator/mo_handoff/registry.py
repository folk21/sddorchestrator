"""Read-only proof of the optional local apatch registry's complete applied prefix."""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sddorchestrator.mo_handoff.api import HandoffError, HandoffErrorCode
from sddorchestrator.mo_handoff.wire import (
    APATCH_DIRECTORY,
    APPLIED_FILENAME,
    FEATURE_BRANCH_PREFIX,
    PATCH_BASENAME_PATTERN,
    REGISTRY_FILENAME,
)

# Maximum bytes read from either local history file (16 MiB).
_MAX_HISTORY_BYTES = 16 * 1024 * 1024

# Separator between applied-journal records; blank lines are also accepted.
_JOURNAL_SEPARATOR = "---"

# Exact ordered prefixes for timestamp, archive and planned/actual branches.
_JOURNAL_FIELD_PREFIXES = ("Date: ", "Patch: ", "Planned feature branch: ", "Real feature branch: ")


def _read_runtime(root: Path, name: str) -> bytes | None:
    directory = root / APATCH_DIRECTORY
    if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
        raise HandoffError(HandoffErrorCode.UNSAFE_REGISTRY_DIRECTORY.value)
    target = directory / name
    if target.is_symlink():
        raise HandoffError(HandoffErrorCode.UNSAFE_REGISTRY_FILE.value)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(target, flags)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise HandoffError(HandoffErrorCode.REGISTRY_UNAVAILABLE.value) from exc
    try:
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_HISTORY_BYTES:
                raise HandoffError(HandoffErrorCode.REGISTRY_INVALID.value)
            raw = stream.read(_MAX_HISTORY_BYTES + 1)
            if len(raw) > _MAX_HISTORY_BYTES:
                raise HandoffError(HandoffErrorCode.REGISTRY_INVALID.value)
            return raw
    except OSError as exc:
        raise HandoffError(HandoffErrorCode.REGISTRY_UNAVAILABLE.value) from exc


def _registry_names(raw: bytes) -> tuple[str, ...]:
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeError as exc:
        raise HandoffError(HandoffErrorCode.REGISTRY_INVALID.value) from exc
    if any(not PATCH_BASENAME_PATTERN.fullmatch(name) for name in lines):
        raise HandoffError(HandoffErrorCode.REGISTRY_INVALID.value)
    if len(lines) != len(set(lines)):
        raise HandoffError(HandoffErrorCode.REGISTRY_DUPLICATE.value)
    return tuple(lines)


def _applied_names(raw: bytes) -> frozenset[str]:
    """Accept apatch's legacy names and exact four-field journal records."""
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeError as exc:
        raise HandoffError(HandoffErrorCode.APPLIED_HISTORY_INVALID.value) from exc
    names: set[str] = set()
    i = 0
    fields = _JOURNAL_FIELD_PREFIXES
    while i < len(lines):
        if not lines[i] or lines[i] == _JOURNAL_SEPARATOR:
            i += 1
            continue
        if PATCH_BASENAME_PATTERN.fullmatch(lines[i]):
            names.add(lines[i])
            i += 1
            continue
        if i + len(fields) > len(lines) or any(
            not lines[i + j].startswith(prefix) for j, prefix in enumerate(fields)
        ):
            raise HandoffError(HandoffErrorCode.APPLIED_HISTORY_INVALID.value)
        date, patch, planned, real = (
            lines[i + j][len(prefix) :] for j, prefix in enumerate(fields)
        )
        try:
            timestamp = datetime.fromisoformat(date)
        except ValueError as exc:
            raise HandoffError(HandoffErrorCode.APPLIED_HISTORY_INVALID.value) from exc
        if (
            timestamp.tzinfo is None
            or not PATCH_BASENAME_PATTERN.fullmatch(patch)
            or any(not branch.startswith(FEATURE_BRANCH_PREFIX) for branch in (planned, real))
        ):
            raise HandoffError(HandoffErrorCode.APPLIED_HISTORY_INVALID.value)
        names.add(patch)
        i += len(fields)
        if i < len(lines) and lines[i] not in {"", _JOURNAL_SEPARATOR}:
            raise HandoffError(HandoffErrorCode.APPLIED_HISTORY_INVALID.value)
    return frozenset(names)


@dataclass(frozen=True)
class RegistrySnapshot:
    """Exact existing bytes plus an optional append-only embedded registry."""

    existing: bytes | None
    journal: bytes | None
    embedded: bytes | None


def capture_registry(root: Path, patch_name: str) -> RegistrySnapshot:
    """Never fabricate preceding patch names or bypass an existing registry."""
    existing = _read_runtime(root, REGISTRY_FILENAME)
    if existing is None:
        return RegistrySnapshot(None, None, None)
    journal = _read_runtime(root, APPLIED_FILENAME)
    if journal is None:
        raise HandoffError(HandoffErrorCode.APPLIED_HISTORY_REQUIRED.value)
    names = _registry_names(existing)
    if patch_name in names:
        raise HandoffError(HandoffErrorCode.PATCH_ALREADY_REGISTERED.value)
    applied = _applied_names(journal)
    if any(name not in applied for name in names):
        raise HandoffError(HandoffErrorCode.UNAPPLIED_REGISTRY_PREDECESSOR.value)
    embedded = "".join(f"{name}\n" for name in (*names, patch_name)).encode("utf-8")
    if len(embedded) > _MAX_HISTORY_BYTES:
        raise HandoffError(HandoffErrorCode.REGISTRY_INVALID.value)
    return RegistrySnapshot(existing, journal, embedded)


def assert_registry_unchanged(root: Path, snapshot: RegistrySnapshot) -> None:
    """Catch any registry/journal drift before publishing a new archive."""
    if _read_runtime(root, REGISTRY_FILENAME) != snapshot.existing or (
        snapshot.existing is not None and _read_runtime(root, APPLIED_FILENAME) != snapshot.journal
    ):
        raise HandoffError(HandoffErrorCode.REGISTRY_DRIFT.value)
