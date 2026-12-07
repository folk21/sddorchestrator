"""Provider-neutral model request, reply, usage and outcome contracts."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol

from sddorchestrator.mo_context.api import BatchContextArchive, ContextBundle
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
    NATIVE_PROPOSAL_AGENT = "NATIVE_PROPOSAL_AGENT"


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
    native_proposal_agent: CapabilityEvidence = CapabilityEvidence()

    def mode_evidence(self, mode: ExecutionMode) -> CapabilityEvidence:
        """Keep mode observations separate from execution authorization."""
        if mode is ExecutionMode.CONTROLLED_PROPOSAL:
            return self.controlled_proposal
        if mode is ExecutionMode.ISOLATED_AGENT:
            return self.isolated_agent
        if mode is ExecutionMode.NATIVE_PROPOSAL_AGENT:
            return self.native_proposal_agent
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
class PilotNativeProtectionEvidence:
    """Claimed observations of native protections, not authenticated proof."""

    issuer: str
    policy_id: str
    policy_sha256: str
    workspace_sha256: str
    context_manifest_sha256: str
    base_commit: str
    installation_fingerprint: str
    evidence_sha256: str
    observed_at_utc: str
    expires_at_utc: str
    private_workspace_verified: bool = False
    scoped_context_verified: bool = False
    read_only_sandbox_verified: bool = False
    protected_write_denial_verified: bool = False
    protected_state_unchanged: bool = False
    minimal_environment_verified: bool = False
    tool_policy_verified: bool = False


@dataclass(frozen=True)
class PilotNativeRiskApproval:
    """Separate host-supplied decision for an exact policy and installation."""

    policy_id: str
    policy_sha256: str
    installation_fingerprint: str
    chatgpt_auth_approved: bool = False
    residual_read_risk_accepted: bool = False
    residual_credential_risk_accepted: bool = False
    residual_process_risk_accepted: bool = False
    residual_network_risk_accepted: bool = False


@dataclass(frozen=True)
class PilotSecurityRequest:
    """A proposed agent-mode task and mode-specific evidence for inspection."""

    selection: ExecutorSelectionRequest
    workspace_sha256: str
    attestation: PilotContainmentAttestation | None = None
    native_evidence: PilotNativeProtectionEvidence | None = None


@dataclass(frozen=True)
class PilotSecurityResult:
    """Refusal-only feasibility result; never a launch authorization."""

    status: RunStatus
    error_code: str


@dataclass(frozen=True)
class PilotLaunchReview:
    """Bounded diagnostic evidence, never effective exec or launch authorization."""

    reason: str
    model_ids: tuple[str, ...] = ()
    installation_fingerprint: str | None = None
    candidate_argv_sha256: str | None = None
    selected_model: str | None = None


class PilotCaptureStatus(str, Enum):
    """Observed transport outcome, never a permission to run or apply changes."""

    BLOCKED = "BLOCKED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    CANCELLED = "CANCELLED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class PilotTransportLimits:
    """Finite limits for one candidate CLI attempt and its captured event stream."""

    timeout_seconds: int = 120
    max_output_bytes: int = 65536
    max_event_bytes: int = 8192
    max_events: int = 128
    max_attempts: int = 1
    max_workspace_bytes: int = 1048576
    max_input_tokens: int = 100000
    max_output_tokens: int = 10000


@dataclass(frozen=True)
class PilotWorkspaceLease:
    """Opaque claimed disposable workspace; not proof of containment or permission."""

    workspace_sha256: str
    manifest_sha256: str
    containment_evidence_sha256: str


@dataclass(frozen=True)
class PilotTransportRequest:
    """Candidate model call, retaining independent security inspection."""

    security: PilotSecurityRequest
    limits: PilotTransportLimits = PilotTransportLimits()


@dataclass(frozen=True)
class PilotCapturedProcess:
    """Private, already-observed CLI bytes and independent process/cleanup facts."""

    stdout: bytes = b""
    stderr_size_bytes: int = 0
    exit_code: int | None = None
    process_started: bool = False
    timed_out: bool = False
    cancelled: bool = False
    output_exceeded: bool = False
    cleanup_confirmed: bool = False
    attempts: int = 0
    elapsed_ms: int | None = None
    workspace_bytes: int | None = None


@dataclass(frozen=True)
class PilotTransportObservation:
    """Sanitized synthetic or captured outcome; no raw text or launch authority."""

    status: PilotCaptureStatus
    error_code: str | None = None
    event_count: int = 0
    terminal_event: str | None = None
    usage: TokenUsage = TokenUsage()


@dataclass(frozen=True)
class PilotSyntheticCanaryResult:
    """Sanitized operator experiment result, never an effective-policy attestation."""

    review: PilotLaunchReview
    observation: PilotTransportObservation | None = None


class PilotSecurityInspectorProtocol(Protocol):
    """Inspect a proposed launch; this protocol cannot itself grant execution."""

    def inspect(self, request: PilotSecurityRequest) -> PilotSecurityResult: ...


def default_pilot_security_inspector() -> PilotSecurityInspectorProtocol:
    """Provide the refusal-only production gate through the public module API."""
    from sddorchestrator.mo_models.pilot_security import PilotSecurityPreflight

    return PilotSecurityPreflight()


class PilotWorkspaceLifecycleProtocol(Protocol):
    """Trusted host seam for disposable workspace preparation and cleanup."""

    def prepare(self, request: PilotTransportRequest) -> PilotWorkspaceLease | None: ...

    def cleanup(self, lease: PilotWorkspaceLease) -> bool: ...


class PilotProcessCaptureProtocol(Protocol):
    """Trusted host seam for bounded process capture; no default live adapter."""

    def capture(
        self,
        request: PilotTransportRequest,
        lease: PilotWorkspaceLease,
    ) -> PilotCapturedProcess: ...


class PilotNativeFixtureVerifierProtocol(Protocol):
    """Trusted fixture gate for transport development, not a live authorization API."""

    def authorize_fixture(self, request: PilotTransportRequest) -> bool: ...

    def verify_fixture_state(
        self, request: PilotTransportRequest, lease: PilotWorkspaceLease
    ) -> bool: ...


@dataclass(frozen=True)
class PilotNativeTransportResult:
    """Sanitized outcome and private, untrusted proposal; never a handoff approval."""

    observation: PilotTransportObservation
    candidate: ModelResult | None = None


class PilotNativeFixtureTransportProtocol(Protocol):
    """Injectable offline transport composition; not a live executor plugin."""

    def execute(self, request: PilotTransportRequest) -> PilotNativeTransportResult: ...


class PilotEventTransportProtocol(Protocol):
    """Conservative pilot entry point, distinct from a live executor plugin."""

    def execute(self, request: PilotTransportRequest) -> PilotTransportObservation: ...


class BatchCodexProfileError(ValueError):
    """Sanitized failure when a batch Codex profile cannot be independently resolved."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class BatchCodexProfile:
    """Trusted alias mapping and finite attempt budgets; not a model permission."""

    alias: str
    model_id: str
    mode: ExecutionMode
    output_protocol: str
    timeout_seconds: int
    max_output_bytes: int
    max_input_tokens: int
    max_output_tokens: int


@dataclass(frozen=True)
class BatchCodexProfilePolicy:
    """Host-provided and installation-bound profiles, never sourced from an agent."""

    schema_version: int
    executable_version: str
    installation_fingerprint: str
    profiles: tuple[BatchCodexProfile, ...]


@dataclass(frozen=True)
class BatchCodexResolvedProfiles:
    """Verified observed capabilities for two aliases, not authorization to launch."""

    work: BatchCodexProfile
    retry: BatchCodexProfile
    identity: ExecutorIdentity


@dataclass(frozen=True)
class BatchCodexTransportRequest:
    """A pinned immutable archive and checked profile for an isolated transport."""

    archive: "BatchContextArchive"
    profile: BatchCodexProfile
    role: str


class BatchCodexTransportProtocol(Protocol):
    """Injectable transport seam; the built-in implementation never launches Codex."""

    def execute(self, request: BatchCodexTransportRequest) -> ModelResult: ...
