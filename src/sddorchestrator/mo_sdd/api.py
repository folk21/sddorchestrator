"""Typed public contract for selecting one approved SDD task."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast

import yaml
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

TASK_ID = r"[A-Z][A-Za-z0-9.]*(?:-[A-Za-z][A-Za-z0-9.]*)*-(?:[A-Za-z]+)?[0-9]{2}"


class TaskSelectionError(ValueError):
    """Reject an ambiguous or unauthorized selection with a stable error code."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def strict_yaml(text: str) -> object:
    """Decode safe YAML with unique string keys and no aliases or merge keys."""
    compose = cast(Callable[[str, type[yaml.SafeLoader]], object], getattr(yaml, "compose"))
    seen: set[int] = set()

    def inspect(node: Node) -> None:
        if id(node) in seen:
            raise TaskSelectionError("DOCUMENT_INVALID")
        seen.add(id(node))
        if isinstance(node, MappingNode):
            keys: set[str] = set()
            for key, value in node.value:
                if (
                    not isinstance(key, ScalarNode)
                    or key.tag != "tag:yaml.org,2002:str"
                    or key.value in keys
                ):
                    raise TaskSelectionError("DOCUMENT_INVALID")
                keys.add(key.value)
                inspect(key)
                inspect(value)
        elif isinstance(node, SequenceNode):
            for value in node.value:
                inspect(value)

    try:
        root = compose(text, yaml.SafeLoader)
        if not isinstance(root, Node):
            raise TaskSelectionError("DOCUMENT_INVALID")
        inspect(root)
        result: object = yaml.safe_load(text)
        return result
    except (yaml.YAMLError, RecursionError) as exc:
        raise TaskSelectionError("DOCUMENT_INVALID") from exc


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
    repository: Path
    source_commit: str
    source_branch: str

    def matches(self, repository: Path, snapshot: GitSnapshot) -> bool:
        return (
            snapshot.clean is True
            and self.repository == repository.resolve()
            and self.source_commit == snapshot.head
            and self.source_branch == snapshot.branch
        )

    def authorizes(self, repository: Path, task: SelectedTask) -> bool:
        """Check the independent grant against the exact task and source identity."""
        return (
            self.matches(repository, GitSnapshot(task.base_commit, task.branch, True))
            and self.workstream_id == task.workstream_id
            and self.task_id == task.task_id
            and self.requirements_approved is True
            and self.implementation_authorized is True
            and set(task.dependencies).issubset(self.verified_dependencies)
        )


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

    def assess(
        self, repository: Path, snapshot: GitSnapshot, workstream_id: str, task_id: str
    ) -> TaskAuthorization | None: ...


class TaskSourceProtocol(Protocol):
    """Resolve exactly one selected task; failure must not authorize execution."""

    def select(self, repository: Path) -> SelectedTask: ...


@dataclass(frozen=True)
class BatchTaskAuthorization:
    """Trusted, source-pinned operator limits; never inferred from SDD text."""

    workstream_id: str
    source_commit: str
    source_branch: str
    feature_branch: str
    permitted_task_ids: frozenset[str]
    allowed_operations: frozenset[str]
    max_iterations: int
    max_retries: int
    policy_version: str
    requirements_approved: bool
    implementation_authorized: bool
    per_task_checks_authorized: bool
    repository: Path
    checkpoint_writes_authorized: bool = False


@dataclass(frozen=True)
class BatchTaskProgress:
    """Verified operation progress, separate from SDD acceptance state."""

    completed_task_ids: frozenset[str]
    interrupted_task_id: str | None = None


@dataclass(frozen=True)
class BatchSelectedTask:
    """Read-only eligible task with normative, trusted handoff metadata."""

    task_id: str
    workstream_id: str
    source_commit: str
    source_branch: str
    feature_branch: str
    commit_message: str
    subspec_path: Path
    plan_path: Path
    task_type: str
    area: str
    run_type: str
    dependencies: tuple[str, ...]
    task_section: str
    plan_text: str
    checkpoint_writes_authorized: bool


class BatchAuthorizationSourceProtocol(Protocol):
    """Return independently authenticated operator scope for a pinned checkout."""

    def assess(
        self, repository: Path, snapshot: GitSnapshot, workstream_id: str
    ) -> BatchTaskAuthorization | None: ...


class BatchProgressSourceProtocol(Protocol):
    """Return verified durable task progress; model assertions never qualify."""

    def inspect(self, repository: Path, workstream_id: str) -> BatchTaskProgress: ...


class BatchTaskSourceProtocol(Protocol):
    """Select one eligible batch task without mutating source or checkpoints."""

    def select_next(self, repository: Path) -> BatchSelectedTask: ...
