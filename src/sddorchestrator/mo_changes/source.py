"""Safe path selection, bounded source reads and read-only index inspection."""

from __future__ import annotations

import os
import re
import stat
import subprocess
from pathlib import Path

from sddorchestrator.mo_changes.api import ChangeValidationError

_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
TRACKED_MODES = frozenset({"100644", "100755"})
_DENIED_EXACT_PATHS = frozenset(
    {
        "docs/specs/STATE.json",
        "docs/specs/state.schema.json",
        "docs/specs/feature-cross-ref.schema.json",
    }
)
_ALLOWED_SUFFIXES = frozenset(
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
        "__pycache__",
        ".ruff_cache",
        ".pytest_cache",
        ".mypy_cache",
        "node_modules",
        "dist",
        "build",
        "logs",
        "secrets",
        "credentials",
        ".env",
    }
)
_DENIED_NAMES = frozenset(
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
        ".env",
        ".env.local",
    }
)
_DENIED_SUFFIXES = frozenset({".pem", ".p12", ".pfx", ".key", ".crt", ".der"})


def validate_path(value: object, area: str) -> str:
    """Validate a canonical relative file path and its task-owned area."""
    if type(value) is not str or not value or "\\" in value or "\x00" in value:
        raise ChangeValidationError("UNSAFE_PATH")
    segments = value.split("/")
    if value.startswith("/") or any(not segment or segment in {".", ".."} for segment in segments):
        raise ChangeValidationError("UNSAFE_PATH")
    if any(segment.startswith(".") or segment.lower() in _DENIED_PARTS for segment in segments):
        raise ChangeValidationError("PROTECTED_PATH")
    name = segments[-1]
    if value in _DENIED_EXACT_PATHS:
        raise ChangeValidationError("PROTECTED_PATH")
    if (
        name.lower() in _DENIED_NAMES
        or name.lower().startswith(".env")
        or Path(name).suffix.lower() in _DENIED_SUFFIXES
    ):
        raise ChangeValidationError("PROTECTED_PATH")
    if Path(name).suffix.lower() not in _ALLOWED_SUFFIXES:
        raise ChangeValidationError("UNSUPPORTED_FILE_TYPE")
    if area == "CODE":
        accepted = (segments[0] in {"src", "backend", "frontend"} and len(segments) >= 3) or (
            segments[0] == "tests"
            and len(segments) >= 2
            and name.startswith("test_")
            and name.endswith(".py")
        )
    elif area == "DOCS":
        accepted = value == "README.md" or (segments[0] == "docs" and len(segments) >= 2)
    elif area == "E2E_TESTS":
        accepted = segments[0] == "tests" and len(segments) >= 2
    else:
        raise ChangeValidationError("AREA_UNKNOWN")
    if not accepted:
        raise ChangeValidationError("AREA_SCOPE_DENIED")
    return value


def candidate_path(root: Path, name: str) -> Path:
    """Reject symlinked ancestors, symlink leaves and special file types."""
    current = root
    for part in name.split("/"):
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise ChangeValidationError("SOURCE_UNAVAILABLE") from exc
        if stat.S_ISLNK(info.st_mode):
            raise ChangeValidationError("SYMLINK_DENIED")
        if current != root / name and not stat.S_ISDIR(info.st_mode):
            raise ChangeValidationError("NOT_DIRECTORY")
        if current == root / name and not stat.S_ISREG(info.st_mode):
            raise ChangeValidationError("NOT_REGULAR_FILE")
    if not current.resolve(strict=False).is_relative_to(root):
        raise ChangeValidationError("UNSAFE_PATH")
    return current


def read_existing(path: Path, limit: int) -> bytes:
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)), "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode):
                raise ChangeValidationError("NOT_REGULAR_FILE")
            if before.st_size > limit:
                raise ChangeValidationError("SOURCE_TOO_LARGE")
            data = stream.read(limit + 1)
            after = os.fstat(stream.fileno())
        if len(data) > limit:
            raise ChangeValidationError("SOURCE_TOO_LARGE")
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
        ):
            raise ChangeValidationError("SOURCE_DRIFT")
        if b"\x00" in data:
            raise ChangeValidationError("BINARY_SOURCE")
        data.decode("utf-8")
        return data
    except (OSError, UnicodeError) as exc:
        raise ChangeValidationError("SOURCE_UNAVAILABLE") from exc


class LocalGitIndexReader:
    """Read only exact stage-zero file modes from the local Git index."""

    def file_mode(self, repository: Path, path: str) -> str | None:
        try:
            result = subprocess.run(
                ["git", "--literal-pathspecs", "ls-files", "--stage", "-z", "--", path],
                cwd=repository,
                capture_output=True,
                timeout=10,
                check=False,
                env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"},
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ChangeValidationError("GIT_UNAVAILABLE") from exc
        if result.returncode != 0:
            raise ChangeValidationError("GIT_UNAVAILABLE")
        if not result.stdout:
            return None
        rows = [part for part in result.stdout.split(b"\x00") if part]
        if len(rows) != 1:
            raise ChangeValidationError("INDEX_AMBIGUOUS")
        try:
            descriptor, indexed_path = rows[0].split(b"\t", 1)
            mode, object_id, stage = descriptor.decode("ascii").split(" ")
            if (
                indexed_path.decode("utf-8") != path
                or stage != "0"
                or not _SHA.fullmatch(object_id)
            ):
                raise ValueError("non-canonical index entry")
        except (UnicodeError, ValueError) as exc:
            raise ChangeValidationError("INDEX_AMBIGUOUS") from exc
        return mode
