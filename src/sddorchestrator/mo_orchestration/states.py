"""Shared proposal, context continuation and local operation invariants."""

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar, cast

from sddorchestrator.mo_apatch.api import ApatchStatus, StepOutcome, StepResult
from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_handoff.api import HandoffError
from sddorchestrator.mo_models.api import (
    ModelProtocolError,
    ModelReply,
    ModelResult,
    ReplyKind,
    RunStatus,
    TokenUsage,
)
from sddorchestrator.mo_orchestration.api import LoopError
from sddorchestrator.mo_sdd.api import BatchSelectedTask, SelectedTask
from sddorchestrator.mo_storage.api import (
    OperationIntent,
    OperationOutcome,
    OperationRecord,
    UsageEvidence,
    UsageSource,
)

_Result = TypeVar("_Result")


class ReviewGateError(HandoffError):
    """A trusted identity check refused before publication or dispatch."""


class ModelAttemptUnverified(LoopError):
    """Dispatch occurred or may have occurred; the result cannot enter review."""


def invoke_model(call: Callable[[], _Result], recheck: Callable[[], None]) -> _Result:
    """Own the dispatch transition, including identity after a protocol failure."""
    recheck()
    try:
        try:
            return call()
        except ModelProtocolError:
            raise
        except Exception as exc:
            raise ModelAttemptUnverified("MODEL_ATTEMPT_UNVERIFIED") from exc
    finally:
        try:
            recheck()
        except ReviewGateError as exc:
            raise ModelAttemptUnverified(exc.code) from exc
        except Exception as exc:
            raise ModelAttemptUnverified("MODEL_ATTEMPT_UNVERIFIED") from exc


def requested_paths(payload: str, permitted: tuple[str, ...]) -> tuple[str, ...]:
    """Accept a compact untrusted NEEDS_CONTEXT request with no new write rights."""

    def unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise LoopError("CONTEXT_REQUEST_INVALID")
            result[key] = value
        return result

    try:
        data: object = json.loads(payload, object_pairs_hook=unique_pairs)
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


def context_matches(
    repository: Path,
    task: SelectedTask | BatchSelectedTask,
    bundle: ContextBundle,
    change_paths: tuple[str, ...],
) -> bool:
    """Check the common task identity before a proposal or a model dispatch."""
    commit = task.base_commit if isinstance(task, SelectedTask) else task.source_commit
    branch = task.branch if isinstance(task, SelectedTask) else task.source_branch
    try:
        same_repository = bundle.repository.resolve(strict=True) == repository.resolve(strict=True)
    except (OSError, RuntimeError):
        return False
    return (
        same_repository
        and bundle.task_id == task.task_id
        and bundle.base_commit == commit
        and bundle.branch == branch
        and bundle.area == task.area
        and bundle.task_type == task.task_type
        and bundle.run_type == task.run_type
        and bundle.change_paths == tuple(sorted(set(change_paths)))
        and (not isinstance(task, SelectedTask) or bundle.feature_ids == task.feature_ids)
    )


def require_context_extension(
    previous: ContextBundle, current: ContextBundle, permitted: set[str]
) -> frozenset[str]:
    """A continuation may add requested files, never replace or remove earlier context."""
    old = {file.path: file for file in previous.files}
    new = {file.path: file for file in current.files}
    additions = frozenset(new.keys() - old.keys())
    if (
        len(old) != len(previous.files)
        or len(new) != len(current.files)
        or previous.feature_ids != current.feature_ids
        or any(new.get(path) != file for path, file in old.items())
        or not additions <= permitted
    ):
        raise LoopError("CONTEXT_IDENTITY_INVALID")
    if not additions:
        raise LoopError("CONTEXT_ALREADY_PROVIDED")
    return additions


def require_completed_reply(
    result: ModelResult, model: str, base_commit: str, max_output_bytes: int
) -> ModelReply:
    """Only a completed, source-bound and bounded reply can enter the next stage."""
    reply = result.reply
    if (
        result.status is not RunStatus.COMPLETED
        or result.error_code is not None
        or result.model != model
        or reply is None
        or type(reply.kind) is not ReplyKind
    ):
        raise LoopError("MODEL_REPLY_UNVERIFIED")
    if reply.base_commit != base_commit:
        raise LoopError("INVALID_REPLY_BASE")
    try:
        if len(reply.payload.encode("utf-8")) > max_output_bytes:
            raise LoopError("MODEL_OUTPUT_EXCEEDED")
    except UnicodeEncodeError as exc:
        raise LoopError("MODEL_REPLY_UNVERIFIED") from exc
    return reply


def matches_status(
    status: ApatchStatus | None,
    patch: str,
    branch: str,
    phase: str,
    current_branch: str | None = None,
) -> bool:
    """Require the same observed status identity across local workflows."""
    return bool(
        status is not None
        and status.patch == patch
        and status.planned_branch == branch
        and status.current_branch == (current_branch or branch)
        and status.actual_branch == branch
        and status.phase == phase
        and status.patch_applied is True
        and not status.conflicts
        and re.fullmatch(r"[a-f0-9]{64}", status.output_sha256)
    )


def confirmed_operation(
    intent: OperationIntent, result: StepResult, current_branch: str | None = None
) -> OperationRecord | None:
    """Normalize only consistent stage observations; callers still check Git and grants."""
    phase = {
        "APL": "patch_applied",
        "BRN": "patch_applied",
        "FMT": "patch_applied",
        "CHK": "verified",
        "CMT": "committed",
    }.get(intent.operation)
    status = result.status
    if (
        phase is None
        or result.operation != intent.operation
        or result.outcome is not StepOutcome.CONFIRMED
        or result.exit_code != 0
        or result.error_code is not None
        or status is None
        or not matches_status(
            status, intent.patch_name, intent.expected_branch, phase, current_branch
        )
    ):
        return None
    return OperationRecord(intent, OperationOutcome.CONFIRMED, 0, status.output_sha256)
