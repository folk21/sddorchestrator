"""Composition root for the bootstrap CLI."""

import re
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path

from sddorchestrator.mo_apatch.api import ApatchError
from sddorchestrator.mo_artifacts.api import ArtifactError
from sddorchestrator.mo_cli.api import (
    BatchCliOptions,
    BatchCliReport,
    BatchCliServiceProtocol,
    BatchCliTaskStatus,
)
from sddorchestrator.mo_cli.runner import CliRunner
from sddorchestrator.mo_logging.stderr import StderrJsonSink
from sddorchestrator.mo_models.api import BatchCodexProfileError
from sddorchestrator.mo_orchestration.api import (
    BatchLocalWorkflowProtocol,
    BatchProfileResolverProtocol,
    BatchSessionRequest,
    BatchWorkerProtocol,
    ContextPreparationProtocol,
    LoopError,
)
from sddorchestrator.mo_project.inspector import ProjectInspector
from sddorchestrator.mo_sdd.api import (
    BatchAuthorizationSourceProtocol,
    BatchProgressSourceProtocol,
    GitRevisionReaderProtocol,
    TaskSelectionError,
)
from sddorchestrator.mo_storage.api import (
    BatchTaskAttempt,
    EvidenceError,
    OperationOutcome,
)
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore


def _context_service(repository: Path, approval_file: Path) -> ContextPreparationProtocol:
    """Wire a trusted read-only selector lazily; doctor needs no SDD dependencies."""
    from sddorchestrator.mo_context.builder import ContextBuilder
    from sddorchestrator.mo_context.exporter import ManualContextExporter
    from sddorchestrator.mo_orchestration.approval import OperatorApprovalFile
    from sddorchestrator.mo_orchestration.runner import TaskContextService
    from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader, TaskSelector

    git = LocalGitRevisionReader()
    approvals = OperatorApprovalFile(repository, approval_file, git)
    return TaskContextService(
        TaskSelector(approvals, git), ContextBuilder(git), ManualContextExporter()
    )


def _safe_code(code: str | None) -> str | None:
    if code is None:
        return None
    return code if re.fullmatch(r"[A-Z][A-Z0-9_]{1,79}", code) else "BATCH_DETAIL_UNAVAILABLE"


def _journal_report(
    repository: Path,
    store: SqliteRunStore,
    session_id: str,
    *,
    create_report: bool = False,
    observed_status: str | None = None,
    observed_error: str | None = None,
) -> BatchCliReport:
    from sddorchestrator.mo_storage.batch import (
        read_batch_terminal_report,
        write_batch_terminal_report,
    )

    session = store.get_batch_session(session_id)
    if session is None or session.project_id != repository.name:
        raise EvidenceError("BATCH_SESSION_NOT_FOUND")
    attempts = store.list_batch_attempts(session_id)
    latest_by_index: dict[int, BatchTaskAttempt] = {}
    for attempt in attempts:
        latest_by_index[attempt.task_index] = attempt
    tasks: list[BatchCliTaskStatus] = []
    pending = False
    for attempt in latest_by_index.values():
        check = "NOT_RUN"
        commit = "NOT_RUN"
        for sequence in range(1, 6):
            operation = store.get_operation(attempt.run_id, attempt.attempt, sequence)
            if operation is None:
                continue
            if operation.outcome in {OperationOutcome.UNKNOWN, OperationOutcome.INTERRUPTED}:
                pending = True
            if operation.intent.operation == "CHK":
                check = operation.outcome.value
            elif operation.intent.operation == "CMT":
                commit = operation.outcome.value
        tasks.append(
            BatchCliTaskStatus(
                task_id=attempt.task_id,
                attempts=attempt.attempt,
                status=attempt.status,
                check=check,
                commit=commit,
                remaining_retries=max(0, session.max_retries - (attempt.attempt - 1)),
            )
        )
    latest = attempts[-1] if attempts else None
    error = observed_error
    if error is None and latest is not None:
        stops = tuple(
            event
            for event in store.list_events(latest.run_id)
            if event.event == "BATCH_SESSION_STOP"
        )
        error = stops[-1].error_code if stops else latest.error_code
    status = observed_status or session.status
    if pending:
        status = "UNKNOWN"
        error = "BATCH_EFFECT_UNCONFIRMED"
    report_path: str | None = None
    report_error: str | None = None
    if session.status != "RUNNING":
        try:
            writer = write_batch_terminal_report if create_report else read_batch_terminal_report
            report_path = str(writer(repository, store, session_id))
        except EvidenceError as exc:
            report_error = _safe_code(exc.code)
        except OSError:
            report_error = "BATCH_REPORT_UNAVAILABLE"
    return BatchCliReport(
        status=status,
        error_code=_safe_code(error),
        session_id=session.session_id,
        current_task=latest.task_id
        if latest is not None and latest.status != "COMMITTED"
        else None,
        attempted_tasks=len(tasks),
        committed_tasks=session.cursor,
        remaining_tasks=session.max_tasks - session.cursor,
        retry_limit=session.max_retries,
        tasks=tuple(tasks),
        report_path=report_path,
        report_error=report_error,
    )


