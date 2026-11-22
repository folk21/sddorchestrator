"""MVP01-A03/A04/A05/A06: observe failures without replay or fabricated success."""

from __future__ import annotations

import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_apatch.api import (
    ApatchStatus,
    LocalWorkflowRequest,
    StepOutcome,
    StepResult,
)
from sddorchestrator.mo_changes.source import LocalGitIndexReader
from sddorchestrator.mo_changes.validate import ChangeSetValidator
from sddorchestrator.mo_context.builder import ContextBuilder
from sddorchestrator.mo_context.exporter import ManualContextExporter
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
from sddorchestrator.mo_storage.api import OperationOutcome
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

from .fixture_repo import CHANGE, OWNER, FixtureApproval, ProposedFileModel, prepare_repository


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
