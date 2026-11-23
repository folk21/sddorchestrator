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
from sddorchestrator.mo_storage.schema import SCHEMA, SCHEMA_VERSION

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


def _private_database(location: Path) -> Path:
    """Use an explicitly selected private runtime directory, never a symlink."""
    if not location.is_absolute() or location.name in {"", ".", ".."}:
        raise EvidenceError("DATABASE_PATH_INVALID")
    parent = location.parent
    if parent.is_symlink():
        raise EvidenceError("DATABASE_PATH_UNSAFE")
    if not parent.exists():
        parent.mkdir(parents=True, mode=0o700)
    info = parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077:
        raise EvidenceError("DATABASE_DIRECTORY_NOT_PRIVATE")
    try:
        existing = location.lstat()
    except FileNotFoundError:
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

    def __init__(self, database: Path) -> None:
        self._database = _private_database(database)
        self._db = sqlite3.connect(self._database, timeout=5.0, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        try:
            self._initialize_schema()
        except BaseException:
            self._db.close()
            raise

    def _initialize_schema(self) -> None:
        result = self._db.execute("PRAGMA user_version").fetchone()
        version = int(result[0]) if result is not None else -1
        if version == SCHEMA_VERSION:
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
                "BEGIN IMMEDIATE;\n" + SCHEMA + f"PRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;"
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
