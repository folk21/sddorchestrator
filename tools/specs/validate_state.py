"""Validate the developer-owned checkpoint against its declared workstreams."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import NotRequired, TypedDict, cast

import jsonschema
import yaml
from validate_docs import document, feature_ids, validate_subspec

from sddorchestrator.mo_sdd.selection import (
    spec_identity,
    strict_json,
    validate_checkpoint_schema,
)

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "docs/specs"


class _Workstream(TypedDict):
    id: str
    specPath: str
    stageId: str
    phase: str


class _FeatureAcceptance(TypedDict):
    featureId: str
    evidenceFiles: list[str]
    approvalReference: str


class _Checkpoint(TypedDict):
    selectedWorkstreamId: str
    workstreams: list[_Workstream]
    featureAcceptances: list[_FeatureAcceptance]
    selectedTaskId: NotRequired[str]


def main() -> int:
    try:
        raw_checkpoint = strict_json((SPEC / "STATE.json").read_text(encoding="utf-8"))
        raw_schema = strict_json((SPEC / "state.schema.json").read_text(encoding="utf-8"))
        if not isinstance(raw_schema, dict) or not isinstance(raw_checkpoint, dict):
            raise ValueError("Invalid checkpoint or schema")
        validate_checkpoint_schema(
            cast(dict[str, object], raw_checkpoint), cast(dict[str, object], raw_schema)
        )
        checkpoint = cast(_Checkpoint, raw_checkpoint)
        streams = checkpoint["workstreams"]
        ids = [entry["id"] for entry in streams]
        if len(ids) != len(set(ids)) or checkpoint["selectedWorkstreamId"] not in ids:
            raise ValueError("Workstream identities must be unique and the selection must exist")
        known = feature_ids(ROOT)
        selected_tasks: dict[str, str] = {}
        selected_phase = ""
        selected_body = ""
        paths: set[str] = set()
        for entry in streams:
            spec_name = entry["specPath"]
            if spec_name in paths:
                raise ValueError("Multiple workstreams reference the same specification")
            paths.add(spec_name)
            spec_path = ROOT / spec_name
            if not spec_path.is_file() or spec_path.resolve() != spec_path:
                raise ValueError("Missing or noncanonical normative sub-spec")
            _, body = document(spec_path)
            if spec_identity(body) != (entry["id"], entry["stageId"]):
                raise ValueError("Checkpoint workstream or stage does not match its specification")
            tasks = validate_subspec(spec_path, known)
            if entry["id"] == checkpoint["selectedWorkstreamId"]:
                selected_tasks = tasks
                selected_phase = entry["phase"]
                selected_body = body
        task_id = checkpoint.get("selectedTaskId")
        if task_id is not None and task_id not in selected_tasks:
            raise ValueError("Selected task does not exist in the selected workstream")
        if selected_phase in {"READY_FOR_IMPLEMENTATION", "READY_FOR_REVIEW"}:
            if (
                task_id is None
                or selected_tasks.get(task_id) != "APPROVED"
                or not re.search(r"(?m)^- \*\*Requirements approval:\*\* APPROVED\b", selected_body)
                or not re.search(
                    r"(?m)^- \*\*Implementation authorization:\*\* GRANTED\b", selected_body
                )
                or re.search(r"(?m)^- \*\*Status:\*\* .*\bON_HOLD\b", selected_body)
            ):
                raise ValueError(
                    "Ready checkpoint requires an approved task and active authorization"
                )
        accepted = checkpoint["featureAcceptances"]
        features = [entry["featureId"] for entry in accepted]
        if len(features) != len(set(features)) or not set(features) <= known:
            raise ValueError("Invalid feature acceptance identities")
        for entry in accepted:
            for name in [*entry["evidenceFiles"], entry["approvalReference"]]:
                path = ROOT / name
                if not path.is_file() or path.resolve() != path:
                    raise ValueError("Missing or noncanonical acceptance evidence")
        print(f"SDD checkpoint: PASS; selected task: {task_id or 'none'}")
        return 0
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        jsonschema.ValidationError,
        yaml.YAMLError,
    ) as exc:
        print(f"SDD checkpoint validation FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
