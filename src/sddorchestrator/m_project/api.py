"""Public project-inspection types and protocol."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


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
