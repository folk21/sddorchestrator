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
PLANNED_EXECUTOR = SPEC / "planned/executor-foundation"
PLANNED_PILOT = SPEC / "planned/codex-live-pilot"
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
DRAFT_TASK_SECTION = re.compile(
    r"(?ms)^### (MVP02-EF-T[0-9]{2})[ \t]*\n(.*?)(?=^### |^## |\Z)"
)
DRAFT_TASK_ROW = re.compile(
    r"(?m)^\| \[(MVP02-EF-T[0-9]{2})\]\(#mvp02-ef-t[0-9]{2}\)"
    r" \| `(GEN_CODE|UPD_DOCS|GEN_TESTS)`"
    r" \| `(CODE|DOCS|E2E_TESTS)`"
    r" \| `(DEVELOP|ACCEPT)`"
    r" \| \[Plan\]\((task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md)\)"
    r" \|"
)
PILOT_TASK_SECTION = re.compile(
    r"(?ms)^### (MVP02-LP-T[0-9]{2})[ \t]*\n(.*?)(?=^### |^## |\Z)"
)
PILOT_TASK_ROW = re.compile(
    r"(?m)^\| \[(MVP02-LP-T[0-9]{2})\]\(#mvp02-lp-t[0-9]{2}\)"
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
    is_plan = (
        PLAN_NAME.fullmatch(path.name) is not None
        and path.parent.parent in {SPEC / "active", SPEC / "planned"}
    )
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



def validate_planned_executor() -> tuple[int, int]:
    """Validate draft task-to-plan links without treating the draft as active."""
    metadata, body = document(PLANNED_EXECUTOR / "subspec.md")
    if (
        metadata["type"] != "Specification"
        or "- **Status:** DRAFT" not in body
        or "- **Requirements approval:** NOT GRANTED" not in body
        or "- **Implementation authorization:** NOT GRANTED" not in body
        or "- **Acceptance:** PENDING" not in body
    ):
        raise ValueError("Executor foundation draft must remain unauthorized")
    rows = DRAFT_TASK_ROW.findall(body)
    sections = DRAFT_TASK_SECTION.findall(body)
    expected = [f"MVP02-EF-T{number:02d}" for number in range(1, 6)]
    if [row[0] for row in rows] != expected or [item[0] for item in sections] != expected:
        raise ValueError("Executor foundation draft task table and sections differ")
    if any(PLANNED_EXECUTOR.glob("task_[0-9][0-9]_*.md")) or (
        PLANNED_EXECUTOR / "impl_plan.md"
    ).exists():
        raise ValueError("Executor foundation must not duplicate normative task files")
    plans = sorted(PLANNED_EXECUTOR.glob("task_impl_plan_*.md"))
    if len(plans) != len(expected):
        raise ValueError("Executor foundation needs one advisory plan per draft task")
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
        expected_type = "GEN_CODE" if index <= 3 else "UPD_DOCS" if index == 4 else "GEN_TESTS"
        if (
            section_id != task_id
            or task_id != expected[index - 1]
            or plan_name != plan.name
            or task_type != expected_type
            or (task_type, area, run_type) not in ALLOWED
            or PLAN_NAME.fullmatch(plan.name) is None
        ):
            raise ValueError(f"Invalid executor foundation task row: {task_id}")
        if not all(
            f"**{field}:** `{value}`" in task_body
            for field, value in (("type", task_type), ("area", area), ("rtype", run_type))
        ) or "**Status:** DRAFT" not in task_body:
            raise ValueError(f"Draft task metadata mismatch: {task_id}")
        if set(re.findall(r"task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md", task_body)) != {
            plan.name
        }:
            raise ValueError(f"Draft task plan link mismatch: {task_id}")
        if not re.search(r"\*\*Dependencies:\*\* .+?\. · \*\*Requirements:\*\*", task_body):
            raise ValueError(f"Draft task lacks dependencies: {task_id}")
        requirements = set(re.findall(r"`(EF-R[0-9]{2})`", task_body))
        oracles = set(re.findall(r"`(EF-A[0-9]{2})`", task_body))
        if (
            not requirements
            or not oracles
            or not requirements <= {f"EF-R{i:02d}" for i in range(1, 9)}
            or not oracles <= {f"EF-A{i:02d}" for i in range(1, 6)}
        ):
            raise ValueError(f"Invalid draft requirement or oracle mapping: {task_id}")
        features = re.findall(r"(?m)^\*\*Feature IDs:\*\* (.+)$", task_body)
        if len(features) != 1:
            raise ValueError(f"Missing unique draft feature list: {task_id}")
        feature_ids = re.findall(r"`([^`]+)`", features[0])
        if (
            not feature_ids
            or len(set(feature_ids)) != len(feature_ids)
            or not set(feature_ids) <= known_features & tracked_features
        ):
            raise ValueError(f"Unknown draft feature mapping: {task_id}")
        plan_meta, plan_body = document(plan)
        if (
            (plan_meta["type"], plan_meta["area"], plan_meta["runType"])
            != (task_type, area, run_type)
            or f"(subspec.md#{task_id.lower()})" not in plan_body
        ):
            raise ValueError(f"Draft advisory plan disagrees with task: {task_id}")
    return len(sections), len(plans)



def validate_planned_pilot() -> tuple[int, int]:
    """Verify the five proposed pilot tasks without activating the draft."""
    metadata, body = document(PLANNED_PILOT / "subspec.md")
    if (
        metadata["type"] != "Specification"
        or "- **Status:** DRAFT" not in body
        or "- **Requirements approval:** NOT GRANTED" not in body
        or "- **Implementation authorization:** NOT GRANTED" not in body
        or "- **Acceptance:** PENDING" not in body
    ):
        raise ValueError("Live pilot draft must remain unauthorized")
    if "planned/codex-live-pilot" in (SPEC / "STATE.json").read_text(encoding="utf-8"):
        raise ValueError("Live pilot draft must remain unselected")
    expected = [f"MVP02-LP-T{index:02d}" for index in range(1, 6)]
    rows = PILOT_TASK_ROW.findall(body)
    sections = PILOT_TASK_SECTION.findall(body)
    if [row[0] for row in rows] != expected or [entry[0] for entry in sections] != expected:
        raise ValueError("Live pilot draft task table and sections differ")
    if any(PLANNED_PILOT.glob("task_[0-9][0-9]_*.md")) or (
        PLANNED_PILOT / "impl_plan.md"
    ).exists():
        raise ValueError("Live pilot draft must not duplicate normative task files")
    plans = sorted(PLANNED_PILOT.glob("task_impl_plan_*.md"))
    if len(plans) != len(expected):
        raise ValueError("Live pilot draft needs five advisory plans")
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
        expected_type = "GEN_CODE" if index <= 3 else "UPD_DOCS" if index == 4 else "GEN_TESTS"
        if (
            task_id != section_id
            or task_id != expected[index - 1]
            or plan_name != plan.name
            or task_type != expected_type
            or (task_type, area, run_type) not in ALLOWED
            or PLAN_NAME.fullmatch(plan.name) is None
        ):
            raise ValueError(f"Invalid pilot task row: {task_id}")
        if (
            not all(
                f"**{field}:** `{value}`" in task_body
                for field, value in (("type", task_type), ("area", area), ("rtype", run_type))
            )
            or "**Status:** DRAFT" not in task_body
        ):
            raise ValueError(f"Pilot draft task metadata mismatch: {task_id}")
        if set(re.findall(r"task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md", task_body)) != {
            plan.name
        }:
            raise ValueError(f"Pilot task-plan link mismatch: {task_id}")
        if not re.search(r"\*\*Dependencies:\*\* .+?\. · \*\*Requirements:\*\*", task_body):
            raise ValueError(f"Pilot task lacks dependencies: {task_id}")
        requirements = set(re.findall(r"`(LP-R[0-9]{2})`", task_body))
        oracles = set(re.findall(r"`(LP-A[0-9]{2})`", task_body))
        if (
            not requirements
            or not oracles
            or not requirements <= {f"LP-R{i:02d}" for i in range(1, 9)}
            or not oracles <= {f"LP-A{i:02d}" for i in range(1, 7)}
        ):
            raise ValueError(f"Invalid pilot requirement/oracle references: {task_id}")
        features = re.findall(r"(?m)^\*\*Feature IDs:\*\* (.+)$", task_body)
        feature_ids = re.findall(r"`([^`]+)`", features[0]) if len(features) == 1 else []
        if (
            not feature_ids
            or len(set(feature_ids)) != len(feature_ids)
            or not set(feature_ids) <= known_features & tracked_features
        ):
            raise ValueError(f"Invalid pilot feature mappings: {task_id}")
        plan_meta, plan_body = document(plan)
        if (
            (plan_meta["type"], plan_meta["area"], plan_meta["runType"])
            != (task_type, area, run_type)
            or f"(subspec.md#{task_id.lower()})" not in plan_body
        ):
            raise ValueError(f"Pilot plan disagrees with task classification: {task_id}")
    return len(sections), len(plans)


def validate_planned_batch() -> tuple[int, int]:
    """Validate individually approved batch tasks without selecting the workstream."""
    batch = SPEC / "planned/batch-task-implementation"
    metadata, body = document(batch / "subspec.md")
    if (
        metadata["type"] != "Specification"
        or "- **Status:** APPROVED" not in body
        or "- **Requirements approval:** APPROVED" not in body
        or "- **Acceptance:** PENDING" not in body
        or "batch-task-implementation" in (SPEC / "STATE.json").read_text(encoding="utf-8")
    ):
        raise ValueError("Batch requirements must be approved without selecting the workstream")
    branches = re.findall(r"(?m)^- \*\*Feature branch:\*\* `([^`]+)`", body)
    if (
        len(branches) != 1
        or not re.fullmatch(r"feature/[A-Za-z0-9][A-Za-z0-9._/-]*", branches[0])
    ):
        raise ValueError("Batch normative feature branch missing or invalid")
    row = re.compile(
        r"(?m)^\| \[(MVP02-BT-T[0-9]{2})\]\(#mvp02-bt-t[0-9]{2}\)"
        r" \| `(GEN_CODE|UPD_DOCS|GEN_TESTS)` \| `(CODE|DOCS|E2E_TESTS)`"
        r" \| `(DEVELOP|ACCEPT)` \| \[Plan\]\((task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md)\)"
        r" \| ([^|]+) \| (APPROVED|DRAFT) \|$"
    )
    rows = row.findall(body)
    sections = re.findall(
        r"(?ms)^### (MVP02-BT-T[0-9]{2})[ \t]*\n(.*?)(?=^### |^## |\Z)",
        body,
    )
    ids = [f"MVP02-BT-T{i:02d}" for i in range(1, 11)]
    plans = sorted(batch.glob("task_impl_plan_*.md"))
    if (
        [item[0] for item in rows] != ids
        or [item[0] for item in sections] != ids
        or len(plans) != len(ids)
        or any(batch.glob("task_[0-9][0-9]_*.md"))
    ):
        raise ValueError("Batch task table, sections and advisory plans differ")
    decisions = re.findall(r"(?m)^- \*\*Implementation authorization:\*\* ([^\n]+)", body)
    authorized = (
        re.findall(r"`(MVP02-BT-T[0-9]{2})`", decisions[0].split(";", 1)[0])
        if len(decisions) == 1 and decisions[0].startswith("GRANTED")
        else []
    )
    if (
        not authorized
        or len(authorized) != len(set(authorized))
        or authorized[0] != "MVP02-BT-T01"
        or set(authorized) != {entry[0] for entry in rows if entry[-1] == "APPROVED"}
    ):
        raise ValueError("Batch authorization metadata does not match the task table")
    for i, (entry, (section_id, section), plan) in enumerate(zip(rows, sections, plans, strict=True)):
        task_id, task_type, area, run_type, plan_name, _dependency, status = entry
        expected_status = "APPROVED" if task_id in authorized else "DRAFT"
        expected_type = "GEN_CODE" if i < 8 else "UPD_DOCS" if i == 8 else "GEN_TESTS"
        if (
            section_id != task_id
            or task_type != expected_type
            or status != expected_status
            or plan_name != plan.name
            or (task_type, area, run_type) not in ALLOWED
            or f"**Status:** {expected_status}" not in section
            or f"**type:** `{task_type}`" not in section
            or f"**area:** `{area}`" not in section
            or f"**rtype:** `{run_type}`" not in section
            or section.count(f"({plan_name})") != 1
        ):
            raise ValueError(f"Batch task classification or authorization invalid: {task_id}")
        messages = re.findall(
            r"(?ms)^\*\*Commit message:\*\*\n+```text\n(.*?)\n```[ \t]*$",
            section,
        )
        if (
            len(messages) != 1
            or "\n\n" not in messages[0]
            or not messages[0].split("\n\n", 1)[1].strip()
        ):
            raise ValueError(f"Batch task missing full commit message: {task_id}")
        plan_meta, plan_body = document(plan)
        if (
            (plan_meta["type"], plan_meta["area"], plan_meta["runType"])
            != (task_type, area, run_type)
            or f"(subspec.md#{task_id.lower()})" not in plan_body
        ):
            raise ValueError(f"Batch plan mismatch: {plan_name}")
    return len(rows), len(plans)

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
        draft_count, draft_plans = validate_planned_executor()
        pilot_count, pilot_plans = validate_planned_pilot()
        batch_count, batch_plans = validate_planned_batch()
        umbrella_meta, _ = document(SPEC / "umbrella_spec_sddorchestrator.md")
        if umbrella_meta["type"] != "Specification":
            raise ValueError("Invalid umbrella specification document type")
        print(
            f"Markdown metadata: PASS; active tasks: {task_count}; advisory plans: {plan_count}; "
            f"draft tasks: {draft_count}; draft plans: {draft_plans}; "
            f"pilot draft tasks: {pilot_count}; pilot draft plans: {pilot_plans}; "
            f"batch tasks: {batch_count}; batch plans: {batch_plans}"
        )
        return 0
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as exc:
        print(f"Documentation validation FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
