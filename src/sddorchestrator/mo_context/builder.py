"""Deterministic source selection for one externally authorized SDD task."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace
from pathlib import Path
from typing import cast

import yaml

from sddorchestrator.mo_context.api import (
    ContextBundle,
    ContextError,
    ContextFile,
    ContextLimits,
    ContextRequest,
)
from sddorchestrator.mo_context.policy import (
    PinnedSource,
    relative_path,
    safe_resolve,
    target_layout,
)
from sddorchestrator.mo_project.api import (
    SOURCE_SUFFIXES,
    TARGET_LAYOUT_PATH,
    ProjectPathError,
    TargetLayout,
    check_path_set,
    validate_write_path,
)
from sddorchestrator.mo_sdd.api import (
    GitRevisionReaderProtocol,
    GitSnapshot,
    TaskSelectionError,
)

_ALLOWED_AREAS = frozenset({"CODE", "DOCS", "E2E_TESTS"})
_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


def _feature_files(
    source: PinnedSource, feature_ids: tuple[str, ...]
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Use only declared implementation owners, never empty planned placeholders."""
    reference = "docs/specs/feature-cross-ref.yaml"
    if not source.has(reference):
        return (), ()
    try:
        document: object = yaml.safe_load(source.read(reference, 131072))
    except yaml.YAMLError as exc:
        raise ContextError("FEATURE_INDEX_INVALID") from exc
    if not isinstance(document, dict):
        raise ContextError("FEATURE_INDEX_INVALID")
    index = cast(dict[str, object], document)
    raw_features = index.get("features")
    if not isinstance(raw_features, list):
        raise ContextError("FEATURE_INDEX_INVALID")
    matching: dict[str, dict[str, object]] = {}
    for raw_item in cast(list[object], raw_features):
        if not isinstance(raw_item, dict):
            raise ContextError("FEATURE_INDEX_INVALID")
        item = cast(dict[str, object], raw_item)
        feature = item.get("feature_id")
        if not isinstance(feature, str):
            raise ContextError("FEATURE_INDEX_INVALID")
        if feature in feature_ids:
            if feature in matching:
                raise ContextError("FEATURE_INDEX_INVALID")
            matching[feature] = item
    owners: set[str] = set()
    tests: set[str] = set()
    for feature in feature_ids:
        if feature not in matching:
            raise ContextError("FEATURE_UNMAPPED")
        item = matching[feature]
        for key, target in (("owners", owners), ("test_files", tests)):
            raw_values = item.get(key)
            if not isinstance(raw_values, list):
                raise ContextError("FEATURE_INDEX_INVALID")
            for value in cast(list[object], raw_values):
                if not isinstance(value, str):
                    raise ContextError("FEATURE_INDEX_INVALID")
                relative_path(value)
                target.add(value)
    return tuple(sorted(owners)), tuple(sorted(tests))


def _owner_roots(
    area: str, explicit: tuple[str, ...], features: tuple[str, ...], layout: TargetLayout
) -> tuple[str, ...]:
    roots = set(explicit)
    for name in features:
        path = relative_path(name)
        if area == "CODE":
            if path.parts[0] not in layout.source_roots or len(path.parts) < (
                3 if layout.module_root is None else 2
            ):
                raise ContextError("AREA_SCOPE_DENIED")
            module_root = Path(layout.module_root) if layout.module_root is not None else None
            if module_root is not None and path.is_relative_to(module_root):
                relative = path.relative_to(module_root)
                if len(relative.parts) < 2:
                    raise ContextError("OWNER_SCOPE_REQUIRED")
                roots.add((module_root / relative.parts[0]).as_posix())
            else:
                roots.add(path.parent.as_posix())
        elif area == "DOCS":
            roots.add(name)
        elif area == "E2E_TESTS":
            if path.parts[0] not in layout.test_roots:
                raise ContextError("AREA_SCOPE_DENIED")
            roots.add(name)
    return tuple(sorted(roots))


def _task_source_name(root: Path, supplied_root: Path, selected_path: Path) -> str:
    """Resolve repository aliases without accepting symlinks inside the checkout."""
    if not selected_path.is_absolute():
        raise ContextError("TASK_SCOPE_INVALID")
    for base in (supplied_root, root):
        try:
            name = selected_path.relative_to(base).as_posix()
        except ValueError:
            continue
        candidate = safe_resolve(root, name)
        if candidate.resolve(strict=False) != selected_path.resolve(strict=False):
            raise ContextError("TASK_SCOPE_INVALID")
        return name
    raise ContextError("TASK_SCOPE_INVALID")


