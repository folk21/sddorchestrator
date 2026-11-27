"""Independent ZIP member, metadata, scope, and content verification."""

from __future__ import annotations

import hashlib
import json
import re
import stat
import zipfile
from pathlib import Path
from typing import Any

from sddorchestrator.mo_changes.api import ChangeAction, FileChange
from sddorchestrator.mo_handoff.api import HandoffError, HandoffLimits, HandoffRequest

_BASENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.zip\Z")
_REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
_BRANCH = re.compile(r"feature/[A-Za-z0-9][A-Za-z0-9._/-]*\Z")
_SHA = re.compile(r"[0-9a-f]{40}\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_DENIED = frozenset(
    {
        ".git",
        ".apatch",
        ".venv",
        "__pycache__",
        "node_modules",
        "dist",
        "build",
        ".ruff_cache",
        ".pytest_cache",
        ".mypy_cache",
        "logs",
        "secrets",
        "credentials",
    }
)
_SUFFIXES = frozenset(
    {
        ".py",
        ".pyi",
        ".js",
        ".jsx",
        ".ts",
        ".tsx",
        ".go",
        ".rs",
        ".java",
        ".kt",
        ".swift",
        ".css",
        ".html",
        ".sql",
        ".sh",
        ".md",
        ".json",
        ".yaml",
        ".yml",
        ".toml",
        ".graphql",
        ".proto",
        ".vue",
        ".svelte",
    }
)
_SECRET_SUFFIXES = frozenset({".pem", ".p12", ".pfx", ".key", ".crt", ".der"})
_SECRET_NAMES = frozenset(
    {
        "agents.md",
        "id_rsa",
        "id_ed25519",
        "credentials.json",
        "secrets.json",
        "secrets.yaml",
        "secrets.yml",
        "token.json",
        "token.txt",
    }
)


def safe_change_path(name: str, area: str) -> None:
    """Reject unsupported or protected paths even for forged ChangeSet objects."""
    if type(name) is not str or not name or "\\" in name or "\x00" in name:
        raise HandoffError("UNSAFE_PATH")
    parts = name.split("/")
    if name.startswith("/") or any(not part or part in {".", ".."} for part in parts):
        raise HandoffError("UNSAFE_PATH")
    if any(part.startswith(".") or part.lower() in _DENIED for part in parts):
        raise HandoffError("PROTECTED_PATH")
    filename = parts[-1]
    suffix = Path(filename).suffix.lower()
    if (
        filename.lower() in _SECRET_NAMES
        or filename.lower().startswith(".env")
        or suffix in _SECRET_SUFFIXES
        or name
        in {
            "docs/specs/STATE.json",
            "docs/specs/state.schema.json",
            "docs/specs/feature-cross-ref.schema.json",
        }
    ):
        raise HandoffError("PROTECTED_PATH")
    if suffix not in _SUFFIXES:
        raise HandoffError("UNSUPPORTED_FILE_TYPE")
    if area == "CODE":
        valid = (parts[0] in {"src", "backend", "frontend"} and len(parts) >= 3) or (
            parts[0] == "tests"
            and len(parts) >= 2
            and filename.startswith("test_")
            and filename.endswith(".py")
        )
    elif area == "DOCS":
        valid = name == "README.md" or (parts[0] == "docs" and len(parts) >= 2)
    elif area == "E2E_TESTS":
        valid = parts[0] == "tests" and len(parts) >= 2
    else:
        raise HandoffError("AREA_UNKNOWN")
    if not valid:
        raise HandoffError("AREA_SCOPE_DENIED")


