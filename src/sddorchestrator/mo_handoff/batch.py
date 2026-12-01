"""Trusted batch selection metadata meets independently validated candidate output."""

from __future__ import annotations

from sddorchestrator.mo_changes.api import CandidateNormalizerProtocol
from sddorchestrator.mo_handoff.api import (
    BatchHandoffRequest,
    HandoffError,
    HandoffProducerProtocol,
    HandoffRequest,
    HandoffResult,
    publish_review,
)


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
            raise HandoffError("BATCH_TASK_CONTEXT_MISMATCH")
        if task.subspec_path.is_symlink() or task.plan_path.is_symlink():
            raise HandoffError("BATCH_TASK_SOURCE_UNSAFE")
        if not task.feature_branch.startswith("feature/"):
            raise HandoffError("BATCH_BRANCH_INVALID")
        changes = self._normalizer.normalize(context, request.candidate)
        return publish_review(
            self._producer,
            HandoffRequest(
                context=context,
                changes=changes,
                destination=request.destination,
                commit_message=task.commit_message,
                feature_branch=task.feature_branch,
            ),
        )