class BatchCliService:
    """Default refusal and read-only status; an approved host may inject a runtime."""

    def __init__(
        self,
        run_session: Callable[[Path, BatchCliOptions], BatchCliReport] | None = None,
        git: GitRevisionReaderProtocol | None = None,
    ) -> None:
        self._run_session = run_session
        self._git = git

    def execute(self, repository: Path, options: BatchCliOptions) -> BatchCliReport:
        try:
            root = repository.resolve(strict=True)
            if root != repository or not root.is_dir():
                raise LoopError("BATCH_REPOSITORY_INVALID")
            if options.mode == "run" and self._run_session is None:
                # No authenticated grant, live isolation verifier or initial-branch adapter.
                return BatchCliReport(
                    "BLOCKED",
                    "BATCH_LIVE_EXECUTION_UNAVAILABLE",
                    session_id=options.session_id,
                    remaining_tasks=options.iterations,
                    retry_limit=options.retry_on_fail,
                )
            from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader
            from sddorchestrator.mo_storage.batch import batch_runtime_paths

            git = self._git if self._git is not None else LocalGitRevisionReader()
            git.inspect(root)
            if options.mode == "preview":
                return BatchCliReport(
                    "BLOCKED",
                    "BATCH_PREVIEW_ONLY",
                    remaining_tasks=options.iterations,
                    retry_limit=options.retry_on_fail,
                )
            if options.mode == "status" and options.session_id is not None:
                paths = batch_runtime_paths(root, create=False)
                store = SqliteRunStore(paths.database, read_only=True)
                try:
                    return _journal_report(root, store, options.session_id)
                finally:
                    store.close()
            if options.mode == "run" and self._run_session is not None:
                return self._run_session(root, options)
            raise LoopError("BATCH_CLI_ARGUMENT_INVALID")
        except ImportError:
            return BatchCliReport("BLOCKED", "BATCH_DEPENDENCIES_UNAVAILABLE")
        except (
            LoopError,
            TaskSelectionError,
            EvidenceError,
            BatchCodexProfileError,
            ArtifactError,
            ApatchError,
        ) as exc:
            return BatchCliReport("BLOCKED", _safe_code(exc.code), session_id=options.session_id)
        except Exception:
            # A failed read or persistence operation cannot establish an external outcome.
            return BatchCliReport(
                "UNKNOWN", "BATCH_RUNTIME_UNAVAILABLE", session_id=options.session_id
            )


def _match_cli_request(
    repository: Path, options: BatchCliOptions, request: BatchSessionRequest
) -> None:
    if (
        request.repository != repository
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", request.session_id)
        or (options.session_id is not None and options.session_id != request.session_id)
        or request.iterations != options.iterations
        or request.retry_on_fail != options.retry_on_fail
        or request.executor != options.executor
        or request.work_model != options.work_model
        or request.retry_model != options.retry_model
        or request.max_context_rounds != options.max_context_rounds
        or request.max_archive_bytes != options.max_archive_bytes
        or request.max_session_model_calls != options.max_session_model_calls
        or request.max_session_seconds != options.max_session_seconds
    ):
        raise LoopError("BATCH_CLI_REQUEST_MISMATCH")


