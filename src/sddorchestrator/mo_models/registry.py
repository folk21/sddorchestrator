"""Fixed-trust Codex registry and refusal-only pre-execution selection."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sddorchestrator.mo_models.api import (
    CapabilityEvidence,
    CapabilityState,
    ExecutionMode,
    ExecutorCapabilities,
    ExecutorIdentity,
    ExecutorPlugin,
    ExecutorSelectionRequest,
    ExecutorSelectionResult,
    ModelRequest,
    ModelResult,
    RunStatus,
)
from sddorchestrator.mo_models.codex_cli import CodexCliExecutor
from sddorchestrator.mo_models.codex_probe import CodexCliProbe, fingerprint_executable

_SHA = re.compile(r"[0-9a-f]{40}\Z")
_FINGERPRINT = re.compile(r"[0-9a-f]{64}\Z")
_VERSION = re.compile(r"\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.]+)?\Z")
_MAX_AGE = timedelta(seconds=60)


def _matches_runtime_type(value: object, expected: type[object]) -> bool:
    """Validate untrusted plugin values despite their declared protocol types."""
    return isinstance(value, expected)


class CodexCliPlugin:
    """Compose a metadata-only Codex probe with the still-blocked executor."""

    def __init__(self, probe: CodexCliProbe | None = None) -> None:
        self._probe = probe if probe is not None else CodexCliProbe()
        self._executor = CodexCliExecutor()

    def probe(self) -> ExecutorCapabilities:
        return self._probe.probe()

    def execute(self, request: ModelRequest) -> ModelResult:
        return self._executor.execute(request)


class TrustedExecutorRegistry:
    """Inspect only a composed Codex plugin, never dispatch or widen privileges.

    The registry deliberately contains no executable selection success path:
    standalone isolation attestation and activation need a later approved task.
    """

    def __init__(
        self,
        codex: ExecutorPlugin | None = None,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self._codex: ExecutorPlugin = codex if codex is not None else CodexCliPlugin()
        self._clock = clock

    @staticmethod
    def _blocked(code: str, plugin_id: str | None = None) -> ExecutorSelectionResult:
        return ExecutorSelectionResult(
            status=RunStatus.BLOCKED, error_code=code, plugin_id=plugin_id
        )

    @staticmethod
    def _task_verified(request: ExecutorSelectionRequest) -> bool:
        """Require both trusted task selection and the separate operator decision."""
        task = request.task
        auth = request.authorization
        context = request.model_request.context
        if (
            auth is None
            or auth.requirements_approved is not True
            or auth.implementation_authorized is not True
            or auth.workstream_id != task.workstream_id
            or auth.task_id != task.task_id
            or not set(task.dependencies).issubset(auth.verified_dependencies)
            or _SHA.fullmatch(task.base_commit) is None
            or not task.branch
            or not request.model_request.model.strip()
        ):
            return False
        return (
            context.task_id == task.task_id
            and context.base_commit == task.base_commit
            and context.branch == task.branch
            and context.area == task.area
            and context.task_type == task.task_type
            and context.run_type == task.run_type
            and context.feature_ids == task.feature_ids
        )

    def _identity_refusal(self, observed: ExecutorCapabilities) -> str | None:
        """Recheck the observed executable on disk rather than trust a cached stat."""
        identity = observed.identity
        if (
            not _matches_runtime_type(identity, ExecutorIdentity)
            or not _matches_runtime_type(identity.verification, CapabilityEvidence)
            or observed.error_code is not None
            or identity.plugin_id != "codex_cli"
            or identity.verification.state is not CapabilityState.SUPPORTED
            or not isinstance(identity.executable_path, str)
            or not isinstance(identity.version, str)
            or _VERSION.fullmatch(identity.version) is None
            or not isinstance(identity.installation_fingerprint, str)
            or _FINGERPRINT.fullmatch(identity.installation_fingerprint) is None
            or not isinstance(identity.observed_at_utc, str)
        ):
            return "EXECUTOR_IDENTITY_UNVERIFIED"
        try:
            timestamp = datetime.fromisoformat(identity.observed_at_utc)
            now = self._clock()
            if (
                timestamp.tzinfo is None
                or timestamp.utcoffset() != timedelta(0)
                or now.tzinfo is None
                or now.utcoffset() is None
            ):
                return "EXECUTOR_OBSERVATION_STALE"
            elapsed = now.astimezone(timezone.utc) - timestamp
            if not timedelta(0) <= elapsed <= _MAX_AGE:
                return "EXECUTOR_OBSERVATION_STALE"
        except (OSError, ValueError, OverflowError, TypeError, RuntimeError):
            return "EXECUTOR_OBSERVATION_STALE"
        try:
            path = Path(identity.executable_path)
            if not path.is_absolute() or path.is_symlink():
                return "EXECUTOR_INSTALLATION_CHANGED"
            if path.resolve(strict=True) != path:
                return "EXECUTOR_INSTALLATION_CHANGED"
            if fingerprint_executable(path) != identity.installation_fingerprint:
                return "EXECUTOR_INSTALLATION_CHANGED"
        except (OSError, ValueError, RuntimeError):
            return "EXECUTOR_INSTALLATION_CHANGED"
        return None

    def verify_installation(self, observed: ExecutorCapabilities) -> str | None:
        """Verify pinned Codex identity without granting an execution capability."""
        return self._identity_refusal(observed)

    def select(self, request: ExecutorSelectionRequest) -> ExecutorSelectionResult:
        """Return stable refusal codes; never call an executor's execute method."""
        if request.plugin_id != "codex_cli":
            return self._blocked("EXECUTOR_UNREGISTERED")
        if not self._task_verified(request):
            return self._blocked("EXECUTOR_TASK_UNAUTHORIZED", request.plugin_id)
        if request.mode is ExecutionMode.ISOLATED_AGENT:
            return self._blocked("AGENT_MODE_NOT_AUTHORIZED", request.plugin_id)
        if request.mode is not ExecutionMode.CONTROLLED_PROPOSAL:
            return self._blocked("EXECUTOR_MODE_UNSUPPORTED", request.plugin_id)
        try:
            observed = self._codex.probe()
        except Exception:
            return self._blocked("EXECUTOR_PROBE_UNAVAILABLE", request.plugin_id)
        if not _matches_runtime_type(observed, ExecutorCapabilities):
            return self._blocked("EXECUTOR_IDENTITY_UNVERIFIED", request.plugin_id)
        refusal = self._identity_refusal(observed)
        if refusal is not None:
            return self._blocked(refusal, request.plugin_id)
        try:
            if (
                observed.model_evidence(request.model_request.model).state
                is not CapabilityState.SUPPORTED
            ):
                return self._blocked("EXECUTOR_MODEL_UNVERIFIED", request.plugin_id)
            if observed.mode_evidence(request.mode).state is not CapabilityState.SUPPORTED:
                return self._blocked("EXECUTOR_MODE_UNVERIFIED", request.plugin_id)
            if observed.structured_output.state is not CapabilityState.SUPPORTED:
                return self._blocked("EXECUTOR_OUTPUT_UNVERIFIED", request.plugin_id)
            if observed.tool_free_isolation.state is not CapabilityState.SUPPORTED:
                return self._blocked("TOOL_FREE_ISOLATION_UNVERIFIED", request.plugin_id)
        except (AttributeError, TypeError, ValueError):
            return self._blocked("EXECUTOR_CAPABILITIES_INVALID", request.plugin_id)
        # A plugin's own capability claims cannot replace independent isolation proof.
        return self._blocked("CONTROLLED_PROOF_NOT_AUTHORIZED", request.plugin_id)
