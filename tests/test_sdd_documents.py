"""Specification checkpoint, task-plan pairing, and archive consistency checks."""

import json
import re
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs/specs"
SCOPE = SPEC / "active/task-execution-loop"
TASK_ID_PATTERN = re.compile(r"MVP01-T[0-9]{2}")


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
            self.assertTrue((path.parent / "implementation_plan.md").is_file())

    def test_draft_documents_do_not_claim_authorization(self) -> None:
        for path in [
            SPEC / "umbrella_spec_sddorchestrator.md",
            SCOPE / "subspec.md",
            SCOPE / "implementation_plan.md",
        ]:
            self.assertIn("DRAFT", path.read_text(encoding="utf-8"))
        self.assertIn("NOT GRANTED", (SPEC / "README.md").read_text(encoding="utf-8"))

    def test_task_requirements_have_exactly_one_matching_plan(self) -> None:
        tasks = sorted((SCOPE / "tasks").glob("task-*.md"))
        plans = sorted((SCOPE / "implementation_plans").glob("task-*.md"))
        self.assertEqual(10, len(tasks))
        self.assertEqual({path.name for path in tasks}, {path.name for path in plans})
        for task in tasks:
            plan = SCOPE / "implementation_plans" / task.name
            body = task.read_text(encoding="utf-8")
            plan_body = plan.read_text(encoding="utf-8")
            task_id = TASK_ID_PATTERN.search(body)
            self.assertIsNotNone(task_id, task.name)
            assert task_id is not None
            self.assertIn(task_id.group(), plan_body)
            self.assertIn("DRAFT", body)
            self.assertIn("DRAFT", plan_body)
            self.assertIn(f"implementation_plans/{task.name}", body)
            self.assertIn(f"tasks/{task.name}", plan_body)

    def test_task_index_links_refer_to_present_pairs(self) -> None:
        spec = (SCOPE / "subspec.md").read_text(encoding="utf-8")
        for path in sorted((SCOPE / "tasks").glob("task-*.md")):
            self.assertIn(f"tasks/{path.name}", spec)
            self.assertIn(f"implementation_plans/{path.name}", spec)

    def test_cross_reference_has_no_unapproved_feature_entries(self) -> None:
        self.assertEqual(
            "schema_version: 2\nfeatures: []\n",
            (SPEC / "feature-cross-ref.yaml").read_text(encoding="utf-8"),
        )

    def test_history_preserves_superseded_draft(self) -> None:
        archive = SPEC / "archive"
        self.assertTrue((archive / "engineering-history.md").is_file())
        prior = archive / "superseded/2026-11-18-task-execution-loop"
        self.assertTrue((prior / "subspec.md").is_file())
        self.assertTrue((prior / "implementation_plan.md").is_file())

    def test_schemas_validate_checkpoint_when_jsonschema_is_installed(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("Optional jsonschema dependency unavailable")
        state = json.loads((SPEC / "STATE.json").read_text(encoding="utf-8"))
        schema = json.loads((SPEC / "state.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(state, schema)
        # A legacy workstream pointer must fail validation under the new layout.
        invalid = json.loads(json.dumps(state))
        invalid["workstreams"][0]["specPath"] = (
            "docs/specs/active/subspecs/subspec-01-task-execution-loop.md"
        )
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(invalid, schema)
        selected = json.loads(json.dumps(state))
        selected["selectedTaskPath"] = (
            "docs/specs/active/task-execution-loop/tasks/task-01-cli-feasibility.md"
        )
        jsonschema.validate(selected, schema)
