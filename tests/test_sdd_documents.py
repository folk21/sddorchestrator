"""Check evolving SDD documents and reject malformed independent workstreams."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_sdd.api import (
    BatchTaskAuthorization,
    BatchTaskProgress,
    GitSnapshot,
    TaskAuthorization,
    TaskSelectionError,
)
from sddorchestrator.mo_sdd.batch import BatchTaskSelector
from sddorchestrator.mo_sdd.selection import TaskSelector, read_sdd_file

ROOT = Path(__file__).resolve().parents[1]


def run_validator(root: Path, name: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", str(root / "tools/specs" / name)],
        cwd=root,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )


def write_fixture(
    root: Path,
    task_id: str,
    *,
    count: int = 1,
    workstream: str = "sample-workstream",
    stage: str = "RELEASE-7",
    feature_branch: str | None = None,
) -> tuple[Path, Path]:
    """Use a different target workstream and task IDs, not repository-specific fixtures."""
    scope = root / "docs/specs/active" / workstream
    scope.mkdir(parents=True)
    tools = root / "tools/specs"
    tools.mkdir(parents=True)
    for name in ("validate_docs.py", "validate_state.py"):
        shutil.copyfile(ROOT / "tools/specs" / name, tools / name)
    shutil.copyfile(ROOT / "docs/specs/state.schema.json", root / "docs/specs/state.schema.json")
    shutil.copyfile(
        ROOT / "docs/specs/umbrella_spec_sddorchestrator.md",
        root / "docs/specs/umbrella_spec_sddorchestrator.md",
    )
    (root / "docs/FEATURES.md").write_text(
        "---\ntype: Feature Catalog\ntitle: Features\ndescription: Fixture\n---\n"
        "# Features\n\n| Feature ID | Brief description |\n| --- | --- |\n"
        "| `SAMPLE.SELECT` | Select a task |\n",
        encoding="utf-8",
    )
    ids = [task_id, *[f"{task_id[:-2]}{i:02d}" for i in range(2, count + 1)]]
    rows: list[str] = []
    sections: list[str] = []
    for index, identifier in enumerate(ids, 1):
        name = f"task_impl_plan_{index:02d}_fixture.md"
        dependency = ids[index - 2] if index > 1 else "None"
        status = "APPROVED" if index == 1 else "DRAFT"
        rows.append(
            f"| [{identifier}](#{identifier.lower()}) | `GEN_CODE` | `CODE` | `DEVELOP` "
            f"| [Plan]({name}) | {dependency} | {status} |"
        )
        sections.append(
            f"### {identifier}\n\n**Task:** Fixture · **type:** `GEN_CODE` · **area:** `CODE` "
            f"· **rtype:** `DEVELOP` · **Status:** {status}.\n\n"
            f"**Dependencies:** {dependency}. · **Advisory plan:** [Plan]({name}).\n\n"
            "**Feature IDs:** `SAMPLE.SELECT`.\n"
            + (
                f"\n**Commit message:**\n\n```text\nImplement {identifier}\n\n"
                "Complete the approved fixture task.\n```\n"
                if feature_branch is not None
                else ""
            )
        )
        (scope / name).write_text(
            "---\ntype: GEN_CODE\ntitle: Fixture plan\ndescription: Fixture\n"
            "area: CODE\nrunType: DEVELOP\n---\n# Fixture plan\n\n"
            f"[Task](subspec.md#{identifier.lower()})\n",
            encoding="utf-8",
        )
    spec = scope / "subspec.md"
    spec.write_text(
        "---\ntype: Specification\ntitle: Sample\ndescription: Fixture\n---\n# Sample\n\n"
        f"- **Stage:** `{stage}`.\n- **Workstream:** `{workstream}`.\n"
        "- **Status:** APPROVED.\n- **Requirements approval:** APPROVED.\n"
        f"- **Implementation authorization:** GRANTED for `{task_id}`.\n"
        "- **Acceptance:** PENDING.\n"
        + (f"- **Feature branch:** `{feature_branch}`.\n" if feature_branch is not None else "")
        + "\n## Task boundaries\n\n"
        "| Task | Type | Area | Run type | Advisory plan | Dependencies | Status |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n"
        + "\n".join(rows)
        + "\n\n## Normative tasks\n\n"
        + "\n".join(sections),
        encoding="utf-8",
    )
    state = root / "docs/specs/STATE.json"
    state.write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "mode": "SINGLE",
                "selectedWorkstreamId": workstream,
                "workstreams": [
                    {
                        "id": workstream,
                        "specPath": spec.relative_to(root).as_posix(),
                        "stageId": stage,
                        "phase": "READY_FOR_IMPLEMENTATION",
                    }
                ],
                "featureAcceptances": [],
                "selectedTaskId": task_id,
            }
        ),
        encoding="utf-8",
    )
    return spec, state


class FixtureGit:
    def inspect(self, repository: Path) -> GitSnapshot:
        return GitSnapshot("a" * 40, "main", True)


class FixtureSingleApproval:
    def __init__(self, root: Path, workstream: str, task: str) -> None:
        self.decision = TaskAuthorization(
            workstream, task, True, True, frozenset(), root.resolve(), "a" * 40, "main"
        )

    def assess(
        self, repository: Path, snapshot: GitSnapshot, workstream_id: str, task_id: str
    ) -> TaskAuthorization:
        return self.decision


class FixtureBatchApproval:
    def __init__(self, root: Path, workstream: str, task: str, branch: str) -> None:
        self.decision = BatchTaskAuthorization(
            workstream_id=workstream,
            source_commit="a" * 40,
            source_branch="main",
            feature_branch=branch,
            permitted_task_ids=frozenset({task}),
            allowed_operations=frozenset({"STS"}),
            max_iterations=1,
            max_retries=0,
            policy_version="batch-v1",
            requirements_approved=True,
            implementation_authorized=True,
            per_task_checks_authorized=True,
            repository=root.resolve(),
        )

    def assess(
        self, repository: Path, snapshot: GitSnapshot, workstream_id: str
    ) -> BatchTaskAuthorization:
        return self.decision


class FixtureProgress:
    def inspect(self, repository: Path, workstream_id: str) -> BatchTaskProgress:
        return BatchTaskProgress(frozenset())


class SddDocumentTests(TestCase):
    def test_current_documents_and_checkpoint_resolve(self) -> None:
        for name in ("validate_docs.py", "validate_state.py"):
            result = run_validator(ROOT, name)
            self.assertEqual(0, result.returncode, result.stderr)

    def test_unrelated_workstream_ids_and_task_counts_are_valid(self) -> None:
        for identifier, count in (("ACME-Q01", 1), ("OTHER-RELEASE-T01", 3)):
            with self.subTest(identifier=identifier), TemporaryDirectory() as directory:
                root = Path(directory)
                write_fixture(root, identifier, count=count)
                for name in ("validate_docs.py", "validate_state.py"):
                    result = run_validator(root, name)
                    self.assertEqual(0, result.returncode, result.stderr)

    def test_both_runtime_selectors_use_independent_workstream_metadata(self) -> None:
        for task, count, stream, stage, branch in (
            ("ACME-Q01", 1, "sample-one", "RELEASE-7", "feature/sample-one"),
            ("OTHER-RELEASE-T01", 3, "sample-three", "OTHER-12", "feature/sample-three"),
        ):
            with self.subTest(task=task), TemporaryDirectory() as directory:
                root = Path(directory)
                write_fixture(
                    root, task, count=count, workstream=stream, stage=stage, feature_branch=branch
                )
                single = TaskSelector(
                    FixtureSingleApproval(root, stream, task),
                    FixtureGit(),
                    source_reader=read_sdd_file,
                ).select(root)
                batch = BatchTaskSelector(
                    FixtureBatchApproval(root, stream, task, branch),
                    FixtureProgress(),
                    FixtureGit(),
                    source_reader=read_sdd_file,
                ).select_next(root)
                self.assertEqual(task, single.task_id)
                self.assertEqual(single.task_id, batch.task_id)
                self.assertEqual(stream, batch.workstream_id)
                self.assertEqual(single.task_section, batch.task_section)
                self.assertEqual(single.plan_path, batch.plan_path)
                self.assertEqual(single.dependencies, batch.dependencies)
                self.assertEqual(branch, batch.feature_branch)
                self.assertEqual(
                    f"Implement {task}\n\nComplete the approved fixture task.", batch.commit_message
                )

    def test_both_selectors_reject_invalid_dependency_graph_and_metadata(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            task, stream, branch = "ACME-Q01", "sample-workstream", "feature/fixture"
            spec, state = write_fixture(root, task, count=3, feature_branch=branch)
            original = spec.read_text(encoding="utf-8")
            single = TaskSelector(
                FixtureSingleApproval(root, stream, task), FixtureGit(), source_reader=read_sdd_file
            )
            batch = BatchTaskSelector(
                FixtureBatchApproval(root, stream, task, branch),
                FixtureProgress(),
                FixtureGit(),
                source_reader=read_sdd_file,
            )

            def reject(code: str) -> None:
                for select in (single.select, batch.select_next):
                    with self.assertRaises(TaskSelectionError) as raised:
                        select(root)
                    self.assertEqual(code, raised.exception.code)

            for bad in ("ACME-Q99", "ACME-Q01, ACME-Q01", "ACME-Q03"):
                with self.subTest(dependency=bad):
                    spec.write_text(
                        original.replace("| ACME-Q01 | DRAFT |", f"| {bad} | DRAFT |").replace(
                            "**Dependencies:** ACME-Q01.", f"**Dependencies:** {bad}."
                        ),
                        encoding="utf-8",
                    )
                    reject("DEPENDENCY_INVALID")
            spec.write_text(
                original.replace("**Dependencies:** ACME-Q01.", "**Dependencies:** None."),
                encoding="utf-8",
            )
            reject("DEPENDENCY_INVALID")
            spec.write_text(
                original.replace("title: Sample", "title: Sample\ntitle: Sample"), encoding="utf-8"
            )
            reject("DOCUMENT_INVALID")
            spec.write_text(original, encoding="utf-8")
            state_text = state.read_text(encoding="utf-8")
            state.write_text(
                state_text.replace('"mode": "SINGLE"', '"mode": "SINGLE", "mode": "SINGLE"'),
                encoding="utf-8",
            )
            reject("STATE_INVALID")
            self.assertNotEqual(0, run_validator(root, "validate_state.py").returncode)
            state.write_text(state_text, encoding="utf-8")
            plan = spec.parent / "task_impl_plan_01_fixture.md"
            plan.write_text(
                plan.read_text(encoding="utf-8") + "\n[Other](subspec.md#acme-q02)\n",
                encoding="utf-8",
            )
            reject("PLAN_INVALID")
            self.assertNotEqual(0, run_validator(root, "validate_docs.py").returncode)

    def test_selected_task_must_exist_and_be_approved(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            _, state = write_fixture(root, "ACME-Q01", count=2)
            for identifier in ("ACME-Q99", "ACME-Q02"):
                with self.subTest(identifier=identifier):
                    data = json.loads(state.read_text(encoding="utf-8"))
                    data["selectedTaskId"] = identifier
                    state.write_text(json.dumps(data), encoding="utf-8")
                    self.assertNotEqual(0, run_validator(root, "validate_state.py").returncode)

    def test_checkpoint_rejects_mismatched_identity_and_duplicate_workstreams(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            _, state = write_fixture(root, "ACME-Q01")
            original = state.read_text(encoding="utf-8")
            data = json.loads(original)
            data["workstreams"][0]["stageId"] = "OTHER-1"
            state.write_text(json.dumps(data), encoding="utf-8")
            self.assertNotEqual(0, run_validator(root, "validate_state.py").returncode)
            data = json.loads(original)
            data["workstreams"].append(data["workstreams"][0])
            state.write_text(json.dumps(data), encoding="utf-8")
            self.assertNotEqual(0, run_validator(root, "validate_state.py").returncode)

    def test_invalid_task_plan_and_feature_links_are_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            spec, _ = write_fixture(root, "ACME-Q01")
            original = spec.read_text(encoding="utf-8")
            mutations = (
                original.replace("[Plan](task_impl_plan_01_fixture.md)", "[Plan](../other.md)"),
                original.replace("`SAMPLE.SELECT`", "`UNKNOWN.FEATURE`"),
                original.replace("#acme-q01", "#wrong"),
                original.replace("**Status:** APPROVED.", "**Status:** DRAFT."),
                original.replace("GRANTED for `ACME-Q01`", "GRANTED for `ACME-Q99`"),
                original.replace(
                    "## Task boundaries",
                    "- **Feature branch:** `feature/fixture`\n\n## Task boundaries",
                ),
            )
            for mutation in mutations:
                with self.subTest(mutation=mutation):
                    spec.write_text(mutation, encoding="utf-8")
                    self.assertNotEqual(0, run_validator(root, "validate_docs.py").returncode)

    def test_missing_approval_cannot_make_ready_checkpoint(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            spec, _ = write_fixture(root, "ACME-Q01")
            source = spec.read_text(encoding="utf-8")
            for text in (
                source.replace(
                    "**Requirements approval:** APPROVED", "**Requirements approval:** NOT GRANTED"
                ),
                source.replace(
                    "**Implementation authorization:** GRANTED",
                    "**Implementation authorization:** NOT GRANTED",
                ),
                source.replace("**Status:** APPROVED.\n-", "**Status:** APPROVED; ON_HOLD.\n-", 1),
            ):
                spec.write_text(text, encoding="utf-8")
                self.assertNotEqual(0, run_validator(root, "validate_state.py").returncode)

    def test_checkpoint_rejects_obsolete_selected_task_path(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            _, state = write_fixture(root, "ACME-Q01")
            data = json.loads(state.read_text(encoding="utf-8"))
            data["selectedTaskPath"] = "task_01.md"
            state.write_text(json.dumps(data), encoding="utf-8")
            self.assertNotEqual(0, run_validator(root, "validate_state.py").returncode)

    def test_runtime_markdown_is_not_source(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            write_fixture(root, "ACME-Q01")
            for folder in (".apatch", ".sddo", ".sddorchestrator-runtime"):
                target = root / folder / "unstructured.md"
                target.parent.mkdir()
                target.write_text("Not a repository document", encoding="utf-8")
            result = run_validator(root, "validate_docs.py")
            self.assertEqual(0, result.returncode, result.stderr)
