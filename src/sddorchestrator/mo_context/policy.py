"""Safe, bounded reads of explicitly identified repository files and modules."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from sddorchestrator.mo_context.api import ContextError

_SOURCE_SUFFIXES = frozenset(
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
_DENIED_PARTS = frozenset(
    {
        ".git",
        ".apatch",
        ".venv",
        ".sddorchestrator",
        ".ruff_cache",
        ".pytest_cache",
        ".mypy_cache",
        "__pycache__",
        "node_modules",
        "dist",
        "build",
        "logs",
        "secrets",
        "credentials",
        ".env",
    }
)
_SECRET_NAMES = frozenset(
    {
        "id_rsa",
        "id_ed25519",
        "credentials.json",
        "secrets.json",
        "secrets.yaml",
        "secrets.yml",
        "token.json",
        "token.txt",
        ".env",
        ".env.local",
    }
)
_SECRET_SUFFIXES = frozenset({".pem", ".p12", ".pfx", ".key", ".crt", ".der"})


def relative_path(value: object) -> Path:
    """Accept only canonical, non-protected repository-relative paths."""
    if not isinstance(value, str) or not value or "\\" in value or "#" in value or "\x00" in value:
        raise ContextError("UNSAFE_PATH")
    path = Path(value)
    if (
        path.is_absolute()
        or path.as_posix() != value
        or any(part in {".", ".."} for part in value.split("/"))
    ):
        raise ContextError("UNSAFE_PATH")
    if any(part.lower() in _DENIED_PARTS or part.startswith(".") for part in path.parts):
        raise ContextError("PROTECTED_PATH")
    if (
        path.name.lower() in _SECRET_NAMES
        or path.suffix.lower() in _SECRET_SUFFIXES
        or path.name.startswith(".env")
    ):
        raise ContextError("PROTECTED_PATH")
    return path


def safe_resolve(root: Path, name: str) -> Path:
    relative = relative_path(name)
    candidate = root
    for part in relative.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise ContextError("SYMLINK_DENIED")
    if not candidate.resolve(strict=False).is_relative_to(root):
        raise ContextError("UNSAFE_PATH")
    return candidate


def _read_worktree_source(root: Path, name: str, max_bytes: int) -> str:
    path = safe_resolve(root, name)
    try:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(path, flags), "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise ContextError("NOT_REGULAR_FILE")
            if info.st_size > max_bytes:
                raise ContextError("FILE_BUDGET_EXCEEDED")
            raw = stream.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raise ContextError("FILE_BUDGET_EXCEEDED")
        if b"\x00" in raw:
            raise ContextError("BINARY_SOURCE")
        return raw.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise ContextError("SOURCE_UNAVAILABLE") from exc


_SOURCE_ROOTS = frozenset({"src", "backend", "frontend"})
TARGET_LAYOUT_PATH = "docs/specs/project-layout.json"
_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
_PACKAGE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*\Z")


class PinnedSource:
    """Enumerate one committed tree and verify exact working-file blob identities."""

    def __init__(self, root: Path, commit: str) -> None:
        if not _SHA.fullmatch(commit):
            raise ContextError("TASK_IDENTITY_INVALID")
        self.root = root
        self._commit = commit
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
        try:
            result = subprocess.run(
                ["git", "ls-tree", "-r", "-z", "--full-tree", commit],
                cwd=root,
                env=env,
                capture_output=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ContextError("GIT_UNAVAILABLE") from exc
        if result.returncode:
            raise ContextError("GIT_UNAVAILABLE")
        if len(result.stdout) > 8 * 1024 * 1024:
            raise ContextError("TREE_BUDGET_EXCEEDED")
        self._entries: dict[str, tuple[str, str]] = {}
        try:
            for row in result.stdout.split(b"\x00"):
                if not row:
                    continue
                descriptor, raw_name = row.split(b"\t", 1)
                mode, _, oid = descriptor.decode("ascii").split()
                name = raw_name.decode("utf-8")
                if name in self._entries or len(oid) != len(commit) or not _SHA.fullmatch(oid):
                    raise ValueError("Invalid tree entry")
                self._entries[name] = (mode, oid)
        except (UnicodeError, ValueError) as exc:
            raise ContextError("GIT_TREE_INVALID") from exc

    def has(self, name: str) -> bool:
        relative_path(name)
        return name in self._entries

    def paths_under(self, directory: str) -> tuple[str, ...]:
        relative_path(directory)
        prefix = directory + "/"
        return tuple(sorted(name for name in self._entries if name.startswith(prefix)))

    def read(self, name: str, max_bytes: int) -> str:
        relative_path(name)
        entry = self._entries.get(name)
        if entry is None:
            raise ContextError("SOURCE_NOT_TRACKED")
        mode, oid = entry
        if mode == "120000":
            raise ContextError("SYMLINK_DENIED")
        if mode not in {"100644", "100755"}:
            raise ContextError("NOT_REGULAR_FILE")
        text = _read_worktree_source(self.root, name, max_bytes)
        raw = text.encode("utf-8")
        blob = b"blob " + str(len(raw)).encode("ascii") + b"\x00" + raw
        actual = hashlib.new("sha1" if len(self._commit) == 40 else "sha256", blob).hexdigest()
        if actual != oid:
            raise ContextError("SOURCE_DRIFT")
        return text

    def module_files(self, module: str) -> tuple[str, ...]:
        directory = safe_resolve(self.root, module)
        if not directory.is_dir():
            raise ContextError("OWNER_UNAVAILABLE")
        paths = self.paths_under(module)
        if not paths:
            raise ContextError("OWNER_UNAVAILABLE")
        if len(paths) > 256:
            raise ContextError("MODULE_SCOPE_TOO_LARGE")
        files: list[str] = []
        for name in paths:
            path = relative_path(name)
            mode, _ = self._entries[name]
            if mode == "120000":
                raise ContextError("SYMLINK_DENIED")
            if mode not in {"100644", "100755"}:
                raise ContextError("NOT_REGULAR_FILE")
            safe_resolve(self.root, name)
            if path.suffix.lower() in _SOURCE_SUFFIXES:
                files.append(name)
        return tuple(files)


@dataclass(frozen=True)
class TargetLayout:
    """A target may narrow existing source roots and declare its Python module map."""

    source_roots: frozenset[str] = _SOURCE_ROOTS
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
        not isinstance(value, str) or value not in _SOURCE_ROOTS for value in values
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
