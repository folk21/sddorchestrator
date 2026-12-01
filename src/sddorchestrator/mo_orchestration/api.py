"""Typed single-task and batch orchestration inputs, outcomes, and boundaries."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol

from sddorchestrator.mo_apatch.api import (
    ApatchStatus,
    BatchApatchDiagnostics,
    BatchApatchPlan,
    StepResult,
)
from sddorchestrator.mo_context.api import BatchContextArchive, ContextBundle
from sddorchestrator.mo_handoff.api import HandoffResult
from sddorchestrator.mo_models.api import (
    BatchCodexProfile,
    BatchCodexProfilePolicy,
    BatchCodexResolvedProfiles,
    BatchCodexTransportRequest,
    ModelResult,
    PilotSecurityRequest,
    PilotTransportObservation,
    PilotTransportRequest,
)
from sddorchestrator.mo_sdd.api import BatchTaskAuthorization, GitSnapshot
from sddorchestrator.mo_storage.api import (
    BatchDiagnosticSummary,
    BatchSessionRecord,
    BatchSessionStoreProtocol,
    BatchTaskAttempt,
    RunStoreProtocol,
)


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
    approved_read_paths: tuple[str, ...] = ()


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


@dataclass(frozen=True)
class PilotProposalReviewRequest:
    """Trusted review inputs for an already-captured candidate, never a launch request."""

    security: PilotSecurityRequest
    transport: PilotTransportObservation
    candidate: ModelResult
    repository: Path
    expected_manifest_sha256: str
    approved_change_paths: tuple[str, ...]
    destination: Path
    commit_message: str


@dataclass(frozen=True)
class PilotNativeReviewRequest:
    """Host-pinned review scope for one injected native fixture attempt."""

    transport: PilotTransportRequest
    repository: Path
    expected_manifest_sha256: str
    approved_change_paths: tuple[str, ...]
    destination: Path
    commit_message: str

    @property
    def security(self) -> PilotSecurityRequest:
        """Use exactly the security request delivered to the fixture transport."""
        return self.transport.security


@dataclass(frozen=True)
class PilotProposalReviewResult:
    """An offline review outcome; a ZIP is never accepted code or a Git action."""

    status: LoopStatus
    error_code: str | None = None
    handoff: HandoffResult | None = None
    changed_paths: tuple[str, ...] = ()


@dataclass(frozen=True)
class BatchTaskScope:
    """Independently supplied read and write scope for one authorized task."""

    task_id: str
    owning_modules: tuple[str, ...]
    change_paths: tuple[str, ...]
    focused_tests: tuple[str, ...] = ()
    allowed_extra_paths: tuple[str, ...] = ()
    symbol_paths: tuple[tuple[str, str], ...] = ()
    approved_read_paths: tuple[str, ...] = ()


@dataclass(frozen=True)
class BatchSessionRequest:
    """Pinned operator envelope and finite budgets, not a live execution grant."""

    session_id: str
    repository: Path
    authorization: BatchTaskAuthorization
    scopes: tuple[BatchTaskScope, ...]
    profile_policy: BatchCodexProfilePolicy
    iterations: int
    retry_on_fail: int
    work_model: str
    retry_model: str
    runtime_lock: Path
    handoff_directory: Path
    executor: str = "codex"
    previous_patch: str | None = None
    max_context_rounds: int = 2
    max_archive_bytes: int = 1048576
    max_session_model_calls: int = 128
    max_session_seconds: int = 3600


@dataclass(frozen=True)
class BatchWorkerRequest:
    """One checked transport request and bounded controller-classified diagnostics."""

    transport: BatchCodexTransportRequest
    diagnostic_codes: tuple[str, ...] = ()


class BatchProfileResolverProtocol(Protocol):
    """Resolve both exact aliases against fresh trusted installation evidence."""

    def resolve(
        self, policy: BatchCodexProfilePolicy, *, work_model: str, retry_model: str
    ) -> BatchCodexResolvedProfiles: ...


class BatchTransportPreparerProtocol(Protocol):
    """Use the existing archive/profile request validator before worker delivery."""

    def __call__(
        self, archive: BatchContextArchive, profile: BatchCodexProfile, *, role: str
    ) -> BatchCodexTransportRequest: ...


class BatchWorkerProtocol(Protocol):
    """Trusted transport boundary; independently enforce isolation and delivery budgets."""

    def execute(self, request: BatchWorkerRequest) -> ModelResult: ...


@dataclass(frozen=True)
class BatchLocalRequest:
    """Exact handoff and allowed local operations for independent recovery planning."""

    repository: Path
    handoff: HandoffResult
    previous_patch: str | None
    authorized_operations: frozenset[str]
    approved_change_paths: tuple[str, ...]
    last_confirmed_operation: str | None = None


@dataclass(frozen=True)
class BatchLocalObservation:
    """Fresh operation evidence and independently classified check diagnostics."""

    result: StepResult
    diagnostics: BatchApatchDiagnostics | None = None


class BatchLocalWorkflowProtocol(Protocol):
    """Trusted T05 adapter; read-only planning, one approved step per invocation."""

    def inspect(self, repository: Path, patch: str) -> ApatchStatus: ...

    def plan(self, request: BatchLocalRequest) -> BatchApatchPlan:
        """Use fresh T05 evidence; preflight required stages and exact write scope."""
        ...

    def execute(
        self, request: BatchLocalRequest, operation: str, *, followup: bool
    ) -> BatchLocalObservation:
        """Recheck Git, STS, ZIP and authorized paths before one local side effect."""
        ...

    def correction_ready(
        self, repository: Path, failed_patch: str, baseline: GitSnapshot, previous_patch: str | None
    ) -> bool:
        """Independently reconcile an operator-restored clean baseline; never mutate it."""
        ...


class BatchDiagnosticSinkProtocol(Protocol):
    """Persist sanitized failure evidence using the existing private artifact boundary."""

    def save(
        self, session_id: str, task_index: int, attempt: int, summary: BatchDiagnosticSummary
    ) -> object: ...


class BatchJournalProtocol(BatchSessionStoreProtocol, RunStoreProtocol, Protocol):
    """The same durable store owns the cursor and its individual operation evidence."""


@dataclass(frozen=True)
class BatchTaskOutcome:
    """Operational outcome of one distinct task, including all recorded attempts."""

    task_id: str
    task_index: int
    status: str
    attempts: tuple[BatchTaskAttempt, ...]


@dataclass(frozen=True)
class BatchSessionReport:
    """Immutable journal snapshot; never a normative acceptance decision."""

    session: BatchSessionRecord
    status: str
    tasks: tuple[BatchTaskOutcome, ...]
    model_calls: int  # Reserved dispatch slots, including uncertain interrupted calls.
    error_code: str | None = None


class BatchCoordinatorProtocol(Protocol):
    """Run or safely resume a serial bounded session through trusted adapters."""

    def run(self, request: BatchSessionRequest) -> BatchSessionReport: ...
