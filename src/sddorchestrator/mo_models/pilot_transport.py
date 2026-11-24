"""Bounded offline Codex JSONL inspection and a refusal-only pilot transport."""

from __future__ import annotations

import json
from typing import cast

from sddorchestrator.mo_models.api import (
    PilotCapturedProcess,
    PilotCaptureStatus,
    PilotTransportLimits,
    PilotTransportObservation,
    PilotTransportRequest,
    RunStatus,
    TokenUsage,
)
from sddorchestrator.mo_models.pilot_security import PilotSecurityPreflight

_KNOWN_EVENTS = frozenset(
    {
        "thread.started",
        "turn.started",
        "item.started",
        "item.updated",
        "item.completed",
        "turn.completed",
        "turn.failed",
        "error",
    }
)
_TERMINAL_EVENTS = frozenset({"turn.completed", "turn.failed"})


class _InvalidEvent(ValueError):
    """A sanitized parsing failure; never carry provider content in the code."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject conflicting JSON fields instead of silently using the last value."""
    result: dict[str, object] = {}
    for name, value in pairs:
        if name in result:
            raise _InvalidEvent("PILOT_EVENT_DUPLICATE_KEY")
        result[name] = value
    return result


def _reported_tokens(event: dict[str, object]) -> TokenUsage:
    """Keep absent or invalid CLI usage explicitly unknown or malformed."""
    if "usage" not in event:
        return TokenUsage()
    raw = event["usage"]
    if not isinstance(raw, dict):
        raise _InvalidEvent("PILOT_USAGE_INVALID")
    fields = cast(dict[str, object], raw)
    expected = {"input_tokens", "output_tokens", "cached_input_tokens"}
    if any(name not in expected for name in fields):
        raise _InvalidEvent("PILOT_USAGE_INVALID")

    def count(value: object) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise _InvalidEvent("PILOT_USAGE_INVALID")
        return value

    input_count = count(fields.get("input_tokens"))
    output_count = count(fields.get("output_tokens"))
    cached = fields.get("cached_input_tokens")
    cached_count = count(cached) if cached is not None else None
    return TokenUsage(
        input_tokens=input_count,
        output_tokens=output_count,
        cached_input_tokens=cached_count,
        source="reported",
    )


def _valid_limits(limits: PilotTransportLimits) -> bool:
    fields = (
        limits.timeout_seconds,
        limits.max_output_bytes,
        limits.max_event_bytes,
        limits.max_events,
        limits.max_attempts,
        limits.max_workspace_bytes,
        limits.max_input_tokens,
        limits.max_output_tokens,
    )
    if any(type(value) is not int for value in fields):
        return False
    return (
        1 <= limits.timeout_seconds <= 600
        and 1024 <= limits.max_output_bytes <= 131072
        and 128 <= limits.max_event_bytes <= min(32768, limits.max_output_bytes)
        and 1 <= limits.max_events <= 256
        and limits.max_attempts == 1
        and 1 <= limits.max_workspace_bytes <= 104857600
        and 1 <= limits.max_input_tokens <= 10000000
        and 1 <= limits.max_output_tokens <= 1000000
    )


