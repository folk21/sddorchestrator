"""Strict key-value batch CLI parsing and bounded operator output."""

import json
import re
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from sddorchestrator.mo_cli.api import (
    BatchCliOptions,
    BatchCliReport,
    BatchCliServiceProtocol,
)
from sddorchestrator.mo_logging.api import EventSinkProtocol, LogEvent

_REQUIRED = frozenset({"iterations", "retryOnFail", "executor", "workModel", "retryModel"})
_LIMITS = {
    "iterations": (1, 32),
    "retryOnFail": (0, 8),
    "maxContextRounds": (0, 2),
    "maxArchiveBytes": (1, 2097152),
    "maxSessionModelCalls": (1, 1024),
    "maxSessionSeconds": (1, 86400),
}
_KEYS = _REQUIRED | frozenset(_LIMITS) | {"action", "mode", "sessionId"}
_SESSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")


def parse_batch_options(argv: Sequence[str]) -> BatchCliOptions:
    values: dict[str, str] = {}
    for arg in argv:
        key, separator, value = arg.partition("=")
        if not separator or key not in _KEYS or key in values or not value or len(value) > 128:
            raise ValueError("BATCH_CLI_ARGUMENT_INVALID")
        values[key] = value
    if values.get("action") != "impl-tasks":
        raise ValueError("BATCH_CLI_ACTION_INVALID")
    mode = values.get("mode", "run")
    session = values.get("sessionId")
    if session is not None and _SESSION.fullmatch(session) is None:
        raise ValueError("BATCH_CLI_SESSION_INVALID")
    if mode == "status":
        if set(values) != {"action", "mode", "sessionId"}:
            raise ValueError("BATCH_CLI_STATUS_ARGUMENT_INVALID")
        return BatchCliOptions(mode=mode, session_id=session)
    if mode not in {"run", "preview"} or not _REQUIRED <= values.keys():
        raise ValueError("BATCH_CLI_ARGUMENT_INVALID")
    if values["executor"] != "codex":
        raise ValueError("BATCH_CLI_EXECUTOR_UNSUPPORTED")
    if any(values[key] not in {"luna", "sol"} for key in ("workModel", "retryModel")):
        raise ValueError("BATCH_CLI_PROFILE_UNSUPPORTED")

    def number(key: str, default: int) -> int:
        raw = values.get(key, str(default))
        if re.fullmatch(r"[0-9]{1,7}", raw) is None:
            raise ValueError("BATCH_CLI_BUDGET_INVALID")
        value = int(raw)
        low, high = _LIMITS[key]
        if not low <= value <= high:
            raise ValueError("BATCH_CLI_BUDGET_INVALID")
        return value

    return BatchCliOptions(
        mode=mode,
        session_id=session,
        iterations=number("iterations", 4),
        retry_on_fail=number("retryOnFail", 2),
        executor=values["executor"],
        work_model=values["workModel"],
        retry_model=values["retryModel"],
        max_context_rounds=number("maxContextRounds", 2),
        max_archive_bytes=number("maxArchiveBytes", 1048576),
        max_session_model_calls=number("maxSessionModelCalls", 128),
        max_session_seconds=number("maxSessionSeconds", 3600),
    )


def run_batch_cli(
    argv: Sequence[str], service: BatchCliServiceProtocol | None, events: EventSinkProtocol
) -> int:
    options: BatchCliOptions | None = None
    try:
        options = parse_batch_options(argv)
    except ValueError as exc:
        report = BatchCliReport("BLOCKED", str(exc))
    else:
        if service is None:
            report = BatchCliReport("BLOCKED", "BATCH_SERVICE_UNAVAILABLE")
        else:
            report = service.execute(Path.cwd(), options)
    payload = asdict(report)
    if options is not None and options.mode == "preview":
        payload["requested_limits"] = asdict(options)
    print(json.dumps(payload, sort_keys=True))
    events.emit(LogEvent(event="batch_cli", outcome=report.status.lower(), scope="local"))
    return 0 if report.status == "LIMIT_REACHED" and report.report_error is None else 2
