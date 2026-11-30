"""Validate document structure and task-plan links without freezing a checkpoint."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

from sddorchestrator.mo_sdd.selection import (
    PLAN_NAME,
    commit_message,
    parse_sdd_markdown,
    parse_task_table,
    read_plan,
    spec_identity,
    validate_task_grants,
    workstream_branch,
)

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "docs/specs"
IGNORED = {".apatch", ".git", ".venv", "build", "dist", ".sddorchestrator-runtime", ".sddo"}


def document(path: Path) -> tuple[dict[str, str], str]:
    """Validate the header and H1 using the runtime document parser."""
    return parse_sdd_markdown(
        path.read_text(encoding="utf-8"),
        "task_plan" if PLAN_NAME.fullmatch(path.name) else None,
    )


def feature_ids(root: Path) -> set[str]:
    """Read stable IDs from the feature catalog."""
    entries = re.findall(
        r"(?m)^\| `([A-Z][A-Z0-9]*(?:\.[A-Z][A-Z0-9_]*)+)` \|",
        (root / "docs/FEATURES.md").read_text(encoding="utf-8"),
    )
    if not entries or len(entries) != len(set(entries)):
        raise ValueError("Feature catalog must contain unique IDs")
    return set(entries)


def validate_subspec(path: Path, known_features: set[str]) -> dict[str, str]:
    """Check runtime metadata and repository-wide document coverage."""
    metadata, body = document(path)
    if metadata["type"] != "Specification":
        raise ValueError(f"{path}: expected a specification")
    spec_identity(body)
    for field in ("Status", "Requirements approval", "Implementation authorization", "Acceptance"):
        if len(re.findall(rf"(?m)^- \*\*{field}:\*\* .+", body)) != 1:
            raise ValueError(f"{path}: missing or duplicate {field}")
    tasks = parse_task_table(body)
    validate_task_grants(body, tasks)
    plan_names = {task.plan_name for task in tasks.values()}
    if (
        plan_names != {plan.name for plan in path.parent.glob("task_impl_plan_*.md")}
        or any(path.parent.glob("task_[0-9][0-9]_*.md"))
        or (path.parent / "impl_plan.md").exists()
        or any(
            folder.is_symlink() or (folder.is_dir() and any(folder.iterdir()))
            for folder in (path.parent / "tasks", path.parent / "implementation_plans")
        )
    ):
        raise ValueError(f"{path}: expected exactly one adjacent advisory plan per task")
    has_messages = "**Feature branch:**" in body or any(
        "**Commit message:**" in task.section for task in tasks.values()
    )
    if has_messages:
        workstream_branch(body)
    shared_oracles = set(re.findall(r"(?m)^- \*\*([A-Z][A-Z0-9-]*-A[0-9]{2})\b", body))
    for task in tasks.values():
        if not set(task.features) <= known_features:
            raise ValueError(f"{path}: invalid feature references: {task.task_id}")
        if shared_oracles and "#### Acceptance oracles" not in task.section:
            oracles = set(re.findall(r"`([A-Z][A-Z0-9-]*-A[0-9]{2})`", task.section))
            if not oracles or not oracles <= shared_oracles:
                raise ValueError(f"{path}: invalid acceptance oracle references: {task.task_id}")
        read_plan(path.parent, path, task)
        if has_messages:
            commit_message(task.section)
    return {task.task_id: task.status for task in tasks.values()}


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
