"""Deferred unit and integration scenarios for the bounded T09 composition."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from sddorchestrator.mo_apatch.api import (
    ApatchStatus,
    LocalWorkflowRequest,
    StepOutcome,
    StepResult,
)
from sddorchestrator.mo_changes.api import ChangeAction, ChangeSet, FileChange
from sddorchestrator.mo_context.api import (
    ContextBundle,
    ContextFile,
    ContextRequest,
    bundle_manifest_sha256,
)
from sddorchestrator.mo_handoff.api import HandoffRequest, HandoffResult
from sddorchestrator.mo_models.api import (
    ModelReply,
    ModelRequest,
    ModelResult,
    PilotNativeProtectionEvidence,
    PilotNativeTransportResult,
    PilotSecurityRequest,
    PilotSecurityResult,
    PilotTransportRequest,
    ReplyKind,
    RunStatus,
)
from sddorchestrator.mo_models.pilot_security import PilotSecurityPreflight
from sddorchestrator.mo_orchestration.api import (
    LoopError,
    LoopStatus,
    PilotNativeReviewRequest,
    TaskContextScope,
    TaskRunReport,
    TaskRunRequest,
)
from sddorchestrator.mo_orchestration.approval import OperatorApprovalFile
from sddorchestrator.mo_orchestration.lock import exclusive_run_lock
from sddorchestrator.mo_orchestration.pilot_review import PilotProposalReviewer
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
        bundle = ContextBundle(
            repository=repository,
            task_id=request.task.task_id,
            base_commit=request.task.base_commit,
            branch=request.task.branch,
            area=request.task.area,
            task_type=request.task.task_type,
            run_type=request.task.run_type,
            feature_ids=request.task.feature_ids,
            files=(
                ContextFile(
                    "src/sample/mo_doc/contract.md",
                    "owning-area",
                    hashlib.sha256(b"base").hexdigest(),
                    "base",
                ),
            )
            + tuple(
                ContextFile(
                    path,
                    "approved-extra-public-contract",
                    hashlib.sha256(b"fixture").hexdigest(),
                    "fixture",
                )
                for path in request.extra_read_paths
            ),
            manifest_sha256="b" * 64,
            byte_count=0,
            change_paths=request.change_paths,
        )
        return replace(bundle, manifest_sha256=bundle_manifest_sha256(bundle))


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
        self.scope = TaskContextScope(
            owning_modules=("src/sample/mo_doc",),
            change_paths=(PATH,),
            approved_read_paths=("src/sample/mo_doc/",),
        )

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

    def test_missing_or_wrong_disclosure_scope_prevents_dispatch(self) -> None:
        model = FakeModel([ModelReply(ReplyKind.PATCH, "candidate", BASE)])
        scope = replace(self.scope, approved_read_paths=("src/sample/mo_other/",))
        result = self.loop(model).run(self.request(scope=scope))
        self.assertEqual(LoopStatus.BLOCKED, result.status)
        self.assertEqual("CONTEXT_DISCLOSURE_DENIED", result.error_code)
        self.assertEqual(0, model.calls)
        self.assertFalse(self.store.list_changes(run_id(result)))

    def test_tampered_context_bytes_prevent_dispatch(self) -> None:
        class TamperedContext(FakeContext):
            def build(self, repository: Path, request: ContextRequest) -> ContextBundle:
                bundle = super().build(repository, request)
                return replace(bundle, files=(replace(bundle.files[0], content="tampered"),))

        self.service = TaskContextService(
            FakeSelection(self.repository), TamperedContext(), self.exporter
        )
        model = FakeModel([ModelReply(ReplyKind.PATCH, "candidate", BASE)])
        result = self.loop(model).run(self.request())
        self.assertEqual("CONTEXT_MANIFEST_INVALID", result.error_code)
        self.assertEqual(0, model.calls)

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

    def test_unverified_handoff_stops_before_apatch(self) -> None:
        class WrongObservation(FakeHandoff):
            def produce(self, request: HandoffRequest) -> HandoffResult:
                return replace(super().produce(request), base_commit="b" * 40)

        apatch = UncertainApatch()
        model = FakeModel([ModelReply(ReplyKind.PATCH, "candidate", BASE)])
        report = TaskLoop(
            self.service, model, FakeChangeValidator(), WrongObservation(), self.store, apatch
        ).run(self.request(authorize_local_apatch=True, previous_patch="predecessor.zip"))
        self.assertEqual(LoopStatus.UNKNOWN, report.status)
        self.assertEqual("HANDOFF_IDENTITY_UNVERIFIED", report.error_code)
        self.assertEqual([], apatch.actions)
        self.assertEqual([], list(self.store.list_changes(run_id(report))))

    def test_task_drift_during_validation_prevents_publication(self) -> None:
        selection = FakeSelection(self.repository)
        self.service = TaskContextService(selection, self.contexts, self.exporter)

        class DriftingValidator(FakeChangeValidator):
            def validate(self, context: ContextBundle, reply: ModelReply) -> ChangeSet:
                changes = super().validate(context, reply)
                selection.task = replace(selection.task, branch="feature/changed")
                return changes

        model = FakeModel([ModelReply(ReplyKind.PATCH, "candidate", BASE)])
        handoff = Mock(spec=FakeHandoff)
        report = TaskLoop(self.service, model, DriftingValidator(), handoff, self.store).run(
            self.request()
        )
        self.assertEqual(LoopStatus.BLOCKED, report.status)
        self.assertEqual("TASK_IDENTITY_CHANGED", report.error_code)
        handoff.produce.assert_not_called()
        self.assertFalse(self.store.list_changes(run_id(report)))

    def test_task_drift_during_publication_is_unknown_before_apatch(self) -> None:
        selection = FakeSelection(self.repository)
        self.service = TaskContextService(selection, self.contexts, self.exporter)

        class DriftingHandoff(FakeHandoff):
            def produce(self, request: HandoffRequest) -> HandoffResult:
                result = super().produce(request)
                selection.task = replace(selection.task, branch="feature/changed")
                return result

        model = FakeModel([ModelReply(ReplyKind.PATCH, "candidate", BASE)])
        apatch = UncertainApatch()
        report = TaskLoop(
            self.service, model, FakeChangeValidator(), DriftingHandoff(), self.store, apatch
        ).run(self.request(authorize_local_apatch=True, previous_patch="predecessor.zip"))
        self.assertEqual(LoopStatus.UNKNOWN, report.status)
        self.assertEqual("TASK_IDENTITY_CHANGED", report.error_code)
        self.assertEqual([], apatch.actions)
        self.assertFalse(self.store.list_changes(run_id(report)))

    def test_needs_context_requests_are_limited(self) -> None:
        allowed = "src/sample/mo_dep/api.py"
        scope = TaskContextScope(
            owning_modules=("src/sample/mo_doc",),
            approved_read_paths=("src/sample/mo_doc/",),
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
            approved_read_paths=("src/sample/mo_doc/",),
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
            approved_read_paths=("src/sample/mo_doc/",),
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

    def test_context_extension_cannot_replace_or_drop_previous_fragments(self) -> None:
        class ReplacingContext(FakeContext):
            def build(self, repository: Path, request: ContextRequest) -> ContextBundle:
                bundle = super().build(repository, request)
                if request.extra_round:
                    return replace(bundle, files=bundle.files[1:])
                return bundle

        allowed = "src/sample/mo_dep/api.py"
        scope = replace(self.scope, allowed_extra_paths=(allowed,))
        self.service = TaskContextService(
            FakeSelection(self.repository), ReplacingContext(), self.exporter
        )
        model = FakeModel(
            [ModelReply(ReplyKind.NEEDS_CONTEXT, json.dumps({"paths": [allowed]}), BASE)]
        )
        report = self.loop(model).run(self.request(scope=scope))
        self.assertEqual(LoopStatus.BLOCKED, report.status)
        self.assertEqual("CONTEXT_IDENTITY_INVALID", report.error_code)
        self.assertEqual(1, model.calls)
        self.assertFalse(self.store.list_changes(run_id(report)))

    def test_duplicate_context_request_keys_are_rejected(self) -> None:
        allowed = "src/sample/mo_dep/api.py"
        scope = replace(self.scope, allowed_extra_paths=(allowed,))
        payload = json.dumps({"paths": [allowed]})
        payload = payload[:-1] + ', "paths": ["' + allowed + '"]}'
        model = FakeModel([ModelReply(ReplyKind.NEEDS_CONTEXT, payload, BASE)])
        report = self.loop(model).run(self.request(scope=scope))
        self.assertEqual("CONTEXT_REQUEST_INVALID", report.error_code)
        self.assertEqual(LoopStatus.BLOCKED, report.status)
        self.assertEqual([0], self.contexts.rounds)

    def test_task_identity_is_rechecked_after_model_dispatch(self) -> None:
        selection = FakeSelection(self.repository)
        self.service = TaskContextService(selection, self.contexts, self.exporter)

        class DriftingModel(FakeModel):
            def execute(self, request: ModelRequest) -> ModelResult:
                result = super().execute(request)
                selection.task = replace(selection.task, branch="feature/changed")
                return result

        model = DriftingModel([ModelReply(ReplyKind.PATCH, "candidate", BASE)])
        report = self.loop(model).run(self.request())
        self.assertEqual(LoopStatus.UNKNOWN, report.status)
        self.assertEqual("MODEL_ATTEMPT_UNVERIFIED", report.error_code)
        self.assertEqual(1, model.calls)
        self.assertFalse(self.store.list_changes(run_id(report)))

    def test_completed_reply_must_match_model_and_output_bound(self) -> None:
        class WrongModel(FakeModel):
            def execute(self, request: ModelRequest) -> ModelResult:
                return replace(super().execute(request), model="other-model")

        for model, code in (
            (
                WrongModel([ModelReply(ReplyKind.PATCH, "candidate", BASE)]),
                "MODEL_REPLY_UNVERIFIED",
            ),
            (FakeModel([ModelReply(ReplyKind.PATCH, "x" * 65537, BASE)]), "MODEL_OUTPUT_EXCEEDED"),
        ):
            with self.subTest(code=code):
                report = self.loop(model).run(self.request())
                self.assertEqual(LoopStatus.FAILED, report.status)
                self.assertEqual(code, report.error_code)
                self.assertFalse(self.store.list_changes(run_id(report)))

    def test_context_cannot_rebind_repository(self) -> None:
        other = self.private / "other"
        other.mkdir()

        class OtherRepository(FakeContext):
            def build(self, repository: Path, request: ContextRequest) -> ContextBundle:
                return replace(super().build(repository, request), repository=other)

        self.service = TaskContextService(
            FakeSelection(self.repository), OtherRepository(), self.exporter
        )
        model = FakeModel([ModelReply(ReplyKind.PATCH, "candidate", BASE)])
        with self.assertRaisesRegex(LoopError, "CONTEXT_IDENTITY_INVALID"):
            self.loop(model).run(self.request())
        self.assertEqual(0, model.calls)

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

    def test_contradictory_confirmed_stage_is_unknown_and_stops_continuation(self) -> None:
        class WrongStage(UncertainApatch):
            def apply_followup(self, request: LocalWorkflowRequest) -> StepResult:
                self.actions.append("APL")
                branch = request.handoff.feature_branch
                status = ApatchStatus(
                    request.handoff.destination.name,
                    branch,
                    branch,
                    branch,
                    "patch_applied",
                    True,
                    False,
                    "d" * 64,
                )
                return StepResult("FMT", StepOutcome.CONFIRMED, 0, None, status)

        apatch = WrongStage()
        report = self.loop(FakeModel([ModelReply(ReplyKind.PATCH, "candidate", BASE)]), apatch).run(
            self.request(authorize_local_apatch=True, previous_patch="predecessor.zip")
        )
        self.assertEqual(LoopStatus.UNKNOWN, report.status)
        self.assertEqual(["APL"], apatch.actions)
        record = self.store.get_operation(run_id(report), 1, 1)
        assert record is not None
        self.assertEqual(OperationOutcome.UNKNOWN, record.outcome)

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

    def test_project_lock_rejects_a_different_lock_filename(self) -> None:
        request = self.request()
        with exclusive_run_lock(self.repository, request.runtime_lock):
            with self.assertRaises(LoopError) as failure:
                with exclusive_run_lock(self.repository, self.private / "another.lock"):
                    self.fail("A second lock must not enter the same checkout")
            self.assertEqual("PROJECT_BUSY", failure.exception.code)
        with exclusive_run_lock(self.repository, self.private / "another.lock"):
            pass

    def test_approval_cannot_rebind_repository_commit_or_branch(self) -> None:
        location = self.private / "approval-v2.json"
        data: dict[str, object] = {
            "schema_version": 2,
            "repository": str(self.repository.resolve()),
            "base_branch": "feature/example",
            "workstream_id": "external-workstream",
            "task_id": "ACME-Q01",
            "base_commit": BASE,
            "requirements_approved": True,
            "implementation_authorized": True,
            "verified_dependencies": [],
        }
        location.write_text(json.dumps(data), encoding="utf-8")
        os.chmod(location, 0o600)

        class MutableGit:
            snapshot = GitSnapshot(BASE, "feature/example", True)

            def inspect(self, repository: Path) -> GitSnapshot:
                return self.snapshot

        git = MutableGit()
        approved = git.snapshot
        decision = OperatorApprovalFile(self.repository, location, git)
        self.assertIsNotNone(
            decision.assess(self.repository, approved, "external-workstream", "ACME-Q01")
        )
        for snapshot in (
            GitSnapshot("b" * 40, approved.branch, True),
            GitSnapshot(BASE, "feature/other", True),
            GitSnapshot(BASE, approved.branch, False),
        ):
            with self.subTest(snapshot=snapshot):
                git.snapshot = snapshot
                with self.assertRaises(TaskSelectionError) as stale:
                    decision.assess(self.repository, approved, "external-workstream", "ACME-Q01")
                self.assertEqual("AUTHORIZATION_STALE", stale.exception.code)
        git.snapshot = approved
        with self.assertRaises(TaskSelectionError) as wrong_repo:
            decision.assess(self.private, approved, "external-workstream", "ACME-Q01")
        self.assertEqual("AUTHORIZATION_STALE", wrong_repo.exception.code)
        self.assertIsNone(
            decision.assess(self.repository, approved, "external-workstream", "ACME-Q02")
        )
        data["schema_version"] = 1
        location.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(TaskSelectionError):
            OperatorApprovalFile(self.repository, location, git)

    def test_approval_file_is_git_pinned_and_private(self) -> None:
        location = self.private / "approval.json"
        data: dict[str, object] = {
            "schema_version": 2,
            "repository": str(self.repository.resolve()),
            "base_branch": "feature/example",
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
        authorization = decision.assess(
            self.repository, StableGit().inspect(self.repository), "mvp-01-task-loop", "MVP01-T09"
        )
        self.assertIsNotNone(authorization)
        if authorization is not None:
            self.assertEqual("MVP01-T09", authorization.task_id)
        os.chmod(location, 0o644)
        with self.assertRaises(TaskSelectionError):
            OperatorApprovalFile(self.repository, location, StableGit())


class FixturePilotGit:
    """Return a pinned clean revision without contacting the actual repository."""

    def __init__(self) -> None:
        self.clean = True
        self.head = BASE

    def inspect(self, repository: Path) -> GitSnapshot:
        return GitSnapshot(self.head, "feature/example", self.clean)


class FixturePilotPreflight(PilotSecurityPreflight):
    """Simulate a separately trusted host verifier only in offline tests."""

    def inspect(self, request: PilotSecurityRequest) -> PilotSecurityResult:
        return PilotSecurityResult(RunStatus.COMPLETED, "FIXTURE_VERIFIED")


class CountingPilotChanges(FakeChangeValidator):
    def __init__(self, path: str = PATH) -> None:
        self.calls = 0
        self.path = path

    def validate(self, context: ContextBundle, reply: ModelReply) -> ChangeSet:
        self.calls += 1
        change = FakeChangeValidator().validate(context, reply).files[0]
        return ChangeSet(context.base_commit, (replace(change, path=self.path),))


class CountingPilotHandoff(FakeHandoff):
    def __init__(self) -> None:
        self.calls = 0

    def produce(self, request: HandoffRequest) -> HandoffResult:
        self.calls += 1
        return FakeHandoff().produce(request)


class PilotProposalReviewTests(TestCase):
    """Deferred MVP02-LP-T03 scenarios; no CLI, process or Git mutation."""

    def setUp(self) -> None:
        from sddorchestrator.mo_models.api import (
            ExecutionMode,
            ExecutorSelectionRequest,
            PilotCaptureStatus,
            PilotTransportObservation,
            TokenUsage,
        )
        from sddorchestrator.mo_orchestration.api import PilotProposalReviewRequest
        from sddorchestrator.mo_sdd.api import TaskAuthorization

        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repository = Path(tmp.name) / "source"
        self.repository.mkdir()
        self.destination = Path(tmp.name) / "candidate.zip"
        task = replace(
            FakeSelection(self.repository).task,
            task_id="MVP02-LP-T03",
            workstream_id="mvp-02-codex-live-pilot",
            dependencies=("MVP02-LP-T01", "MVP02-LP-T02"),
        )
        bundle = replace(
            FakeContext().build(self.repository, ContextRequest(task)),
            change_paths=(PATH,),
        )
        bundle = replace(bundle, manifest_sha256=bundle_manifest_sha256(bundle))
        authorization = TaskAuthorization(
            task.workstream_id,
            task.task_id,
            True,
            True,
            frozenset(task.dependencies),
            bundle.repository.resolve(),
            task.base_commit,
            task.branch,
        )
        security = PilotSecurityRequest(
            ExecutorSelectionRequest(
                "codex_cli",
                ExecutionMode.ISOLATED_AGENT,
                ModelRequest(bundle, "fixture-model"),
                task,
                authorization,
            ),
            "c" * 64,
        )
        usage = TokenUsage(120, 15, 20, "reported")
        capture = PilotTransportObservation(
            PilotCaptureStatus.COMPLETED,
            event_count=3,
            terminal_event="turn.completed",
            usage=usage,
        )
        candidate = ModelResult(
            RunStatus.COMPLETED,
            "codex-cli",
            "fixture-model",
            ModelReply(ReplyKind.PATCH, '{"changes":[]}', BASE),
            usage,
        )
        self.request = PilotProposalReviewRequest(
            security,
            capture,
            candidate,
            self.repository,
            bundle.manifest_sha256,
            (PATH,),
            self.destination,
            "Review fixture changes\n\nDo not apply them.",
        )
        self.git = FixturePilotGit()
        self.changes = CountingPilotChanges()
        self.handoffs = CountingPilotHandoff()
        self.native_tasks = FakeSelection(self.repository)
        self.native_tasks.task = task
        self.native_transport = Mock()
        self.native_transport.execute.return_value = PilotNativeTransportResult(
            replace(capture, event_count=4), candidate
        )
        native_security = replace(
            security,
            selection=replace(security.selection, mode=ExecutionMode.NATIVE_PROPOSAL_AGENT),
            native_evidence=PilotNativeProtectionEvidence(
                issuer="fixture",
                policy_id="fixture",
                policy_sha256="d" * 64,
                workspace_sha256=security.workspace_sha256,
                context_manifest_sha256=bundle.manifest_sha256,
                base_commit=BASE,
                installation_fingerprint="e" * 64,
                evidence_sha256="f" * 64,
                observed_at_utc="2026-11-30T00:00:00+00:00",
                expires_at_utc="2026-11-30T00:00:30+00:00",
            ),
        )
        self.native_request = PilotNativeReviewRequest(
            PilotTransportRequest(native_security),
            self.repository,
            bundle.manifest_sha256,
            (PATH,),
            self.destination,
            self.request.commit_message,
        )

    def _native_reviewer(self, *, allow_fixture: bool = False) -> PilotProposalReviewer:
        return PilotProposalReviewer(
            self.git,
            self.changes,
            self.handoffs,
            preflight=FixturePilotPreflight() if allow_fixture else None,
            native_tasks=self.native_tasks,
            native_transport=self.native_transport,
        )

    def _reviewer(self, *, allow_fixture: bool = False) -> PilotProposalReviewer:
        return PilotProposalReviewer(
            self.git,
            self.changes,
            self.handoffs,
            preflight=FixturePilotPreflight() if allow_fixture else None,
        )

    def test_default_security_gate_blocks_before_validation_and_handoff(self) -> None:
        observed = self._reviewer().review(self.request)
        self.assertEqual(LoopStatus.BLOCKED, observed.status)
        self.assertEqual("PILOT_ISOLATION_UNVERIFIED", observed.error_code)
        self.assertEqual(0, self.changes.calls)
        self.assertEqual(0, self.handoffs.calls)
        self.assertFalse(self.destination.exists())

    def test_offline_trusted_fixture_candidate_enters_review_only(self) -> None:
        observed = self._reviewer(allow_fixture=True).review(self.request)
        self.assertEqual(LoopStatus.REVIEW_REQUIRED, observed.status)
        self.assertEqual((PATH,), observed.changed_paths)
        self.assertIsNotNone(observed.handoff)
        self.assertEqual(1, self.changes.calls)
        self.assertEqual(1, self.handoffs.calls)
        self.assertEqual([], list(self.repository.iterdir()))

    def test_canonical_handoff_destination_accepts_parent_alias(self) -> None:
        """Match the verified destination when its parent has a filesystem alias."""
        alias = self.destination.parent / "output-alias"
        try:
            alias.symlink_to(self.destination.parent, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Directory symlinks unavailable: {exc}")
        aliased = alias / self.destination.name

        class NormalizingHandoff(FakeHandoff):
            def produce(self, request: HandoffRequest) -> HandoffResult:
                result = super().produce(request)
                return replace(result, destination=request.destination.resolve(strict=False))

        reviewer = PilotProposalReviewer(
            self.git,
            self.changes,
            NormalizingHandoff(),
            preflight=FixturePilotPreflight(),
        )
        observed = reviewer.review(replace(self.request, destination=aliased))
        self.assertEqual(LoopStatus.REVIEW_REQUIRED, observed.status)
        self.assertEqual((PATH,), observed.changed_paths)
        self.assertIsNotNone(observed.handoff)
        if observed.handoff is not None:
            self.assertEqual(self.destination.resolve(), observed.handoff.destination)

    def test_raw_handoff_destination_accepts_parent_alias(self) -> None:
        """An injected handoff may preserve the caller's equivalent path spelling."""
        alias = self.destination.parent / "raw-output-alias"
        try:
            alias.symlink_to(self.destination.parent, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Directory symlinks unavailable: {exc}")
        aliased = alias / self.destination.name
        observed = self._reviewer(allow_fixture=True).review(
            replace(self.request, destination=aliased)
        )
        self.assertEqual(LoopStatus.REVIEW_REQUIRED, observed.status, observed.error_code)
        self.assertEqual((PATH,), observed.changed_paths)
        self.assertIsNotNone(observed.handoff)
        if observed.handoff is not None:
            self.assertEqual(aliased, observed.handoff.destination)
        self.assertEqual(1, self.handoffs.calls)

    def test_handoff_with_different_destination_stays_unknown(self) -> None:
        """Canonical path equivalence must not accept a different output target."""

        class MisdirectedHandoff(FakeHandoff):
            def produce(self, request: HandoffRequest) -> HandoffResult:
                result = super().produce(request)
                return replace(result, destination=request.destination.parent / "wrong.zip")

        reviewer = PilotProposalReviewer(
            self.git,
            self.changes,
            MisdirectedHandoff(),
            preflight=FixturePilotPreflight(),
        )
        observed = reviewer.review(self.request)
        self.assertEqual(LoopStatus.UNKNOWN, observed.status)
        self.assertEqual("PILOT_REVIEW_HANDOFF_UNVERIFIED", observed.error_code)

    def test_source_drift_during_publication_is_unknown(self) -> None:
        git = self.git

        class DriftingHandoff(FakeHandoff):
            def produce(self, request: HandoffRequest) -> HandoffResult:
                result = super().produce(request)
                git.clean = False
                return result

        reviewer = PilotProposalReviewer(
            git, self.changes, DriftingHandoff(), preflight=FixturePilotPreflight()
        )
        observed = reviewer.review(self.request)
        self.assertEqual(LoopStatus.UNKNOWN, observed.status)
        self.assertEqual("PILOT_REVIEW_SOURCE_DRIFT", observed.error_code)
        self.assertIsNone(observed.handoff)

    def test_task_and_manifest_rebinding_blocks_before_review(self) -> None:
        changed_context = replace(
            self.request.security.selection.model_request.context,
            manifest_sha256="f" * 64,
        )
        selection = replace(
            self.request.security.selection,
            model_request=replace(
                self.request.security.selection.model_request, context=changed_context
            ),
        )
        security = replace(self.request.security, selection=selection)
        observed = self._reviewer(allow_fixture=True).review(
            replace(self.request, security=security)
        )
        self.assertEqual("PILOT_REVIEW_TASK_MISMATCH", observed.error_code)
        self.assertEqual(0, self.changes.calls)
        self.assertEqual(0, self.handoffs.calls)

    def test_unapproved_change_path_rejected_before_handoff(self) -> None:
        self.changes.path = "docs/specs/STATE.json"
        observed = self._reviewer(allow_fixture=True).review(self.request)
        self.assertEqual("PILOT_REVIEW_CHANGES_OUT_OF_SCOPE", observed.error_code)
        self.assertEqual(1, self.changes.calls)
        self.assertEqual(0, self.handoffs.calls)

    def test_source_drift_and_uncertain_transport_never_publish(self) -> None:
        from sddorchestrator.mo_models.api import PilotCaptureStatus

        self.git.clean = False
        observed = self._reviewer(allow_fixture=True).review(self.request)
        self.assertEqual("PILOT_REVIEW_SOURCE_DRIFT", observed.error_code)
        self.git.clean = True
        unknown = replace(self.request.transport, status=PilotCaptureStatus.UNKNOWN)
        observed = self._reviewer(allow_fixture=True).review(
            replace(self.request, transport=unknown)
        )
        self.assertEqual(LoopStatus.UNKNOWN, observed.status)
        self.assertEqual(0, self.changes.calls)
        self.assertEqual(0, self.handoffs.calls)

    def test_destination_inside_source_is_never_handed_off(self) -> None:
        changed = replace(self.request, destination=self.repository / "inside.zip")
        observed = self._reviewer(allow_fixture=True).review(changed)
        self.assertEqual("PILOT_REVIEW_DESTINATION_UNSAFE", observed.error_code)
        self.assertEqual(0, self.changes.calls)
        self.assertEqual(0, self.handoffs.calls)

    def test_completed_candidate_with_excess_output_is_not_reviewed(self) -> None:
        candidate = replace(
            self.request.candidate, reply=ModelReply(ReplyKind.PATCH, "x" * 65537, BASE)
        )
        observed = self._reviewer(allow_fixture=True).review(
            replace(self.request, candidate=candidate)
        )
        self.assertEqual(LoopStatus.FAILED, observed.status)
        self.assertEqual("PILOT_REVIEW_CANDIDATE_UNVERIFIED", observed.error_code)
        self.assertEqual(0, self.changes.calls)
        self.assertEqual(0, self.handoffs.calls)

    def test_native_approved_manifest_must_match_actual_fragments(self) -> None:
        request = self.native_request
        selection = request.security.selection
        bundle = selection.model_request.context
        content = "replacement"
        altered = replace(
            bundle,
            files=(
                replace(
                    bundle.files[0],
                    content=content,
                    sha256=hashlib.sha256(content.encode()).hexdigest(),
                ),
            ),
        )
        security = replace(
            request.security,
            selection=replace(
                selection,
                model_request=replace(selection.model_request, context=altered),
            ),
        )
        observed = self._native_reviewer(allow_fixture=True).review_native_fixture(
            replace(request, transport=replace(request.transport, security=security))
        )
        self.assertEqual("PILOT_REVIEW_TASK_MISMATCH", observed.error_code)
        self.assertEqual(0, self.changes.calls)

    def test_native_default_preflight_prevents_dispatch(self) -> None:
        observed = self._native_reviewer().review_native_fixture(self.native_request)
        self.assertEqual(LoopStatus.BLOCKED, observed.status)
        self.assertEqual("PILOT_POLICY_NOT_APPROVED", observed.error_code)
        self.native_transport.execute.assert_not_called()
        self.assertEqual(0, self.changes.calls)
        self.assertEqual(0, self.handoffs.calls)

    def test_native_fixture_review_uses_exact_pinned_request_once(self) -> None:
        observed = self._native_reviewer(allow_fixture=True).review_native_fixture(
            self.native_request
        )
        self.assertEqual(LoopStatus.REVIEW_REQUIRED, observed.status, observed.error_code)
        self.native_transport.execute.assert_called_once_with(self.native_request.transport)
        self.assertEqual((PATH,), observed.changed_paths)
        self.assertEqual(1, self.changes.calls)
        self.assertEqual(1, self.handoffs.calls)
        self.assertEqual([], list(self.repository.iterdir()))

    def test_native_rejects_detached_candidate_and_scope_rebinding(self) -> None:
        reviewer = self._native_reviewer(allow_fixture=True)
        detached = replace(self.request, security=self.native_request.security)
        self.assertEqual(LoopStatus.BLOCKED, reviewer.review(detached).status)
        for changed in (
            replace(self.native_request, expected_manifest_sha256="0" * 64),
            replace(self.native_request, approved_change_paths=("other.py",)),
            replace(self.native_request, destination=self.repository / "inside.zip"),
        ):
            with self.subTest(changed=changed.destination):
                self.assertEqual(LoopStatus.BLOCKED, reviewer.review_native_fixture(changed).status)
        self.native_transport.execute.assert_not_called()
        self.assertEqual(0, self.changes.calls)
        self.assertEqual(0, self.handoffs.calls)

    def test_native_requires_independent_task_and_matching_workspace(self) -> None:
        reviewer = self._native_reviewer(allow_fixture=True)
        original = self.native_tasks.task
        self.native_tasks.task = replace(original, plan_text="Different plan")
        observed = reviewer.review_native_fixture(self.native_request)
        self.assertEqual("PILOT_REVIEW_TASK_MISMATCH", observed.error_code)
        self.native_tasks.task = original
        security = replace(self.native_request.security, workspace_sha256="0" * 64)
        changed = replace(
            self.native_request, transport=replace(self.native_request.transport, security=security)
        )
        observed = reviewer.review_native_fixture(changed)
        self.assertEqual("PILOT_NATIVE_REVIEW_EVIDENCE_MISMATCH", observed.error_code)
        self.native_transport.execute.assert_not_called()
        self.assertEqual(0, self.handoffs.calls)

    def test_native_post_transport_source_drift_prevents_review(self) -> None:
        def drift(request: PilotTransportRequest) -> PilotNativeTransportResult:
            self.git.clean = False
            return PilotNativeTransportResult(
                replace(self.request.transport, event_count=4), self.request.candidate
            )

        self.native_transport.execute.side_effect = drift
        observed = self._native_reviewer(allow_fixture=True).review_native_fixture(
            self.native_request
        )
        self.assertEqual(LoopStatus.UNKNOWN, observed.status)
        self.assertEqual("PILOT_REVIEW_SOURCE_DRIFT", observed.error_code)
        self.assertEqual(0, self.changes.calls)
        self.assertEqual(0, self.handoffs.calls)

    def test_native_transport_failure_or_missing_candidate_prevents_handoff(self) -> None:
        from sddorchestrator.mo_models.api import PilotCaptureStatus

        reviewer = self._native_reviewer(allow_fixture=True)
        for capture_status, expected in (
            (PilotCaptureStatus.UNKNOWN, LoopStatus.UNKNOWN),
            (PilotCaptureStatus.BLOCKED, LoopStatus.BLOCKED),
            (PilotCaptureStatus.TIMED_OUT, LoopStatus.FAILED),
            (PilotCaptureStatus.CANCELLED, LoopStatus.FAILED),
            (PilotCaptureStatus.COMPLETED, LoopStatus.FAILED),
        ):
            with self.subTest(status=capture_status):
                self.native_transport.execute.return_value = PilotNativeTransportResult(
                    replace(self.request.transport, status=capture_status, event_count=4)
                )
                observed = reviewer.review_native_fixture(self.native_request)
                self.assertEqual(expected, observed.status)
        self.assertEqual(0, self.changes.calls)
        self.assertEqual(0, self.handoffs.calls)

    def test_native_validated_scope_cannot_expand(self) -> None:
        self.changes.path = "docs/specs/STATE.json"
        observed = self._native_reviewer(allow_fixture=True).review_native_fixture(
            self.native_request
        )
        self.assertEqual("PILOT_REVIEW_CHANGES_OUT_OF_SCOPE", observed.error_code)
        self.assertEqual(0, self.handoffs.calls)
