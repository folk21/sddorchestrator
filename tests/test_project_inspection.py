"""Project inspection behavior, including negative paths."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_project.inspector import ProjectInspector


class ProjectInspectionTests(TestCase):
    def test_complete_scaffold_can_be_inspected_without_a_git_checkout(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            for relative in (
                "README.md",
                "AGENTS.md",
                "pyproject.toml",
                "docs/specs/umbrella_spec_sddorchestrator.md",
                "docs/specs/STATE.json",
            ):
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("placeholder", encoding="utf-8")
            report = ProjectInspector().inspect(root)
            self.assertTrue(report.ok)
            self.assertFalse(
                next(item for item in report.checks if item.name == "git_checkout").passed
            )

    def test_missing_required_file_causes_failure(self) -> None:
        with TemporaryDirectory() as temporary:
            report = ProjectInspector().inspect(Path(temporary))
            self.assertFalse(report.ok)
            self.assertIn(
                "readme", {item.name for item in report.checks if item.required and not item.passed}
            )

    def test_missing_directory_is_reported_without_crashing(self) -> None:
        with TemporaryDirectory() as temporary:
            report = ProjectInspector().inspect(Path(temporary) / "missing")
            self.assertFalse(report.ok)
            self.assertEqual("repository_directory", report.checks[0].name)
