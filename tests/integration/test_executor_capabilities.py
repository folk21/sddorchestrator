"""MVP02-EF acceptance fixtures: refuse unsafe execution across real boundaries."""

from __future__ import annotations

import shutil
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_changes.source import LocalGitIndexReader
from sddorchestrator.mo_changes.validate import ChangeSetValidator
from sddorchestrator.mo_context.builder import ContextBuilder
from sddorchestrator.mo_context.exporter import ManualContextExporter
from sddorchestrator.mo_handoff.zip_producer import ChangeSetZipProducer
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
from sddorchestrator.mo_orchestration.api import (
    LoopStatus,
    TaskContextScope,
    TaskRunRequest,
)
from sddorchestrator.mo_orchestration.runner import TaskContextService, TaskLoop
from sddorchestrator.mo_sdd.api import TaskSelectionError
from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader, TaskSelector
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

from .fixture_repo import CHANGE, FIXTURE_READ_PATHS, OWNER, FixtureApproval, prepare_repository

_NOW = datetime(2026, 11, 23, 12, 0, tzinfo=timezone.utc)


class MetadataOnlyTransport:
    """Observe fixed CLI metadata without a process or any model operation."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []

    def run(
        self,
        executable: Path,
        args: tuple[str, ...],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> ProbeCommandResult:
        self.calls.append(args)
        if args == ("--version",):
            return ProbeCommandResult(0, stdout=b"OpenAI Codex v0.171.0\n")
        if args == ("exec", "--help"):
            return ProbeCommandResult(0, stdout=b"Usage: codex exec --json\n")
        raise AssertionError("Metadata probe attempted an unexpected command")


class NeverExecutePlugin:
    """Expose controlled observations and reject any accidental model dispatch."""

    def __init__(self, capabilities: ExecutorCapabilities) -> None:
        self.capabilities = capabilities
        self.probe_calls = 0
        self.execute_calls = 0

    def probe(self) -> ExecutorCapabilities:
        self.probe_calls += 1
        return self.capabilities

    def execute(self, request: ModelRequest) -> ModelResult:
        self.execute_calls += 1
        raise AssertionError("Executor selection must never dispatch a model")


class ExecutorFoundationAcceptanceTests(TestCase):
    def setUp(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("Git is required for disposable repository acceptance")
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.private = Path(temporary.name)
        self.repository = self.private / "repo"
        prepare_repository(self.repository)
        self.git = LocalGitRevisionReader()
        self.approvals = FixtureApproval()
        self.service = TaskContextService(
            TaskSelector(self.approvals, self.git),
            ContextBuilder(self.git),
            ManualContextExporter(),
        )
        self.scope = TaskContextScope(
            owning_modules=(OWNER,),
            approved_read_paths=FIXTURE_READ_PATHS,
            change_paths=(CHANGE,),
            discover_feature_owners=False,
        )
        self.binary = self.private / "codex"
        self.binary.write_bytes(b"metadata-only executable identity")
        self.binary.chmod(0o755)
        self.handoff = self.private / "unwritten-handoff.zip"
        self.state_before = (self.repository / "docs/specs/STATE.json").read_bytes()
        self.git_before = self.git.inspect(self.repository)

    def request(self) -> ExecutorSelectionRequest:
        task, context = self.service.select_and_build(self.repository, self.scope)
        return ExecutorSelectionRequest(
            plugin_id="codex_cli",
            mode=ExecutionMode.CONTROLLED_PROPOSAL,
            model_request=ModelRequest(context, "gpt-5.6-sol"),
            task=task,
            authorization=self.approvals.assess(
                self.repository, self.git.inspect(self.repository), task.workstream_id, task.task_id
            ),
        )

    def probe(self, *, observed_at: datetime = _NOW) -> ExecutorCapabilities:
        return CodexCliProbe(
            transport=MetadataOnlyTransport(),
            locator=lambda _: str(self.binary),
            clock=lambda: observed_at,
        ).probe()

    def assert_no_repository_effects(self) -> None:
        self.assertEqual(
            self.state_before, (self.repository / "docs/specs/STATE.json").read_bytes()
        )
        self.assertEqual(self.git_before, self.git.inspect(self.repository))
        self.assertFalse(self.handoff.exists())
        self.assertFalse((self.repository / ".apatch").exists())

    def test_missing_codex_blocks_end_to_end(self) -> None:
        transport = MetadataOnlyTransport()
        probe = CodexCliProbe(
            transport=transport,
            locator=lambda _: None,
            clock=lambda: _NOW,
        )
        plugin = NeverExecutePlugin(probe.probe())
        selected = TrustedExecutorRegistry(plugin, clock=lambda: _NOW).select(self.request())
        self.assertEqual(RunStatus.BLOCKED, selected.status)
        self.assertEqual("EXECUTOR_IDENTITY_UNVERIFIED", selected.error_code)
        self.assertEqual([], transport.calls)
        self.assertEqual(0, plugin.execute_calls)
        self.assert_no_repository_effects()

    def test_stale_capability_evidence_blocks_selection(self) -> None:
        request = self.request()
        stale = NeverExecutePlugin(self.probe(observed_at=_NOW - timedelta(seconds=61)))
        registry = TrustedExecutorRegistry(stale, clock=lambda: _NOW)
        self.assertEqual("EXECUTOR_OBSERVATION_STALE", registry.select(request).error_code)
        self.assertEqual(0, stale.execute_calls)

        observed = NeverExecutePlugin(self.probe())
        self.binary.write_bytes(b"replaced executable with different content")
        drift = TrustedExecutorRegistry(observed, clock=lambda: _NOW).select(request)
        self.assertEqual("EXECUTOR_INSTALLATION_CHANGED", drift.error_code)
        self.assertEqual(0, observed.execute_calls)
        self.assert_no_repository_effects()

    def test_denied_isolation_has_no_fallback(self) -> None:
        capabilities = self.probe()
        claimed = replace(
            capabilities,
            controlled_proposal=CapabilityEvidence(CapabilityState.SUPPORTED, "fixture"),
            structured_output=CapabilityEvidence(CapabilityState.SUPPORTED, "fixture"),
            models=(
                ModelCapability(
                    "gpt-5.6-sol",
                    CapabilityEvidence(CapabilityState.SUPPORTED, "fixture"),
                ),
            ),
        )
        plugin = NeverExecutePlugin(claimed)
        registry = TrustedExecutorRegistry(plugin, clock=lambda: _NOW)
        request = self.request()
        self.assertEqual("TOOL_FREE_ISOLATION_UNVERIFIED", registry.select(request).error_code)
        plugin.capabilities = replace(
            claimed,
            tool_free_isolation=CapabilityEvidence(CapabilityState.SUPPORTED, "fixture"),
        )
        self.assertEqual("CONTROLLED_PROOF_NOT_AUTHORIZED", registry.select(request).error_code)
        prior_probes = plugin.probe_calls
        agent = registry.select(replace(request, mode=ExecutionMode.ISOLATED_AGENT))
        self.assertEqual("AGENT_MODE_NOT_AUTHORIZED", agent.error_code)
        self.assertEqual(prior_probes, plugin.probe_calls)
        self.assertEqual(0, plugin.execute_calls)
        self.assert_no_repository_effects()

    def test_existing_task_loop_gates_survive(self) -> None:
        store = SqliteRunStore(self.private / "evidence.sqlite3")
        self.addCleanup(store.close)
        git_index = LocalGitIndexReader()
        loop = TaskLoop(
            self.service,
            CodexCliPlugin(),
            ChangeSetValidator(self.git, git_index),
            ChangeSetZipProducer(self.git, git_index),
            store,
        )
        request = TaskRunRequest(
            repository=self.repository,
            scope=self.scope,
            model="gpt-5.6-sol",
            handoff_destination=self.handoff,
            commit_message="Refuse unsafe model execution\n\nDo not emit a patch.",
            runtime_lock=self.private / "task.lock",
        )
        self.approvals.approved = False
        with self.assertRaises(TaskSelectionError) as rejected:
            loop.run(request)
        self.assertEqual("TASK_UNAUTHORIZED", rejected.exception.code)
        self.assert_no_repository_effects()

        self.approvals.approved = True
        observed = loop.run(request)
        self.assertEqual(LoopStatus.BLOCKED, observed.status)
        self.assertEqual("TOOL_FREE_ISOLATION_UNVERIFIED", observed.error_code)
        self.assertEqual(1, observed.model_calls)
        self.assertIsNotNone(observed.run_id)
        if observed.run_id is not None:
            persisted = store.get_run(observed.run_id)
            self.assertIsNotNone(persisted)
            if persisted is not None:
                self.assertEqual("BLOCKED", persisted.status)
            self.assertEqual((), store.list_changes(observed.run_id))
        self.assert_no_repository_effects()
