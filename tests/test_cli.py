"""In-process CLI contract tests."""

import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.m_cli.runner import CliRunner
from sddorchestrator.m_logging.api import LogEvent
from sddorchestrator.m_project.inspector import ProjectInspector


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
