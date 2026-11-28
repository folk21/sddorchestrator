"""Read-only, fail-closed batch metadata and next-task eligibility selection."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import cast

import jsonschema

from sddorchestrator.mo_sdd.api import (
    BatchAuthorizationSourceProtocol,
    BatchProgressSourceProtocol,
    BatchSelectedTask,
    GitRevisionReaderProtocol,
    TaskSelectionError,
)
from sddorchestrator.mo_sdd.selection import (
    PLAN_LIMIT,
    PLAN_NAME,
    SPEC_LIMIT,
    STATE_LIMIT,
    LocalGitRevisionReader,
    parse_sdd_markdown,
    read_sdd_file,
)

_BRANCH = re.compile(r"feature/[A-Za-z0-9][A-Za-z0-9._/-]*\Z")
_HEADER = re.compile(r"(?m)^### (MVP02-BT-T[0-9]{2})[ \t]*$")
_ROW = re.compile(
    r"^\| \[(MVP02-BT-T[0-9]{2})\]\(#mvp02-bt-t[0-9]{2}\)"
    r" \| `(GEN_CODE|UPD_DOCS|GEN_TESTS)` \| `(CODE|DOCS|E2E_TESTS)`"
    r" \| `(DEVELOP|ACCEPT)` \| \[Plan\]\((task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md)\)"
    r" \| ([^|]+) \| (APPROVED|DRAFT) \|$"
)
_LOCAL_OPS = frozenset({"APL", "BRN", "FMT", "CHK", "CMT", "STS"})
_CLASSIFICATIONS = {
    ("GEN_CODE", "CODE", "DEVELOP"),
    ("UPD_DOCS", "DOCS", "DEVELOP"),
    ("GEN_TESTS", "E2E_TESTS", "ACCEPT"),
}


def _workstream_branch(body: str) -> str:
    matches = re.findall(r"(?m)^- \*\*Feature branch:\*\* `([^`\n]+)`", body)
    if len(matches) != 1 or _BRANCH.fullmatch(matches[0]) is None:
        raise TaskSelectionError("BATCH_BRANCH_INVALID")
    branch = matches[0]
    if any(
        not part or part.startswith(".") or ".." in part or part.endswith((".", ".lock"))
        for part in branch.split("/")
    ):
        raise TaskSelectionError("BATCH_BRANCH_INVALID")
    return branch


def _commit_message(section: str) -> str:
    messages = re.findall(
        r"(?m)^\*\*Commit message:\*\*[ \t]*\n+```text\n(.*?)\n```[ \t]*$",
        section,
        flags=re.DOTALL,
    )
    if len(messages) != 1:
        raise TaskSelectionError("BATCH_COMMIT_INVALID")
    message = messages[0]
    lines = message.split("\n")
    if (
        len(lines) < 3
        or not (1 <= len(lines[0].strip()) <= 72)
        or lines[0] != lines[0].strip()
        or lines[1] != ""
        or not "\n".join(lines[2:]).strip()
        or message != message.strip()
        or any(ord(c) < 32 and c != "\n" for c in message)
    ):
        raise TaskSelectionError("BATCH_COMMIT_INVALID")
    return message


def _dependencies(raw: str, selected_id: str) -> tuple[str, ...]:
    if selected_id == "MVP02-BT-T01" and raw == "Approved governance transition":
        return ()
    normalized = raw.replace("–", "-").replace("—", "-")
    parts = normalized.split(", ")
    numbers: list[int] = []
    for part in parts:
        single = re.fullmatch(r"T([0-9]{2})", part)
        interval = re.fullmatch(r"T([0-9]{2})-T([0-9]{2})", part)
        if single:
            numbers.append(int(single.group(1)))
        elif interval:
            low, high = int(interval.group(1)), int(interval.group(2))
            if low >= high or high > 10:
                raise TaskSelectionError("BATCH_DEPENDENCY_INVALID")
            numbers.extend(range(low, high + 1))
        else:
            raise TaskSelectionError("BATCH_DEPENDENCY_GATE_UNVERIFIED")
    current = int(selected_id[-2:])
    if len(numbers) != len(set(numbers)) or any(n < 1 or n >= current for n in numbers):
        raise TaskSelectionError("BATCH_DEPENDENCY_INVALID")
    return tuple(f"MVP02-BT-T{number:02d}" for number in numbers)


class BatchTaskSelector:
    """Choose the earliest authorized task, never advance normative checkpoints."""

    def __init__(
        self,
        authorization: BatchAuthorizationSourceProtocol,
        progress: BatchProgressSourceProtocol,
        git: GitRevisionReaderProtocol | None = None,
    ) -> None:
        self._authorization = authorization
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
        _, raw_state = read_sdd_file(root, "docs/specs/STATE.json", STATE_LIMIT)
        _, raw_schema = read_sdd_file(root, "docs/specs/state.schema.json", STATE_LIMIT)
        try:
            state_obj: object = json.loads(raw_state)
            schema_obj: object = json.loads(raw_schema)
            if not isinstance(schema_obj, dict):
                raise TaskSelectionError("STATE_INVALID")
            schema = cast(dict[str, object], schema_obj)
            jsonschema.Draft202012Validator.check_schema(schema)
            jsonschema.validate(state_obj, schema)
        except (
            json.JSONDecodeError,
            jsonschema.SchemaError,
            jsonschema.ValidationError,
            TypeError,
        ) as exc:
            raise TaskSelectionError("STATE_INVALID") from exc
        if not isinstance(state_obj, dict):
            raise TaskSelectionError("STATE_INVALID")
        state = cast(dict[str, object], state_obj)
        workstream_id = state.get("selectedWorkstreamId")
        raw_workstreams = state.get("workstreams")
        if not isinstance(workstream_id, str) or not isinstance(raw_workstreams, list):
            raise TaskSelectionError("STATE_INVALID")
        candidates: list[dict[str, object]] = []
        for item in cast(list[object], raw_workstreams):
            if isinstance(item, dict):
                data = cast(dict[str, object], item)
                if data.get("id") == workstream_id:
                    candidates.append(data)
        if len(candidates) != 1:
            raise TaskSelectionError("WORKSTREAM_AMBIGUOUS")
        workstream = candidates[0]
        spec_name = workstream.get("specPath")
        if (
            workstream_id != "batch-task-implementation"
            or workstream.get("stageId") != "MVP-02"
            or workstream.get("phase") != "READY_FOR_IMPLEMENTATION"
            or not isinstance(spec_name, str)
            or spec_name != "docs/specs/active/batch-task-implementation/subspec.md"
        ):
            raise TaskSelectionError("BATCH_NOT_SELECTED")
        spec_path, text = read_sdd_file(root, spec_name, SPEC_LIMIT)
        _, body = parse_sdd_markdown(text, "Specification")
        if "- **Requirements approval:** APPROVED" not in body:
            raise TaskSelectionError("REQUIREMENTS_UNAPPROVED")
        branch = _workstream_branch(body)
        rows = [m for line in body.splitlines() if (m := _ROW.fullmatch(line))]
        headings = list(_HEADER.finditer(body))
        ids = [m.group(1) for m in rows]
        expected_ids = [f"MVP02-BT-T{n:02d}" for n in range(1, 11)]
        if ids != expected_ids or [m.group(1) for m in headings] != ids:
            raise TaskSelectionError("BATCH_TASK_TABLE_INVALID")
        decision = self._authorization.assess(root, before, workstream_id)
        if (
            decision is None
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
        i = ids.index(selected)
        row = rows[i]
        task_type, area, run_type, plan_name, raw_deps, status = row.groups()[1:]
        if (task_type, area, run_type) not in _CLASSIFICATIONS or status != "APPROVED":
            raise TaskSelectionError("TASK_UNAPPROVED")
        deps = _dependencies(raw_deps.strip(), selected)
        if not set(deps) <= completed:
            raise TaskSelectionError("DEPENDENCY_INCOMPLETE")
        start = headings[i].start()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(body)
        next_heading = re.search(r"(?m)^## (?!#)", body[start:end])
        if next_heading is not None:
            end = start + next_heading.start()
        section = body[start:end]
        if (
            "**Status:** APPROVED" not in section
            or f"**type:** `{task_type}`" not in section
            or f"**area:** `{area}`" not in section
            or f"**rtype:** `{run_type}`" not in section
            or section.count(f"({plan_name})") != 1
        ):
            raise TaskSelectionError("BATCH_TASK_INVALID")
        message = _commit_message(section)
        filename = PLAN_NAME.fullmatch(plan_name)
        if filename is None or filename.group(1) != selected[-2:]:
            raise TaskSelectionError("PLAN_INVALID")
        plan_path, plan_text = read_sdd_file(
            root, f"{spec_path.parent.relative_to(root)}/{plan_name}", PLAN_LIMIT
        )
        meta, _ = parse_sdd_markdown(plan_text, "task_plan")
        if (meta["type"], meta["area"], meta["runType"]) != (
            task_type,
            area,
            run_type,
        ) or re.findall(r"\(subspec\.md#(mvp02-bt-t[0-9]{2})\)", plan_text) != [selected.lower()]:
            raise TaskSelectionError("PLAN_INVALID")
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
            task_type=task_type,
            area=area,
            run_type=run_type,
            dependencies=deps,
            task_section=section,
            plan_text=plan_text,
            checkpoint_writes_authorized=decision.checkpoint_writes_authorized,
        )
