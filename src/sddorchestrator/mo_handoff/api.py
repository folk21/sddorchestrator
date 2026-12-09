"""Public contracts for a read-only-source apatch ZIP handoff producer."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from sddorchestrator.mo_changes.api import CandidatePayload, ChangeSet, ChangeValidationError
from sddorchestrator.mo_context.api import ContextBundle, ContextError, context_layout
from sddorchestrator.mo_handoff.wire import SHA256_PATTERN
from sddorchestrator.mo_project.api import ProjectPathError, check_path_set, validate_write_path
from sddorchestrator.mo_sdd.api import BatchSelectedTask


class HandoffErrorCode(StrEnum):
    """Stable refusal codes originating in the handoff module."""

    # An addition already exists in the source tree or index.
    ADD_TARGET_EXISTS = "ADD_TARGET_EXISTS"

    # The applied journal has malformed records or invalid field values.
    APPLIED_HISTORY_INVALID = "APPLIED_HISTORY_INVALID"

    # A creation registry exists without its applied journal.
    APPLIED_HISTORY_REQUIRED = "APPLIED_HISTORY_REQUIRED"

    # ZIP CRC verification failed.
    ARCHIVE_CORRUPT = "ARCHIVE_CORRUPT"

    # Compressed size, expanded size or member count exceeds its bound.
    ARCHIVE_TOO_LARGE = "ARCHIVE_TOO_LARGE"

    # The ZIP cannot be opened or read as a valid archive.
    ARCHIVE_UNREADABLE = "ARCHIVE_UNREADABLE"

    # The candidate base does not match the verified source revision.
    BASE_MISMATCH = "BASE_MISMATCH"

    # The selected batch task does not name a feature branch.
    BATCH_BRANCH_INVALID = "BATCH_BRANCH_INVALID"

    # The selected task and context identities disagree.
    BATCH_TASK_CONTEXT_MISMATCH = "BATCH_TASK_CONTEXT_MISMATCH"

    # The selected task or plan path is a symbolic link.
    BATCH_TASK_SOURCE_UNSAFE = "BATCH_TASK_SOURCE_UNSAFE"

    # A proposed or declared path violates the authorized write scope.
    CHANGE_SCOPE_DENIED = "CHANGE_SCOPE_DENIED"

    # A unique nonempty set of authorized change paths is required.
    CHANGE_SCOPE_REQUIRED = "CHANGE_SCOPE_REQUIRED"

    # Metadata contains the same JSON key more than once.
    DUPLICATE_JSON_KEY = "DUPLICATE_JSON_KEY"

    # The number of file changes is zero or exceeds the request limit.
    FILE_COUNT_INVALID = "FILE_COUNT_INVALID"

    # The Git identity reader could not establish the source revision.
    GIT_UNAVAILABLE = "GIT_UNAVAILABLE"

    # A possible publication lacks independently matched result identity.
    HANDOFF_IDENTITY_UNVERIFIED = "HANDOFF_IDENTITY_UNVERIFIED"

    # Source identity could not be rechecked after possible publication.
    HANDOFF_SOURCE_UNVERIFIED = "HANDOFF_SOURCE_UNVERIFIED"

    # The Git index mode is not a supported regular-file mode.
    INDEX_FILE_TYPE_DENIED = "INDEX_FILE_TYPE_DENIED"

    # The destination branch violates the feature branch grammar.
    INVALID_BRANCH = "INVALID_BRANCH"

    # A candidate action, content or digest violates the change contract.
    INVALID_CHANGE = "INVALID_CHANGE"

    # The commit message violates subject/body or character constraints.
    INVALID_COMMIT_MESSAGE = "INVALID_COMMIT_MESSAGE"

    # At least one handoff resource limit is nonpositive.
    INVALID_LIMITS = "INVALID_LIMITS"

    # A ZIP member is not a regular file.
    INVALID_MEMBER_TYPE = "INVALID_MEMBER_TYPE"

    # The destination directory is absent or inside the source checkout.
    INVALID_OUTPUT_DIRECTORY = "INVALID_OUTPUT_DIRECTORY"

    # The repository basename violates the ZIP root grammar.
    INVALID_REPOSITORY = "INVALID_REPOSITORY"

    # The source is not bounded regular UTF-8 text.
    INVALID_SOURCE_FILE = "INVALID_SOURCE_FILE"

    # The destination filename violates the accepted ZIP basename grammar.
    INVALID_ZIP_NAME = "INVALID_ZIP_NAME"

    # The ZIP metadata cannot be decoded as valid UTF-8 JSON.
    METADATA_INVALID = "METADATA_INVALID"

    # Embedded metadata differs from the trusted request or embeds its own hash.
    METADATA_MISMATCH = "METADATA_MISMATCH"

    # The serialized metadata exceeds its independent byte limit.
    METADATA_TOO_LARGE = "METADATA_TOO_LARGE"

    # Candidate paths are not in the canonical sorted order.
    NONCANONICAL_CHANGESET = "NONCANONICAL_CHANGESET"

    # A modification or deletion has no tracked index entry.
    NOT_TRACKED = "NOT_TRACKED"

    # A modification has identical original and proposed bytes.
    NO_CHANGE = "NO_CHANGE"

    # The new ZIP basename is already in the creation registry.
    PATCH_ALREADY_REGISTERED = "PATCH_ALREADY_REGISTERED"

    # The source has more than one hard link.
    PATH_ALIAS_DENIED = "PATH_ALIAS_DENIED"

    # One proposed file path is an ancestor of another.
    PATH_ANCESTOR_CONFLICT = "PATH_ANCESTOR_CONFLICT"

    # The registry or applied journal changed during publication.
    REGISTRY_DRIFT = "REGISTRY_DRIFT"

    # A ZIP basename occurs more than once in the creation registry.
    REGISTRY_DUPLICATE = "REGISTRY_DUPLICATE"

    # The registry encoding, names, file type or byte bound is invalid.
    REGISTRY_INVALID = "REGISTRY_INVALID"

    # The embedded registry bytes differ from the verified append-only record.
    REGISTRY_MISMATCH = "REGISTRY_MISMATCH"

    # The local registry or applied journal could not be read.
    REGISTRY_UNAVAILABLE = "REGISTRY_UNAVAILABLE"

    # The resolved repository directory does not exist.
    REPOSITORY_MISSING = "REPOSITORY_MISSING"

    # The requested review ZIP destination is unsafe or already exists.
    REVIEW_DESTINATION_UNSAFE = "REVIEW_DESTINATION_UNSAFE"

    # An archived source member differs from the proposed final bytes.
    SOURCE_BYTES_MISMATCH = "SOURCE_BYTES_MISMATCH"

    # The source file identity changed while it was read.
    SOURCE_DRIFT = "SOURCE_DRIFT"

    # A required source file is absent or not a file.
    SOURCE_MISSING = "SOURCE_MISSING"

    # The observed tracked file modes changed during packaging.
    SOURCE_MODE_DRIFT = "SOURCE_MODE_DRIFT"

    # A source file could not be opened or read.
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"

    # The observed Git branch, revision or cleanliness contradicts the context.
    STALE_REVISION = "STALE_REVISION"

    # Original source bytes do not match the candidate base digest.
    STALE_SOURCE_HASH = "STALE_SOURCE_HASH"

    # A source path contains a symbolic link.
    SYMLINK_DENIED = "SYMLINK_DENIED"

    # Combined final file bytes exceed the handoff budget.
    TOTAL_BUDGET_EXCEEDED = "TOTAL_BUDGET_EXCEEDED"

    # A registered predecessor is absent from applied history.
    UNAPPLIED_REGISTRY_PREDECESSOR = "UNAPPLIED_REGISTRY_PREDECESSOR"

    # ZIP names are duplicated, missing or outside the expected member set.
    UNEXPECTED_MEMBERS = "UNEXPECTED_MEMBERS"

    # The runtime registry directory is a symlink or not a directory.
    UNSAFE_REGISTRY_DIRECTORY = "UNSAFE_REGISTRY_DIRECTORY"

    # The runtime registry or journal file is a symlink.
    UNSAFE_REGISTRY_FILE = "UNSAFE_REGISTRY_FILE"

    # The supplied repository path is a symbolic link.
    UNSAFE_REPOSITORY = "UNSAFE_REPOSITORY"

    # A source ancestor is a symlink or not a directory.
    UNSAFE_SOURCE_PARENT = "UNSAFE_SOURCE_PARENT"

    # Exclusive publication would overwrite an existing destination.
    ZIP_ALREADY_EXISTS = "ZIP_ALREADY_EXISTS"

    # The verified temporary ZIP could not be published exclusively.
    ZIP_PUBLICATION_FAILED = "ZIP_PUBLICATION_FAILED"


class HandoffError(ValueError):
    """A stable refusal code without leaking source or registry contents."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class HandoffLimits:
    """Conservative producer bounds; installed apatch settings may be stricter."""

    # Maximum number of proposed file operations.
    max_files: int = 64
    # Maximum bytes in one original or final source file.
    max_file_bytes: int = 131072
    # Maximum combined bytes of final source files.
    max_total_file_bytes: int = 524288
    # Maximum compressed and expanded archive bytes.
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
    """Trusted selected task, untrusted candidate, and external ZIP destination.

    The optional recheck is a trusted in-process authorization/identity guard.
    It is not part of model output or serialized handoff metadata.
    """

    context: ContextBundle
    task: BatchSelectedTask
    candidate: CandidatePayload
    destination: Path
    recheck: Callable[[], None] | None = None


