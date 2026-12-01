"""Public, provider-neutral contracts for task-scoped source context."""

import hashlib
import io
import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast

from sddorchestrator.mo_project.api import (
    TARGET_LAYOUT_PATH,
    ProjectPathError,
    TargetLayout,
    check_path_set,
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


def bundle_manifest_sha256(bundle: ContextBundle) -> str:
    """Canonical single-task manifest identity, also used at the dispatch gate."""
    manifest = {
        "task_id": bundle.task_id,
        "head": bundle.base_commit,
        "branch": bundle.branch,
        "area": bundle.area,
        "task_type": bundle.task_type,
        "run_type": bundle.run_type,
        "features": bundle.feature_ids,
        "change_paths": bundle.change_paths,
        "files": [(file.path, file.reason, file.sha256) for file in bundle.files],
    }
    return hashlib.sha256(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def verify_context_files(bundle: ContextBundle) -> None:
    """Reject duplicate paths, unsafe names or content/hash mismatches."""
    limits = ContextLimits()
    try:
        paths = tuple(item.path for item in bundle.files)
        if len(paths) != len(set(paths)) or len(paths) > limits.max_files:
            raise ContextError("CONTEXT_MANIFEST_INVALID")
        names = tuple(path.partition("#")[0] for path in paths)
        check_path_set(names)
        total = 0
        for item in bundle.files:
            _, separator, fragment = item.path.partition("#")
            if separator and (fragment, item.reason) not in {
                (bundle.task_id, "selected-task-section"),
                ("workstream", "workstream-constraints"),
            }:
                raise ContextError("CONTEXT_MANIFEST_INVALID")
            if item.reason not in {
                "selected-task-section",
                "selected-task-plan",
                "target-layout",
                "repository-rules",
                "owning-area",
                "focused-test",
                "dependency-public-contract",
                "approved-extra-test",
                "approved-extra-public-contract",
                "approved-extra-read",
                "workstream-constraints",
                "module-map",
            }:
                raise ContextError("CONTEXT_MANIFEST_INVALID")
            data = item.content.encode("utf-8")
            total += len(data)
            if len(data) > limits.max_file_bytes or hashlib.sha256(data).hexdigest() != item.sha256:
                raise ContextError("CONTEXT_MANIFEST_INVALID")
        if total > limits.max_total_bytes:
            raise ContextError("CONTEXT_MANIFEST_INVALID")
    except (ProjectPathError, UnicodeError) as exc:
        raise ContextError("CONTEXT_MANIFEST_INVALID") from exc


def require_disclosure(bundle: ContextBundle, approved_paths: tuple[str, ...]) -> None:
    """Check every actual fragment against independent exact paths or directory prefixes.

    A trailing slash explicitly grants a subtree. A file grant covers its logical
    fragments, but no sibling. Target metadata never supplies these grants.
    """
    verify_context_files(bundle)
    if not approved_paths or not bundle.files:
        raise ContextError("CONTEXT_DISCLOSURE_DENIED")
    try:
        check_path_set(tuple(name.removesuffix("/") for name in approved_paths))
    except ProjectPathError as exc:
        raise ContextError("CONTEXT_DISCLOSURE_DENIED") from exc
    for item in bundle.files:
        name = item.path.partition("#")[0]
        if not any(
            name.startswith(grant) if grant.endswith("/") else name == grant
            for grant in approved_paths
        ):
            raise ContextError("CONTEXT_DISCLOSURE_DENIED")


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


def archive_file_records(files: tuple[ContextFile, ...]) -> list[dict[str, str | int]]:
    """Canonical manifest records for the archive's ordered context fragments."""
    return [
        {
            "path": item.path,
            "reason": item.reason,
            "sha256": item.sha256,
            "size_bytes": len(item.content.encode("utf-8")),
            "member": f"files/{index:04d}.txt",
        }
        for index, item in enumerate(files)
    ]


def pack_context_archive(manifest: bytes, files: tuple[ContextFile, ...]) -> bytes:
    """Encode only manifest and declared files, with fixed regular-file metadata."""
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", allowZip64=False) as packed:
        entries = [("manifest.json", manifest)] + [
            (f"files/{index:04d}.txt", item.content.encode("utf-8"))
            for index, item in enumerate(files)
        ]
        for name, data in entries:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            packed.writestr(info, data)
    return output.getvalue()


def verify_batch_archive(archive: BatchContextArchive) -> dict[str, object]:
    """Ensure the actual transport ZIP contains exactly its declared context."""
    context = archive.context
    verify_context_files(context)
    records = archive_file_records(context.files)
    expected_names = ["manifest.json", *(str(record["member"]) for record in records)]
    try:
        if (
            not 0 < len(archive.zip_bytes) <= 2 * 1024 * 1024
            or hashlib.sha256(archive.zip_bytes).hexdigest() != archive.sha256
            or archive.manifest_sha256 != context.manifest_sha256
        ):
            raise ContextError("CONTEXT_ARCHIVE_INVALID")
        with zipfile.ZipFile(io.BytesIO(archive.zip_bytes)) as packed:
            if packed.namelist() != expected_names:
                raise ContextError("CONTEXT_ARCHIVE_INVALID")
            for member in packed.infolist():
                if (
                    member.is_dir()
                    or (member.external_attr >> 16) & 0o170000 not in (0, 0o100000)
                    or member.file_size > 262144
                    or member.compress_type != zipfile.ZIP_STORED
                ):
                    raise ContextError("CONTEXT_ARCHIVE_INVALID")
            manifest_bytes = packed.read("manifest.json")
            if hashlib.sha256(manifest_bytes).hexdigest() != archive.manifest_sha256:
                raise ContextError("CONTEXT_ARCHIVE_INVALID")
            raw: object = json.loads(manifest_bytes)
            if not isinstance(raw, dict):
                raise ContextError("CONTEXT_ARCHIVE_INVALID")
            manifest = cast(dict[str, object], raw)
            if (
                json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
                != manifest_bytes
                or manifest.get("task_id") != context.task_id
                or manifest.get("git_sha") != context.base_commit
                or manifest.get("files") != records
                or set(manifest)
                != {
                    "schema_version",
                    "task_id",
                    "area",
                    "git_sha",
                    "git_branch",
                    "plan_sha256",
                    "task_section_sha256",
                    "module_map_sha256",
                    "dependency_mode",
                    "change_paths",
                    "extra_round",
                    "parent_manifest_sha256",
                    "files",
                }
                or type(manifest.get("schema_version")) is not int
                or manifest.get("schema_version") != 1
                or manifest.get("area") != context.area
                or manifest.get("git_branch") != context.branch
                or manifest.get("change_paths") != list(context.change_paths)
                or manifest.get("dependency_mode") != archive.dependency_mode
                or archive.dependency_mode not in {"direct", "declared", "fallback"}
                or manifest.get("module_map_sha256") != archive.module_map_sha256
                or type(manifest.get("extra_round")) is not int
                or manifest.get("extra_round") != archive.extra_round
            ):
                raise ContextError("CONTEXT_ARCHIVE_INVALID")
            for name in (
                "plan_sha256",
                "task_section_sha256",
                "module_map_sha256",
                "parent_manifest_sha256",
            ):
                value = manifest[name]
                if value is None and name in {"module_map_sha256", "parent_manifest_sha256"}:
                    continue
                if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
                    raise ContextError("CONTEXT_ARCHIVE_INVALID")
            if (manifest["parent_manifest_sha256"] is None) != (archive.extra_round == 0):
                raise ContextError("CONTEXT_ARCHIVE_INVALID")
            if pack_context_archive(manifest_bytes, context.files) != archive.zip_bytes:
                raise ContextError("CONTEXT_ARCHIVE_INVALID")
            return manifest
    except (zipfile.BadZipFile, OSError, ValueError, KeyError, RuntimeError) as exc:
        raise ContextError("CONTEXT_ARCHIVE_INVALID") from exc


class BatchContextArchiveBuilderProtocol(Protocol):
    """Build a bounded, source-pinned read-only archive for one batch task."""

    def build(
        self, repository: Path, request: BatchContextArchiveRequest
    ) -> BatchContextArchive: ...
