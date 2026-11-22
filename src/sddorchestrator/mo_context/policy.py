"""Safe, bounded reads of explicitly identified repository files and modules."""

from __future__ import annotations

import os
import stat
from pathlib import Path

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
    if not isinstance(value, str) or not value or "\\" in value:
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


def read_source(root: Path, name: str, max_bytes: int) -> str:
    path = safe_resolve(root, name)
    try:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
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


def module_files(root: Path, module: str) -> tuple[str, ...]:
    directory = safe_resolve(root, module)
    if not directory.is_dir():
        raise ContextError("OWNER_UNAVAILABLE")
    files: list[str] = []
    scanned = 0
    stack = [directory]
    while stack:
        current = stack.pop()
        try:
            members = sorted(current.iterdir(), key=lambda child: child.name)
        except OSError as exc:
            raise ContextError("SOURCE_UNAVAILABLE") from exc
        for member in members:
            scanned += 1
            if scanned > 256:
                raise ContextError("MODULE_SCOPE_TOO_LARGE")
            if member.name in _DENIED_PARTS and member.is_dir():
                continue
            if member.name.startswith("."):
                continue
            name = member.relative_to(root).as_posix()
            relative_path(name)
            if member.is_symlink():
                raise ContextError("SYMLINK_DENIED")
            if member.is_dir():
                stack.append(member)
            elif member.is_file() and member.suffix.lower() in _SOURCE_SUFFIXES:
                files.append(name)
            elif not member.is_file():
                raise ContextError("NOT_REGULAR_FILE")
    return tuple(sorted(files))
