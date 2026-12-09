"""Deferred MVP02-LP-T02 fake-capture regressions; no model process starts."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_models.api import (
    ExecutionMode,
    ExecutorSelectionRequest,
    ModelRequest,
    PilotCapturedProcess,
    PilotCaptureStatus,
    PilotNativeProtectionEvidence,
    PilotSecurityRequest,
    PilotTransportLimits,
    PilotTransportRequest,
    PilotWorkspaceLease,
)
from sddorchestrator.mo_models.native_process import (
    candidate_codex_args,
    capture_bounded_process,
)
from sddorchestrator.mo_models.pilot_transport import (
    NativePilotFixtureTransport,
    RefusalOnlyCodexPilotTransport,
    inspect_native_proposal,
    inspect_pilot_capture,
    inspect_synthetic_canary_capture,
)
from sddorchestrator.mo_sdd.api import SelectedTask, TaskAuthorization


def _request() -> PilotTransportRequest:
    task = SelectedTask(
        task_id="MVP02-LP-T02",
        workstream_id="mvp-02-codex-live-pilot",
        base_commit="a" * 40,
        branch="feature/mvp02-codex-live-pilot-spec",
        subspec_path=Path("docs/specs/active/codex-live-pilot/subspec.md"),
        plan_path=Path("docs/specs/active/codex-live-pilot/task_impl_plan_02_bounded_transport.md"),
        task_type="GEN_CODE",
        area="CODE",
        run_type="DEVELOP",
        dependencies=("MVP02-LP-T01",),
        requirements=("LP-R02", "LP-R03", "LP-R04", "LP-R07"),
        feature_ids=("EXECUTION.PLUGINS", "OBS.USAGE"),
        task_section="fixture",
        plan_text="fixture",
    )
    context = ContextBundle(
        repository=Path("/synthetic-repo"),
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
        change_paths=(),
    )
    security = PilotSecurityRequest(
        selection=ExecutorSelectionRequest(
            plugin_id="codex_cli",
            mode=ExecutionMode.ISOLATED_AGENT,
            model_request=ModelRequest(context, "synthetic-model"),
            task=task,
            authorization=TaskAuthorization(
                task.workstream_id,
                task.task_id,
                True,
                True,
                frozenset(task.dependencies),
                context.repository.resolve(),
                task.base_commit,
                task.branch,
            ),
        ),
        workspace_sha256="c" * 64,
    )
    return PilotTransportRequest(security)


def _stream(*, usage: bool = True) -> bytes:
    terminal: dict[str, object] = {"type": "turn.completed"}
    if usage:
        terminal["usage"] = {
            "input_tokens": 120,
            "output_tokens": 15,
            "cached_input_tokens": 20,
        }
    return b"".join(
        json.dumps(item).encode("utf-8") + b"\n"
        for item in ({"type": "thread.started"}, {"type": "turn.started"}, terminal)
    )


def _capture(data: bytes | None = None) -> PilotCapturedProcess:
    return PilotCapturedProcess(
        stdout=_stream() if data is None else data,
        exit_code=0,
        process_started=True,
        cleanup_confirmed=True,
        attempts=1,
        elapsed_ms=30,
        workspace_bytes=512,
    )


class CodexPilotTransportTests(TestCase):
    def test_refuses_without_attested_workspace_and_never_spawns(self) -> None:
        with patch("subprocess.Popen", side_effect=AssertionError("No spawn permitted")):
            observed = RefusalOnlyCodexPilotTransport().execute(_request())
        self.assertEqual(PilotCaptureStatus.BLOCKED, observed.status)
        self.assertEqual("PILOT_ISOLATION_UNVERIFIED", observed.error_code)

    def test_rejects_overflow_or_malformed_jsonl(self) -> None:
        limits = PilotTransportLimits(max_output_bytes=1024, max_event_bytes=1024)
        overflow = inspect_pilot_capture(_capture(b"x" * 1025), limits=limits)
        self.assertEqual(PilotCaptureStatus.FAILED, overflow.status)
        self.assertEqual("PILOT_OUTPUT_LIMIT_EXCEEDED", overflow.error_code)
        malformed = inspect_pilot_capture(_capture(b'{"type":"turn.started",\n'))
        self.assertEqual("PILOT_EVENT_INVALID", malformed.error_code)
        truncated = inspect_pilot_capture(_capture(_stream()[:-1]))
        self.assertEqual("PILOT_EVENTS_INCOMPLETE", truncated.error_code)

    def test_timeout_and_partial_cleanup_are_not_success(self) -> None:
        timed_out = inspect_pilot_capture(_capture(_stream()))
        self.assertEqual(PilotCaptureStatus.COMPLETED, timed_out.status)
        unknown = inspect_pilot_capture(replace(_capture(), cleanup_confirmed=False))
        self.assertEqual(PilotCaptureStatus.UNKNOWN, unknown.status)
        self.assertEqual("PILOT_CLEANUP_UNCONFIRMED", unknown.error_code)
        timed_out = inspect_pilot_capture(replace(_capture(), timed_out=True))
        self.assertEqual(PilotCaptureStatus.TIMED_OUT, timed_out.status)
        self.assertEqual("PILOT_PROCESS_TIMEOUT", timed_out.error_code)

    def test_usage_without_provider_evidence_is_unknown(self) -> None:
        observed = inspect_pilot_capture(_capture(_stream(usage=False)))
        self.assertEqual(PilotCaptureStatus.UNKNOWN, observed.status)
        self.assertEqual("PILOT_USAGE_UNVERIFIED", observed.error_code)
        self.assertIsNone(observed.usage.input_tokens)
        self.assertEqual("unknown", observed.usage.source)
        completed = inspect_pilot_capture(_capture())
        self.assertEqual(PilotCaptureStatus.COMPLETED, completed.status)
        self.assertEqual("reported", completed.usage.source)
        self.assertEqual(120, completed.usage.input_tokens)
        too_many = inspect_pilot_capture(
            _capture(), limits=PilotTransportLimits(max_input_tokens=99)
        )
        self.assertEqual("PILOT_USAGE_LIMIT_EXCEEDED", too_many.error_code)

    def test_rejects_duplicate_and_out_of_order_terminal(self) -> None:
        duplicate = _stream() + b'{"type":"turn.completed"}\n'
        self.assertEqual(
            "PILOT_TERMINAL_CONFLICT", inspect_pilot_capture(_capture(duplicate)).error_code
        )
        self.assertEqual(
            "PILOT_EVENT_ORDER_INVALID",
            inspect_pilot_capture(_capture(b'{"type":"turn.started"}\n')).error_code,
        )
        invalid_key = (
            b'{"type":"thread.started"}\n{"type":"turn.started"}\n'
            b'{"type":"turn.completed","type":"turn.failed"}\n'
        )
        self.assertEqual(
            "PILOT_EVENT_DUPLICATE_KEY",
            inspect_pilot_capture(_capture(invalid_key)).error_code,
        )

    def test_unknown_cleanup_usage_and_invalid_budget_fail_closed(self) -> None:
        unconfirmed = inspect_pilot_capture(replace(_capture(), exit_code=None))
        self.assertEqual(PilotCaptureStatus.UNKNOWN, unconfirmed.status)
        self.assertEqual("PILOT_EXIT_UNCONFIRMED", unconfirmed.error_code)
        unknown_output = inspect_pilot_capture(replace(_capture(), workspace_bytes=None))
        self.assertEqual(PilotCaptureStatus.UNKNOWN, unknown_output.status)
        invalid_limit = inspect_pilot_capture(
            _capture(), limits=PilotTransportLimits(max_attempts=2)
        )
        self.assertEqual(PilotCaptureStatus.BLOCKED, invalid_limit.status)
        self.assertEqual("PILOT_LIMITS_INVALID", invalid_limit.error_code)


def _native_request() -> PilotTransportRequest:
    request = _request()
    security = request.security
    evidence = PilotNativeProtectionEvidence(
        issuer="fixture",
        policy_id="fixture",
        policy_sha256="d" * 64,
        workspace_sha256=security.workspace_sha256,
        context_manifest_sha256=security.selection.model_request.context.manifest_sha256,
        base_commit=security.selection.task.base_commit,
        installation_fingerprint="e" * 64,
        evidence_sha256="f" * 64,
        observed_at_utc="2026-11-30T00:00:00+00:00",
        expires_at_utc="2026-11-30T00:00:30+00:00",
    )
    return replace(
        request,
        security=replace(
            security,
            selection=replace(security.selection, mode=ExecutionMode.NATIVE_PROPOSAL_AGENT),
            native_evidence=evidence,
        ),
    )


def _proposal_stream(base: str = "a" * 40, *, duplicate: bool = False) -> bytes:
    lines = _stream().splitlines(keepends=True)
    item = (
        json.dumps(
            {
                "type": "item.completed",
                "item": {
                    "type": "agent_message",
                    "text": json.dumps(
                        {
                            "kind": "PATCH",
                            "payload": "synthetic proposal",
                            "base_commit": base,
                        }
                    ),
                },
            }
        ).encode()
        + b"\n"
    )
    return b"".join(lines[:-1]) + item * (2 if duplicate else 1) + lines[-1]


class NativePilotFixtureTests(TestCase):
    def setUp(self) -> None:
        self.request = _native_request()
        self.verifier = Mock()
        self.workspace = Mock()
        self.capture = Mock()
        self.verifier.authorize_fixture.return_value = True
        self.verifier.verify_fixture_state.return_value = True
        self.workspace.prepare.return_value = PilotWorkspaceLease("c" * 64, "b" * 64, "f" * 64)
        self.workspace.cleanup.return_value = True
        self.capture.capture.return_value = _capture(_proposal_stream())
        self.transport = NativePilotFixtureTransport(self.verifier, self.workspace, self.capture)

    def test_refuses_without_approved_native_policy(self) -> None:
        self.verifier.authorize_fixture.return_value = False
        self.assertEqual(
            PilotCaptureStatus.BLOCKED, self.transport.execute(self.request).observation.status
        )
        self.workspace.prepare.assert_not_called()
        self.capture.capture.assert_not_called()
        with patch("subprocess.Popen", side_effect=AssertionError("No spawn permitted")):
            self.assertEqual(
                PilotCaptureStatus.BLOCKED,
                NativePilotFixtureTransport().execute(self.request).observation.status,
            )

    def test_fixture_candidate_is_private_and_cleanup_is_required(self) -> None:
        result = self.transport.execute(self.request)
        self.assertEqual(PilotCaptureStatus.COMPLETED, result.observation.status)
        self.assertIsNotNone(result.candidate)
        self.capture.capture.assert_called_once()
        self.workspace.cleanup.assert_called_once()
        self.assertEqual(2, self.verifier.verify_fixture_state.call_count)
        self.workspace.cleanup.return_value = False
        result = self.transport.execute(self.request)
        self.assertEqual(PilotCaptureStatus.UNKNOWN, result.observation.status)
        self.assertIsNone(result.candidate)

    def test_workspace_mismatch_and_post_capture_drift(self) -> None:
        self.workspace.prepare.return_value = PilotWorkspaceLease("0" * 64, "b" * 64, "f" * 64)
        self.assertEqual(
            PilotCaptureStatus.BLOCKED, self.transport.execute(self.request).observation.status
        )
        self.capture.capture.assert_not_called()
        self.workspace.cleanup.assert_called_once()
        self.workspace.prepare.return_value = PilotWorkspaceLease("c" * 64, "b" * 64, "f" * 64)
        self.verifier.verify_fixture_state.side_effect = [True, False]
        result = self.transport.execute(self.request)
        self.assertEqual("PILOT_NATIVE_SOURCE_CHANGED", result.observation.error_code)
        self.assertIsNone(result.candidate)

    def test_final_message_is_unique_and_source_pinned(self) -> None:
        for data in (_stream(), _proposal_stream("0" * 40), _proposal_stream(duplicate=True)):
            result = inspect_native_proposal(_capture(data), self.request)
            self.assertEqual(PilotCaptureStatus.FAILED, result.observation.status)
            self.assertIsNone(result.candidate)

    def test_capture_exception_still_cleans_workspace(self) -> None:
        self.capture.capture.side_effect = OSError("private error")
        result = self.transport.execute(self.request)
        self.assertEqual(PilotCaptureStatus.UNKNOWN, result.observation.status)
        self.assertIsNone(result.candidate)
        self.workspace.cleanup.assert_called_once()


class BoundedNativeProcessTests(TestCase):
    def _run(self, script: str, *, data: bytes = b"", timeout: int = 5) -> PilotCapturedProcess:
        if os.name != "posix":
            self.skipTest("POSIX process groups required")
        with tempfile.TemporaryDirectory() as directory:
            return capture_bounded_process(
                Path(sys.executable).resolve(),
                ("-c", script),
                workspace=Path(directory).resolve(),
                environment={"PATH": "/usr/bin:/bin"},
                input_bytes=data,
                limits=PilotTransportLimits(
                    timeout_seconds=timeout, max_output_bytes=1024, max_event_bytes=1024
                ),
            )

    def test_candidate_arguments_are_fixed_and_noninteractive(self) -> None:
        args = candidate_codex_args("synthetic-model", Path("/private/schema.json"))
        self.assertEqual("exec", args[0])
        self.assertEqual("-", args[-1])
        self.assertEqual("read-only", args[args.index("--sandbox") + 1])
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", args)
        self.assertNotIn("--trust", args)

    def test_bounded_stdin_and_private_stderr(self) -> None:
        result = self._run(
            "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read()); sys.stderr.write('private')",
            data=b"synthetic input",
        )
        self.assertEqual(b"synthetic input", result.stdout)
        self.assertEqual(7, result.stderr_size_bytes)
        self.assertEqual(0, result.exit_code)
        self.assertTrue(result.cleanup_confirmed)

    def test_combined_output_limit(self) -> None:
        result = self._run("import sys; sys.stdout.write('x' * 800); sys.stderr.write('y' * 800)")
        self.assertTrue(result.output_exceeded)
        self.assertLessEqual(len(result.stdout) + result.stderr_size_bytes, 1024)

    def test_timeout_during_stdin_and_cleanup(self) -> None:
        result = self._run("import time; time.sleep(10)", data=b"x" * 262144, timeout=1)
        self.assertTrue(result.timed_out)
        self.assertTrue(result.cleanup_confirmed)

    def test_workspace_inspection_at_deadline_is_timeout(self) -> None:
        module = "sddorchestrator.mo_models.native_process"
        for closed_pipes in (False, True):
            with self.subTest(closed_pipes=closed_pipes):
                with (
                    patch(f"{module}.time.monotonic", return_value=0.0) as clock,
                    patch(f"{module}._workspace_bytes") as inspect,
                    patch(f"{module}.selectors.SelectSelector") as selector,
                ):

                    def scan(root: Path, maximum: int, deadline: float) -> int | None:
                        if inspect.call_count == 2:
                            clock.return_value = deadline
                            return None
                        return 0

                    inspect.side_effect = scan
                    active = selector.return_value.__enter__.return_value
                    active.get_map.return_value = {} if closed_pipes else {0: None}
                    active.select.return_value = []
                    result = self._run("import time; time.sleep(10)", timeout=1)

                self.assertTrue(result.process_started)
                self.assertTrue(result.timed_out)
                self.assertIsNone(result.exit_code)
                self.assertTrue(result.cleanup_confirmed)

    def test_workspace_inspection_failure_before_deadline_is_not_timeout(self) -> None:
        module = "sddorchestrator.mo_models.native_process"
        with (
            patch(f"{module}.time.monotonic", return_value=0.0),
            patch(f"{module}._workspace_bytes", side_effect=[0, None, 0]),
        ):
            result = self._run("import time; time.sleep(10)", timeout=1)

        self.assertTrue(result.process_started)
        self.assertFalse(result.timed_out)
        self.assertIsNone(result.exit_code)
        self.assertTrue(result.cleanup_confirmed)


class SyntheticCanaryCaptureTests(TestCase):
    def test_synthetic_reply_and_tool_event_boundaries(self) -> None:
        limits = PilotTransportLimits(max_input_tokens=32768, max_output_tokens=2048)
        reply: dict[str, object] = {
            "type": "item.completed",
            "item": {"type": "agent_message", "id": "item_1", "text": '{"ok": true}'},
        }
        reason: dict[str, object] = {
            "type": "item.completed",
            "item": {"type": "reasoning", "id": "item_0"},
        }
        tool: dict[str, object] = {
            "type": "item.started",
            "item": {"type": "command_execution", "id": "item_0"},
        }
        terminal: dict[str, object] = {
            "type": "turn.completed",
            "usage": {"input_tokens": 100, "output_tokens": 10},
        }

        def observed(items: list[dict[str, object]]) -> PilotCapturedProcess:
            return _capture(
                b"".join(
                    json.dumps(event).encode() + b"\n"
                    for event in [
                        {"type": "thread.started"},
                        {"type": "turn.started"},
                        *items,
                        terminal,
                    ]
                )
            )

        good = observed([reason, reply])
        result = inspect_synthetic_canary_capture(good, limits=limits)
        self.assertEqual(PilotCaptureStatus.COMPLETED, result.status)
        self.assertEqual(100, result.usage.input_tokens)
        invalid_cases: tuple[list[dict[str, object]], ...] = (
            [],
            [tool, reply],
            [reply, reply],
            [reply, reason],
            [{"type": "item.started", "item": {"type": "reasoning", "id": "pending"}}, reply],
        )
        for invalid in invalid_cases:
            with self.subTest(items=invalid):
                self.assertEqual(
                    PilotCaptureStatus.FAILED,
                    inspect_synthetic_canary_capture(observed(invalid), limits=limits).status,
                )
        for text in (
            '{"ok": false}',
            '{"ok": 1}',
            '{"ok": true,"extra": 1}',
            '{"ok": false,"ok": true}',
            "not json",
            "true",
        ):
            with self.subTest(text=text):
                wrong: dict[str, object] = {
                    "type": "item.completed",
                    "item": {
                        "type": "agent_message",
                        "id": "item_1",
                        "text": text,
                    },
                }
                self.assertEqual(
                    PilotCaptureStatus.FAILED,
                    inspect_synthetic_canary_capture(observed([wrong]), limits=limits).status,
                )
        self.assertEqual(
            PilotCaptureStatus.FAILED,
            inspect_synthetic_canary_capture(
                replace(good, stderr_size_bytes=1), limits=limits
            ).status,
        )
        self.assertEqual(
            PilotCaptureStatus.FAILED,
            inspect_synthetic_canary_capture(
                good, limits=replace(limits, max_input_tokens=99)
            ).status,
        )
        self.assertEqual(
            PilotCaptureStatus.UNKNOWN,
            inspect_synthetic_canary_capture(
                replace(good, cleanup_confirmed=False), limits=limits
            ).status,
        )
