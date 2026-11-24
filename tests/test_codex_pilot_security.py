"""Deferred MVP02-LP-T01 refusal regressions; no Codex process is started."""

from __future__ import annotations

import os
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_models.api import (
    ExecutionMode,
    ExecutorSelectionRequest,
    ModelRequest,
    PilotContainmentAttestation,
    PilotSecurityRequest,
    RunStatus,
)
from sddorchestrator.mo_models.pilot_security import PilotSecurityPreflight
from sddorchestrator.mo_sdd.api import SelectedTask, TaskAuthorization

_NOW = datetime(2026, 11, 24, 8, 0, tzinfo=timezone.utc)
_WORKSPACE = "a" * 64


def proposal() -> PilotSecurityRequest:
    task = SelectedTask(
        task_id="MVP02-LP-T01",
        workstream_id="mvp-02-codex-live-pilot",
        base_commit="b" * 40,
        branch="feature/mvp02-codex-live-pilot-spec",
        subspec_path=Path("docs/specs/planned/codex-live-pilot/subspec.md"),
        plan_path=Path(
            "docs/specs/planned/codex-live-pilot/task_impl_plan_01_security_feasibility.md"
        ),
        task_type="GEN_CODE",
        area="CODE",
        run_type="DEVELOP",
        dependencies=(),
        requirements=("LP-R01", "LP-R02"),
        feature_ids=("EXECUTION.PLUGINS", "OBS.USAGE"),
        task_section="synthetic fixture",
        plan_text="synthetic fixture",
    )
    context = ContextBundle(
        repository=Path("/synthetic-repository"),
        task_id=task.task_id,
        base_commit=task.base_commit,
        branch=task.branch,
        area=task.area,
        task_type=task.task_type,
        run_type=task.run_type,
        feature_ids=task.feature_ids,
        files=(),
        manifest_sha256="c" * 64,
        byte_count=0,
        change_paths=(),
    )
    selection = ExecutorSelectionRequest(
        plugin_id="codex_cli",
        mode=ExecutionMode.ISOLATED_AGENT,
        model_request=ModelRequest(context=context, model="synthetic-model"),
        task=task,
        authorization=TaskAuthorization(
            workstream_id=task.workstream_id,
            task_id=task.task_id,
            requirements_approved=True,
            implementation_authorized=True,
            verified_dependencies=frozenset(),
        ),
    )
    return PilotSecurityRequest(selection=selection, workspace_sha256=_WORKSPACE)


def attestation(when: datetime = _NOW) -> PilotContainmentAttestation:
    return PilotContainmentAttestation(
        issuer="trusted-host",
        policy_id="pilot-disposable-v1",
        workspace_sha256=_WORKSPACE,
        evidence_sha256="d" * 64,
        observed_at_utc=when.isoformat(),
        expires_at_utc=(when + timedelta(seconds=30)).isoformat(),
    )


class PilotSecurityFeasibilityTests(TestCase):
    def setUp(self) -> None:
        self.preflight = PilotSecurityPreflight(
            trusted_issuer="trusted-host",
            trusted_policy_id="pilot-disposable-v1",
            clock=lambda: _NOW,
        )

    def test_missing_isolation_attestation_blocks(self) -> None:
        observed = self.preflight.inspect(proposal())
        self.assertEqual(RunStatus.BLOCKED, observed.status)
        self.assertEqual("PILOT_ISOLATION_UNVERIFIED", observed.error_code)

    def test_untrusted_or_stale_policy_evidence_blocks(self) -> None:
        request = proposal()
        untrusted = replace(attestation(), issuer="untrusted-plugin")
        observed = self.preflight.inspect(replace(request, attestation=untrusted))
        self.assertEqual("PILOT_ATTESTATION_UNTRUSTED", observed.error_code)
        stale = attestation(_NOW - timedelta(minutes=2))
        observed = self.preflight.inspect(replace(request, attestation=stale))
        self.assertEqual("PILOT_ATTESTATION_STALE", observed.error_code)

    def test_workspace_rebinding_and_missing_policy_block(self) -> None:
        request = replace(proposal(), attestation=attestation())
        drifted = replace(request, workspace_sha256="e" * 64)
        self.assertEqual("PILOT_WORKSPACE_CHANGED", self.preflight.inspect(drifted).error_code)
        unconfigured = PilotSecurityPreflight(clock=lambda: _NOW)
        self.assertEqual("PILOT_POLICY_NOT_APPROVED", unconfigured.inspect(request).error_code)

    def test_ambient_credentials_do_not_authorize_execution(self) -> None:
        request = replace(proposal(), attestation=attestation())
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fixture-secret"}):
            observed = self.preflight.inspect(request)
        self.assertEqual(RunStatus.BLOCKED, observed.status)
        self.assertEqual("PILOT_EXECUTION_NOT_AUTHORIZED", observed.error_code)

    def test_task_scope_and_mode_still_block(self) -> None:
        request = proposal()
        without_auth = replace(request.selection, authorization=None)
        self.assertEqual(
            "PILOT_TASK_NOT_AUTHORIZED",
            self.preflight.inspect(replace(request, selection=without_auth)).error_code,
        )
        changed = replace(request.selection.model_request.context, base_commit="f" * 40)
        bad_context = replace(
            request.selection,
            model_request=replace(request.selection.model_request, context=changed),
        )
        self.assertEqual(
            "PILOT_TASK_NOT_AUTHORIZED",
            self.preflight.inspect(replace(request, selection=bad_context)).error_code,
        )
        controlled = replace(request.selection, mode=ExecutionMode.CONTROLLED_PROPOSAL)
        self.assertEqual(
            "PILOT_MODE_NOT_AUTHORIZED",
            self.preflight.inspect(replace(request, selection=controlled)).error_code,
        )
