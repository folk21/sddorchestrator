"""Check minimal Markdown headers and sub-spec-owned task metadata."""

import re
from pathlib import Path
from unittest import TestCase

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "docs/specs/active/task-execution-loop"
FIELDS = {"type", "title", "description"}


class DocumentFrontmatterTests(TestCase):
    def test_all_markdown_has_only_three_metadata_fields(self) -> None:
        for path in ROOT.rglob("*.md"):
            if any(part in {".venv", ".git", "build", "dist"} for part in path.parts):
                continue
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("---\n"))
                header, body = text[4:].split("\n---\n", 1)
                metadata = yaml.safe_load(header)
                self.assertIsInstance(metadata, dict)
                self.assertEqual(FIELDS, set(metadata))
                for field in FIELDS:
                    self.assertIsInstance(metadata[field], str)
                    self.assertTrue(metadata[field].strip())
                heading = next(
                    line[2:].strip() for line in body.splitlines() if line.startswith("# ")
                )
                self.assertEqual(heading, metadata["title"])

    def test_task_identity_and_classification_live_in_subspec(self) -> None:
        subspec = (SCOPE / "subspec.md").read_text(encoding="utf-8")
        plans = sorted(SCOPE.glob("task_impl_plan_*.md"))
        self.assertEqual(11, len(plans))
        for index, plan in enumerate(plans, 1):
            with self.subTest(path=plan.name):
                task_id = f"MVP01-T{index:02d}"
                plan_text = plan.read_text(encoding="utf-8")
                self.assertIn(f"(subspec.md#{task_id.lower()})", plan_text)
                self.assertIn(f"[Plan]({plan.name})", subspec)
                match = re.search(rf"(?ms)^### {task_id}\s*\n(.*?)(?=^### |^## |\Z)", subspec)
                self.assertIsNotNone(match)
                assert match is not None
                task_section = match.group(1)
                self.assertIn("**Feature IDs:** `", task_section)
                if index < 10:
                    task_type, area, run_type = "GEN_CODE", "CODE", "DEVELOP"
                elif index == 10:
                    task_type, area, run_type = "UPD_DOCS", "DOCS", "DEVELOP"
                else:
                    task_type, area, run_type = "GEN_TESTS", "E2E_TESTS", "ACCEPT"
                self.assertIn(f"**type:** `{task_type}`", task_section)
                self.assertIn(f"**area:** `{area}`", task_section)
                self.assertIn(f"**rtype:** `{run_type}`", task_section)
