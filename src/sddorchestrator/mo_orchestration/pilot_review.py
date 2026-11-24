"""Review an already-observed pilot candidate without invoking an agent or Git."""

from __future__ import annotations

import re

from sddorchestrator.mo_changes.api import (
    ChangeSetValidatorProtocol,
    ChangeValidationError,
)
from sddorchestrator.mo_handoff.api import (
    HandoffError,
    HandoffProducerProtocol,
    HandoffRequest,
)
from sddorchestrator.mo_models.api import (
    ExecutionMode,
    PilotCaptureStatus,
    PilotSecurityInspectorProtocol,
    ReplyKind,
    RunStatus,
    default_pilot_security_inspector,
)
from sddorchestrator.mo_orchestration.api import (
    LoopStatus,
    PilotProposalReviewRequest,
    PilotProposalReviewResult,
)
from sddorchestrator.mo_sdd.api import GitRevisionReaderProtocol, GitSnapshot

_SHA40 = re.compile(r"[0-9a-f]{40}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_FORBIDDEN_FILES = frozenset({"docs/specs/STATE.json", ".git", ".apatch"})
_FORBIDDEN_PREFIXES = (".git/", ".apatch/", ".sddorchestrator-runtime/")


def _blocked(code: str) -> PilotProposalReviewResult:
    return PilotProposalReviewResult(LoopStatus.BLOCKED, error_code=code)


def _failed(code: str) -> PilotProposalReviewResult:
    return PilotProposalReviewResult(LoopStatus.FAILED, error_code=code)


def _matches_task(request: PilotProposalReviewRequest) -> bool:
    """Independently bind review inputs to the same authorized selection."""
    selection = request.security.selection
    context = selection.model_request.context
    task = selection.task
    auth = selection.authorization
    expected = tuple(sorted(set(request.approved_change_paths)))
    return (
        selection.plugin_id == "codex_cli"
        and selection.mode is ExecutionMode.ISOLATED_AGENT
        and auth is not None
        and auth.requirements_approved is True
        and auth.implementation_authorized is True
        and auth.workstream_id == task.workstream_id
        and auth.task_id == task.task_id
        and set(task.dependencies).issubset(auth.verified_dependencies)
        and context.task_id == task.task_id
        and context.base_commit == task.base_commit
        and context.branch == task.branch
        and context.task_type == task.task_type
        and context.area == task.area
        and context.run_type == task.run_type
        and context.feature_ids == task.feature_ids
        and _SHA40.fullmatch(task.base_commit) is not None
        and _SHA256.fullmatch(context.manifest_sha256) is not None
        and context.manifest_sha256 == request.expected_manifest_sha256
        and bool(expected)
        and expected == request.approved_change_paths
        and context.change_paths == expected
        and bool(selection.model_request.model.strip())
    )


def _git_matches(git: GitSnapshot, request: PilotProposalReviewRequest) -> bool:
    selection = request.security.selection
    return (
        git.clean is True
        and git.head == selection.task.base_commit
        and git.branch == selection.task.branch
    )


def _safe_path(path: str, allowed: frozenset[str]) -> bool:
    """A buggy injected validator must not silently widen the edit scope."""
    return (
        path in allowed
        and path not in _FORBIDDEN_FILES
        and not path.startswith(_FORBIDDEN_PREFIXES)
        and not path.startswith("/")
        and all(part not in {"", ".", ".."} for part in path.split("/"))
    )


class PilotProposalReviewer:
    """Review only after a separately trusted security gate confirms eligibility.

    The built-in T01 preflight always refuses. Injecting a different inspector
    requires a separately reviewed and trusted composition root; the model,
    capture bytes and workspace cannot choose it. No live host adapter ships.
    """

    def __init__(
        self,
        git: GitRevisionReaderProtocol,
        changes: ChangeSetValidatorProtocol,
        handoffs: HandoffProducerProtocol,
        *,
        preflight: PilotSecurityInspectorProtocol | None = None,
    ) -> None:
        self._git = git
        self._changes = changes
        self._handoffs = handoffs
        self._preflight = preflight if preflight is not None else default_pilot_security_inspector()

    def review(self, request: PilotProposalReviewRequest) -> PilotProposalReviewResult:
        """Never execute a model, copy an agent tree, modify Git or call apatch."""
        if not _matches_task(request):
            return _blocked("PILOT_REVIEW_TASK_MISMATCH")
        context = request.security.selection.model_request.context
        try:
            repository = request.repository.resolve(strict=True)
            if context.repository.resolve(strict=True) != repository:
                return _blocked("PILOT_REVIEW_REPOSITORY_MISMATCH")
            destination = request.destination.resolve(strict=False)
            if (
                request.destination.is_symlink()
                or destination.is_relative_to(repository)
                or request.destination.exists()
            ):
                return _blocked("PILOT_REVIEW_DESTINATION_UNSAFE")
        except OSError:
            return _blocked("PILOT_REVIEW_PATH_UNVERIFIED")
        try:
            before = self._git.inspect(request.repository)
        except (OSError, ValueError):
            return _blocked("PILOT_REVIEW_SOURCE_UNVERIFIED")
        if not _git_matches(before, request):
            return _blocked("PILOT_REVIEW_SOURCE_DRIFT")
        security = self._preflight.inspect(request.security)
        if security.status is not RunStatus.COMPLETED:
            return _blocked(security.error_code)
        observation = request.transport
        if observation.status is PilotCaptureStatus.BLOCKED:
            return _blocked("PILOT_REVIEW_TRANSPORT_BLOCKED")
        if observation.status is PilotCaptureStatus.UNKNOWN:
            return PilotProposalReviewResult(LoopStatus.UNKNOWN, "PILOT_REVIEW_TRANSPORT_UNKNOWN")
        if observation.status is PilotCaptureStatus.TIMED_OUT:
            return _failed("PILOT_REVIEW_TRANSPORT_TIMED_OUT")
        if observation.status is PilotCaptureStatus.CANCELLED:
            return _failed("PILOT_REVIEW_TRANSPORT_CANCELLED")
        if observation.status is not PilotCaptureStatus.COMPLETED:
            return _failed("PILOT_REVIEW_TRANSPORT_FAILED")
        if (
            observation.terminal_event != "turn.completed"
            or observation.event_count < 3
            or observation.error_code is not None
            or observation.usage.source != "reported"
        ):
            return _failed("PILOT_REVIEW_CAPTURE_UNVERIFIED")
        candidate = request.candidate
        reply = candidate.reply
        if (
            candidate.status is not RunStatus.COMPLETED
            or candidate.provider != "codex-cli"
            or candidate.model != request.security.selection.model_request.model
            or reply is None
            or reply.kind is not ReplyKind.PATCH
            or reply.base_commit != context.base_commit
            or candidate.usage != observation.usage
        ):
            return _failed("PILOT_REVIEW_CANDIDATE_UNVERIFIED")
        if not request.commit_message.strip():
            return _blocked("PILOT_REVIEW_COMMIT_MESSAGE_MISSING")
        try:
            changes = self._changes.validate(context, reply)
            allowed = frozenset(request.approved_change_paths)
            paths = tuple(change.path for change in changes.files)
            if (
                changes.base_commit != context.base_commit
                or not paths
                or len(paths) != len(set(paths))
                or any(not _safe_path(path, allowed) for path in paths)
            ):
                return _failed("PILOT_REVIEW_CHANGES_OUT_OF_SCOPE")
            # Independent validation runs before ZIP creation, never after it.
            if not _git_matches(self._git.inspect(request.repository), request):
                return _blocked("PILOT_REVIEW_SOURCE_DRIFT")
            handoff = self._handoffs.produce(
                HandoffRequest(
                    context=context,
                    changes=changes,
                    destination=request.destination,
                    commit_message=request.commit_message,
                )
            )
        except (ChangeValidationError, HandoffError) as exc:
            return _failed(exc.code)
        except (OSError, ValueError):
            return PilotProposalReviewResult(LoopStatus.UNKNOWN, "PILOT_REVIEW_EXTERNAL_UNKNOWN")
        try:
            current = self._git.inspect(request.repository)
        except (OSError, ValueError):
            return PilotProposalReviewResult(LoopStatus.UNKNOWN, "PILOT_REVIEW_SOURCE_UNVERIFIED")
        if not _git_matches(current, request):
            return PilotProposalReviewResult(LoopStatus.UNKNOWN, "PILOT_REVIEW_SOURCE_DRIFT")
        try:
            observed_destination = handoff.destination.resolve(strict=False)
        except (OSError, RuntimeError):
            return PilotProposalReviewResult(LoopStatus.UNKNOWN, "PILOT_REVIEW_HANDOFF_UNVERIFIED")
        if (
            handoff.base_commit != context.base_commit
            or handoff.feature_branch != context.branch
            or set(handoff.files).union(handoff.delete_paths) != set(paths)
            or handoff.destination.is_symlink()
            or observed_destination != destination
        ):
            return PilotProposalReviewResult(LoopStatus.UNKNOWN, "PILOT_REVIEW_HANDOFF_UNVERIFIED")
        return PilotProposalReviewResult(
            LoopStatus.REVIEW_REQUIRED,
            handoff=handoff,
            changed_paths=paths,
        )
