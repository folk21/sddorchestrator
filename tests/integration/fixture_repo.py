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
from sddorchestrator.mo_sdd.api import GitSnapshot, TaskAuthorization

_SOURCE = Path(__file__).resolve().parents[2]
_SPEC = "docs/specs/active/example/subspec.md"
_PLAN = "task_impl_plan_02_example.md"
_OWNER = "src/sample/mo_owner"
_CHANGE = f"{_OWNER}/extra.py"


class FixtureApproval:
    """Use an explicitly granted operator decision for only the fixture task."""

    def __init__(self, approved: bool = True) -> None:
        self.approved = approved

    def assess(
        self, repository: Path, snapshot: GitSnapshot, workstream_id: str, task_id: str
    ) -> TaskAuthorization | None:
        if (workstream_id, task_id) != ("mvp-01-task-loop", "MVP01-T02"):
            return None
        return TaskAuthorization(
            workstream_id=workstream_id,
            task_id=task_id,
            requirements_approved=True,
            implementation_authorized=self.approved,
            verified_dependencies=frozenset({"MVP01-T01"}),
            repository=repository.resolve(),
            source_commit=snapshot.head,
            source_branch=snapshot.branch,
        )


def _write(root: Path, name: str, data: str) -> None:
    file = root / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(data, encoding="utf-8")


def _git(root: Path, *args: str) -> str:
    # Inherited Git repository/index/config variables must not redirect fixture writes.
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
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
        "- **Stage:** `MVP-01`.\n"
        "- **Workstream:** `mvp-01-task-loop`.\n"
        "- **Status:** APPROVED.\n"
        "- **Requirements approval:** APPROVED.\n"
        "- **Implementation authorization:** GRANTED for `MVP01-T02`.\n"
        "| [MVP01-T01](#mvp01-t01) | `GEN_CODE` | `CODE` | `DEVELOP` "
        "| [Plan](task_impl_plan_01_fixture.md) | None | DRAFT |\n"
        "| [MVP01-T02](#mvp01-t02) | `GEN_CODE` | `CODE` | `DEVELOP` "
        f"| [Plan]({_PLAN}) | MVP01-T01 | APPROVED |\n"
        "### MVP01-T01\n"
        "**Task:** Prior fixture · **type:** `GEN_CODE` · **area:** `CODE` · "
        "**rtype:** `DEVELOP` · **Status:** DRAFT.\n"
        "**Dependencies:** None. · **Advisory plan:** [Plan](task_impl_plan_01_fixture.md).\n"
        "**Feature IDs:** `SDD.TASK_DISCOVERY`.\n"
        "### MVP01-T02\n"
        "**Task:** Fixture · **type:** `GEN_CODE` · **area:** `CODE` · "
        "**rtype:** `DEVELOP` · **Status:** APPROVED: selected.\n"
        "**Dependencies:** `MVP01-T01`. · **Requirements:** `MVP01-R01`. "
        f"· **Advisory plan:** [{_PLAN}]({_PLAN})\n"
        "**Feature IDs:** `EXECUTION.TASK_LOOP`.\n"
        "#### Required outcome\n"
        "Add a small, authorized Python file.\n"
        "## Unselected material\n"
        "MVP01-T03 is unselected and unauthorized.\n",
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
FIXTURE_READ_PATHS = (
    OWNER + "/",
    "AGENTS.md",
    "docs/specs/AGENTS.md",
    SPEC,
    "docs/specs/active/example/" + _PLAN,
    "src/sample/mo_dep/api.py",
    "src/sample/mo_dep/contract.md",
)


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


BATCH_WORKSTREAM = "batch-task-implementation"
BATCH_BRANCH = "feature/batch-fixture"
BATCH_OWNER = "src/sddorchestrator/mo_owner"
BATCH_TASKS = tuple(f"MVP02-BT-T{n:02d}" for n in range(1, 11))
BATCH_SPEC = f"docs/specs/active/{BATCH_WORKSTREAM}/subspec.md"
BATCH_EXTRA = "docs/extra.md"


def batch_change_path(task: str) -> str:
    return f"{BATCH_OWNER}/task_{task[-2:]}.py"


def batch_commit_message(task: str) -> str:
    return f"Implement fixture {task}\n\nAdd one authorized source file."


def fixture_git(root: Path, *args: str) -> str:
    """Operate only on the caller's disposable fixture."""
    return _git(root, *args)


