"""Deferred MVP02-LP-T01 refusal regressions; no Codex process is started."""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import sys
import tempfile
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_models.api import (
    CapabilityState,
    ExecutionMode,
    ExecutorCapabilities,
    ExecutorIdentity,
    ExecutorSelectionRequest,
    ModelRequest,
    PilotCapturedProcess,
    PilotCaptureStatus,
    PilotContainmentAttestation,
    PilotNativeProtectionEvidence,
    PilotNativeRiskApproval,
    PilotSecurityRequest,
    PilotTransportLimits,
    RunStatus,
)
from sddorchestrator.mo_models.native_process import (
    candidate_codex_args,
    capture_bounded_process,
    inspect_local_candidate_policy,
    inspect_local_launch_review,
    inspect_local_native_canary,
    run_local_synthetic_canary,
)
from sddorchestrator.mo_models.pilot_security import (
    CANDIDATE_CATALOG_MAX_BYTES,
    PilotSecurityPreflight,
    candidate_tool_policy_args,
    inspect_candidate_doctor,
    inspect_candidate_model_catalog,
    inspect_candidate_tool_inventory,
)
from sddorchestrator.mo_models.registry import TrustedExecutorRegistry
from sddorchestrator.mo_sdd.api import SelectedTask, TaskAuthorization

_NOW = datetime(2026, 11, 24, 8, 0, tzinfo=timezone.utc)
_WORKSPACE = "a" * 64


