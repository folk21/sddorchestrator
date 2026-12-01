"""Offline batch CLI fixtures; never launch a model or installed apatch."""

import json
import sqlite3
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast
from unittest import TestCase
from unittest.mock import Mock, patch

from sddorchestrator.bootstrap import BatchCliService, compose_batch_cli_service
from sddorchestrator.mo_cli.api import BatchCliOptions, BatchCliReport
from sddorchestrator.mo_cli.batch import parse_batch_options
from sddorchestrator.mo_cli.runner import CliRunner
from sddorchestrator.mo_logging.api import LogEvent
from sddorchestrator.mo_models.api import BatchCodexProfilePolicy
from sddorchestrator.mo_orchestration.api import (
    BatchLocalWorkflowProtocol,
    BatchSessionRequest,
    BatchWorkerProtocol,
)
from sddorchestrator.mo_project.inspector import ProjectInspector
from sddorchestrator.mo_sdd.api import (
    BatchAuthorizationSourceProtocol,
    BatchProgressSourceProtocol,
    BatchTaskAuthorization,
    GitSnapshot,
)
from sddorchestrator.mo_storage.api import (
    AttemptRecord,
    BatchSessionRecord,
    BatchTaskAttempt,
    EvidenceError,
    OperationIntent,
    OperationOutcome,
    OperationRecord,
    RunRecord,
)
from sddorchestrator.mo_storage.batch import batch_runtime_paths, write_batch_terminal_report
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

ARGS = (
    "action=impl-tasks",
    "iterations=4",
    "retryOnFail=2",
    "executor=codex",
    "workModel=luna",
    "retryModel=sol",
)
WHEN = "2026-11-28T08:00:00+00:00"
LATER = "2026-11-28T08:01:00+00:00"
SHA = "a" * 40
DIGEST = "b" * 64
BRANCH = "feature/batch-fixture"


class Events:
    def emit(self, event: LogEvent) -> None:
        pass


class FixtureGit:
    def inspect(self, repository: Path) -> GitSnapshot:
        return GitSnapshot(SHA, BRANCH, True)


class NeverBatch:
    def execute(self, repository: Path, options: BatchCliOptions) -> BatchCliReport:
        raise AssertionError("Batch service must not be called")


