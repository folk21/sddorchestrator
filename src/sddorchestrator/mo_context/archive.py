"""Offline, deterministic, source-pinned archive for one authorized batch task."""

from __future__ import annotations

import ast
import hashlib
import io
import json
import re
import zipfile
from dataclasses import replace
from importlib.util import resolve_name
from pathlib import Path
from typing import cast

from sddorchestrator.mo_context.api import (
    BatchContextArchive,
    BatchContextArchiveRequest,
    BatchContextExtension,
    ContextBundle,
    ContextError,
    ContextFile,
    ContextLimits,
    ContextRequest,
)
from sddorchestrator.mo_context.builder import ContextBuilder
from sddorchestrator.mo_context.exporter import ManualContextExporter
from sddorchestrator.mo_context.policy import (
    PinnedSource,
    relative_path,
    safe_resolve,
    target_layout,
)
from sddorchestrator.mo_project.api import SOURCE_SUFFIXES, ProjectPathError
from sddorchestrator.mo_sdd.api import (
    TASK_ID,
    GitRevisionReaderProtocol,
    GitSnapshot,
    SelectedTask,
    TaskSelectionError,
)

_MODULE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_DECLARED_MODULE = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*\Z")
_FEATURES = re.compile(r"\*\*Feature IDs:\*\*\s*([^\n]+)")
_TASK_HEADING = re.compile(rf"^### {TASK_ID}[ \t]*$", re.MULTILINE)
_ARCHIVE_DATE = (1980, 1, 1, 0, 0, 0)
_EXTRA_SUFFIXES = SOURCE_SUFFIXES | {".txt"}


def parse_context_extension(payload: object, max_bytes: int = 4096) -> BatchContextExtension:
    """Decode a bounded NEEDS_CONTEXT payload without accepting new privileges."""
    if not isinstance(payload, str) or max_bytes < 1 or len(payload.encode("utf-8")) > max_bytes:
        raise ContextError("CONTEXT_REQUEST_INVALID")

    def unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
        document: dict[str, object] = {}
        for key, value in pairs:
            if key in document:
                raise ContextError("CONTEXT_REQUEST_INVALID")
            document[key] = value
        return document

    try:
        data: object = json.loads(payload, object_pairs_hook=unique_pairs)
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ContextError("CONTEXT_REQUEST_INVALID") from exc
    if not isinstance(data, dict):
        raise ContextError("CONTEXT_REQUEST_INVALID")
    values = cast(dict[str, object], data)
    if set(values) != {"requested_paths", "requested_symbols", "reason"}:
        raise ContextError("CONTEXT_REQUEST_INVALID")
    raw_paths = values["requested_paths"]
    raw_symbols = values["requested_symbols"]
    reason = values["reason"]
    if not isinstance(raw_paths, list) or not isinstance(raw_symbols, list):
        raise ContextError("CONTEXT_REQUEST_INVALID")
    paths = cast(list[object], raw_paths)
    symbols = cast(list[object], raw_symbols)
    if (
        not isinstance(reason, str)
        or not (1 <= len(reason) <= 512)
        or not all(isinstance(value, str) and value for value in paths + symbols)
        or len(paths) + len(symbols) == 0
        or len(paths) + len(symbols) > 32
        or len(paths) != len(set(paths))
        or len(symbols) != len(set(symbols))
    ):
        raise ContextError("CONTEXT_REQUEST_INVALID")
    return BatchContextExtension(
        tuple(cast(str, value) for value in paths),
        tuple(cast(str, value) for value in symbols),
        reason,
    )


def _digest(contents: bytes) -> str:
    return hashlib.sha256(contents).hexdigest()


def _snapshot(git: GitRevisionReaderProtocol, root: Path) -> GitSnapshot:
    try:
        return git.inspect(root)
    except TaskSelectionError as exc:
        raise ContextError("GIT_UNAVAILABLE") from exc


