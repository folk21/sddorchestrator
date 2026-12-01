"""Read-only, fail-closed batch metadata and next-task eligibility selection."""

from __future__ import annotations

from pathlib import Path
from typing import cast

from sddorchestrator.mo_sdd.api import (
    BatchAuthorizationSourceProtocol,
    BatchProgressSourceProtocol,
    BatchSelectedTask,
    GitRevisionReaderProtocol,
    TaskSelectionError,
)
from sddorchestrator.mo_sdd.selection import (
    LocalGitRevisionReader,
    SourceReader,
    check_task_grant,
    commit_message,
    parse_task_table,
    pinned_reader,
    read_plan,
    read_selected_workstream,
    workstream_branch,
)

_LOCAL_OPS = frozenset({"APL", "BRN", "FMT", "CHK", "CMT", "STS"})


class BatchTaskSelector:
    """Choose the earliest authorized task, never advance normative checkpoints."""

    def __init__(
        self,
        authorization: BatchAuthorizationSourceProtocol,
        progress: BatchProgressSourceProtocol,
        git: GitRevisionReaderProtocol | None = None,
        *,
        source_reader: SourceReader | None = None,
    ) -> None:
        self._authorization = authorization
        self._source_reader = source_reader
        self._progress = progress
        self._git = git if git is not None else LocalGitRevisionReader()

    def select_next(self, repository: Path) -> BatchSelectedTask:
        if repository.is_symlink():
            raise TaskSelectionError("UNSAFE_PATH")
        root = repository.expanduser().resolve()
        if not root.is_dir():
            raise TaskSelectionError("SOURCE_UNAVAILABLE")
        before = self._git.inspect(root)
        if not before.clean:
            raise TaskSelectionError("GIT_DIRTY")
        read = self._source_reader or pinned_reader(root, before.head)
        state, workstream, spec_path, body = read_selected_workstream(root, read)
        workstream_id = cast(str, workstream["id"])
        branch = workstream_branch(body)
        tasks = parse_task_table(body)
        ids = list(tasks)
        decision = self._authorization.assess(root, before, workstream_id)
        if (
            decision is None
            or decision.repository != root
            or decision.workstream_id != workstream_id
            or decision.source_commit != before.head
            or decision.source_branch != before.branch
            or decision.feature_branch != branch
            or decision.policy_version != "batch-v1"
            or not decision.requirements_approved
            or not decision.implementation_authorized
            or not decision.per_task_checks_authorized
            or decision.max_iterations < 1
            or decision.max_iterations > 32
            or decision.max_retries < 0
            or decision.max_retries > 8
            or not decision.allowed_operations <= _LOCAL_OPS
        ):
            raise TaskSelectionError("BATCH_UNAUTHORIZED")
        progress = self._progress.inspect(root, workstream_id)
        completed = progress.completed_task_ids
        if not completed <= set(ids) or (
            progress.interrupted_task_id is not None and progress.interrupted_task_id not in ids
        ):
            raise TaskSelectionError("BATCH_PROGRESS_INVALID")
        pending = [value for value in ids if value not in completed]
        if not pending:
            raise TaskSelectionError("BATCH_FINISHED")
        selected = pending[0]
        if any(value in completed for value in ids[ids.index(selected) + 1 :]):
            raise TaskSelectionError("BATCH_PROGRESS_INVALID")
        if progress.interrupted_task_id is not None and progress.interrupted_task_id != selected:
            raise TaskSelectionError("BATCH_INTERRUPTED")
        if selected not in decision.permitted_task_ids:
            raise TaskSelectionError("TASK_UNAUTHORIZED")
        selected_state = state.get("selectedTaskId")
        if selected_state is not None and selected_state != selected:
            raise TaskSelectionError("BATCH_CHECKPOINT_MISMATCH")
        task = tasks[selected]
        check_task_grant(body, tasks, task)
        if not set(task.dependencies) <= completed:
            raise TaskSelectionError("DEPENDENCY_INCOMPLETE")
        message = commit_message(task.section)
        plan_path, plan_text = read_plan(root, spec_path, task, read)
        after = self._git.inspect(root)
        if after != before or not after.clean:
            raise TaskSelectionError("GIT_DRIFT")
        return BatchSelectedTask(
            task_id=selected,
            workstream_id=workstream_id,
            source_commit=before.head,
            source_branch=before.branch,
            feature_branch=branch,
            commit_message=message,
            subspec_path=spec_path,
            plan_path=plan_path,
            task_type=task.classification[0],
            area=task.classification[1],
            run_type=task.classification[2],
            dependencies=task.dependencies,
            task_section=task.section,
            plan_text=plan_text,
            checkpoint_writes_authorized=decision.checkpoint_writes_authorized,
        )
