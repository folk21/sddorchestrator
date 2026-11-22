"""Structured stderr logging boundary."""

import json
from io import StringIO
from unittest import TestCase

from sddorchestrator.mo_logging.api import LogEvent
from sddorchestrator.mo_logging.stderr import StderrJsonSink


class EventLoggingTests(TestCase):
    def test_event_is_one_json_line(self) -> None:
        output = StringIO()
        StderrJsonSink(output).emit(LogEvent(event="doctor", outcome="ok", scope="local"))
        self.assertEqual(
            {"event": "doctor", "outcome": "ok", "scope": "local"},
            json.loads(output.getvalue()),
        )
        self.assertEqual(1, output.getvalue().count("\n"))
