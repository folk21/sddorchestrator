"""MVP02-LP-T05: disposable, non-executing pilot acceptance boundaries."""

from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from sddorchestrator.mo_changes.source import LocalGitIndexReader
from sddorchestrator.mo_changes.validate import ChangeSetValidator
from sddorchestrator.mo_context.builder import ContextBuilder
from sddorchestrator.mo_context.exporter import ManualContextExporter
from sddorchestrator.mo_handoff.zip_producer import ChangeSetZipProducer
from sddorchestrator.mo_models.api import (
    ExecutionMode,
    ExecutorSelectionRequest,
    ModelReply,
    ModelRequest,
    ModelResult,
    PilotCapturedProcess,
    PilotCaptureStatus,
    PilotNativeProtectionEvidence,
    PilotSecurityRequest,
    PilotSecurityResult,
    PilotTransportRequest,
    PilotWorkspaceLease,
    ReplyKind,
    RunStatus,
)
from sddorchestrator.mo_models.pilot_transport import (
    NativePilotFixtureTransport,
    RefusalOnlyCodexPilotTransport,
    inspect_pilot_capture,
)
from sddorchestrator.mo_orchestration.api import (
    LoopStatus,
    PilotNativeReviewRequest,
    PilotProposalReviewRequest,
    TaskContextScope,
)
from sddorchestrator.mo_orchestration.pilot_review import PilotProposalReviewer
from sddorchestrator.mo_orchestration.runner import TaskContextService
from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader, TaskSelector

from .fixture_repo import CHANGE, OWNER, FixtureApproval, prepare_repository


class FixtureHostPreflight:
    """A synthetic completed gate; never used for real host authorization."""

    def inspect(self, request: PilotSecurityRequest) -> PilotSecurityResult:
        return PilotSecurityResult(RunStatus.COMPLETED, "FIXTURE_ONLY_NOT_HOST_EVIDENCE")


def _captured_stream(*, usage: bool = True) -> PilotCapturedProcess:
    terminal: dict[str, object] = {"type": "turn.completed"}
    if usage:
        terminal["usage"] = {"input_tokens": 12, "output_tokens": 3}
    events = ({"type": "thread.started"}, {"type": "turn.started"}, terminal)
    data = b"".join(json.dumps(event).encode("utf-8") + b"\n" for event in events)
    return PilotCapturedProcess(
        stdout=data,
        exit_code=0,
        process_started=True,
        cleanup_confirmed=True,
        attempts=1,
        elapsed_ms=20,
        workspace_bytes=128,
    )


