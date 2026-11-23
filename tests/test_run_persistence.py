"""Deferred regression scenarios for durable local task and operation evidence."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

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
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

BASE = "a" * 40
PLAN = "b" * 64
STATUS = "c" * 64
WHEN = "2026-11-22T11:00:00+00:00"
LATER = "2026-11-22T11:01:00+00:00"


def _run() -> RunRecord:
    return RunRecord(
        run_id="run-1",
        project_id="sample",
        task_id="DOC-T01",
        plan_revision=PLAN,
        base_commit=BASE,
        branch="feature/document",
        started_at=WHEN,
    )


def _attempt() -> AttemptRecord:
    return AttemptRecord(run_id="run-1", sequence=1, started_at=WHEN)


def _intent() -> OperationIntent:
    return OperationIntent(
        run_id="run-1",
        attempt=1,
        sequence=1,
        operation="APL",
        patch_name="sample-PATCH.zip",
        expected_branch="feature/document",
        started_at=WHEN,
    )


class RunPersistenceTests(TestCase):
    def test_transactional_run_survives_reopen(self) -> None:
        with TemporaryDirectory() as folder:
            database = Path(folder) / "evidence.sqlite3"
            first = SqliteRunStore(database)
            first.start_run(_run())
            first.begin_attempt(_attempt())
            first.finish_attempt("run-1", 1, "COMPLETED", LATER)
            first.finish_run("run-1", "REVIEW_REQUIRED", LATER)
            first.close()
            second = SqliteRunStore(database)
            run = second.get_run("run-1")
            attempt = second.get_attempt("run-1", 1)
            assert run is not None and attempt is not None
            self.assertEqual("REVIEW_REQUIRED", run.status)
            self.assertEqual("COMPLETED", attempt.status)
            second.close()

    def test_crash_between_intent_and_result_is_unknown(self) -> None:
        with TemporaryDirectory() as folder:
            database = Path(folder) / "evidence.sqlite3"
            first = SqliteRunStore(database)
            first.start_run(_run())
            first.begin_attempt(_attempt())
            first.record_intent(_intent())
            first.close()
            second = SqliteRunStore(database)
            unfinished = second.get_operation("run-1", 1, 1)
            self.assertIsNotNone(unfinished)
            assert unfinished is not None
            self.assertEqual(OperationOutcome.UNKNOWN, unfinished.outcome)
            with self.assertRaises(EvidenceError):
                second.observe_operation(
                    OperationRecord(_intent(), OperationOutcome.CONFIRMED, exit_code=0)
                )
            second.observe_operation(
                OperationRecord(
                    _intent(),
                    OperationOutcome.CONFIRMED,
                    exit_code=0,
                    status_sha256=STATUS,
                )
            )
            observed = second.get_operation("run-1", 1, 1)
            assert observed is not None
            self.assertEqual(OperationOutcome.CONFIRMED, observed.outcome)
            second.close()

    def test_unresolved_apatch_cannot_complete_attempt(self) -> None:
        with TemporaryDirectory() as folder:
            store = SqliteRunStore(Path(folder) / "evidence.sqlite3")
            store.start_run(_run())
            store.begin_attempt(_attempt())
            store.record_intent(_intent())
            with self.assertRaises(EvidenceError) as invalid:
                store.finish_attempt("run-1", 1, "COMPLETED", LATER)
            self.assertEqual("OPERATION_UNRESOLVED", invalid.exception.code)
            store.close()

    def test_failed_or_blocked_operations_cannot_complete_attempt(self) -> None:
        for outcome in (OperationOutcome.FAILED, OperationOutcome.BLOCKED):
            with self.subTest(outcome=outcome), TemporaryDirectory() as folder:
                store = SqliteRunStore(Path(folder) / "evidence.sqlite3")
                store.start_run(_run())
                store.begin_attempt(_attempt())
                store.record_intent(_intent())
                store.observe_operation(
                    OperationRecord(
                        _intent(),
                        outcome,
                        exit_code=1 if outcome == OperationOutcome.FAILED else None,
                        error_code="APATCH_REFUSED",
                    )
                )
                with self.assertRaises(EvidenceError) as rejected:
                    store.finish_attempt("run-1", 1, "COMPLETED", LATER)
                self.assertEqual("OPERATION_NOT_CONFIRMED", rejected.exception.code)
                attempt = store.get_attempt("run-1", 1)
                self.assertIsNotNone(attempt)
                assert attempt is not None
                self.assertEqual("RUNNING", attempt.status)
                store.finish_attempt("run-1", 1, "FAILED", LATER, "APATCH_REFUSED")
                store.finish_run("run-1", "FAILED", LATER)
                store.close()

    def test_review_required_rejects_unresolved_or_unfinished_attempts(self) -> None:
        with TemporaryDirectory() as folder:
            database = Path(folder) / "evidence.sqlite3"
            store = SqliteRunStore(database)
            store.start_run(_run())
            with self.assertRaises(EvidenceError) as missing:
                store.finish_run("run-1", "REVIEW_REQUIRED", LATER)
            self.assertEqual("RUN_REVIEW_UNVERIFIED", missing.exception.code)
            store.begin_attempt(_attempt())
            with self.assertRaises(EvidenceError) as active:
                store.finish_run("run-1", "REVIEW_REQUIRED", LATER)
            self.assertEqual("RUN_REVIEW_UNVERIFIED", active.exception.code)
            store.record_intent(_intent())
            store.finish_attempt("run-1", 1, "UNKNOWN", LATER, "APATCH_UNKNOWN")
            store.begin_attempt(AttemptRecord(run_id="run-1", sequence=2, started_at=LATER))
            store.finish_attempt("run-1", 2, "COMPLETED", LATER)
            with self.assertRaises(EvidenceError) as unresolved:
                store.finish_run("run-1", "REVIEW_REQUIRED", LATER)
            self.assertEqual("RUN_REVIEW_UNVERIFIED", unresolved.exception.code)
            store.close()
            reopened = SqliteRunStore(database)
            record = reopened.get_run("run-1")
            self.assertIsNotNone(record)
            assert record is not None
            self.assertEqual("RUNNING", record.status)
            operation = reopened.get_operation("run-1", 1, 1)
            self.assertIsNotNone(operation)
            assert operation is not None
            self.assertEqual(OperationOutcome.UNKNOWN, operation.outcome)
            reopened.close()

    def test_duplicate_apl_name_across_attempts_is_denied(self) -> None:
        with TemporaryDirectory() as folder:
            store = SqliteRunStore(Path(folder) / "evidence.sqlite3")
            store.start_run(_run())
            store.begin_attempt(_attempt())
            store.record_intent(_intent())
            store.begin_attempt(AttemptRecord(run_id="run-1", sequence=2, started_at=LATER))
            with self.assertRaises(EvidenceError) as duplicate:
                store.record_intent(
                    OperationIntent(
                        run_id="run-1",
                        attempt=2,
                        sequence=1,
                        operation="APL",
                        patch_name="sample-PATCH.zip",
                        expected_branch="feature/document",
                        started_at=LATER,
                    )
                )
            self.assertEqual("OPERATION_ALREADY_REGISTERED", duplicate.exception.code)
            store.close()

    def test_duplicate_attempt_commit_is_idempotent(self) -> None:
        with TemporaryDirectory() as folder:
            store = SqliteRunStore(Path(folder) / "evidence.sqlite3")
            store.start_run(_run())
            store.begin_attempt(_attempt())
            store.begin_attempt(_attempt())
            store.record_intent(_intent())
            store.record_intent(_intent())
            store.finish_attempt("run-1", 1, "FAILED", LATER, "MODEL_FAILURE")
            store.finish_attempt("run-1", 1, "FAILED", LATER, "MODEL_FAILURE")
            with self.assertRaises(EvidenceError):
                store.finish_attempt("run-1", 1, "COMPLETED", LATER)
            with self.assertRaises(EvidenceError):
                store.record_intent(
                    OperationIntent(
                        run_id="run-1",
                        attempt=1,
                        sequence=1,
                        operation="CHK",
                        patch_name="sample-PATCH.zip",
                        expected_branch="feature/document",
                        started_at=WHEN,
                    )
                )
            store.close()

    def test_missing_usage_remains_null(self) -> None:
        with TemporaryDirectory() as folder:
            store = SqliteRunStore(Path(folder) / "evidence.sqlite3")
            store.start_run(_run())
            store.begin_attempt(_attempt())
            self.assertIsNone(store.get_usage("run-1", 1))
            missing = UsageEvidence(run_id="run-1", attempt=1)
            store.record_usage(missing)
            self.assertEqual(missing, store.get_usage("run-1", 1))
            with self.assertRaises(EvidenceError):
                store.record_usage(
                    UsageEvidence(
                        run_id="run-1",
                        attempt=1,
                        source=UsageSource.MEASURED,
                        input_tokens=0,
                    )
                )
            store.close()

    def test_events_changes_and_artifact_ids_survive_restart(self) -> None:
        with TemporaryDirectory() as folder:
            database = Path(folder) / "evidence.sqlite3"
            store = SqliteRunStore(database)
            store.start_run(_run())
            store.append_event(
                EvidenceEvent(
                    run_id="run-1",
                    attempt=None,
                    event="context_ready",
                    outcome="ok",
                    recorded_at=WHEN,
                )
            )
            store.append_change(
                ChangeJournalEntry(
                    run_id="run-1",
                    sequence=1,
                    base_commit=BASE,
                    changed_paths=("src/mo_document/api.py",),
                    recorded_at=WHEN,
                )
            )
            artifact = ArtifactRef(
                artifact_id="d" * 32,
                kind="check_log",
                filename="d" * 32 + ".bin",
                sha256=STATUS,
                size_bytes=3,
                created_at=WHEN,
                expires_at=LATER,
            )
            store.register_artifact("run-1", artifact)
            store.close()
            reopened = SqliteRunStore(database)
            self.assertEqual("context_ready", reopened.list_events("run-1")[0].event)
            self.assertEqual(
                ("src/mo_document/api.py",), reopened.list_changes("run-1")[0].changed_paths
            )
            self.assertEqual(artifact, reopened.get_artifact(artifact.artifact_id))
            with self.assertRaises(EvidenceError):
                reopened.append_event(
                    EvidenceEvent(
                        run_id="run-1",
                        attempt=None,
                        event="password=secret",
                        outcome="ok",
                        recorded_at=WHEN,
                    )
                )
            reopened.close()
