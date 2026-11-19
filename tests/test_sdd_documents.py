"""Validate the flat task/plan format and authoritative SDD checkpoint."""

import json
import re
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs/specs"
SCOPE = SPEC / "active/task-execution-loop"
TASK_STEM = re.compile(r"^task_([0-9]{2})_([a-z0-9_]+)\.md$")


class SddDocumentTests(TestCase):
    def test_checkpoint_remains_in_design_without_accepted_features(self) -> None:
        state = json.loads((SPEC / "STATE.json").read_text(encoding="utf-8"))
        self.assertEqual("DESIGN", state["workstreams"][0]["phase"])
        self.assertEqual([], state["featureAcceptances"])
        self.assertNotIn("selectedTaskPath", state)
        self.assertEqual(state["selectedWorkstreamId"], state["workstreams"][0]["id"])
        for workstream in state["workstreams"]:
            path = ROOT / workstream["specPath"]
            self.assertTrue(path.is_file())
            self.assertEqual("subspec.md", path.name)
            self.assertTrue((path.parent / "impl_plan.md").is_file())

    def test_draft_documents_do_not_claim_authorization(self) -> None:
        for path in (
            SPEC / "umbrella_spec_sddorchestrator.md",
            SCOPE / "subspec.md",
            SCOPE / "impl_plan.md",
        ):
            self.assertIn("DRAFT", path.read_text(encoding="utf-8").upper())
        self.assertIn("NOT GRANTED", (SPEC / "README.md").read_text(encoding="utf-8"))

    def test_flat_task_requirements_have_exactly_one_matching_plan(self) -> None:
        tasks = sorted(SCOPE.glob("task_[0-9][0-9]_*.md"))
        plans = sorted(SCOPE.glob("task_impl_plan_[0-9][0-9]_*.md"))
        self.assertEqual(10, len(tasks))
        self.assertEqual(10, len(plans))
        task_suffixes = {task.name.removeprefix("task_") for task in tasks}
        plan_suffixes = {plan.name.removeprefix("task_impl_plan_") for plan in plans}
        self.assertEqual(task_suffixes, plan_suffixes)
        for task in tasks:
            match = TASK_STEM.fullmatch(task.name)
            self.assertIsNotNone(match, task.name)
            assert match is not None
            number, slug = match.groups()
            task_id = f"MVP01-T{number}"
            plan = SCOPE / f"task_impl_plan_{number}_{slug}.md"
            body = task.read_text(encoding="utf-8")
            plan_body = plan.read_text(encoding="utf-8")
            self.assertIn(task_id, body)
            self.assertIn(task_id, plan_body)
            self.assertIn("DRAFT", body)
            self.assertIn("DRAFT", plan_body)
            self.assertIn(f"task_impl_plan_{number}_{slug}.md", body)
            self.assertIn(task.name, plan_body)
            self.assertIn("## Acceptance oracles", body)
            self.assertIn("## Test inventory", plan_body)
            self.assertNotIn("## Test inventory", body)
            self.assertNotIn("## Required outcome", plan_body)

    def test_subspec_task_index_links_and_numbers_are_complete(self) -> None:
        doc = (SCOPE / "subspec.md").read_text(encoding="utf-8")
        self.assertIn("(impl_plan.md)", doc)
        for path in sorted(SCOPE.glob("task_[0-9][0-9]_*.md")):
            stem = path.name.removeprefix("task_")
            self.assertIn(f"({path.name})", doc)
            self.assertIn(f"(task_impl_plan_{stem})", doc)

    def test_obsolete_active_documents_and_premature_archive_files_absent(self) -> None:
        obsolete_directories = (
            SCOPE / "tasks",
            SCOPE / "implementation_plans",
            SPEC / "active/subspecs",
            SPEC / "active/tasks",
            SPEC / "archive/superseded",
        )
        for directory in obsolete_directories:
            self.assertFalse(directory.is_symlink(), directory)
            if directory.exists():
                self.assertTrue(directory.is_dir(), directory)
                # Git does not track empty directories left after file deletion.
                remaining = sorted(
                    path.relative_to(SPEC).as_posix()
                    for path in directory.rglob("*")
                    if path.is_symlink() or not path.is_dir()
                )
                self.assertEqual([], remaining, f"Obsolete files remain in {directory}")
        self.assertTrue((SPEC / "archive/engineering-history.md").is_file())

    def test_schemas_validate_selected_task_under_flat_layout(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("Optional jsonschema dependency unavailable")
        state = json.loads((SPEC / "STATE.json").read_text(encoding="utf-8"))
        schema = json.loads((SPEC / "state.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(state, schema)
        selected = json.loads(json.dumps(state))
        selected["selectedTaskPath"] = (
            "docs/specs/active/task-execution-loop/task_01_cli_feasibility.md"
        )
        jsonschema.validate(selected, schema)
        selected["selectedTaskPath"] = (
            "docs/specs/active/task-execution-loop/tasks/task-01-cli-feasibility.md"
        )
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(selected, schema)
