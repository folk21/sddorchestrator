"""Exclusive, verified ZIP publication from a pinned read-only ChangeSet."""

from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
import zipfile
from pathlib import Path

from sddorchestrator.mo_changes.api import (
    ChangeAction,
    ChangeValidationError,
    GitIndexReaderProtocol,
    verify_context_layout,
)
from sddorchestrator.mo_handoff.api import (
    HandoffError,
    HandoffLimits,
    HandoffRequest,
    HandoffResult,
)
from sddorchestrator.mo_handoff.registry import (
    RegistrySnapshot,
    assert_registry_unchanged,
    capture_registry,
)
from sddorchestrator.mo_handoff.verify import (
    metadata,
    validate_destination,
    validate_request,
    verify_archive,
)
from sddorchestrator.mo_project.api import ProjectPathError, check_path_spelling
from sddorchestrator.mo_sdd.api import GitRevisionReaderProtocol, TaskSelectionError

_TRACKED_MODES = frozenset({"100644", "100755"})


def _existing(root: Path, name: str, max_bytes: int) -> bytes:
    """Bound a source read and reject symlinked paths and drifting file metadata."""
    target = root
    for segment in name.split("/"):
        target = target / segment
        if target.is_symlink():
            raise HandoffError("SYMLINK_DENIED")
        if target != root / name and (not target.is_dir()):
            raise HandoffError("UNSAFE_SOURCE_PARENT")
    if not target.is_file():
        raise HandoffError("SOURCE_MISSING")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(target, flags)
        with os.fdopen(descriptor, "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_size > max_bytes:
                raise HandoffError("INVALID_SOURCE_FILE")
            if before.st_nlink != 1:
                raise HandoffError("PATH_ALIAS_DENIED")
            content = stream.read(max_bytes + 1)
            after = os.fstat(stream.fileno())
    except OSError as exc:
        raise HandoffError("SOURCE_UNAVAILABLE") from exc
    if len(content) > max_bytes or b"\x00" in content:
        raise HandoffError("INVALID_SOURCE_FILE")
    try:
        content.decode("utf-8")
    except UnicodeError as exc:
        raise HandoffError("INVALID_SOURCE_FILE") from exc
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
    ):
        raise HandoffError("SOURCE_DRIFT")
    return content


def _target(root: Path, name: str) -> Path:
    """Allow not-yet-created parents without accepting a symlinked ancestor."""
    try:
        check_path_spelling(root, name)
    except ProjectPathError as exc:
        raise HandoffError(exc.code) from exc
    current = root
    for segment in name.split("/"):
        current = current / segment
        if current.is_symlink():
            raise HandoffError("SYMLINK_DENIED")
        if current != root / name and current.exists() and not current.is_dir():
            raise HandoffError("UNSAFE_SOURCE_PARENT")
    if current.exists() and not current.is_file():
        raise HandoffError("INVALID_SOURCE_FILE")
    return current


def _member(name: str, mode: int) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name)
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | mode) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    return info


