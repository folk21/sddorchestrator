"""Regression fixtures for trusted batch task metadata and eligibility."""

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_sdd.api import (
    BatchTaskAuthorization,
    BatchTaskProgress,
    GitSnapshot,
    TaskSelectionError,
)
from sddorchestrator.mo_sdd.batch import BatchTaskSelector
from sddorchestrator.mo_sdd.selection import read_sdd_file

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/specs/planned/batch-task-implementation"
HEAD = "a" * 40
BRANCH = "feature/test-checkout"
WORKSTREAM = "batch-task-implementation"
TARGET_BRANCH = "feature/batch-sdd-task-implementation"


class StubGitReader:
    def __init__(self) -> None:
        self.snapshot = GitSnapshot(HEAD, BRANCH, True)
        self.change_after_first = False
        self.calls = 0

    def inspect(self, repository: Path) -> GitSnapshot:
        self.calls += 1
        if self.change_after_first and self.calls > 1:
            return replace(self.snapshot, head="b" * 40)
        return self.snapshot


class StubAuthorization:
    def __init__(self, root: Path) -> None:
        self.decision = BatchTaskAuthorization(
            workstream_id=WORKSTREAM,
            source_commit=HEAD,
            source_branch=BRANCH,
            feature_branch=TARGET_BRANCH,
            permitted_task_ids=frozenset({"MVP02-BT-T01"}),
            allowed_operations=frozenset({"APL", "BRN", "FMT", "CHK", "CMT", "STS"}),
            max_iterations=4,
            max_retries=2,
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


class StubProgress:
    def __init__(self) -> None:
        self.result = BatchTaskProgress(frozenset())

    def inspect(self, repository: Path, workstream_id: str) -> BatchTaskProgress:
        return self.result


def fixture(root: Path) -> None:
    specdir = root / "docs/specs/active/batch-task-implementation"
    specdir.mkdir(parents=True)
    shutil.copy2(SOURCE / "subspec.md", specdir / "subspec.md")
    for plan in SOURCE.glob("task_impl_plan_*.md"):
        shutil.copy2(plan, specdir / plan.name)
    shutil.copy2(ROOT / "docs/specs/state.schema.json", root / "docs/specs/state.schema.json")
    (root / "docs/specs/STATE.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "mode": "SINGLE",
                "selectedWorkstreamId": WORKSTREAM,
                "workstreams": [
                    {
                        "id": WORKSTREAM,
                        "specPath": "docs/specs/active/batch-task-implementation/subspec.md",
                        "stageId": "MVP-02",
                        "phase": "READY_FOR_IMPLEMENTATION",
                    }
                ],
                "featureAcceptances": [],
                "selectedTaskId": "MVP02-BT-T01",
            }
        ),
        encoding="utf-8",
    )


