"""Typed one-task orchestration inputs, outcomes, and injectable boundaries."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol

from sddorchestrator.mo_context.api import ContextBundle


class LoopError(ValueError):
    """A stable code; never include model source or private diagnostics."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class LoopStatus(str, Enum):
    """A local run outcome, never an SDD feature-acceptance decision."""

    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


@dataclass(frozen=True)
class TaskContextScope:
    """Trusted read and write selections, kept separate from task authorization."""

    owning_modules: tuple[str, ...] = ()
    dependency_modules: tuple[str, ...] = ()
    focused_tests: tuple[str, ...] = ()
    change_paths: tuple[str, ...] = ()
    allowed_extra_paths: tuple[str, ...] = ()
    discover_feature_owners: bool = True


@dataclass(frozen=True)
class TaskRunRequest:
    """One task and one externally selected model; no implicit provider routing."""

    repository: Path
    scope: TaskContextScope
    model: str
    handoff_destination: Path
    commit_message: str
    runtime_lock: Path
    max_model_calls: int = 2
    max_context_rounds: int = 2
    authorize_local_apatch: bool = False
    previous_patch: str | None = None


@dataclass(frozen=True)
class TaskRunReport:
    """Truthful observed local result with optional published ZIP identity."""

    status: LoopStatus
    run_id: str | None
    task_id: str | None
    base_commit: str | None
    manifest_sha256: str | None = None
    handoff_path: str | None = None
    handoff_sha256: str | None = None
    changed_paths: tuple[str, ...] = ()
    model_calls: int = 0
    error_code: str | None = None


class TaskLoopProtocol(Protocol):
    """Perform one bounded task without implicit approval or publication."""

    def run(self, request: TaskRunRequest) -> TaskRunReport: ...


class ContextPreparationProtocol(Protocol):
    """Select and build the same bounded context for export or execution."""

    def prepare(self, repository: Path, scope: TaskContextScope) -> ContextBundle: ...

    def export(self, repository: Path, scope: TaskContextScope, destination: Path) -> Path: ...
