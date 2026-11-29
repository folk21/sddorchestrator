"""Bootstrap CLI implementation."""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict
from pathlib import Path

from sddorchestrator import __version__
from sddorchestrator.mo_cli.api import BatchCliServiceProtocol
from sddorchestrator.mo_cli.batch import run_batch_cli
from sddorchestrator.mo_context.api import ContextError
from sddorchestrator.mo_logging.api import EventSinkProtocol, LogEvent
from sddorchestrator.mo_orchestration.api import (
    ContextPreparationProtocol,
    LoopError,
    TaskContextScope,
)
from sddorchestrator.mo_project.api import ProjectInspectorProtocol
from sddorchestrator.mo_sdd.api import TaskSelectionError


class CliRunner:
    def __init__(
        self,
        inspector: ProjectInspectorProtocol,
        events: EventSinkProtocol,
        context_factory: Callable[[Path, Path], ContextPreparationProtocol] | None = None,
        batch_service: BatchCliServiceProtocol | None = None,
    ) -> None:
        self._inspector = inspector
        self._events = events
        self._context_factory = context_factory
        self._batch_service = batch_service

    def run(self, argv: Sequence[str] | None = None) -> int:
        arguments = tuple(sys.argv[1:] if argv is None else argv)
        if arguments and ("=" in arguments[0] and not arguments[0].startswith("-")):
            return run_batch_cli(arguments, self._batch_service, self._events)
        parser = argparse.ArgumentParser(
            prog="sddorchestrator",
            epilog="Batch syntax: sddo action=impl-tasks iterations=4 retryOnFail=2 "
            "executor=codex workModel=luna retryModel=sol [mode=preview] or "
            "sddo action=impl-tasks mode=status sessionId=ID",
        )
        parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
        commands = parser.add_subparsers(dest="command", required=True)
        doctor = commands.add_parser("doctor", help="Inspect a local project scaffold")
        doctor.add_argument("root", nargs="?", type=Path, default=Path.cwd())
        doctor.add_argument("--json", action="store_true", dest="json_output")
        context = commands.add_parser("context", help="Prepare an authorized context snapshot")
        operations = context.add_subparsers(dest="context_command", required=True)
        export = operations.add_parser("export", help="Export a bounded manual UTF-8 snapshot")
        export.add_argument("root", type=Path)
        export.add_argument("destination", type=Path)
        export.add_argument("--authorization-file", type=Path, required=True)
        export.add_argument("--owner", action="append", default=[])
        export.add_argument("--dependency", action="append", default=[])
        export.add_argument("--focused-test", action="append", default=[])
        export.add_argument("--change-path", action="append", default=[])
        export.add_argument("--no-feature-discovery", action="store_true")
        args = parser.parse_args(arguments)
        if args.command == "context":
            if self._context_factory is None:
                print("BLOCKED: CONTEXT_SERVICE_UNAVAILABLE")
                return 2
            scope = TaskContextScope(
                owning_modules=tuple(args.owner),
                dependency_modules=tuple(args.dependency),
                focused_tests=tuple(args.focused_test),
                change_paths=tuple(args.change_path),
                discover_feature_owners=not args.no_feature_discovery,
            )
            try:
                service = self._context_factory(args.root, args.authorization_file)
                result = service.export(args.root, scope, args.destination)
            except (TaskSelectionError, ContextError, LoopError) as exc:
                self._events.emit(
                    LogEvent(event="context_export", outcome="blocked", scope="local")
                )
                print(f"BLOCKED: {exc.code}")
                return 2
            self._events.emit(LogEvent(event="context_export", outcome="ok", scope="local"))
            print(f"Context exported: {result}")
            return 0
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
