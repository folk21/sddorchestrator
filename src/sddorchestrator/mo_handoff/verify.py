"""Independent ZIP member, metadata, scope, and content verification."""

from __future__ import annotations

import hashlib
import json
import stat
import zipfile
from pathlib import Path
from typing import Any

from sddorchestrator.mo_changes.api import ChangeAction, FileChange
from sddorchestrator.mo_context.api import ContextError, context_layout
from sddorchestrator.mo_handoff.api import (
    HandoffError,
    HandoffErrorCode,
    HandoffLimits,
    HandoffRequest,
)
from sddorchestrator.mo_handoff.wire import (
    APATCH_DIRECTORY,
    BASE_COMMIT_KEY,
    BASE_COMMIT_PATTERN,
    COMMIT_MESSAGE_KEY,
    DELETE_PATHS_KEY,
    FEATURE_BRANCH_KEY,
    FEATURE_BRANCH_PATTERN,
    MAX_METADATA_BYTES,
    MAX_RESERVED_MEMBERS,
    METADATA_SCHEMA_VERSION,
    PARAMS_FILENAME,
    PATCH_BASENAME_PATTERN,
    PATCH_FILE_KEY,
    PATCH_SHA256_KEY,
    REGISTRY_FILENAME,
    REPOSITORY_KEY,
    REPOSITORY_PATTERN,
    SCHEMA_VERSION_KEY,
    SHA256_PATTERN,
    ZIP_FILE_TYPE_MASK,
    ZIP_UNIX_MODE_SHIFT,
)
from sddorchestrator.mo_project.api import (
    ProjectPathError,
    TargetLayout,
    check_path_set,
    path_identity,
    validate_write_path,
)

# Maximum commit message length in Unicode characters, not UTF-8 bytes.
_MAX_COMMIT_MESSAGE_CHARS = 8192

# Blank line separating the required commit subject and body.
_COMMIT_SUBJECT_BODY_SEPARATOR = "\n\n"

# ASCII control characters occupy code points below this exclusive limit.
_ASCII_CONTROL_CHARACTER_LIMIT = 32

# Only newline and horizontal tab are allowed within the control range.
_ALLOWED_COMMIT_CONTROLS = "\n\t"

# Subject and body positions in str.partition's (before, separator, after) tuple.
_COMMIT_SUBJECT_INDEX = 0
_COMMIT_BODY_INDEX = 2


def safe_change_path(name: str, area: str, layout: TargetLayout = TargetLayout()) -> None:
    try:
        validate_write_path(name, area, layout)
    except ProjectPathError as exc:
        raise HandoffError(exc.code) from exc


