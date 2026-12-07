"""Refusal-only security feasibility checks for an unapproved live Codex pilot."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import cast

from sddorchestrator.mo_models.api import (
    ExecutionMode,
    PilotCapturedProcess,
    PilotContainmentAttestation,
    PilotNativeProtectionEvidence,
    PilotNativeRiskApproval,
    PilotSecurityRequest,
    PilotSecurityResult,
    RunStatus,
)

_SHA40 = re.compile(r"[0-9a-f]{40}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_MAX_EVIDENCE_AGE = timedelta(seconds=60)

# Candidate controls for the operator-observed CLI version, not a compatibility range.
_CANDIDATE_DISABLED_FEATURES = (
    "apps",
    "browser_use",
    "browser_use_external",
    "browser_use_full_cdp_access",
    "computer_use",
    "hooks",
    "image_generation",
    "in_app_browser",
    "multi_agent",
    "multi_agent_v2",
    "plugins",
    "remote_plugin",
    "skill_mcp_dependency_install",
    "skill_search",
)
_CANDIDATE_CONFIG = (
    'approval_policy="never"',
    # Codex 0.171.0 can rebuild headless config when AutoReview is selected.
    'approvals_reviewer="user"',
    'model_provider="openai"',
    'forced_login_method="chatgpt"',
    'web_search="disabled"',
    'shell_environment_policy.inherit="none"',
)
_INVENTORY_MAX_BYTES = 65536
# Raw model entries include instruction templates, unlike the compact ID result.
CANDIDATE_CATALOG_MAX_BYTES = 2 * 1024 * 1024
_FEATURE_ROW = re.compile(
    r"([a-z0-9_.]+)\s+(?:stable|deprecated|removed|experimental|under development)"
    r"\s+(true|false)\Z"
)


def candidate_tool_policy_args() -> tuple[str, ...]:
    """Use the same explicit candidate overrides in diagnostics and exec argv."""
    return tuple(
        argument
        for value in (
            *_CANDIDATE_CONFIG,
            *(f"features.{name}=false" for name in _CANDIDATE_DISABLED_FEATURES),
        )
        for argument in ("-c", value)
    )


def _inventory_text(
    capture: PilotCapturedProcess, *, maximum: int = _INVENTORY_MAX_BYTES
) -> str | None:
    """Accept only bounded, complete, warning-free diagnostic observations."""
    if (
        capture.process_started is not True
        or capture.cleanup_confirmed is not True
        or capture.attempts != 1
        or capture.exit_code != 0
        or capture.timed_out is not False
        or capture.cancelled is not False
        or capture.output_exceeded is not False
        or capture.stderr_size_bytes != 0
        or capture.workspace_bytes is None
        or not 0 <= capture.workspace_bytes <= 1048576
        or not 0 < len(capture.stdout) <= maximum
    ):
        return None
    try:
        return capture.stdout.decode("utf-8", errors="strict").strip()
    except UnicodeDecodeError:
        return None


def inspect_candidate_tool_inventory(
    version: PilotCapturedProcess,
    features: PilotCapturedProcess,
    mcp: PilotCapturedProcess,
) -> str:
    """Classify observed metadata only; never establish effective exec protection.

    The caller must independently pin the executable, exact argv, environment
    and observation freshness. No raw diagnostic data is returned or logged.
    """
    if _inventory_text(version) != "codex-cli 0.171.0":
        return "PILOT_CANDIDATE_VERSION_UNVERIFIED"
    text = _inventory_text(features)
    if text is None:
        return "PILOT_FEATURE_INVENTORY_UNVERIFIED"
    observed: dict[str, str] = {}
    for row in text.splitlines():
        match = _FEATURE_ROW.fullmatch(row)
        if match is None or match[1] in observed:
            return "PILOT_FEATURE_INVENTORY_UNVERIFIED"
        observed[match[1]] = match[2]
    if any(name not in observed for name in _CANDIDATE_DISABLED_FEATURES):
        return "PILOT_FEATURE_INVENTORY_UNVERIFIED"
    if any(observed[name] != "false" for name in _CANDIDATE_DISABLED_FEATURES):
        return "PILOT_FEATURE_POLICY_MISMATCH"
    mcp_text = _inventory_text(mcp)
    if mcp_text is None:
        return "PILOT_MCP_INVENTORY_UNVERIFIED"
    if mcp_text != "No MCP servers configured yet. Try `codex mcp add my-tool -- my-command`.":
        return "PILOT_MCP_INVENTORY_NOT_EMPTY"
    return "PILOT_CANDIDATE_INVENTORY_MATCHED"


def inspect_candidate_doctor(capture: PilotCapturedProcess) -> str:
    """Classify only the observed configuration summary, not the exec policy."""
    text = _inventory_text(capture)
    if text is None:
        return "PILOT_DOCTOR_CAPTURE_UNVERIFIED"
    lines = text.splitlines()
    if lines.count("Configuration") != 1:
        return "PILOT_DOCTOR_SUMMARY_UNVERIFIED"
    rows: list[tuple[str, str, str]] = []
    for line in lines[lines.index("Configuration") + 1 :]:
        if not line.strip():
            break
        match = re.fullmatch(r"\s+([✓⚠✗○↑])\s+(\S+)\s+(.+)", line)
        if match is None:
            return "PILOT_DOCTOR_SUMMARY_UNVERIFIED"
        rows.append((match[1], match[2], match[3].strip()))
    for name, expected in (
        ("auth", [("✓", "auth is configured")]),
        ("mcp", [("✓", "no MCP servers configured")]),
        (
            "sandbox",
            [
                ("✓", "restricted fs + restricted network · approval Never"),
                ("✓", "no explicit filesystem paths to probe"),
            ],
        ),
    ):
        if [(mark, value) for mark, key, value in rows if key == name] != expected:
            return "PILOT_DOCTOR_POLICY_UNVERIFIED"
    if any(key not in {"config", "auth", "mcp", "sandbox"} for _, key, _ in rows):
        return "PILOT_DOCTOR_SUMMARY_UNVERIFIED"
    # A generic config warning is retained as uncertainty, not promoted to an exec pass.
    config = [(mark, value) for mark, key, value in rows if key == "config"]
    if config not in (
        [("✓", "loaded")],
        [("✓", "config loaded")],
        [("⚠", "config loaded")],
    ):
        return "PILOT_DOCTOR_POLICY_UNVERIFIED"
    return "PILOT_DOCTOR_SUMMARY_MATCHED"


def _unique_catalog_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("PILOT_CATALOG_DUPLICATE_FIELD")
    return result


def inspect_candidate_model_catalog(capture: PilotCapturedProcess) -> tuple[str, ...]:
    """Extract bounded exact IDs, not model availability or entitlement claims."""
    text = _inventory_text(capture, maximum=CANDIDATE_CATALOG_MAX_BYTES)
    if text is None:
        return ()
    try:
        parsed: object = json.loads(text, object_pairs_hook=_unique_catalog_object)
    except (ValueError, RecursionError):
        return ()
    if not isinstance(parsed, dict):
        return ()
    raw_entries = cast(dict[str, object], parsed).get("models")
    if not isinstance(raw_entries, list):
        return ()
    entries = cast(list[object], raw_entries)
    if not 1 <= len(entries) <= 128:
        return ()
    models: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            return ()
        slug = cast(dict[str, object], entry).get("slug")
        if (
            not isinstance(slug, str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", slug) is None
        ):
            return ()
        if slug in models:
            return ()
        models.append(slug)
    return tuple(models)


def _has_runtime_type(value: object, expected: type[object]) -> bool:
    """Check values supplied by external adapters despite static annotations."""
    return isinstance(value, expected)


def _matches(pattern: re.Pattern[str], value: object) -> bool:
    """Reject malformed external fields rather than raising a protocol error."""
    return isinstance(value, str) and pattern.fullmatch(value) is not None


class PilotSecurityPreflight:
    """Inspect candidate evidence without trusting it or allowing execution.

    Neither containment nor native protection claims authenticate their issuer
    or establish actual protections. A separately approved host-side verifier
    and execution policy are required before any future launch.
    """

    def __init__(
        self,
        *,
        trusted_issuer: str | None = None,
        trusted_policy_id: str | None = None,
        native_risk_approval: PilotNativeRiskApproval | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self._issuer = trusted_issuer
        self._policy = trusted_policy_id
        self._native_risk_approval = native_risk_approval
        self._clock = clock

    @staticmethod
    def _blocked(reason: str) -> PilotSecurityResult:
        return PilotSecurityResult(RunStatus.BLOCKED, reason)

    @staticmethod
    def _authorized_task(request: PilotSecurityRequest) -> bool:
        selection = request.selection
        task = selection.task
        auth = selection.authorization
        context = selection.model_request.context
        if (
            auth is None
            or not auth.authorizes(context.repository, task)
            or not _matches(_SHA40, task.base_commit)
            or not task.branch
            or not selection.model_request.model.strip()
        ):
            return False
        return (
            selection.plugin_id == "codex_cli"
            and context.task_id == task.task_id
            and context.base_commit == task.base_commit
            and context.branch == task.branch
            and context.task_type == task.task_type
            and context.area == task.area
            and context.run_type == task.run_type
            and context.feature_ids == task.feature_ids
        )

    def inspect(self, request: PilotSecurityRequest) -> PilotSecurityResult:
        """Reject missing or untrusted evidence; valid shapes remain non-operative."""
        if (
            request.selection.mode is not ExecutionMode.ISOLATED_AGENT
            and request.selection.mode is not ExecutionMode.NATIVE_PROPOSAL_AGENT
        ):
            return self._blocked("PILOT_MODE_NOT_AUTHORIZED")
        if not self._authorized_task(request):
            return self._blocked("PILOT_TASK_NOT_AUTHORIZED")
        if not _matches(_SHA256, request.workspace_sha256):
            return self._blocked("PILOT_WORKSPACE_UNVERIFIED")
        if request.selection.mode is ExecutionMode.NATIVE_PROPOSAL_AGENT:
            return self._inspect_native(request)
        if request.native_evidence is not None:
            return self._blocked("PILOT_MODE_EVIDENCE_MISMATCH")
        evidence = request.attestation
        if evidence is None:
            return self._blocked("PILOT_ISOLATION_UNVERIFIED")
        if not _has_runtime_type(evidence, PilotContainmentAttestation):
            return self._blocked("PILOT_ATTESTATION_INVALID")
        if self._issuer is None or self._policy is None:
            return self._blocked("PILOT_POLICY_NOT_APPROVED")
        if (
            not _matches(_ID, evidence.issuer)
            or not _matches(_ID, evidence.policy_id)
            or not _matches(_SHA256, evidence.workspace_sha256)
            or not _matches(_SHA256, evidence.evidence_sha256)
        ):
            return self._blocked("PILOT_ATTESTATION_INVALID")
        if evidence.issuer != self._issuer or evidence.policy_id != self._policy:
            return self._blocked("PILOT_ATTESTATION_UNTRUSTED")
        if evidence.workspace_sha256 != request.workspace_sha256:
            return self._blocked("PILOT_WORKSPACE_CHANGED")
        if not self._fresh(evidence.observed_at_utc, evidence.expires_at_utc):
            return self._blocked("PILOT_ATTESTATION_STALE")
        # Shape and freshness do not authenticate the issuer or contain a process.
        return self._blocked("PILOT_EXECUTION_NOT_AUTHORIZED")

    def _fresh(self, observed_at: str, expires_at: str) -> bool:
        try:
            observed = datetime.fromisoformat(observed_at)
            expires = datetime.fromisoformat(expires_at)
            now = self._clock()
            if any(
                value.tzinfo is None or value.utcoffset() != timedelta(0)
                for value in (observed, expires, now)
            ):
                return False
            return (
                timedelta(0) < expires - observed <= _MAX_EVIDENCE_AGE and observed <= now < expires
            )
        except (ValueError, OverflowError, TypeError, OSError, RuntimeError, AttributeError):
            return False

    def _inspect_native(self, request: PilotSecurityRequest) -> PilotSecurityResult:
        if request.attestation is not None:
            return self._blocked("PILOT_MODE_EVIDENCE_MISMATCH")
        evidence = request.native_evidence
        if evidence is None:
            return self._blocked("PILOT_NATIVE_PROTECTION_UNVERIFIED")
        if not _has_runtime_type(evidence, PilotNativeProtectionEvidence):
            return self._blocked("PILOT_NATIVE_EVIDENCE_INVALID")
        if (
            not _matches(_ID, evidence.issuer)
            or not _matches(_ID, evidence.policy_id)
            or not _matches(_SHA40, evidence.base_commit)
            or not all(
                _matches(_SHA256, digest)
                for digest in (
                    evidence.policy_sha256,
                    evidence.workspace_sha256,
                    evidence.context_manifest_sha256,
                    evidence.installation_fingerprint,
                    evidence.evidence_sha256,
                )
            )
        ):
            return self._blocked("PILOT_NATIVE_EVIDENCE_INVALID")
        if self._issuer is None or self._policy is None:
            return self._blocked("PILOT_POLICY_NOT_APPROVED")
        if evidence.issuer != self._issuer or evidence.policy_id != self._policy:
            return self._blocked("PILOT_NATIVE_EVIDENCE_UNTRUSTED")
        if evidence.workspace_sha256 != request.workspace_sha256:
            return self._blocked("PILOT_WORKSPACE_CHANGED")
        context = request.selection.model_request.context
        if (
            evidence.base_commit != context.base_commit
            or evidence.context_manifest_sha256 != context.manifest_sha256
        ):
            return self._blocked("PILOT_NATIVE_SOURCE_CHANGED")
        if not self._fresh(evidence.observed_at_utc, evidence.expires_at_utc):
            return self._blocked("PILOT_NATIVE_EVIDENCE_STALE")
        if not all(
            value is True
            for value in (
                evidence.private_workspace_verified,
                evidence.scoped_context_verified,
                evidence.read_only_sandbox_verified,
                evidence.protected_write_denial_verified,
                evidence.protected_state_unchanged,
                evidence.minimal_environment_verified,
                evidence.tool_policy_verified,
            )
        ):
            return self._blocked("PILOT_NATIVE_PROTECTION_UNVERIFIED")
        approval = self._native_risk_approval
        if (
            approval is None
            or not _has_runtime_type(approval, PilotNativeRiskApproval)
            or approval.policy_id != evidence.policy_id
            or approval.policy_sha256 != evidence.policy_sha256
            or approval.installation_fingerprint != evidence.installation_fingerprint
        ):
            return self._blocked("PILOT_NATIVE_RISK_NOT_APPROVED")
        if approval.chatgpt_auth_approved is not True:
            return self._blocked("PILOT_NATIVE_AUTH_NOT_APPROVED")
        if not all(
            value is True
            for value in (
                approval.residual_read_risk_accepted,
                approval.residual_credential_risk_accepted,
                approval.residual_process_risk_accepted,
                approval.residual_network_risk_accepted,
            )
        ):
            return self._blocked("PILOT_NATIVE_RISK_NOT_APPROVED")
        # Consistent claims and policy approval still do not verify the live installation,
        # model entitlement, effective protection, or a separate live invocation decision.
        return self._blocked("PILOT_EXECUTION_NOT_AUTHORIZED")
