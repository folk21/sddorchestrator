"""Validate private batch runtime paths and persist bounded diagnostic artifacts."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
from datetime import datetime
from pathlib import Path

from sddorchestrator.mo_artifacts.api import ArtifactRef, ArtifactStoreProtocol
from sddorchestrator.mo_storage.api import (
    BatchDiagnosticRecord,
    BatchDiagnosticSummary,
    BatchRuntimePaths,
    EvidenceError,
)
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

_IDENTIFIER = re.compile(r"[A-Z][A-Z0-9_]{1,79}\Z")
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")
_DIAGNOSTIC_KINDS = frozenset({"check", "model", "validation", "transport"})
_OPERATIONS = frozenset({"APL", "BRN", "FMT", "CHK", "CMT", "STS", "MODEL", "VALIDATE"})
_OUTCOMES = frozenset({"CHECK_FAILED", "FAILED", "BLOCKED", "UNKNOWN", "NOT_RUN"})


def batch_runtime_paths(repository: Path, *, create: bool = True) -> BatchRuntimePaths:
    """Refuse parallel legacy stores and unsafe or externally visible runtime paths."""
    if not repository.is_absolute() or repository.is_symlink():
        raise EvidenceError("BATCH_REPOSITORY_INVALID")
    try:
        root = repository.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise EvidenceError("BATCH_REPOSITORY_INVALID") from exc
    ignore = root / ".gitignore"
    if not root.is_dir() or ignore.is_symlink() or not ignore.is_file():
        raise EvidenceError("BATCH_REPOSITORY_INVALID")
    try:
        ignored = ".sddo/" in ignore.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise EvidenceError("BATCH_RUNTIME_IGNORE_UNVERIFIED") from exc
    if not ignored:
        raise EvidenceError("BATCH_RUNTIME_IGNORE_UNVERIFIED")
    legacy = root / ".sddorchestrator-runtime"
    if legacy.is_symlink() or legacy.exists():
        raise EvidenceError("BATCH_RUNTIME_MIGRATION_REQUIRED")
    directory = root / ".sddo"
    if directory.is_symlink():
        raise EvidenceError("BATCH_RUNTIME_UNSAFE")
    if not create and not directory.exists():
        raise EvidenceError("BATCH_RUNTIME_NOT_FOUND")
    try:
        if create:
            directory.mkdir(mode=0o700, exist_ok=True)
        info = directory.lstat()
    except OSError as exc:
        raise EvidenceError("BATCH_RUNTIME_UNSAFE") from exc
    if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077:
        raise EvidenceError("BATCH_RUNTIME_NOT_PRIVATE")
    artifacts = directory / "artifacts"
    if artifacts.is_symlink():
        raise EvidenceError("BATCH_RUNTIME_UNSAFE")
    if artifacts.exists():
        info = artifacts.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077:
            raise EvidenceError("BATCH_RUNTIME_NOT_PRIVATE")
    return BatchRuntimePaths(
        directory=directory, database=directory / "runs.db", artifacts=artifacts
    )


class BatchDiagnosticWriter:
    """Write sanitized structured evidence using an injected private artifact store."""

    def __init__(self, store: SqliteRunStore, artifacts: ArtifactStoreProtocol) -> None:
        self._store = store
        self._artifacts = artifacts

    def save(
        self,
        session_id: str,
        task_index: int,
        attempt: int,
        summary: BatchDiagnosticSummary,
    ) -> ArtifactRef:
        if (
            summary.kind not in _DIAGNOSTIC_KINDS
            or _IDENTIFIER.fullmatch(summary.error_code) is None
            or summary.operation not in _OPERATIONS
            or summary.outcome not in _OUTCOMES
            or len(summary.recorded_at) > 40
        ):
            raise EvidenceError("BATCH_DIAGNOSTIC_INVALID")
        try:
            timestamp = datetime.fromisoformat(summary.recorded_at)
        except ValueError as exc:
            raise EvidenceError("BATCH_DIAGNOSTIC_INVALID") from exc
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise EvidenceError("BATCH_DIAGNOSTIC_INVALID")
        for digest in (summary.stdout_sha256, summary.stderr_sha256, summary.status_sha256):
            if digest is not None and _DIGEST.fullmatch(digest) is None:
                raise EvidenceError("BATCH_DIAGNOSTIC_INVALID")
        current = self._store.get_batch_attempt(session_id, task_index, attempt)
        if current is None:
            raise EvidenceError("BATCH_ATTEMPT_NOT_FOUND")
        previous = self._store.list_batch_diagnostics(session_id)
        if any(
            item.task_index == task_index and item.attempt == attempt and item.kind == summary.kind
            for item in previous
        ):
            raise EvidenceError("BATCH_DIAGNOSTIC_CONFLICT")
        contents = json.dumps(
            {
                "error_code": summary.error_code,
                "kind": summary.kind,
                "operation": summary.operation,
                "outcome": summary.outcome,
                "recorded_at": summary.recorded_at,
                "status_sha256": summary.status_sha256,
                "stderr_sha256": summary.stderr_sha256,
                "stdout_sha256": summary.stdout_sha256,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("ascii")
        if len(contents) > 4096:
            raise EvidenceError("BATCH_DIAGNOSTIC_TOO_LARGE")
        reference = self._artifacts.put("batch_diagnostic", contents)
        self._store.register_artifact(current.run_id, reference)
        self._store.attach_batch_diagnostic(
            BatchDiagnosticRecord(
                session_id=session_id,
                task_index=task_index,
                attempt=attempt,
                run_id=current.run_id,
                kind=summary.kind,
                error_code=summary.error_code,
                artifact_id=reference.artifact_id,
                recorded_at=summary.recorded_at,
            )
        )
        return reference


def _batch_terminal_report(
    repository: Path, store: SqliteRunStore, session_id: str, *, create: bool
) -> Path:
    paths = batch_runtime_paths(repository, create=create)
    session = store.get_batch_session(session_id)
    if session is None or session.status == "RUNNING" or session.finished_at is None:
        raise EvidenceError("BATCH_REPORT_NOT_TERMINAL")
    attempts = store.list_batch_attempts(session_id)
    latest = attempts[-1] if attempts else None
    diagnostics = store.list_batch_diagnostics(session_id)
    body = json.dumps(
        {
            "schema_version": 1,
            "session_id": session.session_id,
            "workstream_id": session.workstream_id,
            "status": session.status,
            "cursor": session.cursor,
            "max_tasks": session.max_tasks,
            "latest_task_id": latest.task_id if latest else None,
            "latest_attempt_status": latest.status if latest else "NOT_RUN",
            "latest_error_code": latest.error_code if latest else None,
            "diagnostic_artifact_ids": [item.artifact_id for item in diagnostics[-8:]],
            "developer_acceptance": "NOT_TRACKED",
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("ascii")
    if len(body) > 4096:
        raise EvidenceError("BATCH_REPORT_TOO_LARGE")
    reports = paths.directory / "reports"
    if reports.is_symlink():
        raise EvidenceError("BATCH_REPORT_UNSAFE")
    if not create and not reports.exists():
        raise EvidenceError("BATCH_REPORT_NOT_FOUND")
    try:
        if create:
            reports.mkdir(mode=0o700, exist_ok=True)
        mode = reports.lstat()
    except OSError as exc:
        raise EvidenceError("BATCH_REPORT_UNSAFE") from exc
    if not stat.S_ISDIR(mode.st_mode) or mode.st_mode & 0o077:
        raise EvidenceError("BATCH_REPORT_UNSAFE")
    name = "session-" + hashlib.sha256(session_id.encode("utf-8")).hexdigest() + ".json"
    target = reports / name
    if target.exists() or target.is_symlink():
        descriptor = -1
        try:
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            descriptor = os.open(target, flags)
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & 0o077:
                raise EvidenceError("BATCH_REPORT_UNSAFE")
            with os.fdopen(descriptor, "rb", closefd=False) as source:
                existing = source.read(4097)
            if existing != body:
                raise EvidenceError("BATCH_REPORT_CONFLICT")
            return target
        except OSError as exc:
            raise EvidenceError("BATCH_REPORT_UNSAFE") from exc
        finally:
            if descriptor >= 0:
                os.close(descriptor)
    if not create:
        raise EvidenceError("BATCH_REPORT_NOT_FOUND")
    temporary = reports / (".pending-" + secrets.token_hex(16))
    descriptor = -1
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(temporary, flags, 0o600)
        with os.fdopen(descriptor, "wb", closefd=False) as target_stream:
            target_stream.write(body)
            target_stream.flush()
            os.fsync(descriptor)
        os.link(temporary, target)
    except FileExistsError as exc:
        raise EvidenceError("BATCH_REPORT_CONFLICT") from exc
    except OSError as exc:
        raise EvidenceError("BATCH_REPORT_WRITE_FAILED") from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        temporary.unlink(missing_ok=True)
    return target


def write_batch_terminal_report(repository: Path, store: SqliteRunStore, session_id: str) -> Path:
    """Write one immutable private report after an operational session stops."""
    return _batch_terminal_report(repository, store, session_id, create=True)


def read_batch_terminal_report(repository: Path, store: SqliteRunStore, session_id: str) -> Path:
    """Return only an existing private report matching the observed journal snapshot."""
    return _batch_terminal_report(repository, store, session_id, create=False)
