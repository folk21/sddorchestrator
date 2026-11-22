"""Public contracts for a read-only-source apatch ZIP handoff producer."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from sddorchestrator.mo_changes.api import ChangeSet
from sddorchestrator.mo_context.api import ContextBundle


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
