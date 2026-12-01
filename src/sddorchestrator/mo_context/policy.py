"""Context-specific read scope and target layout policy."""

from __future__ import annotations

from pathlib import Path

from sddorchestrator.mo_context.api import ContextError
from sddorchestrator.mo_project.api import (
    TARGET_LAYOUT_PATH,
    ProjectPathError,
    TargetLayout,
    parse_target_layout,
    validate_read_path,
)
from sddorchestrator.mo_project.api import (
    PinnedSource as PinnedSource,
)
from sddorchestrator.mo_project.api import (
    safe_resolve as project_safe_resolve,
)


def relative_path(value: object) -> Path:
    try:
        return Path(validate_read_path(value))
    except ProjectPathError as exc:
        raise ContextError(exc.code) from exc


def safe_resolve(root: Path, name: str) -> Path:
    try:
        return project_safe_resolve(root, name)
    except ProjectPathError as exc:
        raise ContextError(exc.code) from exc


def target_layout(source: PinnedSource) -> TargetLayout:
    if not source.has(TARGET_LAYOUT_PATH):
        return TargetLayout()
    return parse_target_layout(source.read(TARGET_LAYOUT_PATH, 4096))
