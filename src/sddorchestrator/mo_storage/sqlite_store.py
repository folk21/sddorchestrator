"""Transactional local SQLite evidence with crash-visible external intents."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import cast

from sddorchestrator.mo_artifacts.api import ArtifactRef
from sddorchestrator.mo_storage.api import (
    AttemptRecord,
    BatchDiagnosticRecord,
    BatchSessionRecord,
    BatchTaskAttempt,
    ChangeJournalEntry,
    EvidenceError,
    EvidenceEvent,
    OperationIntent,
    OperationOutcome,
    OperationRecord,
    RunRecord,
    UsageEvidence,
    UsageSource,
)
from sddorchestrator.mo_storage.schema import BATCH_SCHEMA, SCHEMA, SCHEMA_VERSION

_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,159}\Z")
_SHA = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")
_RUN_FINAL = frozenset({"BLOCKED", "FAILED", "INTERRUPTED", "UNKNOWN", "REVIEW_REQUIRED"})
_ATTEMPT_FINAL = frozenset({"COMPLETED", "FAILED", "BLOCKED", "UNKNOWN", "INTERRUPTED"})
_LOCAL_OPERATIONS = frozenset({"APL", "BRN", "FMT", "CHK", "CMT", "STS", "REV"})


def _token(value: object) -> str:
    if not isinstance(value, str) or _TOKEN.fullmatch(value) is None:
        raise EvidenceError("INVALID_IDENTIFIER")
    return value


def _sha(value: object) -> str:
    if not isinstance(value, str) or _SHA.fullmatch(value) is None:
        raise EvidenceError("INVALID_DIGEST")
    return value


def _validated_usage_source(value: object) -> UsageSource:
    """Reject untrusted provenance values before persisting usage."""
    if not isinstance(value, UsageSource):
        raise EvidenceError("USAGE_SOURCE_INVALID")
    return value


def _date(value: object) -> str:
    if not isinstance(value, str) or len(value) > 40:
        raise EvidenceError("INVALID_TIMESTAMP")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise EvidenceError("INVALID_TIMESTAMP") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise EvidenceError("INVALID_TIMESTAMP")
    return value


def _path(value: object) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 240
        or value.startswith("/")
        or "\\" in value
        or "\x00" in value
        or any(part in {"", ".", "..", ".git", ".apatch"} for part in value.split("/"))
    ):
        raise EvidenceError("INVALID_CHANGED_PATH")
    return value


def _private_database(location: Path, *, create: bool = True) -> Path:
    """Use an explicitly selected private runtime directory, never a symlink."""
    if not location.is_absolute() or location.name in {"", ".", ".."}:
        raise EvidenceError("DATABASE_PATH_INVALID")
    parent = location.parent
    if parent.is_symlink():
        raise EvidenceError("DATABASE_PATH_UNSAFE")
    if not parent.exists():
        if not create:
            raise EvidenceError("DATABASE_NOT_FOUND")
        parent.mkdir(parents=True, mode=0o700)
    info = parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077:
        raise EvidenceError("DATABASE_DIRECTORY_NOT_PRIVATE")
    try:
        existing = location.lstat()
    except FileNotFoundError:
        if not create:
            raise EvidenceError("DATABASE_NOT_FOUND")
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        try:
            descriptor = os.open(location, flags, 0o600)
        except FileExistsError as exc:
            raise EvidenceError("DATABASE_PATH_UNSAFE") from exc
        else:
            os.close(descriptor)
    else:
        if not stat.S_ISREG(existing.st_mode) or existing.st_nlink != 1 or existing.st_mode & 0o077:
            raise EvidenceError("DATABASE_FILE_NOT_PRIVATE")
    return location


class SqliteRunStore:
    """Persistent run journal; neither Git nor apatch execution is performed here."""

    def __init__(self, database: Path, *, read_only: bool = False) -> None:
        self._database = _private_database(database, create=not read_only)
        if read_only:
            # The journal uses rollback mode. Refuse recovery/WAL files during inspection.
            for suffix in ("-wal", "-shm", "-journal"):
                sidecar = database.with_name(database.name + suffix)
                if sidecar.exists() or sidecar.is_symlink():
                    raise EvidenceError("DATABASE_INSPECTION_BUSY")
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            descriptor = os.open(database, flags)
            try:
                info = os.fstat(descriptor)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & 0o077:
                    raise EvidenceError("DATABASE_FILE_NOT_PRIVATE")
                header = os.read(descriptor, 100)
            finally:
                os.close(descriptor)
            if (
                len(header) != 100
                or header[:16] != b"SQLite format 3\x00"
                or header[18:20] != b"\x01\x01"
            ):
                raise EvidenceError("DATABASE_INSPECTION_UNSUPPORTED")
            self._db = sqlite3.connect(
                self._database.as_uri() + "?mode=ro", uri=True, timeout=5.0, isolation_level=None
            )
        else:
            self._db = sqlite3.connect(self._database, timeout=5.0, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        try:
            if read_only:
                self._db.execute("PRAGMA query_only = ON")
                self._db.execute("BEGIN")
                version = self._db.execute("PRAGMA user_version").fetchone()
                if version is None or int(version[0]) != SCHEMA_VERSION:
                    raise EvidenceError("DATABASE_SCHEMA_UNSUPPORTED")
            else:
                self._initialize_schema()
        except BaseException:
            self._db.close()
            raise

    def _initialize_schema(self) -> None:
        result = self._db.execute("PRAGMA user_version").fetchone()
        version = int(result[0]) if result is not None else -1
        if version == SCHEMA_VERSION:
            return
        if version == 1:
            try:
                self._db.executescript(
                    "BEGIN IMMEDIATE;\n"
                    + BATCH_SCHEMA
                    + f"PRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;"
                )
            except sqlite3.DatabaseError as exc:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise EvidenceError("DATABASE_SCHEMA_FAILED") from exc
            return
        if version != 0:
            raise EvidenceError("DATABASE_SCHEMA_UNSUPPORTED")
        existing = self._db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()
        if existing is not None:
            raise EvidenceError("DATABASE_SCHEMA_UNRECOGNIZED")
        try:
            self._db.executescript(
                "BEGIN IMMEDIATE;\n"
                + SCHEMA
                + BATCH_SCHEMA
                + f"PRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;"
            )
        except sqlite3.DatabaseError as exc:
            self._db.execute("ROLLBACK")
            raise EvidenceError("DATABASE_SCHEMA_FAILED") from exc

    @contextmanager
    def _write(self) -> Generator[None, None, None]:
        self._db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self._db.execute("ROLLBACK")
            raise
        else:
            self._db.execute("COMMIT")

    def close(self) -> None:
        self._db.close()

    def start_run(self, record: RunRecord) -> None:
        if record.status != "RUNNING" or record.finished_at is not None:
            raise EvidenceError("RUN_INITIAL_STATUS_INVALID")
        values = (
            _token(record.run_id),
            _token(record.project_id),
            _token(record.task_id),
            _sha(record.plan_revision),
            _sha(record.base_commit),
            _token(record.branch),
            _date(record.started_at),
            record.status,
        )
        with self._write():
            try:
                self._db.execute(
                    "INSERT INTO run (run_id, project_id, task_id, plan_revision, base_commit, "
                    "branch, started_at, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    values,
                )
            except sqlite3.IntegrityError as exc:
                raise EvidenceError("RUN_ALREADY_EXISTS") from exc

    def get_run(self, run_id: str) -> RunRecord | None:
        row = self._db.execute("SELECT * FROM run WHERE run_id = ?", (_token(run_id),)).fetchone()
        if row is None:
            return None
        return RunRecord(
            run_id=str(row["run_id"]),
            project_id=str(row["project_id"]),
            task_id=str(row["task_id"]),
            plan_revision=str(row["plan_revision"]),
            base_commit=str(row["base_commit"]),
            branch=str(row["branch"]),
            started_at=str(row["started_at"]),
            status=str(row["status"]),
            finished_at=row["finished_at"],
        )

    def finish_run(self, run_id: str, status: str, finished_at: str) -> None:
        if status not in _RUN_FINAL:
            raise EvidenceError("RUN_FINAL_STATUS_INVALID")
        finished = _date(finished_at)
        with self._write():
            row = self.get_run(run_id)
            if row is None:
                raise EvidenceError("RUN_NOT_FOUND")
            if row.status == status and row.finished_at == finished:
                return
            if row.status != "RUNNING":
                raise EvidenceError("RUN_ALREADY_FINISHED")
            if status == "REVIEW_REQUIRED":
                latest = self._db.execute(
                    "SELECT sequence, status FROM attempt WHERE run_id = ? "
                    "ORDER BY sequence DESC LIMIT 1",
                    (run_id,),
                ).fetchone()
                if latest is None or latest["status"] != "COMPLETED":
                    raise EvidenceError("RUN_REVIEW_UNVERIFIED")
                active = self._db.execute(
                    "SELECT 1 FROM attempt WHERE run_id = ? AND status = 'RUNNING' LIMIT 1",
                    (run_id,),
                ).fetchone()
                unresolved = self._db.execute(
                    "SELECT 1 FROM operation WHERE run_id = ? "
                    "AND outcome IN ('UNKNOWN', 'INTERRUPTED') LIMIT 1",
                    (run_id,),
                ).fetchone()
                latest_failed = self._db.execute(
                    "SELECT 1 FROM operation WHERE run_id = ? AND attempt = ? "
                    "AND outcome != 'CONFIRMED' LIMIT 1",
                    (run_id, int(latest["sequence"])),
                ).fetchone()
                if active is not None or unresolved is not None or latest_failed is not None:
                    raise EvidenceError("RUN_REVIEW_UNVERIFIED")
            self._db.execute(
                "UPDATE run SET status = ?, finished_at = ? WHERE run_id = ?",
                (status, finished, run_id),
            )

    def begin_attempt(self, record: AttemptRecord) -> None:
        if record.sequence <= 0 or record.status != "RUNNING" or record.finished_at is not None:
            raise EvidenceError("ATTEMPT_INVALID")
        _token(record.run_id)
        _date(record.started_at)
        with self._write():
            current = self.get_attempt(record.run_id, record.sequence)
            if current is not None:
                if current == record:
                    return
                raise EvidenceError("ATTEMPT_CONFLICT")
            try:
                self._db.execute(
                    "INSERT INTO attempt (run_id, sequence, started_at, status) "
                    "VALUES (?, ?, ?, ?)",
                    (record.run_id, record.sequence, record.started_at, record.status),
                )
            except sqlite3.IntegrityError as exc:
                raise EvidenceError("RUN_NOT_FOUND") from exc

    def get_attempt(self, run_id: str, sequence: int) -> AttemptRecord | None:
        row = self._db.execute(
            "SELECT * FROM attempt WHERE run_id = ? AND sequence = ?",
            (_token(run_id), sequence),
        ).fetchone()
        if row is None:
            return None
        return AttemptRecord(
            run_id=str(row["run_id"]),
            sequence=int(row["sequence"]),
            started_at=str(row["started_at"]),
            status=str(row["status"]),
            finished_at=row["finished_at"],
            error_code=row["error_code"],
        )

    def finish_attempt(
        self,
        run_id: str,
        sequence: int,
        status: str,
        finished_at: str,
        error_code: str | None = None,
    ) -> None:
        if status not in _ATTEMPT_FINAL:
            raise EvidenceError("ATTEMPT_FINAL_STATUS_INVALID")
        finished = _date(finished_at)
        if error_code is not None:
            _token(error_code)
        with self._write():
            current = self.get_attempt(run_id, sequence)
            if current is None:
                raise EvidenceError("ATTEMPT_NOT_FOUND")
            if (current.status, current.finished_at, current.error_code) == (
                status,
                finished,
                error_code,
            ):
                return
            if current.status != "RUNNING":
                raise EvidenceError("ATTEMPT_ALREADY_FINISHED")
            if status == "COMPLETED":
                unresolved = self._db.execute(
                    "SELECT 1 FROM operation WHERE run_id = ? AND attempt = ? "
                    "AND outcome IN ('UNKNOWN', 'INTERRUPTED') LIMIT 1",
                    (run_id, sequence),
                ).fetchone()
                if unresolved is not None:
                    raise EvidenceError("OPERATION_UNRESOLVED")
                not_confirmed = self._db.execute(
                    "SELECT 1 FROM operation WHERE run_id = ? AND attempt = ? "
                    "AND outcome != 'CONFIRMED' LIMIT 1",
                    (run_id, sequence),
                ).fetchone()
                if not_confirmed is not None:
                    raise EvidenceError("OPERATION_NOT_CONFIRMED")
            self._db.execute(
                "UPDATE attempt SET status = ?, finished_at = ?, error_code = ? "
                "WHERE run_id = ? AND sequence = ?",
                (status, finished, error_code, run_id, sequence),
            )

    def record_intent(self, intent: OperationIntent) -> None:
        if intent.attempt <= 0 or intent.sequence <= 0 or intent.operation not in _LOCAL_OPERATIONS:
            raise EvidenceError("OPERATION_INVALID")
        _token(intent.run_id)
        _token(intent.patch_name)
        _token(intent.expected_branch)
        _date(intent.started_at)
        with self._write():
            existing = self.get_operation(intent.run_id, intent.attempt, intent.sequence)
            if existing is not None:
                if existing.intent == intent:
                    return
                raise EvidenceError("OPERATION_CONFLICT")
            attempt = self.get_attempt(intent.run_id, intent.attempt)
            if attempt is None or attempt.status != "RUNNING":
                raise EvidenceError("OPERATION_ATTEMPT_NOT_ACTIVE")
            try:
                self._db.execute(
                    "INSERT INTO operation (run_id, attempt, sequence, operation, patch_name, "
                    "expected_branch, started_at, outcome) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        intent.run_id,
                        intent.attempt,
                        intent.sequence,
                        intent.operation,
                        intent.patch_name,
                        intent.expected_branch,
                        intent.started_at,
                        OperationOutcome.UNKNOWN.value,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise EvidenceError("OPERATION_ALREADY_REGISTERED") from exc

    def get_operation(self, run_id: str, attempt: int, sequence: int) -> OperationRecord | None:
        row = self._db.execute(
            "SELECT * FROM operation WHERE run_id = ? AND attempt = ? AND sequence = ?",
            (_token(run_id), attempt, sequence),
        ).fetchone()
        if row is None:
            return None
        return OperationRecord(
            intent=OperationIntent(
                run_id=str(row["run_id"]),
                attempt=int(row["attempt"]),
                sequence=int(row["sequence"]),
                operation=str(row["operation"]),
                patch_name=str(row["patch_name"]),
                expected_branch=str(row["expected_branch"]),
                started_at=str(row["started_at"]),
            ),
            outcome=OperationOutcome(str(row["outcome"])),
            exit_code=row["exit_code"],
            status_sha256=row["status_sha256"],
            error_code=row["error_code"],
        )

    def observe_operation(self, record: OperationRecord) -> None:
        if record.outcome == OperationOutcome.CONFIRMED:
            if record.exit_code != 0 or record.status_sha256 is None:
                raise EvidenceError("OPERATION_CONFIRMATION_UNVERIFIED")
        if record.status_sha256 is not None:
            _sha(record.status_sha256)
        if record.error_code is not None:
            _token(record.error_code)
        with self._write():
            current = self.get_operation(
                record.intent.run_id, record.intent.attempt, record.intent.sequence
            )
            if current is None or current.intent != record.intent:
                raise EvidenceError("OPERATION_INTENT_MISMATCH")
            if current == record:
                return
            if current.outcome != OperationOutcome.UNKNOWN:
                raise EvidenceError("OPERATION_ALREADY_RECONCILED")
            self._db.execute(
                "UPDATE operation SET outcome = ?, exit_code = ?, status_sha256 = ?, "
                "error_code = ? WHERE run_id = ? AND attempt = ? AND sequence = ?",
                (
                    record.outcome.value,
                    record.exit_code,
                    record.status_sha256,
                    record.error_code,
                    record.intent.run_id,
                    record.intent.attempt,
                    record.intent.sequence,
                ),
            )

    def record_usage(self, evidence: UsageEvidence) -> None:
        _validated_usage_source(evidence.source)
        counters = (
            evidence.input_tokens,
            evidence.output_tokens,
            evidence.cached_input_tokens,
            evidence.reasoning_tokens,
            evidence.cached_write_tokens,
        )
        if any(value is not None and (type(value) is not int or value < 0) for value in counters):
            raise EvidenceError("USAGE_COUNTER_INVALID")
        if evidence.source == UsageSource.UNKNOWN and any(v is not None for v in counters):
            raise EvidenceError("USAGE_UNKNOWN_MUST_BE_NULL")
        if evidence.source != UsageSource.UNKNOWN and all(v is None for v in counters):
            raise EvidenceError("USAGE_MEASUREMENT_MISSING")
        if (
            evidence.input_tokens is not None
            and evidence.cached_input_tokens is not None
            and evidence.cached_input_tokens > evidence.input_tokens
        ):
            raise EvidenceError("USAGE_CACHE_EXCEEDS_INPUT")
        if evidence.provider is not None:
            _token(evidence.provider)
        if evidence.model is not None:
            _token(evidence.model)
        with self._write():
            previous = self.get_usage(evidence.run_id, evidence.attempt)
            if previous is not None:
                if previous == evidence:
                    return
                raise EvidenceError("USAGE_CONFLICT")
            try:
                self._db.execute(
                    "INSERT INTO usage VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        evidence.run_id,
                        evidence.attempt,
                        evidence.source.value,
                        *counters,
                        evidence.provider,
                        evidence.model,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise EvidenceError("ATTEMPT_NOT_FOUND") from exc

    def get_usage(self, run_id: str, attempt: int) -> UsageEvidence | None:
        row = self._db.execute(
            "SELECT * FROM usage WHERE run_id = ? AND attempt = ?", (_token(run_id), attempt)
        ).fetchone()
        if row is None:
            return None
        return UsageEvidence(
            run_id=str(row["run_id"]),
            attempt=int(row["attempt"]),
            source=UsageSource(str(row["source"])),
            input_tokens=row["input_tokens"],
            output_tokens=row["output_tokens"],
            cached_input_tokens=row["cached_input_tokens"],
            reasoning_tokens=row["reasoning_tokens"],
            cached_write_tokens=row["cached_write_tokens"],
            provider=row["provider"],
            model=row["model"],
        )

    def append_event(self, event: EvidenceEvent) -> None:
        _token(event.run_id)
        _token(event.event)
        _token(event.outcome)
        _date(event.recorded_at)
        if event.error_code is not None:
            _token(event.error_code)
        with self._write():
            try:
                self._db.execute(
                    "INSERT INTO event (run_id, attempt, event, outcome, recorded_at, "
                    "error_code) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        event.run_id,
                        event.attempt,
                        event.event,
                        event.outcome,
                        event.recorded_at,
                        event.error_code,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise EvidenceError("EVENT_PARENT_NOT_FOUND") from exc

    def list_events(self, run_id: str) -> tuple[EvidenceEvent, ...]:
        rows = self._db.execute(
            "SELECT * FROM event WHERE run_id = ? ORDER BY event_id", (_token(run_id),)
        ).fetchall()
        return tuple(
            EvidenceEvent(
                run_id=str(row["run_id"]),
                attempt=row["attempt"],
                event=str(row["event"]),
                outcome=str(row["outcome"]),
                recorded_at=str(row["recorded_at"]),
                error_code=row["error_code"],
            )
            for row in rows
        )

    def append_change(self, entry: ChangeJournalEntry) -> None:
        if entry.sequence <= 0 or len(entry.changed_paths) > 64:
            raise EvidenceError("CHANGE_INDEX_INVALID")
        if tuple(sorted(set(entry.changed_paths))) != entry.changed_paths:
            raise EvidenceError("CHANGE_PATHS_UNSORTED")
        for value in entry.changed_paths:
            _path(value)
        _sha(entry.base_commit)
        if entry.resulting_commit is not None:
            _sha(entry.resulting_commit)
        if entry.diff_artifact_id is not None:
            _token(entry.diff_artifact_id)
        _date(entry.recorded_at)
        with self._write():
            if entry.diff_artifact_id is not None:
                owner = self._db.execute(
                    "SELECT run_id FROM artifact WHERE artifact_id = ?",
                    (entry.diff_artifact_id,),
                ).fetchone()
                if owner is None or owner["run_id"] != entry.run_id:
                    raise EvidenceError("CHANGE_ARTIFACT_UNVERIFIED")
            try:
                self._db.execute(
                    "INSERT INTO change_journal VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        entry.run_id,
                        entry.sequence,
                        entry.base_commit,
                        json.dumps(entry.changed_paths),
                        entry.recorded_at,
                        entry.resulting_commit,
                        entry.diff_artifact_id,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise EvidenceError("CHANGE_INDEX_CONFLICT") from exc

    def list_changes(self, run_id: str) -> tuple[ChangeJournalEntry, ...]:
        rows = self._db.execute(
            "SELECT * FROM change_journal WHERE run_id = ? ORDER BY sequence",
            (_token(run_id),),
        ).fetchall()
        result: list[ChangeJournalEntry] = []
        for row in rows:
            raw: object = json.loads(str(row["changed_paths_json"]))
            if not isinstance(raw, list):
                raise EvidenceError("CHANGE_INDEX_CORRUPT")
            values = cast(list[object], raw)
            paths: list[str] = []
            for item in values:
                if not isinstance(item, str):
                    raise EvidenceError("CHANGE_INDEX_CORRUPT")
                paths.append(_path(item))
            result.append(
                ChangeJournalEntry(
                    run_id=str(row["run_id"]),
                    sequence=int(row["sequence"]),
                    base_commit=str(row["base_commit"]),
                    changed_paths=tuple(paths),
                    recorded_at=str(row["recorded_at"]),
                    resulting_commit=row["resulting_commit"],
                    diff_artifact_id=row["diff_artifact_id"],
                )
            )
        return tuple(result)

    def register_artifact(self, run_id: str, artifact: ArtifactRef) -> None:
        _token(run_id)
        _token(artifact.artifact_id)
        _token(artifact.kind)
        _sha(artifact.sha256)
        _date(artifact.created_at)
        _date(artifact.expires_at)
        if artifact.size_bytes < 0 or artifact.filename != artifact.artifact_id + ".bin":
            raise EvidenceError("ARTIFACT_REFERENCE_INVALID")
        with self._write():
            try:
                self._db.execute(
                    "INSERT INTO artifact VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        artifact.artifact_id,
                        run_id,
                        artifact.kind,
                        artifact.filename,
                        artifact.sha256,
                        artifact.size_bytes,
                        artifact.created_at,
                        artifact.expires_at,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise EvidenceError("ARTIFACT_REFERENCE_CONFLICT") from exc

    def get_artifact(self, artifact_id: str) -> ArtifactRef | None:
        row = self._db.execute(
            "SELECT * FROM artifact WHERE artifact_id = ?", (_token(artifact_id),)
        ).fetchone()
        if row is None:
            return None
        return ArtifactRef(
            artifact_id=str(row["artifact_id"]),
            kind=str(row["kind"]),
            filename=str(row["filename"]),
            sha256=str(row["sha256"]),
            size_bytes=int(row["size_bytes"]),
            created_at=str(row["created_at"]),
            expires_at=str(row["expires_at"]),
        )

    def start_batch_session(self, record: BatchSessionRecord) -> None:
        """Record a pinned session without selecting or accepting SDD tasks."""
        if (
            record.status != "RUNNING"
            or record.cursor != 0
            or record.finished_at is not None
            or record.last_confirmed_commit is not None
            or record.last_status_sha256 is not None
            or type(record.max_tasks) is not int
            or not 1 <= record.max_tasks <= 64
            or type(record.max_retries) is not int
            or not 0 <= record.max_retries <= 8
        ):
            raise EvidenceError("BATCH_SESSION_INVALID")
        for name in (
            record.session_id,
            record.project_id,
            record.workstream_id,
            record.feature_branch,
        ):
            _token(name)
        branch_parts = record.feature_branch.split("/")
        if (
            len(branch_parts) < 2
            or branch_parts[0] != "feature"
            or any(part in {"", ".", ".."} or part.startswith(".") for part in branch_parts[1:])
        ):
            raise EvidenceError("BATCH_SESSION_BRANCH_INVALID")
        if len(_sha(record.source_commit)) != 40 or len(_sha(record.config_sha256)) != 64:
            raise EvidenceError("BATCH_SESSION_IDENTITY_INVALID")
        _date(record.started_at)
        with self._write():
            current = self.get_batch_session(record.session_id)
            if current is not None:
                if current == record:
                    return
                raise EvidenceError("BATCH_SESSION_CONFLICT")
            self._db.execute(
                "INSERT INTO batch_session (session_id, project_id, workstream_id, "
                "source_commit, feature_branch, config_sha256, max_tasks, max_retries, "
                "started_at, cursor, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'RUNNING')",
                (
                    record.session_id,
                    record.project_id,
                    record.workstream_id,
                    record.source_commit,
                    record.feature_branch,
                    record.config_sha256,
                    record.max_tasks,
                    record.max_retries,
                    record.started_at,
                ),
            )

    def get_batch_session(self, session_id: str) -> BatchSessionRecord | None:
        row = self._db.execute(
            "SELECT * FROM batch_session WHERE session_id = ?", (_token(session_id),)
        ).fetchone()
        if row is None:
            return None
        return BatchSessionRecord(
            session_id=str(row["session_id"]),
            project_id=str(row["project_id"]),
            workstream_id=str(row["workstream_id"]),
            source_commit=str(row["source_commit"]),
            feature_branch=str(row["feature_branch"]),
            config_sha256=str(row["config_sha256"]),
            max_tasks=int(row["max_tasks"]),
            max_retries=int(row["max_retries"]),
            started_at=str(row["started_at"]),
            cursor=int(row["cursor"]),
            status=str(row["status"]),
            finished_at=row["finished_at"],
            last_confirmed_commit=row["last_confirmed_commit"],
            last_status_sha256=row["last_status_sha256"],
        )

    def get_batch_attempt(
        self, session_id: str, task_index: int, attempt: int
    ) -> BatchTaskAttempt | None:
        row = self._db.execute(
            "SELECT * FROM batch_task_attempt WHERE session_id = ? "
            "AND task_index = ? AND attempt = ?",
            (_token(session_id), task_index, attempt),
        ).fetchone()
        if row is None:
            return None
        return BatchTaskAttempt(
            session_id=str(row["session_id"]),
            task_index=int(row["task_index"]),
            attempt=int(row["attempt"]),
            run_id=str(row["run_id"]),
            task_id=str(row["task_id"]),
            plan_revision=str(row["plan_revision"]),
            source_commit=str(row["source_commit"]),
            context_sha256=str(row["context_sha256"]),
            profile_sha256=row["profile_sha256"],
            started_at=str(row["started_at"]),
            status=str(row["status"]),
            finished_at=row["finished_at"],
            error_code=row["error_code"],
            resulting_commit=row["resulting_commit"],
            status_sha256=row["status_sha256"],
        )

    def _batch_has_unknown_operations(self, session_id: str) -> bool:
        row = self._db.execute(
            "SELECT 1 FROM operation AS op "
            "JOIN batch_task_attempt AS ba ON op.run_id = ba.run_id "
            "AND op.attempt = ba.attempt "
            "WHERE ba.session_id = ? AND op.outcome IN ('UNKNOWN', 'INTERRUPTED') LIMIT 1",
            (session_id,),
        ).fetchone()
        return row is not None

    def begin_batch_attempt(self, record: BatchTaskAttempt) -> None:
        """Resume only the exact cursor; a retry cannot become a second task."""
        if (
            record.status != "RUNNING"
            or record.finished_at is not None
            or record.error_code is not None
            or record.resulting_commit is not None
            or record.status_sha256 is not None
            or type(record.task_index) is not int
            or type(record.attempt) is not int
            or record.task_index <= 0
            or record.attempt <= 0
        ):
            raise EvidenceError("BATCH_ATTEMPT_INVALID")
        _token(record.session_id)
        _token(record.run_id)
        _token(record.task_id)
        for value in (record.plan_revision, record.context_sha256):
            if len(_sha(value)) != 64:
                raise EvidenceError("BATCH_ATTEMPT_IDENTITY_INVALID")
        if len(_sha(record.source_commit)) != 40:
            raise EvidenceError("BATCH_ATTEMPT_IDENTITY_INVALID")
        if record.profile_sha256 is not None and len(_sha(record.profile_sha256)) != 64:
            raise EvidenceError("BATCH_ATTEMPT_IDENTITY_INVALID")
        _date(record.started_at)
        with self._write():
            existing = self.get_batch_attempt(record.session_id, record.task_index, record.attempt)
            if existing is not None:
                if existing == record:
                    return
                raise EvidenceError("BATCH_ATTEMPT_CONFLICT")
            session = self.get_batch_session(record.session_id)
            if session is None or session.status != "RUNNING":
                raise EvidenceError("BATCH_SESSION_NOT_ACTIVE")
            if record.task_index != session.cursor + 1 or record.task_index > session.max_tasks:
                raise EvidenceError("BATCH_CURSOR_INVALID")
            expected_source = session.last_confirmed_commit or session.source_commit
            if record.source_commit != expected_source:
                raise EvidenceError("BATCH_SOURCE_DRIFT")
            if record.attempt > session.max_retries + 1:
                raise EvidenceError("BATCH_RETRY_EXHAUSTED")
            if self._batch_has_unknown_operations(record.session_id):
                raise EvidenceError("BATCH_RECONCILIATION_REQUIRED")
            previous = (
                self.get_batch_attempt(record.session_id, record.task_index, record.attempt - 1)
                if record.attempt > 1
                else None
            )
            if record.attempt > 1 and (
                previous is None
                or previous.status not in {"FAILED", "CHECK_FAILED"}
                or previous.run_id != record.run_id
                or previous.task_id != record.task_id
                or previous.plan_revision != record.plan_revision
            ):
                raise EvidenceError("BATCH_RETRY_UNSAFE")
            if record.attempt == 1:
                preceding = self._db.execute(
                    "SELECT 1 FROM batch_task_attempt WHERE session_id = ? "
                    "AND task_index = ? LIMIT 1",
                    (record.session_id, record.task_index),
                ).fetchone()
                if preceding is not None:
                    raise EvidenceError("BATCH_ATTEMPT_CONFLICT")
            run = self.get_run(record.run_id)
            run_attempt = self.get_attempt(record.run_id, record.attempt)
            if (
                run is None
                or run_attempt is None
                or run.project_id != session.project_id
                or run.task_id != record.task_id
                or run.plan_revision != record.plan_revision
                or run.base_commit != record.source_commit
                or run_attempt.status != "RUNNING"
            ):
                raise EvidenceError("BATCH_RUN_IDENTITY_MISMATCH")
            self._db.execute(
                "INSERT INTO batch_task_attempt (session_id, task_index, attempt, "
                "run_id, task_id, plan_revision, source_commit, context_sha256, "
                "profile_sha256, started_at, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'RUNNING')",
                (
                    record.session_id,
                    record.task_index,
                    record.attempt,
                    record.run_id,
                    record.task_id,
                    record.plan_revision,
                    record.source_commit,
                    record.context_sha256,
                    record.profile_sha256,
                    record.started_at,
                ),
            )

    def finish_batch_attempt(
        self,
        session_id: str,
        task_index: int,
        attempt: int,
        status: str,
        finished_at: str,
        *,
        error_code: str | None = None,
        resulting_commit: str | None = None,
        status_sha256: str | None = None,
    ) -> None:
        if status not in {"COMMITTED", "CHECK_FAILED", "FAILED", "BLOCKED", "UNKNOWN"}:
            raise EvidenceError("BATCH_OUTCOME_INVALID")
        _date(finished_at)
        if error_code is not None:
            _token(error_code)
        if resulting_commit is not None and len(_sha(resulting_commit)) != 40:
            raise EvidenceError("BATCH_COMMIT_INVALID")
        if status_sha256 is not None and len(_sha(status_sha256)) != 64:
            raise EvidenceError("BATCH_STATUS_INVALID")
        if status != "COMMITTED" and (resulting_commit is not None or status_sha256 is not None):
            raise EvidenceError("BATCH_OUTCOME_INVALID")
        with self._write():
            current = self.get_batch_attempt(session_id, task_index, attempt)
            if current is None:
                raise EvidenceError("BATCH_ATTEMPT_NOT_FOUND")
            if (
                current.status,
                current.finished_at,
                current.error_code,
                current.resulting_commit,
                current.status_sha256,
            ) == (status, finished_at, error_code, resulting_commit, status_sha256):
                return
            if current.status != "RUNNING":
                raise EvidenceError("BATCH_ATTEMPT_ALREADY_FINISHED")
            session = self.get_batch_session(session_id)
            if session is None or session.status != "RUNNING" or session.cursor + 1 != task_index:
                raise EvidenceError("BATCH_CURSOR_INVALID")
            if status == "COMMITTED":
                if resulting_commit is None or status_sha256 is None or error_code is not None:
                    raise EvidenceError("BATCH_COMMIT_UNVERIFIED")
                if self._batch_has_unknown_operations(session_id):
                    raise EvidenceError("BATCH_RECONCILIATION_REQUIRED")
                run_attempt = self.get_attempt(current.run_id, current.attempt)
                if run_attempt is None or run_attempt.status != "COMPLETED":
                    raise EvidenceError("BATCH_COMMIT_UNVERIFIED")
                rows = self._db.execute(
                    "SELECT operation, outcome, status_sha256, expected_branch FROM operation "
                    "WHERE run_id = ? AND attempt = ? AND operation IN ('CHK', 'CMT')",
                    (current.run_id, current.attempt),
                ).fetchall()
                confirmed = {
                    str(row["operation"]): str(row["status_sha256"])
                    for row in rows
                    if row["outcome"] == "CONFIRMED"
                    and row["expected_branch"] == session.feature_branch
                }
                if not {"CHK", "CMT"} <= confirmed.keys() or confirmed["CMT"] != status_sha256:
                    raise EvidenceError("BATCH_COMMIT_UNVERIFIED")
            elif status == "CHECK_FAILED":
                checked = self._db.execute(
                    "SELECT 1 FROM operation WHERE run_id = ? AND attempt = ? "
                    "AND operation = 'CHK' AND outcome = 'FAILED' LIMIT 1",
                    (current.run_id, current.attempt),
                ).fetchone()
                if checked is None:
                    raise EvidenceError("BATCH_CHECK_FAILURE_UNVERIFIED")
            self._db.execute(
                "UPDATE batch_task_attempt SET status = ?, finished_at = ?, "
                "error_code = ?, resulting_commit = ?, status_sha256 = ? "
                "WHERE session_id = ? AND task_index = ? AND attempt = ?",
                (
                    status,
                    finished_at,
                    error_code,
                    resulting_commit,
                    status_sha256,
                    session_id,
                    task_index,
                    attempt,
                ),
            )
            if status == "COMMITTED":
                final = task_index == session.max_tasks
                self._db.execute(
                    "UPDATE batch_session SET cursor = ?, last_confirmed_commit = ?, "
                    "last_status_sha256 = ?, status = ?, finished_at = ? WHERE session_id = ?",
                    (
                        task_index,
                        resulting_commit,
                        status_sha256,
                        "LIMIT_REACHED" if final else "RUNNING",
                        finished_at if final else None,
                        session_id,
                    ),
                )

    def close_batch_session(self, session_id: str, status: str, finished_at: str) -> None:
        if status not in {"BLOCKED", "FAILED", "INTERRUPTED", "UNKNOWN"}:
            raise EvidenceError("BATCH_SESSION_FINAL_INVALID")
        _date(finished_at)
        with self._write():
            session = self.get_batch_session(session_id)
            if session is None:
                raise EvidenceError("BATCH_SESSION_NOT_FOUND")
            if session.status == status and session.finished_at == finished_at:
                return
            if session.status != "RUNNING":
                raise EvidenceError("BATCH_SESSION_ALREADY_FINISHED")
            if self._batch_has_unknown_operations(session_id) and status != "UNKNOWN":
                raise EvidenceError("BATCH_RECONCILIATION_REQUIRED")
            self._db.execute(
                "UPDATE batch_session SET status = ?, finished_at = ? WHERE session_id = ?",
                (status, finished_at, session_id),
            )

    def list_batch_attempts(self, session_id: str) -> tuple[BatchTaskAttempt, ...]:
        rows = self._db.execute(
            "SELECT task_index, attempt FROM batch_task_attempt WHERE session_id = ? "
            "ORDER BY task_index, attempt",
            (_token(session_id),),
        ).fetchall()
        result: list[BatchTaskAttempt] = []
        for row in rows:
            record = self.get_batch_attempt(session_id, int(row["task_index"]), int(row["attempt"]))
            if record is None:
                raise EvidenceError("BATCH_ATTEMPT_CORRUPT")
            result.append(record)
        return tuple(result)

    def attach_batch_diagnostic(self, record: BatchDiagnosticRecord) -> None:
        for token in (
            record.session_id,
            record.run_id,
            record.kind,
            record.error_code,
            record.artifact_id,
        ):
            _token(token)
        _date(record.recorded_at)
        with self._write():
            attempt = self.get_batch_attempt(record.session_id, record.task_index, record.attempt)
            if attempt is None or attempt.run_id != record.run_id:
                raise EvidenceError("BATCH_DIAGNOSTIC_OWNER_INVALID")
            owner = self._db.execute(
                "SELECT run_id FROM artifact WHERE artifact_id = ?", (record.artifact_id,)
            ).fetchone()
            if owner is None or owner["run_id"] != record.run_id:
                raise EvidenceError("BATCH_DIAGNOSTIC_ARTIFACT_INVALID")
            existing = self._db.execute(
                "SELECT * FROM batch_diagnostic WHERE session_id = ? AND task_index = ? "
                "AND attempt = ? AND kind = ?",
                (record.session_id, record.task_index, record.attempt, record.kind),
            ).fetchone()
            if existing is not None:
                if (
                    existing["artifact_id"] == record.artifact_id
                    and existing["error_code"] == record.error_code
                ):
                    return
                raise EvidenceError("BATCH_DIAGNOSTIC_CONFLICT")
            self._db.execute(
                "INSERT INTO batch_diagnostic VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    record.session_id,
                    record.task_index,
                    record.attempt,
                    record.run_id,
                    record.kind,
                    record.error_code,
                    record.artifact_id,
                    record.recorded_at,
                ),
            )

    def list_batch_diagnostics(self, session_id: str) -> tuple[BatchDiagnosticRecord, ...]:
        rows = self._db.execute(
            "SELECT * FROM batch_diagnostic WHERE session_id = ? "
            "ORDER BY task_index, attempt, kind",
            (_token(session_id),),
        ).fetchall()
        return tuple(
            BatchDiagnosticRecord(
                session_id=str(row["session_id"]),
                task_index=int(row["task_index"]),
                attempt=int(row["attempt"]),
                run_id=str(row["run_id"]),
                kind=str(row["kind"]),
                error_code=str(row["error_code"]),
                artifact_id=str(row["artifact_id"]),
                recorded_at=str(row["recorded_at"]),
            )
            for row in rows
        )
