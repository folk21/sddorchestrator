"""Public, immutable contracts for verified proposed edits and change sets."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol

from sddorchestrator.mo_context.api import ContextBundle, ContextError, context_layout
from sddorchestrator.mo_models.api import ModelReply
from sddorchestrator.mo_project.api import TARGET_LAYOUT_PATH, TargetLayout


class ChangeValidationError(ValueError):
    """Reject an entire candidate with a stable code, never raw source details."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class ChangeAction(str, Enum):
    """Normalized final-file actions; renames become one deletion and one addition."""

    ADD = "add"
    MODIFY = "modify"
    DELETE = "delete"


@dataclass(frozen=True)
class ChangeLimits:
    """Hard limits for a single proposed JSON payload and its resulting files."""

    max_operations: int = 32
    max_payload_bytes: int = 131072
    max_file_bytes: int = 131072
    max_total_bytes: int = 524288


@dataclass(frozen=True)
class FileChange:
    """One complete, normalized file operation, not a checkout mutation."""

    path: str
    action: ChangeAction
    old_sha256: str | None
    new_content: bytes | None
    new_sha256: str | None


@dataclass(frozen=True)
class ChangeSet:
    """Candidate changes verified against a clean observed base revision."""

    base_commit: str
    files: tuple[FileChange, ...]

    @property
    def delete_paths(self) -> tuple[str, ...]:
        """Paths to omit from a later ZIP and declare as tracked removals."""
        return tuple(item.path for item in self.files if item.action == ChangeAction.DELETE)


class GitIndexReaderProtocol(Protocol):
    """Supply Git stage-zero modes without modifying the index or working tree."""

    def file_mode(self, repository: Path, path: str) -> str | None: ...

    def verify_source(
        self, repository: Path, commit: str, path: str, content: bytes | None
    ) -> None:
        """Verify existing committed bytes, or committed absence for an addition."""
        ...


def verify_context_layout(context: ContextBundle, index: GitIndexReaderProtocol) -> TargetLayout:
    """Independently bind layout evidence (or its absence) to the source commit."""
    try:
        layout, raw = context_layout(context)
    except ContextError as exc:
        raise ChangeValidationError(exc.code) from exc
    try:
        index.verify_source(
            context.repository.resolve(), context.base_commit, TARGET_LAYOUT_PATH, raw
        )
    except ChangeValidationError as exc:
        if exc.code in {"ADD_TARGET_EXISTS", "SOURCE_NOT_TRACKED", "SOURCE_DRIFT"}:
            raise ChangeValidationError("TARGET_LAYOUT_MISMATCH") from exc
        raise
    return layout


class ChangeSetValidatorProtocol(Protocol):
    """Validate a proposed PATCH against pinned context and explicit change scope."""

    def validate(self, context: ContextBundle, reply: ModelReply) -> ChangeSet: ...


class CandidateKind(str, Enum):
    """Strictly declared input encoding; no content-type guessing."""

    STRUCTURED = "STRUCTURED"
    UNIFIED_DIFF = "UNIFIED_DIFF"
    ZIP = "ZIP"


@dataclass(frozen=True)
class CandidatePayload:
    """Untrusted source-bound model candidate, never an applied checkout edit."""

    kind: CandidateKind
    base_commit: str
    payload: str | bytes


class CandidateNormalizerProtocol(Protocol):
    """Convert bounded candidate formats through the existing ChangeSet validator."""

    def normalize(self, context: ContextBundle, candidate: CandidatePayload) -> ChangeSet: ...
