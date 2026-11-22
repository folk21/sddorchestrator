"""Composition root for the bootstrap CLI."""

from collections.abc import Sequence
from pathlib import Path

from sddorchestrator.mo_cli.runner import CliRunner
from sddorchestrator.mo_logging.stderr import StderrJsonSink
from sddorchestrator.mo_orchestration.api import ContextPreparationProtocol
from sddorchestrator.mo_project.inspector import ProjectInspector


def _context_service(repository: Path, approval_file: Path) -> ContextPreparationProtocol:
    """Wire a trusted read-only selector lazily; doctor needs no SDD dependencies."""
    from sddorchestrator.mo_context.builder import ContextBuilder
    from sddorchestrator.mo_context.exporter import ManualContextExporter
    from sddorchestrator.mo_orchestration.approval import OperatorApprovalFile
    from sddorchestrator.mo_orchestration.runner import TaskContextService
    from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader, TaskSelector

    git = LocalGitRevisionReader()
    approvals = OperatorApprovalFile(repository, approval_file, git)
    return TaskContextService(
        TaskSelector(approvals, git), ContextBuilder(git), ManualContextExporter()
    )


def main(argv: Sequence[str] | None = None) -> int:
    runner = CliRunner(
        inspector=ProjectInspector(),
        events=StderrJsonSink(),
        context_factory=_context_service,
    )
    return runner.run(argv)
