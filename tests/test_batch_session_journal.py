"""Offline, source-pinned batch journal and runtime boundary regressions."""

import json
import os
import sqlite3
import stat
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_artifacts.local_store import LocalArtifactStore
from sddorchestrator.mo_storage.api import (
    AttemptRecord,
    BatchDiagnosticRecord,
    BatchDiagnosticSummary,
    BatchSessionRecord,
    BatchTaskAttempt,
    EvidenceError,
    OperationIntent,
    OperationOutcome,
    OperationRecord,
    RunRecord,
)
from sddorchestrator.mo_storage.batch import (
    BatchDiagnosticWriter,
    batch_runtime_paths,
    write_batch_terminal_report,
)
from sddorchestrator.mo_storage.schema import SCHEMA
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

SHA = "a" * 40
NEXT_SHA = "e" * 40
PLAN = "b" * 64
CONTEXT = "c" * 64
STATUS = "d" * 64
WHEN = "2026-11-27T08:00:00+00:00"
LATER = "2026-11-27T08:01:00+00:00"


class BatchSessionJournalTests(TestCase):
    def setUp(self) -> None:
        self.scratch = TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name) / "repository"
        self.root.mkdir()
        (self.root / ".gitignore").write_text(".sddo/\n", encoding="utf-8")
        self.paths = batch_runtime_paths(self.root)
        self.store = SqliteRunStore(self.paths.database)
        self.addCleanup(lambda: self.store.close())

    def session(self, **changes: object) -> BatchSessionRecord:
        base = BatchSessionRecord(
            session_id="session-01",
            project_id="sample",
            workstream_id="batch-work",
            source_commit=SHA,
            feature_branch="feature/batch-work",
            config_sha256=PLAN,
            max_tasks=3,
            max_retries=2,
            started_at=WHEN,
        )
        return replace(base, **changes)

    def add_run(self, *, task: str = "TASK-01", source: str = SHA, run_id: str = "run-01") -> None:
        self.store.start_run(
            RunRecord(
                run_id=run_id,
                project_id="sample",
                task_id=task,
                plan_revision=PLAN,
                base_commit=source,
                branch="feature/batch-work",
                started_at=WHEN,
            )
        )

    def attempt(
        self,
        *,
        index: int = 1,
        number: int = 1,
        task: str = "TASK-01",
        run_id: str = "run-01",
        source: str = SHA,
    ) -> BatchTaskAttempt:
        self.store.begin_attempt(AttemptRecord(run_id=run_id, sequence=number, started_at=WHEN))
        return BatchTaskAttempt(
            session_id="session-01",
            task_index=index,
            attempt=number,
            run_id=run_id,
            task_id=task,
            plan_revision=PLAN,
            source_commit=source,
            context_sha256=CONTEXT,
            profile_sha256=None,
            started_at=WHEN,
        )

    def operation(
        self,
        operation: str,
        *,
        number: int = 1,
        sequence: int = 1,
        outcome: OperationOutcome = OperationOutcome.CONFIRMED,
        run_id: str = "run-01",
    ) -> None:
        intent = OperationIntent(
            run_id=run_id,
            attempt=number,
            sequence=sequence,
            operation=operation,
            patch_name=f"sample-{number}.zip",
            expected_branch="feature/batch-work",
            started_at=WHEN,
        )
        self.store.record_intent(intent)
        if outcome != OperationOutcome.UNKNOWN:
            self.store.observe_operation(
                OperationRecord(
                    intent=intent,
                    outcome=outcome,
                    exit_code=0 if outcome == OperationOutcome.CONFIRMED else 1,
                    status_sha256=STATUS,
                )
            )

    def committed(self, *, index: int = 1, number: int = 1, run_id: str = "run-01") -> None:
        self.operation("CHK", number=number, sequence=1, run_id=run_id)
        self.operation("CMT", number=number, sequence=2, run_id=run_id)
        self.store.finish_attempt(run_id, number, "COMPLETED", LATER)
        self.store.finish_batch_attempt(
            "session-01",
            index,
            number,
            "COMMITTED",
            LATER,
            resulting_commit=NEXT_SHA,
            status_sha256=STATUS,
        )

    def test_cursor_survives_restart_without_replaying_task(self) -> None:
        self.store.start_batch_session(self.session())
        self.add_run()
        record = self.attempt()
        self.store.begin_batch_attempt(record)
        self.store.close()
        self.store = SqliteRunStore(self.paths.database)
        session = self.store.get_batch_session("session-01")
        assert session is not None
        self.assertEqual(0, session.cursor)
        self.assertEqual(record, self.store.get_batch_attempt("session-01", 1, 1))
        self.store.begin_batch_attempt(record)
        with self.assertRaises(EvidenceError):
            self.store.begin_batch_attempt(replace(record, context_sha256=STATUS))

    def test_committed_cursor_requires_confirmed_chk_and_cmt(self) -> None:
        self.store.start_batch_session(self.session())
        self.add_run()
        self.store.begin_batch_attempt(self.attempt())
        with self.assertRaises(EvidenceError) as denied:
            self.store.finish_batch_attempt(
                "session-01",
                1,
                1,
                "COMMITTED",
                LATER,
                resulting_commit=NEXT_SHA,
                status_sha256=STATUS,
            )
        self.assertEqual("BATCH_COMMIT_UNVERIFIED", denied.exception.code)
        self.committed()
        session = self.store.get_batch_session("session-01")
        assert session is not None
        self.assertEqual(
            (1, NEXT_SHA, "RUNNING"),
            (session.cursor, session.last_confirmed_commit, session.status),
        )
        self.store.finish_batch_attempt(
            "session-01",
            1,
            1,
            "COMMITTED",
            LATER,
            resulting_commit=NEXT_SHA,
            status_sha256=STATUS,
        )
        with self.assertRaises(EvidenceError):
            self.store.begin_batch_attempt(self.attempt(index=1, number=2))

    def test_next_task_requires_previous_commit_and_source_identity(self) -> None:
        self.store.start_batch_session(self.session())
        self.add_run()
        self.store.begin_batch_attempt(self.attempt())
        with self.assertRaises(EvidenceError):
            self.store.begin_batch_attempt(self.attempt(index=2, number=2))
        self.committed()
        self.add_run(task="TASK-02", source=NEXT_SHA, run_id="run-02")
        record = self.attempt(index=2, task="TASK-02", source=NEXT_SHA, run_id="run-02")
        self.store.begin_batch_attempt(record)
        self.assertEqual(record, self.store.get_batch_attempt("session-01", 2, 1))

    def test_pending_intent_never_advances_or_retries_after_restart(self) -> None:
        self.store.start_batch_session(self.session())
        self.add_run()
        self.store.begin_batch_attempt(self.attempt())
        self.operation("APL", outcome=OperationOutcome.UNKNOWN)
        self.store.close()
        self.store = SqliteRunStore(self.paths.database)
        with self.assertRaises(EvidenceError) as denied:
            self.store.finish_batch_attempt(
                "session-01",
                1,
                1,
                "COMMITTED",
                LATER,
                resulting_commit=NEXT_SHA,
                status_sha256=STATUS,
            )
        self.assertEqual("BATCH_RECONCILIATION_REQUIRED", denied.exception.code)
        self.store.finish_batch_attempt("session-01", 1, 1, "UNKNOWN", LATER)
        self.store.begin_attempt(AttemptRecord("run-01", 2, WHEN))
        with self.assertRaises(EvidenceError):
            self.store.begin_batch_attempt(replace(self.attempt(), attempt=2))

    def test_retry_limit_and_task_identity(self) -> None:
        self.store.start_batch_session(self.session(max_retries=1))
        self.add_run()
        first = self.attempt()
        self.store.begin_batch_attempt(first)
        self.store.finish_attempt("run-01", 1, "FAILED", LATER, "MODEL_FAILED")
        self.store.finish_batch_attempt(
            "session-01", 1, 1, "FAILED", LATER, error_code="MODEL_FAILED"
        )
        second = self.attempt(number=2)
        self.store.begin_batch_attempt(second)
        self.store.finish_attempt("run-01", 2, "FAILED", LATER, "MODEL_FAILED")
        self.store.finish_batch_attempt(
            "session-01", 1, 2, "FAILED", LATER, error_code="MODEL_FAILED"
        )
        self.store.begin_attempt(AttemptRecord("run-01", 3, WHEN))
        with self.assertRaises(EvidenceError) as exhausted:
            self.store.begin_batch_attempt(replace(second, attempt=3))
        self.assertEqual("BATCH_RETRY_EXHAUSTED", exhausted.exception.code)
        session = self.store.get_batch_session("session-01")
        assert session is not None
        self.assertEqual(0, session.cursor)

    def test_check_failure_cannot_be_forged(self) -> None:
        self.store.start_batch_session(self.session())
        self.add_run()
        self.store.begin_batch_attempt(self.attempt())
        with self.assertRaises(EvidenceError) as denied:
            self.store.finish_batch_attempt("session-01", 1, 1, "CHECK_FAILED", LATER)
        self.assertEqual("BATCH_CHECK_FAILURE_UNVERIFIED", denied.exception.code)
        self.operation("CHK", outcome=OperationOutcome.FAILED)
        self.store.finish_batch_attempt("session-01", 1, 1, "CHECK_FAILED", LATER)
        latest = self.store.get_batch_attempt("session-01", 1, 1)
        assert latest is not None
        self.assertEqual("CHECK_FAILED", latest.status)

    def test_private_diagnostics_are_bounded_and_hashed(self) -> None:
        self.store.start_batch_session(self.session())
        self.add_run()
        self.store.begin_batch_attempt(self.attempt())
        artifacts = LocalArtifactStore(self.paths.artifacts)
        writer = BatchDiagnosticWriter(self.store, artifacts)
        summary = BatchDiagnosticSummary(
            kind="check",
            error_code="CHECK_FAILED",
            operation="CHK",
            outcome="CHECK_FAILED",
            recorded_at=LATER,
            stdout_sha256=STATUS,
        )
        ref = writer.save("session-01", 1, 1, summary)
        self.assertEqual(0o700, stat.S_IMODE(self.paths.directory.stat().st_mode))
        self.assertEqual(0o600, stat.S_IMODE((self.paths.artifacts / ref.filename).stat().st_mode))
        saved = json.loads(artifacts.get(ref))
        self.assertEqual("CHECK_FAILED", saved["error_code"])
        self.assertEqual(STATUS, saved["stdout_sha256"])
        self.assertNotIn("password", saved)
        self.assertEqual(
            ref.artifact_id, self.store.list_batch_diagnostics("session-01")[0].artifact_id
        )
        with self.assertRaises(EvidenceError):
            writer.save("session-01", 1, 1, replace(summary, error_code="secret=123"))
        with self.assertRaises(EvidenceError):
            writer.save("session-01", 1, 1, summary)

    def test_runtime_refuses_symlink_public_directory_and_parallel_legacy(self) -> None:
        other = self.root / "elsewhere"
        other.mkdir()
        new_root = self.root / ".sddo"
        new_root.rename(self.root / ".sddo-saved")
        new_root.symlink_to(other, target_is_directory=True)
        with self.assertRaises(EvidenceError):
            batch_runtime_paths(self.root)
        new_root.unlink()
        new_root.mkdir(mode=0o755)
        os.chmod(new_root, 0o755)
        with self.assertRaises(EvidenceError):
            batch_runtime_paths(self.root)
        os.chmod(new_root, 0o700)
        (self.root / ".sddorchestrator-runtime").mkdir()
        with self.assertRaises(EvidenceError) as legacy:
            batch_runtime_paths(self.root)
        self.assertEqual("BATCH_RUNTIME_MIGRATION_REQUIRED", legacy.exception.code)

    def test_session_limit_is_operational_not_sdd_acceptance(self) -> None:
        self.store.start_batch_session(self.session(max_tasks=1))
        self.add_run()
        self.store.begin_batch_attempt(self.attempt())
        self.committed()
        session = self.store.get_batch_session("session-01")
        assert session is not None
        self.assertEqual("LIMIT_REACHED", session.status)
        self.assertEqual(1, session.cursor)
        self.assertFalse((self.root / "docs/specs/STATE.json").exists())
        with self.assertRaises(EvidenceError):
            self.store.close_batch_session("session-01", "BLOCKED", LATER)

    def test_runtime_refuses_unignored_state_directory(self) -> None:
        (self.root / ".gitignore").write_text(".apatch/\n", encoding="utf-8")
        with self.assertRaises(EvidenceError) as denied:
            batch_runtime_paths(self.root)
        self.assertEqual("BATCH_RUNTIME_IGNORE_UNVERIFIED", denied.exception.code)

    def test_attempt_identity_and_wrong_run_are_rejected(self) -> None:
        self.store.start_batch_session(self.session())
        self.add_run()
        record = self.attempt()
        with self.assertRaises(EvidenceError):
            self.store.begin_batch_attempt(replace(record, source_commit=NEXT_SHA))
        with self.assertRaises(EvidenceError):
            self.store.begin_batch_attempt(replace(record, task_id="TASK-99"))
        self.store.begin_batch_attempt(record)
        self.assertIsNone(self.store.get_batch_attempt("session-01", 1, 2))

    def test_diagnostics_cannot_link_another_runs_artifact(self) -> None:
        self.store.start_batch_session(self.session())
        self.add_run()
        self.store.begin_batch_attempt(self.attempt())
        self.add_run(task="TASK-02", run_id="other-run")
        artifacts = LocalArtifactStore(self.paths.artifacts)
        reference = artifacts.put("batch_diagnostic", b"private")
        self.store.register_artifact("other-run", reference)
        with self.assertRaises(EvidenceError) as denied:
            self.store.attach_batch_diagnostic(
                BatchDiagnosticRecord(
                    session_id="session-01",
                    task_index=1,
                    attempt=1,
                    run_id="run-01",
                    kind="check",
                    error_code="CHECK_FAILED",
                    artifact_id=reference.artifact_id,
                    recorded_at=LATER,
                )
            )
        self.assertEqual("BATCH_DIAGNOSTIC_ARTIFACT_INVALID", denied.exception.code)

    def test_terminal_report_is_private_deterministic_and_not_acceptance(self) -> None:
        self.store.start_batch_session(self.session())
        with self.assertRaises(EvidenceError):
            write_batch_terminal_report(self.root, self.store, "session-01")
        self.store.close_batch_session("session-01", "BLOCKED", LATER)
        path = write_batch_terminal_report(self.root, self.store, "session-01")
        self.assertEqual(path, write_batch_terminal_report(self.root, self.store, "session-01"))
        self.assertEqual(0o600, stat.S_IMODE(path.stat().st_mode))
        report = json.loads(path.read_text(encoding="ascii"))
        self.assertEqual("BLOCKED", report["status"])
        self.assertEqual("NOT_RUN", report["latest_attempt_status"])
        self.assertEqual("NOT_TRACKED", report["developer_acceptance"])
        self.assertFalse((self.root / "docs/specs/STATE.json").exists())
        path.write_text("tampered", encoding="ascii")
        with self.assertRaises(EvidenceError) as conflict:
            write_batch_terminal_report(self.root, self.store, "session-01")
        self.assertEqual("BATCH_REPORT_CONFLICT", conflict.exception.code)

    def test_schema_migrates_existing_v1_without_erasing_runs(self) -> None:
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "legacy.db"
            db = sqlite3.connect(path)
            db.executescript(SCHEMA + "PRAGMA user_version=1;")
            db.execute(
                "INSERT INTO run (run_id, project_id, task_id, plan_revision, "
                "base_commit, branch, started_at, status) "
                "VALUES ('old', 'sample', 'TASK-00', ?, ?, 'feature/old', ?, 'RUNNING')",
                (PLAN, SHA, WHEN),
            )
            db.commit()
            db.close()
            os.chmod(path, 0o600)
            upgraded = SqliteRunStore(path)
            version_db = sqlite3.connect(path)
            version = version_db.execute("PRAGMA user_version").fetchone()
            assert version is not None
            self.assertEqual(2, version[0])
            version_db.close()
            self.assertIsNotNone(upgraded.get_run("old"))
            upgraded.start_batch_session(self.session())
            upgraded.close()
