"""Deferred regression tests for exact SDD selection and fail-closed authorization."""

import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_sdd.api import GitSnapshot, TaskAuthorization, TaskSelectionError
from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader, TaskSelector, read_sdd_file

ROOT = Path(__file__).resolve().parents[1]
HEAD = "a" * 40
TASK_ID = "MVP01-T02"
WORKSTREAM = "mvp-01-task-loop"
SPEC_PATH = "docs/specs/active/task-execution-loop/subspec.md"
PLAN_NAME = "task_impl_plan_02_sdd_discovery.md"


class StubGitReader:
    def __init__(self, *, dirty: bool = False, drift: bool = False) -> None:
        self.dirty = dirty
        self.drift = drift
        self.calls = 0

    def inspect(self, repository: Path) -> GitSnapshot:
        self.calls += 1
        return GitSnapshot(
            HEAD if not self.drift or self.calls == 1 else "b" * 40,
            "feature/mvp01-task-loop",
            not self.dirty,
        )


class StubApprovals:
    def __init__(self, *, authorized: bool = True, completed: bool = True) -> None:
        self.authorized = authorized
        self.completed = completed

    def assess(
        self, repository: Path, snapshot: GitSnapshot, workstream_id: str, task_id: str
    ) -> TaskAuthorization:
        return TaskAuthorization(
            workstream_id=workstream_id,
            task_id=task_id,
            requirements_approved=True,
            implementation_authorized=self.authorized,
            verified_dependencies=frozenset({"MVP01-T01"}) if self.completed else frozenset(),
            repository=repository.resolve(),
            source_commit=snapshot.head,
            source_branch=snapshot.branch,
        )


def make_fixture(root: Path) -> Path:
    spec = root / SPEC_PATH
    spec.parent.mkdir(parents=True, exist_ok=True)
    state_dir = root / "docs/specs"
    shutil.copy2(ROOT / "docs/specs/state.schema.json", state_dir / "state.schema.json")
    state = {
        "schemaVersion": 1,
        "mode": "SINGLE",
        "selectedWorkstreamId": WORKSTREAM,
        "workstreams": [
            {
                "id": WORKSTREAM,
                "specPath": SPEC_PATH,
                "stageId": "MVP-01",
                "phase": "READY_FOR_IMPLEMENTATION",
            }
        ],
        "featureAcceptances": [],
        "selectedTaskId": TASK_ID,
    }
    (state_dir / "STATE.json").write_text(json.dumps(state), encoding="utf-8")
    spec.write_text(
        "---\n"
        "type: Specification\n"
        "title: Example Sub-spec\n"
        "description: Minimal normative task example.\n"
        "---\n"
        "# Example Sub-spec\n"
        "- **Stage:** `MVP-01`.\n"
        "- **Workstream:** `mvp-01-task-loop`.\n"
        "- **Status:** APPROVED.\n"
        "- **Requirements approval:** APPROVED.\n"
        "- **Implementation authorization:** GRANTED for `MVP01-T02`.\n"
        "| [MVP01-T01](#mvp01-t01) | `GEN_CODE` | `CODE` | `DEVELOP` "
        "| [Plan](task_impl_plan_01_fixture.md) | None | DRAFT |\n"
        "| [MVP01-T02](#mvp01-t02) | `GEN_CODE` | `CODE` | `DEVELOP` "
        f"| [Plan]({PLAN_NAME}) | MVP01-T01 | APPROVED |\n"
        "### MVP01-T01\n"
        "**Task:** Prior fixture · **type:** `GEN_CODE` · **area:** `CODE` · "
        "**rtype:** `DEVELOP` · **Status:** DRAFT.\n"
        "**Dependencies:** None. · **Advisory plan:** [Plan](task_impl_plan_01_fixture.md).\n"
        "**Feature IDs:** `SDD.TASK_DISCOVERY`.\n"
        "### MVP01-T02\n"
        "**Task:** Discovery · **type:** `GEN_CODE` · **area:** `CODE` · "
        "**rtype:** `DEVELOP` · **Status:** APPROVED: selected.\n"
        "**Dependencies:** `MVP01-T01`. · **Requirements:** `MVP01-R01`. "
        f"· **Advisory plan:** [{PLAN_NAME}]({PLAN_NAME})\n"
        "**Feature IDs:** `SDD.TASK_DISCOVERY`.\n"
        "#### Required outcome\n"
        "Choose one task only.\n",
        encoding="utf-8",
    )
    (spec.parent / PLAN_NAME).write_text(
        "---\n"
        "type: GEN_CODE\n"
        "title: Example Plan\n"
        "description: Advisory plan for task T02.\n"
        "area: CODE\n"
        "runType: DEVELOP\n"
        "---\n"
        "# Example Plan\n"
        "- **Normative task:** [MVP01-T02](subspec.md#mvp01-t02).\n",
        encoding="utf-8",
    )
    return spec


