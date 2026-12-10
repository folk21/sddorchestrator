"""Trusted batch selection metadata meets independently validated candidate output."""

from __future__ import annotations

from sddorchestrator.mo_changes.api import CandidateNormalizerProtocol
from sddorchestrator.mo_handoff.api import (
    BatchHandoffRequest,
    HandoffError,
    HandoffErrorCode,
    HandoffProducerProtocol,
    HandoffResult,
    review_candidate,
)
from sddorchestrator.mo_handoff.wire import FEATURE_BRANCH_PREFIX


class BatchCandidateHandoff:
    """Construct only controller-owned apatch metadata from a selected SDD task."""

    def __init__(
        self, normalizer: CandidateNormalizerProtocol, producer: HandoffProducerProtocol
    ) -> None:
        self._normalizer = normalizer
        self._producer = producer

    def produce(self, request: BatchHandoffRequest) -> HandoffResult:
        task = request.task
        context = request.context
        if (
            task.task_id != context.task_id
            or task.source_commit != context.base_commit
            or task.source_branch != context.branch
            or task.area != context.area
            or task.task_type != context.task_type
            or task.run_type != context.run_type
        ):
            raise HandoffError(HandoffErrorCode.BATCH_TASK_CONTEXT_MISMATCH.value)
        if task.subspec_path.is_symlink() or task.plan_path.is_symlink():
            raise HandoffError(HandoffErrorCode.BATCH_TASK_SOURCE_UNSAFE.value)
        if not task.feature_branch.startswith(FEATURE_BRANCH_PREFIX):
            raise HandoffError(HandoffErrorCode.BATCH_BRANCH_INVALID.value)
        return review_candidate(
            self._producer,
            context,
            lambda: self._normalizer.normalize(context, request.candidate),
            request.destination,
            task.commit_message,
            feature_branch=task.feature_branch,
            recheck=request.recheck,
        )