def validate_request(request: HandoffRequest, limits: HandoffLimits) -> tuple[FileChange, ...]:
    """Check metadata and complete changes independently of the T05 validator."""
    context = request.context
    if not REPOSITORY_PATTERN.fullmatch(context.repository.name):
        raise HandoffError(HandoffErrorCode.INVALID_REPOSITORY.value)
    target_branch = request.feature_branch if request.feature_branch is not None else context.branch
    if not FEATURE_BRANCH_PATTERN.fullmatch(target_branch) or ".." in target_branch.split("/"):
        raise HandoffError(HandoffErrorCode.INVALID_BRANCH.value)
    if (
        not BASE_COMMIT_PATTERN.fullmatch(context.base_commit)
        or request.changes.base_commit != context.base_commit
    ):
        raise HandoffError(HandoffErrorCode.BASE_MISMATCH.value)
    message = request.commit_message
    if (
        type(message) is not str
        or len(message) > _MAX_COMMIT_MESSAGE_CHARS
        or _COMMIT_SUBJECT_BODY_SEPARATOR not in message
        or not message.partition(_COMMIT_SUBJECT_BODY_SEPARATOR)[_COMMIT_SUBJECT_INDEX].strip()
        or not message.partition(_COMMIT_SUBJECT_BODY_SEPARATOR)[_COMMIT_BODY_INDEX].strip()
        or any(
            ord(char) < _ASCII_CONTROL_CHARACTER_LIMIT and char not in _ALLOWED_COMMIT_CONTROLS
            for char in message
        )
    ):
        raise HandoffError(HandoffErrorCode.INVALID_COMMIT_MESSAGE.value)
    if (
        min(
            limits.max_files,
            limits.max_file_bytes,
            limits.max_total_file_bytes,
            limits.max_archive_bytes,
        )
        < 1
    ):
        raise HandoffError(HandoffErrorCode.INVALID_LIMITS.value)
    changes = request.changes.files
    if not changes or len(changes) > limits.max_files:
        raise HandoffError(HandoffErrorCode.FILE_COUNT_INVALID.value)
    allowed = context.change_paths
    if not allowed or len(set(allowed)) != len(allowed):
        raise HandoffError(HandoffErrorCode.CHANGE_SCOPE_REQUIRED.value)
    try:
        layout, _ = context_layout(context)
    except ContextError as exc:
        raise HandoffError(exc.code) from exc
    for name in allowed:
        safe_change_path(name, context.area, layout)
    try:
        check_path_set(allowed)
    except ProjectPathError as exc:
        raise HandoffError(HandoffErrorCode.CHANGE_SCOPE_DENIED.value) from exc
    permitted = set(allowed)
    seen: set[str] = set()
    total = 0
    for item in changes:
        safe_change_path(item.path, context.area, layout)
        folded = path_identity(item.path)
        if item.path not in permitted or folded in seen:
            raise HandoffError(HandoffErrorCode.CHANGE_SCOPE_DENIED.value)
        seen.add(folded)
        if item.action == ChangeAction.DELETE:
            if item.new_content is not None or item.new_sha256 is not None:
                raise HandoffError(HandoffErrorCode.INVALID_CHANGE.value)
        elif item.action in (ChangeAction.ADD, ChangeAction.MODIFY):
            content = item.new_content
            if type(content) is not bytes or len(content) > limits.max_file_bytes:
                raise HandoffError(HandoffErrorCode.INVALID_CHANGE.value)
            try:
                content.decode("utf-8")
            except UnicodeError as exc:
                raise HandoffError(HandoffErrorCode.INVALID_CHANGE.value) from exc
            if b"\x00" in content or hashlib.sha256(content).hexdigest() != item.new_sha256:
                raise HandoffError(HandoffErrorCode.INVALID_CHANGE.value)
            total += len(content)
        else:
            raise HandoffError(HandoffErrorCode.INVALID_CHANGE.value)
        if item.action == ChangeAction.ADD:
            if item.old_sha256 is not None:
                raise HandoffError(HandoffErrorCode.INVALID_CHANGE.value)
        elif not isinstance(item.old_sha256, str) or not SHA256_PATTERN.fullmatch(item.old_sha256):
            raise HandoffError(HandoffErrorCode.INVALID_CHANGE.value)
    if total > limits.max_total_file_bytes:
        raise HandoffError(HandoffErrorCode.TOTAL_BUDGET_EXCEEDED.value)
    selected = {item.path for item in changes}
    for path in selected:
        segments = path.split("/")
        if any("/".join(segments[:i]) in selected for i in range(1, len(segments))):
            raise HandoffError(HandoffErrorCode.PATH_ANCESTOR_CONFLICT.value)
    if tuple(item.path for item in changes) != tuple(sorted(selected)):
        raise HandoffError(HandoffErrorCode.NONCANONICAL_CHANGESET.value)
    return changes


def metadata(request: HandoffRequest) -> dict[str, Any]:
    """Create exact schema-v1 metadata without a self-referential ZIP hash."""
    result: dict[str, Any] = {
        SCHEMA_VERSION_KEY: METADATA_SCHEMA_VERSION,
        REPOSITORY_KEY: request.context.repository.name,
        FEATURE_BRANCH_KEY: request.feature_branch or request.context.branch,
        PATCH_FILE_KEY: request.destination.name,
        COMMIT_MESSAGE_KEY: request.commit_message,
        BASE_COMMIT_KEY: request.context.base_commit,
    }
    removed = request.changes.delete_paths
    if removed:
        result[DELETE_PATHS_KEY] = list(removed)
    return result


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise HandoffError(HandoffErrorCode.DUPLICATE_JSON_KEY.value)
        result[key] = value
    return result


