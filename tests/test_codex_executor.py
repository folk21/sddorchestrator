"""Deferred contract tests for the provider-neutral controlled-model boundary."""

import json
from unittest import TestCase
from unittest.mock import Mock

from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_models.api import (
    ModelProtocolError,
    ModelRequest,
    ReplyKind,
    RunStatus,
)
from sddorchestrator.mo_models.codec import (
    TransportCapture,
    TransportStatus,
    decode_capture,
    decode_model_reply,
    reported_usage,
)
from sddorchestrator.mo_models.codex_cli import CodexCliExecutor

_BASE = "a" * 40


def reply(kind: str = "PATCH", payload: str = "safe replacement") -> bytes:
    return json.dumps({"kind": kind, "payload": payload, "base_commit": _BASE}).encode("utf-8")


def capture(
    stdout: bytes = b"",
    status: TransportStatus = TransportStatus.EXITED,
    exit_code: int | None = 0,
) -> TransportCapture:
    return TransportCapture(
        status=status,
        stdout=stdout,
        exit_code=exit_code,
        provider="fake-cli",
        model="fixture-model",
    )


class ControlledModelBoundaryTests(TestCase):
    def test_valid_patch_reply_from_fake_cli(self) -> None:
        result = decode_capture(capture(reply()), expected_base=_BASE, max_output_bytes=4096)
        self.assertEqual(RunStatus.COMPLETED, result.status)
        self.assertIsNotNone(result.reply)
        assert result.reply is not None
        self.assertEqual(ReplyKind.PATCH, result.reply.kind)
        self.assertEqual(_BASE, result.reply.base_commit)

    def test_needs_context_and_blocked_are_distinct(self) -> None:
        for kind in ("NEEDS_CONTEXT", "BLOCKED"):
            result = decode_capture(
                capture(reply(kind, "request or refusal")),
                expected_base=_BASE,
                max_output_bytes=4096,
            )
            assert result.reply is not None
            self.assertEqual(ReplyKind(kind), result.reply.kind)
            self.assertEqual(
                RunStatus.BLOCKED if kind == "BLOCKED" else RunStatus.COMPLETED,
                result.status,
            )

    def test_invalid_json_and_oversized_stdout_fail(self) -> None:
        for output in (
            b"not-json",
            b"{}",
            b'{"kind":"PATCH","kind":"BLOCKED"}',
            reply() + b" " * 5000,
        ):
            result = decode_capture(capture(output), expected_base=_BASE, max_output_bytes=4096)
            self.assertEqual(RunStatus.FAILED, result.status)
            self.assertIsNone(result.reply)
        with self.assertRaises(ModelProtocolError):
            decode_model_reply(reply(), expected_base="b" * 40)

    def test_timeout_cancel_nonzero_exit(self) -> None:
        cases = (
            (TransportStatus.TIMED_OUT, 0, RunStatus.TIMED_OUT),
            (TransportStatus.CANCELLED, 0, RunStatus.CANCELLED),
            (TransportStatus.EXITED, 1, RunStatus.FAILED),
        )
        for status, exit_code, expected in cases:
            result = decode_capture(
                capture(reply(), status, exit_code), expected_base=_BASE, max_output_bytes=4096
            )
            self.assertEqual(expected, result.status)
            self.assertIsNone(result.reply)

    def test_no_proven_tool_denial_blocks_execution(self) -> None:
        fake_context = Mock(spec=ContextBundle)
        request = ModelRequest(context=fake_context, model="mock-model")
        result = CodexCliExecutor().execute(request)
        self.assertEqual(RunStatus.BLOCKED, result.status)
        self.assertEqual("TOOL_FREE_ISOLATION_UNVERIFIED", result.error_code)
        self.assertIsNone(result.reply)

    def test_usage_unknown_is_not_zero(self) -> None:
        unknown = reported_usage({"type": "turn.completed", "usage": {}})
        self.assertEqual("unknown", unknown.source)
        self.assertIsNone(unknown.input_tokens)
        self.assertIsNone(unknown.output_tokens)
        known = reported_usage(
            {
                "type": "turn.completed",
                "usage": {
                    "input_tokens": 12,
                    "output_tokens": 4,
                    "cached_input_tokens": 2,
                },
            }
        )
        self.assertEqual("reported", known.source)
        self.assertEqual(
            (12, 4, 2),
            (
                known.input_tokens,
                known.output_tokens,
                known.cached_input_tokens,
            ),
        )
        self.assertEqual(
            "unknown",
            reported_usage(
                {"type": "turn.completed", "usage": {"input_tokens": True, "output_tokens": 4}}
            ).source,
        )
