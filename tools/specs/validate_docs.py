"""Validate Markdown front matter and active task-plan linkage without running tests."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "docs/specs"
ACTIVE = SPEC / "active/task-execution-loop"
PLAN_NAME = re.compile(r"task_impl_plan_([0-9]{2})_([a-z0-9_]+)\.md")
SECTION = re.compile(r"(?m)^### (MVP01-T[0-9]{2})\s*$")
ALLOWED = {
    ("GEN_CODE", "CODE", "DEVELOP"),
    ("UPD_DOCS", "DOCS", "DEVELOP"),
    ("GEN_TESTS", "E2E_TESTS", "ACCEPT"),
}


def document(path: Path) -> tuple[dict[str, Any], str]:
    """Read one YAML header; fail on malformed or duplicated metadata."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path.relative_to(ROOT)}: missing front matter")
    parts = text.split("\n---\n", 1)
    if len(parts) != 2:
        raise ValueError(f"{path.relative_to(ROOT)}: unterminated front matter")
    header = yaml.safe_load(parts[0][4:])
    if not isinstance(header, dict) or not all(
        isinstance(header.get(key), str) and header[key].strip()
        for key in ("type", "title", "description")
    ):
        raise ValueError(f"{path.relative_to(ROOT)}: invalid required metadata")
    heading = next((line[2:].strip() for line in parts[1].splitlines() if line.startswith("# ")), None)
    if heading != header["title"]:
        raise ValueError(f"{path.relative_to(ROOT)}: title differs from H1")
    return header, parts[1]


def main() -> int:
    try:
        for path in ROOT.rglob("*.md"):
            if any(part in {".git", ".venv", "build", "dist"} for part in path.relative_to(ROOT).parts):
                continue
            document(path)
        meta, body = document(ACTIVE / "subspec.md")
        if meta.get("document_role") != "subspec" or meta.get("spec_status") != "approved":
            raise ValueError("Active sub-spec metadata must identify the approved normative specification")
        sections = SECTION.findall(body)
        if len(sections) != 11 or len(set(sections)) != 11:
            raise ValueError("MVP-01 must define exactly eleven unique normative tasks")
        if any(ACTIVE.glob("task_[0-9][0-9]_*.md")) or (ACTIVE / "impl_plan.md").exists():
            raise ValueError("Duplicate normative task files or aggregate implementation plan detected")
        plans = sorted(ACTIVE.glob("task_impl_plan_*.md"))
        known_features = set(re.findall(
            r"(?m)^\| `([A-Z][A-Z0-9]*(?:\.[A-Z][A-Z0-9_]*)+)` \|",
            (ROOT / "docs/FEATURES.md").read_text(encoding="utf-8"),
        ))
        if len(plans) != 11:
            raise ValueError("Exactly one plan per normative task is required")
        for i, plan in enumerate(plans, 1):
            match = PLAN_NAME.fullmatch(plan.name)
            if match is None:
                raise ValueError(f"Invalid advisory plan name: {plan.name}")
            task_id = f"MVP01-T{match.group(1)}"
            plan_meta, plan_body = document(plan)
            if (
                task_id not in sections
                or plan_meta.get("task_id") != task_id
                or plan_meta.get("document_role") != "task_plan"
                or plan_meta.get("plan_status") != "advisory"
                or plan_meta.get("parent") != "subspec.md"
                or (plan_meta.get("task_type"), plan_meta.get("area"), plan_meta.get("rtype")) not in ALLOWED
                or not isinstance(plan_meta.get("feature_ids"), list)
                or not plan_meta["feature_ids"]
                or not set(plan_meta["feature_ids"]) <= known_features
                or f"| [{task_id}](#{task_id.lower()}) | `{plan_meta.get('task_type')}` | `{plan_meta.get('area')}` | `{plan_meta.get('rtype')}` | [Plan]({plan.name})" not in body
                or f"(subspec.md#{task_id.lower()})" not in plan_body
                or f"({plan.name})" not in body
            ):
                raise ValueError(f"Mismatched normative task and plan: {plan.name}")
            if i < 10 and plan_meta["task_type"] != "GEN_CODE":
                raise ValueError(f"Expected GEN_CODE stage: {task_id}")
            if i == 10 and plan_meta["task_type"] != "UPD_DOCS":
                raise ValueError("Penultimate task must be UPD_DOCS")
            if i == 11 and plan_meta["task_type"] != "GEN_TESTS":
                raise ValueError("Final task must be GEN_TESTS")
        for path in (SPEC / "umbrella_spec_sddorchestrator.md", ACTIVE / "subspec.md"):
            metadata, _ = document(path)
            if metadata.get("type") != "Specification":
                raise ValueError(f"Invalid specification type: {path.name}")
        print(f"Markdown metadata: PASS; active tasks: {len(sections)}; advisory plans: {len(plans)}")
        return 0
    except (ValueError, OSError, yaml.YAMLError) as exc:
        print(f"Documentation validation FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
