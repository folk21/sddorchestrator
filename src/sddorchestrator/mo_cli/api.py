"""Public CLI contract."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


class CliProtocol(Protocol):
    """Run an in-process command and return a conventional exit status."""

    def run(self, argv: Sequence[str] | None = None) -> int: ...


@dataclass(frozen=True)
class BatchCliOptions:
    """Bounded operator inputs; never an authorization or model configuration."""

    mode: str = "run"
    session_id: str | None = None
    iterations: int = 4
    retry_on_fail: int = 2
    executor: str = "codex"
    work_model: str = "luna"
    retry_model: str = "sol"
    max_context_rounds: int = 2
    max_archive_bytes: int = 1048576
    max_session_model_calls: int = 128
    max_session_seconds: int = 3600


@dataclass(frozen=True)
class BatchCliTaskStatus:
    task_id: str
    attempts: int
    status: str
    check: str
    commit: str
    remaining_retries: int


@dataclass(frozen=True)
class BatchCliReport:
    status: str
    error_code: str | None = None
    session_id: str | None = None
    current_task: str | None = None
    attempted_tasks: int = 0
    committed_tasks: int = 0
    remaining_tasks: int | None = None
    retry_limit: int | None = None
    tasks: tuple[BatchCliTaskStatus, ...] = ()
    report_path: str | None = None
    report_error: str | None = None
    developer_acceptance: str = "NOT_TRACKED"


class BatchCliServiceProtocol(Protocol):
    """Compose trusted runtime dependencies; never derive approval from CLI values."""

    def execute(self, repository: Path, options: BatchCliOptions) -> BatchCliReport: ...