def _module_names(
    source: PinnedSource, module_root: str, public_entrypoints: tuple[str, ...], python: bool
) -> dict[str, str]:
    paths = source.paths_under(module_root)
    relative_names = [path[len(module_root) + 1 :] for path in paths]
    children = {name.split("/", 1)[0] for name in relative_names if "/" in name}
    if len(children) > 128:
        raise ContextError("MODULE_MAP_TOO_LARGE")
    modules: dict[str, str] = {}
    for name in sorted(children):
        prefix = f"{module_root}/{name}"
        public = tuple(source.has(f"{prefix}/{file}") for file in public_entrypoints)
        if not all(public) or not (_MODULE if python else _DECLARED_MODULE).fullmatch(name):
            raise ContextError("MODULE_BOUNDARY_MISSING")
        modules[name] = prefix
    if not modules:
        raise ContextError("MODULE_ROOT_MISSING")
    return modules


def module_import_targets(
    tree: ast.AST, package: str, relative_path: Path, modules: set[str]
) -> frozenset[str]:
    """Resolve static public dependency edges, including relative imports."""
    owner = relative_path.parts[0]
    current_package = ".".join((package, *relative_path.parts[:-1]))
    prefix = package + "."
    direct: set[str] = set()

    def observe(name: str, symbols: tuple[str, ...] = ()) -> None:
        if name == package:
            if "*" in symbols or any(symbol in modules for symbol in symbols):
                raise ContextError("MODULE_PRIVATE_IMPORT")
            return
        if not name.startswith(prefix):
            return
        parts = name[len(prefix) :].split(".")
        target = parts[0]
        if target == owner:
            return
        if target not in modules:
            raise ContextError("MODULE_MAP_STALE")
        if parts[1:] != ["api"] or any(
            symbol.startswith("_") or symbol == "*" for symbol in symbols
        ):
            raise ContextError("MODULE_PRIVATE_IMPORT")
        direct.add(target)

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            name = node.module or ""
            if node.level:
                try:
                    name = resolve_name("." * node.level + name, current_package)
                except ImportError as exc:
                    raise ContextError("MODULE_PRIVATE_IMPORT") from exc
            observe(name, tuple(item.name for item in node.names))
        elif isinstance(node, ast.Import):
            for item in node.names:
                observe(item.name)
    return frozenset(direct)


def _import_edges(
    source: PinnedSource, modules: dict[str, str], package: str
) -> dict[str, frozenset[str]]:
    observed: dict[str, frozenset[str]] = {}
    for name, directory in modules.items():
        direct: set[str] = set()
        for path in source.module_files(directory):
            if not path.endswith((".py", ".pyi")):
                continue
            try:
                tree = ast.parse(source.read(path, 65536))
            except (SyntaxError, ValueError) as exc:
                raise ContextError("MODULE_SOURCE_INVALID") from exc
            relative = Path(name) / Path(path).relative_to(directory)
            direct.update(module_import_targets(tree, package, relative, set(modules)))
        observed[name] = frozenset(direct)
    return observed


