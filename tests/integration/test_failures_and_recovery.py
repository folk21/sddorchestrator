"""MVP01-A03/A04/A05/A06: observe failures without replay or fabricated success."""

from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_apatch.api import (
    ApatchStatus,
    CommandResult,
    LocalWorkflowRequest,
    StepOutcome,
    StepResult,
)
from sddorchestrator.mo_apatch.client import LocalApatchClient
from sddorchestrator.mo_apatch.transport import LocalGitStateReader
from sddorchestrator.mo_changes.source import LocalGitIndexReader
from sddorchestrator.mo_changes.validate import ChangeSetValidator
from sddorchestrator.mo_context.builder import ContextBuilder
from sddorchestrator.mo_context.exporter import ManualContextExporter
from sddorchestrator.mo_handoff.api import HandoffResult
from sddorchestrator.mo_handoff.zip_producer import ChangeSetZipProducer
from sddorchestrator.mo_models.api import ModelRequest, ModelResult, RunStatus
from sddorchestrator.mo_orchestration.api import (
    LoopStatus,
    TaskContextScope,
    TaskRunReport,
    TaskRunRequest,
)
from sddorchestrator.mo_orchestration.runner import TaskContextService, TaskLoop
from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader, TaskSelector
from sddorchestrator.mo_storage.api import (
    AttemptRecord,
    OperationIntent,
    OperationOutcome,
    OperationRecord,
    RunRecord,
)
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

from .fixture_repo import (
    CHANGE,
    FIXTURE_READ_PATHS,
    OWNER,
    FixtureApproval,
    ProposedFileModel,
    prepare_repository,
)


class IndeterminateApatch:
    """Return an unconfirmed APL; no other external operations may follow."""

    def __init__(self) -> None:
        self.actions: list[str] = []

    def inspect(self, repository: Path, patch: str) -> ApatchStatus:
        raise AssertionError("Unexpected status probe")

    def apply_followup(self, request: LocalWorkflowRequest) -> StepResult:
        self.actions.append("APL")
        return StepResult("APL", StepOutcome.UNKNOWN, None, "STS_UNAVAILABLE", None)

    def continue_local(self, request: LocalWorkflowRequest, operation: str) -> StepResult:
        self.actions.append(operation)
        raise AssertionError("Unconfirmed APL must stop all subsequent operations")


