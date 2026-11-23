"""Deferred unit and integration scenarios for the bounded T09 composition."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_apatch.api import (
    ApatchStatus,
    LocalWorkflowRequest,
    StepOutcome,
    StepResult,
)
from sddorchestrator.mo_changes.api import ChangeAction, ChangeSet, FileChange
from sddorchestrator.mo_context.api import ContextBundle, ContextRequest
from sddorchestrator.mo_handoff.api import HandoffRequest, HandoffResult
from sddorchestrator.mo_models.api import (
    ModelReply,
    ModelRequest,
    ModelResult,
    ReplyKind,
    RunStatus,
)
from sddorchestrator.mo_orchestration.api import (
    LoopError,
    LoopStatus,
    TaskContextScope,
    TaskRunReport,
    TaskRunRequest,
)
from sddorchestrator.mo_orchestration.approval import OperatorApprovalFile
from sddorchestrator.mo_orchestration.lock import exclusive_run_lock
from sddorchestrator.mo_orchestration.runner import TaskContextService, TaskLoop
from sddorchestrator.mo_sdd.api import GitSnapshot, SelectedTask, TaskSelectionError
from sddorchestrator.mo_storage.api import OperationOutcome
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

BASE = "a" * 40


def run_id(report: TaskRunReport) -> str:
    if report.run_id is None:
        raise AssertionError("Expected a persisted run ID")
    return report.run_id


PATH = "src/sample/mo_doc/api.py"


class FakeSelection:
    def __init__(self, repo: Path) -> None:
        self.task = SelectedTask(
            task_id="MVP01-T09",
            workstream_id="mvp-01-task-loop",
            base_commit=BASE,
            branch="feature/example",
            subspec_path=repo / "spec.md",
            plan_path=repo / "plan.md",
            task_type="GEN_CODE",
            area="CODE",
            run_type="DEVELOP",
            dependencies=(),
            requirements=("MVP01-R01",),
            feature_ids=("EXECUTION.TASK_LOOP",),
            task_section="### MVP01-T09",
            plan_text="## Example plan",
        )

    def select(self, repository: Path) -> SelectedTask:
        return self.task


class FakeContext:
    def __init__(self) -> None:
        self.rounds: list[int] = []
        self.extras: list[tuple[str, ...]] = []

    def build(self, repository: Path, request: ContextRequest) -> ContextBundle:
        self.rounds.append(request.extra_round)
        self.extras.append(request.extra_read_paths)
        return ContextBundle(
            repository=repository,
            task_id=request.task.task_id,
            base_commit=request.task.base_commit,
            branch=request.task.branch,
            area=request.task.area,
            task_type=request.task.task_type,
            run_type=request.task.run_type,
            feature_ids=request.task.feature_ids,
            files=(),
            manifest_sha256="b" * 64,
            byte_count=0,
            change_paths=request.change_paths,
        )


class FakeExport:
    def __init__(self) -> None:
        self.calls = 0

    def export(self, bundle: ContextBundle, destination: Path) -> Path:
        self.calls += 1
        destination.write_text("manual context", encoding="utf-8")
        return destination

    def render(self, bundle: ContextBundle) -> str:
        return "manual context"


class FakeModel:
    def __init__(self, replies: list[ModelReply], *, blocked: bool = False) -> None:
        self.replies = replies
        self.blocked = blocked
        self.calls = 0

    def execute(self, request: ModelRequest) -> ModelResult:
        self.calls += 1
        if self.blocked:
            return ModelResult(
                RunStatus.BLOCKED,
                "codex-cli",
                request.model,
                error_code="TOOL_FREE_ISOLATION_UNVERIFIED",
            )
        return ModelResult(
            RunStatus.COMPLETED,
            "fixture",
            request.model,
            reply=self.replies.pop(0),
        )


class FakeChangeValidator:
    def validate(self, context: ContextBundle, reply: ModelReply) -> ChangeSet:
        content = b"# new code\n"
        return ChangeSet(
            base_commit=context.base_commit,
            files=(
                FileChange(
                    path=PATH,
                    action=ChangeAction.ADD,
                    old_sha256=None,
                    new_content=content,
                    new_sha256=hashlib.sha256(content).hexdigest(),
                ),
            ),
        )


class FakeHandoff:
    def produce(self, request: HandoffRequest) -> HandoffResult:
        return HandoffResult(
            destination=request.destination,
            sha256="c" * 64,
            size_bytes=128,
            files=(PATH,),
            delete_paths=(),
            base_commit=request.context.base_commit,
            feature_branch=request.context.branch,
            includes_registry=False,
        )


class UncertainApatch:
    def __init__(self) -> None:
        self.actions: list[str] = []

    def inspect(self, repository: Path, patch: str) -> ApatchStatus:
        raise AssertionError("Unexpected inspection")

    def apply_followup(self, request: LocalWorkflowRequest) -> StepResult:
        self.actions.append("APL")
        return StepResult("APL", StepOutcome.UNKNOWN, None, "STS_UNAVAILABLE", None)

    def continue_local(self, request: LocalWorkflowRequest, operation: str) -> StepResult:
        self.actions.append(operation)
        raise AssertionError("No continuation after unknown APL")


class StableGit:
    def inspect(self, repository: Path) -> GitSnapshot:
        return GitSnapshot(BASE, "feature/example", True)


class TaskLoopTests(TestCase):
    def setUp(self) -> None:
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.private = Path(self.temp.name)
        self.repository = self.private / "repo"
        self.repository.mkdir()
        self.store = SqliteRunStore(self.private / "evidence.db")
        self.addCleanup(self.store.close)
        self.contexts = FakeContext()
        self.exporter = FakeExport()
        self.service = TaskContextService(
            FakeSelection(self.repository), self.contexts, self.exporter
        )
        self.scope = TaskContextScope(owning_modules=("src/sample/mo_doc",), change_paths=(PATH,))

    def request(
        self,
        *,
        scope: TaskContextScope | None = None,
        max_model_calls: int = 2,
        authorize_local_apatch: bool = False,
        previous_patch: str | None = None,
    ) -> TaskRunRequest:
        return TaskRunRequest(
            repository=self.repository,
            scope=scope if scope is not None else self.scope,
            model="fixture-model",
            handoff_destination=self.private / "sddorchestrator-PATCH-fixture.zip",
            commit_message="Implement fixture\n\nBounded change.",
            runtime_lock=self.private / "orchestrator.lock",
            max_model_calls=max_model_calls,
            authorize_local_apatch=authorize_local_apatch,
            previous_patch=previous_patch,
        )

    def loop(self, model: FakeModel, apatch: UncertainApatch | None = None) -> TaskLoop:
        return TaskLoop(
            self.service, model, FakeChangeValidator(), FakeHandoff(), self.store, apatch
        )

    def test_one_task_successful_local_path(self) -> None:
        model = FakeModel([ModelReply(ReplyKind.PATCH, "candidate", BASE)])
        result = self.loop(model).run(self.request())
        self.assertEqual(LoopStatus.REVIEW_REQUIRED, result.status)
        self.assertEqual((PATH,), result.changed_paths)
        self.assertEqual(1, result.model_calls)
        if result.run_id is None:
            self.fail("Run ID is required for persisted evidence")
        record = self.store.get_run(run_id(result))
        self.assertIsNotNone(record)
        if record is not None:
            self.assertEqual("REVIEW_REQUIRED", record.status)
        self.assertEqual(1, len(self.store.list_changes(run_id(result))))
        self.assertEqual(1, model.calls)

    def test_needs_context_requests_are_limited(self) -> None:
        allowed = "src/sample/mo_dep/api.py"
        scope = TaskContextScope(
            owning_modules=("src/sample/mo_doc",),
            change_paths=(PATH,),
            allowed_extra_paths=(allowed,),
        )
        model = FakeModel(
            [
                ModelReply(ReplyKind.NEEDS_CONTEXT, json.dumps({"paths": [allowed]}), BASE),
                ModelReply(ReplyKind.PATCH, "candidate", BASE),
            ]
        )
        report = self.loop(model).run(self.request(scope=scope))
        self.assertEqual(LoopStatus.REVIEW_REQUIRED, report.status)
        self.assertEqual([0, 1], self.contexts.rounds)
        self.assertEqual((allowed,), self.contexts.extras[1])

    def test_stale_needs_context_reply_cannot_expand_scope(self) -> None:
        allowed = "src/sample/mo_dep/api.py"
        scope = TaskContextScope(
            owning_modules=("src/sample/mo_doc",),
            change_paths=(PATH,),
            allowed_extra_paths=(allowed,),
        )
        model = FakeModel(
            [ModelReply(ReplyKind.NEEDS_CONTEXT, json.dumps({"paths": [allowed]}), "f" * 40)]
        )
        report = self.loop(model).run(self.request(scope=scope))
        self.assertEqual(LoopStatus.FAILED, report.status)
        self.assertEqual("INVALID_REPLY_BASE", report.error_code)
        self.assertEqual(1, model.calls)
        self.assertEqual([0], self.contexts.rounds)
        self.assertFalse(self.store.list_changes(run_id(report)))

    def test_refreshed_context_cannot_rebind_selected_source(self) -> None:
        class DriftingContext(FakeContext):
            def build(self, repository: Path, request: ContextRequest) -> ContextBundle:
                bundle = super().build(repository, request)
                if request.extra_round:
                    return replace(bundle, branch="feature/other")
                return bundle

        allowed = "src/sample/mo_dep/api.py"
        scope = TaskContextScope(
            owning_modules=("src/sample/mo_doc",),
            change_paths=(PATH,),
            allowed_extra_paths=(allowed,),
        )
        self.contexts = DriftingContext()
        self.service = TaskContextService(
            FakeSelection(self.repository), self.contexts, self.exporter
        )
        model = FakeModel(
            [ModelReply(ReplyKind.NEEDS_CONTEXT, json.dumps({"paths": [allowed]}), BASE)]
        )
        report = self.loop(model).run(self.request(scope=scope))
        self.assertEqual(LoopStatus.BLOCKED, report.status)
        self.assertEqual("CONTEXT_IDENTITY_INVALID", report.error_code)
        self.assertEqual([0, 1], self.contexts.rounds)
        self.assertEqual(1, model.calls)
        self.assertFalse(self.store.list_changes(run_id(report)))

    def test_initial_context_cannot_expand_write_scope(self) -> None:
        class BroadenedScopeContext(FakeContext):
            def build(self, repository: Path, request: ContextRequest) -> ContextBundle:
                bundle = super().build(repository, request)
                return replace(bundle, change_paths=(PATH, "src/sample/mo_other/private.py"))

        self.contexts = BroadenedScopeContext()
        self.service = TaskContextService(
            FakeSelection(self.repository), self.contexts, self.exporter
        )
        model = FakeModel([])
        with self.assertRaises(LoopError) as failure:
            self.loop(model).run(self.request())
        self.assertEqual("CONTEXT_IDENTITY_INVALID", failure.exception.code)
        self.assertEqual(0, model.calls)

    def test_attempt_budget_exhaustion_blocks(self) -> None:
        model = FakeModel(
            [ModelReply(ReplyKind.NEEDS_CONTEXT, '{"paths":["src/sample/mo_dep/api.py"]}', BASE)]
        )
        report = self.loop(model).run(self.request(max_model_calls=1))
        self.assertEqual(LoopStatus.BLOCKED, report.status)
        self.assertEqual("CONTEXT_BUDGET_EXHAUSTED", report.error_code)
        self.assertFalse(self.store.list_changes(run_id(report)))

    def test_draft_task_and_remote_ops_are_denied(self) -> None:
        class DeniedSelection:
            def select(self, repository: Path) -> SelectedTask:
                raise TaskSelectionError("TASK_UNAPPROVED")

        service = TaskContextService(DeniedSelection(), self.contexts, self.exporter)
        model = FakeModel([], blocked=True)
        with self.assertRaises(TaskSelectionError):
            TaskLoop(service, model, FakeChangeValidator(), FakeHandoff(), self.store).run(
                self.request()
            )
        self.assertEqual(0, model.calls)
        with self.assertRaises(LoopError):
            self.loop(model).run(self.request(authorize_local_apatch=True))

    def test_codex_blocked_is_recorded_without_handoff(self) -> None:
        model = FakeModel([], blocked=True)
        report = self.loop(model).run(self.request())
        self.assertEqual(LoopStatus.BLOCKED, report.status)
        self.assertEqual("TOOL_FREE_ISOLATION_UNVERIFIED", report.error_code)
        self.assertFalse(self.store.list_changes(run_id(report)))

    def test_interrupt_and_unknown_external_result_recover(self) -> None:
        apatch = UncertainApatch()
        model = FakeModel([ModelReply(ReplyKind.PATCH, "candidate", BASE)])
        report = self.loop(model, apatch).run(
            self.request(
                authorize_local_apatch=True,
                previous_patch="sddorchestrator-PATCH-predecessor.zip",
            )
        )
        self.assertEqual(LoopStatus.UNKNOWN, report.status)
        self.assertEqual(["APL"], apatch.actions)
        record = self.store.get_operation(run_id(report), 1, 1)
        self.assertIsNotNone(record)
        if record is not None:
            self.assertEqual(OperationOutcome.UNKNOWN, record.outcome)
        run = self.store.get_run(run_id(report))
        self.assertIsNotNone(run)
        if run is not None:
            self.assertEqual("UNKNOWN", run.status)

    def test_manual_context_export_does_not_invoke_model(self) -> None:
        destination = self.private / "context.txt"
        path = self.service.export(self.repository, self.scope, destination)
        self.assertEqual(destination, path)
        self.assertEqual("manual context", destination.read_text(encoding="utf-8"))
        self.assertEqual(1, self.exporter.calls)

    def test_project_lock_prevents_concurrent_task(self) -> None:
        request = self.request()
        with exclusive_run_lock(self.repository, request.runtime_lock):
            with self.assertRaises(LoopError) as failure:
                self.loop(FakeModel([], blocked=True)).run(request)
        self.assertEqual("PROJECT_BUSY", failure.exception.code)

    def test_approval_file_is_git_pinned_and_private(self) -> None:
        location = self.private / "approval.json"
        data: dict[str, object] = {
            "schema_version": 1,
            "workstream_id": "mvp-01-task-loop",
            "task_id": "MVP01-T09",
            "base_commit": BASE,
            "requirements_approved": True,
            "implementation_authorized": True,
            "verified_dependencies": [],
        }
        location.write_text(json.dumps(data), encoding="utf-8")
        os.chmod(location, 0o600)
        decision = OperatorApprovalFile(self.repository, location, StableGit())
        authorization = decision.assess("mvp-01-task-loop", "MVP01-T09")
        self.assertIsNotNone(authorization)
        if authorization is not None:
            self.assertEqual("MVP01-T09", authorization.task_id)
        os.chmod(location, 0o644)
        with self.assertRaises(TaskSelectionError):
            OperatorApprovalFile(self.repository, location, StableGit())
