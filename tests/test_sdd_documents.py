"""Draft checkpoint and document-link consistency checks."""

import json
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs/specs"


class SddDocumentTests(TestCase):
    def test_checkpoint_remains_in_design_without_accepted_features(self) -> None:
        state = json.loads((SPEC / "STATE.json").read_text(encoding="utf-8"))
        self.assertEqual("DESIGN", state["workstreams"][0]["phase"])
        self.assertEqual([], state["featureAcceptances"])
        self.assertNotIn("selectedTaskPath", state)
        self.assertEqual(state["selectedWorkstreamId"], state["workstreams"][0]["id"])
        for workstream in state["workstreams"]:
            self.assertTrue((ROOT / workstream["specPath"]).is_file())
            self.assertTrue(
                (ROOT / workstream["specPath"].replace(".md", "_implementation_plan.md")).is_file()
            )

    def test_draft_documents_do_not_claim_authorization(self) -> None:
        for path in [
            SPEC / "umbrella_spec_sddorchestrator.md",
            SPEC / "active/subspecs/subspec-01-task-execution-loop.md",
            SPEC / "active/subspecs/subspec-01-task-execution-loop_implementation_plan.md",
        ]:
            content = path.read_text(encoding="utf-8")
            self.assertIn("DRAFT", content)
        self.assertIn(
            "NOT GRANTED", (SPEC / "README.md").read_text(encoding="utf-8")
        )

    def test_cross_reference_has_no_unapproved_feature_entries(self) -> None:
        self.assertEqual(
            "schema_version: 2\nfeatures: []\n",
            (SPEC / "feature-cross-ref.yaml").read_text(encoding="utf-8"),
        )

    def test_schemas_validate_checkpoint_when_jsonschema_is_installed(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("Optional jsonschema dependency unavailable")
        state = json.loads((SPEC / "STATE.json").read_text(encoding="utf-8"))
        schema = json.loads((SPEC / "state.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(state, schema)