class BatchHandoffProducerProtocol(Protocol):
    """Validate one candidate and publish a verified, non-applied handoff ZIP."""

    def produce(self, request: BatchHandoffRequest) -> HandoffResult: ...


class ReviewScopeError(ChangeValidationError):
    """A returned ChangeSet contradicts the authorized review scope."""


class HandoffObservationError(HandoffError):
    """Publication may have occurred, but its returned identity is unverified."""


def _review_paths(context: ContextBundle, changes: ChangeSet) -> tuple[str, ...]:
    """Check an injected validator's output against the original write scope."""
    paths = tuple(change.path for change in changes.files)
    try:
        layout, _ = context_layout(context)
        check_path_set(paths)
        if (
            changes.base_commit != context.base_commit
            or not paths
            or len(paths) != len(set(paths))
            or any(
                validate_write_path(path, context.area, layout) not in context.change_paths
                for path in paths
            )
        ):
            raise ReviewScopeError(HandoffErrorCode.CHANGE_SCOPE_DENIED.value)
    except (ProjectPathError, ContextError) as exc:
        raise ReviewScopeError(HandoffErrorCode.CHANGE_SCOPE_DENIED.value) from exc
    return paths


def review_candidate(
    producer: HandoffProducerProtocol,
    context: ContextBundle,
    validate: Callable[[], ChangeSet],
    destination: Path,
    commit_message: str,
    *,
    feature_branch: str | None = None,
    recheck: Callable[[], None] | None = None,
) -> HandoffResult:
    """Validate once, check the review boundary, publish and confirm its identity."""
    request = HandoffRequest(context, validate(), destination, commit_message, feature_branch)
    paths = _review_paths(context, request.changes)
    if recheck is not None:
        recheck()
    expected_deleted = request.changes.delete_paths
    expected_files = set(paths) - set(expected_deleted)
    try:
        destination = request.destination.resolve(strict=False)
        if (
            request.destination.is_symlink()
            or request.destination.exists()
            or destination.is_relative_to(request.context.repository.resolve(strict=True))
        ):
            raise HandoffError(HandoffErrorCode.REVIEW_DESTINATION_UNSAFE.value)
    except (OSError, RuntimeError) as exc:
        raise HandoffError(HandoffErrorCode.REVIEW_DESTINATION_UNSAFE.value) from exc
    try:
        result = producer.produce(request)
    except (ChangeValidationError, HandoffError):
        raise
    except Exception as exc:
        raise HandoffObservationError(HandoffErrorCode.HANDOFF_IDENTITY_UNVERIFIED.value) from exc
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
            or SHA256_PATTERN.fullmatch(result.sha256) is None
            or result.size_bytes <= 0
        ):
            raise HandoffObservationError(HandoffErrorCode.HANDOFF_IDENTITY_UNVERIFIED.value)
    except HandoffObservationError:
        raise
    except Exception as exc:
        raise HandoffObservationError(HandoffErrorCode.HANDOFF_IDENTITY_UNVERIFIED.value) from exc
    if recheck is not None:
        try:
            recheck()
        except HandoffError as exc:
            raise HandoffObservationError(exc.code) from exc
        except Exception as exc:
            raise HandoffObservationError(HandoffErrorCode.HANDOFF_SOURCE_UNVERIFIED.value) from exc
    return result
