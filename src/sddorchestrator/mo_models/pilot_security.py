"""Refusal-only security feasibility checks for an unapproved live Codex pilot."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from sddorchestrator.mo_models.api import (
    ExecutionMode,
    PilotContainmentAttestation,
    PilotSecurityRequest,
    PilotSecurityResult,
    RunStatus,
)

_SHA40 = re.compile(r"[0-9a-f]{40}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_MAX_EVIDENCE_AGE = timedelta(seconds=60)


def _has_runtime_type(value: object, expected: type[object]) -> bool:
    """Check values supplied by external adapters despite static annotations."""
    return isinstance(value, expected)


def _matches(pattern: re.Pattern[str], value: object) -> bool:
    """Reject malformed external fields rather than raising a protocol error."""
    return isinstance(value, str) and pattern.fullmatch(value) is not None


class PilotSecurityPreflight:
    """Inspect candidate evidence without trusting it or allowing execution.

    The claimed attestation is not cryptographically authenticated and does not
    establish host containment. A separately approved host-side verifier and
    execution policy are required before any future code may authorize a launch.
    """

    def __init__(
        self,
        *,
        trusted_issuer: str | None = None,
        trusted_policy_id: str | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self._issuer = trusted_issuer
        self._policy = trusted_policy_id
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
            or auth.requirements_approved is not True
            or auth.implementation_authorized is not True
            or auth.workstream_id != task.workstream_id
            or auth.task_id != task.task_id
            or not set(task.dependencies).issubset(auth.verified_dependencies)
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
        if request.selection.mode is not ExecutionMode.ISOLATED_AGENT:
            return self._blocked("PILOT_MODE_NOT_AUTHORIZED")
        if not self._authorized_task(request):
            return self._blocked("PILOT_TASK_NOT_AUTHORIZED")
        if not _matches(_SHA256, request.workspace_sha256):
            return self._blocked("PILOT_WORKSPACE_UNVERIFIED")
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
        try:
            observed = datetime.fromisoformat(evidence.observed_at_utc)
            expires = datetime.fromisoformat(evidence.expires_at_utc)
            now = self._clock()
            if any(
                value.tzinfo is None or value.utcoffset() != timedelta(0)
                for value in (observed, expires, now)
            ):
                return self._blocked("PILOT_ATTESTATION_STALE")
            if not (
                timedelta(0) < expires - observed <= _MAX_EVIDENCE_AGE and observed <= now < expires
            ):
                return self._blocked("PILOT_ATTESTATION_STALE")
        except (ValueError, OverflowError, TypeError, OSError, RuntimeError):
            return self._blocked("PILOT_ATTESTATION_STALE")
        # Shape and freshness do not authenticate the issuer or contain a process.
        return self._blocked("PILOT_EXECUTION_NOT_AUTHORIZED")
