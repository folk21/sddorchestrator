"""Check repository Markdown metadata and the task-plan ownership contract."""

from pathlib import Path
from unittest import TestCase

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "docs/specs/active/task-execution-loop"


class DocumentFrontmatterTests(TestCase):
    def test_all_markdown_has_metadata(self) -> None:
        for path in ROOT.rglob("*.md"):
            if any(part in {".venv", ".git", "build", "dist"} for part in path.parts):
                continue
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("---\n"))
                header, body = text[4:].split("\n---\n", 1)
                metadata = yaml.safe_load(header)
                self.assertIsInstance(metadata, dict)
                for field in ("type", "title", "description"):
                    self.assertIsInstance(metadata.get(field), str)
                    self.assertTrue(metadata[field].strip())
                heading = next(
                    line[2:].strip() for line in body.splitlines() if line.startswith("# ")
                )
                self.assertEqual(heading, metadata["title"])

    def test_task_plans_have_stable_owner_and_classification(self) -> None:
        plans = sorted(SCOPE.glob("task_impl_plan_*.md"))
        self.assertEqual(11, len(plans))
        for index, plan in enumerate(plans, 1):
            with self.subTest(path=plan.name):
                metadata = yaml.safe_load(
                    plan.read_text(encoding="utf-8").split("\n---\n", 1)[0][4:]
                )
                self.assertEqual("task_plan", metadata["document_role"])
                self.assertEqual("advisory", metadata["plan_status"])
                self.assertEqual("subspec.md", metadata["parent"])
                self.assertEqual(f"MVP01-T{index:02d}", metadata["task_id"])
                self.assertTrue(metadata["feature_ids"])
                if index < 10:
                    self.assertEqual(
                        ("GEN_CODE", "CODE", "DEVELOP"),
                        (metadata["task_type"], metadata["area"], metadata["rtype"]),
                    )
                elif index == 10:
                    self.assertEqual(
                        ("UPD_DOCS", "DOCS", "DEVELOP"),
                        (metadata["task_type"], metadata["area"], metadata["rtype"]),
                    )
                else:
                    self.assertEqual(
                        ("GEN_TESTS", "E2E_TESTS", "ACCEPT"),
                        (metadata["task_type"], metadata["area"], metadata["rtype"]),
                    )