class ChangeSetZipProducer:
    """Verify observed source identity and publish exactly one fresh ZIP externally."""

    def __init__(
        self,
        git: GitRevisionReaderProtocol,
        index: GitIndexReaderProtocol,
        limits: HandoffLimits = HandoffLimits(),
    ) -> None:
        self._git = git
        self._index = index
        self._limits = limits

    def _inspect(self, request: HandoffRequest, root: Path) -> None:
        try:
            observed = self._git.inspect(root)
        except TaskSelectionError as exc:
            raise HandoffError("GIT_UNAVAILABLE") from exc
        if (
            not observed.clean
            or observed.head != request.context.base_commit
            or observed.branch != request.context.branch
        ):
            raise HandoffError("STALE_REVISION")

    def _source_modes(self, request: HandoffRequest, root: Path) -> dict[str, int]:
        """Reject source drift, untracked removals and invalid addition targets."""
        try:
            verify_context_layout(request.context, self._index)
        except ChangeValidationError as exc:
            raise HandoffError(exc.code) from exc
        modes: dict[str, int] = {}
        for item in request.changes.files:
            target = _target(root, item.path)
            try:
                mode = self._index.file_mode(root, item.path)
            except ChangeValidationError as exc:
                raise HandoffError(exc.code) from exc
            if mode is not None and mode not in _TRACKED_MODES:
                raise HandoffError("INDEX_FILE_TYPE_DENIED")
            if item.action == ChangeAction.ADD:
                if mode is not None or target.exists():
                    raise HandoffError("ADD_TARGET_EXISTS")
                try:
                    self._index.verify_source(root, request.context.base_commit, item.path, None)
                except ChangeValidationError as exc:
                    raise HandoffError(exc.code) from exc
                modes[item.path] = 0o644
                continue
            if mode is None:
                raise HandoffError("NOT_TRACKED")
            source = _existing(root, item.path, self._limits.max_file_bytes)
            try:
                self._index.verify_source(root, request.context.base_commit, item.path, source)
            except ChangeValidationError as exc:
                raise HandoffError(exc.code) from exc
            if hashlib.sha256(source).hexdigest() != item.old_sha256:
                raise HandoffError("STALE_SOURCE_HASH")
            if item.action == ChangeAction.MODIFY and source == item.new_content:
                raise HandoffError("NO_CHANGE")
            modes[item.path] = 0o755 if mode == "100755" else 0o644
        return modes

    def produce(self, request: HandoffRequest) -> HandoffResult:
        """Never modify the checkout or expose an unverified ZIP at its final name."""
        validate_request(request, self._limits)
        if request.context.repository.is_symlink():
            raise HandoffError("UNSAFE_REPOSITORY")
        root = request.context.repository.expanduser().resolve()
        if not root.is_dir():
            raise HandoffError("REPOSITORY_MISSING")
        target = validate_destination(request.destination, root)
        self._inspect(request, root)
        source_modes = self._source_modes(request, root)
        registry: RegistrySnapshot = capture_registry(root, target.name)
        self._inspect(request, root)
        self._source_modes(request, root)
        assert_registry_unchanged(root, registry)

        params = (
            json.dumps(metadata(request), sort_keys=True, ensure_ascii=False, indent=2) + "\n"
        ).encode("utf-8")
        if len(params) > 65536:
            raise HandoffError("METADATA_TOO_LARGE")
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                prefix=".sdd-handoff-", suffix=".tmp", dir=target.parent, delete=False
            ) as file:
                temporary = Path(file.name)
            with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for item in request.changes.files:
                    if item.action == ChangeAction.DELETE:
                        continue
                    if item.new_content is None:
                        raise HandoffError("INVALID_CHANGE")
                    archive.writestr(
                        _member(f"{root.name}/{item.path}", source_modes[item.path]),
                        item.new_content,
                    )
                archive.writestr(_member(f"{root.name}/.apatch/params.json", 0o600), params)
                if registry.embedded is not None:
                    archive.writestr(
                        _member(f"{root.name}/.apatch/created_patches.txt", 0o600),
                        registry.embedded,
                    )
            verify_archive(temporary, request, self._limits, registry.embedded)
            self._inspect(request, root)
            if self._source_modes(request, root) != source_modes:
                raise HandoffError("SOURCE_MODE_DRIFT")
            assert_registry_unchanged(root, registry)
            if temporary.stat().st_size > self._limits.max_archive_bytes:
                raise HandoffError("ARCHIVE_TOO_LARGE")
            digest = hashlib.sha256(temporary.read_bytes()).hexdigest()
            self._inspect(request, root)
            self._source_modes(request, root)
            assert_registry_unchanged(root, registry)
            try:
                os.link(temporary, target)
            except FileExistsError as exc:
                raise HandoffError("ZIP_ALREADY_EXISTS") from exc
            except OSError as exc:
                raise HandoffError("ZIP_PUBLICATION_FAILED") from exc
            return HandoffResult(
                destination=target,
                sha256=digest,
                size_bytes=target.stat().st_size,
                files=tuple(
                    item.path
                    for item in request.changes.files
                    if item.action != ChangeAction.DELETE
                ),
                delete_paths=request.changes.delete_paths,
                base_commit=request.context.base_commit,
                feature_branch=request.feature_branch or request.context.branch,
                includes_registry=registry.embedded is not None,
            )
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
