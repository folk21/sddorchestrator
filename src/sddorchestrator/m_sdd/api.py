"""Typed public contract for selecting one approved SDD task."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


class TaskSelectionError(ValueError):
    """Reject an ambiguous or unauthorized selection with a stable error code."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class GitSnapshot:
    """Observed read-only Git identity, never a proposed repository state."""

    head: str
    branch: str
    clean: bool


@dataclass(frozen=True)
class TaskAuthorization:
    """A trusted operator decision, not data inferred from a task document."""

    workstream_id: str
    task_id: str
    requirements_approved: bool
    implementation_authorized: bool
    verified_dependencies: frozenset[str]


@dataclass(frozen=True)
class SelectedTask:
    """One bounded task/plan pair tied to an observed clean Git revision."""

    task_id: str
    workstream_id: str
    base_commit: str
    branch: str
    subspec_path: Path
    plan_path: Path
    task_type: str
    area: str
    run_type: str
    dependencies: tuple[str, ...]
    requirements: tuple[str, ...]
    feature_ids: tuple[str, ...]
    task_section: str
    plan_text: str


class GitRevisionReaderProtocol(Protocol):
    """Return the real checkout identity without mutating repository state."""

    def inspect(self, repository: Path) -> GitSnapshot: ...


class TaskAuthorizationSourceProtocol(Protocol):
    """Supply independently verified developer approval and task completion evidence."""

    def assess(self, workstream_id: str, task_id: str) -> TaskAuthorization | None: ...


class TaskSourceProtocol(Protocol):
    """Resolve exactly one selected task; failure must not authorize execution."""

    def select(self, repository: Path) -> SelectedTask: ...
