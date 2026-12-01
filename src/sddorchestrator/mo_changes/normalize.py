"""Normalize bounded untrusted candidate encodings through one ChangeSet validator."""

from __future__ import annotations

import hashlib
import io
import json
import re
import stat
import zipfile
from time import monotonic

from sddorchestrator.mo_changes.api import (
    CandidateKind,
    CandidateNormalizerProtocol,
    CandidatePayload,
    ChangeLimits,
    ChangeSet,
    ChangeSetValidatorProtocol,
    ChangeValidationError,
    GitIndexReaderProtocol,
    verify_context_layout,
)
from sddorchestrator.mo_changes.source import candidate_path, read_existing, validate_path
from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_models.api import ModelReply, ReplyKind
from sddorchestrator.mo_project.api import TargetLayout, path_identity
from sddorchestrator.mo_sdd.api import GitRevisionReaderProtocol, TaskSelectionError

_HUNK = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?\Z")
_MAX_ZIP_BYTES = 8 * 1024 * 1024
_MAX_COMPRESSION_RATIO = 100
_MAX_PARSE_SECONDS = 10.0


class BatchCandidateNormalizer(CandidateNormalizerProtocol):
    """Handle exact diffs and final-file archives without granting new write rights."""

    def __init__(
        self,
        git: GitRevisionReaderProtocol,
        index: GitIndexReaderProtocol,
        validator: ChangeSetValidatorProtocol,
        limits: ChangeLimits = ChangeLimits(),
    ) -> None:
        self._git = git
        self._index = index
        self._validator = validator
        self._limits = limits

    def _inspect(self, context: ContextBundle) -> None:
        if context.repository.is_symlink():
            raise ChangeValidationError("UNSAFE_REPOSITORY")
        root = context.repository.expanduser().resolve()
        try:
            identity = self._git.inspect(root)
        except TaskSelectionError as exc:
            raise ChangeValidationError("GIT_UNAVAILABLE") from exc
        if (
            not identity.clean
            or identity.head != context.base_commit
            or identity.branch != context.branch
        ):
            raise ChangeValidationError("STALE_REVISION")

    def _operation(
        self, context: ContextBundle, path: str, data: bytes | None, layout: TargetLayout
    ) -> dict[str, object]:
        name = validate_path(path, context.area, layout)
        if name not in context.change_paths:
            raise ChangeValidationError("CHANGE_SCOPE_DENIED")
        if data is not None:
            if len(data) > self._limits.max_file_bytes or b"\x00" in data:
                raise ChangeValidationError("FILE_TOO_LARGE")
            try:
                final = data.decode("utf-8")
            except UnicodeError as exc:
                raise ChangeValidationError("INVALID_CONTENT") from exc
        else:
            final = None
        root = context.repository.expanduser().resolve()
        target = candidate_path(root, name)
        tracked = self._index.file_mode(root, name)
        if tracked is None:
            if data is None:
                raise ChangeValidationError("NOT_TRACKED")
            return {"action": "add", "path": name, "new_content": final}
        original = read_existing(target, self._limits.max_file_bytes)
        digest = hashlib.sha256(original).hexdigest()
        if data is None:
            return {"action": "delete", "path": name, "old_sha256": digest}
        return {"action": "modify", "path": name, "old_sha256": digest, "new_content": final}

    def _unified(
        self, context: ContextBundle, payload: str, layout: TargetLayout
    ) -> list[dict[str, object]]:
        if not payload or "\x00" in payload or not payload.endswith("\n"):
            raise ChangeValidationError("DIFF_INVALID")
        lines = payload.splitlines(keepends=True)
        operations: list[dict[str, object]] = []
        seen: set[str] = set()
        position = 0
        deadline = monotonic() + _MAX_PARSE_SECONDS
        while position < len(lines):
            if monotonic() > deadline or position + 2 >= len(lines):
                raise ChangeValidationError("DIFF_INVALID")
            old_header = lines[position]
            new_header = lines[position + 1]
            if not old_header.startswith("--- ") or not new_header.startswith("+++ "):
                raise ChangeValidationError("DIFF_INVALID")
            old_label = old_header[4:-1]
            new_label = new_header[4:-1]
            if old_label == "/dev/null":
                if not new_label.startswith("b/"):
                    raise ChangeValidationError("DIFF_INVALID")
                path = new_label[2:]
                original: list[str] = []
            else:
                if not old_label.startswith("a/"):
                    raise ChangeValidationError("DIFF_INVALID")
                path = old_label[2:]
                if new_label not in ("/dev/null", f"b/{path}"):
                    raise ChangeValidationError("DIFF_RENAME_UNSUPPORTED")
                validate_path(path, context.area, layout)
                if path not in context.change_paths:
                    raise ChangeValidationError("CHANGE_SCOPE_DENIED")
                source = read_existing(
                    candidate_path(context.repository.expanduser().resolve(), path),
                    self._limits.max_file_bytes,
                )
                original = source.decode("utf-8").splitlines(keepends=True)
            if path_identity(path) in seen:
                raise ChangeValidationError("DUPLICATE_OR_COLLIDING_PATH")
            seen.add(path_identity(path))
            if len(seen) > self._limits.max_operations:
                raise ChangeValidationError("FILE_COUNT_EXCEEDED")
            position += 2
            before = 0
            output: list[str] = []
            hunk_count = 0
            while position < len(lines) and lines[position].startswith("@@ "):
                match = _HUNK.fullmatch(lines[position][:-1])
                if match is None:
                    raise ChangeValidationError("DIFF_INVALID")
                old_start, old_count, new_start, new_count = (
                    int(match.group(1)),
                    int(match.group(2)) if match.group(2) is not None else 1,
                    int(match.group(3)),
                    int(match.group(4)) if match.group(4) is not None else 1,
                )
                old_pos = old_start - 1 if old_count else old_start
                new_pos = new_start - 1 if new_count else new_start
                if (
                    old_pos < before
                    or old_pos > len(original)
                    or new_pos != len(output) + old_pos - before
                ):
                    raise ChangeValidationError("DIFF_HUNK_MISMATCH")
                output.extend(original[before:old_pos])
                before = old_pos
                position += 1
                consumed_old = consumed_new = 0
                while position < len(lines) and (
                    consumed_old < old_count or consumed_new < new_count
                ):
                    item = lines[position]
                    if not item or item[0] not in " +-":
                        raise ChangeValidationError("DIFF_INVALID")
                    prefix = item[0]
                    value = item[1:]
                    position += 1
                    if (
                        position < len(lines)
                        and lines[position] == "\\ No newline at end of file\n"
                    ):
                        if not value.endswith("\n"):
                            raise ChangeValidationError("DIFF_INVALID")
                        value = value[:-1]
                        position += 1
                    if prefix in " -":
                        if before >= len(original) or original[before] != value:
                            raise ChangeValidationError("DIFF_HUNK_MISMATCH")
                        before += 1
                        consumed_old += 1
                    if prefix in " +":
                        output.append(value)
                        consumed_new += 1
                    if consumed_old > old_count or consumed_new > new_count:
                        raise ChangeValidationError("DIFF_HUNK_MISMATCH")
                if (consumed_old, consumed_new) != (old_count, new_count):
                    raise ChangeValidationError("DIFF_HUNK_MISMATCH")
                hunk_count += 1
            if hunk_count == 0:
                raise ChangeValidationError("DIFF_INVALID")
            output.extend(original[before:])
            final = "".join(output).encode("utf-8")
            if new_label == "/dev/null":
                if final:
                    raise ChangeValidationError("DIFF_HUNK_MISMATCH")
                operations.append(self._operation(context, path, None, layout))
            else:
                operations.append(self._operation(context, path, final, layout))
            if position < len(lines) and not lines[position].startswith("--- "):
                raise ChangeValidationError("DIFF_INVALID")
        return operations

    def _archive(
        self, context: ContextBundle, payload: bytes, layout: TargetLayout
    ) -> list[dict[str, object]]:
        if not payload or len(payload) > _MAX_ZIP_BYTES:
            raise ChangeValidationError("ARCHIVE_TOO_LARGE")
        operations: list[dict[str, object]] = []
        names: set[str] = set()
        total = 0
        deadline = monotonic() + _MAX_PARSE_SECONDS
        try:
            with zipfile.ZipFile(io.BytesIO(payload)) as source:
                entries = source.infolist()
                if not 1 <= len(entries) <= self._limits.max_operations:
                    raise ChangeValidationError("ARCHIVE_INVALID")
                for info in entries:
                    if monotonic() > deadline:
                        raise ChangeValidationError("ARCHIVE_TIMEOUT")
                    mode = (info.external_attr >> 16) & 0o170000
                    if (
                        info.is_dir()
                        or info.create_system != 3
                        or mode != stat.S_IFREG
                        or info.flag_bits & 1
                        or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                        or info.file_size > self._limits.max_file_bytes
                        or info.file_size > max(info.compress_size, 1) * _MAX_COMPRESSION_RATIO
                    ):
                        raise ChangeValidationError("ARCHIVE_UNSAFE_MEMBER")
                    path = validate_path(info.filename, context.area, layout)
                    if path_identity(path) in names:
                        raise ChangeValidationError("DUPLICATE_OR_COLLIDING_PATH")
                    names.add(path_identity(path))
                    total += info.file_size
                    if total > self._limits.max_total_bytes:
                        raise ChangeValidationError("TOTAL_BUDGET_EXCEEDED")
                    if path not in context.change_paths:
                        raise ChangeValidationError("CHANGE_SCOPE_DENIED")
                    data = source.read(info)
                    if len(data) != info.file_size:
                        raise ChangeValidationError("ARCHIVE_INVALID")
                    operations.append(self._operation(context, path, data, layout))
        except ChangeValidationError:
            raise
        except (OSError, UnicodeError, ValueError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
            raise ChangeValidationError("ARCHIVE_INVALID") from exc
        return operations

    def normalize(self, context: ContextBundle, candidate: CandidatePayload) -> ChangeSet:
        if candidate.base_commit != context.base_commit:
            raise ChangeValidationError("INVALID_REPLY_BASE")
        self._inspect(context)
        layout = verify_context_layout(context, self._index)
        if candidate.kind == CandidateKind.STRUCTURED:
            if not isinstance(candidate.payload, str):
                raise ChangeValidationError("INVALID_SCHEMA")
            try:
                candidate.payload.encode("utf-8")
            except UnicodeError as exc:
                raise ChangeValidationError("INVALID_ENCODING") from exc
            payload = candidate.payload
        elif candidate.kind == CandidateKind.UNIFIED_DIFF:
            if not isinstance(candidate.payload, str):
                raise ChangeValidationError("DIFF_INVALID")
            try:
                candidate_size = len(candidate.payload.encode("utf-8"))
            except UnicodeError as exc:
                raise ChangeValidationError("INVALID_ENCODING") from exc
            if candidate_size > self._limits.max_payload_bytes:
                raise ChangeValidationError("PAYLOAD_TOO_LARGE")
            operations = self._unified(context, candidate.payload, layout)
            payload = json.dumps({"changes": operations}, ensure_ascii=False)
        elif candidate.kind == CandidateKind.ZIP:
            if not isinstance(candidate.payload, bytes):
                raise ChangeValidationError("ARCHIVE_INVALID")
            operations = self._archive(context, candidate.payload, layout)
            payload = json.dumps({"changes": operations}, ensure_ascii=False)
        else:
            raise ChangeValidationError("CANDIDATE_KIND_UNSUPPORTED")
        if len(payload.encode("utf-8")) > self._limits.max_payload_bytes:
            raise ChangeValidationError("PAYLOAD_TOO_LARGE")
        result = self._validator.validate(
            context, ModelReply(ReplyKind.PATCH, payload, candidate.base_commit)
        )
        self._inspect(context)
        return result
