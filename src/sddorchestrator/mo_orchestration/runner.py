"""Deterministic one-task composition with bounded model and external operations."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sddorchestrator.mo_apatch.api import (
    ApatchClientProtocol,
    LocalWorkflowRequest,
    StepResult,
)
from sddorchestrator.mo_changes.api import (
    ChangeSetValidatorProtocol,
    ChangeValidationError,
)
from sddorchestrator.mo_context.api import (
    ContextBuilderProtocol,
    ContextBundle,
    ContextError,
    ContextRequest,
    ManualContextExporterProtocol,
    bundle_manifest_sha256,
    require_disclosure,
)
from sddorchestrator.mo_handoff.api import (
    HandoffError,
    HandoffObservationError,
    HandoffProducerProtocol,
    HandoffResult,
    review_candidate,
)
from sddorchestrator.mo_models.api import (
    ModelExecutorProtocol,
    ModelRequest,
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
from sddorchestrator.mo_orchestration.lock import exclusive_run_lock
from sddorchestrator.mo_orchestration.states import (
    ReviewGateError,
    confirmed_operation,
    context_matches,
    invoke_model,
    requested_paths,
    require_completed_reply,
    require_context_extension,
    usage_evidence,
)
from sddorchestrator.mo_sdd.api import SelectedTask, TaskSourceProtocol
from sddorchestrator.mo_storage.api import (
    AttemptRecord,
    ChangeJournalEntry,
    OperationIntent,
    RunRecord,
    RunStoreProtocol,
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
        if not context_matches(repository, task, bundle, scope.change_paths):
            raise LoopError("CONTEXT_IDENTITY_INVALID")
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
            record = confirmed_operation(intent, result)
            if record is None:
                return None
            self._store.observe_operation(record)
        except Exception:
            # A durable intent exists; a missing observation cannot establish rollback.
            return None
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

            def recheck() -> None:
                try:
                    if self._contexts.tasks.select(request.repository) == task:
                        return
                except (OSError, ValueError):
                    pass
                raise ReviewGateError("TASK_IDENTITY_CHANGED")

            original_manifest = bundle.manifest_sha256
            extra_paths: tuple[str, ...] = ()
            extra_round = 0
            for attempt in range(1, request.max_model_calls + 1):
                self._store.begin_attempt(AttemptRecord(run_id, attempt, _now()))

                def stop(
                    status: LoopStatus, reason: str, *, dispatched: bool = True
                ) -> TaskRunReport:
                    self._finish(run_id, attempt, status, reason)
                    return TaskRunReport(
                        status,
                        run_id,
                        task.task_id,
                        task.base_commit,
                        original_manifest,
                        model_calls=attempt if dispatched else attempt - 1,
                        error_code=reason,
                    )

                try:
                    require_disclosure(bundle, request.scope.approved_read_paths + extra_paths)
                    if bundle_manifest_sha256(bundle) != bundle.manifest_sha256:
                        raise ContextError("CONTEXT_MANIFEST_INVALID")
                except ContextError as exc:
                    return stop(LoopStatus.BLOCKED, exc.code, dispatched=False)
                model_request = ModelRequest(context=bundle, model=request.model)
                try:
                    result = invoke_model(lambda: self._models.execute(model_request), recheck)
                except ReviewGateError as exc:
                    return stop(LoopStatus.BLOCKED, exc.code, dispatched=False)
                except Exception:
                    return stop(LoopStatus.UNKNOWN, "MODEL_ATTEMPT_UNVERIFIED")
                self._store.record_usage(
                    usage_evidence(run_id, attempt, result.provider, result.model, (result.usage,))
                )
                if result.status != RunStatus.COMPLETED or result.reply is None:
                    status = (
                        LoopStatus.BLOCKED
                        if result.status == RunStatus.BLOCKED
                        else LoopStatus.FAILED
                    )
                    return stop(status, result.error_code or "MODEL_NO_REPLY")
                try:
                    reply = require_completed_reply(
                        result, request.model, task.base_commit, model_request.max_output_bytes
                    )
                except LoopError as exc:
                    return stop(LoopStatus.FAILED, exc.code)
                if reply.kind == ReplyKind.NEEDS_CONTEXT:
                    if (
                        extra_round >= request.max_context_rounds
                        or attempt == request.max_model_calls
                    ):
                        return stop(LoopStatus.BLOCKED, "CONTEXT_BUDGET_EXHAUSTED")
                    try:
                        fresh = requested_paths(reply.payload, request.scope.allowed_extra_paths)
                        if set(fresh).issubset(set(extra_paths)):
                            raise LoopError("CONTEXT_ALREADY_PROVIDED")
                        extra_paths = tuple(sorted(set(extra_paths).union(fresh)))
                        extra_round += 1
                        previous = bundle
                        bundle = self._contexts.contexts.build(
                            request.repository,
                            _scope_request(task, request.scope, extra_paths, extra_round),
                        )
                        if not context_matches(
                            request.repository, task, bundle, request.scope.change_paths
                        ):
                            raise LoopError("CONTEXT_IDENTITY_INVALID")
                        require_context_extension(previous, bundle, set(fresh))
                    except (LoopError, ValueError) as exc:
                        code = exc.code if isinstance(exc, LoopError) else "CONTEXT_DENIED"
                        return stop(LoopStatus.BLOCKED, code)
                    self._store.finish_attempt(run_id, attempt, "COMPLETED", _now())
                    continue
                if reply.kind != ReplyKind.PATCH:
                    return stop(LoopStatus.BLOCKED, "MODEL_BLOCKED")
                try:
                    handoff = review_candidate(
                        self._handoffs,
                        bundle,
                        lambda: self._changes.validate(bundle, reply),
                        request.handoff_destination,
                        request.commit_message,
                        recheck=recheck,
                    )
                except HandoffObservationError as exc:
                    return stop(LoopStatus.UNKNOWN, exc.code)
                except ReviewGateError as exc:
                    return stop(LoopStatus.BLOCKED, exc.code)
                except (ChangeValidationError, HandoffError) as exc:
                    return stop(LoopStatus.FAILED, exc.code)
                except Exception:
                    return stop(LoopStatus.UNKNOWN, "CANDIDATE_REVIEW_UNVERIFIED")
                paths = tuple(sorted(handoff.files + handoff.delete_paths))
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
