"""Fail-closed, read-only resolution of a selected normative task and advisory plan."""

from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast

import jsonschema

from sddorchestrator.mo_project.api import (
    PinnedSource,
    ProjectPathError,
    check_path_spelling,
    validate_read_path,
)
from sddorchestrator.mo_sdd.api import (
    TASK_ID,
    GitRevisionReaderProtocol,
    GitSnapshot,
    SelectedTask,
    TaskAuthorizationSourceProtocol,
    TaskSelectionError,
    strict_yaml,
)

STATE_LIMIT = 65536
SPEC_LIMIT = 262144
PLAN_LIMIT = 131072
_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
PLAN_NAME = re.compile(r"task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md\Z")
_HEADING = re.compile(rf"(?ms)^### ({TASK_ID})[ \t]*\n(.*?)(?=^### |^## |\Z)")
_TABLE_ROW = re.compile(
    rf"^\| \[({TASK_ID})\]\(#([^)]*)\)"
    r" \| `([^`]+)` \| `([^`]+)` \| `([^`]+)`"
    r" \| \[Plan\]\(([^)]+)\) \| ([^|]+) \| ([^|]+) \|$",
    re.MULTILINE,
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
    try:
        relative = Path(validate_read_path(name))
        check_path_spelling(root, name)
    except ProjectPathError as exc:
        raise TaskSelectionError(exc.code) from exc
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


SourceReader = Callable[[Path, str, int], tuple[Path, str]]


def pinned_reader(root: Path, commit: str) -> SourceReader:
    """Bind runtime metadata reads to the same committed tree as task context."""
    try:
        source = PinnedSource(root, commit)
    except ProjectPathError as exc:
        raise TaskSelectionError(exc.code) from exc

    def read(repository: Path, name: str, limit: int) -> tuple[Path, str]:
        if repository != root:
            raise TaskSelectionError("GIT_SCOPE_MISMATCH")
        try:
            text = source.read(name, limit)
        except ProjectPathError as exc:
            raise TaskSelectionError(exc.code) from exc
        return root / name, text

    return read


class _SchemaChecker(Protocol):
    def validate(self, instance: object) -> None: ...


def strict_json(text: str) -> object:
    """Reject duplicate object keys instead of accepting the last value."""

    def pairs(entries: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in entries:
            if key in result:
                raise TaskSelectionError("STATE_INVALID")
            result[key] = value
        return result

    value: object = json.loads(text, object_pairs_hook=pairs)
    return value


def strict_frontmatter(header: str) -> dict[str, str]:
    """Read a flat mapping of unique string keys and values."""
    raw = strict_yaml(header)
    if not isinstance(raw, dict):
        raise TaskSelectionError("DOCUMENT_INVALID")
    metadata: dict[str, str] = {}
    for key, value in cast(dict[object, object], raw).items():
        if not isinstance(key, str) or not isinstance(value, str) or not value.strip():
            raise TaskSelectionError("DOCUMENT_INVALID")
        metadata[key] = value
    return metadata


def parse_sdd_markdown(text: str, kind: str | None) -> tuple[dict[str, str], str]:
    """Validate role-specific metadata without inferring task authorization."""
    if not text.startswith("---\n") or "\n---\n" not in text:
        raise TaskSelectionError("DOCUMENT_INVALID")
    header, body = text[4:].split("\n---\n", 1)
    metadata = strict_frontmatter(header)
    keys = _PLAN_METADATA_KEYS if kind == "task_plan" else _METADATA_KEYS
    if frozenset(metadata) != keys:
        raise TaskSelectionError("DOCUMENT_INVALID")
    if kind == "task_plan":
        if (
            metadata["type"],
            metadata["area"],
            metadata["runType"],
        ) not in _ALLOWED_CLASSIFICATIONS:
            raise TaskSelectionError("PLAN_INVALID")
    elif kind is not None and metadata["type"] != kind:
        raise TaskSelectionError("DOCUMENT_INVALID")
    first_heading = next(
        (line[2:].strip() for line in body.splitlines() if line.startswith("# ")), None
    )
    if first_heading != metadata["title"]:
        raise TaskSelectionError("DOCUMENT_INVALID")
    return metadata, body


@dataclass(frozen=True)
class TaskMetadata:
    task_id: str
    classification: tuple[str, str, str]
    plan_name: str
    dependencies: tuple[str, ...]
    status: str
    section: str
    requirements: tuple[str, ...]
    features: tuple[str, ...]


def spec_identity(body: str) -> tuple[str, str]:
    stages = re.findall(r"\*\*Stage:\*\* `([^`]+)`", body)
    streams = re.findall(r"\*\*[Ww]orkstream:\*\* `([^`]+)`", body)
    if len(stages) != 1 or len(streams) != 1:
        raise TaskSelectionError("WORKSTREAM_INVALID")
    return streams[0], stages[0]


def _dependency_ids(raw: str) -> tuple[str, ...]:
    if raw.strip() == "None":
        return ()
    values = tuple(part.strip() for part in raw.split(","))
    values = tuple(
        value[1:-1] if value.startswith("`") and value.endswith("`") else value for value in values
    )
    if len(values) != len(set(values)) or any(not re.fullmatch(TASK_ID, value) for value in values):
        raise TaskSelectionError("DEPENDENCY_INVALID")
    return values


def _section_field(section: str, label: str) -> str | None:
    marker = f"**{label}:**"
    matches = re.findall(rf"{re.escape(marker)} (.*?)(?= *·? +\*\*|\n|$)", section)
    if not matches and marker not in section:
        return None
    if len(matches) != 1 or section.count(marker) != 1:
        raise TaskSelectionError("TASK_INVALID")
    return matches[0].strip().removesuffix(".").strip()


def _reference_ids(raw: str | None, pattern: str) -> tuple[str, ...]:
    if raw is None:
        return ()
    if not re.fullmatch(r"`[^`]+`(?:, `[^`]+`)*", raw):
        raise TaskSelectionError("TASK_INVALID")
    refs = tuple(re.findall(r"`([^`]+)`", raw))
    if len(refs) != len(set(refs)) or any(not re.fullmatch(pattern, ref) for ref in refs):
        raise TaskSelectionError("TASK_INVALID")
    return refs


def parse_task_table(body: str) -> dict[str, TaskMetadata]:
    """Interpret one normative table and its sections, including the dependency graph."""
    rows = list(_TABLE_ROW.finditer(body))
    headings = list(_HEADING.finditer(body))
    ids = [row.group(1) for row in rows]
    if (
        not ids
        or len(ids) != len(set(ids))
        or ids != [item.group(1) for item in headings]
        or len(re.findall(r"(?m)^\| \[[^]]+\]\(#[^)]*\) \|", body)) != len(rows)
    ):
        raise TaskSelectionError("TASK_AMBIGUOUS")
    tasks: dict[str, TaskMetadata] = {}
    plans: set[str] = set()
    known_requirements = set(re.findall(r"(?m)^- \*\*([A-Z][A-Z0-9-]*-R[0-9]{2})\b", body))
    for row, heading in zip(rows, headings, strict=True):
        task_id, anchor, kind, area, run_type, plan, raw_deps, raw_status = row.groups()
        section = heading.group(0)
        classification = (kind, area, run_type)
        status = raw_status.strip().split(maxsplit=1)[0] if raw_status.strip() else ""
        statuses = re.findall(r"\*\*Status:\*\* (APPROVED|DRAFT)\b", section)
        if (
            anchor != task_id.lower()
            or classification not in _ALLOWED_CLASSIFICATIONS
            or status not in {"APPROVED", "DRAFT"}
            or statuses != [status]
            or any(
                re.findall(rf"\*\*{label}:\*\* `([^`]+)`", section) != [value]
                for label, value in zip(("type", "area", "rtype"), classification, strict=True)
            )
        ):
            raise TaskSelectionError("TASK_INVALID")
        plan_fields = [
            field
            for label in ("Advisory plan", "Plan")
            if (field := _section_field(section, label)) is not None
        ]
        if (
            not PLAN_NAME.fullmatch(plan)
            or plan in plans
            or section.count(f"({plan})") != 1
            or len(plan_fields) != 1
            or not re.fullmatch(rf"\[[^]]+\]\({re.escape(plan)}\)", plan_fields[0])
        ):
            raise TaskSelectionError("PLAN_AMBIGUOUS")
        plans.add(plan)
        deps = _dependency_ids(raw_deps)
        declared = _section_field(section, "Dependencies")
        if declared is None or _dependency_ids(declared) != deps:
            raise TaskSelectionError("DEPENDENCY_INVALID")
        features = _reference_ids(_section_field(section, "Feature IDs"), _FEATURE.pattern)
        refs = _reference_ids(_section_field(section, "Requirements"), r"[A-Z][A-Z0-9-]*-R[0-9]{2}")
        if not features or (
            known_requirements and (not refs or not set(refs) <= known_requirements)
        ):
            raise TaskSelectionError("TASK_INVALID")
        tasks[task_id] = TaskMetadata(
            task_id, classification, plan, deps, status, section, refs, features
        )
    # A deterministic topological table is required by both selectors. This
    # rejects unknown dependencies, forward references and cycles in one pass.
    seen: set[str] = set()
    for task in tasks.values():
        if not set(task.dependencies) <= seen:
            raise TaskSelectionError("DEPENDENCY_INVALID")
        seen.add(task.task_id)
    return tasks


def read_plan(
    root: Path, spec_path: Path, task: TaskMetadata, read: SourceReader = read_sdd_file
) -> tuple[Path, str]:
    name = (spec_path.parent.relative_to(root) / task.plan_name).as_posix()
    path, text = read(root, name, PLAN_LIMIT)
    meta, body = parse_sdd_markdown(text, "task_plan")
    if (meta["type"], meta["area"], meta["runType"]) != task.classification or set(
        re.findall(r"\(subspec\.md#([^)]*)\)", body)
    ) != {task.task_id.lower()}:
        raise TaskSelectionError("PLAN_INVALID")
    return path, text


def validate_checkpoint_schema(state: dict[str, object], schema: dict[str, object]) -> None:
    """Use the supported self-contained checkpoint schema, never resolve references."""

    def reject_refs(value: object) -> None:
        if isinstance(value, dict):
            fields = cast(dict[str, object], value)
            if {"$ref", "$dynamicRef", "$recursiveRef"} & fields.keys():
                raise TaskSelectionError("STATE_SCHEMA_REFERENCE_DENIED")
            for item in fields.values():
                reject_refs(item)
        elif isinstance(value, list):
            for item in cast(list[object], value):
                reject_refs(item)

    try:
        reject_refs(schema)
        if schema.get("$schema") not in (None, "https://json-schema.org/draft/2020-12/schema"):
            raise TaskSelectionError("STATE_INVALID")
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = cast(_SchemaChecker, jsonschema.Draft202012Validator(schema))
        validator.validate(state)
    except (jsonschema.ValidationError, jsonschema.SchemaError, TypeError, RecursionError) as exc:
        raise TaskSelectionError("STATE_INVALID") from exc


def read_selected_workstream(
    root: Path, read: SourceReader = read_sdd_file
) -> tuple[dict[str, object], dict[str, object], Path, str]:
    _, state_raw = read(root, "docs/specs/STATE.json", STATE_LIMIT)
    _, schema_raw = read(root, "docs/specs/state.schema.json", STATE_LIMIT)
    try:
        state_obj = strict_json(state_raw)
        schema_obj = strict_json(schema_raw)
        if not isinstance(schema_obj, dict) or not isinstance(state_obj, dict):
            raise TaskSelectionError("STATE_INVALID")
        schema = cast(dict[str, object], schema_obj)
        validate_checkpoint_schema(cast(dict[str, object], state_obj), schema)
    except (
        json.JSONDecodeError,
        jsonschema.ValidationError,
        jsonschema.SchemaError,
        TypeError,
    ) as exc:
        raise TaskSelectionError("STATE_INVALID") from exc
    state = cast(dict[str, object], state_obj)
    if state.get("mode") != "SINGLE" or not isinstance(state.get("workstreams"), list):
        raise TaskSelectionError("STATE_INVALID")
    streams: list[dict[str, object]] = []
    for raw in cast(list[object], state["workstreams"]):
        if not isinstance(raw, dict):
            raise TaskSelectionError("STATE_INVALID")
        streams.append(cast(dict[str, object], raw))
    ids = [item.get("id") for item in streams]
    paths = [item.get("specPath") for item in streams]
    if (
        not all(isinstance(v, str) for v in (*ids, *paths))
        or len(set(cast(list[str], ids))) != len(ids)
        or len(set(cast(list[str], paths))) != len(paths)
    ):
        raise TaskSelectionError("WORKSTREAM_AMBIGUOUS")
    chosen = [item for item in streams if item.get("id") == state.get("selectedWorkstreamId")]
    if len(chosen) != 1:
        raise TaskSelectionError("WORKSTREAM_AMBIGUOUS")
    workstream = chosen[0]
    if workstream.get("phase") != "READY_FOR_IMPLEMENTATION":
        raise TaskSelectionError("TASK_NOT_READY")
    name = workstream.get("specPath")
    if not isinstance(name, str) or not re.fullmatch(
        r"docs/specs/active/[a-z][a-z0-9-]{2,63}/subspec\.md", name
    ):
        raise TaskSelectionError("WORKSTREAM_INVALID")
    path, text = read(root, name, SPEC_LIMIT)
    _, body = parse_sdd_markdown(text, "Specification")
    if spec_identity(body) != (workstream.get("id"), workstream.get("stageId")):
        raise TaskSelectionError("WORKSTREAM_INVALID")
    approvals = re.findall(r"(?m)^- \*\*Requirements approval:\*\* (.+)$", body)
    statuses = re.findall(r"(?m)^- \*\*Status:\*\* (.+)$", body)
    if len(approvals) != 1 or not re.match(r"APPROVED\b", approvals[0]):
        raise TaskSelectionError("REQUIREMENTS_UNAPPROVED")
    if len(statuses) != 1 or not re.match(r"APPROVED\b", statuses[0]) or "ON_HOLD" in statuses[0]:
        raise TaskSelectionError("TASK_NOT_READY")
    return state, workstream, path, body


def validate_task_grants(body: str, tasks: dict[str, TaskMetadata]) -> None:
    grants = re.findall(r"(?m)^- \*\*Implementation authorization:\*\* (.+)$", body)
    approvals = re.findall(r"(?m)^- \*\*Requirements approval:\*\* (.+)$", body)
    if len(grants) != 1 or len(approvals) != 1:
        raise TaskSelectionError("TASK_UNAUTHORIZED")
    ids = re.findall(rf"`({TASK_ID})`", grants[0]) if re.match(r"GRANTED\b", grants[0]) else []
    approved = {task.task_id for task in tasks.values() if task.status == "APPROVED"}
    if (
        len(ids) != len(set(ids))
        or set(ids) != approved
        or (approved and not re.match(r"APPROVED\b", approvals[0]))
    ):
        raise TaskSelectionError("TASK_UNAUTHORIZED")


def check_task_grant(body: str, tasks: dict[str, TaskMetadata], task: TaskMetadata) -> None:
    if task.status != "APPROVED":
        raise TaskSelectionError("TASK_UNAPPROVED")
    validate_task_grants(body, tasks)


_BRANCH = re.compile(r"feature/[A-Za-z0-9][A-Za-z0-9._/-]*\Z")


def workstream_branch(body: str) -> str:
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


def commit_message(section: str) -> str:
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


class LocalGitRevisionReader:
    """Inspect the current checkout using bounded, read-only Git commands."""

    def inspect(self, repository: Path) -> GitSnapshot:
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")

        def read(*args: str) -> str:
            try:
                result = subprocess.run(
                    ["git", *args],
                    cwd=repository,
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                    env=env,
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
        *,
        source_reader: SourceReader | None = None,
    ) -> None:
        self._authorization = authorization
        self._source_reader = source_reader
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
        read = self._source_reader or pinned_reader(root, before.head)
        state, workstream, spec_path, body = read_selected_workstream(root, read)
        selected_id = state.get("selectedTaskId")
        if not isinstance(selected_id, str) or not re.fullmatch(TASK_ID, selected_id):
            raise TaskSelectionError("TASK_NOT_SELECTED")
        workstream_id = cast(str, workstream["id"])
        tasks = parse_task_table(body)
        task = tasks.get(selected_id)
        if task is None:
            raise TaskSelectionError("TASK_AMBIGUOUS")
        check_task_grant(body, tasks, task)
        plan_path, plan_text = read_plan(root, spec_path, task, read)
        decision = self._authorization.assess(root, before, workstream_id, selected_id)
        if (
            decision is None
            or not decision.matches(root, before)
            or decision.workstream_id != workstream_id
            or decision.task_id != selected_id
            or not decision.requirements_approved
            or not decision.implementation_authorized
        ):
            raise TaskSelectionError("TASK_UNAUTHORIZED")
        if not set(task.dependencies).issubset(decision.verified_dependencies):
            raise TaskSelectionError("DEPENDENCY_INCOMPLETE")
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
            task_type=task.classification[0],
            area=task.classification[1],
            run_type=task.classification[2],
            dependencies=task.dependencies,
            requirements=task.requirements,
            feature_ids=task.features,
            task_section=task.section,
            plan_text=plan_text,
        )
