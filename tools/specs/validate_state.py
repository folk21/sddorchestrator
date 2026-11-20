"""Validate the developer-owned SDD checkpoint against normative task sections."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "docs/specs"
TASK_HEADER = re.compile(r"(?m)^### (MVP01-T[0-9]{2})\s*$")


def main() -> int:
    try:
        checkpoint = json.loads((SPEC / "STATE.json").read_text(encoding="utf-8"))
        schema = json.loads((SPEC / "state.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(checkpoint, schema)
        selected_workstreams = [
            workstream for workstream in checkpoint["workstreams"]
            if workstream["id"] == checkpoint["selectedWorkstreamId"]
        ]
        if len(selected_workstreams) != 1:
            raise ValueError("selectedWorkstreamId must match one workstream")
        spec_path = ROOT / selected_workstreams[0]["specPath"]
        if not spec_path.is_file():
            raise ValueError("Selected normative sub-spec is missing")
        text = spec_path.read_text(encoding="utf-8")
        task_id = checkpoint.get("selectedTaskId")
        if task_id is not None:
            if TASK_HEADER.findall(text).count(task_id) != 1:
                raise ValueError("selectedTaskId does not match exactly one normative heading")
            if selected_workstreams[0]["stageId"] != "MVP-01":
                raise ValueError("selectedTaskId belongs to an incompatible stage")
            match = re.search(
                rf"(?ms)^### {re.escape(task_id)}[ \t]*\n(.*?)(?=^### [^#]|^## [^#]|\Z)", text
            )
            if match is None:
                raise ValueError("Selected task block not found")
            names = re.findall(r"task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md", match.group(1))
            if len(set(names)) != 1 or not (spec_path.parent / names[0]).is_file():
                raise ValueError("Selected task has no unique linked advisory plan")
        if "selectedTaskPath" in checkpoint:
            raise ValueError("Deprecated selectedTaskPath is not permitted")
        print(f"SDD checkpoint: PASS; selected task: {task_id or 'none'}")
        return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError, jsonschema.ValidationError) as exc:
        print(f"SDD checkpoint validation FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
