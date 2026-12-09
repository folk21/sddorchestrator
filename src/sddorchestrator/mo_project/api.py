"""Public project-inspection types and protocol."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from sddorchestrator.mo_project.paths import (
    SOURCE_ROOTS as SOURCE_ROOTS,
)
from sddorchestrator.mo_project.paths import (
    SOURCE_SUFFIXES as SOURCE_SUFFIXES,
)
from sddorchestrator.mo_project.paths import (
    TARGET_LAYOUT_PATH as TARGET_LAYOUT_PATH,
)
from sddorchestrator.mo_project.paths import (
    ProjectPathError as ProjectPathError,
)
from sddorchestrator.mo_project.paths import (
    TargetLayout as TargetLayout,
)
from sddorchestrator.mo_project.paths import (
    check_path_set as check_path_set,
)
from sddorchestrator.mo_project.paths import (
    check_path_spelling as check_path_spelling,
)
from sddorchestrator.mo_project.paths import (
    parse_target_layout as parse_target_layout,
)
from sddorchestrator.mo_project.paths import (
    path_identity as path_identity,
)
from sddorchestrator.mo_project.paths import (
    validate_read_path as validate_read_path,
)
from sddorchestrator.mo_project.paths import (
    validate_write_path as validate_write_path,
)
from sddorchestrator.mo_project.source import (
    GIT_EXECUTABLE_MODE as GIT_EXECUTABLE_MODE,
)
from sddorchestrator.mo_project.source import (
    GIT_REGULAR_MODES as GIT_REGULAR_MODES,
)
from sddorchestrator.mo_project.source import PinnedSource as PinnedSource
from sddorchestrator.mo_project.source import safe_resolve as safe_resolve


@dataclass(frozen=True)
class ProjectCheck:
    name: str
    passed: bool
    required: bool
    detail: str


@dataclass(frozen=True)
class ProjectReport:
    root: Path
    checks: tuple[ProjectCheck, ...]

    @property
    def ok(self) -> bool:
        return all(item.passed for item in self.checks if item.required)


class ProjectInspectorProtocol(Protocol):
    """Inspect a local repository scaffold without changing it."""

    def inspect(self, root: Path) -> ProjectReport: ...
