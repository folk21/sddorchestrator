"""Deferred MVP02-EF-T03 regressions for refusal-only executor selection."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_models.api import (
    CapabilityEvidence,
    CapabilityState,
    ExecutionMode,
    ExecutorCapabilities,
    ExecutorSelectionRequest,
    ModelCapability,
    ModelRequest,
    ModelResult,
    ProbeCommandResult,
    RunStatus,
)
from sddorchestrator.mo_models.codex_probe import CodexCliProbe
from sddorchestrator.mo_models.registry import CodexCliPlugin, TrustedExecutorRegistry
from sddorchestrator.mo_sdd.api import SelectedTask, TaskAuthorization

_NOW = datetime(2026, 11, 23, 14, 0, tzinfo=timezone.utc)
_VERIFIED = CapabilityEvidence(CapabilityState.SUPPORTED, source="fixture-only")


class FixtureTransport:
    """Supply only fabricated version/help observations without launching anything."""

    def run(
        self,
        executable: Path,
        args: tuple[str, ...],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> ProbeCommandResult:
        if args == ("--version",):
            return ProbeCommandResult(exit_code=0, stdout=b"OpenAI Codex v0.171.0\n")
        if args == ("exec", "--help"):
            return ProbeCommandResult(exit_code=0, stdout=b"codex exec --json\n")
        raise AssertionError("Unexpected command")


class FakePlugin:
    """Assert that registry selection never dispatches a model request."""

    def __init__(self, observed: ExecutorCapabilities) -> None:
        self.observed = observed
        self.probe_calls = 0
        self.execute_calls = 0
        self.raise_on_probe = False

    def probe(self) -> ExecutorCapabilities:
        self.probe_calls += 1
        if self.raise_on_probe:
            raise RuntimeError("Private fake probe failure")
        return self.observed

    def execute(self, request: ModelRequest) -> ModelResult:
        self.execute_calls += 1
        raise AssertionError("Selection must not call a model")


def selected_task() -> SelectedTask:
    return SelectedTask(
        task_id="MVP02-EF-T03",
        workstream_id="mvp-02-executor-foundation",
        base_commit="a" * 40,
        branch="feature/mvp02-executor-foundation-plans",
        subspec_path=Path("docs/specs/planned/executor-foundation/subspec.md"),
        plan_path=Path(
            "docs/specs/planned/executor-foundation/task_impl_plan_03_fail_closed_selection.md"
        ),
        task_type="GEN_CODE",
        area="CODE",
        run_type="DEVELOP",
        dependencies=("MVP02-EF-T01", "MVP02-EF-T02"),
        requirements=("EF-R05",),
        feature_ids=("EXECUTION.PLUGINS", "EXECUTION.CONTROLLED"),
        task_section="fixture only",
        plan_text="fixture only",
    )


def authorized_request(
    *,
    plugin_id: str = "codex_cli",
    mode: ExecutionMode = ExecutionMode.CONTROLLED_PROPOSAL,
    authorization: TaskAuthorization | None = None,
) -> ExecutorSelectionRequest:
    task = selected_task()
    context = ContextBundle(
        repository=Path("/unmounted-fixture"),
        task_id=task.task_id,
        base_commit=task.base_commit,
        branch=task.branch,
        area=task.area,
        task_type=task.task_type,
        run_type=task.run_type,
        feature_ids=task.feature_ids,
        files=(),
        manifest_sha256="b" * 64,
        byte_count=0,
        change_paths=("src/sddorchestrator/mo_models/registry.py",),
    )
    auth = (
        authorization
        if authorization is not None
        else TaskAuthorization(
            workstream_id=task.workstream_id,
            task_id=task.task_id,
            requirements_approved=True,
            implementation_authorized=True,
            verified_dependencies=frozenset(task.dependencies),
            repository=context.repository.resolve(),
            source_commit=task.base_commit,
            source_branch=task.branch,
        )
    )
    return ExecutorSelectionRequest(
        plugin_id=plugin_id,
        mode=mode,
        model_request=ModelRequest(context=context, model="gpt-5.6-sol"),
        task=task,
        authorization=auth,
    )


def probe_identity(executable: Path, when: datetime = _NOW) -> ExecutorCapabilities:
    """Generate a real stat-bound identity from harmless fake transport responses."""
    return CodexCliProbe(
        transport=FixtureTransport(), locator=lambda _: str(executable), clock=lambda: when
    ).probe()


def observations(
    executable: Path,
    *,
    when: datetime = _NOW,
    model: CapabilityState = CapabilityState.SUPPORTED,
    mode: CapabilityState = CapabilityState.SUPPORTED,
    output: CapabilityState = CapabilityState.SUPPORTED,
    isolation: CapabilityState = CapabilityState.UNKNOWN,
) -> ExecutorCapabilities:
    identity = probe_identity(executable, when).identity
    return ExecutorCapabilities(
        identity=identity,
        controlled_proposal=CapabilityEvidence(mode, source="fixture-only"),
        structured_output=CapabilityEvidence(output, source="fixture-only"),
        tool_free_isolation=CapabilityEvidence(isolation, source="fixture-only"),
        models=(ModelCapability("gpt-5.6-sol", CapabilityEvidence(model, source="fixture-only")),),
    )


class ExecutorSelectionTests(TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.executable = Path(temporary.name) / "codex"
        self.executable.write_bytes(b"harmless fake binary")
        self.executable.chmod(0o755)
        self.plugin = FakePlugin(observations(self.executable))
        self.registry = TrustedExecutorRegistry(self.plugin, clock=lambda: _NOW)

    def test_unknown_plugin_is_refused(self) -> None:
        observed = self.registry.select(authorized_request(plugin_id="untrusted_extension"))
        self.assertEqual(RunStatus.BLOCKED, observed.status)
        self.assertEqual("EXECUTOR_UNREGISTERED", observed.error_code)
        self.assertEqual(0, self.plugin.probe_calls)
        self.assertEqual(0, self.plugin.execute_calls)

    def test_unapproved_task_is_refused_before_execution(self) -> None:
        request = authorized_request()
        denied = replace(request, authorization=None)
        self.assertEqual("EXECUTOR_TASK_UNAUTHORIZED", self.registry.select(denied).error_code)
        authorization = request.authorization
        assert authorization is not None
        partial = replace(
            authorization,
            implementation_authorized=False,
            verified_dependencies=frozenset(),
        )
        self.assertEqual(
            "EXECUTOR_TASK_UNAUTHORIZED",
            self.registry.select(replace(request, authorization=partial)).error_code,
        )
        self.assertEqual(0, self.plugin.probe_calls)
        self.assertEqual(0, self.plugin.execute_calls)

    def test_context_identity_rebinding_is_refused(self) -> None:
        request = authorized_request()
        wrong_context = replace(request.model_request.context, base_commit="f" * 40)
        wrong_request = replace(
            request, model_request=replace(request.model_request, context=wrong_context)
        )
        self.assertEqual(
            "EXECUTOR_TASK_UNAUTHORIZED", self.registry.select(wrong_request).error_code
        )
        self.assertEqual(0, self.plugin.probe_calls)

    def test_authorization_is_not_reusable_for_another_source_identity(self) -> None:
        request = authorized_request()
        grant = request.authorization
        assert grant is not None
        for wrong in (
            replace(grant, repository=Path("/other-fixture")),
            replace(grant, source_commit="f" * 40),
            replace(grant, source_branch="feature/other"),
        ):
            with self.subTest(grant=wrong):
                result = self.registry.select(replace(request, authorization=wrong))
                self.assertEqual("EXECUTOR_TASK_UNAUTHORIZED", result.error_code)
        self.assertEqual(0, self.plugin.probe_calls)

    def test_stale_probe_and_unverified_model_are_refused(self) -> None:
        self.plugin.observed = observations(self.executable, when=_NOW - timedelta(seconds=61))
        self.assertEqual(
            "EXECUTOR_OBSERVATION_STALE",
            self.registry.select(authorized_request()).error_code,
        )
        self.plugin.observed = observations(self.executable, model=CapabilityState.UNKNOWN)
        self.assertEqual(
            "EXECUTOR_MODEL_UNVERIFIED",
            self.registry.select(authorized_request()).error_code,
        )
        self.assertEqual(0, self.plugin.execute_calls)
        self.plugin.observed = observations(self.executable, when=_NOW + timedelta(seconds=1))
        self.assertEqual(
            "EXECUTOR_OBSERVATION_STALE",
            self.registry.select(authorized_request()).error_code,
        )

    def test_replaced_installation_is_refused(self) -> None:
        self.executable.write_bytes(b"changed fake binary - new size")
        self.assertEqual(
            "EXECUTOR_INSTALLATION_CHANGED",
            self.registry.select(authorized_request()).error_code,
        )
        self.assertEqual(0, self.plugin.execute_calls)

    def test_probe_failure_and_identity_mismatch_are_refused(self) -> None:
        self.plugin.raise_on_probe = True
        self.assertEqual(
            "EXECUTOR_PROBE_UNAVAILABLE",
            self.registry.select(authorized_request()).error_code,
        )
        self.plugin.raise_on_probe = False
        wrong = replace(self.plugin.observed.identity, plugin_id="other")
        self.plugin.observed = replace(self.plugin.observed, identity=wrong)
        self.assertEqual(
            "EXECUTOR_IDENTITY_UNVERIFIED",
            self.registry.select(authorized_request()).error_code,
        )
        self.assertEqual(0, self.plugin.execute_calls)

    def test_controlled_mode_remains_blocked_without_proof(self) -> None:
        self.assertEqual(
            "TOOL_FREE_ISOLATION_UNVERIFIED",
            self.registry.select(authorized_request()).error_code,
        )
        self.plugin.observed = observations(self.executable, isolation=CapabilityState.SUPPORTED)
        self.assertEqual(
            "CONTROLLED_PROOF_NOT_AUTHORIZED",
            self.registry.select(authorized_request()).error_code,
        )
        self.assertEqual(0, self.plugin.execute_calls)

    def test_mode_and_output_proofs_are_independent(self) -> None:
        self.plugin.observed = observations(self.executable, mode=CapabilityState.UNKNOWN)
        self.assertEqual(
            "EXECUTOR_MODE_UNVERIFIED",
            self.registry.select(authorized_request()).error_code,
        )
        self.plugin.observed = observations(self.executable, output=CapabilityState.UNKNOWN)
        self.assertEqual(
            "EXECUTOR_OUTPUT_UNVERIFIED",
            self.registry.select(authorized_request()).error_code,
        )
        self.assertEqual(0, self.plugin.execute_calls)

    def test_registry_never_invokes_agent_or_api_fallback(self) -> None:
        denied = self.registry.select(authorized_request(mode=ExecutionMode.ISOLATED_AGENT))
        self.assertEqual("AGENT_MODE_NOT_AUTHORIZED", denied.error_code)
        self.assertEqual(0, self.plugin.probe_calls)
        self.assertEqual(0, self.plugin.execute_calls)

    def test_existing_codex_executor_is_still_blocked(self) -> None:
        request = authorized_request().model_request
        plugin = CodexCliPlugin()
        observed = plugin.execute(request)
        self.assertEqual(RunStatus.BLOCKED, observed.status)
        self.assertEqual("TOOL_FREE_ISOLATION_UNVERIFIED", observed.error_code)
        self.assertIsNone(observed.reply)
