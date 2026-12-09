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
    HandoffErrorCode,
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
from sddorchestrator.mo_handoff.wire import (
    APATCH_DIRECTORY,
    EXECUTABLE_FILE_MODE,
    MAX_METADATA_BYTES,
    METADATA_FILE_MODE,
    PARAMS_FILENAME,
    REGISTRY_FILENAME,
    SOURCE_FILE_MODE,
    ZIP_UNIX_MODE_SHIFT,
    ZIP_UNIX_SYSTEM,
)
from sddorchestrator.mo_project.api import (
    GIT_EXECUTABLE_MODE,
    GIT_REGULAR_MODES,
    ProjectPathError,
    check_path_spelling,
)
from sddorchestrator.mo_sdd.api import GitRevisionReaderProtocol, TaskSelectionError


def _existing(root: Path, name: str, max_bytes: int) -> bytes:
    """Bound a source read and reject symlinked paths and drifting file metadata."""
    target = root
    for segment in name.split("/"):
        target = target / segment
        if target.is_symlink():
            raise HandoffError(HandoffErrorCode.SYMLINK_DENIED.value)
        if target != root / name and (not target.is_dir()):
            raise HandoffError(HandoffErrorCode.UNSAFE_SOURCE_PARENT.value)
    if not target.is_file():
        raise HandoffError(HandoffErrorCode.SOURCE_MISSING.value)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(target, flags)
        with os.fdopen(descriptor, "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_size > max_bytes:
                raise HandoffError(HandoffErrorCode.INVALID_SOURCE_FILE.value)
            if before.st_nlink != 1:
                raise HandoffError(HandoffErrorCode.PATH_ALIAS_DENIED.value)
            content = stream.read(max_bytes + 1)
            after = os.fstat(stream.fileno())
    except OSError as exc:
        raise HandoffError(HandoffErrorCode.SOURCE_UNAVAILABLE.value) from exc
    if len(content) > max_bytes or b"\x00" in content:
        raise HandoffError(HandoffErrorCode.INVALID_SOURCE_FILE.value)
    try:
        content.decode("utf-8")
    except UnicodeError as exc:
        raise HandoffError(HandoffErrorCode.INVALID_SOURCE_FILE.value) from exc
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
    ):
        raise HandoffError(HandoffErrorCode.SOURCE_DRIFT.value)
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
            raise HandoffError(HandoffErrorCode.SYMLINK_DENIED.value)
        if current != root / name and current.exists() and not current.is_dir():
            raise HandoffError(HandoffErrorCode.UNSAFE_SOURCE_PARENT.value)
    if current.exists() and not current.is_file():
        raise HandoffError(HandoffErrorCode.INVALID_SOURCE_FILE.value)
    return current


def _member(name: str, mode: int) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name)
    info.create_system = ZIP_UNIX_SYSTEM
    info.external_attr = (stat.S_IFREG | mode) << ZIP_UNIX_MODE_SHIFT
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
            raise HandoffError(HandoffErrorCode.GIT_UNAVAILABLE.value) from exc
        if (
            not observed.clean
            or observed.head != request.context.base_commit
            or observed.branch != request.context.branch
        ):
            raise HandoffError(HandoffErrorCode.STALE_REVISION.value)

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
            if mode is not None and mode not in GIT_REGULAR_MODES:
                raise HandoffError(HandoffErrorCode.INDEX_FILE_TYPE_DENIED.value)
            if item.action == ChangeAction.ADD:
                if mode is not None or target.exists():
                    raise HandoffError(HandoffErrorCode.ADD_TARGET_EXISTS.value)
                try:
                    self._index.verify_source(root, request.context.base_commit, item.path, None)
                except ChangeValidationError as exc:
                    raise HandoffError(exc.code) from exc
                modes[item.path] = SOURCE_FILE_MODE
                continue
            if mode is None:
                raise HandoffError(HandoffErrorCode.NOT_TRACKED.value)
            source = _existing(root, item.path, self._limits.max_file_bytes)
            try:
                self._index.verify_source(root, request.context.base_commit, item.path, source)
            except ChangeValidationError as exc:
                raise HandoffError(exc.code) from exc
            if hashlib.sha256(source).hexdigest() != item.old_sha256:
                raise HandoffError(HandoffErrorCode.STALE_SOURCE_HASH.value)
            if item.action == ChangeAction.MODIFY and source == item.new_content:
                raise HandoffError(HandoffErrorCode.NO_CHANGE.value)
            modes[item.path] = (
                EXECUTABLE_FILE_MODE if mode == GIT_EXECUTABLE_MODE else SOURCE_FILE_MODE
            )
        return modes

    def produce(self, request: HandoffRequest) -> HandoffResult:
        """Never modify the checkout or expose an unverified ZIP at its final name."""
        validate_request(request, self._limits)
        if request.context.repository.is_symlink():
            raise HandoffError(HandoffErrorCode.UNSAFE_REPOSITORY.value)
        root = request.context.repository.expanduser().resolve()
        if not root.is_dir():
            raise HandoffError(HandoffErrorCode.REPOSITORY_MISSING.value)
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
        if len(params) > MAX_METADATA_BYTES:
            raise HandoffError(HandoffErrorCode.METADATA_TOO_LARGE.value)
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
                        raise HandoffError(HandoffErrorCode.INVALID_CHANGE.value)
                    archive.writestr(
                        _member(f"{root.name}/{item.path}", source_modes[item.path]),
                        item.new_content,
                    )
                archive.writestr(
                    _member(
                        f"{root.name}/{APATCH_DIRECTORY}/{PARAMS_FILENAME}", METADATA_FILE_MODE
                    ),
                    params,
                )
                if registry.embedded is not None:
                    archive.writestr(
                        _member(
                            f"{root.name}/{APATCH_DIRECTORY}/{REGISTRY_FILENAME}",
                            METADATA_FILE_MODE,
                        ),
                        registry.embedded,
                    )
            verify_archive(temporary, request, self._limits, registry.embedded)
            self._inspect(request, root)
            if self._source_modes(request, root) != source_modes:
                raise HandoffError(HandoffErrorCode.SOURCE_MODE_DRIFT.value)
            assert_registry_unchanged(root, registry)
            if temporary.stat().st_size > self._limits.max_archive_bytes:
                raise HandoffError(HandoffErrorCode.ARCHIVE_TOO_LARGE.value)
            digest = hashlib.sha256(temporary.read_bytes()).hexdigest()
            self._inspect(request, root)
            self._source_modes(request, root)
            assert_registry_unchanged(root, registry)
            try:
                os.link(temporary, target)
            except FileExistsError as exc:
                raise HandoffError(HandoffErrorCode.ZIP_ALREADY_EXISTS.value) from exc
            except OSError as exc:
                raise HandoffError(HandoffErrorCode.ZIP_PUBLICATION_FAILED.value) from exc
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
