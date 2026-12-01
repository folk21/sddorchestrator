"""Public, provider-neutral contracts for task-scoped source context."""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from sddorchestrator.mo_project.api import (
    TARGET_LAYOUT_PATH,
    ProjectPathError,
    TargetLayout,
    parse_target_layout,
)
from sddorchestrator.mo_sdd.api import BatchSelectedTask, SelectedTask


class ContextError(ValueError):
    """A stable, non-sensitive failure reason for context preparation."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class ContextLimits:
    """Hard maximums; callers may only lower these values."""

    max_files: int = 48
    max_file_bytes: int = 65536
    max_total_bytes: int = 262144
    max_extra_rounds: int = 2


@dataclass(frozen=True)
class ContextRequest:
    """Explicit read selection, independently of the permitted change scope."""

    task: SelectedTask
    owning_modules: tuple[str, ...] = ()
    dependency_modules: tuple[str, ...] = ()
    focused_tests: tuple[str, ...] = ()
    extra_read_paths: tuple[str, ...] = ()
    extra_round: int = 0
    allowed_extra_paths: tuple[str, ...] = ()
    change_paths: tuple[str, ...] = ()
    discover_feature_owners: bool = True


@dataclass(frozen=True)
class ContextFile:
    """One exact source fragment with provenance and a verified content digest."""

    path: str
    reason: str
    sha256: str
    content: str


@dataclass(frozen=True)
class ContextBundle:
    """An immutable context, independent of a model transport or Git mutation."""

    repository: Path
    task_id: str
    base_commit: str
    branch: str
    area: str
    task_type: str
    run_type: str
    feature_ids: tuple[str, ...]
    files: tuple[ContextFile, ...]
    manifest_sha256: str
    byte_count: int
    change_paths: tuple[str, ...]


def context_layout(context: ContextBundle) -> tuple[TargetLayout, bytes | None]:
    """Return layout and exact evidence bytes from a trusted context bundle."""
    entries = tuple(item for item in context.files if item.path == TARGET_LAYOUT_PATH)
    if not entries:
        return TargetLayout(), None
    if len(entries) != 1:
        raise ContextError("TARGET_LAYOUT_INVALID")
    entry = entries[0]
    try:
        raw = entry.content.encode("utf-8")
        if entry.reason != "target-layout" or hashlib.sha256(raw).hexdigest() != entry.sha256:
            raise ContextError("TARGET_LAYOUT_INVALID")
        return parse_target_layout(entry.content), raw
    except (ProjectPathError, UnicodeError) as exc:
        raise ContextError("TARGET_LAYOUT_INVALID") from exc


class ContextBuilderProtocol(Protocol):
    """Build an authorized task's bounded context without modifying the checkout."""

    def build(self, repository: Path, request: ContextRequest) -> ContextBundle: ...


class ManualContextExporterProtocol(Protocol):
    """Render or explicitly export a provider-independent plain-text snapshot."""

    def render(self, bundle: ContextBundle) -> str: ...

    def export(self, bundle: ContextBundle, destination: Path) -> Path: ...


@dataclass(frozen=True)
class BatchContextExtension:
    """Untrusted additional-context names, resolved only through trusted allowlists."""

    requested_paths: tuple[str, ...] = ()
    requested_symbols: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True)
class BatchContextArchiveRequest:
    """Explicit module ownership, write scope and independently allowed reads."""

    task: "BatchSelectedTask"
    owning_modules: tuple[str, ...]
    focused_tests: tuple[str, ...] = ()
    change_paths: tuple[str, ...] = ()
    allowed_extra_paths: tuple[str, ...] = ()
    symbol_paths: tuple[tuple[str, str], ...] = ()
    extension: BatchContextExtension | None = None
    extra_round: int = 0
    previous: "BatchContextArchive | None" = None


@dataclass(frozen=True)
class BatchContextArchive:
    """Deterministic portable source archive; delivery requires a separate executor."""

    context: ContextBundle
    zip_bytes: bytes
    sha256: str
    manifest_sha256: str
    module_map_sha256: str | None
    dependency_mode: str
    extra_round: int


class BatchContextArchiveBuilderProtocol(Protocol):
    """Build a bounded, source-pinned read-only archive for one batch task."""

    def build(
        self, repository: Path, request: BatchContextArchiveRequest
    ) -> BatchContextArchive: ...
