"""In-process CLI contract tests."""

import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_cli.runner import CliRunner
from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_logging.api import LogEvent
from sddorchestrator.mo_orchestration.api import ContextPreparationProtocol, TaskContextScope
from sddorchestrator.mo_project.inspector import ProjectInspector


class RecordingEvents:
    def __init__(self) -> None:
        self.items: list[LogEvent] = []

    def emit(self, event: LogEvent) -> None:
        self.items.append(event)


class CliTests(TestCase):
    def test_json_doctor_is_machine_readable_on_failure(self) -> None:
        with TemporaryDirectory() as temporary:
            sink = RecordingEvents()
            out = StringIO()
            with redirect_stdout(out):
                exit_code = CliRunner(ProjectInspector(), sink).run(["doctor", temporary, "--json"])
            self.assertEqual(2, exit_code)
            parsed = json.loads(out.getvalue())
            self.assertFalse(parsed["ok"])
            self.assertEqual("project_doctor", sink.items[0].event)
            self.assertEqual("failed", sink.items[0].outcome)

    def test_doctor_accepts_repository_root(self) -> None:
        root = Path(__file__).resolve().parents[1]
        out = StringIO()
        with redirect_stdout(out):
            result = CliRunner(ProjectInspector(), RecordingEvents()).run(["doctor", str(root)])
        self.assertEqual(0, result)
        self.assertIn("Bootstrap scaffold: OK", out.getvalue())

    def test_context_export_requires_trusted_authorization(self) -> None:
        from sddorchestrator.mo_sdd.api import TaskSelectionError

        def denied(_root: Path, _approval: Path) -> ContextPreparationProtocol:
            raise TaskSelectionError("AUTHORIZATION_FILE_UNAVAILABLE")

        sink = RecordingEvents()
        with TemporaryDirectory() as temporary:
            destination = Path(temporary) / "manual.txt"
            output = StringIO()
            with redirect_stdout(output):
                result = CliRunner(ProjectInspector(), sink, denied).run(
                    [
                        "context",
                        "export",
                        temporary,
                        str(destination),
                        "--authorization-file",
                        str(Path(temporary) / "approval.json"),
                        "--owner",
                        "src/sample/mo_doc",
                    ]
                )
            self.assertEqual(2, result)
            self.assertFalse(destination.exists())
            self.assertIn("AUTHORIZATION_FILE_UNAVAILABLE", output.getvalue())
            self.assertEqual("blocked", sink.items[-1].outcome)

    def test_manual_export_cli_uses_injected_provider_free_service(self) -> None:
        class ExportOnly:
            def export(self, repository: Path, scope: TaskContextScope, destination: Path) -> Path:
                self_scope = scope
                if self_scope.owning_modules != ("src/sample/mo_doc",):
                    raise AssertionError("Wrong selected owner")
                destination.write_text("snapshot", encoding="utf-8")
                return destination

            def prepare(self, repository: Path, scope: TaskContextScope) -> ContextBundle:
                raise AssertionError("No separate source retrieval required")

        with TemporaryDirectory() as temporary:
            destination = Path(temporary) / "context.txt"
            output = StringIO()
            sink = RecordingEvents()
            with redirect_stdout(output):
                result = CliRunner(
                    ProjectInspector(), sink, lambda _root, _approval: ExportOnly()
                ).run(
                    [
                        "context",
                        "export",
                        temporary,
                        str(destination),
                        "--authorization-file",
                        str(Path(temporary) / "approval.json"),
                        "--owner",
                        "src/sample/mo_doc",
                        "--change-path",
                        "src/sample/mo_doc/api.py",
                    ]
                )
            self.assertEqual(0, result)
            self.assertEqual("snapshot", destination.read_text(encoding="utf-8"))
            self.assertIn("Context exported:", output.getvalue())
            self.assertEqual("ok", sink.items[-1].outcome)