def compose_batch_cli_service(
    *,
    request_factory: Callable[[Path, BatchCliOptions], BatchSessionRequest],
    authorization: BatchAuthorizationSourceProtocol,
    progress: BatchProgressSourceProtocol,
    local: BatchLocalWorkflowProtocol,
    worker: BatchWorkerProtocol,
    profiles: BatchProfileResolverProtocol | None = None,
) -> BatchCliServiceProtocol:
    """Wire T01-T07 for an independently approved host, not the default launcher.

    The host must supply authenticated grants, verified progress and independently
    contained worker/local adapters. CLI input cannot register these collaborators.
    """
    from sddorchestrator.mo_artifacts.local_store import LocalArtifactStore
    from sddorchestrator.mo_changes.normalize import BatchCandidateNormalizer
    from sddorchestrator.mo_changes.source import LocalGitIndexReader
    from sddorchestrator.mo_changes.validate import ChangeSetValidator
    from sddorchestrator.mo_context.archive import (
        BatchContextArchiveBuilder,
        parse_context_extension,
    )
    from sddorchestrator.mo_handoff.batch import BatchCandidateHandoff
    from sddorchestrator.mo_handoff.zip_producer import ChangeSetZipProducer
    from sddorchestrator.mo_models.batch_codex import (
        CodexBatchProfileResolver,
        prepare_batch_codex_request,
    )
    from sddorchestrator.mo_orchestration.batch import BatchCoordinator
    from sddorchestrator.mo_sdd.batch import BatchTaskSelector
    from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader
    from sddorchestrator.mo_storage.batch import BatchDiagnosticWriter, batch_runtime_paths

    git = LocalGitRevisionReader()
    index = LocalGitIndexReader()
    resolver = profiles if profiles is not None else CodexBatchProfileResolver()

    def run_session(repository: Path, options: BatchCliOptions) -> BatchCliReport:
        request = request_factory(repository, options)
        _match_cli_request(repository, options, request)
        grant = request.authorization
        snapshot = git.inspect(repository)
        current = authorization.assess(repository, snapshot, grant.workstream_id)
        if (
            grant.repository != repository.resolve()
            or current != replace(grant, source_commit=snapshot.head, source_branch=snapshot.branch)
            or not grant.requirements_approved
            or not grant.implementation_authorized
            or not grant.per_task_checks_authorized
        ):
            raise LoopError("BATCH_AUTHORIZATION_CHANGED")
        # A requested resume may not silently create an unrelated journal/session.
        paths = batch_runtime_paths(repository, create=options.session_id is None)
        if options.session_id is not None:
            existing = SqliteRunStore(paths.database, read_only=True)
            try:
                if existing.get_batch_session(request.session_id) is None:
                    raise EvidenceError("BATCH_SESSION_NOT_FOUND")
            finally:
                existing.close()
        store = SqliteRunStore(paths.database)
        try:
            if (
                options.session_id is None
                and store.get_batch_session(request.session_id) is not None
            ):
                raise LoopError("BATCH_SESSION_ID_ALREADY_EXISTS")
            coordinator = BatchCoordinator(
                git=git,
                authorization=authorization,
                tasks=BatchTaskSelector(authorization, progress, git),
                contexts=BatchContextArchiveBuilder(git),
                decode_context=parse_context_extension,
                profiles=resolver,
                prepare_transport=prepare_batch_codex_request,
                worker=worker,
                handoffs=BatchCandidateHandoff(
                    BatchCandidateNormalizer(git, index, ChangeSetValidator(git, index)),
                    ChangeSetZipProducer(git, index),
                ),
                local=local,
                journal=store,
                diagnostics=BatchDiagnosticWriter(store, LocalArtifactStore(paths.artifacts)),
            )
            try:
                result = coordinator.run(request)
                return _journal_report(
                    repository,
                    store,
                    request.session_id,
                    create_report=True,
                    observed_status=result.status,
                    observed_error=result.error_code,
                )
            except Exception:
                # Once the coordinator is entered, never infer that an exception rolled back
                # external effects. The existing journal remains the recovery authority.
                return BatchCliReport(
                    "UNKNOWN", "BATCH_COORDINATOR_RESULT_UNAVAILABLE", session_id=request.session_id
                )
        finally:
            store.close()

    return BatchCliService(run_session, git)


def main(argv: Sequence[str] | None = None) -> int:
    runner = CliRunner(
        inspector=ProjectInspector(),
        events=StderrJsonSink(),
        context_factory=_context_service,
        batch_service=BatchCliService(),
    )
    return runner.run(argv)