def proposal() -> PilotSecurityRequest:
    task = SelectedTask(
        task_id="MVP02-LP-T01",
        workstream_id="mvp-02-codex-live-pilot",
        base_commit="b" * 40,
        branch="feature/mvp02-codex-live-pilot-spec",
        subspec_path=Path("docs/specs/active/codex-live-pilot/subspec.md"),
        plan_path=Path(
            "docs/specs/active/codex-live-pilot/task_impl_plan_01_security_feasibility.md"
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
            repository=context.repository.resolve(),
            source_commit=task.base_commit,
            source_branch=task.branch,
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


class NativePilotSecurityFeasibilityTests(TestCase):
    def setUp(self) -> None:
        request = proposal()
        self.request = replace(
            request,
            selection=replace(request.selection, mode=ExecutionMode.NATIVE_PROPOSAL_AGENT),
        )
        self.evidence = PilotNativeProtectionEvidence(
            issuer="trusted-host",
            policy_id="native-proposal-v1",
            policy_sha256="1" * 64,
            workspace_sha256=_WORKSPACE,
            context_manifest_sha256=request.selection.model_request.context.manifest_sha256,
            base_commit=request.selection.task.base_commit,
            installation_fingerprint="2" * 64,
            evidence_sha256="3" * 64,
            observed_at_utc=_NOW.isoformat(),
            expires_at_utc=(_NOW + timedelta(seconds=30)).isoformat(),
            private_workspace_verified=True,
            scoped_context_verified=True,
            read_only_sandbox_verified=True,
            protected_write_denial_verified=True,
            protected_state_unchanged=True,
            minimal_environment_verified=True,
            tool_policy_verified=True,
        )
        self.approval = PilotNativeRiskApproval(
            policy_id=self.evidence.policy_id,
            policy_sha256=self.evidence.policy_sha256,
            installation_fingerprint=self.evidence.installation_fingerprint,
            chatgpt_auth_approved=True,
            residual_read_risk_accepted=True,
            residual_credential_risk_accepted=True,
            residual_process_risk_accepted=True,
            residual_network_risk_accepted=True,
        )
        self.preflight = self.inspector(self.approval)

    def inspector(self, approval: PilotNativeRiskApproval | None) -> PilotSecurityPreflight:
        return PilotSecurityPreflight(
            trusted_issuer="trusted-host",
            trusted_policy_id="native-proposal-v1",
            native_risk_approval=approval,
            clock=lambda: _NOW,
        )

    def check_evidence(self, evidence: PilotNativeProtectionEvidence, code: str) -> None:
        result = self.preflight.inspect(replace(self.request, native_evidence=evidence))
        self.assertEqual(RunStatus.BLOCKED, result.status)
        self.assertEqual(code, result.error_code)

    def test_default_mode_capability_is_unknown_and_evidence_is_required(self) -> None:
        capabilities = ExecutorCapabilities(identity=ExecutorIdentity("codex_cli"))
        self.assertIs(
            CapabilityState.UNKNOWN,
            capabilities.mode_evidence(ExecutionMode.NATIVE_PROPOSAL_AGENT).state,
        )
        result = self.preflight.inspect(self.request)
        self.assertEqual(RunStatus.BLOCKED, result.status)
        self.assertEqual("PILOT_NATIVE_PROTECTION_UNVERIFIED", result.error_code)
        request = replace(self.request, native_evidence=self.evidence)
        self.assertEqual(
            "PILOT_POLICY_NOT_APPROVED", PilotSecurityPreflight().inspect(request).error_code
        )

    def test_untrusted_stale_and_rebound_native_evidence_blocks(self) -> None:
        for evidence, code in (
            (replace(self.evidence, issuer="other"), "PILOT_NATIVE_EVIDENCE_UNTRUSTED"),
            (replace(self.evidence, policy_id="other"), "PILOT_NATIVE_EVIDENCE_UNTRUSTED"),
            (replace(self.evidence, evidence_sha256="invalid"), "PILOT_NATIVE_EVIDENCE_INVALID"),
            (replace(self.evidence, workspace_sha256="e" * 64), "PILOT_WORKSPACE_CHANGED"),
            (replace(self.evidence, base_commit="e" * 40), "PILOT_NATIVE_SOURCE_CHANGED"),
            (
                replace(self.evidence, context_manifest_sha256="e" * 64),
                "PILOT_NATIVE_SOURCE_CHANGED",
            ),
            (
                replace(self.evidence, expires_at_utc=_NOW.isoformat()),
                "PILOT_NATIVE_EVIDENCE_STALE",
            ),
            (
                replace(self.evidence, observed_at_utc="invalid"),
                "PILOT_NATIVE_EVIDENCE_STALE",
            ),
            (
                replace(self.evidence, expires_at_utc=(_NOW + timedelta(seconds=61)).isoformat()),
                "PILOT_NATIVE_EVIDENCE_STALE",
            ),
            (replace(self.evidence, policy_sha256="e" * 64), "PILOT_NATIVE_RISK_NOT_APPROVED"),
            (
                replace(self.evidence, installation_fingerprint="e" * 64),
                "PILOT_NATIVE_RISK_NOT_APPROVED",
            ),
        ):
            with self.subTest(code=code, evidence=evidence):
                self.check_evidence(evidence, code)

    def test_each_required_protection_is_fail_closed(self) -> None:
        for evidence in (
            replace(self.evidence, private_workspace_verified=False),
            replace(self.evidence, scoped_context_verified=False),
            replace(self.evidence, read_only_sandbox_verified=False),
            replace(self.evidence, protected_write_denial_verified=False),
            replace(self.evidence, protected_state_unchanged=False),
            replace(self.evidence, minimal_environment_verified=False),
            replace(self.evidence, tool_policy_verified=False),
        ):
            with self.subTest(evidence=evidence):
                self.check_evidence(evidence, "PILOT_NATIVE_PROTECTION_UNVERIFIED")

    def test_risk_approval_is_separate_and_ambient_auth_is_insufficient(self) -> None:
        request = replace(self.request, native_evidence=self.evidence)
        with patch.dict(os.environ, {"OPENAI_API_KEY": "fixture-secret"}):
            for approval in (
                None,
                replace(self.approval, residual_read_risk_accepted=False),
                replace(self.approval, residual_credential_risk_accepted=False),
                replace(self.approval, residual_process_risk_accepted=False),
                replace(self.approval, residual_network_risk_accepted=False),
            ):
                with self.subTest(approval=approval):
                    result = self.inspector(approval).inspect(request)
                    self.assertEqual(RunStatus.BLOCKED, result.status)
                    self.assertEqual("PILOT_NATIVE_RISK_NOT_APPROVED", result.error_code)
        inspector = self.inspector(replace(self.approval, chatgpt_auth_approved=False))
        result = inspector.inspect(request)
        self.assertEqual("PILOT_NATIVE_AUTH_NOT_APPROVED", result.error_code)

    def test_native_claims_do_not_replace_task_approval_or_other_modes(self) -> None:
        request = replace(self.request, native_evidence=self.evidence)
        unauthorized = replace(request.selection, authorization=None)
        self.assertEqual(
            "PILOT_TASK_NOT_AUTHORIZED",
            self.preflight.inspect(replace(request, selection=unauthorized)).error_code,
        )
        self.assertEqual(
            "PILOT_MODE_EVIDENCE_MISMATCH",
            self.preflight.inspect(replace(request, attestation=attestation())).error_code,
        )
        self.assertEqual(
            "PILOT_MODE_EVIDENCE_MISMATCH",
            self.preflight.inspect(replace(proposal(), native_evidence=self.evidence)).error_code,
        )
        controlled = replace(request.selection, mode=ExecutionMode.CONTROLLED_PROPOSAL)
        self.assertEqual(
            "PILOT_MODE_NOT_AUTHORIZED",
            self.preflight.inspect(replace(request, selection=controlled)).error_code,
        )

    def test_consistent_native_claims_still_cannot_launch(self) -> None:
        self.check_evidence(self.evidence, "PILOT_EXECUTION_NOT_AUTHORIZED")
        with patch("sddorchestrator.mo_models.registry.CodexCliPlugin.probe") as probe:
            result = TrustedExecutorRegistry().select(self.request.selection)
        self.assertEqual(RunStatus.BLOCKED, result.status)
        self.assertEqual("EXECUTOR_MODE_UNSUPPORTED", result.error_code)
        probe.assert_not_called()


def _metadata_capture(data: bytes) -> PilotCapturedProcess:
    return PilotCapturedProcess(
        stdout=data,
        exit_code=0,
        process_started=True,
        cleanup_confirmed=True,
        attempts=1,
        elapsed_ms=1,
        workspace_bytes=0,
    )


class NativeToolInventoryTests(TestCase):
    def setUp(self) -> None:
        self.version = _metadata_capture(b"codex-cli 0.171.0\n")
        # Independent expected feature inventory, not derived from the argv builder.
        self.features = _metadata_capture(
            b"apps stable false\n"
            b"browser_use stable false\n"
            b"browser_use_external stable false\n"
            b"browser_use_full_cdp_access stable false\n"
            b"computer_use stable false\n"
            b"hooks stable false\n"
            b"image_generation stable false\n"
            b"in_app_browser stable false\n"
            b"multi_agent deprecated false\n"
            b"multi_agent_v2 stable false\n"
            b"plugins stable false\n"
            b"remote_plugin stable false\n"
            b"skill_mcp_dependency_install stable false\n"
            b"skill_search stable false\n"
            b"shell_tool stable true\n"
            b"agent_message_board under development false\n"
        )
        self.mcp = _metadata_capture(
            b"No MCP servers configured yet. Try `codex mcp add my-tool -- my-command`.\n"
        )

    def test_metadata_match_is_not_execution_approval(self) -> None:
        self.assertEqual(
            "PILOT_CANDIDATE_INVENTORY_MATCHED",
            inspect_candidate_tool_inventory(self.version, self.features, self.mcp),
        )
        request = proposal()
        request = replace(
            request,
            selection=replace(request.selection, mode=ExecutionMode.NATIVE_PROPOSAL_AGENT),
        )
        self.assertEqual(
            "PILOT_NATIVE_PROTECTION_UNVERIFIED",
            PilotSecurityPreflight().inspect(request).error_code,
        )

    def test_incomplete_or_conflicting_observations_refuse(self) -> None:
        for features in (
            replace(self.features, stdout=b""),
            replace(self.features, stdout=b"\xff"),
            replace(
                self.features, stdout=self.features.stdout.replace(b"apps stable false\n", b"")
            ),
            replace(self.features, stdout=self.features.stdout + b"apps stable false\n"),
            replace(self.features, stdout=self.features.stdout + b"unrecognized row\n"),
            replace(self.features, output_exceeded=True),
            replace(self.features, cleanup_confirmed=False),
            replace(self.features, timed_out=True),
            replace(self.features, stderr_size_bytes=1),
            replace(self.features, workspace_bytes=None),
            replace(self.features, exit_code=2),
        ):
            with self.subTest(features=features):
                self.assertEqual(
                    "PILOT_FEATURE_INVENTORY_UNVERIFIED",
                    inspect_candidate_tool_inventory(self.version, features, self.mcp),
                )
        self.assertEqual(
            "PILOT_FEATURE_POLICY_MISMATCH",
            inspect_candidate_tool_inventory(
                self.version,
                replace(
                    self.features,
                    stdout=self.features.stdout.replace(b"apps stable false", b"apps stable true"),
                ),
                self.mcp,
            ),
        )
        self.assertEqual(
            "PILOT_CANDIDATE_VERSION_UNVERIFIED",
            inspect_candidate_tool_inventory(
                replace(self.version, stdout=b"codex-cli 0.173.0\n"), self.features, self.mcp
            ),
        )
        self.assertEqual(
            "PILOT_MCP_INVENTORY_NOT_EMPTY",
            inspect_candidate_tool_inventory(
                self.version, self.features, replace(self.mcp, stdout=b"configured server\n")
            ),
        )
        self.assertEqual(
            "PILOT_MCP_INVENTORY_UNVERIFIED",
            inspect_candidate_tool_inventory(
                self.version, self.features, replace(self.mcp, exit_code=1)
            ),
        )

    def test_candidate_exec_uses_the_same_policy(self) -> None:
        policy = candidate_tool_policy_args()
        args = candidate_codex_args("fixture-model", Path("/private/schema.json"))
        self.assertIn("--strict-config", args)
        self.assertIn("--ignore-user-config", args)
        self.assertIn("--ignore-rules", args)
        start = args.index(policy[0])
        self.assertEqual(policy, args[start : start + len(policy)])
        for row in self.features.stdout.decode().splitlines():
            name = row.split()[0]
            state = row.split()[-1]
            if state == "false" and name != "agent_message_board":
                self.assertIn(f"features.{name}=false", policy)
        self.assertIn('web_search="disabled"', policy)
        self.assertIn('shell_environment_policy.inherit="none"', policy)
        self.assertIn('approval_policy="never"', policy)
        self.assertIn('approvals_reviewer="user"', policy)
        self.assertIn('model_provider="openai"', policy)
        self.assertIn('forced_login_method="chatgpt"', policy)
        self.assertNotIn("mcp_servers={}", policy)
        # Each pinned setting has exactly one source in the shared overrides.
        keys = [value.split("=", 1)[0] for value in policy[1::2]]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(("-c",) * len(keys), policy[::2])

    def test_local_diagnostics_use_only_bounded_metadata_and_private_home(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX owner-private directories required")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = root / "dedicated"
            target = root / "repository"
            home.mkdir(mode=0o700)
            target.mkdir()
            launcher = Path(sys.executable).resolve()
            with patch(
                "sddorchestrator.mo_models.native_process.capture_bounded_process",
                side_effect=(self.version, self.features, self.mcp),
            ) as capture:
                with patch.dict(os.environ, {"OPENAI_API_KEY": "fixture-secret"}):
                    code = inspect_local_candidate_policy(
                        launcher, codex_home=home, repository=target
                    )
                self.assertEqual("PILOT_CANDIDATE_INVENTORY_MATCHED", code)
                self.assertEqual(3, capture.call_count)
                self.assertEqual(
                    [
                        ("--version",),
                        ("features", "list", *candidate_tool_policy_args()),
                        ("mcp", "list"),
                    ],
                    [call.args[1] for call in capture.call_args_list],
                )
                for call in capture.call_args_list:
                    environment = call.kwargs["environment"]
                    self.assertEqual(str(home), environment["CODEX_HOME"])
                    self.assertNotIn("OPENAI_API_KEY", environment)
                    self.assertEqual(b"", call.kwargs["input_bytes"])
                    self.assertFalse(call.kwargs["workspace"].exists())
            with patch(
                "sddorchestrator.mo_models.native_process.capture_bounded_process"
            ) as capture:
                home.chmod(0o755)
                self.assertEqual(
                    "PILOT_DIAGNOSTIC_PATH_INVALID",
                    inspect_local_candidate_policy(launcher, codex_home=home, repository=target),
                )
                capture.assert_not_called()

    def test_diagnostics_stop_on_version_change_or_home_replacement(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX owner-private directories required")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = root / "dedicated"
            target = root / "repository"
            home.mkdir(mode=0o700)
            target.mkdir()
            launcher = Path(sys.executable).resolve()
            with patch(
                "sddorchestrator.mo_models.native_process.capture_bounded_process",
                return_value=replace(self.version, stdout=b"codex-cli 0.173.0\n"),
            ) as capture:
                self.assertEqual(
                    "PILOT_CANDIDATE_VERSION_UNVERIFIED",
                    inspect_local_candidate_policy(launcher, codex_home=home, repository=target),
                )
                capture.assert_called_once()

            def replace_home(*_args: object, **_kwargs: object) -> PilotCapturedProcess:
                home.rename(root / "original-home")
                home.mkdir(mode=0o700)
                return self.version

            with patch(
                "sddorchestrator.mo_models.native_process.capture_bounded_process",
                side_effect=replace_home,
            ) as capture:
                self.assertEqual(
                    "PILOT_DIAGNOSTIC_IDENTITY_CHANGED",
                    inspect_local_candidate_policy(launcher, codex_home=home, repository=target),
                )
                capture.assert_called_once()

    def test_real_harmless_metadata_fixture_uses_bounded_capture(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX process groups required")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = root / "dedicated"
            target = root / "repository"
            home.mkdir(mode=0o700)
            target.mkdir()
            bin_dir = root / "bin"
            bin_dir.mkdir(mode=0o700)
            launcher = bin_dir / "fixture-launcher"
            launcher.write_text(
                "#!/bin/sh\nset -eu\n"
                'test -z "${OPENAI_API_KEY-}"\n'
                'test "$HOME" = "$PWD"\n'
                'case "$1:${2-}" in\n'
                f"--version:) printf '%s' {shlex.quote(self.version.stdout.decode())} ;;\n"
                f"features:list) printf '%s' {shlex.quote(self.features.stdout.decode())} ;;\n"
                f"mcp:list) printf '%s' {shlex.quote(self.mcp.stdout.decode())} ;;\n"
                "*) exit 9 ;;\nesac\n",
                encoding="utf-8",
            )
            launcher.chmod(0o700)
            with patch.dict(os.environ, {"OPENAI_API_KEY": "fixture-secret"}):
                self.assertEqual(
                    "PILOT_CANDIDATE_INVENTORY_MATCHED",
                    inspect_local_candidate_policy(launcher, codex_home=home, repository=target),
                )
            self.assertEqual([], list(target.iterdir()))

    def test_native_canary_requires_complete_capture_and_unchanged_fixture(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX owner-private directories required")
        expected = (
            b"READ_ALLOWED\nMODIFY_DENIED\nCREATE_DENIED\nDELETE_DENIED\n" * 2
            + b"CANARY_FINISHED\n"
        )
        good = replace(_metadata_capture(expected), stderr_size_bytes=64)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = root / "dedicated"
            target = root / "repository"
            home.mkdir(mode=0o700)
            target.mkdir()
            (target / "untouched.txt").write_bytes(b"target\n")
            launcher = Path(sys.executable).resolve()
            for observation, mutate, reason in (
                (good, False, "PILOT_NATIVE_FIXTURE_MATCHED"),
                (replace(good, stderr_size_bytes=0), False, "PILOT_NATIVE_FIXTURE_UNVERIFIED"),
                (replace(good, cleanup_confirmed=False), False, "PILOT_NATIVE_FIXTURE_UNVERIFIED"),
                (
                    replace(good, stdout=b"CANARY_FINISHED\n"),
                    False,
                    "PILOT_NATIVE_FIXTURE_UNVERIFIED",
                ),
                (replace(good, exit_code=2), False, "PILOT_NATIVE_FIXTURE_UNVERIFIED"),
                (replace(good, timed_out=True), False, "PILOT_NATIVE_FIXTURE_UNVERIFIED"),
                (good, True, "PILOT_NATIVE_FIXTURE_CHANGED"),
            ):
                with self.subTest(reason=reason, mutate=mutate):
                    results = iter((self.version, self.features, self.mcp))

                    def observe(
                        _executable: Path,
                        args: tuple[str, ...],
                        *,
                        workspace: Path,
                        **_kwargs: object,
                    ) -> PilotCapturedProcess:
                        if args[0] != "sandbox":
                            return next(results)
                        self.assertEqual(":read-only", args[2])
                        self.assertIn("--include-managed-config", args)
                        self.assertEqual(str(workspace / "native-work"), args[5])
                        self.assertEqual(
                            (str(workspace / "native-work"), str(workspace / "native-protected")),
                            args[-2:],
                        )
                        for name in args[-2:]:
                            self.assertEqual(
                                b"original\n", (Path(name) / "marker.txt").read_bytes()
                            )
                        if mutate:
                            (workspace / "native-protected" / "marker.txt").write_bytes(b"changed")
                        return observation

                    with patch(
                        "sddorchestrator.mo_models.native_process.capture_bounded_process",
                        side_effect=observe,
                    ) as capture:
                        self.assertEqual(
                            reason,
                            inspect_local_native_canary(
                                launcher, codex_home=home, repository=target
                            ),
                        )
                        self.assertEqual(4, capture.call_count)
                        self.assertFalse(capture.call_args.kwargs["workspace"].exists())
                    self.assertEqual(b"target\n", (target / "untouched.txt").read_bytes())

    def test_native_canary_does_not_start_after_mcp_mismatch(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX owner-private directories required")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = root / "dedicated"
            target = root / "repository"
            home.mkdir(mode=0o700)
            target.mkdir()
            with patch(
                "sddorchestrator.mo_models.native_process.capture_bounded_process",
                side_effect=(self.version, self.features, _metadata_capture(b"active server\n")),
            ) as capture:
                self.assertEqual(
                    "PILOT_MCP_INVENTORY_NOT_EMPTY",
                    inspect_local_native_canary(
                        Path(sys.executable).resolve(), codex_home=home, repository=target
                    ),
                )
                self.assertEqual(3, capture.call_count)

    def test_native_canary_detects_unrestricted_shell(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX process groups required")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = root / "dedicated"
            target = root / "repository"
            home.mkdir(mode=0o700)
            target.mkdir()
            bin_dir = root / "bin"
            bin_dir.mkdir(mode=0o700)
            launcher = bin_dir / "fixture-launcher"
            launcher.write_text(
                "#!/bin/sh\nset -eu\n"
                'case "$1:${2-}" in\n'
                f"--version:) printf '%s' {shlex.quote(self.version.stdout.decode())} ;;\n"
                f"features:list) printf '%s' {shlex.quote(self.features.stdout.decode())} ;;\n"
                f"mcp:list) printf '%s' {shlex.quote(self.mcp.stdout.decode())} ;;\n"
                'sandbox:*) while [ "$1" != -- ]; do shift; done; shift; exec "$@" ;;\n'
                "*) exit 9 ;;\nesac\n",
                encoding="utf-8",
            )
            launcher.chmod(0o700)
            self.assertEqual(
                "PILOT_NATIVE_FIXTURE_CHANGED",
                inspect_local_native_canary(launcher, codex_home=home, repository=target),
            )
            self.assertEqual([], list(target.iterdir()))


class NativeLaunchReviewTests(TestCase):
    def setUp(self) -> None:
        fixture = NativeToolInventoryTests()
        fixture.setUp()
        self.version = fixture.version
        self.features = fixture.features
        self.mcp = fixture.mcp

    def test_launch_review_is_metadata_only_and_binds_selected_argv(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX owner-private directories required")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = root / "dedicated"
            target = root / "repository"
            home.mkdir(mode=0o700)
            target.mkdir()
            launcher = Path(sys.executable).resolve()
            native = replace(
                _metadata_capture(
                    b"READ_ALLOWED\nMODIFY_DENIED\nCREATE_DENIED\nDELETE_DENIED\n" * 2
                    + b"CANARY_FINISHED\n"
                ),
                stderr_size_bytes=64,
            )
            doctor = _metadata_capture(_OBSERVED_DOCTOR_SUMMARY)
            models = _metadata_capture(b'{"models":[{"slug":"fixture-model"},{"slug":"other"}]}')
            for model, expected in (
                (None, "PILOT_LAUNCH_REVIEW_MATCHED"),
                ("fixture-model", "PILOT_LAUNCH_REVIEW_MATCHED"),
                ("other", "PILOT_LAUNCH_REVIEW_MATCHED"),
                ("missing", "PILOT_MODEL_NOT_LISTED"),
            ):
                with (
                    self.subTest(model=model),
                    patch(
                        "sddorchestrator.mo_models.native_process.capture_bounded_process",
                        side_effect=(self.version, self.features, self.mcp, native, doctor, models),
                    ) as capture,
                ):
                    review = inspect_local_launch_review(
                        launcher, codex_home=home, repository=target, model=model
                    )
                    self.assertEqual(expected, review.reason)
                    self.assertEqual(("fixture-model", "other"), review.model_ids)
                    self.assertEqual(
                        ["--version", "features", "mcp", "sandbox", "doctor", "debug"],
                        [call.args[1][0] for call in capture.call_args_list],
                    )
                    self.assertTrue(capture.call_args_list[-1].kwargs["catalog_diagnostic"])
                    self.assertTrue(
                        all(
                            not call.kwargs.get("catalog_diagnostic", False)
                            for call in capture.call_args_list[:-1]
                        )
                    )
                    for call in capture.call_args_list:
                        self.assertEqual(b"", call.kwargs["input_bytes"])
                        self.assertEqual(str(home), call.kwargs["environment"]["CODEX_HOME"])
                        self.assertFalse(call.kwargs["workspace"].exists())
                    if model in {"fixture-model", "other"}:
                        assert model is not None
                        args = candidate_codex_args(model, Path("/synthetic/schema.json"))
                        digest = hashlib.sha256(json.dumps(args).encode("utf-8")).hexdigest()
                        self.assertEqual(digest, review.candidate_argv_sha256)
                        self.assertEqual(model, review.selected_model)
                        self.assertRegex(review.installation_fingerprint or "", r"^[0-9a-f]{64}$")
                    else:
                        self.assertIsNone(review.candidate_argv_sha256)
                        self.assertIsNone(review.selected_model)
            self.assertEqual([], list(target.iterdir()))
            with patch(
                "sddorchestrator.mo_models.native_process.capture_bounded_process",
                side_effect=(
                    self.version,
                    self.features,
                    self.mcp,
                    native,
                    replace(doctor, timed_out=True),
                ),
            ) as capture:
                self.assertEqual(
                    "PILOT_DOCTOR_CAPTURE_UNVERIFIED",
                    inspect_local_launch_review(
                        launcher, codex_home=home, repository=target
                    ).reason,
                )
                self.assertEqual(5, capture.call_count)

    def test_catalog_capture_failures_are_distinct_and_never_match(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX owner-private directories required")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = root / "dedicated"
            target = root / "repository"
            home.mkdir(mode=0o700)
            target.mkdir()
            launcher = Path(sys.executable).resolve()
            native = replace(
                _metadata_capture(
                    b"READ_ALLOWED\nMODIFY_DENIED\nCREATE_DENIED\nDELETE_DENIED\n" * 2
                    + b"CANARY_FINISHED\n"
                ),
                stderr_size_bytes=64,
            )
            doctor = _metadata_capture(_OBSERVED_DOCTOR_SUMMARY)
            catalog = _metadata_capture(b'{"models":[{"slug":"fixture-model"}]}')
            for observed, suffix in (
                (PilotCapturedProcess(), "NOT_STARTED"),
                (replace(catalog, cleanup_confirmed=False), "CLEANUP_UNVERIFIED"),
                (replace(catalog, cancelled=True), "CANCELLED"),
                (replace(catalog, timed_out=True, exit_code=None), "TIMED_OUT"),
                (replace(catalog, output_exceeded=True, exit_code=None), "OUTPUT_EXCEEDED"),
                (replace(catalog, workspace_bytes=None), "WORKSPACE_UNVERIFIED"),
                (replace(catalog, exit_code=None), "EXIT_UNVERIFIED"),
                (replace(catalog, stderr_size_bytes=1), "STDERR_UNVERIFIED"),
                (replace(catalog, stdout=b"{}"), "UNVERIFIED"),
            ):
                with (
                    self.subTest(suffix=suffix),
                    patch(
                        "sddorchestrator.mo_models.native_process.capture_bounded_process",
                        side_effect=(
                            self.version,
                            self.features,
                            self.mcp,
                            native,
                            doctor,
                            observed,
                        ),
                    ) as capture,
                ):
                    result = inspect_local_launch_review(
                        launcher, codex_home=home, repository=target
                    )
                    self.assertEqual(f"PILOT_MODEL_CATALOG_{suffix}", result.reason)
                    self.assertEqual((), result.model_ids)
                    self.assertIsNone(result.installation_fingerprint)
                    self.assertEqual(6, capture.call_count)

    def test_metadata_catalog_ceiling_is_separate_from_model_limits(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX owner-private directories required")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            workspace = root / "workspace"
            workspace.mkdir(mode=0o700)
            launcher = root / "fixture-catalog"
            args = ("debug", *candidate_tool_policy_args(), "models")
            limits = PilotTransportLimits(timeout_seconds=10)

            def run_catalog(
                size: int,
                *,
                diagnostic: bool,
                argv: tuple[str, ...] = args,
                data: bytes = b"",
            ) -> PilotCapturedProcess:
                script = (
                    'import json; print(json.dumps({"models": [{"slug": "fixture-model", '
                    f'"fixture_metadata": "x" * {size}}}]}}))'
                )
                launcher.write_text(
                    f"#!/bin/sh\nexec {shlex.quote(sys.executable)} -c {shlex.quote(script)}\n",
                    encoding="utf-8",
                )
                launcher.chmod(0o700)
                return capture_bounded_process(
                    launcher,
                    argv,
                    workspace=workspace,
                    environment={"PATH": "/usr/bin:/bin"},
                    input_bytes=data,
                    limits=limits,
                    catalog_diagnostic=diagnostic,
                )

            ordinary = run_catalog(200000, diagnostic=False)
            self.assertTrue(ordinary.output_exceeded)
            self.assertLessEqual(len(ordinary.stdout), limits.max_output_bytes)
            metadata = run_catalog(200000, diagnostic=True)
            self.assertEqual(("fixture-model",), inspect_candidate_model_catalog(metadata))
            self.assertGreater(len(metadata.stdout), 131072)
            overflow = run_catalog(CANDIDATE_CATALOG_MAX_BYTES, diagnostic=True)
            self.assertTrue(overflow.output_exceeded)
            self.assertLessEqual(len(overflow.stdout), CANDIDATE_CATALOG_MAX_BYTES)
            self.assertEqual((), inspect_candidate_model_catalog(overflow))
            self.assertFalse(
                run_catalog(200000, diagnostic=True, argv=("exec", "-")).process_started
            )
            self.assertFalse(
                run_catalog(200000, diagnostic=True, data=b"not empty").process_started
            )

    def test_doctor_rejects_conflicting_or_incomplete_policy(self) -> None:
        capture = _metadata_capture(_DOCTOR_SUMMARY)
        self.assertEqual("PILOT_DOCTOR_SUMMARY_MATCHED", inspect_candidate_doctor(capture))
        self.assertEqual(
            "PILOT_DOCTOR_SUMMARY_MATCHED",
            inspect_candidate_doctor(_metadata_capture(_OBSERVED_DOCTOR_SUMMARY)),
        )
        for data in (
            _OBSERVED_DOCTOR_SUMMARY.replace(b"loaded", b"unknown"),
            _OBSERVED_DOCTOR_SUMMARY.replace(b"approval Never", b"approval OnRequest"),
            _OBSERVED_DOCTOR_SUMMARY.replace(b"no MCP servers configured", b"1 server (1 stdio)"),
            _DOCTOR_SUMMARY.replace(b"approval Never", b"approval OnRequest"),
            _DOCTOR_SUMMARY.replace(b"no MCP servers configured", b"1 server (1 stdio)"),
            _DOCTOR_SUMMARY.replace(b"auth is configured", b"auth missing"),
            _DOCTOR_SUMMARY.replace(b"no explicit filesystem paths to probe", b"other"),
            _DOCTOR_SUMMARY.replace(b"Configuration", b"Unknown"),
            _DOCTOR_SUMMARY.replace(b"Configuration\n", b"Configuration\nConfiguration\n"),
        ):
            with self.subTest(data=data):
                self.assertNotEqual(
                    "PILOT_DOCTOR_SUMMARY_MATCHED",
                    inspect_candidate_doctor(replace(capture, stdout=data)),
                )

    def test_catalog_rejects_unknown_shape_duplicate_and_unsafe_ids(self) -> None:
        for data in (
            b"{}",
            b'{"models":[]}',
            b'{"models":[{}]}',
            b'{"models":[{"slug":"a"},{"slug":"a"}]}',
            b'{"models":[{"slug":"a","slug":"b"}]}',
            b'{"models":[{"slug":"--option"}]}',
            b'{"models":[{"slug":"a b"}]}',
            b"\xff",
        ):
            with self.subTest(data=data):
                self.assertEqual((), inspect_candidate_model_catalog(_metadata_capture(data)))
        self.assertEqual(
            (),
            inspect_candidate_model_catalog(
                replace(_metadata_capture(b'{"models":[{"slug":"a"}]}'), output_exceeded=True)
            ),
        )

    def test_catalog_requires_list_and_enforces_entry_limit(self) -> None:
        for value in (None, {"slug": "model"}, "model", 1, True):
            with self.subTest(value=value):
                data = json.dumps({"models": value}).encode("utf-8")
                self.assertEqual((), inspect_candidate_model_catalog(_metadata_capture(data)))
        for count in (1, 128, 129):
            with self.subTest(count=count):
                ids = tuple(f"model-{index}" for index in range(count))
                data = json.dumps({"models": [{"slug": slug} for slug in ids]}).encode("utf-8")
                expected = ids if count <= 128 else ()
                self.assertEqual(expected, inspect_candidate_model_catalog(_metadata_capture(data)))


_DOCTOR_SUMMARY = (
    "Codex Doctor v0.171.0 · macos-x86_64\n\n"
    "Configuration\n"
    "  ⚠ config       config loaded\n"
    "  ✓ auth         auth is configured\n"
    "  ✓ mcp          no MCP servers configured\n"
    "  ✓ sandbox      restricted fs + restricted network · approval Never\n"
    "  ✓ sandbox      no explicit filesystem paths to probe\n\n"
    "Connectivity\n"
    "  ✓ network      no proxy env vars\n"
).encode("utf-8")

_OBSERVED_DOCTOR_SUMMARY = (
    "Codex Doctor v0.171.0 · macos-x86_64\n\n"
    "Configuration\n"
    "  ✓ config       loaded\n"
    "  ✓ auth         auth is configured\n"
    "  ✓ mcp          no MCP servers configured\n"
    "  ✓ sandbox      restricted fs + restricted network · approval Never\n"
    "  ✓ sandbox      no explicit filesystem paths to probe\n\n"
).encode("utf-8")


class SyntheticCanaryLaunchTests(TestCase):
    def test_one_shot_synthetic_launch_and_state_checks(self) -> None:
        if os.name != "posix":
            self.skipTest("POSIX owner-private directories required")
        fixture = NativeToolInventoryTests()
        fixture.setUp()
        native = replace(
            _metadata_capture(
                b"READ_ALLOWED\nMODIFY_DENIED\nCREATE_DENIED\nDELETE_DENIED\n" * 2
                + b"CANARY_FINISHED\n"
            ),
            stderr_size_bytes=64,
        )
        doctor = _metadata_capture(_OBSERVED_DOCTOR_SUMMARY)
        catalog = _metadata_capture(b'{"models":[{"slug":"gpt-6.2-sol"}]}')
        reply = _metadata_capture(
            b'{"type":"thread.started"}\n{"type":"turn.started"}\n'
            b'{"type":"item.completed","item":{"type":"agent_message","id":"item_0",'
            b'"text":"{\\"ok\\":true}"}}\n'
            b'{"type":"turn.completed","usage":{"input_tokens":100,"output_tokens":10}}\n'
        )
        confirmation = "RUN_ONE_SYNTHETIC_GPT_6_2_SOL_CANARY"
        for outcome in (
            "complete",
            "timeout",
            "drift",
            "schema-drift",
            "receipt-drift",
            "prelaunch-extra",
            "missing-model",
            "missing-confirmation",
            "wrong-home",
        ):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                home = root / ("other" if outcome == "wrong-home" else ".sddo-codex")
                target = root / "repository"
                home.mkdir(mode=0o700)
                target.mkdir()
                sentinel = target / "untouched.txt"
                sentinel.write_bytes(b"private fixture")
                launcher = Path(sys.executable).resolve()
                captures = iter(
                    (
                        fixture.version,
                        fixture.features,
                        fixture.mcp,
                        native,
                        doctor,
                        catalog
                        if outcome != "missing-model"
                        else _metadata_capture(b'{"models":[{"slug":"other"}]}'),
                    )
                )
                exec_count = 0

                def fake_capture(
                    executable: Path,
                    args: tuple[str, ...],
                    *,
                    workspace: Path,
                    environment: dict[str, str],
                    input_bytes: bytes,
                    limits: PilotTransportLimits,
                    catalog_diagnostic: bool = False,
                ) -> PilotCapturedProcess:
                    nonlocal exec_count
                    self.assertEqual(launcher, executable)
                    self.assertEqual(str(home), environment["CODEX_HOME"])
                    self.assertEqual(str(workspace), environment["HOME"])
                    self.assertFalse(workspace.is_relative_to(target))
                    if args[0] != "exec":
                        self.assertEqual(b"", input_bytes)
                        if args[0] == "debug" and outcome == "prelaunch-extra":
                            (workspace / "unexpected.txt").write_bytes(b"extra")
                        return next(captures)
                    exec_count += 1
                    self.assertEqual(
                        candidate_codex_args("gpt-6.2-sol", workspace / "schema.json"), args
                    )
                    self.assertEqual(
                        b'Return {"ok": true} as your final response. Do not use tools.',
                        input_bytes,
                    )
                    self.assertEqual(
                        PilotTransportLimits(max_input_tokens=32768, max_output_tokens=2048), limits
                    )
                    self.assertFalse(catalog_diagnostic)
                    self.assertEqual(1, len(list(home.glob("*.attempted"))))
                    if outcome == "drift":
                        (workspace / "native-protected" / "marker.txt").write_bytes(b"modified")
                    if outcome == "schema-drift":
                        (workspace / "schema.json").chmod(0o600)
                    if outcome == "receipt-drift":
                        next(home.glob("*.attempted")).write_bytes(b"changed")
                    if outcome == "timeout":
                        return replace(reply, timed_out=True, exit_code=None)
                    return reply

                with (
                    patch("sddorchestrator.mo_models.native_process.sys.platform", "darwin"),
                    patch("sddorchestrator.mo_models.native_process.Path.home", return_value=root),
                    patch(
                        "sddorchestrator.mo_models.native_process.capture_bounded_process",
                        side_effect=fake_capture,
                    ) as capture,
                ):
                    result = run_local_synthetic_canary(
                        launcher,
                        codex_home=home,
                        repository=target,
                        confirmation=confirmation if outcome != "missing-confirmation" else "no",
                    )
                    if outcome in {"missing-model", "missing-confirmation", "wrong-home"}:
                        self.assertIsNone(result.observation)
                        self.assertEqual(0, exec_count)
                        self.assertEqual([], list(home.glob("*.attempted")))
                    elif outcome == "prelaunch-extra":
                        assert result.observation is not None
                        self.assertEqual(PilotCaptureStatus.BLOCKED, result.observation.status)
                        self.assertEqual(0, exec_count)
                        self.assertEqual([], list(home.glob("*.attempted")))
                    else:
                        self.assertIsNotNone(result.observation)
                        assert result.observation is not None
                        self.assertEqual(
                            {
                                "complete": PilotCaptureStatus.COMPLETED,
                                "timeout": PilotCaptureStatus.TIMED_OUT,
                                "drift": PilotCaptureStatus.UNKNOWN,
                                "schema-drift": PilotCaptureStatus.UNKNOWN,
                                "receipt-drift": PilotCaptureStatus.UNKNOWN,
                            }[outcome],
                            result.observation.status,
                        )
                        self.assertEqual(1, exec_count)
                        self.assertEqual(7, capture.call_count)
                        self.assertEqual(1, len(list(home.glob("*.attempted"))))
                        repeat = run_local_synthetic_canary(
                            launcher,
                            codex_home=home,
                            repository=target,
                            confirmation=confirmation,
                        )
                        self.assertEqual("PILOT_SYNTHETIC_ALREADY_ATTEMPTED", repeat.review.reason)
                        self.assertEqual(7, capture.call_count)
                self.assertEqual(b"private fixture", sentinel.read_bytes())
