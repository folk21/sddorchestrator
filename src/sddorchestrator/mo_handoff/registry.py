"""Read-only proof of the optional local apatch registry's complete applied prefix."""

from __future__ import annotations

import os
import re
import stat
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sddorchestrator.mo_handoff.api import HandoffError

_BASENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.zip\Z")
_MAX_HISTORY_BYTES = 16 * 1024 * 1024


def _read_runtime(root: Path, name: str) -> bytes | None:
    directory = root / ".apatch"
    if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
        raise HandoffError("UNSAFE_REGISTRY_DIRECTORY")
    target = directory / name
    if target.is_symlink():
        raise HandoffError("UNSAFE_REGISTRY_FILE")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(target, flags)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise HandoffError("REGISTRY_UNAVAILABLE") from exc
    try:
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_HISTORY_BYTES:
                raise HandoffError("REGISTRY_INVALID")
            raw = stream.read(_MAX_HISTORY_BYTES + 1)
            if len(raw) > _MAX_HISTORY_BYTES:
                raise HandoffError("REGISTRY_INVALID")
            return raw
    except OSError as exc:
        raise HandoffError("REGISTRY_UNAVAILABLE") from exc


def _registry_names(raw: bytes) -> tuple[str, ...]:
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeError as exc:
        raise HandoffError("REGISTRY_INVALID") from exc
    if any(not _BASENAME.fullmatch(name) for name in lines):
        raise HandoffError("REGISTRY_INVALID")
    if len(lines) != len(set(lines)):
        raise HandoffError("REGISTRY_DUPLICATE")
    return tuple(lines)


def _applied_names(raw: bytes) -> frozenset[str]:
    """Accept apatch's legacy names and exact four-field journal records."""
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeError as exc:
        raise HandoffError("APPLIED_HISTORY_INVALID") from exc
    names: set[str] = set()
    i = 0
    fields = ("Date: ", "Patch: ", "Planned feature branch: ", "Real feature branch: ")
    while i < len(lines):
        if not lines[i] or lines[i] == "---":
            i += 1
            continue
        if _BASENAME.fullmatch(lines[i]):
            names.add(lines[i])
            i += 1
            continue
        if i + 4 > len(lines) or any(
            not lines[i + j].startswith(prefix) for j, prefix in enumerate(fields)
        ):
            raise HandoffError("APPLIED_HISTORY_INVALID")
        date, patch, planned, real = (
            lines[i + j][len(prefix) :] for j, prefix in enumerate(fields)
        )
        try:
            timestamp = datetime.fromisoformat(date)
        except ValueError as exc:
            raise HandoffError("APPLIED_HISTORY_INVALID") from exc
        if (
            timestamp.tzinfo is None
            or not _BASENAME.fullmatch(patch)
            or any(not branch.startswith("feature/") for branch in (planned, real))
        ):
            raise HandoffError("APPLIED_HISTORY_INVALID")
        names.add(patch)
        i += 4
        if i < len(lines) and lines[i] not in {"", "---"}:
            raise HandoffError("APPLIED_HISTORY_INVALID")
    return frozenset(names)


@dataclass(frozen=True)
class RegistrySnapshot:
    """Exact existing bytes plus an optional append-only embedded registry."""

    existing: bytes | None
    journal: bytes | None
    embedded: bytes | None


def capture_registry(root: Path, patch_name: str) -> RegistrySnapshot:
    """Never fabricate preceding patch names or bypass an existing registry."""
    existing = _read_runtime(root, "created_patches.txt")
    if existing is None:
        return RegistrySnapshot(None, None, None)
    journal = _read_runtime(root, "applied_patches.txt")
    if journal is None:
        raise HandoffError("APPLIED_HISTORY_REQUIRED")
    names = _registry_names(existing)
    if patch_name in names:
        raise HandoffError("PATCH_ALREADY_REGISTERED")
    applied = _applied_names(journal)
    if any(name not in applied for name in names):
        raise HandoffError("UNAPPLIED_REGISTRY_PREDECESSOR")
    embedded = "".join(f"{name}\n" for name in (*names, patch_name)).encode("utf-8")
    if len(embedded) > _MAX_HISTORY_BYTES:
        raise HandoffError("REGISTRY_INVALID")
    return RegistrySnapshot(existing, journal, embedded)


def assert_registry_unchanged(root: Path, snapshot: RegistrySnapshot) -> None:
    """Catch any registry/journal drift before publishing a new archive."""
    if _read_runtime(root, "created_patches.txt") != snapshot.existing or (
        snapshot.existing is not None
        and _read_runtime(root, "applied_patches.txt") != snapshot.journal
    ):
        raise HandoffError("REGISTRY_DRIFT")
