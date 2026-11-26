"""Fail-closed, read-only resolution of a selected normative task and advisory plan."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Protocol, cast

import jsonschema
import yaml

from sddorchestrator.mo_sdd.api import (
    GitRevisionReaderProtocol,
    GitSnapshot,
    SelectedTask,
    TaskAuthorizationSourceProtocol,
    TaskSelectionError,
)

STATE_LIMIT = 65536
SPEC_LIMIT = 262144
PLAN_LIMIT = 131072
_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
_TASK_ID = re.compile(r"MVP01-T[0-9]{2}\Z")
PLAN_NAME = re.compile(r"task_impl_plan_([0-9]{2})_[a-z0-9_]+\.md\Z")
_HEADING = re.compile(r"(?m)^### (MVP01-T[0-9]{2})[ \t]*$")
_TABLE_ROW = re.compile(
    r"^\| \[(MVP01-T[0-9]{2})\]\(#mvp01-t[0-9]{2}\)"
    r" \| `(GEN_CODE|UPD_DOCS|GEN_TESTS)`"
    r" \| `(CODE|DOCS|E2E_TESTS)`"
    r" \| `(DEVELOP|ACCEPT)`"
    r" \| \[Plan\]\((task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md)\)"
    r" \| ([^|]+) \| ([^|]+) \|$"
)
_FEATURE = re.compile(r"[A-Z][A-Z0-9]*(?:\.[A-Z][A-Z0-9_]*)+\Z")
_METADATA_KEYS = frozenset({"type", "title", "description"})
_PLAN_METADATA_KEYS = _METADATA_KEYS | {"area", "runType"}
_ALLOWED_CLASSIFICATIONS = frozenset(
    {
        ("GEN_CODE", "CODE", "DEVELOP"),
        ("UPD_DOCS", "DOCS", "DEVELOP"),
        ("GEN_TESTS", "E2E_TESTS", "ACCEPT"),
    }
)


def read_sdd_file(root: Path, name: str, limit: int) -> tuple[Path, str]:
    """Constrain reads to regular, non-symlink files inside a trusted checkout."""
    relative = Path(name)
    if (
        relative.is_absolute()
        or not relative.parts
        or any(part in {".", ".."} for part in relative.parts)
    ):
        raise TaskSelectionError("UNSAFE_PATH")
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise TaskSelectionError("UNSAFE_PATH")
    try:
        if not path.is_file() or not path.resolve(strict=True).is_relative_to(root):
            raise TaskSelectionError("UNSAFE_PATH")
        if path.stat().st_size > limit:
            raise TaskSelectionError("SOURCE_TOO_LARGE")
        return path, path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise TaskSelectionError("SOURCE_UNAVAILABLE") from exc


class _SchemaChecker(Protocol):
    def validate(self, instance: object) -> None: ...


def parse_sdd_markdown(text: str, kind: str) -> tuple[dict[str, str], str]:
    """Validate role-specific metadata without inferring task authorization."""
    if not text.startswith("---\n") or "\n---\n" not in text:
        raise TaskSelectionError("DOCUMENT_INVALID")
    header, body = text[4:].split("\n---\n", 1)
    try:
        raw_metadata: object = yaml.safe_load(header)
    except yaml.YAMLError as exc:
        raise TaskSelectionError("DOCUMENT_INVALID") from exc
    if not isinstance(raw_metadata, dict):
        raise TaskSelectionError("DOCUMENT_INVALID")
    fields = cast(dict[object, object], raw_metadata)
    keys = _PLAN_METADATA_KEYS if kind == "task_plan" else _METADATA_KEYS
    if frozenset(fields) != keys or not all(
        isinstance(key, str) and isinstance(value, str) and value.strip()
        for key, value in fields.items()
    ):
        raise TaskSelectionError("DOCUMENT_INVALID")
    metadata = {cast(str, key): cast(str, value) for key, value in fields.items()}
    if kind == "task_plan":
        if (
            metadata["type"],
            metadata["area"],
            metadata["runType"],
        ) not in _ALLOWED_CLASSIFICATIONS:
            raise TaskSelectionError("PLAN_INVALID")
    elif metadata["type"] != kind:
        raise TaskSelectionError("DOCUMENT_INVALID")
    first_heading = next(
        (line[2:].strip() for line in body.splitlines() if line.startswith("# ")), None
    )
    if first_heading != metadata["title"]:
        raise TaskSelectionError("DOCUMENT_INVALID")
    return metadata, body


def _task_section(body: str, task_id: str) -> str:
    """Extract only one section, stopping at the next task or top-level subsection."""
    matches = list(_HEADING.finditer(body))
    chosen = [index for index, match in enumerate(matches) if match.group(1) == task_id]
    if len(chosen) != 1:
        raise TaskSelectionError("TASK_AMBIGUOUS")
    index = chosen[0]
    start = matches[index].start()
    end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
    next_section = re.search(r"(?m)^## (?!#)", body[start:end])
    if next_section:
        end = start + next_section.start()
    return body[start:end]


def _row(body: str, task_id: str) -> tuple[str, str, str, str, str, str]:
    matches = [match for line in body.splitlines() if (match := _TABLE_ROW.fullmatch(line))]
    ids = [match.group(1) for match in matches]
    if len(ids) != len(set(ids)) or ids.count(task_id) != 1:
        raise TaskSelectionError("TASK_AMBIGUOUS")
    match = next(match for match in matches if match.group(1) == task_id)
    return (
        match.group(2),
        match.group(3),
        match.group(4),
        match.group(5),
        match.group(6).strip(),
        match.group(7).strip(),
    )


def _fields(
    section: str, row: tuple[str, str, str, str, str, str], task_id: str
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    task_type, area, run_type, plan_name, row_dependencies, row_status = row
    if (task_type, area, run_type) not in {
        ("GEN_CODE", "CODE", "DEVELOP"),
        ("UPD_DOCS", "DOCS", "DEVELOP"),
        ("GEN_TESTS", "E2E_TESTS", "ACCEPT"),
    }:
        raise TaskSelectionError("TASK_INVALID")
    for label, value in (("type", task_type), ("area", area), ("rtype", run_type)):
        if f"**{label}:** `{value}`" not in section:
            raise TaskSelectionError("TASK_INVALID")
    status_match = re.search(r"\*\*Status:\*\*\s+(APPROVED|DRAFT)[^\n]*", section)
    if status_match is None or not row_status.startswith(status_match.group(1)):
        raise TaskSelectionError("TASK_INVALID")
    if status_match.group(1) != "APPROVED":
        raise TaskSelectionError("TASK_UNAPPROVED")
    if section.count(f"({plan_name})") != 1:
        raise TaskSelectionError("PLAN_AMBIGUOUS")
    deps_match = re.search(r"\*\*Dependencies:\*\* (.*?)\. · \*\*Requirements:", section)
    if deps_match is None:
        raise TaskSelectionError("TASK_INVALID")
    dependencies = tuple(re.findall(r"`(MVP01-T[0-9]{2})`", deps_match.group(1)))
    table_dep_ids = tuple(f"MVP01-{value}" for value in re.findall(r"T[0-9]{2}", row_dependencies))
    if (
        len(set(dependencies)) != len(dependencies)
        or task_id in dependencies
        or dependencies != table_dep_ids
        or (row_dependencies == "None") != (not dependencies)
    ):
        raise TaskSelectionError("DEPENDENCY_INVALID")
    requirements_match = re.search(r"\*\*Requirements:\*\* (.*?)\. · \*\*Advisory plan:", section)
    if requirements_match is None:
        raise TaskSelectionError("TASK_INVALID")
    requirements = tuple(re.findall(r"`(MVP01-R[0-9]{2})`", requirements_match.group(1)))
    if not requirements or len(set(requirements)) != len(requirements):
        raise TaskSelectionError("TASK_INVALID")
    feature_lines = re.findall(r"(?m)^\*\*Feature IDs:\*\* (.+)$", section)
    if len(feature_lines) != 1:
        raise TaskSelectionError("TASK_INVALID")
    features = tuple(re.findall(r"`([^`]+)`", feature_lines[0]))
    if (
        not features
        or len(set(features)) != len(features)
        or any(not _FEATURE.fullmatch(feature) for feature in features)
    ):
        raise TaskSelectionError("TASK_INVALID")
    return dependencies, requirements, features


class LocalGitRevisionReader:
    """Inspect the current checkout using bounded, read-only Git commands."""

    def inspect(self, repository: Path) -> GitSnapshot:
        def read(*args: str) -> str:
            try:
                result = subprocess.run(
                    ["git", *args],
                    cwd=repository,
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                    env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"},
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise TaskSelectionError("GIT_UNAVAILABLE") from exc
            if result.returncode != 0:
                raise TaskSelectionError("GIT_UNAVAILABLE")
            return result.stdout.strip()

        checkout = Path(read("rev-parse", "--show-toplevel")).resolve()
        if checkout != repository.expanduser().resolve():
            raise TaskSelectionError("GIT_SCOPE_MISMATCH")
        head = read("rev-parse", "--verify", "HEAD")
        branch = read("symbolic-ref", "--quiet", "--short", "HEAD")
        clean = not read("status", "--porcelain=v1", "--untracked-files=all")
        if _SHA.fullmatch(head) is None or not branch or branch == "HEAD":
            raise TaskSelectionError("GIT_IDENTITY_INVALID")
        return GitSnapshot(head=head, branch=branch, clean=clean)


class TaskSelector:
    """Resolve one task without selecting, approving or executing any task itself."""

    def __init__(
        self,
        authorization: TaskAuthorizationSourceProtocol,
        git: GitRevisionReaderProtocol | None = None,
    ) -> None:
        self._authorization = authorization
        self._git = git if git is not None else LocalGitRevisionReader()

    def select(self, repository: Path) -> SelectedTask:
        if repository.is_symlink():
            raise TaskSelectionError("UNSAFE_PATH")
        root = repository.expanduser().resolve()
        if not root.is_dir():
            raise TaskSelectionError("SOURCE_UNAVAILABLE")
        before = self._git.inspect(root)
        if not before.clean:
            raise TaskSelectionError("GIT_DIRTY")
        _, state_raw = read_sdd_file(root, "docs/specs/STATE.json", STATE_LIMIT)
        _, schema_raw = read_sdd_file(root, "docs/specs/state.schema.json", STATE_LIMIT)
        try:
            state: object = json.loads(state_raw)
            raw_schema: object = json.loads(schema_raw)
            if not isinstance(raw_schema, dict):
                raise TaskSelectionError("STATE_INVALID")
            schema = cast(dict[str, object], raw_schema)
            jsonschema.Draft202012Validator.check_schema(schema)
            validator = cast(_SchemaChecker, jsonschema.Draft202012Validator(schema))
            validator.validate(state)
        except (
            json.JSONDecodeError,
            jsonschema.ValidationError,
            jsonschema.SchemaError,
            TypeError,
        ) as exc:
            raise TaskSelectionError("STATE_INVALID") from exc
        if not isinstance(state, dict):
            raise TaskSelectionError("STATE_INVALID")
        selected_state = cast(dict[str, object], state)
        selected_id = selected_state.get("selectedTaskId")
        if not isinstance(selected_id, str) or _TASK_ID.fullmatch(selected_id) is None:
            raise TaskSelectionError("TASK_NOT_SELECTED")
        raw_workstreams = selected_state.get("workstreams")
        if not isinstance(raw_workstreams, list):
            raise TaskSelectionError("STATE_INVALID")
        workstreams: list[dict[str, object]] = []
        for raw_item in cast(list[object], raw_workstreams):
            if not isinstance(raw_item, dict):
                raise TaskSelectionError("STATE_INVALID")
            item = cast(dict[str, object], raw_item)
            if item.get("id") == selected_state.get("selectedWorkstreamId"):
                workstreams.append(item)
        if len(workstreams) != 1:
            raise TaskSelectionError("WORKSTREAM_AMBIGUOUS")
        workstream = workstreams[0]
        if workstream.get("stageId") != "MVP-01":
            raise TaskSelectionError("WORKSTREAM_INVALID")
        spec_name = workstream.get("specPath")
        workstream_id = workstream.get("id")
        if not isinstance(spec_name, str) or not isinstance(workstream_id, str):
            raise TaskSelectionError("WORKSTREAM_INVALID")
        spec_path, subspec_text = read_sdd_file(root, spec_name, SPEC_LIMIT)
        _, spec_body = parse_sdd_markdown(subspec_text, "Specification")
        if "- **Requirements approval:** APPROVED" not in spec_body:
            raise TaskSelectionError("REQUIREMENTS_UNAPPROVED")
        row = _row(spec_body, selected_id)
        section = _task_section(spec_body, selected_id)
        dependencies, requirements, features = _fields(section, row, selected_id)
        plan_name = row[3]
        filename = PLAN_NAME.fullmatch(plan_name)
        if filename is None or filename.group(1) != selected_id[-2:]:
            raise TaskSelectionError("PLAN_INVALID")
        plan_path, plan_text = read_sdd_file(
            root, f"{spec_path.parent.relative_to(root)}/{plan_name}", PLAN_LIMIT
        )
        plan_metadata, _ = parse_sdd_markdown(plan_text, "task_plan")
        if (plan_metadata["type"], plan_metadata["area"], plan_metadata["runType"]) != row[:3]:
            raise TaskSelectionError("PLAN_INVALID")
        referenced = re.findall(r"\(subspec\.md#(mvp01-t[0-9]{2})\)", plan_text)
        if referenced != [selected_id.lower()]:
            raise TaskSelectionError("PLAN_INVALID")
        decision = self._authorization.assess(workstream_id, selected_id)
        if (
            decision is None
            or decision.workstream_id != workstream_id
            or decision.task_id != selected_id
            or not decision.requirements_approved
            or not decision.implementation_authorized
        ):
            raise TaskSelectionError("TASK_UNAUTHORIZED")
        if not set(dependencies).issubset(decision.verified_dependencies):
            raise TaskSelectionError("DEPENDENCY_INCOMPLETE")
        if workstream["phase"] != "READY_FOR_IMPLEMENTATION":
            raise TaskSelectionError("TASK_NOT_READY")
        after = self._git.inspect(root)
        if after != before or not after.clean:
            raise TaskSelectionError("GIT_DRIFT")
        return SelectedTask(
            task_id=selected_id,
            workstream_id=workstream_id,
            base_commit=before.head,
            branch=before.branch,
            subspec_path=spec_path,
            plan_path=plan_path,
            task_type=plan_metadata["type"],
            area=plan_metadata["area"],
            run_type=plan_metadata["runType"],
            dependencies=dependencies,
            requirements=requirements,
            feature_ids=features,
            task_section=section,
            plan_text=plan_text,
        )
