"""Validate document structure and task-plan links without freezing a checkpoint."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "docs/specs"
HEADER_KEYS = {"type", "title", "description"}
PLAN_KEYS = HEADER_KEYS | {"area", "runType"}
PLAN_NAME = re.compile(r"task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md")
TASK_ID = r"[A-Z][A-Za-z0-9.]*(?:-[A-Za-z][A-Za-z0-9.]*)*-(?:[A-Za-z]+)?[0-9]{2}"
TASK_SECTION = re.compile(rf"(?ms)^### ({TASK_ID})[ \t]*\n(.*?)(?=^### |^## |\Z)")
TASK_ROW = re.compile(
    rf"^\| \[({TASK_ID})\]\(#([^)]*)\)"
    r" \| `([^`]+)` \| `([^`]+)` \| `([^`]+)`"
    r" \| \[Plan\]\(([^)]+)\) \| ([^|]+) \| ([^|]+) \|$",
    re.MULTILINE,
)
ALLOWED = {
    ("GEN_CODE", "CODE", "DEVELOP"),
    ("UPD_DOCS", "DOCS", "DEVELOP"),
    ("GEN_TESTS", "E2E_TESTS", "ACCEPT"),
}
IGNORED = {".apatch", ".git", ".venv", "build", "dist", ".sddorchestrator-runtime", ".sddo"}


def document(path: Path) -> tuple[dict[str, Any], str]:
    """Validate the header and H1 according to the document role."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n") or "\n---\n" not in text:
        raise ValueError(f"{path}: missing or unterminated front matter")
    raw, body = text[4:].split("\n---\n", 1)
    header = yaml.safe_load(raw)
    is_plan = PLAN_NAME.fullmatch(path.name) is not None
    required = PLAN_KEYS if is_plan else HEADER_KEYS
    if (
        not isinstance(header, dict)
        or set(header) != required
        or not all(isinstance(header[key], str) and header[key].strip() for key in required)
    ):
        raise ValueError(f"{path}: front matter must contain exactly {sorted(required)}")
    if is_plan and (header["type"], header["area"], header["runType"]) not in ALLOWED:
        raise ValueError(f"{path}: unsupported task classification")
    heading = next((line[2:].strip() for line in body.splitlines() if line.startswith("# ")), None)
    if heading != header["title"]:
        raise ValueError(f"{path}: title differs from H1")
    return header, body


def feature_ids(root: Path) -> set[str]:
    """Read stable IDs from the feature catalog."""
    entries = re.findall(
        r"(?m)^\| `([A-Z][A-Z0-9]*(?:\.[A-Z][A-Z0-9_]*)+)` \|",
        (root / "docs/FEATURES.md").read_text(encoding="utf-8"),
    )
    if not entries or len(entries) != len(set(entries)):
        raise ValueError("Feature catalog must contain unique IDs")
    return set(entries)


def spec_identity(body: str) -> tuple[str, str]:
    """Read the declared workstream and stage, independent of their values."""
    stage = re.findall(r"\*\*Stage:\*\* `([^`]+)`", body)
    stream = re.findall(r"\*\*[Ww]orkstream:\*\* `([^`]+)`", body)
    if len(stage) != 1 or len(stream) != 1:
        raise ValueError("Expected exactly one stage and workstream identity")
    return stream[0], stage[0]


