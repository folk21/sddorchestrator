"""Assert the one-subspec, advisory-plan, single-branch SDD document contract."""

import json
import re
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs/specs"
SCOPE = SPEC / "active/task-execution-loop"
TASK = re.compile(r"(?m)^### (MVP01-T[0-9]{2})\s*$")
PLAN = re.compile(r"^task_impl_plan_([0-9]{2})_([a-z0-9_]+)\.md$")


class SddDocumentTests(TestCase):
    def test_checkpoint_selects_one_normative_t01_without_acceptance(self) -> None:
        state = json.loads((SPEC / "STATE.json").read_text(encoding="utf-8"))
        self.assertEqual("READY_FOR_IMPLEMENTATION", state["workstreams"][0]["phase"])
        self.assertEqual("MVP01-T01", state["selectedTaskId"])
        self.assertNotIn("selectedTaskPath", state)
        self.assertEqual([], state["featureAcceptances"])
        self.assertEqual(state["selectedWorkstreamId"], state["workstreams"][0]["id"])
        selected_subspec = ROOT / state["workstreams"][0]["specPath"]
        self.assertEqual("subspec.md", selected_subspec.name)
        self.assertTrue(selected_subspec.is_file())
        self.assertIn("### MVP01-T01\n", selected_subspec.read_text(encoding="utf-8"))
        self.assertTrue(
            (selected_subspec.parent / "task_impl_plan_01_cli_feasibility.md").is_file()
        )

    def test_only_selected_t01_is_authorized(self) -> None:
        body = (SCOPE / "subspec.md").read_text(encoding="utf-8")
        self.assertIn("APPROVED", body)
        self.assertIn("MVP01-T01", body)
        self.assertIn("T02–T11", body)
        for number in range(2, 12):
            self.assertRegex(body, rf"(?s)### MVP01-T{number:02d}\n.*?DRAFT")

    def test_single_normative_spec_has_eleven_advisory_plans(self) -> None:
        body = (SCOPE / "subspec.md").read_text(encoding="utf-8")
        ids = TASK.findall(body)
        self.assertEqual([f"MVP01-T{number:02d}" for number in range(1, 12)], ids)
        self.assertFalse(list(SCOPE.glob("task_[0-9][0-9]_*.md")))
        self.assertFalse((SCOPE / "impl_plan.md").exists())
        plans = sorted(SCOPE.glob("task_impl_plan_*.md"))
        self.assertEqual(11, len(plans))
        for plan in plans:
            match = PLAN.fullmatch(plan.name)
            self.assertIsNotNone(match, plan.name)
            assert match is not None
            number, _ = match.groups()
            task_id = f"MVP01-T{number}"
            plan_text = plan.read_text(encoding="utf-8")
            self.assertIn(f"(subspec.md#{task_id.lower()})", plan_text)
            self.assertIn(f"({plan.name})", body)
            self.assertRegex(plan_text, r"(?mi)^#{2,3} (?:Deferred )?Test inventory")
        self.assertIn("`UPD_DOCS` | `DOCS` | `DEVELOP`", body)
        self.assertIn("`GEN_TESTS` | `E2E_TESTS` | `ACCEPT`", body)

    def test_develop_verification_policy_is_normative_not_duplicated(self) -> None:
        plans = sorted(SCOPE.glob("task_impl_plan_*.md"))
        normative = (SCOPE / "subspec.md").read_text(encoding="utf-8")
        self.assertIn("**Intermediate tasks (`DEVELOP`):**", normative)
        self.assertIn("**Final acceptance task:**", normative)
        self.assertIn("canonical `CHK`", normative)
        for plan in plans:
            text = plan.read_text(encoding="utf-8")
            self.assertNotIn("## Deferred execution rule", text)
            self.assertNotIn("- **Status:**", text)
            self.assertNotIn("- **Acceptance IDs:**", text)
        last = plans[-1].read_text(encoding="utf-8")
        self.assertIn("sh ./run-tests.sh", last)
        self.assertIn("apatch CHK", last)
        guidance = (SPEC / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("## Specification layers: WHAT versus HOW", guidance)
        self.assertIn("followup=true", guidance)
        self.assertIn("final clean feature HEAD", guidance)

    def test_historical_evidence_does_not_become_task_specification(self) -> None:
        guidance = (SPEC / "AGENTS.md").read_text(encoding="utf-8")
        history = (SPEC / "archive/engineering-history.md").read_text(encoding="utf-8")
        self.assertIn("Do **not** create standalone", guidance)
        self.assertIn("not part of routine worker context", guidance)
        self.assertIn("MVP-01 T11 local acceptance snapshot", history)
        self.assertIn("f9789b1ee2d73f68890e70d179746777640a3a709eac6c46018901e0ed29f819", history)
        documents = [SPEC / "README.md", *sorted(SCOPE.glob("task_impl_plan_*.md"))]
        for document in documents:
            with self.subTest(document=document.name):
                text = document.read_text(encoding="utf-8")
                self.assertNotIn("implementation_evidence.md", text)
                self.assertNotIn("acceptance_evidence.md", text)

    def test_executor_foundation_draft_has_matching_advisory_plans(self) -> None:
        draft = SPEC / "planned/executor-foundation"
        source = (draft / "subspec.md").read_text(encoding="utf-8")
        self.assertIn("**Requirements approval:** NOT GRANTED", source)
        self.assertIn("**Implementation authorization:** NOT GRANTED", source)
        self.assertIn("**Acceptance:** PENDING", source)
        self.assertNotIn("planned/executor-foundation", (SPEC / "STATE.json").read_text())
        plans = sorted(draft.glob("task_impl_plan_*.md"))
        self.assertEqual(5, len(plans))
        for index, plan in enumerate(plans, 1):
            with self.subTest(plan=plan.name):
                task_id = f"MVP02-EF-T{index:02d}"
                self.assertIn(f"### {task_id}\n", source)
                self.assertIn(f"[Plan]({plan.name})", source)
                plan_text = plan.read_text(encoding="utf-8")
                self.assertIn(f"(subspec.md#{task_id.lower()})", plan_text)
                self.assertIn("## Implementation design and file scope", plan_text)
                self.assertNotIn("**Status:** APPROVED", plan_text)

    def test_live_pilot_draft_has_matching_advisory_plans(self) -> None:
        draft = SPEC / "planned/codex-live-pilot"
        source = (draft / "subspec.md").read_text(encoding="utf-8")
        self.assertIn("**Requirements approval:** NOT GRANTED", source)
        self.assertIn("**Implementation authorization:** NOT GRANTED", source)
        self.assertIn("**Acceptance:** PENDING", source)
        self.assertNotIn("planned/codex-live-pilot", (SPEC / "STATE.json").read_text())
        self.assertNotIn("**Status:** APPROVED", source)
        self.assertFalse(list(draft.glob("task_[0-9][0-9]_*.md")))
        self.assertFalse((draft / "impl_plan.md").exists())
        plans = sorted(draft.glob("task_impl_plan_*.md"))
        self.assertEqual(5, len(plans))
        for index, plan in enumerate(plans, 1):
            with self.subTest(plan=plan.name):
                task_id = f"MVP02-LP-T{index:02d}"
                self.assertIn(f"### {task_id}\n", source)
                self.assertIn(f"[Plan]({plan.name})", source)
                plan_text = plan.read_text(encoding="utf-8")
                self.assertIn(f"(subspec.md#{task_id.lower()})", plan_text)
                self.assertIn("## Implementation design and file scope", plan_text)
                self.assertNotIn("**Status:** APPROVED", plan_text)

    def test_obsolete_folders_may_remain_empty(self) -> None:
        obsolete = (
            SCOPE / "tasks",
            SCOPE / "implementation_plans",
            SPEC / "active/subspecs",
            SPEC / "active/tasks",
            SPEC / "archive/superseded",
        )
        for directory in obsolete:
            self.assertFalse(directory.is_symlink(), directory)
            if directory.exists():
                self.assertTrue(directory.is_dir(), directory)
                remaining = [
                    path for path in directory.rglob("*") if path.is_symlink() or not path.is_dir()
                ]
                self.assertEqual([], remaining, f"Obsolete files remain in {directory}")
        self.assertTrue((SPEC / "archive/engineering-history.md").is_file())

    def test_schema_accepts_task_id_and_rejects_obsolete_task_path(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("Optional jsonschema dependency unavailable")
        state = json.loads((SPEC / "STATE.json").read_text(encoding="utf-8"))
        schema = json.loads((SPEC / "state.schema.json").read_text(encoding="utf-8"))
        jsonschema.validate(state, schema)
        changed = json.loads(json.dumps(state))
        changed["selectedTaskPath"] = (
            "docs/specs/active/task-execution-loop/task_01_cli_feasibility.md"
        )
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(changed, schema)
        changed.pop("selectedTaskPath")
        changed["selectedTaskId"] = "MVP01-T99"
        # The schema accepts safe IDs; the semantic validator must reject unknown sections.
        jsonschema.validate(changed, schema)
