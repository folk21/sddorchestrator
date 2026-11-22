"""Create a small, locally committed, approved SDD fixture without network access."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from sddorchestrator.mo_models.api import (
    ModelReply,
    ModelRequest,
    ModelResult,
    ReplyKind,
    RunStatus,
)
from sddorchestrator.mo_sdd.api import TaskAuthorization

_SOURCE = Path(__file__).resolve().parents[2]
_SPEC = "docs/specs/active/example/subspec.md"
_PLAN = "task_impl_plan_02_example.md"
_OWNER = "src/sample/mo_owner"
_CHANGE = f"{_OWNER}/extra.py"


class FixtureApproval:
    """Use an explicitly granted operator decision for only the fixture task."""

    def __init__(self, approved: bool = True) -> None:
        self.approved = approved

    def assess(self, workstream_id: str, task_id: str) -> TaskAuthorization | None:
        if (workstream_id, task_id) != ("mvp-01-task-loop", "MVP01-T02"):
            return None
        return TaskAuthorization(
            workstream_id=workstream_id,
            task_id=task_id,
            requirements_approved=True,
            implementation_authorized=self.approved,
            verified_dependencies=frozenset({"MVP01-T01"}),
        )


def _write(root: Path, name: str, data: str) -> None:
    file = root / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(data, encoding="utf-8")


def _git(root: Path, *args: str) -> str:
    env = os.environ.copy()
    for name in ("GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_TEMPLATE_DIR"):
        env.pop(name, None)
    env.update(
        {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "Fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        }
    )
    result = subprocess.run(
        [
            "git",
            "-c",
            f"core.hooksPath={os.devnull}",
            "-c",
            "commit.gpgSign=false",
            *args,
        ],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    return result.stdout.strip()


def prepare_repository(root: Path) -> None:
    """Build an actual Git checkout with a deliberately narrow approved task."""
    root.mkdir(parents=True)
    _write(root, "AGENTS.md", "# Fixture repository guidance\n")
    _write(root, "docs/specs/AGENTS.md", "# Fixture SDD guidance\n")
    shutil.copy2(
        _SOURCE / "docs/specs/state.schema.json",
        root / "docs/specs/state.schema.json",
    )
    state = {
        "schemaVersion": 1,
        "mode": "SINGLE",
        "selectedWorkstreamId": "mvp-01-task-loop",
        "workstreams": [
            {
                "id": "mvp-01-task-loop",
                "specPath": _SPEC,
                "stageId": "MVP-01",
                "phase": "READY_FOR_IMPLEMENTATION",
            }
        ],
        "selectedTaskId": "MVP01-T02",
        "featureAcceptances": [],
    }
    _write(root, "docs/specs/STATE.json", json.dumps(state))
    _write(
        root,
        _SPEC,
        "---\n"
        "type: Specification\n"
        "title: Fixture Specification\n"
        "description: Disposable approved selection.\n"
        "---\n"
        "# Fixture Specification\n"
        "- **Requirements approval:** APPROVED.\n"
        "| [MVP01-T02](#mvp01-t02) | `GEN_CODE` | `CODE` | `DEVELOP` "
        f"| [Plan]({_PLAN}) | T01 | APPROVED |\n"
        "### MVP01-T02\n"
        "**Task:** Fixture · **type:** `GEN_CODE` · **area:** `CODE` · "
        "**rtype:** `DEVELOP` · **Status:** APPROVED: selected.\n"
        "**Dependencies:** `MVP01-T01`. · **Requirements:** `MVP01-R01`. "
        f"· **Advisory plan:** [{_PLAN}]({_PLAN})\n"
        "**Feature IDs:** `EXECUTION.TASK_LOOP`.\n"
        "#### Required outcome\n"
        "Add a small, authorized Python file.\n"
        "### MVP01-T03\n"
        "**Task:** Unselected and unauthorized.\n",
    )
    _write(
        root,
        "docs/specs/active/example/" + _PLAN,
        "---\n"
        "type: GEN_CODE\n"
        "title: Fixture Plan\n"
        "description: Authorized fixture implementation.\n"
        "area: CODE\n"
        "runType: DEVELOP\n"
        "---\n"
        "# Fixture Plan\n"
        "- **Normative task:** [MVP01-T02](subspec.md#mvp01-t02).\n",
    )
    _write(root, f"{_OWNER}/api.py", "def answer() -> int:\n    return 1\n")
    _write(root, f"{_OWNER}/contract.md", "# Owner contract\n")
    _write(root, "src/sample/mo_dep/api.py", "def dependency() -> int:\n    return 2\n")
    _write(root, "src/sample/mo_dep/contract.md", "# Public dependency contract\n")
    _write(root, "src/sample/mo_dep/private.py", "PRIVATE = True\n")
    _write(root, "src/sample/mo_other/private.py", "UNRELATED = True\n")
    _git(root, "init", "--quiet", "--initial-branch=feature/acceptance-fixture")
    _git(root, "add", ".")
    _git(root, "commit", "--quiet", "-m", "Initialize disposable SDD fixture")


OWNER = _OWNER
CHANGE = _CHANGE
SPEC = _SPEC


class ProposedFileModel:
    """Simulate only the external model transport, not the source and ZIP logic."""

    def __init__(self, change_path: str = CHANGE) -> None:
        self.change_path = change_path
        self.contexts: list[tuple[str, ...]] = []

    def execute(self, request: ModelRequest) -> ModelResult:
        context = request.context
        self.contexts.append(tuple(file.path for file in context.files))
        payload = json.dumps(
            {
                "changes": [
                    {
                        "action": "add",
                        "path": self.change_path,
                        "new_content": "def generated() -> int:\n    return 42\n",
                    }
                ],
            }
        )
        return ModelResult(
            RunStatus.COMPLETED,
            "fixture",
            request.model,
            ModelReply(ReplyKind.PATCH, payload, context.base_commit),
        )
