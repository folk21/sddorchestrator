"""Strict response and captured-transport decoding without executing a provider."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import Enum
from typing import cast

from sddorchestrator.mo_models.api import (
    ModelProtocolError,
    ModelReply,
    ModelResult,
    ReplyKind,
    RunStatus,
    TokenUsage,
)

_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
_REPLY_KEYS = frozenset({"kind", "payload", "base_commit"})


class TransportStatus(str, Enum):
    """Observed process termination, not a statement about model tool privileges."""

    EXITED = "EXITED"
    TIMED_OUT = "TIMED_OUT"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class TransportCapture:
    """Already-observed process output; raw stderr is deliberately excluded."""

    status: TransportStatus
    stdout: bytes
    exit_code: int | None
    provider: str
    model: str
    version: str | None = None
    usage: TokenUsage = TokenUsage()


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Reject duplicate keys instead of silently accepting the last value."""
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise ModelProtocolError("DUPLICATE_JSON_KEY")
        value[key] = item
    return value


def decode_model_reply(data: bytes, *, expected_base: str, max_bytes: int = 65536) -> ModelReply:
    """Decode exactly one JSON reply bound to the selected Git commit."""
    if not _SHA.fullmatch(expected_base):
        raise ModelProtocolError("INVALID_BASE")
    if max_bytes < 1 or not data or len(data) > max_bytes:
        raise ModelProtocolError("OUTPUT_SIZE_INVALID")
    try:
        parsed: object = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ModelProtocolError("INVALID_MODEL_JSON") from exc
    if not isinstance(parsed, dict):
        raise ModelProtocolError("INVALID_REPLY_SCHEMA")
    document = cast(dict[str, object], parsed)
    if frozenset(document) != _REPLY_KEYS:
        raise ModelProtocolError("INVALID_REPLY_SCHEMA")
    kind = document["kind"]
    payload = document["payload"]
    base_commit = document["base_commit"]
    if not isinstance(kind, str) or kind not in ReplyKind._value2member_map_:
        raise ModelProtocolError("INVALID_REPLY_KIND")
    if not isinstance(payload, str) or not payload.strip() or "\x00" in payload:
        raise ModelProtocolError("INVALID_REPLY_PAYLOAD")
    if ReplyKind(kind) != ReplyKind.PATCH and len(payload.encode("utf-8")) > 4096:
        raise ModelProtocolError("NON_PATCH_PAYLOAD_TOO_LARGE")
    if type(base_commit) is not str or base_commit != expected_base:
        raise ModelProtocolError("STALE_REPLY_BASE")
    return ModelReply(ReplyKind(kind), payload, base_commit)


def _non_negative_count(value: object) -> int | None:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        return None
    return value


def reported_usage(event: object) -> TokenUsage:
    """Parse explicit Codex turn usage when present; missing counts remain unknown."""
    if not isinstance(event, dict):
        return TokenUsage()
    record = cast(dict[str, object], event)
    if record.get("type") != "turn.completed":
        return TokenUsage()
    raw_usage = record.get("usage")
    if not isinstance(raw_usage, dict):
        return TokenUsage()
    usage = cast(dict[str, object], raw_usage)
    input_count = _non_negative_count(usage.get("input_tokens"))
    output_count = _non_negative_count(usage.get("output_tokens"))
    if input_count is None or output_count is None:
        return TokenUsage()
    raw_cached = usage.get("cached_input_tokens")
    cached_count = None if raw_cached is None else _non_negative_count(raw_cached)
    if raw_cached is not None and cached_count is None:
        return TokenUsage()
    return TokenUsage(
        input_tokens=input_count,
        output_tokens=output_count,
        cached_input_tokens=cached_count,
        source="reported",
    )


def _capture_result(
    capture: TransportCapture,
    status: RunStatus,
    *,
    reply: ModelReply | None = None,
    error_code: str | None = None,
) -> ModelResult:
    return ModelResult(
        status=status,
        provider=capture.provider,
        model=capture.model,
        reply=reply,
        usage=capture.usage,
        version=capture.version,
        error_code=error_code,
    )


def decode_capture(
    capture: TransportCapture, *, expected_base: str, max_output_bytes: int
) -> ModelResult:
    """Classify a captured provider result without claiming any tool isolation."""
    if capture.status == TransportStatus.TIMED_OUT:
        return _capture_result(capture, RunStatus.TIMED_OUT, error_code="MODEL_TIMEOUT")
    if capture.status == TransportStatus.CANCELLED:
        return _capture_result(capture, RunStatus.CANCELLED, error_code="MODEL_CANCELLED")
    if capture.status != TransportStatus.EXITED or capture.exit_code != 0:
        return _capture_result(capture, RunStatus.FAILED, error_code="MODEL_PROCESS_FAILED")
    try:
        reply = decode_model_reply(
            capture.stdout, expected_base=expected_base, max_bytes=max_output_bytes
        )
    except ModelProtocolError as exc:
        return _capture_result(capture, RunStatus.FAILED, error_code=exc.code)
    status = RunStatus.BLOCKED if reply.kind == ReplyKind.BLOCKED else RunStatus.COMPLETED
    return _capture_result(capture, status, reply=reply)
