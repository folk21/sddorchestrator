"""Composition root for the bootstrap CLI."""

from collections.abc import Sequence

from sddorchestrator.m_cli.runner import CliRunner
from sddorchestrator.m_logging.stderr import StderrJsonSink
from sddorchestrator.m_project.inspector import ProjectInspector


def main(argv: Sequence[str] | None = None) -> int:
    runner = CliRunner(inspector=ProjectInspector(), events=StderrJsonSink())
    return runner.run(argv)
