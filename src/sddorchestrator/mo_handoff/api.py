"""Public contracts for a read-only-source apatch ZIP handoff producer."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from sddorchestrator.mo_changes.api import CandidatePayload, ChangeSet, ChangeValidationError
from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_project.api import ProjectPathError, check_path_set, validate_write_path
from sddorchestrator.mo_sdd.api import BatchSelectedTask


class HandoffError(ValueError):
    """A stable refusal code without leaking source or registry contents."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class HandoffLimits:
    """Conservative producer bounds; installed apatch settings may be stricter."""

    max_files: int = 64
    max_file_bytes: int = 131072
    max_total_file_bytes: int = 524288
    max_archive_bytes: int = 8388608


@dataclass(frozen=True)
class HandoffRequest:
    """Trusted operator destination and message plus pinned validated source edits."""

    context: ContextBundle
    changes: ChangeSet
    destination: Path
    commit_message: str
    feature_branch: str | None = None


@dataclass(frozen=True)
class HandoffResult:
    """A verified local ZIP, not evidence of application, checks, or commit."""

    destination: Path
    sha256: str
    size_bytes: int
    files: tuple[str, ...]
    delete_paths: tuple[str, ...]
    base_commit: str
    feature_branch: str
    includes_registry: bool


class HandoffProducerProtocol(Protocol):
    """Produce one exclusively published ZIP without touching Git or source files."""

    def produce(self, request: HandoffRequest) -> HandoffResult: ...


@dataclass(frozen=True)
class BatchHandoffRequest:
    """Trusted selected task, untrusted candidate, and external ZIP destination."""

    context: ContextBundle
    task: BatchSelectedTask
    candidate: CandidatePayload
    destination: Path


class BatchHandoffProducerProtocol(Protocol):
    """Validate one candidate and publish a verified, non-applied handoff ZIP."""

    def produce(self, request: BatchHandoffRequest) -> HandoffResult: ...


class HandoffObservationError(HandoffError):
    """Publication may have occurred, but its returned identity is unverified."""


def review_paths(context: ContextBundle, changes: ChangeSet) -> tuple[str, ...]:
    """Check an injected validator's output against the original write scope."""
    paths = tuple(change.path for change in changes.files)
    try:
        check_path_set(paths)
        if (
            changes.base_commit != context.base_commit
            or not paths
            or len(paths) != len(set(paths))
            or any(
                validate_write_path(path, context.area) not in context.change_paths
                for path in paths
            )
        ):
            raise ChangeValidationError("CHANGE_SCOPE_DENIED")
    except ProjectPathError as exc:
        raise ChangeValidationError("CHANGE_SCOPE_DENIED") from exc
    return paths


def publish_review(producer: HandoffProducerProtocol, request: HandoffRequest) -> HandoffResult:
    """Shared review-only publication boundary, independent of execution mode."""
    paths = review_paths(request.context, request.changes)
    expected_deleted = request.changes.delete_paths
    expected_files = set(paths) - set(expected_deleted)
    try:
        destination = request.destination.resolve(strict=False)
        if (
            request.destination.is_symlink()
            or request.destination.exists()
            or destination.is_relative_to(request.context.repository.resolve(strict=True))
        ):
            raise HandoffError("REVIEW_DESTINATION_UNSAFE")
    except (OSError, RuntimeError) as exc:
        raise HandoffError("REVIEW_DESTINATION_UNSAFE") from exc
    try:
        result = producer.produce(request)
    except (ChangeValidationError, HandoffError):
        raise
    except Exception as exc:
        raise HandoffObservationError("HANDOFF_IDENTITY_UNVERIFIED") from exc
    try:
        if (
            result.base_commit != request.context.base_commit
            or result.feature_branch != (request.feature_branch or request.context.branch)
            or len(result.files) != len(expected_files)
            or set(result.files) != expected_files
            or len(result.delete_paths) != len(expected_deleted)
            or set(result.delete_paths) != set(expected_deleted)
            or result.destination.is_symlink()
            or result.destination.resolve(strict=False) != destination
            or re.fullmatch(r"[a-f0-9]{64}", result.sha256) is None
            or result.size_bytes <= 0
        ):
            raise HandoffObservationError("HANDOFF_IDENTITY_UNVERIFIED")
    except HandoffObservationError:
        raise
    except Exception as exc:
        raise HandoffObservationError("HANDOFF_IDENTITY_UNVERIFIED") from exc
    return result
