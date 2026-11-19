"""Bootstrap CLI implementation."""

import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from sddorchestrator import __version__
from sddorchestrator.m_logging.api import EventSinkProtocol, LogEvent
from sddorchestrator.m_project.api import ProjectInspectorProtocol


class CliRunner:
    def __init__(self, inspector: ProjectInspectorProtocol, events: EventSinkProtocol) -> None:
        self._inspector = inspector
        self._events = events

    def run(self, argv: Sequence[str] | None = None) -> int:
        parser = argparse.ArgumentParser(prog="sddorchestrator")
        parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
        commands = parser.add_subparsers(dest="command", required=True)
        doctor = commands.add_parser("doctor", help="Inspect a local project scaffold")
        doctor.add_argument("root", nargs="?", type=Path, default=Path.cwd())
        doctor.add_argument("--json", action="store_true", dest="json_output")
        args = parser.parse_args(argv)
        if args.command != "doctor":
            parser.error("Unsupported command")

        report = self._inspector.inspect(args.root)
        outcome = "ok" if report.ok else "failed"
        self._events.emit(LogEvent(event="project_doctor", outcome=outcome, scope="local"))
        if args.json_output:
            print(
                json.dumps(
                    {
                        "root": str(report.root),
                        "ok": report.ok,
                        "checks": [asdict(item) for item in report.checks],
                    },
                    sort_keys=True,
                )
            )
        else:
            print(f"Project: {report.root}")
            for item in report.checks:
                label = "PASS" if item.passed else ("FAIL" if item.required else "INFO")
                print(f"{label:4} {item.name}: {item.detail}")
            print("Bootstrap scaffold: OK" if report.ok else "Bootstrap scaffold: INCOMPLETE")
        return 0 if report.ok else 2