class CheckFailureTransport:
    """Simulate one failed CHK followed by a status-reviewed retry."""

    def __init__(self, patch_name: str, branch: str) -> None:
        self.patch_name = patch_name
        self.branch = branch
        self.phase = "patch_applied"
        self.fail_next = True
        self.commands: list[tuple[str, ...]] = []

    def run(
        self,
        repository: Path,
        args: tuple[str, ...],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> CommandResult:
        self.commands.append(args)
        if args[0] == "op=STS":
            return CommandResult(
                0,
                "==> PATCH STATUS 10 [STS]\n"
                f"Patch: {self.patch_name}\n"
                f"Planned branch: {self.branch}\n"
                f"Recorded phase: {self.phase}\n"
                f"Current branch: {self.branch} [VERIFIED]\n"
                f"Actual patch branch: {self.branch} [VERIFIED]\n"
                "Patch applied: YES [RECORDED]\n",
                "",
            )
        if args[0] == "op=CHK":
            if self.fail_next:
                self.fail_next = False
                return CommandResult(1, "==> RESULT 4 [CHK]: ERROR (0.01s)", "")
            self.phase = "verified"
            return CommandResult(0, "==> RESULT 4 [CHK]: SUCCESS (0.01s)", "")
        raise AssertionError("Neither a failed check nor recovery may replay APL")


class ToolIsolationBlockedModel:
    """Do not invoke a live CLI merely because the selected SDD task is approved."""

    def __init__(self) -> None:
        self.calls = 0

    def execute(self, request: ModelRequest) -> ModelResult:
        self.calls += 1
        return ModelResult(
            RunStatus.BLOCKED,
            "codex-cli",
            request.model,
            error_code="TOOL_FREE_ISOLATION_UNVERIFIED",
        )


class RecoveryAcceptanceTests(TestCase):
    def setUp(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("Git is required for disposable repository acceptance")
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.private = Path(temporary.name)
        self.root = self.private / "repo"
        prepare_repository(self.root)
        self.git = LocalGitRevisionReader()
        self.store_path = self.private / "evidence.db"
        self.store = SqliteRunStore(self.store_path)
        self.addCleanup(self.store.close)
        self.output = self.private / "sddorchestrator-PATCH-fixture-recovery.zip"
        self.scope = TaskContextScope(
            owning_modules=(OWNER,),
            approved_read_paths=FIXTURE_READ_PATHS,
            change_paths=(CHANGE,),
            discover_feature_owners=False,
        )

    def run_loop(
        self,
        model: ProposedFileModel | ToolIsolationBlockedModel,
        apatch: IndeterminateApatch | None = None,
        *,
        authorize_apatch: bool = False,
    ) -> TaskRunReport:
        index = LocalGitIndexReader()
        service = TaskContextService(
            TaskSelector(FixtureApproval(), self.git),
            ContextBuilder(self.git),
            ManualContextExporter(),
        )
        loop = TaskLoop(
            service,
            model,
            ChangeSetValidator(self.git, index),
            ChangeSetZipProducer(self.git, index),
            self.store,
            apatch,
        )
        return loop.run(
            TaskRunRequest(
                repository=self.root,
                scope=self.scope,
                model="fixture-model",
                handoff_destination=self.output,
                commit_message="Exercise recovery\n\nRecord unconfirmed effects.",
                runtime_lock=self.private / "run.lock",
                authorize_local_apatch=authorize_apatch,
                previous_patch="sddorchestrator-PATCH-predecessor.zip"
                if authorize_apatch
                else None,
            )
        )

    def test_unconfirmed_apl_survives_restart_without_continuation(self) -> None:
        apatch = IndeterminateApatch()
        report = self.run_loop(ProposedFileModel(), apatch, authorize_apatch=True)
        self.assertEqual(LoopStatus.UNKNOWN, report.status)
        self.assertEqual("APATCH_EFFECT_UNRESOLVED", report.error_code)
        self.assertEqual(["APL"], apatch.actions)
        self.assertTrue(self.output.exists())
        self.assertIsNotNone(report.run_id)
        if report.run_id is None:
            self.fail("Unknown effects must have a durable run ID")
        self.store.close()
        reopened = SqliteRunStore(self.store_path)
        self.addCleanup(reopened.close)
        observed = reopened.get_operation(report.run_id, 1, 1)
        self.assertIsNotNone(observed)
        if observed is not None:
            self.assertEqual("APL", observed.intent.operation)
            self.assertEqual(OperationOutcome.UNKNOWN, observed.outcome)
            self.assertIsNone(observed.status_sha256)
        self.assertIsNone(reopened.get_operation(report.run_id, 1, 2))
        saved_run = reopened.get_run(report.run_id)
        self.assertIsNotNone(saved_run)
        if saved_run is not None:
            self.assertEqual("UNKNOWN", saved_run.status)
        self.assertEqual(["APL"], apatch.actions)
        self.assertTrue(self.git.inspect(self.root).clean)

    def test_failed_chk_not_reapplied_after_restart(self) -> None:
        git = LocalGitStateReader().inspect(self.root)
        name = "sddorchestrator-PATCH-acceptance-check.zip"
        archive = self.private / name
        params = {
            "schema_version": 1,
            "repository": "sddorchestrator",
            "feature_branch": git.branch,
            "patch_file": name,
            "base_commit": git.head,
            "commit_message": "Exercise check recovery\n\nDo not replay applied changes.",
        }
        with zipfile.ZipFile(archive, "w") as output:
            output.writestr("sddorchestrator/.apatch/params.json", json.dumps(params))
            output.writestr("sddorchestrator/src/example.py", "value = 1\n")
        handoff = HandoffResult(
            destination=archive,
            sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
            size_bytes=archive.stat().st_size,
            files=("src/example.py",),
            delete_paths=(),
            base_commit=git.head,
            feature_branch=git.branch,
            includes_registry=False,
        )
        request = LocalWorkflowRequest(
            repository=self.root,
            handoff=handoff,
            run_type="ACCEPT",
            authorize_local_operations=True,
        )
        (self.root / "applied-change.txt").write_text("pending patch\n", encoding="utf-8")
        transport = CheckFailureTransport(name, git.branch)
        run_id = "acceptance-check-failure"
        when = "2026-11-23T10:00:00+00:00"
        self.store.start_run(
            RunRecord(run_id, "fixture", "MVP01-T11", "f" * 64, git.head, git.branch, when)
        )
        self.store.begin_attempt(AttemptRecord(run_id, 1, when))
        intent = OperationIntent(run_id, 1, 1, "CHK", name, git.branch, when)
        self.store.record_intent(intent)

        first = LocalApatchClient(transport, LocalGitStateReader()).continue_local(request, "CHK")
        self.assertEqual(StepOutcome.UNKNOWN, first.outcome)
        self.assertEqual(1, first.exit_code)
        self.store.observe_operation(
            OperationRecord(intent, OperationOutcome.FAILED, exit_code=1, error_code="CHECK_FAILED")
        )
        self.store.finish_attempt(run_id, 1, "FAILED", when, "CHECK_FAILED")
        self.store.close()

        reopened = SqliteRunStore(self.store_path)
        self.addCleanup(reopened.close)
        observed = reopened.get_operation(run_id, 1, 1)
        self.assertIsNotNone(observed)
        if observed is None:
            self.fail("Failed check evidence must survive a restart")
        self.assertEqual(OperationOutcome.FAILED, observed.outcome)
        self.assertEqual(1, observed.exit_code)
        persisted_attempt = reopened.get_attempt(run_id, 1)
        self.assertIsNotNone(persisted_attempt)
        if persisted_attempt is not None:
            self.assertEqual("FAILED", persisted_attempt.status)

        client = LocalApatchClient(transport, LocalGitStateReader())
        status = client.inspect(self.root, name)
        self.assertEqual("patch_applied", status.phase)
        reopened.begin_attempt(AttemptRecord(run_id, 2, when))
        retry_intent = OperationIntent(run_id, 2, 1, "CHK", name, git.branch, when)
        reopened.record_intent(retry_intent)
        retry = client.continue_local(request, "CHK")
        self.assertEqual(StepOutcome.CONFIRMED, retry.outcome)
        self.assertIsNotNone(retry.status)
        if retry.status is None:
            self.fail("Successful retry requires observed STS")
        reopened.observe_operation(
            OperationRecord(
                retry_intent,
                OperationOutcome.CONFIRMED,
                exit_code=0,
                status_sha256=retry.status.output_sha256,
            )
        )
        self.assertEqual(
            ["CHK", "CHK"],
            [cmd[0].removeprefix("op=") for cmd in transport.commands if cmd[0] != "op=STS"],
        )
        retry_evidence = reopened.get_operation(run_id, 2, 1)
        self.assertIsNotNone(retry_evidence)
        if retry_evidence is not None:
            self.assertEqual(OperationOutcome.CONFIRMED, retry_evidence.outcome)

    def test_no_remote_or_sdd_acceptance_without_gate(self) -> None:
        model = ToolIsolationBlockedModel()
        report = self.run_loop(model)
        self.assertEqual(LoopStatus.BLOCKED, report.status)
        self.assertEqual("TOOL_FREE_ISOLATION_UNVERIFIED", report.error_code)
        self.assertEqual(1, model.calls)
        self.assertFalse(self.output.exists())
        self.assertTrue(self.git.inspect(self.root).clean)
        self.assertIsNotNone(report.run_id)
        if report.run_id is not None:
            self.assertFalse(self.store.list_changes(report.run_id))
