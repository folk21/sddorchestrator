"""Context-specific read scope and target layout policy."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from sddorchestrator.mo_context.api import ContextError
from sddorchestrator.mo_project.api import (
    SOURCE_ROOTS,
    ProjectPathError,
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


TARGET_LAYOUT_PATH = "docs/specs/project-layout.json"
_PACKAGE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*\Z")


@dataclass(frozen=True)
class TargetLayout:
    """A target may narrow existing source roots and declare its Python module map."""

    source_roots: frozenset[str] = SOURCE_ROOTS
    module_root: str | None = None
    import_package: str | None = None


def target_layout(source: PinnedSource) -> TargetLayout:
    if not source.has(TARGET_LAYOUT_PATH):
        return TargetLayout()

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ContextError("TARGET_LAYOUT_INVALID")
            result[key] = value
        return result

    text = source.read(TARGET_LAYOUT_PATH, 4096)
    try:
        raw: object = json.loads(text, object_pairs_hook=unique)
    except json.JSONDecodeError as exc:
        raise ContextError("TARGET_LAYOUT_INVALID") from exc
    if not isinstance(raw, dict):
        raise ContextError("TARGET_LAYOUT_INVALID")
    data = cast(dict[str, object], raw)
    if set(data) != {"source_roots", "module_root", "import_package"}:
        raise ContextError("TARGET_LAYOUT_INVALID")
    roots = data["source_roots"]
    module = data["module_root"]
    package = data["import_package"]
    if not isinstance(roots, list) or not isinstance(module, str) or not isinstance(package, str):
        raise ContextError("TARGET_LAYOUT_INVALID")
    values = cast(list[object], roots)
    if not values or any(
        not isinstance(value, str) or value not in SOURCE_ROOTS for value in values
    ):
        raise ContextError("TARGET_LAYOUT_INVALID")
    root_set = frozenset(cast(str, value) for value in values)
    if (
        len(root_set) != len(values)
        or relative_path(module).parts[0] not in root_set
        or not _PACKAGE.fullmatch(package)
    ):
        raise ContextError("TARGET_LAYOUT_INVALID")
    return TargetLayout(root_set, module, package)