def verify_archive(
    source: Path,
    request: HandoffRequest,
    limits: HandoffLimits,
    registry: bytes | None,
) -> None:
    """Independently verify bytes, member types, names, CRC and embedded metadata."""
    validate_request(request, limits)
    root = request.context.repository.name
    expected = {
        f"{root}/{item.path}": item
        for item in request.changes.files
        if item.action != ChangeAction.DELETE
    }
    params_name = f"{root}/{APATCH_DIRECTORY}/{PARAMS_FILENAME}"
    registry_name = f"{root}/{APATCH_DIRECTORY}/{REGISTRY_FILENAME}"
    desired_names = set(expected) | {params_name}
    if registry is not None:
        desired_names.add(registry_name)
    try:
        if source.stat().st_size > limits.max_archive_bytes:
            raise HandoffError(HandoffErrorCode.ARCHIVE_TOO_LARGE.value)
        with zipfile.ZipFile(source) as archive:
            entries = archive.infolist()
            names = [info.filename for info in entries]
            if len(names) != len(set(names)) or set(names) != desired_names:
                raise HandoffError(HandoffErrorCode.UNEXPECTED_MEMBERS.value)
            if len(entries) > limits.max_files + MAX_RESERVED_MEMBERS:
                raise HandoffError(HandoffErrorCode.ARCHIVE_TOO_LARGE.value)
            if sum(item.file_size for item in entries) > limits.max_archive_bytes:
                raise HandoffError(HandoffErrorCode.ARCHIVE_TOO_LARGE.value)
            if archive.testzip() is not None:
                raise HandoffError(HandoffErrorCode.ARCHIVE_CORRUPT.value)
            for entry in entries:
                if (
                    entry.is_dir()
                    or (entry.external_attr >> ZIP_UNIX_MODE_SHIFT) & ZIP_FILE_TYPE_MASK
                    != stat.S_IFREG
                ):
                    raise HandoffError(HandoffErrorCode.INVALID_MEMBER_TYPE.value)
                if entry.filename == params_name:
                    if entry.file_size > MAX_METADATA_BYTES:
                        raise HandoffError(HandoffErrorCode.METADATA_TOO_LARGE.value)
                    raw = archive.read(entry)
                    try:
                        parsed = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
                    except (ValueError, UnicodeError) as exc:
                        raise HandoffError(HandoffErrorCode.METADATA_INVALID.value) from exc
                    if parsed != metadata(request) or PATCH_SHA256_KEY in parsed:
                        raise HandoffError(HandoffErrorCode.METADATA_MISMATCH.value)
                elif entry.filename == registry_name:
                    if archive.read(entry) != registry:
                        raise HandoffError(HandoffErrorCode.REGISTRY_MISMATCH.value)
                elif archive.read(entry) != expected[entry.filename].new_content:
                    raise HandoffError(HandoffErrorCode.SOURCE_BYTES_MISMATCH.value)
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
        raise HandoffError(HandoffErrorCode.ARCHIVE_UNREADABLE.value) from exc


def validate_destination(destination: Path, root: Path) -> Path:
    """Refuse existing output, unsafe basename and output inside the repository."""
    if not PATCH_BASENAME_PATTERN.fullmatch(destination.name):
        raise HandoffError(HandoffErrorCode.INVALID_ZIP_NAME.value)
    if destination.is_symlink() or destination.exists():
        raise HandoffError(HandoffErrorCode.ZIP_ALREADY_EXISTS.value)
    parent = destination.expanduser().parent.resolve()
    if not parent.is_dir() or parent == root or parent.is_relative_to(root):
        raise HandoffError(HandoffErrorCode.INVALID_OUTPUT_DIRECTORY.value)
    return parent / destination.name