class ContextBuilder:
    """Read only the selected owner's module, public dependencies and focused tests."""

    def __init__(
        self, git: GitRevisionReaderProtocol, limits: ContextLimits = ContextLimits()
    ) -> None:
        if (
            limits.max_files < 1
            or limits.max_file_bytes < 1
            or limits.max_total_bytes < 1
            or limits.max_extra_rounds < 0
        ):
            raise ContextError("INVALID_BUDGET")
        self._limits = limits
        self._git = git

    def build(self, repository: Path, request: ContextRequest) -> ContextBundle:
        try:
            return self._build(repository, request)
        except ProjectPathError as exc:
            raise ContextError(exc.code) from exc

    def _build(self, repository: Path, request: ContextRequest) -> ContextBundle:
        if repository.is_symlink():
            raise ContextError("UNSAFE_PATH")
        root = repository.expanduser().resolve()
        if not root.is_dir():
            raise ContextError("SOURCE_UNAVAILABLE")
        task = request.task
        if task.area not in _ALLOWED_AREAS or not _SHA.fullmatch(task.base_commit):
            raise ContextError("TASK_IDENTITY_INVALID")

        def snapshot() -> GitSnapshot:
            try:
                return self._git.inspect(root)
            except TaskSelectionError as exc:
                raise ContextError("GIT_UNAVAILABLE") from exc

        before = snapshot()
        if not before.clean or before.head != task.base_commit or before.branch != task.branch:
            raise ContextError("STALE_REVISION")
        if request.extra_round < 0 or request.extra_round > self._limits.max_extra_rounds:
            raise ContextError("CONTEXT_ROUND_EXCEEDED")
        if request.extra_read_paths and (
            request.extra_round < 1
            or not set(request.extra_read_paths) <= set(request.allowed_extra_paths)
        ):
            raise ContextError("EXTRA_CONTEXT_DENIED")

        source = PinnedSource(root, task.base_commit)
        layout = target_layout(source)
        source_roots = layout.source_roots
        supplied_root = repository.expanduser().absolute()
        spec_name = _task_source_name(root, supplied_root, task.subspec_path)
        plan_name = _task_source_name(root, supplied_root, task.plan_path)
        spec_text = source.read(spec_name, self._limits.max_file_bytes)
        plan_text = source.read(plan_name, self._limits.max_file_bytes)
        if (
            task.task_section not in spec_text
            or spec_text.count(task.task_section) != 1
            or plan_text != task.plan_text
        ):
            raise ContextError("TASK_SOURCE_DRIFT")

        entries: dict[str, ContextFile] = {}

        def include(path: str, reason: str, content: str | None = None) -> None:
            relative_path(path.split("#", 1)[0])
            if path in entries:
                return
            if len(entries) >= self._limits.max_files:
                raise ContextError("FILE_COUNT_EXCEEDED")
            text = (
                content if content is not None else source.read(path, self._limits.max_file_bytes)
            )
            if len(text.encode("utf-8")) > self._limits.max_file_bytes:
                raise ContextError("FILE_BUDGET_EXCEEDED")
            entries[path] = ContextFile(
                path, reason, hashlib.sha256(text.encode("utf-8")).hexdigest(), text
            )

        include(f"{spec_name}#{task.task_id}", "selected-task-section", task.task_section)
        include(plan_name, "selected-task-plan", plan_text)
        if source.has(TARGET_LAYOUT_PATH):
            include(TARGET_LAYOUT_PATH, "target-layout")

        owners_from_features: tuple[str, ...] = ()
        tests_from_features: tuple[str, ...] = ()
        if request.discover_feature_owners:
            owners_from_features, tests_from_features = _feature_files(source, task.feature_ids)
        automatic_owners = (
            owners_from_features
            if task.area == "CODE"
            else tests_from_features
            if task.area == "E2E_TESTS"
            else tuple(name for name in owners_from_features if name.startswith("docs/"))
        )
        owners = _owner_roots(
            task.area,
            request.owning_modules,
            automatic_owners if not request.owning_modules else (),
            layout,
        )
        if not owners:
            raise ContextError("OWNER_SCOPE_REQUIRED")
        if task.area == "CODE" and not request.owning_modules and len(owners) > 1:
            raise ContextError("OWNER_SCOPE_AMBIGUOUS")

        dependency_roots = tuple(sorted(set(request.dependency_modules)))
        for item in dependency_roots:
            path = relative_path(item)
            if path.parts[0] not in source_roots:
                raise ContextError("DEPENDENCY_SCOPE_DENIED")
            if item in owners:
                raise ContextError("AMBIGUOUS_MODULE_ROLE")

        rules: set[str] = {"AGENTS.md", "docs/specs/AGENTS.md"}
        source_dirs = {Path(name) for name in owners if "." not in Path(name).name}
        source_dirs.update(Path(name) for name in dependency_roots)
        source_dirs.add(Path(plan_name).parent)
        for folder in source_dirs:
            for parent in (folder, *folder.parents):
                if str(parent) != ".":
                    candidate = (parent / "AGENTS.md").as_posix()
                    if source.has(candidate):
                        rules.add(candidate)
        for name in sorted(rules):
            include(name, "repository-rules")

        owner_files: set[str] = set()
        for name in owners:
            path = relative_path(name)
            if task.area == "CODE":
                if path.parts[0] not in source_roots or len(path.parts) < (
                    3 if layout.module_root is None and path.parts[0] == "src" else 2
                ):
                    raise ContextError("AREA_SCOPE_DENIED")
                owner_files.update(source.module_files(name))
            elif task.area == "DOCS":
                if not (path.parts[0] == "docs" or name == "README.md"):
                    raise ContextError("AREA_SCOPE_DENIED")
                if path.suffix != ".md" or path.is_relative_to(Path("docs/specs")):
                    raise ContextError("AREA_SCOPE_DENIED")
                owner_files.add(name)
            else:
                if path.parts[0] not in layout.test_roots:
                    raise ContextError("AREA_SCOPE_DENIED")
                if safe_resolve(root, name).is_dir():
                    owner_files.update(source.module_files(name))
                else:
                    owner_files.add(name)
        for name in sorted(owner_files):
            include(name, "owning-area")

        if task.area == "DOCS" and request.focused_tests:
            raise ContextError("TEST_SCOPE_DENIED")
        tests = set(request.focused_tests)
        if task.area == "CODE":
            tests.update(tests_from_features)
        for name in sorted(tests):
            path = relative_path(name)
            if path.parts[0] not in layout.test_roots or path.suffix.lower() not in (
                SOURCE_SUFFIXES if layout.module_root is not None else {".py"}
            ):
                raise ContextError("TEST_SCOPE_DENIED")
            include(name, "focused-test")

        for module in dependency_roots:
            for public_name in layout.public_entrypoints:
                include(f"{module}/{public_name}", "dependency-public-contract")

        for name in sorted(set(request.extra_read_paths)):
            path = relative_path(name)
            if path.parts[0] in layout.test_roots and path.suffix.lower() in (
                SOURCE_SUFFIXES if layout.module_root is not None else {".py"}
            ):
                include(name, "approved-extra-test")
            elif path.parts[0] in source_roots and any(
                name.endswith("/" + public) for public in layout.public_entrypoints
            ):
                include(name, "approved-extra-public-contract")
            else:
                raise ContextError("EXTRA_CONTEXT_DENIED")

        change_paths = tuple(sorted(set(request.change_paths)))
        try:
            check_path_set(change_paths)
            for name in change_paths:
                validate_write_path(name, task.area, layout)
        except ProjectPathError as exc:
            raise ContextError(exc.code) from exc
        for name in change_paths:
            path = relative_path(name)
            if task.area == "CODE":
                if name not in tests and not any(
                    path.is_relative_to(Path(module)) for module in owners
                ):
                    raise ContextError("CHANGE_SCOPE_DENIED")
            elif task.area == "DOCS":
                if name not in owner_files:
                    raise ContextError("CHANGE_SCOPE_DENIED")
            elif not (
                path.parts[0] in layout.test_roots
                and any(path.is_relative_to(Path(module)) for module in owners)
            ):
                raise ContextError("CHANGE_SCOPE_DENIED")

        after = snapshot()
        if after != before or not after.clean:
            raise ContextError("GIT_DRIFT")
        for name, entry in entries.items():
            if "#" in name:
                if source.read(spec_name, self._limits.max_file_bytes) != spec_text:
                    raise ContextError("SOURCE_DRIFT")
                continue
            fresh = hashlib.sha256(
                source.read(name, self._limits.max_file_bytes).encode("utf-8")
            ).hexdigest()
            if fresh != entry.sha256:
                raise ContextError("SOURCE_DRIFT")
        if snapshot() != before:
            raise ContextError("GIT_DRIFT")
        files = tuple(entries.values())
        manifest = {
            "task_id": task.task_id,
            "head": task.base_commit,
            "branch": task.branch,
            "area": task.area,
            "task_type": task.task_type,
            "run_type": task.run_type,
            "features": task.feature_ids,
            "change_paths": change_paths,
            "files": [(file.path, file.reason, file.sha256) for file in files],
        }
        digest = hashlib.sha256(
            json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        bundle = ContextBundle(
            root,
            task.task_id,
            task.base_commit,
            task.branch,
            task.area,
            task.task_type,
            task.run_type,
            task.feature_ids,
            files,
            digest,
            0,
            change_paths,
        )
        from sddorchestrator.mo_context.exporter import ManualContextExporter

        rendered_bytes = len(ManualContextExporter().render(bundle).encode("utf-8"))
        if rendered_bytes > self._limits.max_total_bytes:
            raise ContextError("TOTAL_BUDGET_EXCEEDED")
        return replace(bundle, byte_count=rendered_bytes)
