"""Validated on-demand context requests and fail-closed attempt budgets."""

import json
from typing import cast

from sddorchestrator.mo_models.api import TokenUsage
from sddorchestrator.mo_orchestration.api import LoopError
from sddorchestrator.mo_storage.api import UsageEvidence, UsageSource


def requested_paths(payload: str, permitted: tuple[str, ...]) -> tuple[str, ...]:
    """Accept a compact untrusted NEEDS_CONTEXT request with no new write rights."""
    try:
        data: object = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise LoopError("CONTEXT_REQUEST_INVALID") from exc
    if not isinstance(data, dict):
        raise LoopError("CONTEXT_REQUEST_INVALID")
    document = cast(dict[str, object], data)
    if frozenset(document) != frozenset({"paths"}):
        raise LoopError("CONTEXT_REQUEST_INVALID")
    raw_paths = document["paths"]
    if not isinstance(raw_paths, list):
        raise LoopError("CONTEXT_REQUEST_INVALID")
    paths: list[str] = []
    for item in cast(list[object], raw_paths):
        if not isinstance(item, str) or not item or len(item) > 240:
            raise LoopError("CONTEXT_REQUEST_INVALID")
        paths.append(item)
    if not paths or len(paths) > 8 or len(paths) != len(set(paths)):
        raise LoopError("CONTEXT_REQUEST_INVALID")
    if not set(paths).issubset(set(permitted)):
        raise LoopError("CONTEXT_NOT_ALLOWLISTED")
    return tuple(sorted(paths))


def usage_evidence(
    run_id: str,
    attempt: int,
    provider: str,
    model: str,
    usages: tuple[TokenUsage, ...],
) -> UsageEvidence:
    """Normalize reported usage consistently without converting missing counts to zero."""

    def total(values: tuple[int | None, ...]) -> int | None:
        if not values or any(value is None for value in values):
            return None
        return sum(value for value in values if value is not None)

    reported = bool(usages) and all(usage.source == "reported" for usage in usages)
    inputs = total(tuple(usage.input_tokens for usage in usages)) if reported else None
    outputs = total(tuple(usage.output_tokens for usage in usages)) if reported else None
    cached = total(tuple(usage.cached_input_tokens for usage in usages)) if reported else None
    measured = inputs is not None or outputs is not None
    return UsageEvidence(
        run_id=run_id,
        attempt=attempt,
        source=UsageSource.MEASURED if measured else UsageSource.UNKNOWN,
        input_tokens=inputs,
        output_tokens=outputs,
        cached_input_tokens=cached if measured else None,
        provider=provider or None,
        model=model or None,
    )
