"""Strict, read-only validation of bounded structured source changes."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import cast

from sddorchestrator.mo_changes.api import (
    ChangeAction,
    ChangeLimits,
    ChangeSet,
    ChangeValidationError,
    FileChange,
    GitIndexReaderProtocol,
    verify_context_layout,
)
from sddorchestrator.mo_changes.apply import replace_once
from sddorchestrator.mo_changes.source import (
    TRACKED_MODES,
    candidate_path,
    read_existing,
    validate_path,
)
from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_models.api import ModelReply, ReplyKind
from sddorchestrator.mo_project.api import ProjectPathError, check_path_set, path_identity
from sddorchestrator.mo_sdd.api import GitRevisionReaderProtocol, TaskSelectionError

_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ChangeValidationError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _content(value: object, limit: int) -> bytes:
    if type(value) is not str or "\x00" in value:
        raise ChangeValidationError("INVALID_CONTENT")
    result = value.encode("utf-8")
    if len(result) > limit:
        raise ChangeValidationError("FILE_TOO_LARGE")
    return result


def _sha(value: object) -> str:
    if type(value) is not str or not _DIGEST.fullmatch(value):
        raise ChangeValidationError("INVALID_OLD_HASH")
    return value


def _file_change(path: str, action: ChangeAction, old: str | None, new: bytes | None) -> FileChange:
    return FileChange(
        path, action, old, new, hashlib.sha256(new).hexdigest() if new is not None else None
    )


class ChangeSetValidator:
    """Build a complete ChangeSet in memory without touching repository files."""

    def __init__(
        self,
        git: GitRevisionReaderProtocol,
        index: GitIndexReaderProtocol,
        limits: ChangeLimits = ChangeLimits(),
    ) -> None:
        if (
            min(
                limits.max_operations,
                limits.max_payload_bytes,
                limits.max_file_bytes,
                limits.max_total_bytes,
            )
            < 1
        ):
            raise ChangeValidationError("INVALID_BUDGET")
        self._git = git
        self._index = index
        self._limits = limits

    def validate(self, context: ContextBundle, reply: ModelReply) -> ChangeSet:
        if (
            reply.kind != ReplyKind.PATCH
            or not _SHA.fullmatch(context.base_commit)
            or reply.base_commit != context.base_commit
        ):
            raise ChangeValidationError("INVALID_REPLY_BASE")
        if context.repository.is_symlink():
            raise ChangeValidationError("UNSAFE_REPOSITORY")
        root = context.repository.expanduser().resolve()
        if not root.is_dir():
            raise ChangeValidationError("SOURCE_UNAVAILABLE")

        def inspect() -> None:
            try:
                observed = self._git.inspect(root)
            except TaskSelectionError as exc:
                raise ChangeValidationError("GIT_UNAVAILABLE") from exc
            if (
                not observed.clean
                or observed.head != context.base_commit
                or observed.branch != context.branch
            ):
                raise ChangeValidationError("STALE_REVISION")

        inspect()
        layout = verify_context_layout(context, self._index)
        raw = reply.payload.encode("utf-8")
        if not raw or len(raw) > self._limits.max_payload_bytes:
            raise ChangeValidationError("PAYLOAD_TOO_LARGE")
        try:
            payload: object = json.loads(reply.payload, object_pairs_hook=_unique_object)
        except json.JSONDecodeError as exc:
            raise ChangeValidationError("INVALID_JSON") from exc
        if not isinstance(payload, dict):
            raise ChangeValidationError("INVALID_SCHEMA")
        document = cast(dict[str, object], payload)
        if set(document) != {"changes"}:
            raise ChangeValidationError("INVALID_SCHEMA")
        raw_operations = document["changes"]
        if not isinstance(raw_operations, list):
            raise ChangeValidationError("INVALID_SCHEMA")
        operations = cast(list[object], raw_operations)
        if not 1 <= len(operations) <= self._limits.max_operations:
            raise ChangeValidationError("INVALID_SCHEMA")
        allowed = set(context.change_paths)
        if not allowed:
            raise ChangeValidationError("CHANGE_SCOPE_REQUIRED")
        if len(allowed) != len(context.change_paths):
            raise ChangeValidationError("CHANGE_SCOPE_INVALID")
        for name in allowed:
            validate_path(name, context.area, layout)

        try:
            check_path_set(context.change_paths)
        except ProjectPathError as exc:
            raise ChangeValidationError("DUPLICATE_OR_COLLIDING_PATH") from exc

        claimed: set[str] = set()
        changes: list[FileChange] = []
        byte_count = 0
        source_hashes: dict[str, str] = {}
        added_paths: list[str] = []

        def register(name: object) -> tuple[str, Path, str | None]:
            path = validate_path(name, context.area, layout)
            if path not in allowed:
                raise ChangeValidationError("CHANGE_SCOPE_DENIED")
            folded = path_identity(path)
            if folded in claimed:
                raise ChangeValidationError("DUPLICATE_OR_COLLIDING_PATH")
            claimed.add(folded)
            target = candidate_path(root, path)
            mode = self._index.file_mode(root, path)
            if mode is not None and mode not in TRACKED_MODES:
                raise ChangeValidationError("INDEX_FILE_TYPE_DENIED")
            return path, target, mode

        for raw_operation in operations:
            if not isinstance(raw_operation, dict):
                raise ChangeValidationError("INVALID_SCHEMA")
            operation = cast(dict[str, object], raw_operation)
            action = operation.get("action")
            if not isinstance(action, str):
                raise ChangeValidationError("INVALID_SCHEMA")
            if action not in {"add", "modify", "delete", "rename"}:
                raise ChangeValidationError("INVALID_ACTION")
            if action == "add":
                if set(operation) != {"action", "path", "new_content"}:
                    raise ChangeValidationError("INVALID_SCHEMA")
                path, target, mode = register(operation["path"])
                if mode is not None or target.exists():
                    raise ChangeValidationError("ADD_TARGET_EXISTS")
                content = _content(operation["new_content"], self._limits.max_file_bytes)
                changes.append(_file_change(path, ChangeAction.ADD, None, content))
                added_paths.append(path)
                byte_count += len(content)
            elif action in {"modify", "delete"}:
                is_fragment = action == "modify" and "old_text" in operation
                keys = (
                    {"action", "path", "old_sha256", "old_text", "new_text"}
                    if is_fragment
                    else {"action", "path", "old_sha256"}
                    if action == "delete"
                    else {"action", "path", "old_sha256", "new_content"}
                )
                if set(operation) != keys:
                    raise ChangeValidationError("INVALID_SCHEMA")
                path, target, mode = register(operation["path"])
                if mode is None:
                    raise ChangeValidationError("NOT_TRACKED")
                source = read_existing(target, self._limits.max_file_bytes)
                self._index.verify_source(root, context.base_commit, path, source)
                old = _sha(operation["old_sha256"])
                if hashlib.sha256(source).hexdigest() != old:
                    raise ChangeValidationError("STALE_SOURCE_HASH")
                source_hashes[path] = old
                if action == "delete":
                    changes.append(_file_change(path, ChangeAction.DELETE, old, None))
                else:
                    if is_fragment:
                        old_text = operation["old_text"]
                        new_text = operation["new_text"]
                        if not isinstance(old_text, str) or not isinstance(new_text, str):
                            raise ChangeValidationError("INVALID_REPLACEMENT")
                        content = replace_once(source, old_text, new_text)
                        if len(content) > self._limits.max_file_bytes:
                            raise ChangeValidationError("FILE_TOO_LARGE")
                    else:
                        content = _content(operation["new_content"], self._limits.max_file_bytes)
                    if source == content:
                        raise ChangeValidationError("NO_CHANGE")
                    changes.append(_file_change(path, ChangeAction.MODIFY, old, content))
                    byte_count += len(content)
            else:
                if set(operation) != {"action", "from_path", "path", "old_sha256", "new_content"}:
                    raise ChangeValidationError("INVALID_SCHEMA")
                old_path, source_path, old_mode = register(operation["from_path"])
                new_path, target, new_mode = register(operation["path"])
                if old_mode is None:
                    raise ChangeValidationError("NOT_TRACKED")
                if new_mode is not None or target.exists():
                    raise ChangeValidationError("ADD_TARGET_EXISTS")
                source = read_existing(source_path, self._limits.max_file_bytes)
                self._index.verify_source(root, context.base_commit, old_path, source)
                old = _sha(operation["old_sha256"])
                if hashlib.sha256(source).hexdigest() != old:
                    raise ChangeValidationError("STALE_SOURCE_HASH")
                source_hashes[old_path] = old
                added_paths.append(new_path)
                content = _content(operation["new_content"], self._limits.max_file_bytes)
                changes.extend(
                    (
                        _file_change(old_path, ChangeAction.DELETE, old, None),
                        _file_change(new_path, ChangeAction.ADD, None, content),
                    )
                )
                byte_count += len(content)
            if byte_count > self._limits.max_total_bytes:
                raise ChangeValidationError("TOTAL_BUDGET_EXCEEDED")
        if len(changes) > self._limits.max_operations:
            raise ChangeValidationError("FILE_COUNT_EXCEEDED")
        inspect()
        for path, old_digest in source_hashes.items():
            current = candidate_path(root, path)
            observed = read_existing(current, self._limits.max_file_bytes)
            self._index.verify_source(root, context.base_commit, path, observed)
            if hashlib.sha256(observed).hexdigest() != old_digest:
                raise ChangeValidationError("SOURCE_DRIFT")
        for path in added_paths:
            target = candidate_path(root, path)
            if target.exists() or self._index.file_mode(root, path) is not None:
                raise ChangeValidationError("ADD_TARGET_EXISTS")
            self._index.verify_source(root, context.base_commit, path, None)
        verify_context_layout(context, self._index)
        inspect()
        return ChangeSet(context.base_commit, tuple(sorted(changes, key=lambda c: c.path)))
