"""Bounded offline Codex JSONL inspection and a refusal-only pilot transport."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import cast

from sddorchestrator.mo_models.api import (
    ExecutionMode,
    ModelResult,
    PilotCapturedProcess,
    PilotCaptureStatus,
    PilotNativeFixtureVerifierProtocol,
    PilotNativeTransportResult,
    PilotProcessCaptureProtocol,
    PilotTransportLimits,
    PilotTransportObservation,
    PilotTransportRequest,
    PilotWorkspaceLease,
    PilotWorkspaceLifecycleProtocol,
    ReplyKind,
    RunStatus,
    TokenUsage,
)
from sddorchestrator.mo_models.codec import decode_model_reply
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


def _reject_nonfinite(value: str) -> object:
    raise _InvalidEvent("PILOT_EVENT_INVALID")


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


def valid_pilot_transport_limits(limits: PilotTransportLimits) -> bool:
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

    if not valid_pilot_transport_limits(limits):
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
                    line.decode("utf-8"),
                    object_pairs_hook=_unique_json_object,
                    parse_constant=_reject_nonfinite,
                )
            except _InvalidEvent:
                raise
            except (ValueError, RecursionError) as exc:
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


def inspect_synthetic_canary_capture(
    capture: PilotCapturedProcess, *, limits: PilotTransportLimits
) -> PilotTransportObservation:
    """Require one exact synthetic reply and no reported tool activity."""
    observation = inspect_pilot_capture(capture, limits=limits)
    if observation.status is not PilotCaptureStatus.COMPLETED:
        return observation
    active: dict[str, str] = {}
    finished: set[str] = set()
    final_seen = False
    try:
        if capture.stderr_size_bytes:
            raise _InvalidEvent("PILOT_SYNTHETIC_STDERR_UNVERIFIED")
        for line in capture.stdout.split(b"\n")[:-1]:
            event = cast(dict[str, object], json.loads(line, object_pairs_hook=_unique_json_object))
            event_type = event.get("type")
            if event_type not in ("item.started", "item.updated", "item.completed"):
                continue
            item = event.get("item")
            if not isinstance(item, dict):
                raise _InvalidEvent("PILOT_SYNTHETIC_ITEM_INVALID")
            fields = cast(dict[str, object], item)
            kind, item_id = fields.get("type"), fields.get("id")
            if kind not in ("reasoning", "agent_message"):
                raise _InvalidEvent("PILOT_SYNTHETIC_TOOL_EVENT")
            if final_seen or not isinstance(item_id, str) or not item_id or item_id in finished:
                raise _InvalidEvent("PILOT_SYNTHETIC_ITEM_INVALID")
            if event_type == "item.started":
                if item_id in active:
                    raise _InvalidEvent("PILOT_SYNTHETIC_ITEM_INVALID")
                active[item_id] = kind
            elif event_type == "item.updated":
                if active.get(item_id) != kind:
                    raise _InvalidEvent("PILOT_SYNTHETIC_ITEM_INVALID")
            else:
                if item_id in active and active.pop(item_id) != kind:
                    raise _InvalidEvent("PILOT_SYNTHETIC_ITEM_INVALID")
                finished.add(item_id)
                if kind == "agent_message":
                    text = fields.get("text")
                    if not isinstance(text, str):
                        raise _InvalidEvent("PILOT_SYNTHETIC_REPLY_INVALID")
                    reply: object = json.loads(
                        text,
                        object_pairs_hook=_unique_json_object,
                        parse_constant=_reject_nonfinite,
                    )
                    if not isinstance(reply, dict):
                        raise _InvalidEvent("PILOT_SYNTHETIC_REPLY_INVALID")
                    values = cast(dict[str, object], reply)
                    if set(values) != {"ok"} or values["ok"] is not True:
                        raise _InvalidEvent("PILOT_SYNTHETIC_REPLY_INVALID")
                    final_seen = True
        if not final_seen or active:
            raise _InvalidEvent("PILOT_SYNTHETIC_REPLY_INCOMPLETE")
    except _InvalidEvent as exc:
        return replace(observation, status=PilotCaptureStatus.FAILED, error_code=exc.code)
    except (ValueError, RecursionError):
        return replace(
            observation,
            status=PilotCaptureStatus.FAILED,
            error_code="PILOT_SYNTHETIC_REPLY_INVALID",
        )
    return observation


class RefusalOnlyCodexPilotTransport:
    """Never call a model, regardless of claimed containment or CLI capabilities."""

    def __init__(self, preflight: PilotSecurityPreflight | None = None) -> None:
        self._preflight = preflight if preflight is not None else PilotSecurityPreflight()

    def execute(self, request: PilotTransportRequest) -> PilotTransportObservation:
        """Preserve T01 refusal and do not acquire a process or workspace."""
        if not valid_pilot_transport_limits(request.limits):
            return PilotTransportObservation(PilotCaptureStatus.BLOCKED, "PILOT_LIMITS_INVALID")
        security = self._preflight.inspect(request.security)
        code = (
            security.error_code
            if security.status is RunStatus.BLOCKED
            else "PILOT_EXECUTION_NOT_AUTHORIZED"
        )
        return PilotTransportObservation(PilotCaptureStatus.BLOCKED, code)


def inspect_native_proposal(
    capture: PilotCapturedProcess, request: PilotTransportRequest
) -> PilotNativeTransportResult:
    """Decode a single completed agent message only after all capture gates pass."""
    observation = inspect_pilot_capture(capture, limits=request.limits)
    if observation.status is not PilotCaptureStatus.COMPLETED:
        return PilotNativeTransportResult(observation)
    selection = request.security.selection
    if selection.mode is not ExecutionMode.NATIVE_PROPOSAL_AGENT:
        return PilotNativeTransportResult(
            PilotTransportObservation(PilotCaptureStatus.BLOCKED, "PILOT_MODE_NOT_AUTHORIZED")
        )
    messages: list[str] = []
    try:
        for line in capture.stdout.split(b"\n")[:-1]:
            event = cast(dict[str, object], json.loads(line, object_pairs_hook=_unique_json_object))
            if event.get("type") != "item.completed":
                continue
            item = event.get("item")
            if not isinstance(item, dict):
                raise _InvalidEvent("PILOT_PROPOSAL_INVALID")
            fields = cast(dict[str, object], item)
            if fields.get("type") == "agent_message":
                message = fields.get("text")
                if not isinstance(message, str):
                    raise _InvalidEvent("PILOT_PROPOSAL_INVALID")
                messages.append(message)
        if len(messages) != 1:
            raise _InvalidEvent("PILOT_PROPOSAL_AMBIGUOUS")
        reply = decode_model_reply(
            messages[0].encode("utf-8"),
            expected_base=selection.task.base_commit,
            max_bytes=request.limits.max_output_bytes,
        )
    except (ValueError, RecursionError):
        return PilotNativeTransportResult(
            replace(
                observation, status=PilotCaptureStatus.FAILED, error_code="PILOT_PROPOSAL_INVALID"
            )
        )
    candidate = ModelResult(
        RunStatus.BLOCKED if reply.kind is ReplyKind.BLOCKED else RunStatus.COMPLETED,
        "codex-cli",
        selection.model_request.model,
        reply=reply,
        usage=observation.usage,
    )
    return PilotNativeTransportResult(observation, candidate)


class NativePilotFixtureTransport:
    """Exercise trusted injected lifecycle/capture adapters without a live runner.

    No production composition or live authorization path exists. A fixture
    verifier may permit only synthetic or harmless process tests; its decision
    is never a substitute for the production security inspector or registry.
    """

    def __init__(
        self,
        verifier: PilotNativeFixtureVerifierProtocol | None = None,
        workspace: PilotWorkspaceLifecycleProtocol | None = None,
        capture: PilotProcessCaptureProtocol | None = None,
    ) -> None:
        self._verifier = verifier
        self._workspace = workspace
        self._capture = capture

    @staticmethod
    def _outcome(status: PilotCaptureStatus, code: str) -> PilotNativeTransportResult:
        return PilotNativeTransportResult(PilotTransportObservation(status, code))

    def execute(self, request: PilotTransportRequest) -> PilotNativeTransportResult:
        if not valid_pilot_transport_limits(request.limits):
            return self._outcome(PilotCaptureStatus.BLOCKED, "PILOT_LIMITS_INVALID")
        if request.security.selection.mode is not ExecutionMode.NATIVE_PROPOSAL_AGENT:
            return self._outcome(PilotCaptureStatus.BLOCKED, "PILOT_MODE_NOT_AUTHORIZED")
        verifier, workspace, capture = self._verifier, self._workspace, self._capture
        if verifier is None or workspace is None or capture is None:
            return self._outcome(PilotCaptureStatus.BLOCKED, "PILOT_EXECUTION_NOT_AUTHORIZED")
        if request.security.native_evidence is None or request.security.attestation is not None:
            return self._outcome(PilotCaptureStatus.BLOCKED, "PILOT_NATIVE_PROTECTION_UNVERIFIED")
        try:
            if verifier.authorize_fixture(request) is not True:
                return self._outcome(PilotCaptureStatus.BLOCKED, "PILOT_FIXTURE_NOT_AUTHORIZED")
            lease = workspace.prepare(request)
        except Exception:
            return self._outcome(PilotCaptureStatus.UNKNOWN, "PILOT_WORKSPACE_UNCONFIRMED")
        if lease is None:
            return self._outcome(PilotCaptureStatus.BLOCKED, "PILOT_WORKSPACE_UNVERIFIED")
        result = self._outcome(PilotCaptureStatus.UNKNOWN, "PILOT_PROCESS_EVIDENCE_UNKNOWN")
        try:
            if not self._matches_lease(request, lease) or (
                verifier.verify_fixture_state(request, lease) is not True
            ):
                result = self._outcome(PilotCaptureStatus.BLOCKED, "PILOT_WORKSPACE_CHANGED")
            else:
                observed = capture.capture(request, lease)
                if verifier.verify_fixture_state(request, lease) is not True:
                    result = self._outcome(
                        PilotCaptureStatus.UNKNOWN, "PILOT_NATIVE_SOURCE_CHANGED"
                    )
                else:
                    result = inspect_native_proposal(observed, request)
        except Exception:
            result = self._outcome(PilotCaptureStatus.UNKNOWN, "PILOT_PROCESS_EVIDENCE_UNKNOWN")
        finally:
            try:
                cleaned = workspace.cleanup(lease) is True
            except Exception:
                cleaned = False
        if not cleaned:
            return self._outcome(PilotCaptureStatus.UNKNOWN, "PILOT_CLEANUP_UNCONFIRMED")
        return result

    @staticmethod
    def _matches_lease(request: PilotTransportRequest, lease: PilotWorkspaceLease) -> bool:
        evidence = request.security.native_evidence
        return (
            evidence is not None
            and request.security.attestation is None
            and lease.workspace_sha256 == request.security.workspace_sha256
            and lease.workspace_sha256 == evidence.workspace_sha256
            and lease.manifest_sha256
            == request.security.selection.model_request.context.manifest_sha256
            and lease.manifest_sha256 == evidence.context_manifest_sha256
            and evidence.base_commit == request.security.selection.task.base_commit
            and lease.containment_evidence_sha256 == evidence.evidence_sha256
        )
