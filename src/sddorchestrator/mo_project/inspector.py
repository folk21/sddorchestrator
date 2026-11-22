"""Read-only local scaffold inspection."""

import shutil
from pathlib import Path

from sddorchestrator.mo_project.api import ProjectCheck, ProjectReport


class ProjectInspector:
    """Report required documentation and optional external capabilities."""

    def inspect(self, root: Path) -> ProjectReport:
        resolved = root.expanduser().resolve()
        if not resolved.is_dir():
            return ProjectReport(
                root=resolved,
                checks=(ProjectCheck("repository_directory", False, True, "Directory not found"),),
            )

        required = (
            ("readme", "README.md"),
            ("agent_guidance", "AGENTS.md"),
            ("python_manifest", "pyproject.toml"),
            ("umbrella_spec", "docs/specs/umbrella_spec_sddorchestrator.md"),
            ("sdd_state", "docs/specs/STATE.json"),
        )
        findings = [
            ProjectCheck(name, (resolved / relative).is_file(), True, relative)
            for name, relative in required
        ]
        findings.append(ProjectCheck("git_checkout", (resolved / ".git").exists(), False, ".git"))
        for executable in ("git", "apatch", "codex"):
            location = shutil.which(executable)
            findings.append(
                ProjectCheck(
                    f"tool_{executable}", location is not None, False, location or "Not found"
                )
            )
        return ProjectReport(root=resolved, checks=tuple(findings))