def inspect_pilot_capture(
    capture: PilotCapturedProcess,
    *,
    limits: PilotTransportLimits = PilotTransportLimits(),
) -> PilotTransportObservation:
    """Classify private captured data; never spawn Codex or authorize execution."""

    def result(
        status: PilotCaptureStatus,
        code: str | None = None,
        *,
        events: int = 0,
        terminal: str | None = None,
        usage: TokenUsage = TokenUsage(),
    ) -> PilotTransportObservation:
        return PilotTransportObservation(status, code, events, terminal, usage)

    if not _valid_limits(limits):
        return result(PilotCaptureStatus.BLOCKED, "PILOT_LIMITS_INVALID")
    if not capture.process_started:
        return result(PilotCaptureStatus.BLOCKED, "PILOT_PROCESS_NOT_STARTED")
    if type(capture.stdout) is not bytes:
        return result(PilotCaptureStatus.UNKNOWN, "PILOT_OUTPUT_UNVERIFIED")
    if (
        type(capture.attempts) is not int
        or not 1 <= capture.attempts <= limits.max_attempts
        or type(capture.stderr_size_bytes) is not int
        or capture.stderr_size_bytes < 0
        or capture.elapsed_ms is None
        or type(capture.elapsed_ms) is not int
        or capture.elapsed_ms < 0
        or capture.workspace_bytes is None
        or type(capture.workspace_bytes) is not int
        or capture.workspace_bytes < 0
    ):
        return result(PilotCaptureStatus.UNKNOWN, "PILOT_PROCESS_EVIDENCE_UNKNOWN")
    if not capture.cleanup_confirmed:
        return result(PilotCaptureStatus.UNKNOWN, "PILOT_CLEANUP_UNCONFIRMED")
    if capture.cancelled:
        return result(PilotCaptureStatus.CANCELLED, "PILOT_PROCESS_CANCELLED")
    if capture.timed_out or capture.elapsed_ms > limits.timeout_seconds * 1000:
        return result(PilotCaptureStatus.TIMED_OUT, "PILOT_PROCESS_TIMEOUT")
    if capture.workspace_bytes > limits.max_workspace_bytes:
        return result(PilotCaptureStatus.FAILED, "PILOT_WORKSPACE_LIMIT_EXCEEDED")
    if (
        capture.output_exceeded
        or len(capture.stdout) + capture.stderr_size_bytes > limits.max_output_bytes
    ):
        return result(PilotCaptureStatus.FAILED, "PILOT_OUTPUT_LIMIT_EXCEEDED")
    if capture.exit_code is None:
        return result(PilotCaptureStatus.UNKNOWN, "PILOT_EXIT_UNCONFIRMED")
    if capture.exit_code != 0:
        return result(PilotCaptureStatus.FAILED, "PILOT_PROCESS_FAILED")
    if not capture.stdout or not capture.stdout.endswith(b"\n"):
        return result(PilotCaptureStatus.FAILED, "PILOT_EVENTS_INCOMPLETE")
    event_count = 0
    terminal_type: str | None = None
    seen_thread = False
    seen_turn = False
    usage = TokenUsage()
    try:
        for line in capture.stdout.split(b"\n")[:-1]:
            event_count += 1
            if event_count > limits.max_events or len(line) > limits.max_event_bytes:
                raise _InvalidEvent("PILOT_EVENT_LIMIT_EXCEEDED")
            if not line or b"\x00" in line:
                raise _InvalidEvent("PILOT_EVENT_INVALID")
            try:
                event: object = json.loads(
                    line.decode("utf-8"), object_pairs_hook=_unique_json_object
                )
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise _InvalidEvent("PILOT_EVENT_INVALID") from exc
            if not isinstance(event, dict):
                raise _InvalidEvent("PILOT_EVENT_INVALID")
            fields = cast(dict[str, object], event)
            event_type = fields.get("type")
            if not isinstance(event_type, str) or event_type not in _KNOWN_EVENTS:
                raise _InvalidEvent("PILOT_EVENT_UNSUPPORTED")
            if terminal_type is not None:
                raise _InvalidEvent("PILOT_TERMINAL_CONFLICT")
            if event_type == "thread.started":
                if seen_thread or seen_turn:
                    raise _InvalidEvent("PILOT_EVENT_ORDER_INVALID")
                seen_thread = True
            elif event_type == "turn.started":
                if not seen_thread or seen_turn:
                    raise _InvalidEvent("PILOT_EVENT_ORDER_INVALID")
                seen_turn = True
            elif not seen_turn:
                raise _InvalidEvent("PILOT_EVENT_ORDER_INVALID")
            if event_type == "error":
                raise _InvalidEvent("PILOT_PROVIDER_ERROR")
            if event_type in _TERMINAL_EVENTS:
                terminal_type = event_type
                if event_type == "turn.completed":
                    usage = _reported_tokens(fields)
    except _InvalidEvent as exc:
        return result(PilotCaptureStatus.FAILED, exc.code, events=event_count)
    if terminal_type is None:
        return result(PilotCaptureStatus.FAILED, "PILOT_TERMINAL_MISSING", events=event_count)
    if terminal_type == "turn.failed":
        return result(
            PilotCaptureStatus.FAILED,
            "PILOT_TURN_FAILED",
            events=event_count,
            terminal=terminal_type,
        )
    if usage.source != "reported":
        return result(
            PilotCaptureStatus.UNKNOWN,
            "PILOT_USAGE_UNVERIFIED",
            events=event_count,
            terminal=terminal_type,
        )
    if (
        usage.input_tokens is None
        or usage.output_tokens is None
        or usage.input_tokens > limits.max_input_tokens
        or usage.output_tokens > limits.max_output_tokens
    ):
        return result(
            PilotCaptureStatus.FAILED,
            "PILOT_USAGE_LIMIT_EXCEEDED",
            events=event_count,
            terminal=terminal_type,
            usage=usage,
        )
    return result(
        PilotCaptureStatus.COMPLETED,
        events=event_count,
        terminal=terminal_type,
        usage=usage,
    )


class RefusalOnlyCodexPilotTransport:
    """Never call a model, regardless of claimed containment or CLI capabilities."""

    def __init__(self, preflight: PilotSecurityPreflight | None = None) -> None:
        self._preflight = preflight if preflight is not None else PilotSecurityPreflight()

    def execute(self, request: PilotTransportRequest) -> PilotTransportObservation:
        """Preserve T01 refusal and do not acquire a process or workspace."""
        if not _valid_limits(request.limits):
            return PilotTransportObservation(PilotCaptureStatus.BLOCKED, "PILOT_LIMITS_INVALID")
        security = self._preflight.inspect(request.security)
        code = (
            security.error_code
            if security.status is RunStatus.BLOCKED
            else "PILOT_EXECUTION_NOT_AUTHORIZED"
        )
        return PilotTransportObservation(PilotCaptureStatus.BLOCKED, code)