def module_map_edges(text: str, modules: dict[str, str]) -> dict[str, frozenset[str]]:
    section = ("\n" + text).split("\n## CODE\n", 1)
    if len(section) != 2:
        raise ContextError("MODULE_MAP_INVALID")
    body = section[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| (.*) \|$", body, re.MULTILINE)
    edges: dict[str, frozenset[str]] = {}
    for row in rows:
        cells = row.split(" | ")
        if len(cells) < 3 or not cells[0].startswith("`"):
            continue
        name = cells[0].strip("`")
        if name in edges or name not in modules:
            raise ContextError("MODULE_MAP_INVALID")
        deps: list[str] = []
        if cells[2] != "None":
            for value in cells[2].split(", "):
                if not re.fullmatch(r"`[A-Za-z_][A-Za-z0-9_-]*`", value):
                    raise ContextError("MODULE_MAP_INVALID")
                dep = value[1:-1]
                if dep not in modules or dep == name or dep in deps:
                    raise ContextError("MODULE_MAP_INVALID")
                deps.append(dep)
        edges[name] = frozenset(deps)
    if edges.keys() != modules.keys():
        raise ContextError("MODULE_MAP_STALE")
    validate_dependency_graph(edges)
    return edges


def validate_dependency_graph(edges: dict[str, frozenset[str]]) -> None:
    """Reject unknown targets and cycles in the actual or declared graph."""
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(name: str) -> None:
        if name not in edges:
            raise ContextError("MODULE_MAP_STALE")
        if name in visiting:
            raise ContextError("MODULE_MAP_CYCLE")
        if name in visited:
            return
        visiting.add(name)
        for dep in edges[name]:
            visit(dep)
        visiting.remove(name)
        visited.add(name)

    for name in sorted(edges):
        visit(name)


def _workstream_rules(spec_text: str, task_id: str) -> str:
    headings = list(_TASK_HEADING.finditer(spec_text))
    if not headings or not any(match.group(0).strip() == "### " + task_id for match in headings):
        raise ContextError("TASK_SOURCE_DRIFT")
    prefix = spec_text[: headings[0].start()]
    final_rules = spec_text.rfind("\n## Activation and scope exclusions\n")
    suffix = spec_text[final_rules + 1 :] if final_rules >= 0 else ""
    return prefix + ("\n" + suffix if suffix else "")


def _features(section: str) -> tuple[str, ...]:
    found = _FEATURES.search(section)
    if found is None:
        raise ContextError("TASK_SCOPE_INVALID")
    values = tuple(re.findall(r"`([A-Z0-9_.]+)`", found.group(1).split("**Plan:**", 1)[0]))
    if not values or len(values) != len(set(values)):
        raise ContextError("TASK_SCOPE_INVALID")
    return values


def _member(name: str, contents: bytes) -> tuple[zipfile.ZipInfo, bytes]:
    info = zipfile.ZipInfo(name, date_time=_ARCHIVE_DATE)
    info.compress_type = zipfile.ZIP_STORED
    info.create_system = 3
    info.external_attr = 0o100600 << 16
    return info, contents


class BatchContextArchiveBuilder:
    """Wrap the existing guarded context selection with module-map verification."""

    def __init__(
        self,
        git: GitRevisionReaderProtocol,
        limits: ContextLimits = ContextLimits(),
        max_extra_bytes: int = 65536,
    ) -> None:
        if max_extra_bytes < 0:
            raise ContextError("INVALID_BUDGET")
        self._git = git
        self._limits = limits
        self._max_extra_bytes = max_extra_bytes
        self._builder = ContextBuilder(git, limits)

    def build(self, repository: Path, request: BatchContextArchiveRequest) -> BatchContextArchive:
        try:
            return self._build(repository, request)
        except ProjectPathError as exc:
            raise ContextError(exc.code) from exc

    def _build(self, repository: Path, request: BatchContextArchiveRequest) -> BatchContextArchive:
        if repository.is_symlink():
            raise ContextError("UNSAFE_PATH")
        root = repository.expanduser().resolve()
        selected = request.task
        before = _snapshot(self._git, root)
        if selected.area != "CODE":
            raise ContextError("AREA_SCOPE_DENIED")
        if not before.clean or (before.head, before.branch) != (
            selected.source_commit,
            selected.source_branch,
        ):
            raise ContextError("STALE_REVISION")
        if not request.owning_modules or len(set(request.owning_modules)) != len(
            request.owning_modules
        ):
            raise ContextError("OWNER_SCOPE_REQUIRED")
        if request.extra_round < 0 or request.extra_round > self._limits.max_extra_rounds:
            raise ContextError("CONTEXT_ROUND_EXCEEDED")
        if (request.extension is None) != (request.extra_round == 0):
            raise ContextError("EXTRA_CONTEXT_DENIED")
        previous = request.previous
        if (previous is None) != (request.extra_round == 0):
            raise ContextError("CONTEXT_ROUND_MISMATCH")
        if previous is not None and (
            previous.extra_round != request.extra_round - 1
            or previous.context.repository.resolve() != root
            or previous.context.task_id != selected.task_id
            or previous.context.base_commit != selected.source_commit
            or previous.context.branch != selected.source_branch
            or previous.context.change_paths != tuple(sorted(set(request.change_paths)))
            or _digest(previous.zip_bytes) != previous.sha256
        ):
            raise ContextError("CONTEXT_ROUND_MISMATCH")
        source = PinnedSource(root, selected.source_commit)
        layout = target_layout(source)
        parents = {relative_path(owner).parent.as_posix() for owner in request.owning_modules}
        if layout.module_root is None and len(parents) != 1:
            raise ContextError("OWNER_SCOPE_REQUIRED")
        module_root = layout.module_root or next(iter(parents))
        if relative_path(module_root).parts[0] not in layout.source_roots:
            raise ContextError("AREA_SCOPE_DENIED")
        package = (
            layout.import_package if layout.module_root is not None else Path(module_root).name
        )
        if package is not None and not all(_MODULE.fullmatch(part) for part in package.split(".")):
            raise ContextError("TARGET_LAYOUT_INVALID")
        modules = _module_names(source, module_root, layout.public_entrypoints, package is not None)
        owners: set[str] = set()
        for owner in request.owning_modules:
            if owner not in modules.values():
                raise ContextError("OWNER_SCOPE_REQUIRED")
            owners.add(owner)
        map_name = f"{module_root}/MODULES.md"
        map_text: str | None = None
        map_sha: str | None = None
        mode = "fallback"
        deps: set[str] = set()
        if source.has(map_name):
            map_text = source.read(map_name, self._limits.max_file_bytes)
            map_sha = _digest(map_text.encode("utf-8"))
            declared = module_map_edges(map_text, modules)
            if package is not None and declared != _import_edges(source, modules, package):
                raise ContextError("MODULE_MAP_STALE")
            mode = "direct" if package is not None else "declared"
            for owner in owners:
                name = Path(owner).name
                deps.update(modules[item] for item in declared[name])
            deps.difference_update(owners)
        else:
            if package is None:
                raise ContextError("MODULE_MAP_REQUIRED")
            deps.update(set(modules.values()) - owners)
        task = SelectedTask(
            task_id=selected.task_id,
            workstream_id=selected.workstream_id,
            base_commit=selected.source_commit,
            branch=selected.source_branch,
            subspec_path=selected.subspec_path,
            plan_path=selected.plan_path,
            task_type=selected.task_type,
            area=selected.area,
            run_type=selected.run_type,
            dependencies=selected.dependencies,
            requirements=(),
            feature_ids=_features(selected.task_section),
            task_section=selected.task_section,
            plan_text=selected.plan_text,
        )
        bundle = self._builder.build(
            repository,
            ContextRequest(
                task=task,
                owning_modules=tuple(sorted(owners)),
                dependency_modules=tuple(sorted(deps)),
                focused_tests=request.focused_tests,
                change_paths=request.change_paths,
                discover_feature_owners=True,
            ),
        )
        entries: dict[str, ContextFile] = {item.path: item for item in bundle.files}
        relative_spec: str | None = None
        for base in (repository.expanduser().absolute(), root):
            try:
                candidate = selected.subspec_path.relative_to(base).as_posix()
            except ValueError:
                continue
            if safe_resolve(root, candidate).resolve() == selected.subspec_path.resolve():
                relative_spec = candidate
                break
        if relative_spec is None:
            raise ContextError("TASK_SCOPE_INVALID")
        text = source.read(relative_spec, self._limits.max_file_bytes)
        rules = _workstream_rules(text, selected.task_id)
        if rules:
            name = f"{relative_spec}#workstream"
            entries[name] = ContextFile(
                name, "workstream-constraints", _digest(rules.encode()), rules
            )
        if map_text is not None:
            entries[map_name] = ContextFile(map_name, "module-map", map_sha or "", map_text)

        extra_bytes = 0
        previous_reads: set[str] = set()
        if previous is not None:
            previous_reads.update(
                item.path for item in previous.context.files if item.reason == "approved-extra-read"
            )
        if previous_reads and not previous_reads <= set(request.allowed_extra_paths):
            raise ContextError("EXTRA_CONTEXT_DENIED")
        if request.extension is not None:
            extension = request.extension
            if not extension.reason or len(extension.reason) > 512:
                raise ContextError("EXTRA_CONTEXT_DENIED")
            symbol_map: dict[str, str] = {}
            for symbol, path in request.symbol_paths:
                if not symbol or symbol in symbol_map:
                    raise ContextError("EXTRA_CONTEXT_DENIED")
                symbol_map[symbol] = path
            paths: set[str] = set(extension.requested_paths)
            paths.update(previous_reads)
            for symbol in extension.requested_symbols:
                if symbol not in symbol_map:
                    raise ContextError("EXTRA_CONTEXT_DENIED")
                paths.add(symbol_map[symbol])
            if not paths or not paths <= set(request.allowed_extra_paths):
                raise ContextError("EXTRA_CONTEXT_DENIED")
            for path in sorted(paths):
                relative = relative_path(path)
                if relative.suffix.lower() not in _EXTRA_SUFFIXES:
                    raise ContextError("EXTRA_CONTEXT_DENIED")
                if path in entries:
                    continue
                content = source.read(path, self._limits.max_file_bytes)
                data = content.encode("utf-8")
                extra_bytes += len(data)
                if extra_bytes > self._max_extra_bytes:
                    raise ContextError("EXTRA_CONTEXT_BUDGET_EXCEEDED")
                entries[path] = ContextFile(path, "approved-extra-read", _digest(data), content)
        if previous is not None:
            previous_base = {
                (item.path, item.reason)
                for item in previous.context.files
                if item.reason != "approved-extra-read"
            }
            current_base = {
                (item.path, item.reason)
                for item in entries.values()
                if item.reason != "approved-extra-read"
            }
            if previous_base != current_base:
                raise ContextError("CONTEXT_ROUND_MISMATCH")
            previous_hashes = {item.path: item.sha256 for item in previous.context.files}
            if (
                any(
                    path not in entries or entries[path].sha256 != sha
                    for path, sha in previous_hashes.items()
                )
                or previous.module_map_sha256 != map_sha
            ):
                raise ContextError("SOURCE_DRIFT")

        if len(entries) > self._limits.max_files:
            raise ContextError("FILE_COUNT_EXCEEDED")
        ordered = tuple(entries[key] for key in sorted(entries))
        records: list[dict[str, str | int]] = []
        archive_entries: list[tuple[zipfile.ZipInfo, bytes]] = []
        for index, item in enumerate(ordered):
            data = item.content.encode("utf-8")
            member = f"files/{index:04d}.txt"
            records.append(
                {
                    "path": item.path,
                    "reason": item.reason,
                    "sha256": item.sha256,
                    "size_bytes": len(data),
                    "member": member,
                }
            )
            archive_entries.append(_member(member, data))
        manifest: dict[str, object] = {
            "schema_version": 1,
            "task_id": selected.task_id,
            "area": selected.area,
            "git_sha": selected.source_commit,
            "git_branch": selected.source_branch,
            "plan_sha256": _digest(selected.plan_text.encode()),
            "task_section_sha256": _digest(selected.task_section.encode()),
            "module_map_sha256": map_sha,
            "dependency_mode": mode,
            "change_paths": sorted(bundle.change_paths),
            "extra_round": request.extra_round,
            "parent_manifest_sha256": previous.manifest_sha256 if previous else None,
            "files": records,
        }
        manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        archive_entries.insert(0, _member("manifest.json", manifest_bytes))
        combined_size = sum(len(data) for _, data in archive_entries)
        if combined_size > self._limits.max_total_bytes:
            raise ContextError("TOTAL_BUDGET_EXCEEDED")
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", allowZip64=False) as archive:
            for member, data in archive_entries:
                archive.writestr(member, data)
        data = output.getvalue()
        if len(data) > self._limits.max_total_bytes + 16384:
            raise ContextError("TOTAL_BUDGET_EXCEEDED")
        if _snapshot(self._git, root) != before:
            raise ContextError("GIT_DRIFT")
        for item in ordered:
            if "#" in item.path:
                continue
            actual = _digest(source.read(item.path, self._limits.max_file_bytes).encode())
            if actual != item.sha256:
                raise ContextError("SOURCE_DRIFT")
        if _snapshot(self._git, root) != before:
            raise ContextError("GIT_DRIFT")
        final_context: ContextBundle = replace(
            bundle,
            files=ordered,
            manifest_sha256=_digest(manifest_bytes),
            byte_count=0,
        )
        rendered = ManualContextExporter().render(final_context).encode("utf-8")
        if len(rendered) > self._limits.max_total_bytes:
            raise ContextError("TOTAL_BUDGET_EXCEEDED")
        final_context = replace(final_context, byte_count=len(rendered))
        return BatchContextArchive(
            context=final_context,
            zip_bytes=data,
            sha256=_digest(data),
            manifest_sha256=_digest(manifest_bytes),
            module_map_sha256=map_sha,
            dependency_mode=mode,
            extra_round=request.extra_round,
        )