def prepare_batch_repository(root: Path) -> None:
    """Use synthetic authority, not the project's normative approvals."""
    root.mkdir()
    _write(root, ".gitignore", ".sddo/\n")
    _write(root, "AGENTS.md", "# Fixture rules\n")
    _write(root, "docs/specs/AGENTS.md", "# Fixture SDD rules\n")
    shutil.copy2(_SOURCE / "docs/specs/state.schema.json", root / "docs/specs/state.schema.json")
    _write(
        root,
        "docs/specs/STATE.json",
        json.dumps(
            {
                "schemaVersion": 1,
                "mode": "SINGLE",
                "selectedWorkstreamId": BATCH_WORKSTREAM,
                "workstreams": [
                    {
                        "id": BATCH_WORKSTREAM,
                        "specPath": BATCH_SPEC,
                        "stageId": "MVP-02",
                        "phase": "READY_FOR_IMPLEMENTATION",
                    }
                ],
                "featureAcceptances": [],
            }
        ),
    )
    rows: list[str] = []
    sections: list[str] = []
    for n, task in enumerate(BATCH_TASKS, 1):
        plan = f"task_impl_plan_{n:02d}_fixture.md"
        kind, area, run_type = (
            ("GEN_CODE", "CODE", "DEVELOP")
            if n <= 8
            else ("UPD_DOCS", "DOCS", "DEVELOP")
            if n == 9
            else ("GEN_TESTS", "E2E_TESTS", "ACCEPT")
        )
        status = "APPROVED" if n <= 5 else "DRAFT"
        deps = "None" if n == 1 else BATCH_TASKS[n - 2]
        rows.append(
            f"| [{task}](#{task.lower()}) | `{kind}` | `{area}` | `{run_type}` | "
            f"[Plan]({plan}) | {deps} | {status} |"
        )
        sections.append(
            f"### {task}\n\n**Task:** Fixture · **type:** `{kind}` · **area:** `{area}` · "
            f"**rtype:** `{run_type}` · **Status:** {status}.\n\n"
            f"**Dependencies:** {deps}. **Plan:** [{plan}]({plan}). **Feature IDs:** `EXECUTION.TASK_LOOP`.\n\n"
            f"**Commit message:**\n\n```text\n{batch_commit_message(task)}\n```\n\n"
            f"#### Required outcome\n\nAdd task {n} source.\n"
        )
        _write(
            root,
            f"docs/specs/active/{BATCH_WORKSTREAM}/{plan}",
            f"---\ntype: {kind}\ntitle: Fixture Plan\ndescription: Synthetic task.\n"
            f"area: {area}\nrunType: {run_type}\n---\n# Fixture Plan\n\n"
            f"[Normative task](subspec.md#{task.lower()}).\n",
        )
    _write(
        root,
        BATCH_SPEC,
        "---\ntype: Specification\ntitle: Batch Fixture\n"
        "description: Synthetic batch only.\n---\n# Batch Fixture\n\n"
        "- **Stage:** `MVP-02`.\n"
        f"- **Workstream:** `{BATCH_WORKSTREAM}`.\n"
        "- **Status:** APPROVED.\n"
        "- **Requirements approval:** APPROVED.\n"
        "- **Implementation authorization:** GRANTED for "
        + ", ".join(f"`{task}`" for task in BATCH_TASKS[:5])
        + ".\n"
        f"- **Feature branch:** `{BATCH_BRANCH}`.\n\n## Requirements\n\nFixture only.\n\n"
        "## Task boundaries\n\n"
        + "\n".join(rows)
        + "\n\n## Normative tasks\n\n"
        + "\n".join(sections)
        + "\n## Activation and scope exclusions\n\nNo publication.\n",
    )
    _write(root, f"{BATCH_OWNER}/api.py", "from sddorchestrator.mo_dep.api import value\n")
    _write(root, f"{BATCH_OWNER}/contract.md", "# Owner contract\n")
    _write(root, "src/sddorchestrator/mo_dep/api.py", "value = 1\n")
    _write(root, "src/sddorchestrator/mo_dep/contract.md", "# Public dependency\n")
    _write(root, "src/sddorchestrator/mo_dep/private.py", "PRIVATE = True\n")
    _write(
        root,
        "src/sddorchestrator/MODULES.md",
        "## CODE\n"
        "| Module | Responsibility | Direct dependencies |\n| --- | --- | --- |\n"
        "| `mo_dep` | Public dependency | None |\n| `mo_owner` | Owner | `mo_dep` |\n",
    )
    _write(root, BATCH_EXTRA, "# Approved additional read\n")
    _git(root, "init", "--quiet", "--initial-branch=main")
    _git(root, "add", ".")
    _git(root, "commit", "--quiet", "-m", "Initialize disposable batch fixture")
