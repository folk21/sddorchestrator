"""Composition root for the bootstrap CLI."""

from collections.abc import Sequence
from pathlib import Path

from sddorchestrator.m_cli.runner import CliRunner
from sddorchestrator.m_logging.stderr import StderrJsonSink
from sddorchestrator.m_orchestration.api import ContextPreparationProtocol
from sddorchestrator.m_project.inspector import ProjectInspector


def _context_service(repository: Path, approval_file: Path) -> ContextPreparationProtocol:
    """Wire a trusted read-only selector lazily; doctor needs no SDD dependencies."""
    from sddorchestrator.m_context.builder import ContextBuilder
    from sddorchestrator.m_context.exporter import ManualContextExporter
    from sddorchestrator.m_orchestration.approval import OperatorApprovalFile
    from sddorchestrator.m_orchestration.runner import TaskContextService
    from sddorchestrator.m_sdd.selection import LocalGitRevisionReader, TaskSelector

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
