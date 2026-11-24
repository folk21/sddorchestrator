"""Deferred MVP02-LP-T02 fake-capture regressions; no model process starts."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_models.api import (
    ExecutionMode,
    ExecutorSelectionRequest,
    ModelRequest,
    PilotCapturedProcess,
    PilotCaptureStatus,
    PilotSecurityRequest,
    PilotTransportLimits,
    PilotTransportRequest,
)
from sddorchestrator.mo_models.pilot_transport import (
    RefusalOnlyCodexPilotTransport,
    inspect_pilot_capture,
)
from sddorchestrator.mo_sdd.api import SelectedTask, TaskAuthorization


def _request() -> PilotTransportRequest:
    task = SelectedTask(
        task_id="MVP02-LP-T02",
        workstream_id="mvp-02-codex-live-pilot",
        base_commit="a" * 40,
        branch="feature/mvp02-codex-live-pilot-spec",
        subspec_path=Path("docs/specs/planned/codex-live-pilot/subspec.md"),
        plan_path=Path(
            "docs/specs/planned/codex-live-pilot/task_impl_plan_02_bounded_transport.md"
        ),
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