class LivePilotAcceptanceTests(TestCase):
    """Exercise real source and ZIP gates without running Codex or apatch."""

    def setUp(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("Git is required for disposable acceptance fixtures")
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.private = Path(temporary.name)
        self.repository = self.private / "source"
        prepare_repository(self.repository)
        self.destination = self.private / "sddorchestrator-PATCH-pilot-fixture.zip"
        self.git = LocalGitRevisionReader()
        self.approvals = FixtureApproval()
        self.contexts = TaskContextService(
            TaskSelector(self.approvals, self.git),
            ContextBuilder(self.git),
            ManualContextExporter(),
        )
        task, context = self.contexts.select_and_build(
            self.repository,
            TaskContextScope(
                owning_modules=(OWNER,),
                change_paths=(CHANGE,),
                discover_feature_owners=False,
            ),
        )
        self.security = PilotSecurityRequest(
            selection=ExecutorSelectionRequest(
                plugin_id="codex_cli",
                mode=ExecutionMode.ISOLATED_AGENT,
                model_request=ModelRequest(context, "fixture-model"),
                task=task,
                authorization=self.approvals.assess(
                    self.repository,
                    self.git.inspect(self.repository),
                    task.workstream_id,
                    task.task_id,
                ),
            ),
            workspace_sha256="c" * 64,
        )
        self.before = self.git.inspect(self.repository)
        self.state_before = (self.repository / "docs/specs/STATE.json").read_bytes()
        self.observation = inspect_pilot_capture(_captured_stream())
        self.assertEqual(PilotCaptureStatus.COMPLETED, self.observation.status)

    def _request(self, *, path: str = CHANGE) -> PilotProposalReviewRequest:
        context = self.security.selection.model_request.context
        reply = ModelReply(
            ReplyKind.PATCH,
            json.dumps(
                {"changes": [{"action": "add", "path": path, "new_content": "value = 42\n"}]}
            ),
            context.base_commit,
        )
        return PilotProposalReviewRequest(
            security=self.security,
            transport=self.observation,
            candidate=ModelResult(
                RunStatus.COMPLETED,
                "codex-cli",
                "fixture-model",
                reply,
                self.observation.usage,
            ),
            repository=self.repository,
            expected_manifest_sha256=context.manifest_sha256,
            approved_change_paths=(CHANGE,),
            destination=self.destination,
            commit_message="Review disposable candidate\n\nNever apply model changes.",
        )

    def _reviewer(self, *, fixture_gate: bool = False) -> PilotProposalReviewer:
        index = LocalGitIndexReader()
        return PilotProposalReviewer(
            self.git,
            ChangeSetValidator(self.git, index),
            ChangeSetZipProducer(self.git, index),
            preflight=FixtureHostPreflight() if fixture_gate else None,
        )

    def _assert_source_unchanged(self) -> None:
        self.assertEqual(self.before, self.git.inspect(self.repository))
        self.assertEqual(
            self.state_before, (self.repository / "docs/specs/STATE.json").read_bytes()
        )
        self.assertFalse((self.repository / CHANGE).exists())
        self.assertFalse((self.repository / ".apatch").exists())

    def test_unauthorized_live_attempt_blocks(self) -> None:
        transport = RefusalOnlyCodexPilotTransport()
        with patch("subprocess.Popen", side_effect=AssertionError("No model process allowed")):
            transport_result = transport.execute(PilotTransportRequest(self.security))
        self.assertEqual(PilotCaptureStatus.BLOCKED, transport_result.status)
        self.assertEqual("PILOT_ISOLATION_UNVERIFIED", transport_result.error_code)
        review = self._reviewer().review(self._request())
        self.assertEqual(LoopStatus.BLOCKED, review.status)
        self.assertEqual("PILOT_ISOLATION_UNVERIFIED", review.error_code)
        self.assertFalse(self.destination.exists())
        self._assert_source_unchanged()

    def test_untrusted_workspace_changes_never_enter_zip(self) -> None:
        review = self._reviewer(fixture_gate=True).review(
            self._request(path="docs/specs/STATE.json")
        )
        self.assertEqual(LoopStatus.FAILED, review.status)
        self.assertEqual("PROTECTED_PATH", review.error_code)
        self.assertFalse(self.destination.exists())
        self._assert_source_unchanged()

    def test_interruption_leaves_review_unresolved(self) -> None:
        interrupted = replace(_captured_stream(), cleanup_confirmed=False)
        observation = inspect_pilot_capture(interrupted)
        self.assertEqual(PilotCaptureStatus.UNKNOWN, observation.status)
        self.assertEqual("PILOT_CLEANUP_UNCONFIRMED", observation.error_code)
        review = self._reviewer(fixture_gate=True).review(
            replace(self._request(), transport=observation)
        )
        self.assertEqual(LoopStatus.UNKNOWN, review.status)
        self.assertEqual("PILOT_REVIEW_TRANSPORT_UNKNOWN", review.error_code)
        self.assertFalse(self.destination.exists())
        self._assert_source_unchanged()

    def test_cancelled_and_timed_out_capture_never_publish(self) -> None:
        cases = (
            (replace(_captured_stream(), cancelled=True), PilotCaptureStatus.CANCELLED),
            (replace(_captured_stream(), timed_out=True), PilotCaptureStatus.TIMED_OUT),
        )
        for capture, expected_status in cases:
            with self.subTest(status=expected_status.value):
                observed = inspect_pilot_capture(capture)
                self.assertEqual(expected_status, observed.status)
                review = self._reviewer(fixture_gate=True).review(
                    replace(self._request(), transport=observed)
                )
                self.assertEqual(LoopStatus.FAILED, review.status)
                self.assertFalse(self.destination.exists())
        self._assert_source_unchanged()

    def test_oversized_capture_never_enters_review(self) -> None:
        observed = inspect_pilot_capture(replace(_captured_stream(), output_exceeded=True))
        self.assertEqual(PilotCaptureStatus.FAILED, observed.status)
        self.assertEqual("PILOT_OUTPUT_LIMIT_EXCEEDED", observed.error_code)
        review = self._reviewer(fixture_gate=True).review(
            replace(self._request(), transport=observed)
        )
        self.assertEqual(LoopStatus.FAILED, review.status)
        self.assertFalse(self.destination.exists())
        self._assert_source_unchanged()

    def test_disposable_candidate_produces_review_only_zip(self) -> None:
        review = self._reviewer(fixture_gate=True).review(self._request())
        self.assertEqual(LoopStatus.REVIEW_REQUIRED, review.status)
        self.assertEqual((CHANGE,), review.changed_paths)
        self.assertIsNotNone(review.handoff)
        self.assertTrue(self.destination.is_file())
        with zipfile.ZipFile(self.destination) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(b"value = 42\n", archive.read(f"{self.repository.name}/{CHANGE}"))
            metadata = json.loads(archive.read(f"{self.repository.name}/.apatch/params.json"))
            self.assertEqual(self.before.head, metadata["base_commit"])
            self.assertEqual(self.before.branch, metadata["feature_branch"])
        if review.handoff is not None:
            self.assertEqual(
                hashlib.sha256(self.destination.read_bytes()).hexdigest(),
                review.handoff.sha256,
            )
        self._assert_source_unchanged()

    def test_stale_source_blocks_before_handoff(self) -> None:
        (self.repository / "docs/specs/STATE.json").write_bytes(self.state_before + b"\n")
        review = self._reviewer(fixture_gate=True).review(self._request())
        self.assertEqual(LoopStatus.BLOCKED, review.status)
        self.assertEqual("PILOT_REVIEW_SOURCE_DRIFT", review.error_code)
        self.assertFalse(self.destination.exists())
        self.assertFalse((self.repository / CHANGE).exists())

    def test_unknown_usage_never_counts_as_completed_capture(self) -> None:
        observation = inspect_pilot_capture(_captured_stream(usage=False))
        self.assertEqual(PilotCaptureStatus.UNKNOWN, observation.status)
        self.assertEqual("PILOT_USAGE_UNVERIFIED", observation.error_code)
        review = self._reviewer(fixture_gate=True).review(
            replace(self._request(), transport=observation)
        )
        self.assertEqual(LoopStatus.UNKNOWN, review.status)
        self.assertFalse(self.destination.exists())
        self._assert_source_unchanged()

    def test_native_fixture_transport_enters_real_review_only_zip(self) -> None:
        original = self._request()
        context = self.security.selection.model_request.context
        evidence = PilotNativeProtectionEvidence(
            issuer="fixture",
            policy_id="fixture",
            policy_sha256="d" * 64,
            workspace_sha256=self.security.workspace_sha256,
            context_manifest_sha256=context.manifest_sha256,
            base_commit=context.base_commit,
            installation_fingerprint="e" * 64,
            evidence_sha256="f" * 64,
            observed_at_utc="2026-11-30T00:00:00+00:00",
            expires_at_utc="2026-11-30T00:00:30+00:00",
        )
        security = replace(
            self.security,
            selection=replace(self.security.selection, mode=ExecutionMode.NATIVE_PROPOSAL_AGENT),
            native_evidence=evidence,
        )
        request = PilotNativeReviewRequest(
            PilotTransportRequest(security),
            original.repository,
            original.expected_manifest_sha256,
            original.approved_change_paths,
            original.destination,
            original.commit_message,
        )
        reply = original.candidate.reply
        if reply is None:
            self.fail("Fixture candidate must contain a reply")
        item = (
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {
                        "type": "agent_message",
                        "text": json.dumps(
                            {
                                "kind": reply.kind.value,
                                "payload": reply.payload,
                                "base_commit": reply.base_commit,
                            }
                        ),
                    },
                }
            ).encode("utf-8")
            + b"\n"
        )
        captured = _captured_stream()
        lines = captured.stdout.splitlines(keepends=True)
        capture = Mock()
        capture.capture.return_value = replace(
            captured, stdout=b"".join(lines[:-1]) + item + lines[-1]
        )
        workspace = Mock()
        workspace.prepare.return_value = PilotWorkspaceLease(
            evidence.workspace_sha256, evidence.context_manifest_sha256, evidence.evidence_sha256
        )
        workspace.cleanup.return_value = True
        verifier = Mock()
        verifier.authorize_fixture.return_value = True
        verifier.verify_fixture_state.return_value = True
        index = LocalGitIndexReader()
        reviewer = PilotProposalReviewer(
            self.git,
            ChangeSetValidator(self.git, index),
            ChangeSetZipProducer(self.git, index),
            preflight=FixtureHostPreflight(),
            native_tasks=TaskSelector(self.approvals, self.git),
            native_transport=NativePilotFixtureTransport(verifier, workspace, capture),
        )
        review = reviewer.review_native_fixture(request)
        self.assertEqual(LoopStatus.REVIEW_REQUIRED, review.status, review.error_code)
        self.assertEqual((CHANGE,), review.changed_paths)
        capture.capture.assert_called_once()
        workspace.cleanup.assert_called_once()
        with zipfile.ZipFile(self.destination) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(b"value = 42\n", archive.read(f"{self.repository.name}/{CHANGE}"))
        self._assert_source_unchanged()
