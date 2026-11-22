"""Validate Markdown front matter and normative task-plan classification."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "docs/specs"
ACTIVE = SPEC / "active/task-execution-loop"
HEADER_KEYS = {"type", "title", "description"}
PLAN_KEYS = HEADER_KEYS | {"area", "runType"}
PLAN_NAME = re.compile(r"task_impl_plan_([0-9]{2})_([a-z0-9_]+)\.md")
TASK_SECTION = re.compile(
    r"(?ms)^### (MVP01-T[0-9]{2})[ \t]*\n(.*?)(?=^### |^## |\Z)"
)
TASK_ROW = re.compile(
    r"(?m)^\| \[(MVP01-T[0-9]{2})\]\(#mvp01-t[0-9]{2}\)"
    r" \| `(GEN_CODE|UPD_DOCS|GEN_TESTS)`"
    r" \| `(CODE|DOCS|E2E_TESTS)`"
    r" \| `(DEVELOP|ACCEPT)`"
    r" \| \[Plan\]\((task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md)\)"
    r" \|"
)
ALLOWED = {
    ("GEN_CODE", "CODE", "DEVELOP"),
    ("UPD_DOCS", "DOCS", "DEVELOP"),
    ("GEN_TESTS", "E2E_TESTS", "ACCEPT"),
}
FEATURE_ID = re.compile(r"[A-Z][A-Z0-9_]*(?:\.[A-Z][A-Z0-9_]*)+")


def document(path: Path) -> tuple[dict[str, Any], str]:
    """Validate basic metadata and task-plan execution fields by file role."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path.relative_to(ROOT)}: missing front matter")
    parts = text.split("\n---\n", 1)
    if len(parts) != 2:
        raise ValueError(f"{path.relative_to(ROOT)}: unterminated front matter")
    header = yaml.safe_load(parts[0][4:])
    is_plan = PLAN_NAME.fullmatch(path.name) is not None and path.parent == ACTIVE
    required = PLAN_KEYS if is_plan else HEADER_KEYS
    if (
        not isinstance(header, dict)
        or set(header) != required
        or not all(isinstance(header[key], str) and header[key].strip() for key in required)
    ):
        raise ValueError(
            f"{path.relative_to(ROOT)}: front matter must contain exactly {sorted(required)}"
        )
    if is_plan and (header["type"], header["area"], header["runType"]) not in ALLOWED:
        raise ValueError(f"{path.relative_to(ROOT)}: unsupported task classification")
    heading = next(
        (line[2:].strip() for line in parts[1].splitlines() if line.startswith("# ")),
        None,
    )
    if heading != header["title"]:
        raise ValueError(f"{path.relative_to(ROOT)}: title differs from H1")
    return header, parts[1]


def validate_task_links(body: str) -> tuple[int, int]:
    """Cross-check plan classification against normative task and feature links."""
    sections = TASK_SECTION.findall(body)
    rows = TASK_ROW.findall(body)
    expected_ids = [f"MVP01-T{number:02d}" for number in range(1, 12)]
    if [task_id for task_id, _ in sections] != expected_ids:
        raise ValueError("MVP-01 must define eleven ordered, unique task sections")
    if [row[0] for row in rows] != expected_ids:
        raise ValueError("MVP-01 task table must match all normative sections")
    if any(ACTIVE.glob("task_[0-9][0-9]_*.md")) or (ACTIVE / "impl_plan.md").exists():
        raise ValueError("Duplicate normative tasks or aggregate implementation plan")

    plans = sorted(ACTIVE.glob("task_impl_plan_*.md"))
    if len(plans) != 11:
        raise ValueError("Exactly one advisory plan per normative task is required")
    known_features = set(
        re.findall(
            r"(?m)^\| `([A-Z][A-Z0-9]*(?:\.[A-Z][A-Z0-9_]*)+)` \|",
            (ROOT / "docs/FEATURES.md").read_text(encoding="utf-8"),
        )
    )
    mapping = yaml.safe_load((SPEC / "feature-cross-ref.yaml").read_text(encoding="utf-8"))
    tracked_features = {feature["feature_id"] for feature in mapping["features"]}
    for index, (row, section, plan) in enumerate(zip(rows, sections, plans, strict=True), 1):
        task_id, task_type, area, run_type, plan_name = row
        section_id, task_body = section
        match = PLAN_NAME.fullmatch(plan.name)
        if (
            match is None
            or task_id != section_id
            or task_id != f"MVP01-T{index:02d}"
            or plan_name != plan.name
            or (task_type, area, run_type) not in ALLOWED
        ):
            raise ValueError(f"Mismatched task table, section or plan: {plan.name}")
        if index < 10:
            expected_type = "GEN_CODE"
        elif index == 10:
            expected_type = "UPD_DOCS"
        else:
            expected_type = "GEN_TESTS"
        if task_type != expected_type:
            raise ValueError(f"Invalid task order or ownership: {task_id}")
        if not all(
            f"**{field}:** `{value}`" in task_body
            for field, value in (("type", task_type), ("area", area), ("rtype", run_type))
        ):
            raise ValueError(f"Task section classification disagrees with table: {task_id}")
        links = re.findall(r"task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md", task_body)
        if set(links) != {plan.name}:
            raise ValueError(f"Task section must link to its only plan: {task_id}")
        feature_lines = re.findall(r"(?m)^\*\*Feature IDs:\*\* (.+)$", task_body)
        if len(feature_lines) != 1:
            raise ValueError(f"Missing unique feature list in task section: {task_id}")
        identifiers = re.findall(r"`([^`]+)`", feature_lines[0])
        if (
            not identifiers
            or len(set(identifiers)) != len(identifiers)
            or any(FEATURE_ID.fullmatch(value) is None for value in identifiers)
            or not set(identifiers) <= known_features & tracked_features
        ):
            raise ValueError(f"Invalid task feature IDs: {task_id}")
        metadata, plan_body = document(plan)
        if (
            (metadata["type"], metadata["area"], metadata["runType"])
            != (task_type, area, run_type)
            or f"(subspec.md#{task_id.lower()})" not in plan_body
        ):
            raise ValueError(
                f"Advisory plan classification or link disagrees with task: {task_id}"
            )
    return len(sections), len(plans)


def main() -> int:
    try:
        for path in ROOT.rglob("*.md"):
            if any(
                part in {".apatch", ".git", ".venv", "build", "dist", ".sddorchestrator-runtime"}
                for part in path.relative_to(ROOT).parts
            ):
                continue
            document(path)
        subspec_meta, body = document(ACTIVE / "subspec.md")
        if (
            subspec_meta["type"] != "Specification"
            or "- **Status:** APPROVED" not in body
            or "- **Requirements approval:** APPROVED" not in body
        ):
            raise ValueError("Active sub-spec approval must be explicit in its normative body")
        task_count, plan_count = validate_task_links(body)
        umbrella_meta, _ = document(SPEC / "umbrella_spec_sddorchestrator.md")
        if umbrella_meta["type"] != "Specification":
            raise ValueError("Invalid umbrella specification document type")
        print(f"Markdown metadata: PASS; active tasks: {task_count}; advisory plans: {plan_count}")
        return 0
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as exc:
        print(f"Documentation validation FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
