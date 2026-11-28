"""Public operation, status, transport and recovery contracts for external apatch."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from sddorchestrator.mo_handoff.api import HandoffResult


class ApatchError(ValueError):
    """A bounded refusal code that never includes source contents or secrets."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class StepOutcome(str, Enum):
    """Observed stage state; UNKNOWN is never silently treated as success."""

    CONFIRMED = "CONFIRMED"
    BLOCKED = "BLOCKED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class ApatchLimits:
    """Conservative subprocess time and combined stdout/stderr limits."""

    status_timeout_seconds: int = 15
    operation_timeout_seconds: int = 180
    max_output_bytes: int = 65536
    max_zip_bytes: int = 8388608


@dataclass(frozen=True)
class GitState:
    """Read-only local repository identity, not permission to mutate Git."""

    head: str
    branch: str
    clean: bool


@dataclass(frozen=True)
class ApatchStatus:
    """Verified parse of one locally observed STS report, not a remote status."""

    patch: str
    planned_branch: str
    current_branch: str
    actual_branch: str
    phase: str
    patch_applied: bool | None
    conflicts: bool
    output_sha256: str


@dataclass(frozen=True)
class CommandResult:
    """Bounded transport evidence; output is private and not ordinary logging."""

    exit_code: int | None
    stdout: str
    stderr: str
    timed_out: bool = False
    output_exceeded: bool = False


@dataclass(frozen=True)
class StepResult:
    """Stage result with post-operation STS evidence when it can be obtained."""

    operation: str
    outcome: StepOutcome
    exit_code: int | None
    error_code: str | None
    status: ApatchStatus | None
    stdout_sha256: str | None = None


@dataclass(frozen=True)
class LocalWorkflowRequest:
    """Trusted handoff, pinned expected source and explicit operator authorization."""

    repository: Path
    handoff: HandoffResult
    previous_patch: str | None = None
    run_type: str = "DEVELOP"
    authorize_local_operations: bool = False
    authorize_batch_checks: bool = False


class CommandTransportProtocol(Protocol):
    """Execute a fixed argument vector in a chosen local repository directory."""

    def run(
        self,
        repository: Path,
        args: tuple[str, ...],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> CommandResult: ...


class GitStateReaderProtocol(Protocol):
    """Read Git identity without writing the index, refs or working tree."""

    def inspect(self, repository: Path) -> GitState: ...


class ApatchClientProtocol(Protocol):
    """Never retries a side-effecting stage without a new reconciled STS."""

    def inspect(self, repository: Path, patch: str) -> ApatchStatus: ...

    def apply_followup(self, request: LocalWorkflowRequest) -> StepResult: ...

    def continue_local(self, request: LocalWorkflowRequest, operation: str) -> StepResult: ...


@dataclass(frozen=True)
class BatchApatchPlanEvidence:
    """Trusted, freshly reconciled local facts for advisory batch planning."""

    handoff: HandoffResult
    git: GitState
    status: ApatchStatus | None = None
    predecessor: ApatchStatus | None = None
    last_confirmed_operation: str | None = None
    unknown_external_effect: bool = False
    failed_check: bool = False
    synchronized_base_verified: bool = False
    format_configured: bool = True
    installed_contract_verified: bool = False
    authorized_operations: frozenset[str] = frozenset()


@dataclass(frozen=True)
class BatchApatchPlan:
    """A permitted local stage sequence, never authority to execute it."""

    operations: tuple[str, ...]
    followup: bool
    status: str
    reason: str | None = None


@dataclass(frozen=True)
class BatchApatchDiagnostics:
    """Allowlisted error identifiers and hashes, without raw command output."""

    outcome: str
    code: str
    issue_codes: tuple[str, ...]
    stdout_sha256: str
    stderr_sha256: str
    status_sha256: str | None
    can_request_correction: bool


class BatchApatchIntentJournalProtocol(Protocol):
    """Persist intent before an operation and its observed result afterwards."""

    def begin(self, patch_name: str, operation: str) -> None: ...

    def finish(self, patch_name: str, operation: str, result: StepResult | None) -> None: ...