class SddSelectionTests(TestCase):
    def test_checkpoint_schema_references_are_denied_before_resolution(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            make_fixture(root)
            schema_path = root / "docs/specs/state.schema.json"
            for reference in ("$ref", "$dynamicRef", "$recursiveRef"):
                with self.subTest(reference=reference):
                    schema_path.write_text(
                        json.dumps(
                            {"allOf": [{reference: "https://example.invalid/untrusted-schema"}]}
                        ),
                        encoding="utf-8",
                    )
                    with self.assertRaises(TaskSelectionError) as rejected:
                        TaskSelector(
                            StubApprovals(), StubGitReader(), source_reader=read_sdd_file
                        ).select(root)
                    self.assertEqual("STATE_SCHEMA_REFERENCE_DENIED", rejected.exception.code)

    def test_selected_task_maps_to_advisory_plan_and_git_head(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            make_fixture(root)
            git = StubGitReader()
            task = TaskSelector(StubApprovals(), git, source_reader=read_sdd_file).select(root)
            self.assertEqual(TASK_ID, task.task_id)
            self.assertEqual(WORKSTREAM, task.workstream_id)
            self.assertEqual(HEAD, task.base_commit)
            self.assertEqual(("MVP01-T01",), task.dependencies)
            self.assertEqual(("MVP01-R01",), task.requirements)
            self.assertEqual(("SDD.TASK_DISCOVERY",), task.feature_ids)
            self.assertEqual(root.resolve() / SPEC_PATH, task.subspec_path)
            self.assertEqual(
                root.resolve() / SPEC_PATH.replace("subspec.md", PLAN_NAME), task.plan_path
            )
            self.assertNotIn("### MVP01-T01", task.task_section)
            self.assertEqual(2, git.calls)

    def test_missing_or_wrong_plan_fails_closed(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            spec = make_fixture(root)
            (spec.parent / PLAN_NAME).unlink()
            with self.assertRaises(TaskSelectionError) as missing:
                TaskSelector(StubApprovals(), StubGitReader(), source_reader=read_sdd_file).select(
                    root
                )
            self.assertEqual("UNSAFE_PATH", missing.exception.code)
            (spec.parent / PLAN_NAME).write_text("invalid metadata\n", encoding="utf-8")
            with self.assertRaises(TaskSelectionError) as invalid:
                TaskSelector(StubApprovals(), StubGitReader(), source_reader=read_sdd_file).select(
                    root
                )
            self.assertEqual("DOCUMENT_INVALID", invalid.exception.code)

    def test_plan_classification_mismatch_fails_closed(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            spec = make_fixture(root)
            plan = spec.parent / PLAN_NAME
            original = plan.read_text(encoding="utf-8")
            for changed in (
                original.replace("type: GEN_CODE", "type: UPD_DOCS"),
                original.replace("area: CODE", "area: DOCS"),
                original.replace("runType: DEVELOP", "runType: ACCEPT"),
                original.replace("type: GEN_CODE", "type: UPD_DOCS").replace(
                    "area: CODE", "area: DOCS"
                ),
            ):
                with self.subTest(metadata=changed.split("\n---\n", 1)[0]):
                    plan.write_text(changed, encoding="utf-8")
                    with self.assertRaises(TaskSelectionError) as error:
                        TaskSelector(
                            StubApprovals(), StubGitReader(), source_reader=read_sdd_file
                        ).select(root)
                    self.assertEqual("PLAN_INVALID", error.exception.code)

    def test_plan_missing_execution_metadata_fails_closed(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            spec = make_fixture(root)
            plan = spec.parent / PLAN_NAME
            plan.write_text(
                plan.read_text(encoding="utf-8").replace("runType: DEVELOP\n", ""),
                encoding="utf-8",
            )
            with self.assertRaises(TaskSelectionError) as error:
                TaskSelector(StubApprovals(), StubGitReader(), source_reader=read_sdd_file).select(
                    root
                )
            self.assertEqual("DOCUMENT_INVALID", error.exception.code)

    def test_cross_scope_and_traversal_are_rejected(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            make_fixture(root)
            state_file = root / "docs/specs/STATE.json"
            state = json.loads(state_file.read_text(encoding="utf-8"))
            state["workstreams"][0]["specPath"] = "docs/specs/active/../../archive/subspec.md"
            state_file.write_text(json.dumps(state), encoding="utf-8")
            with self.assertRaises(TaskSelectionError) as invalid:
                TaskSelector(StubApprovals(), StubGitReader(), source_reader=read_sdd_file).select(
                    root
                )
            self.assertEqual("STATE_INVALID", invalid.exception.code)

    def test_symlinked_plan_is_rejected(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            spec = make_fixture(root)
            plan = spec.parent / PLAN_NAME
            plan.unlink()
            plan.symlink_to(root / "docs/specs/STATE.json")
            with self.assertRaises(TaskSelectionError) as invalid:
                TaskSelector(StubApprovals(), StubGitReader(), source_reader=read_sdd_file).select(
                    root
                )
            self.assertEqual("UNSAFE_PATH", invalid.exception.code)

    def test_design_phase_and_unapproved_task_cannot_execute(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            spec = make_fixture(root)
            spec.write_text(
                spec.read_text(encoding="utf-8")
                .replace("**Status:** APPROVED: selected.", "**Status:** DRAFT: not authorized.")
                .replace("| MVP01-T01 | APPROVED |", "| MVP01-T01 | DRAFT |"),
                encoding="utf-8",
            )
            with self.assertRaises(TaskSelectionError) as invalid:
                TaskSelector(StubApprovals(), StubGitReader(), source_reader=read_sdd_file).select(
                    root
                )
            self.assertEqual("TASK_UNAPPROVED", invalid.exception.code)
            make_fixture(root)
            state_file = root / "docs/specs/STATE.json"
            state = json.loads(state_file.read_text(encoding="utf-8"))
            state["workstreams"][0]["phase"] = "DESIGN"
            state_file.write_text(json.dumps(state), encoding="utf-8")
            with self.assertRaises(TaskSelectionError) as invalid:
                TaskSelector(StubApprovals(), StubGitReader(), source_reader=read_sdd_file).select(
                    root
                )
            self.assertEqual("TASK_NOT_READY", invalid.exception.code)

    def test_dependencies_must_have_verified_checkpoint(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            make_fixture(root)
            with self.assertRaises(TaskSelectionError) as invalid:
                TaskSelector(
                    StubApprovals(completed=False), StubGitReader(), source_reader=read_sdd_file
                ).select(root)
            self.assertEqual("DEPENDENCY_INCOMPLETE", invalid.exception.code)

    def test_explicit_authorization_is_required(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            make_fixture(root)
            with self.assertRaises(TaskSelectionError) as invalid:
                TaskSelector(
                    StubApprovals(authorized=False), StubGitReader(), source_reader=read_sdd_file
                ).select(root)
            self.assertEqual("TASK_UNAUTHORIZED", invalid.exception.code)

    def test_duplicate_task_heading_is_ambiguous(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            spec = make_fixture(root)
            spec.write_text(
                spec.read_text(encoding="utf-8") + "\n### MVP01-T02\n", encoding="utf-8"
            )
            with self.assertRaises(TaskSelectionError) as invalid:
                TaskSelector(StubApprovals(), StubGitReader(), source_reader=read_sdd_file).select(
                    root
                )
            self.assertEqual("TASK_AMBIGUOUS", invalid.exception.code)

    def test_dirty_or_changed_git_revision_is_rejected(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            make_fixture(root)
            with self.assertRaises(TaskSelectionError) as dirty:
                TaskSelector(
                    StubApprovals(), StubGitReader(dirty=True), source_reader=read_sdd_file
                ).select(root)
            self.assertEqual("GIT_DIRTY", dirty.exception.code)
            with self.assertRaises(TaskSelectionError) as drift:
                TaskSelector(
                    StubApprovals(), StubGitReader(drift=True), source_reader=read_sdd_file
                ).select(root)
            self.assertEqual("GIT_DRIFT", drift.exception.code)

    def test_local_git_reader_accepts_aliased_parent_directory(self) -> None:
        with TemporaryDirectory() as temporary:
            parent = Path(temporary) / "real"
            parent.mkdir()
            root = parent / "repo"
            root.mkdir()
            alias_parent = Path(temporary) / "alias"
            alias_parent.symlink_to(parent, target_is_directory=True)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "README.md").write_text("fixture\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=root, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Fixture",
                    "-c",
                    "user.email=fixture@example.test",
                    "commit",
                    "-qm",
                    "fixture",
                ],
                cwd=root,
                check=True,
            )
            snapshot = LocalGitRevisionReader().inspect(alias_parent / "repo")
            self.assertTrue(snapshot.clean)
            self.assertEqual(40, len(snapshot.head))

    def test_local_git_reader_rejects_non_repository(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaises(TaskSelectionError) as invalid:
                LocalGitRevisionReader().inspect(root)
            self.assertEqual("GIT_UNAVAILABLE", invalid.exception.code)

    def test_local_git_reader_observes_real_checkout(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "README.md").write_text("fixture\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=root, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Fixture",
                    "-c",
                    "user.email=fixture@example.test",
                    "commit",
                    "-qm",
                    "fixture",
                ],
                cwd=root,
                check=True,
            )
            snapshot = LocalGitRevisionReader().inspect(root)
            self.assertEqual(40, len(snapshot.head))
            self.assertTrue(snapshot.clean)
            (root / "README.md").write_text("changed\n", encoding="utf-8")
            self.assertFalse(LocalGitRevisionReader().inspect(root).clean)
