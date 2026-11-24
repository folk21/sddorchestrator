"""Provider-neutral model request, reply, usage and outcome contracts."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol

from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_sdd.api import SelectedTask, TaskAuthorization


class ReplyKind(str, Enum):
    """An explicit model decision; none may be inferred from missing data."""

    PATCH = "PATCH"
    NEEDS_CONTEXT = "NEEDS_CONTEXT"
    BLOCKED = "BLOCKED"


class RunStatus(str, Enum):
    """Transport and capability outcomes separate from reply intent."""

    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    CANCELLED = "CANCELLED"


class ModelProtocolError(ValueError):
    """A bounded error code without raw provider output."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class TokenUsage:
    """Reported token counts, or explicit absence of provider telemetry."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None
    source: str = "unknown"


@dataclass(frozen=True)
class ModelReply:
    """Parsed untrusted response; patch application belongs to mo_changes."""

    kind: ReplyKind
    payload: str
    base_commit: str


@dataclass(frozen=True)
class ModelRequest:
    """A pinned context and bounded executor options, not a privilege grant."""

    context: ContextBundle
    model: str
    timeout_seconds: int = 120
    max_output_bytes: int = 65536


@dataclass(frozen=True)
class ModelResult:
    """Observed outcome; a successful reply is not verified or applied code."""

    status: RunStatus
    provider: str
    model: str
    reply: ModelReply | None = None
    usage: TokenUsage = TokenUsage()
    version: str | None = None
    error_code: str | None = None


class CapabilityState(Enum):
    """Three-valued observation; UNKNOWN must not act like a truthy permission."""

    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    UNKNOWN = "UNKNOWN"

    def __bool__(self) -> bool:
        raise TypeError("Compare capability states explicitly")


class ExecutionMode(str, Enum):
    """Candidate modes; naming a mode never grants execution authority."""

    CONTROLLED_PROPOSAL = "CONTROLLED_PROPOSAL"
    ISOLATED_AGENT = "ISOLATED_AGENT"


@dataclass(frozen=True)
class CapabilityEvidence:
    """One observed capability with bounded provenance, not a permission token."""

    state: CapabilityState = CapabilityState.UNKNOWN
    source: str = "unknown"
    reason_code: str | None = None
    limit: int | None = None


@dataclass(frozen=True)
class ExecutorIdentity:
    """A plugin and its observed installation; identity is unknown until probed."""

    plugin_id: str
    executable_path: str | None = None
    version: str | None = None
    verification: CapabilityEvidence = CapabilityEvidence()
    installation_fingerprint: str | None = None
    observed_at_utc: str | None = None


@dataclass(frozen=True)
class ModelCapability:
    """An exact model identifier with explicit evidence, never model routing."""

    model_id: str
    evidence: CapabilityEvidence = CapabilityEvidence()


@dataclass(frozen=True)
class ExecutorCapabilities:
    """Probe observations; no field alone authorizes model execution."""

    identity: ExecutorIdentity
    controlled_proposal: CapabilityEvidence = CapabilityEvidence()
    isolated_agent: CapabilityEvidence = CapabilityEvidence()
    tool_free_isolation: CapabilityEvidence = CapabilityEvidence()
    structured_output: CapabilityEvidence = CapabilityEvidence()
    usage_reporting: CapabilityEvidence = CapabilityEvidence()
    models: tuple[ModelCapability, ...] = ()
    error_code: str | None = None

    def mode_evidence(self, mode: ExecutionMode) -> CapabilityEvidence:
        """Keep mode observations separate from execution authorization."""
        if mode is ExecutionMode.CONTROLLED_PROPOSAL:
            return self.controlled_proposal
        if mode is ExecutionMode.ISOLATED_AGENT:
            return self.isolated_agent
        return CapabilityEvidence()

    def model_evidence(self, model_id: str) -> CapabilityEvidence:
        """Treat unobserved or conflicting model evidence as UNKNOWN."""
        matches = [model.evidence for model in self.models if model.model_id == model_id]
        return matches[0] if len(matches) == 1 else CapabilityEvidence()


@dataclass(frozen=True)
class ProbeCommandResult:
    """Private, bounded CLI observation; output must never become routine logs."""

    exit_code: int | None
    stdout: bytes = b""
    stderr: bytes = b""
    timed_out: bool = False
    output_exceeded: bool = False
    unavailable: bool = False
    unavailable_reason: str | None = None


class ProbeTransportProtocol(Protocol):
    """Run a fixed, non-model discovery command without an interactive shell."""

    def run(
        self,
        executable: Path,
        args: tuple[str, ...],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> ProbeCommandResult: ...


class ExecutorPlugin(Protocol):
    """Trusted-injected capability probe plus the existing model-result boundary."""

    def probe(self) -> ExecutorCapabilities: ...

    def execute(self, request: ModelRequest) -> ModelResult: ...


@dataclass(frozen=True)
class ExecutorSelectionRequest:
    """One pre-execution decision bound to SDD approval and exact model context."""

    plugin_id: str
    mode: ExecutionMode
    model_request: ModelRequest
    task: SelectedTask
    authorization: TaskAuthorization | None


@dataclass(frozen=True)
class ExecutorSelectionResult:
    """A refusal-only decision in the current unapproved execution policy."""

    status: RunStatus
    error_code: str
    plugin_id: str | None = None


class ExecutorSelectionProtocol(Protocol):
    """Resolve a trusted plugin's eligibility without running a model."""

    def select(self, request: ExecutorSelectionRequest) -> ExecutorSelectionResult: ...


class ModelExecutorProtocol(Protocol):
    """Provider adapters cannot implicitly gain source or shell permissions."""

    def execute(self, request: ModelRequest) -> ModelResult: ...


@dataclass(frozen=True)
class PilotContainmentAttestation:
    """Claimed host containment identity; never an executable permission token."""

    issuer: str
    policy_id: str
    workspace_sha256: str
    evidence_sha256: str
    observed_at_utc: str
    expires_at_utc: str


@dataclass(frozen=True)
class PilotSecurityRequest:
    """A proposed agent-mode task and external containment claim for inspection."""

    selection: ExecutorSelectionRequest
    workspace_sha256: str
    attestation: PilotContainmentAttestation | None = None


@dataclass(frozen=True)
class PilotSecurityResult:
    """Refusal-only feasibility result; never a launch authorization."""

    status: RunStatus
    error_code: str