class BatchTaskSelectionTests(TestCase):
    def setUp(self) -> None:
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        fixture(self.root)
        self.git = StubGitReader()
        self.authorization = StubAuthorization(self.root)
        self.progress = StubProgress()
        self.selector = BatchTaskSelector(
            self.authorization, self.progress, self.git, source_reader=read_sdd_file
        )

    def reject(self, code: str) -> None:
        with self.assertRaises(TaskSelectionError) as error:
            self.selector.select_next(self.root)
        self.assertEqual(code, error.exception.code)

    def edit_spec(self, old: str, new: str) -> None:
        path = self.root / "docs/specs/active/batch-task-implementation/subspec.md"
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new), encoding="utf-8")

    def test_batch_task_metadata_and_plan_match(self) -> None:
        result = self.selector.select_next(self.root)
        self.assertEqual("MVP02-BT-T01", result.task_id)
        self.assertEqual(TARGET_BRANCH, result.feature_branch)
        self.assertEqual(HEAD, result.source_commit)
        self.assertEqual((), result.dependencies)
        self.assertTrue(result.plan_path.name.startswith("task_impl_plan_01_"))
        self.assertEqual(
            "Add authorized batch task metadata and selection\n\n"
            "Parse trusted workstream branches and task commit messages, then resolve\n"
            "eligible tasks without treating operational progress as acceptance.",
            result.commit_message,
        )
        self.assertFalse(result.checkpoint_writes_authorized)
        self.assertEqual(2, self.git.calls)

    def test_reject_missing_or_model_overridden_handoff_metadata(self) -> None:
        self.edit_spec("- **Feature branch:**", "- **Proposed feature branch:**")
        self.reject("BATCH_BRANCH_INVALID")
        self.edit_spec("- **Proposed feature branch:**", "- **Feature branch:**")
        self.edit_spec("**Commit message:**", "**Model commit message:**")
        self.reject("BATCH_COMMIT_INVALID")

    def test_reject_bad_branch_and_untrusted_branch_override(self) -> None:
        self.edit_spec(TARGET_BRANCH, "feature/../unsafe")
        self.reject("BATCH_BRANCH_INVALID")
        self.edit_spec("feature/../unsafe", TARGET_BRANCH)
        self.authorization.decision = replace(
            self.authorization.decision, feature_branch="feature/model-supplied"
        )
        self.reject("BATCH_UNAUTHORIZED")

    def test_reject_unapproved_and_conflicting_operation_scope(self) -> None:
        self.authorization.decision = replace(
            self.authorization.decision, allowed_operations=frozenset({"MRG"})
        )
        self.reject("BATCH_UNAUTHORIZED")
        self.authorization.decision = replace(
            self.authorization.decision,
            allowed_operations=frozenset({"STS"}),
            implementation_authorized=False,
        )
        self.reject("BATCH_UNAUTHORIZED")

    def test_completed_t01_allows_separately_approved_t02(self) -> None:
        self.progress.result = BatchTaskProgress(frozenset({"MVP02-BT-T01"}))
        self.authorization.decision = replace(
            self.authorization.decision,
            permitted_task_ids=frozenset({"MVP02-BT-T01", "MVP02-BT-T02"}),
        )
        state_path = self.root / "docs/specs/STATE.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["selectedTaskId"] = "MVP02-BT-T02"
        state_path.write_text(json.dumps(state), encoding="utf-8")
        selected = self.selector.select_next(self.root)
        self.assertEqual("MVP02-BT-T02", selected.task_id)
        self.assertEqual(("MVP02-BT-T01",), selected.dependencies)

    def test_t03_offline_dependencies_exclude_live_execution_prerequisite(self) -> None:
        self.progress.result = BatchTaskProgress(frozenset({"MVP02-BT-T01", "MVP02-BT-T02"}))
        self.authorization.decision = replace(
            self.authorization.decision,
            permitted_task_ids=frozenset({"MVP02-BT-T01", "MVP02-BT-T02", "MVP02-BT-T03"}),
        )
        state_path = self.root / "docs/specs/STATE.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["selectedTaskId"] = "MVP02-BT-T03"
        state_path.write_text(json.dumps(state), encoding="utf-8")
        result = self.selector.select_next(self.root)
        self.assertEqual("MVP02-BT-T03", result.task_id)
        self.assertEqual(("MVP02-BT-T01",), result.dependencies)
        self.assertIn("**Live execution prerequisite:**", result.task_section)

    def test_interrupted_and_nonsequential_progress_block(self) -> None:
        self.progress.result = BatchTaskProgress(frozenset(), interrupted_task_id="MVP02-BT-T02")
        self.reject("BATCH_INTERRUPTED")
        self.progress.result = BatchTaskProgress(frozenset({"MVP02-BT-T02"}))
        self.reject("BATCH_PROGRESS_INVALID")

    def test_batch_authorization_cannot_rebind_to_another_repository(self) -> None:
        self.authorization.decision = replace(
            self.authorization.decision, repository=self.root.parent.resolve()
        )
        self.reject("BATCH_UNAUTHORIZED")

    def test_batch_authorization_and_sdd_checkpoint_are_independent(self) -> None:
        state_path = self.root / "docs/specs/STATE.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["selectedTaskId"] = "MVP02-BT-T02"
        state_path.write_text(json.dumps(state), encoding="utf-8")
        self.reject("BATCH_CHECKPOINT_MISMATCH")
        self.authorization.decision = replace(
            self.authorization.decision, checkpoint_writes_authorized=True
        )
        self.reject("BATCH_CHECKPOINT_MISMATCH")

    def test_unselected_workstream_and_draft_task_refuse(self) -> None:
        state_path = self.root / "docs/specs/STATE.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["workstreams"][0]["specPath"] = "docs/specs/active/other-workstream/subspec.md"
        state_path.write_text(json.dumps(state), encoding="utf-8")
        self.reject("UNSAFE_PATH")
        state["workstreams"][0]["specPath"] = (
            "docs/specs/active/batch-task-implementation/subspec.md"
        )
        state_path.write_text(json.dumps(state), encoding="utf-8")
        self.edit_spec(
            "| None | APPROVED |",
            "| None | DRAFT |",
        )
        self.edit_spec(
            "**Task:** SDD metadata, authorization and task eligibility · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED for implementation; acceptance pending.",
            "**Task:** SDD metadata, authorization and task eligibility · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT.",
        )
        self.reject("TASK_UNAPPROVED")

    def test_stale_git_and_dirty_repo_refuse(self) -> None:
        self.git.snapshot = replace(self.git.snapshot, clean=False)
        self.reject("GIT_DIRTY")
        self.git.snapshot = replace(self.git.snapshot, clean=True)
        self.git.calls = 0
        self.git.change_after_first = True
        self.reject("GIT_DRIFT")

    def test_no_source_or_checkpoint_write(self) -> None:
        state_path = self.root / "docs/specs/STATE.json"
        spec_path = self.root / "docs/specs/active/batch-task-implementation/subspec.md"
        before_state = state_path.read_bytes()
        before_spec = spec_path.read_bytes()
        self.selector.select_next(self.root)
        self.assertEqual(before_state, state_path.read_bytes())
        self.assertEqual(before_spec, spec_path.read_bytes())