def validate_subspec(path: Path, known_features: set[str]) -> dict[str, str]:
    """Return task IDs and normative statuses after structural validation."""
    metadata, body = document(path)
    if metadata["type"] != "Specification":
        raise ValueError(f"{path}: expected a specification")
    spec_identity(body)
    for field in ("Status", "Requirements approval", "Implementation authorization", "Acceptance"):
        if len(re.findall(rf"(?m)^- \*\*{field}:\*\* .+", body)) != 1:
            raise ValueError(f"{path}: missing or duplicate {field}")
    sections = TASK_SECTION.findall(body)
    rows = TASK_ROW.findall(body)
    ids = [row[0] for row in rows]
    if not ids or len(ids) != len(set(ids)) or ids != [entry[0] for entry in sections]:
        raise ValueError(f"{path}: task table and unique sections differ")
    # A malformed task-like row must not silently disappear from the parser.
    if len(re.findall(r"(?m)^\| \[[^]]+\]\(#[^)]*\) \|", body)) != len(rows):
        raise ValueError(f"{path}: malformed task row")
    plan_names = [row[5] for row in rows]
    if (
        len(plan_names) != len(set(plan_names))
        or set(plan_names) != {plan.name for plan in path.parent.glob("task_impl_plan_*.md")}
        or any(path.parent.glob("task_[0-9][0-9]_*.md"))
        or (path.parent / "impl_plan.md").exists()
        or any(
            folder.is_symlink() or (folder.is_dir() and any(folder.iterdir()))
            for folder in (path.parent / "tasks", path.parent / "implementation_plans")
        )
    ):
        raise ValueError(f"{path}: expected exactly one adjacent advisory plan per task")
    statuses: dict[str, str] = {}
    branches = re.findall(r"(?m)^- \*\*Feature branch:\*\* `([^`]+)`", body)
    has_messages = "**Feature branch:**" in body or any(
        "**Commit message:**" in section for _, section in sections
    )
    if has_messages:
        if len(branches) != 1 or not re.fullmatch(
            r"feature/[A-Za-z0-9][A-Za-z0-9._/-]*", branches[0]
        ):
            raise ValueError(f"{path}: invalid handoff branch")
    shared_requirements = set(re.findall(r"(?m)^- \*\*([A-Z][A-Z0-9-]*-R[0-9]{2})\b", body))
    shared_oracles = set(re.findall(r"(?m)^- \*\*([A-Z][A-Z0-9-]*-A[0-9]{2})\b", body))
    for row, (_, section) in zip(rows, sections, strict=True):
        task_id, anchor, task_type, area, run_type, plan_name, dependencies, status = row
        if (
            anchor != task_id.lower()
            or (task_type, area, run_type) not in ALLOWED
            or PLAN_NAME.fullmatch(plan_name) is None
            or not dependencies.strip()
            or "**Dependencies:**" not in section
        ):
            raise ValueError(f"{path}: invalid task row: {task_id}")
        status_value = status.split()[0]
        if status_value not in {"APPROVED", "DRAFT"} or not re.search(
            rf"\*\*Status:\*\* {status_value}\b", section
        ):
            raise ValueError(f"{path}: inconsistent task status: {task_id}")
        statuses[task_id] = status_value
        if not all(
            f"**{field}:** `{value}`" in section
            for field, value in (("type", task_type), ("area", area), ("rtype", run_type))
        ):
            raise ValueError(f"{path}: task classification mismatch: {task_id}")
        if set(PLAN_NAME.findall(section)) != {plan_name} or f"({plan_name})" not in section:
            raise ValueError(f"{path}: invalid task-plan link: {task_id}")
        if shared_requirements:
            requirements = set(re.findall(r"`([A-Z][A-Z0-9-]*-R[0-9]{2})`", section))
            if not requirements or not requirements <= shared_requirements:
                raise ValueError(f"{path}: invalid requirement references: {task_id}")
        if shared_oracles and "#### Acceptance oracles" not in section:
            oracles = set(re.findall(r"`([A-Z][A-Z0-9-]*-A[0-9]{2})`", section))
            if not oracles or not oracles <= shared_oracles:
                raise ValueError(f"{path}: invalid acceptance oracle references: {task_id}")
        features = re.findall(r"\*\*Feature IDs:\*\* ((?:`[^`]+`(?:, )?)+)", section)
        values = re.findall(r"`([^`]+)`", features[0]) if len(features) == 1 else []
        if not values or len(values) != len(set(values)) or not set(values) <= known_features:
            raise ValueError(f"{path}: invalid feature references: {task_id}")
        plan = path.parent / plan_name
        if not plan.is_file() or plan.is_symlink():
            raise ValueError(f"{path}: missing or unsafe advisory plan: {task_id}")
        plan_meta, plan_body = document(plan)
        if (plan_meta["type"], plan_meta["area"], plan_meta["runType"]) != (
            task_type,
            area,
            run_type,
        ) or f"(subspec.md#{task_id.lower()})" not in plan_body:
            raise ValueError(f"{path}: advisory plan mismatch: {task_id}")
        if has_messages:
            messages = re.findall(
                r"(?ms)^\*\*Commit message:\*\*\n+```text\n(.*?)\n```[ \t]*$", section
            )
            if (
                len(messages) != 1
                or "\n\n" not in messages[0]
                or not messages[0].split("\n\n", 1)[1].strip()
            ):
                raise ValueError(f"{path}: missing subject-and-body commit message: {task_id}")
    # Approved tasks must agree with the explicit grant, not just a table label.
    approved = re.search(r"(?m)^- \*\*Requirements approval:\*\* APPROVED\b", body)
    grant = re.search(r"(?m)^- \*\*Implementation authorization:\*\* GRANTED\b([^\n]*)", body)
    granted_ids = re.findall(rf"`({TASK_ID})`", grant.group(1)) if grant else []
    granted = set(granted_ids)
    approved_tasks = {task_id for task_id, status in statuses.items() if status == "APPROVED"}
    if (
        len(granted_ids) != len(granted)
        or granted != approved_tasks
        or (approved_tasks and not approved)
    ):
        raise ValueError(f"{path}: task approval does not match the requirements and grant")
    return statuses


def main() -> int:
    try:
        for path in ROOT.rglob("*.md"):
            if not any(part in IGNORED for part in path.relative_to(ROOT).parts):
                document(path)
        known = feature_ids(ROOT)
        specs = sorted((*SPEC.glob("active/*/subspec.md"), *SPEC.glob("planned/*/subspec.md")))
        if not specs:
            raise ValueError("No normative workstreams")
        identities: set[str] = set()
        count = 0
        for path in specs:
            _, body = document(path)
            stream, _ = spec_identity(body)
            if stream in identities:
                raise ValueError(f"Duplicate workstream: {stream}")
            identities.add(stream)
            count += len(validate_subspec(path, known))
        umbrella_meta, _ = document(SPEC / "umbrella_spec_sddorchestrator.md")
        if umbrella_meta["type"] != "Specification":
            raise ValueError("Invalid umbrella specification document type")
        print(f"Markdown metadata: PASS; workstreams: {len(specs)}; tasks/plans: {count}")
        return 0
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as exc:
        print(f"Documentation validation FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