def validate_request(request: HandoffRequest, limits: HandoffLimits) -> tuple[FileChange, ...]:
    """Check metadata and complete changes independently of the T05 validator."""
    context = request.context
    if not _REPOSITORY.fullmatch(context.repository.name):
        raise HandoffError("INVALID_REPOSITORY")
    target_branch = request.feature_branch if request.feature_branch is not None else context.branch
    if not _BRANCH.fullmatch(target_branch) or ".." in target_branch.split("/"):
        raise HandoffError("INVALID_BRANCH")
    if (
        not _SHA.fullmatch(context.base_commit)
        or request.changes.base_commit != context.base_commit
    ):
        raise HandoffError("BASE_MISMATCH")
    message = request.commit_message
    if (
        type(message) is not str
        or len(message) > 8192
        or "\n\n" not in message
        or not message.partition("\n\n")[0].strip()
        or not message.partition("\n\n")[2].strip()
        or any(ord(char) < 32 and char not in "\n\t" for char in message)
    ):
        raise HandoffError("INVALID_COMMIT_MESSAGE")
    if (
        min(
            limits.max_files,
            limits.max_file_bytes,
            limits.max_total_file_bytes,
            limits.max_archive_bytes,
        )
        < 1
    ):
        raise HandoffError("INVALID_LIMITS")
    changes = request.changes.files
    if not changes or len(changes) > limits.max_files:
        raise HandoffError("FILE_COUNT_INVALID")
    allowed = context.change_paths
    if not allowed or len(set(allowed)) != len(allowed):
        raise HandoffError("CHANGE_SCOPE_REQUIRED")
    for name in allowed:
        safe_change_path(name, context.area)
    permitted = set(allowed)
    seen: set[str] = set()
    total = 0
    for item in changes:
        safe_change_path(item.path, context.area)
        folded = item.path.casefold()
        if item.path not in permitted or folded in seen:
            raise HandoffError("CHANGE_SCOPE_DENIED")
        seen.add(folded)
        if item.action == ChangeAction.DELETE:
            if item.new_content is not None or item.new_sha256 is not None:
                raise HandoffError("INVALID_CHANGE")
        elif item.action in (ChangeAction.ADD, ChangeAction.MODIFY):
            content = item.new_content
            if type(content) is not bytes or len(content) > limits.max_file_bytes:
                raise HandoffError("INVALID_CHANGE")
            try:
                content.decode("utf-8")
            except UnicodeError as exc:
                raise HandoffError("INVALID_CHANGE") from exc
            if b"\x00" in content or hashlib.sha256(content).hexdigest() != item.new_sha256:
                raise HandoffError("INVALID_CHANGE")
            total += len(content)
        else:
            raise HandoffError("INVALID_CHANGE")
        if item.action == ChangeAction.ADD:
            if item.old_sha256 is not None:
                raise HandoffError("INVALID_CHANGE")
        elif not isinstance(item.old_sha256, str) or not _DIGEST.fullmatch(item.old_sha256):
            raise HandoffError("INVALID_CHANGE")
    if total > limits.max_total_file_bytes:
        raise HandoffError("TOTAL_BUDGET_EXCEEDED")
    selected = {item.path for item in changes}
    for path in selected:
        segments = path.split("/")
        if any("/".join(segments[:i]) in selected for i in range(1, len(segments))):
            raise HandoffError("PATH_ANCESTOR_CONFLICT")
    if tuple(item.path for item in changes) != tuple(sorted(selected)):
        raise HandoffError("NONCANONICAL_CHANGESET")
    return changes


def metadata(request: HandoffRequest) -> dict[str, Any]:
    """Create exact schema-v1 metadata without a self-referential ZIP hash."""
    result: dict[str, Any] = {
        "schema_version": 1,
        "repository": request.context.repository.name,
        "feature_branch": request.feature_branch or request.context.branch,
        "patch_file": request.destination.name,
        "commit_message": request.commit_message,
        "base_commit": request.context.base_commit,
    }
    removed = request.changes.delete_paths
    if removed:
        result["delete_paths"] = list(removed)
    return result


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise HandoffError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def verify_archive(
    source: Path,
    request: HandoffRequest,
    limits: HandoffLimits,
    registry: bytes | None,
) -> None:
    """Independently verify bytes, member types, names, CRC and embedded metadata."""
    root = request.context.repository.name
    expected = {
        f"{root}/{item.path}": item
        for item in request.changes.files
        if item.action != ChangeAction.DELETE
    }
    params_name = f"{root}/.apatch/params.json"
    registry_name = f"{root}/.apatch/created_patches.txt"
    desired_names = set(expected) | {params_name}
    if registry is not None:
        desired_names.add(registry_name)
    try:
        if source.stat().st_size > limits.max_archive_bytes:
            raise HandoffError("ARCHIVE_TOO_LARGE")
        with zipfile.ZipFile(source) as archive:
            entries = archive.infolist()
            names = [info.filename for info in entries]
            if len(names) != len(set(names)) or set(names) != desired_names:
                raise HandoffError("UNEXPECTED_MEMBERS")
            if len(entries) > limits.max_files + 2:
                raise HandoffError("ARCHIVE_TOO_LARGE")
            if sum(item.file_size for item in entries) > limits.max_archive_bytes:
                raise HandoffError("ARCHIVE_TOO_LARGE")
            if archive.testzip() is not None:
                raise HandoffError("ARCHIVE_CORRUPT")
            for entry in entries:
                if entry.is_dir() or (entry.external_attr >> 16) & 0o170000 != stat.S_IFREG:
                    raise HandoffError("INVALID_MEMBER_TYPE")
                if entry.filename == params_name:
                    if entry.file_size > 65536:
                        raise HandoffError("METADATA_TOO_LARGE")
                    raw = archive.read(entry)
                    try:
                        parsed = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
                    except (ValueError, UnicodeError) as exc:
                        raise HandoffError("METADATA_INVALID") from exc
                    if parsed != metadata(request) or "patch_sha256" in parsed:
                        raise HandoffError("METADATA_MISMATCH")
                elif entry.filename == registry_name:
                    if archive.read(entry) != registry:
                        raise HandoffError("REGISTRY_MISMATCH")
                elif archive.read(entry) != expected[entry.filename].new_content:
                    raise HandoffError("SOURCE_BYTES_MISMATCH")
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
        raise HandoffError("ARCHIVE_UNREADABLE") from exc


def validate_destination(destination: Path, root: Path) -> Path:
    """Refuse existing output, unsafe basename and output inside the repository."""
    if not _BASENAME.fullmatch(destination.name):
        raise HandoffError("INVALID_ZIP_NAME")
    if destination.is_symlink() or destination.exists():
        raise HandoffError("ZIP_ALREADY_EXISTS")
    parent = destination.expanduser().parent.resolve()
    if not parent.is_dir() or parent == root or parent.is_relative_to(root):
        raise HandoffError("INVALID_OUTPUT_DIRECTORY")
    return parent / destination.name
