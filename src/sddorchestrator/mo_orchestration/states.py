"""Validated on-demand context requests and fail-closed attempt budgets."""

import json
from typing import cast

from sddorchestrator.mo_orchestration.api import LoopError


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
