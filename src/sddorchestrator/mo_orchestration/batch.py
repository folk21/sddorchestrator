"""Serial, fail-closed coordination of the existing batch component boundaries."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import cast
from uuid import uuid4

from sddorchestrator.mo_apatch.api import ApatchError, ApatchStatus, StepOutcome
from sddorchestrator.mo_changes.api import CandidateKind, CandidatePayload, ChangeValidationError
from sddorchestrator.mo_context.api import (
    BatchContextArchive,
    BatchContextArchiveBuilderProtocol,
    BatchContextArchiveRequest,
    BatchContextExtension,
    ContextError,
)
from sddorchestrator.mo_handoff.api import (
    BatchHandoffProducerProtocol,
    BatchHandoffRequest,
    HandoffError,
    HandoffResult,
)
from sddorchestrator.mo_models.api import (
    BatchCodexProfile,
    BatchCodexProfileError,
    CapabilityState,
    ModelProtocolError,
    ReplyKind,
    RunStatus,
    TokenUsage,
)
from sddorchestrator.mo_orchestration.api import (
    BatchDiagnosticSinkProtocol,
    BatchJournalProtocol,
    BatchLocalRequest,
    BatchLocalWorkflowProtocol,
    BatchProfileResolverProtocol,
    BatchSessionReport,
    BatchSessionRequest,
    BatchTaskOutcome,
    BatchTaskScope,
    BatchTransportPreparerProtocol,
    BatchWorkerProtocol,
    BatchWorkerRequest,
    LoopError,
)
from sddorchestrator.mo_orchestration.lock import exclusive_run_lock
from sddorchestrator.mo_sdd.api import (
    BatchAuthorizationSourceProtocol,
    BatchSelectedTask,
    BatchTaskSourceProtocol,
    GitRevisionReaderProtocol,
    GitSnapshot,
    TaskSelectionError,
)
from sddorchestrator.mo_storage.api import (
    AttemptRecord,
    BatchDiagnosticSummary,
    BatchSessionRecord,
    BatchTaskAttempt,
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

_LOCAL = frozenset({"STS", "APL", "BRN", "FMT", "CHK", "CMT"})
_REQUIRED = frozenset({"STS", "APL", "CHK", "CMT"})
_MODEL_REPAIR = frozenset(
    {
        "INVALID_MODEL_JSON",
        "INVALID_REPLY_SCHEMA",
        "INVALID_REPLY_KIND",
        "INVALID_REPLY_PAYLOAD",
        "DUPLICATE_JSON_KEY",
    }
)
_CANDIDATE_REPAIR = frozenset(
    {
        "INVALID_JSON",
        "INVALID_SCHEMA",
        "INVALID_ACTION",
        "INVALID_CONTENT",
        "INVALID_REPLACEMENT",
        "NO_CHANGE",
        "DUPLICATE_JSON_KEY",
        "DIFF_INVALID",
        "DIFF_HUNK_MISMATCH",
    }
)
_REPAIR = _MODEL_REPAIR | _CANDIDATE_REPAIR | {"BATCH_APATCH_CHECK_FAILED"}
_DIGEST = re.compile(r"[a-f0-9]{64}\Z")
_SHA = re.compile(r"[a-f0-9]{40}\Z")
_CODE = re.compile(r"[A-Z][A-Z0-9_]{1,79}\Z")
_ISSUE = re.compile(r"(?:[A-Z]{1,4}[0-9]{3,4}|report[A-Za-z]{3,48})\Z")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_default(value: object) -> object:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, frozenset):
        return sorted(cast(frozenset[str], value))
    raise TypeError("Unsupported configuration value")


def _digest(value: object) -> str:
    return _sha(
        json.dumps(value, default=_json_default, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
    )


def _code(value: str | None, default: str) -> str:
    return value if value is not None and _CODE.fullmatch(value) else default


@dataclass(frozen=True)
class _AttemptOutcome:
    status: str
    error: str | None = None
    commit: str | None = None
    status_sha256: str | None = None


class BatchCoordinator:
    """Coordinate one repository under an exclusive lock and an immutable envelope."""

    def __init__(
        self,
        *,
        git: GitRevisionReaderProtocol,
        authorization: BatchAuthorizationSourceProtocol,
        tasks: BatchTaskSourceProtocol,
        contexts: BatchContextArchiveBuilderProtocol,
        decode_context: Callable[[str], BatchContextExtension],
        profiles: BatchProfileResolverProtocol,
        prepare_transport: BatchTransportPreparerProtocol,
        worker: BatchWorkerProtocol,
        handoffs: BatchHandoffProducerProtocol,
        local: BatchLocalWorkflowProtocol,
        journal: BatchJournalProtocol,
        diagnostics: BatchDiagnosticSinkProtocol,
    ) -> None:
        self._git = git
        self._authorization = authorization
        self._tasks = tasks
        self._contexts = contexts
        self._decode_context = decode_context
        self._profiles = profiles
        self._prepare_transport = prepare_transport
        self._worker = worker
        self._handoffs = handoffs
        self._local = local
        self._journal = journal
        self._diagnostics = diagnostics

    def _validate_request(self, request: BatchSessionRequest) -> None:
        grant = request.authorization
        if type(grant.max_iterations) is not int or type(grant.max_retries) is not int:
            raise LoopError("BATCH_AUTHORIZATION_INVALID")
        bounds = (
            (request.iterations, 1, min(32, grant.max_iterations)),
            (request.retry_on_fail, 0, min(8, grant.max_retries)),
            (request.max_context_rounds, 0, 2),
            (request.max_archive_bytes, 1, 2097152),
            (request.max_session_model_calls, 1, 1024),
            (request.max_session_seconds, 1, 86400),
        )
        if any(type(value) is not int or not lo <= value <= hi for value, lo, hi in bounds):
            raise LoopError("BATCH_BUDGET_INVALID")
        if (
            grant.repository != request.repository.resolve()
            or request.executor != "codex"
            or not request.work_model
            or not request.retry_model
            or grant.policy_version != "batch-v1"
            or not grant.requirements_approved
            or not grant.implementation_authorized
            or not grant.per_task_checks_authorized
            or not _REQUIRED <= grant.allowed_operations <= _LOCAL
            or _SHA.fullmatch(grant.source_commit) is None
            or not grant.feature_branch.startswith("feature/")
            or grant.source_branch not in {"main", "master", grant.feature_branch}
            or (
                grant.source_branch != grant.feature_branch
                and "BRN" not in grant.allowed_operations
            )
            or (grant.source_branch == grant.feature_branch) != (request.previous_patch is not None)
        ):
            raise LoopError("BATCH_AUTHORIZATION_INVALID")
        ids = tuple(scope.task_id for scope in request.scopes)
        if not ids or len(set(ids)) != len(ids) or not set(ids) <= grant.permitted_task_ids:
            raise LoopError("BATCH_SCOPE_INVALID")
        root = request.repository
        try:
            safe_paths = (
                root.is_absolute()
                and root == root.resolve(strict=True)
                and root.is_dir()
                and request.handoff_directory.is_absolute()
                and request.handoff_directory == request.handoff_directory.resolve(strict=True)
                and request.handoff_directory.is_dir()
                and not request.handoff_directory.is_relative_to(root)
            )
        except (OSError, RuntimeError) as exc:
            raise LoopError("BATCH_PATH_INVALID") from exc
        if not safe_paths:
            raise LoopError("BATCH_PATH_INVALID")

    def _session(self, request: BatchSessionRequest) -> BatchSessionRecord:
        current = self._journal.get_batch_session(request.session_id)
        config = _digest(asdict(request))
        if current is not None:
            if current.config_sha256 != config:
                raise LoopError("BATCH_SESSION_CONFIG_CHANGED")
            return current
        grant = request.authorization
        self._assert_git(request, GitSnapshot(grant.source_commit, grant.source_branch, True))
        record = BatchSessionRecord(
            session_id=request.session_id,
            project_id=request.repository.name,
            workstream_id=grant.workstream_id,
            source_commit=grant.source_commit,
            feature_branch=grant.feature_branch,
            config_sha256=config,
            max_tasks=request.iterations,
            max_retries=request.retry_on_fail,
            started_at=_now(),
        )
        self._journal.start_batch_session(record)
        return record

    def _current(self, request: BatchSessionRequest) -> BatchSessionRecord:
        record = self._journal.get_batch_session(request.session_id)
        if record is None:
            raise EvidenceError("BATCH_SESSION_NOT_FOUND")
        return record

    def _attempts(self, request: BatchSessionRequest) -> tuple[BatchTaskAttempt, ...]:
        return self._journal.list_batch_attempts(request.session_id)

    def _calls(self, attempts: tuple[BatchTaskAttempt, ...]) -> int:
        return sum(
            event.event == "BATCH_MODEL_CALL"
            for run_id in {attempt.run_id for attempt in attempts}
            for event in self._journal.list_events(run_id)
        )

    def _report(
        self, request: BatchSessionRequest, error: str | None = None, *, waiting: bool = False
    ) -> BatchSessionReport:
        session = self._current(request)
        attempts = self._attempts(request)
        tasks: list[BatchTaskOutcome] = []
        for index in sorted({attempt.task_index for attempt in attempts}):
            group = tuple(attempt for attempt in attempts if attempt.task_index == index)
            tasks.append(BatchTaskOutcome(group[-1].task_id, index, group[-1].status, group))
        if error is None and attempts:
            stops = tuple(
                event
                for event in self._journal.list_events(attempts[-1].run_id)
                if event.event == "BATCH_SESSION_STOP"
            )
            error = stops[-1].error_code if stops else attempts[-1].error_code
        return BatchSessionReport(
            session,
            "BLOCKED" if waiting else session.status,
            tuple(tasks),
            self._calls(attempts),
            error,
        )

    def _close(self, request: BatchSessionRequest, status: str, error: str) -> BatchSessionReport:
        attempts = self._attempts(request)
        if attempts:
            latest = attempts[-1]
            self._journal.append_event(
                EvidenceEvent(
                    latest.run_id, latest.attempt, "BATCH_SESSION_STOP", status, _now(), error
                )
            )
            run = self._journal.get_run(latest.run_id)
            if run is not None and run.status == "RUNNING":
                self._journal.finish_run(run.run_id, status, _now())
        self._journal.close_batch_session(request.session_id, status, _now())
        return self._report(request, error)

    def _time_budget(self, request: BatchSessionRequest) -> None:
        started = datetime.fromisoformat(self._current(request).started_at)
        if (
            not 0
            <= (datetime.now(timezone.utc) - started).total_seconds()
            < request.max_session_seconds
        ):
            raise LoopError("BATCH_SESSION_TIME_EXHAUSTED")

    def _assert_git(self, request: BatchSessionRequest, expected: GitSnapshot) -> None:
        if self._git.inspect(request.repository) != expected:
            raise LoopError("BATCH_SOURCE_DRIFT")

    def _baseline(self, request: BatchSessionRequest, session: BatchSessionRecord) -> GitSnapshot:
        return GitSnapshot(
            session.last_confirmed_commit or session.source_commit,
            session.feature_branch if session.cursor else request.authorization.source_branch,
            True,
        )

    def _assert_authorization(self, request: BatchSessionRequest, baseline: GitSnapshot) -> None:
        initial = request.authorization
        grant = self._authorization.assess(request.repository, baseline, initial.workstream_id)
        if grant != replace(initial, source_commit=baseline.head, source_branch=baseline.branch):
            raise LoopError("BATCH_AUTHORIZATION_CHANGED")

    def _select(self, request: BatchSessionRequest, baseline: GitSnapshot) -> BatchSelectedTask:
        self._assert_git(request, baseline)
        self._assert_authorization(request, baseline)
        selected = self._tasks.select_next(request.repository)
        if (
            selected.source_commit != baseline.head
            or selected.source_branch != baseline.branch
            or selected.workstream_id != request.authorization.workstream_id
            or selected.feature_branch != request.authorization.feature_branch
            or selected.task_id not in request.authorization.permitted_task_ids
            or selected.area != "CODE"
            or selected.run_type != "DEVELOP"
            or selected.task_type != "GEN_CODE"
        ):
            raise LoopError("BATCH_TASK_IDENTITY_INVALID")
        self._assert_git(request, baseline)
        return selected

    def _profile(self, request: BatchSessionRequest, retry: bool) -> BatchCodexProfile:
        resolved = self._profiles.resolve(
            request.profile_policy, work_model=request.work_model, retry_model=request.retry_model
        )
        identity = resolved.identity
        if (
            identity.plugin_id != "codex_cli"
            or identity.verification.state is not CapabilityState.SUPPORTED
            or identity.version != request.profile_policy.executable_version
            or identity.installation_fingerprint != request.profile_policy.installation_fingerprint
            or resolved.work.alias != request.work_model
            or resolved.retry.alias != request.retry_model
            or resolved.work.mode != resolved.retry.mode
            or resolved.work not in request.profile_policy.profiles
            or resolved.retry not in request.profile_policy.profiles
        ):
            raise LoopError("BATCH_PROFILE_CHANGED")
        return resolved.retry if retry else resolved.work

    def _archive(
        self,
        request: BatchSessionRequest,
        task: BatchSelectedTask,
        scope: BatchTaskScope,
        *,
        extension: BatchContextExtension | None = None,
        previous: BatchContextArchive | None = None,
    ) -> BatchContextArchive:
        round_number = 0 if previous is None else previous.extra_round + 1
        archive = self._contexts.build(
            request.repository,
            BatchContextArchiveRequest(
                task=task,
                owning_modules=scope.owning_modules,
                focused_tests=scope.focused_tests,
                change_paths=scope.change_paths,
                allowed_extra_paths=scope.allowed_extra_paths,
                symbol_paths=scope.symbol_paths,
                extension=extension,
                extra_round=round_number,
                previous=previous,
            ),
        )
        bundle = archive.context
        if (
            bundle.repository != request.repository
            or bundle.task_id != task.task_id
            or bundle.base_commit != task.source_commit
            or bundle.branch != task.source_branch
            or bundle.area != task.area
            or bundle.task_type != task.task_type
            or bundle.run_type != task.run_type
            or bundle.change_paths != tuple(sorted(set(scope.change_paths)))
            or archive.extra_round != round_number
            or archive.manifest_sha256 != bundle.manifest_sha256
            or not 0 < len(archive.zip_bytes) <= request.max_archive_bytes
            or archive.sha256 != _sha(archive.zip_bytes)
        ):
            raise LoopError("BATCH_CONTEXT_IDENTITY_INVALID")
        if previous is not None and not (
            {file.path for file in archive.context.files}
            - {file.path for file in previous.context.files}
        ):
            raise LoopError("BATCH_CONTEXT_ALREADY_PROVIDED")
        return archive

    def _operations(self, attempt: BatchTaskAttempt) -> tuple[OperationRecord, ...]:
        records: list[OperationRecord] = []
        for sequence in range(1, 6):
            record = self._journal.get_operation(attempt.run_id, attempt.attempt, sequence)
            if record is not None:
                records.append(record)
        return tuple(records)

    @staticmethod
    def _matches_status(
        status: ApatchStatus | None,
        patch: str,
        branch: str,
        phase: str,
        current_branch: str | None = None,
    ) -> bool:
        return bool(
            status is not None
            and status.patch == patch
            and status.planned_branch == branch
            and status.current_branch == (current_branch or branch)
            and status.actual_branch == branch
            and status.phase == phase
            and status.patch_applied is True
            and not status.conflicts
            and _DIGEST.fullmatch(status.output_sha256)
        )

    def _predecessor(
        self,
        request: BatchSessionRequest,
        session: BatchSessionRecord,
        attempts: tuple[BatchTaskAttempt, ...],
    ) -> str | None:
        patch = request.previous_patch
        if session.cursor:
            prior = next(
                (
                    attempt
                    for attempt in attempts
                    if attempt.task_index == session.cursor and attempt.status == "COMMITTED"
                ),
                None,
            )
            if prior is None:
                raise LoopError("BATCH_CURSOR_UNVERIFIED")
            operations = self._operations(prior)
            commit = next((item for item in operations if item.intent.operation == "CMT"), None)
            if (
                commit is None
                or commit.outcome is not OperationOutcome.CONFIRMED
                or commit.status_sha256 != session.last_status_sha256
            ):
                raise LoopError("BATCH_CURSOR_UNVERIFIED")
            patch = commit.intent.patch_name
        if patch is not None:
            status = self._local.inspect(request.repository, patch)
            if not self._matches_status(status, patch, session.feature_branch, "committed"):
                raise LoopError("BATCH_PREDECESSOR_UNVERIFIED")
        return patch

    def _diagnostic_codes(self, prior: BatchTaskAttempt | None) -> tuple[str, ...]:
        if prior is None or prior.error_code is None or prior.error_code not in _REPAIR:
            return ()
        codes = {prior.error_code}
        for event in self._journal.list_events(prior.run_id):
            if (
                event.attempt == prior.attempt
                and event.event == "BATCH_CHECK_ISSUE"
                and event.error_code
                and _ISSUE.fullmatch(event.error_code)
            ):
                codes.add(event.error_code)
        return tuple(sorted(codes))[:17]

    def _record_usage(
        self, attempt: BatchTaskAttempt, usages: list[TokenUsage], profile: BatchCodexProfile
    ) -> None:
        def total(values: list[int | None]) -> int | None:
            return (
                sum(value for value in values if value is not None)
                if values and all(value is not None for value in values)
                else None
            )

        measured = bool(usages) and all(usage.source == "reported" for usage in usages)
        inputs = total([usage.input_tokens for usage in usages]) if measured else None
        outputs = total([usage.output_tokens for usage in usages]) if measured else None
        cached = total([usage.cached_input_tokens for usage in usages]) if measured else None
        self._journal.record_usage(
            UsageEvidence(
                attempt.run_id,
                attempt.attempt,
                UsageSource.MEASURED
                if inputs is not None or outputs is not None
                else UsageSource.UNKNOWN,
                inputs,
                outputs,
                cached if inputs is not None or outputs is not None else None,
                provider="codex-cli",
                model=profile.model_id,
            )
        )

    def _step(
        self,
        request: BatchSessionRequest,
        attempt: BatchTaskAttempt,
        local: BatchLocalRequest,
        operation: str,
        sequence: int,
        followup: bool,
        before: GitSnapshot,
    ) -> _AttemptOutcome | None:
        self._time_budget(request)
        run = self._journal.get_run(attempt.run_id)
        if run is None:
            raise EvidenceError("BATCH_RUN_IDENTITY_MISMATCH")
        self._assert_authorization(request, GitSnapshot(attempt.source_commit, run.branch, True))
        self._assert_git(request, before)
        if operation not in local.authorized_operations:
            raise LoopError("BATCH_OPERATION_DENIED")
        intent = OperationIntent(
            attempt.run_id,
            attempt.attempt,
            sequence,
            operation,
            local.handoff.destination.name,
            local.handoff.feature_branch,
            _now(),
        )
        self._journal.record_intent(intent)
        try:
            observation = self._local.execute(local, operation, followup=followup)
            result = observation.result
            after = self._git.inspect(request.repository)
            branch = local.handoff.feature_branch
            phase = (
                "committed"
                if operation == "CMT"
                else "verified"
                if operation == "CHK"
                else "patch_applied"
            )
            expected_branch = before.branch if operation == "APL" and not followup else branch
            status_ok = self._matches_status(
                result.status, intent.patch_name, branch, phase, expected_branch
            )
            git_ok = after.branch == expected_branch and (
                after.clean and _SHA.fullmatch(after.head) is not None and after.head != before.head
                if operation == "CMT"
                else not after.clean and after.head == before.head
            )
            if (
                result.operation == operation
                and result.outcome is StepOutcome.CONFIRMED
                and result.exit_code == 0
                and status_ok
                and git_ok
                and result.status is not None
            ):
                self._journal.observe_operation(
                    OperationRecord(
                        intent, OperationOutcome.CONFIRMED, 0, result.status.output_sha256
                    )
                )
                if operation == "CMT":
                    return _AttemptOutcome(
                        "COMMITTED", commit=after.head, status_sha256=result.status.output_sha256
                    )
                return None
            diagnostic = observation.diagnostics
            if (
                operation == "CHK"
                and result.operation == "CHK"
                and result.outcome is not StepOutcome.CONFIRMED
                and result.exit_code is not None
                and result.exit_code > 0
                and diagnostic is not None
                and diagnostic.outcome == "CHECK_FAILED"
                and diagnostic.code == "BATCH_APATCH_CHECK_FAILED"
                and result.status is not None
                and self._matches_status(result.status, intent.patch_name, branch, "patch_applied")
                and diagnostic.status_sha256 == result.status.output_sha256
                and _DIGEST.fullmatch(diagnostic.stdout_sha256) is not None
                and _DIGEST.fullmatch(diagnostic.stderr_sha256) is not None
                and after == GitSnapshot(attempt.source_commit, branch, False)
            ):
                code = (
                    "BATCH_APATCH_CHECK_FAILED"
                    if diagnostic.can_request_correction
                    else "BATCH_CHECK_NOT_FIXABLE"
                )
                self._journal.observe_operation(
                    OperationRecord(
                        intent,
                        OperationOutcome.FAILED,
                        result.exit_code,
                        diagnostic.status_sha256,
                        code,
                    )
                )
                self._diagnostics.save(
                    attempt.session_id,
                    attempt.task_index,
                    attempt.attempt,
                    BatchDiagnosticSummary(
                        "check",
                        code,
                        "CHK",
                        "CHECK_FAILED",
                        _now(),
                        diagnostic.stdout_sha256,
                        diagnostic.stderr_sha256,
                        diagnostic.status_sha256,
                    ),
                )
                for issue in diagnostic.issue_codes[:16]:
                    if _ISSUE.fullmatch(issue):
                        self._journal.append_event(
                            EvidenceEvent(
                                attempt.run_id,
                                attempt.attempt,
                                "BATCH_CHECK_ISSUE",
                                "CHECK_FAILED",
                                _now(),
                                issue,
                            )
                        )
                return _AttemptOutcome("CHECK_FAILED", code)
        except Exception:
            # An intent exists: no exception can establish rollback or permit replay.
            return _AttemptOutcome("UNKNOWN", "BATCH_EXTERNAL_EFFECT_UNKNOWN")
        return _AttemptOutcome("UNKNOWN", "BATCH_EXTERNAL_EFFECT_UNKNOWN")

    def _apply(
        self,
        request: BatchSessionRequest,
        attempt: BatchTaskAttempt,
        handoff: HandoffResult,
        previous_patch: str | None,
        baseline: GitSnapshot,
        scope: BatchTaskScope,
    ) -> _AttemptOutcome:
        local = BatchLocalRequest(
            request.repository,
            handoff,
            previous_patch,
            request.authorization.allowed_operations,
            tuple(sorted(set(scope.change_paths))),
        )
        self._assert_git(request, baseline)
        initial = self._local.plan(local)
        followup = baseline.branch == handoff.feature_branch
        expected = ("APL",) if followup else ("APL", "BRN")
        if (
            initial.status != "READY"
            or initial.operations != expected
            or initial.followup != followup
        ):
            raise LoopError("BATCH_INITIAL_PLAN_BLOCKED")
        sequence = 0
        before = baseline
        for operation in expected:
            sequence += 1
            result = self._step(request, attempt, local, operation, sequence, followup, before)
            if result is not None:
                return result
            before = GitSnapshot(
                baseline.head,
                baseline.branch if operation == "APL" and not followup else handoff.feature_branch,
                False,
            )
            local = replace(local, last_confirmed_operation=operation)
        for allowed in (("FMT", "CHK"), ("CHK",), ("CMT",)):
            if local.last_confirmed_operation == "CHK" and allowed != ("CMT",):
                continue
            if local.last_confirmed_operation != "CHK" and allowed == ("CMT",):
                raise LoopError("BATCH_CHECK_UNVERIFIED")
            plan = self._local.plan(local)
            if (
                plan.status != "READY"
                or not plan.followup
                or len(plan.operations) != 1
                or plan.operations[0] not in allowed
            ):
                raise LoopError("BATCH_CONTINUATION_PLAN_BLOCKED")
            operation = plan.operations[0]
            sequence += 1
            result = self._step(request, attempt, local, operation, sequence, True, before)
            if result is not None:
                return result
            local = replace(local, last_confirmed_operation=operation)
        raise LoopError("BATCH_COMMIT_UNVERIFIED")

    def _execute_attempt(
        self,
        request: BatchSessionRequest,
        task: BatchSelectedTask,
        scope: BatchTaskScope,
        baseline: GitSnapshot,
        archive: BatchContextArchive,
        profile: BatchCodexProfile,
        attempt: BatchTaskAttempt,
        prior: BatchTaskAttempt | None,
        previous_patch: str | None,
        usages: list[TokenUsage],
    ) -> _AttemptOutcome:
        retry = attempt.attempt > 1
        while True:
            self._time_budget(request)
            elapsed = (
                datetime.now(timezone.utc)
                - datetime.fromisoformat(self._current(request).started_at)
            ).total_seconds()
            if elapsed + profile.timeout_seconds > request.max_session_seconds:
                raise LoopError("BATCH_SESSION_TIME_EXHAUSTED")
            if self._calls(self._attempts(request)) >= request.max_session_model_calls:
                raise LoopError("BATCH_MODEL_BUDGET_EXHAUSTED")
            if self._select(request, baseline) != task or self._profile(request, retry) != profile:
                raise LoopError("BATCH_ATTEMPT_IDENTITY_CHANGED")
            transport = self._prepare_transport(archive, profile, role="retry" if retry else "work")
            if (
                transport.archive != archive
                or transport.profile != profile
                or transport.role != ("retry" if retry else "work")
            ):
                raise LoopError("BATCH_TRANSPORT_IDENTITY_INVALID")
            self._journal.append_event(
                EvidenceEvent(
                    attempt.run_id, attempt.attempt, "BATCH_MODEL_CALL", "STARTED", _now()
                )
            )
            try:
                result = self._worker.execute(
                    BatchWorkerRequest(transport, self._diagnostic_codes(prior))
                )
            except ModelProtocolError as exc:
                self._assert_git(request, baseline)
                code = _code(exc.code, "BATCH_MODEL_FAILED")
                return _AttemptOutcome(
                    "FAILED", code if code in _MODEL_REPAIR else "BATCH_MODEL_FAILED"
                )
            if self._select(request, baseline) != task:
                raise LoopError("BATCH_ATTEMPT_IDENTITY_CHANGED")
            if result.provider != "codex-cli" or result.model != profile.model_id:
                raise LoopError("BATCH_MODEL_IDENTITY_INVALID")
            usage = result.usage
            for value, limit in (
                (usage.input_tokens, profile.max_input_tokens),
                (usage.output_tokens, profile.max_output_tokens),
                (usage.cached_input_tokens, profile.max_input_tokens),
            ):
                if value is not None and (type(value) is not int or not 0 <= value <= limit):
                    raise LoopError("BATCH_MODEL_USAGE_INVALID")
            if (
                usage.cached_input_tokens is not None
                and usage.input_tokens is not None
                and usage.cached_input_tokens > usage.input_tokens
            ):
                raise LoopError("BATCH_MODEL_USAGE_INVALID")
            usages.append(usage)
            if result.status is RunStatus.BLOCKED:
                return _AttemptOutcome("BLOCKED", _code(result.error_code, "BATCH_MODEL_BLOCKED"))
            if result.status is RunStatus.TIMED_OUT:
                return _AttemptOutcome("FAILED", "BATCH_MODEL_TIMEOUT")
            if result.status is RunStatus.CANCELLED:
                return _AttemptOutcome("FAILED", "BATCH_MODEL_CANCELLED")
            if result.status is RunStatus.FAILED:
                code = _code(result.error_code, "BATCH_MODEL_FAILED")
                return _AttemptOutcome(
                    "FAILED", code if code in _MODEL_REPAIR else "BATCH_MODEL_FAILED"
                )
            if result.status is not RunStatus.COMPLETED:
                raise LoopError("BATCH_MODEL_STATUS_INVALID")
            reply = result.reply
            if reply is None or reply.base_commit != task.source_commit:
                raise LoopError("BATCH_REPLY_IDENTITY_INVALID")
            if len(reply.payload.encode("utf-8")) > profile.max_output_bytes:
                raise LoopError("BATCH_MODEL_OUTPUT_EXCEEDED")
            if reply.kind is ReplyKind.NEEDS_CONTEXT:
                if archive.extra_round >= request.max_context_rounds:
                    raise LoopError("BATCH_CONTEXT_BUDGET_EXHAUSTED")
                extension = self._decode_context(reply.payload)
                archive = self._archive(request, task, scope, extension=extension, previous=archive)
                continue
            if reply.kind is not ReplyKind.PATCH:
                raise LoopError("BATCH_MODEL_BLOCKED")
            self._time_budget(request)
            destination = request.handoff_directory / f"sddorchestrator-PATCH-{uuid4().hex}.zip"
            try:
                handoff = self._handoffs.produce(
                    BatchHandoffRequest(
                        archive.context,
                        task,
                        CandidatePayload(
                            CandidateKind.STRUCTURED, reply.base_commit, reply.payload
                        ),
                        destination,
                    )
                )
            except ChangeValidationError as exc:
                code = _code(exc.code, "BATCH_CANDIDATE_DENIED")
                return _AttemptOutcome("FAILED" if code in _CANDIDATE_REPAIR else "BLOCKED", code)
            if (
                handoff.destination != destination
                or handoff.base_commit != baseline.head
                or handoff.feature_branch != task.feature_branch
                or _DIGEST.fullmatch(handoff.sha256) is None
                or handoff.size_bytes <= 0
                or not handoff.files
                and not handoff.delete_paths
                or not set(handoff.files + handoff.delete_paths) <= set(scope.change_paths)
            ):
                raise LoopError("BATCH_HANDOFF_IDENTITY_INVALID")
            self._journal.append_change(
                ChangeJournalEntry(
                    attempt.run_id,
                    attempt.attempt,
                    baseline.head,
                    tuple(sorted(set(handoff.files + handoff.delete_paths))),
                    _now(),
                )
            )
            return self._apply(request, attempt, handoff, previous_patch, baseline, scope)

    def _attempt(
        self,
        request: BatchSessionRequest,
        session: BatchSessionRecord,
        task: BatchSelectedTask,
        scope: BatchTaskScope,
        baseline: GitSnapshot,
        prior: BatchTaskAttempt | None,
        previous_patch: str | None,
    ) -> None:
        number = prior.attempt + 1 if prior is not None else 1
        archive = self._archive(request, task, scope)
        profile = self._profile(request, number > 1)
        plan = _sha(task.plan_text.encode("utf-8"))
        if prior is not None and (
            prior.task_id != task.task_id
            or prior.plan_revision != plan
            or prior.context_sha256 != archive.sha256
        ):
            raise LoopError("BATCH_RETRY_IDENTITY_CHANGED")
        run_id = prior.run_id if prior is not None else uuid4().hex
        when = _now()
        if prior is None:
            self._journal.start_run(
                RunRecord(
                    run_id,
                    session.project_id,
                    task.task_id,
                    plan,
                    baseline.head,
                    baseline.branch,
                    when,
                )
            )
        self._journal.begin_attempt(AttemptRecord(run_id, number, when))
        attempt = BatchTaskAttempt(
            session.session_id,
            session.cursor + 1,
            number,
            run_id,
            task.task_id,
            plan,
            baseline.head,
            archive.sha256,
            _digest(asdict(profile)),
            when,
        )
        self._journal.begin_batch_attempt(attempt)
        usages: list[TokenUsage] = []
        try:
            outcome = self._execute_attempt(
                request,
                task,
                scope,
                baseline,
                archive,
                profile,
                attempt,
                prior,
                previous_patch,
                usages,
            )
        except (
            LoopError,
            TaskSelectionError,
            ContextError,
            BatchCodexProfileError,
            HandoffError,
            ApatchError,
            ModelProtocolError,
        ) as exc:
            outcome = _AttemptOutcome("BLOCKED", _code(exc.code, "BATCH_ATTEMPT_BLOCKED"))
        except Exception:
            outcome = _AttemptOutcome("UNKNOWN", "BATCH_ATTEMPT_INTERRUPTED")
        if any(
            item.outcome in {OperationOutcome.UNKNOWN, OperationOutcome.INTERRUPTED}
            for item in self._operations(attempt)
        ):
            outcome = _AttemptOutcome("UNKNOWN", "BATCH_EXTERNAL_EFFECT_UNKNOWN")
        if outcome.status == "FAILED" and outcome.error in _REPAIR:
            kind = "model" if outcome.error in _MODEL_REPAIR else "validation"
            assert outcome.error is not None
            try:
                self._diagnostics.save(
                    attempt.session_id,
                    attempt.task_index,
                    attempt.attempt,
                    BatchDiagnosticSummary(
                        kind,
                        outcome.error,
                        "MODEL" if kind == "model" else "VALIDATE",
                        "FAILED",
                        _now(),
                    ),
                )
            except Exception:
                outcome = _AttemptOutcome("UNKNOWN", "BATCH_DIAGNOSTIC_PERSISTENCE_FAILED")
        self._record_usage(attempt, usages, profile)
        when = _now()
        status = (
            "COMPLETED"
            if outcome.status == "COMMITTED"
            else "FAILED"
            if outcome.status == "CHECK_FAILED"
            else outcome.status
        )
        self._journal.finish_attempt(run_id, number, status, when, outcome.error)
        if outcome.status == "COMMITTED":
            self._journal.finish_run(run_id, "REVIEW_REQUIRED", when)
        self._journal.finish_batch_attempt(
            session.session_id,
            attempt.task_index,
            number,
            outcome.status,
            when,
            error_code=outcome.error,
            resulting_commit=outcome.commit,
            status_sha256=outcome.status_sha256,
        )

    def _resume_interrupted(
        self, request: BatchSessionRequest, attempt: BatchTaskAttempt
    ) -> BatchSessionReport:
        # A crash may have occurred after a side effect but before durable confirmation.
        # STS alone cannot manufacture the missing process evidence.
        patches = {operation.intent.patch_name for operation in self._operations(attempt)}
        for patch in sorted(patches):
            try:
                self._local.inspect(request.repository, patch)
            except Exception:
                pass
        stored = self._journal.get_attempt(attempt.run_id, attempt.attempt)
        if stored is not None and stored.status == "RUNNING":
            self._journal.finish_attempt(
                attempt.run_id, attempt.attempt, "UNKNOWN", _now(), "BATCH_INTERRUPTED_ATTEMPT"
            )
        self._journal.finish_batch_attempt(
            attempt.session_id,
            attempt.task_index,
            attempt.attempt,
            "UNKNOWN",
            _now(),
            error_code="BATCH_INTERRUPTED_ATTEMPT",
        )
        return self._close(request, "UNKNOWN", "BATCH_INTERRUPTED_ATTEMPT")

    def run(self, request: BatchSessionRequest) -> BatchSessionReport:
        self._validate_request(request)
        with exclusive_run_lock(request.repository, request.runtime_lock):
            session = self._session(request)
            while session.status == "RUNNING":
                attempts = self._attempts(request)
                prior = (
                    attempts[-1]
                    if attempts and attempts[-1].task_index == session.cursor + 1
                    else None
                )
                if prior is not None and prior.status == "RUNNING":
                    return self._resume_interrupted(request, prior)
                if prior is not None:
                    if prior.status == "UNKNOWN":
                        return self._close(
                            request, "UNKNOWN", prior.error_code or "BATCH_EFFECT_UNKNOWN"
                        )
                    if prior.status == "BLOCKED":
                        return self._close(
                            request, "BLOCKED", prior.error_code or "BATCH_ATTEMPT_BLOCKED"
                        )
                    if (
                        prior.status not in {"FAILED", "CHECK_FAILED"}
                        or prior.error_code not in _REPAIR
                    ):
                        return self._close(
                            request, "FAILED", prior.error_code or "BATCH_RETRY_DENIED"
                        )
                    if prior.attempt > request.retry_on_fail:
                        return self._close(request, "FAILED", "BATCH_RETRY_EXHAUSTED")
                    if prior.status == "FAILED" and self._operations(prior):
                        return self._close(request, "UNKNOWN", "BATCH_RETRY_EFFECT_UNVERIFIED")
                try:
                    self._time_budget(request)
                    baseline = self._baseline(request, session)
                    if prior is not None and prior.status == "CHECK_FAILED":
                        operations = self._operations(prior)
                        failed = next(
                            (
                                item
                                for item in operations
                                if item.intent.operation == "CHK"
                                and item.outcome is OperationOutcome.FAILED
                            ),
                            None,
                        )
                        if failed is None:
                            raise LoopError("BATCH_CHECK_FAILURE_UNVERIFIED")
                        committed = [item for item in attempts if item.status == "COMMITTED"]
                        predecessor = (
                            request.previous_patch
                            if not committed
                            else next(
                                item.intent.patch_name
                                for item in self._operations(committed[-1])
                                if item.intent.operation == "CMT"
                            )
                        )
                        if self._git.inspect(
                            request.repository
                        ) != baseline or not self._local.correction_ready(
                            request.repository, failed.intent.patch_name, baseline, predecessor
                        ):
                            return self._report(
                                request, "BATCH_CHECK_RECOVERY_REQUIRED", waiting=True
                            )
                    self._assert_git(request, baseline)
                    self._assert_authorization(request, baseline)
                    previous_patch = self._predecessor(request, session, attempts)
                    task = self._select(request, baseline)
                    if any(
                        item.task_id == task.task_id and item.task_index <= session.cursor
                        for item in attempts
                    ):
                        raise LoopError("BATCH_CHECKPOINT_NOT_ADVANCED")
                    scope = next(
                        (item for item in request.scopes if item.task_id == task.task_id), None
                    )
                    if scope is None:
                        raise LoopError("BATCH_SCOPE_MISSING")
                    self._attempt(request, session, task, scope, baseline, prior, previous_patch)
                except (
                    LoopError,
                    TaskSelectionError,
                    ContextError,
                    BatchCodexProfileError,
                    ApatchError,
                ) as exc:
                    return self._close(request, "BLOCKED", _code(exc.code, "BATCH_SESSION_BLOCKED"))
                session = self._current(request)
            return self._report(request)
