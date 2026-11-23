"""Deterministic one-task composition with bounded model and external operations."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sddorchestrator.mo_apatch.api import (
    ApatchClientProtocol,
    ApatchError,
    LocalWorkflowRequest,
    StepOutcome,
    StepResult,
)
from sddorchestrator.mo_changes.api import (
    ChangeSetValidatorProtocol,
    ChangeValidationError,
)
from sddorchestrator.mo_context.api import (
    ContextBuilderProtocol,
    ContextBundle,
    ContextRequest,
    ManualContextExporterProtocol,
)
from sddorchestrator.mo_handoff.api import (
    HandoffError,
    HandoffProducerProtocol,
    HandoffRequest,
    HandoffResult,
)
from sddorchestrator.mo_models.api import (
    ModelExecutorProtocol,
    ModelRequest,
    ReplyKind,
    RunStatus,
    TokenUsage,
)
from sddorchestrator.mo_orchestration.api import (
    LoopError,
    LoopStatus,
    TaskContextScope,
    TaskRunReport,
    TaskRunRequest,
)
from sddorchestrator.mo_orchestration.lock import exclusive_run_lock
from sddorchestrator.mo_orchestration.states import requested_paths
from sddorchestrator.mo_sdd.api import SelectedTask, TaskSourceProtocol
from sddorchestrator.mo_storage.api import (
    AttemptRecord,
    ChangeJournalEntry,
    OperationIntent,
    OperationOutcome,
    OperationRecord,
    RunRecord,
    RunStoreProtocol,
    UsageEvidence,
    UsageSource,
)


def _now() -> str:
    """Use an offset-aware clock for durable records."""
    return datetime.now(timezone.utc).isoformat()


def _scope_request(
    task: SelectedTask,
    scope: TaskContextScope,
    extras: tuple[str, ...] = (),
    round_number: int = 0,
) -> ContextRequest:
    return ContextRequest(
        task=task,
        owning_modules=scope.owning_modules,
        dependency_modules=scope.dependency_modules,
        focused_tests=scope.focused_tests,
        change_paths=scope.change_paths,
        allowed_extra_paths=scope.allowed_extra_paths,
        extra_read_paths=extras,
        extra_round=round_number,
        discover_feature_owners=scope.discover_feature_owners,
    )


def _assert_context_identity(
    task: SelectedTask, bundle: ContextBundle, scope: TaskContextScope
) -> None:
    """Reject context builder output that changes the selected task or write scope."""
    if (
        bundle.task_id != task.task_id
        or bundle.base_commit != task.base_commit
        or bundle.branch != task.branch
        or bundle.area != task.area
        or bundle.task_type != task.task_type
        or bundle.run_type != task.run_type
        or bundle.feature_ids != task.feature_ids
        or bundle.change_paths != tuple(sorted(set(scope.change_paths)))
    ):
        raise LoopError("CONTEXT_IDENTITY_INVALID")


class TaskContextService:
    """Share the exact selector and builder between preview and worker execution."""

    def __init__(
        self,
        tasks: TaskSourceProtocol,
        contexts: ContextBuilderProtocol,
        exporter: ManualContextExporterProtocol,
    ) -> None:
        self.tasks = tasks
        self.contexts = contexts
        self.exporter = exporter

    def select_and_build(
        self, repository: Path, scope: TaskContextScope
    ) -> tuple[SelectedTask, ContextBundle]:
        task = self.tasks.select(repository)
        bundle = self.contexts.build(repository, _scope_request(task, scope))
        _assert_context_identity(task, bundle, scope)
        return task, bundle

    def prepare(self, repository: Path, scope: TaskContextScope) -> ContextBundle:
        return self.select_and_build(repository, scope)[1]

    def export(self, repository: Path, scope: TaskContextScope, destination: Path) -> Path:
        return self.exporter.export(self.prepare(repository, scope), destination)


class TaskLoop:
    """One selected SDD task; no implicit model escalation, checks, or remote operations."""

    def __init__(
        self,
        contexts: TaskContextService,
        models: ModelExecutorProtocol,
        changes: ChangeSetValidatorProtocol,
        handoffs: HandoffProducerProtocol,
        store: RunStoreProtocol,
        apatch: ApatchClientProtocol | None = None,
    ) -> None:
        self._contexts = contexts
        self._models = models
        self._changes = changes
        self._handoffs = handoffs
        self._store = store
        self._apatch = apatch

    def _usage(
        self, run_id: str, attempt: int, provider: str, model: str, usage: TokenUsage
    ) -> None:
        measured = usage.source == "reported" and (
            usage.input_tokens is not None or usage.output_tokens is not None
        )
        self._store.record_usage(
            UsageEvidence(
                run_id=run_id,
                attempt=attempt,
                source=UsageSource.MEASURED if measured else UsageSource.UNKNOWN,
                input_tokens=usage.input_tokens if measured else None,
                output_tokens=usage.output_tokens if measured else None,
                cached_input_tokens=usage.cached_input_tokens if measured else None,
                provider=provider or None,
                model=model or None,
            )
        )

    def _step(
        self,
        run_id: str,
        attempt: int,
        sequence: int,
        operation: str,
        request: LocalWorkflowRequest,
    ) -> StepResult | None:
        """Persist intent before a possible effect; unresolved outcomes block replay."""
        if self._apatch is None:
            raise LoopError("APATCH_ADAPTER_UNAVAILABLE")
        intent = OperationIntent(
            run_id=run_id,
            attempt=attempt,
            sequence=sequence,
            operation=operation,
            patch_name=request.handoff.destination.name,
            expected_branch=request.handoff.feature_branch,
            started_at=_now(),
        )
        self._store.record_intent(intent)
        try:
            result = (
                self._apatch.apply_followup(request)
                if operation == "APL"
                else self._apatch.continue_local(request, operation)
            )
        except ApatchError:
            return None
        if (
            result.outcome != StepOutcome.CONFIRMED
            or result.status is None
            or result.exit_code != 0
        ):
            return None
        if result.status.patch != request.handoff.destination.name:
            return None
        self._store.observe_operation(
            OperationRecord(
                intent=intent,
                outcome=OperationOutcome.CONFIRMED,
                exit_code=result.exit_code,
                status_sha256=result.status.output_sha256,
            )
        )
        return result

    def _local_handoff(
        self,
        run_id: str,
        attempt: int,
        request: TaskRunRequest,
        task: SelectedTask,
        handoff: HandoffResult,
    ) -> bool:
        """Only explicit same-branch DEVELOP followups; final CHK remains independent."""
        if task.run_type != "DEVELOP" or not request.previous_patch:
            raise LoopError("APATCH_POLICY_INCOMPLETE")
        external = LocalWorkflowRequest(
            repository=request.repository,
            handoff=handoff,
            previous_patch=request.previous_patch,
            run_type=task.run_type,
            authorize_local_operations=True,
        )
        for sequence, operation in enumerate(("APL", "FMT", "CMT"), start=1):
            if self._step(run_id, attempt, sequence, operation, external) is None:
                return False
        return True

    def run(self, request: TaskRunRequest) -> TaskRunReport:
        if not request.model or not request.model.strip():
            raise LoopError("MODEL_REQUIRED")
        if request.max_model_calls not in {1, 2, 3} or not 0 <= request.max_context_rounds <= 2:
            raise LoopError("ATTEMPT_BUDGET_INVALID")
        if request.authorize_local_apatch and (self._apatch is None or not request.previous_patch):
            raise LoopError("APATCH_AUTHORIZATION_INCOMPLETE")
        with exclusive_run_lock(request.repository, request.runtime_lock):
            task, bundle = self._contexts.select_and_build(request.repository, request.scope)
            if task.run_type != "DEVELOP":
                raise LoopError("ACCEPTANCE_CHECK_GATE_UNAVAILABLE")
            run_id = uuid4().hex
            self._store.start_run(
                RunRecord(
                    run_id=run_id,
                    project_id=bundle.repository.name,
                    task_id=task.task_id,
                    plan_revision=hashlib.sha256(task.plan_text.encode("utf-8")).hexdigest(),
                    base_commit=task.base_commit,
                    branch=task.branch,
                    started_at=_now(),
                )
            )
            original_manifest = bundle.manifest_sha256
            extra_paths: tuple[str, ...] = ()
            extra_round = 0
            for attempt in range(1, request.max_model_calls + 1):
                self._store.begin_attempt(AttemptRecord(run_id, attempt, _now()))
                result = self._models.execute(ModelRequest(context=bundle, model=request.model))
                self._usage(run_id, attempt, result.provider, result.model, result.usage)
                if result.status != RunStatus.COMPLETED or result.reply is None:
                    reason = result.error_code or "MODEL_NO_REPLY"
                    status = (
                        LoopStatus.BLOCKED
                        if result.status == RunStatus.BLOCKED
                        else LoopStatus.FAILED
                    )
                    self._finish(run_id, attempt, status, reason)
                    return TaskRunReport(
                        status,
                        run_id,
                        task.task_id,
                        task.base_commit,
                        original_manifest,
                        model_calls=attempt,
                        error_code=reason,
                    )
                reply = result.reply
                if reply.base_commit != task.base_commit:
                    self._finish(run_id, attempt, LoopStatus.FAILED, "INVALID_REPLY_BASE")
                    return TaskRunReport(
                        LoopStatus.FAILED,
                        run_id,
                        task.task_id,
                        task.base_commit,
                        original_manifest,
                        model_calls=attempt,
                        error_code="INVALID_REPLY_BASE",
                    )
                if reply.kind == ReplyKind.NEEDS_CONTEXT:
                    if (
                        extra_round >= request.max_context_rounds
                        or attempt == request.max_model_calls
                    ):
                        self._finish(
                            run_id, attempt, LoopStatus.BLOCKED, "CONTEXT_BUDGET_EXHAUSTED"
                        )
                        return TaskRunReport(
                            LoopStatus.BLOCKED,
                            run_id,
                            task.task_id,
                            task.base_commit,
                            original_manifest,
                            model_calls=attempt,
                            error_code="CONTEXT_BUDGET_EXHAUSTED",
                        )
                    try:
                        fresh = requested_paths(reply.payload, request.scope.allowed_extra_paths)
                        if set(fresh).issubset(set(extra_paths)):
                            raise LoopError("CONTEXT_ALREADY_PROVIDED")
                        extra_paths = tuple(sorted(set(extra_paths).union(fresh)))
                        extra_round += 1
                        bundle = self._contexts.contexts.build(
                            request.repository,
                            _scope_request(task, request.scope, extra_paths, extra_round),
                        )
                        _assert_context_identity(task, bundle, request.scope)
                    except (LoopError, ValueError) as exc:
                        code = exc.code if isinstance(exc, LoopError) else "CONTEXT_DENIED"
                        self._finish(run_id, attempt, LoopStatus.BLOCKED, code)
                        return TaskRunReport(
                            LoopStatus.BLOCKED,
                            run_id,
                            task.task_id,
                            task.base_commit,
                            original_manifest,
                            model_calls=attempt,
                            error_code=code,
                        )
                    self._store.finish_attempt(run_id, attempt, "COMPLETED", _now())
                    continue
                if reply.kind != ReplyKind.PATCH:
                    self._finish(run_id, attempt, LoopStatus.BLOCKED, "MODEL_BLOCKED")
                    return TaskRunReport(
                        LoopStatus.BLOCKED,
                        run_id,
                        task.task_id,
                        task.base_commit,
                        original_manifest,
                        model_calls=attempt,
                        error_code="MODEL_BLOCKED",
                    )
                try:
                    changes = self._changes.validate(bundle, reply)
                    handoff = self._handoffs.produce(
                        HandoffRequest(
                            context=bundle,
                            changes=changes,
                            destination=request.handoff_destination,
                            commit_message=request.commit_message,
                        )
                    )
                except (ChangeValidationError, HandoffError) as exc:
                    self._finish(run_id, attempt, LoopStatus.FAILED, exc.code)
                    return TaskRunReport(
                        LoopStatus.FAILED,
                        run_id,
                        task.task_id,
                        task.base_commit,
                        original_manifest,
                        model_calls=attempt,
                        error_code=exc.code,
                    )
                paths = tuple(item.path for item in changes.files)
                self._store.append_change(
                    ChangeJournalEntry(
                        run_id=run_id,
                        sequence=attempt,
                        base_commit=task.base_commit,
                        changed_paths=paths,
                        recorded_at=_now(),
                    )
                )
                if request.authorize_local_apatch:
                    if not self._local_handoff(run_id, attempt, request, task, handoff):
                        self._finish(
                            run_id, attempt, LoopStatus.UNKNOWN, "APATCH_EFFECT_UNRESOLVED"
                        )
                        return TaskRunReport(
                            LoopStatus.UNKNOWN,
                            run_id,
                            task.task_id,
                            task.base_commit,
                            original_manifest,
                            str(handoff.destination),
                            handoff.sha256,
                            paths,
                            attempt,
                            "APATCH_EFFECT_UNRESOLVED",
                        )
                self._finish(run_id, attempt, LoopStatus.REVIEW_REQUIRED)
                return TaskRunReport(
                    LoopStatus.REVIEW_REQUIRED,
                    run_id,
                    task.task_id,
                    task.base_commit,
                    original_manifest,
                    str(handoff.destination),
                    handoff.sha256,
                    paths,
                    attempt,
                )
            raise LoopError("ATTEMPT_STATE_INVALID")

    def _finish(
        self, run_id: str, attempt: int, status: LoopStatus, error_code: str | None = None
    ) -> None:
        attempt_status = (
            "COMPLETED"
            if status == LoopStatus.REVIEW_REQUIRED
            else "UNKNOWN"
            if status == LoopStatus.UNKNOWN
            else status.value
        )
        self._store.finish_attempt(run_id, attempt, attempt_status, _now(), error_code)
        self._store.finish_run(run_id, status.value, _now())
