"""Check minimal document headers and plan execution metadata."""

import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import yaml

ROOT = Path(__file__).resolve().parents[1]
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
                    re.fullmatch(r"task_impl_plan_[0-9]{2}_[a-z0-9_]+\.md", path.name) is not None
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
