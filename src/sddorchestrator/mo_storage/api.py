"""Public immutable persistence contracts for task execution evidence."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol

from sddorchestrator.mo_artifacts.api import ArtifactRef


class EvidenceError(ValueError):
    """A stable error code; never include confidential evidence in exceptions."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class OperationOutcome(str, Enum):
    """An unobserved external effect remains UNKNOWN until reconciled."""

    UNKNOWN = "UNKNOWN"
    CONFIRMED = "CONFIRMED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    INTERRUPTED = "INTERRUPTED"


class UsageSource(str, Enum):
    """Distinguish actual measurement from estimation or unavailable telemetry."""

    MEASURED = "measured"
    ESTIMATED = "estimated"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class RunRecord:
    """One selected task at a known source and plan revision."""

    run_id: str
    project_id: str
    task_id: str
    plan_revision: str
    base_commit: str
    branch: str
    started_at: str
    status: str = "RUNNING"
    finished_at: str | None = None


@dataclass(frozen=True)
class AttemptRecord:
    """A task attempt; process completion is not SDD acceptance."""

    run_id: str
    sequence: int
    started_at: str
    status: str = "RUNNING"
    finished_at: str | None = None
    error_code: str | None = None


@dataclass(frozen=True)
class OperationIntent:
    """Persist before invoking an external operation with possible side effects."""

    run_id: str
    attempt: int
    sequence: int
    operation: str
    patch_name: str
    expected_branch: str
    started_at: str


@dataclass(frozen=True)
class OperationRecord:
    """Evidence of the latest recorded observation, or UNKNOWN after a crash."""

    intent: OperationIntent
    outcome: OperationOutcome
    exit_code: int | None = None
    status_sha256: str | None = None
    error_code: str | None = None


@dataclass(frozen=True)
class UsageEvidence:
    """Optional token counters; unknown is never interpreted as zero."""

    run_id: str
    attempt: int
    source: UsageSource = UsageSource.UNKNOWN
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None
    reasoning_tokens: int | None = None
    cached_write_tokens: int | None = None
    provider: str | None = None
    model: str | None = None


@dataclass(frozen=True)
class EvidenceEvent:
    """Allowlisted diagnostic identifiers only, never free-text source or logs."""

    run_id: str
    attempt: int | None
    event: str
    outcome: str
    recorded_at: str
    error_code: str | None = None


@dataclass(frozen=True)
class ChangeJournalEntry:
    """Small documentation-impact index; Git and private artifacts own exact diffs."""

    run_id: str
    sequence: int
    base_commit: str
    changed_paths: tuple[str, ...]
    recorded_at: str
    resulting_commit: str | None = None
    diff_artifact_id: str | None = None


class RunStoreProtocol(Protocol):
    """A durable repository-independent store for task/run/attempt evidence."""

    def start_run(self, record: RunRecord) -> None: ...

    def get_run(self, run_id: str) -> RunRecord | None: ...

    def finish_run(self, run_id: str, status: str, finished_at: str) -> None: ...

    def begin_attempt(self, record: AttemptRecord) -> None: ...

    def get_attempt(self, run_id: str, sequence: int) -> AttemptRecord | None: ...

    def finish_attempt(
        self,
        run_id: str,
        sequence: int,
        status: str,
        finished_at: str,
        error_code: str | None = None,
    ) -> None: ...

    def record_intent(self, intent: OperationIntent) -> None: ...

    def observe_operation(self, record: OperationRecord) -> None: ...

    def get_operation(self, run_id: str, attempt: int, sequence: int) -> OperationRecord | None: ...

    def record_usage(self, evidence: UsageEvidence) -> None: ...

    def get_usage(self, run_id: str, attempt: int) -> UsageEvidence | None: ...

    def append_event(self, event: EvidenceEvent) -> None: ...

    def list_events(self, run_id: str) -> tuple[EvidenceEvent, ...]: ...

    def append_change(self, entry: ChangeJournalEntry) -> None: ...

    def list_changes(self, run_id: str) -> tuple[ChangeJournalEntry, ...]: ...

    def register_artifact(self, run_id: str, artifact: ArtifactRef) -> None: ...

    def get_artifact(self, artifact_id: str) -> ArtifactRef | None: ...

    def close(self) -> None: ...


@dataclass(frozen=True)
class StoreLocation:
    """Explicit operator-selected SQLite path, not a target Git checkpoint."""

    database: Path
