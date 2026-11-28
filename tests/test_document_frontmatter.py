"""Check minimal document headers and plan execution metadata."""

import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "docs/specs/active/task-execution-loop"
PLAN_ROOTS = {ROOT / "docs/specs/active", ROOT / "docs/specs/planned"}
FIELDS = {"type", "title", "description"}
PLAN_FIELDS = FIELDS | {"area", "runType"}
IGNORED_DIRECTORIES = {
    ".apatch",
    ".git",
    ".venv",
    "build",
    "dist",
    ".sddorchestrator-runtime",
    ".sddo",
}


def source_markdown_paths(root: Path) -> list[Path]:
    """List repository Markdown without external tool backups or runtime data."""
    return [
        path
        for path in root.rglob("*.md")
        if not any(part in IGNORED_DIRECTORIES for part in path.relative_to(root).parts)
    ]


class DocumentFrontmatterTests(TestCase):
    def test_documents_have_minimal_headers_and_plans_have_execution_fields(self) -> None:
        for path in source_markdown_paths(ROOT):
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                text = path.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("---\n"))
                header, body = text[4:].split("\n---\n", 1)
                metadata = yaml.safe_load(header)
                self.assertIsInstance(metadata, dict)
                is_plan = (
                    path.parent.parent in PLAN_ROOTS
                    and re.fullmatch(r"task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md", path.name)
                    is not None
                )
                expected = PLAN_FIELDS if is_plan else FIELDS
                self.assertEqual(expected, set(metadata))
                for field in expected:
                    self.assertIsInstance(metadata[field], str)
                    self.assertTrue(metadata[field].strip())
                heading = next(
                    line[2:].strip() for line in body.splitlines() if line.startswith("# ")
                )
                self.assertEqual(heading, metadata["title"])

    def test_external_apatch_backups_are_not_source_documents(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "docs/specs/active/task-execution-loop/task_impl_plan_04.md"
            backup = root / ".apatch/backups/overlap-fixture/docs/specs/task_impl_plan_04.md"
            runtime = root / ".sddorchestrator-runtime/task.md"
            batch_runtime = root / ".sddo/task.md"
            for path in (source, backup, runtime, batch_runtime):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("fixture", encoding="utf-8")
            self.assertEqual([source], source_markdown_paths(root))

    def test_task_plan_classification_matches_subspec(self) -> None:
        subspec = (SCOPE / "subspec.md").read_text(encoding="utf-8")
        plans = sorted(SCOPE.glob("task_impl_plan_*.md"))
        self.assertEqual(11, len(plans))
        for index, plan in enumerate(plans, 1):
            with self.subTest(path=plan.name):
                task_id = f"MVP01-T{index:02d}"
                plan_text = plan.read_text(encoding="utf-8")
                metadata = yaml.safe_load(plan_text[4:].split("\n---\n", 1)[0])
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
                self.assertEqual(
                    (task_type, area, run_type),
                    (metadata["type"], metadata["area"], metadata["runType"]),
                )