class BatchCliTests(TestCase):
    def test_impl_tasks_key_value_cli_is_bounded(self) -> None:
        parsed = parse_batch_options(ARGS)
        self.assertEqual(
            (4, 2, "codex", "luna", "sol"),
            (
                parsed.iterations,
                parsed.retry_on_fail,
                parsed.executor,
                parsed.work_model,
                parsed.retry_model,
            ),
        )
        self.assertEqual(0, parse_batch_options((*ARGS, "maxContextRounds=0")).max_context_rounds)
        for bad in (
            "iterations=5",
            "unknown=1",
            "mode=other",
            "maxContextRounds=3",
            "maxArchiveBytes=2097153",
            "maxSessionSeconds=0",
            "sessionId=../other",
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_batch_options((*ARGS, bad))
        for original, replacement in (
            ("iterations=4", "iterations=0"),
            ("iterations=4", "iterations=33"),
            ("retryOnFail=2", "retryOnFail=-1"),
            ("retryOnFail=2", "retryOnFail=9"),
            ("executor=codex", "executor=other"),
            ("workModel=luna", "workModel=unknown"),
        ):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                parse_batch_options(tuple(replacement if arg == original else arg for arg in ARGS))
        with self.assertRaises(ValueError):
            parse_batch_options(("action=impl-tasks", "mode=status"))
        with self.assertRaises(ValueError):
            parse_batch_options((*ARGS, "mode=status", "sessionId=session"))

    def test_cli_refuses_unapproved_codex_without_side_effects(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            out = StringIO()
            with (
                patch("sddorchestrator.mo_cli.batch.Path.cwd", return_value=root),
                patch("subprocess.run", side_effect=AssertionError("Unexpected process")),
                redirect_stdout(out),
            ):
                result = CliRunner(
                    ProjectInspector(), Events(), batch_service=BatchCliService()
                ).run(ARGS)
            self.assertEqual(2, result)
            self.assertEqual(
                "BATCH_LIVE_EXECUTION_UNAVAILABLE", json.loads(out.getvalue())["error_code"]
            )
            self.assertEqual([], list(root.iterdir()))

    def test_preview_and_missing_status_do_not_create_runtime(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            (root / ".gitignore").write_text(".sddo/\n", encoding="utf-8")
            service = BatchCliService(git=FixtureGit())
            preview = service.execute(root, parse_batch_options((*ARGS, "mode=preview")))
            self.assertEqual("BATCH_PREVIEW_ONLY", preview.error_code)
            status = service.execute(root, BatchCliOptions(mode="status", session_id="missing"))
            self.assertEqual("BATCH_RUNTIME_NOT_FOUND", status.error_code)
            self.assertFalse((root / ".sddo").exists())

    def _seed(self, root: Path, *, pending: bool) -> Path:
        (root / ".gitignore").write_text(".sddo/\n", encoding="utf-8")
        paths = batch_runtime_paths(root)
        store = SqliteRunStore(paths.database)
        try:
            store.start_batch_session(
                BatchSessionRecord(
                    session_id="session-01",
                    project_id=root.name,
                    workstream_id="batch-work",
                    source_commit=SHA,
                    feature_branch=BRANCH,
                    config_sha256=DIGEST,
                    max_tasks=1,
                    max_retries=2,
                    started_at=WHEN,
                )
            )
            store.start_run(RunRecord("run-01", root.name, "TASK-01", DIGEST, SHA, BRANCH, WHEN))
            store.begin_attempt(AttemptRecord("run-01", 1, WHEN))
            store.begin_batch_attempt(
                BatchTaskAttempt(
                    "session-01",
                    1,
                    1,
                    "run-01",
                    "TASK-01",
                    DIGEST,
                    SHA,
                    DIGEST,
                    None,
                    WHEN,
                )
            )
            for sequence, op in enumerate(("CHK", "CMT"), 1):
                intent = OperationIntent("run-01", 1, sequence, op, "fixture.zip", BRANCH, WHEN)
                store.record_intent(intent)
                if pending:
                    break
                store.observe_operation(
                    OperationRecord(intent, OperationOutcome.CONFIRMED, 0, DIGEST)
                )
            if not pending:
                store.finish_attempt("run-01", 1, "COMPLETED", LATER)
                store.finish_batch_attempt(
                    "session-01",
                    1,
                    1,
                    "COMMITTED",
                    LATER,
                    resulting_commit="e" * 40,
                    status_sha256=DIGEST,
                )
                write_batch_terminal_report(root, store, "session-01")
        finally:
            store.close()
        return paths.database

    def test_cli_report_uses_durable_session_status(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "repository"
            root.mkdir()
            database = self._seed(root, pending=False)
            before = {
                path.relative_to(root): path.read_bytes()
                for path in root.rglob("*")
                if path.is_file()
            }
            out = StringIO()
            with (
                patch("sddorchestrator.mo_cli.batch.Path.cwd", return_value=root),
                redirect_stdout(out),
            ):
                result = CliRunner(
                    ProjectInspector(), Events(), batch_service=BatchCliService(git=FixtureGit())
                ).run(("action=impl-tasks", "mode=status", "sessionId=session-01"))
            data = json.loads(out.getvalue())
            self.assertEqual(0, result)
            self.assertEqual("LIMIT_REACHED", data["status"])
            self.assertEqual(1, data["committed_tasks"])
            self.assertEqual(0, data["remaining_tasks"])
            self.assertEqual("CONFIRMED", data["tasks"][0]["check"])
            self.assertEqual("CONFIRMED", data["tasks"][0]["commit"])
            self.assertEqual("NOT_TRACKED", data["developer_acceptance"])
            self.assertTrue(Path(data["report_path"]).is_file())
            self.assertEqual(
                before,
                {
                    path.relative_to(root): path.read_bytes()
                    for path in root.rglob("*")
                    if path.is_file()
                },
            )
            read_only = SqliteRunStore(database, read_only=True)
            try:
                with self.assertRaises(sqlite3.OperationalError):
                    read_only.start_batch_session(
                        BatchSessionRecord(
                            "session-02", root.name, "batch-work", SHA, BRANCH, DIGEST, 1, 2, WHEN
                        )
                    )
            finally:
                read_only.close()

    def test_pending_effect_stays_unknown_without_writing_report(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "repository"
            root.mkdir()
            self._seed(root, pending=True)
            report = BatchCliService(git=FixtureGit()).execute(
                root, BatchCliOptions(mode="status", session_id="session-01")
            )
            self.assertEqual("UNKNOWN", report.status)
            self.assertEqual("UNKNOWN", report.tasks[0].check)
            self.assertEqual("NOT_RUN", report.tasks[0].commit)
            self.assertEqual("TASK-01", report.current_task)
            self.assertIsNone(report.report_path)
            self.assertFalse((root / ".sddo/reports").exists())

    def test_read_only_status_refuses_sidecars_and_missing_database(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "repository"
            root.mkdir()
            database = self._seed(root, pending=True)
            sidecar = database.with_name(database.name + "-wal")
            sidecar.write_bytes(b"not a journal")
            with self.assertRaises(EvidenceError):
                SqliteRunStore(database, read_only=True)
            self.assertEqual(b"not a journal", sidecar.read_bytes())
            missing = database.with_name("missing.db")
            with self.assertRaises(EvidenceError):
                SqliteRunStore(missing, read_only=True)
            self.assertFalse(missing.exists())

    def test_cli_request_cannot_rebind_trusted_envelope(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            request = BatchSessionRequest(
                session_id="session-01",
                repository=root,
                authorization=BatchTaskAuthorization(
                    "batch-work",
                    SHA,
                    BRANCH,
                    BRANCH,
                    frozenset({"TASK-01"}),
                    frozenset({"STS", "APL", "CHK", "CMT"}),
                    4,
                    2,
                    "batch-v1",
                    True,
                    True,
                    True,
                    root.resolve(),
                ),
                scopes=(),
                profile_policy=BatchCodexProfilePolicy(1, "fixture", DIGEST, ()),
                iterations=4,
                retry_on_fail=2,
                work_model="luna",
                retry_model="sol",
                runtime_lock=root / "lock",
                handoff_directory=root / "handoff",
            )
            options = parse_batch_options(ARGS)
            authorization = Mock(spec=BatchAuthorizationSourceProtocol)
            authorization.assess.return_value = None
            progress = Mock(spec=BatchProgressSourceProtocol)
            local = Mock(spec=BatchLocalWorkflowProtocol)
            worker = Mock(spec=BatchWorkerProtocol)
            current_request = request

            def request_factory(repository: Path, options: BatchCliOptions) -> BatchSessionRequest:
                return current_request

            with (
                patch(
                    "sddorchestrator.mo_sdd.selection.LocalGitRevisionReader.inspect",
                    return_value=GitSnapshot(SHA, BRANCH, True),
                ),
                patch("subprocess.run", side_effect=AssertionError("Unexpected process")),
            ):
                service = compose_batch_cli_service(
                    request_factory=request_factory,
                    authorization=cast(BatchAuthorizationSourceProtocol, authorization),
                    progress=cast(BatchProgressSourceProtocol, progress),
                    local=cast(BatchLocalWorkflowProtocol, local),
                    worker=cast(BatchWorkerProtocol, worker),
                )
                # A matching request reaches the independent authorization gate.
                report = service.execute(root, options)
                self.assertEqual("BLOCKED", report.status)
                self.assertEqual("BATCH_AUTHORIZATION_CHANGED", report.error_code)
                authorization.assess.assert_called_once_with(
                    root, GitSnapshot(SHA, BRANCH, True), "batch-work"
                )
                authorization.reset_mock()
                for rebound in (
                    replace(request, iterations=5),
                    replace(request, retry_model="luna"),
                    replace(request, repository=Path("/other")),
                    replace(request, max_session_model_calls=129),
                ):
                    with self.subTest(rebound=rebound):
                        current_request = rebound
                        report = service.execute(root, options)
                        self.assertEqual("BLOCKED", report.status)
                        self.assertEqual("BATCH_CLI_REQUEST_MISMATCH", report.error_code)
                current_request = request
                report = service.execute(root, replace(options, session_id="other"))
                self.assertEqual("BLOCKED", report.status)
                self.assertEqual("BATCH_CLI_REQUEST_MISMATCH", report.error_code)
                authorization.assess.assert_not_called()
                self.assertEqual([], progress.mock_calls)
                self.assertEqual([], local.mock_calls)
                self.assertEqual([], worker.mock_calls)
                self.assertEqual([], list(root.iterdir()))

    def test_status_does_not_recreate_conflicting_terminal_report(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary).resolve() / "repository"
            root.mkdir()
            self._seed(root, pending=False)
            target = next((root / ".sddo/reports").glob("*.json"))
            target.write_bytes(b"conflict")
            report = BatchCliService(git=FixtureGit()).execute(
                root, BatchCliOptions(mode="status", session_id="session-01")
            )
            self.assertEqual("LIMIT_REACHED", report.status)
            self.assertEqual("BATCH_REPORT_CONFLICT", report.report_error)
            self.assertIsNone(report.report_path)
            self.assertEqual(b"conflict", target.read_bytes())

    def test_existing_doctor_and_context_export_unchanged(self) -> None:
        root = Path(__file__).resolve().parents[1]
        runner = CliRunner(ProjectInspector(), Events(), batch_service=NeverBatch())
        with redirect_stdout(StringIO()):
            self.assertEqual(0, runner.run(("doctor", str(root))))
            self.assertEqual(
                2,
                runner.run(
                    (
                        "context",
                        "export",
                        str(root),
                        "unused.txt",
                        "--authorization-file",
                        "unused.json",
                    )
                ),
            )
