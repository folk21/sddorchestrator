"""Authoritative project path classification and conservative alias rejection."""

import os
import stat
import unicodedata
from pathlib import Path

SOURCE_ROOTS = frozenset({"src", "backend", "frontend"})
SOURCE_SUFFIXES = frozenset(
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
        "__pycache__",
        "node_modules",
        "dist",
        "build",
        "logs",
        "secrets",
        "credentials",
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
    }
)
_SECRET_SUFFIXES = frozenset({".pem", ".p12", ".pfx", ".key", ".crt", ".der"})
_OPERATOR_PATHS = frozenset(
    {
        "docs/specs/STATE.json",
        "docs/specs/state.schema.json",
        "docs/specs/feature-cross-ref.schema.json",
        "docs/specs/project-layout.json",
    }
)


class ProjectPathError(ValueError):
    """Stable refusal for a noncanonical or protected project path."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def path_identity(value: str) -> str:
    """Conservative identity for case and Unicode-equivalent path spellings."""
    return unicodedata.normalize("NFC", value).casefold()


def validate_read_path(value: object) -> str:
    """Classify a path without granting read access or following filesystem links."""
    if (
        not isinstance(value, str)
        or not value
        or any(char in value for char in ("\\", "#", ":"))
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        raise ProjectPathError("UNSAFE_PATH")
    parts = value.split("/")
    if any(not part or part in {".", ".."} or part.endswith((" ", ".")) for part in parts):
        raise ProjectPathError("UNSAFE_PATH")
    folded = tuple(path_identity(part) for part in parts)
    if any(
        part.startswith(".")
        or part in _DENIED_PARTS
        or part in _SECRET_NAMES
        or Path(part).suffix in _SECRET_SUFFIXES
        for part in folded
    ):
        raise ProjectPathError("PROTECTED_PATH")
    key = path_identity(value)
    for protected in _OPERATOR_PATHS:
        identity = path_identity(protected)
        if (key == identity and value != protected) or key.startswith(identity + "/"):
            raise ProjectPathError("PROTECTED_PATH")
    if "agents.md" in folded and (folded.count("agents.md") != 1 or parts[-1] != "AGENTS.md"):
        raise ProjectPathError("PROTECTED_PATH")
    return value


def validate_write_path(value: object, area: str) -> str:
    """Apply global protection and area rules; callers still enforce explicit scope."""
    name = validate_read_path(value)
    parts = name.split("/")
    filename = parts[-1]
    if filename == "AGENTS.md" or name in _OPERATOR_PATHS:
        raise ProjectPathError("PROTECTED_PATH")
    if Path(filename).suffix.lower() not in SOURCE_SUFFIXES:
        raise ProjectPathError("UNSUPPORTED_FILE_TYPE")
    if area == "CODE":
        valid = (parts[0] in SOURCE_ROOTS and len(parts) >= 3) or (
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
        raise ProjectPathError("AREA_UNKNOWN")
    if not valid:
        raise ProjectPathError("AREA_SCOPE_DENIED")
    return name


def check_path_spelling(root: Path, name: str) -> None:
    """Reject filesystem aliases, including case collisions in parent directories."""
    validate_read_path(name)
    current = root
    try:
        for part in name.split("/"):
            if current.is_symlink() or not current.is_dir():
                return  # The caller owns symlink and file-type checks.
            key = path_identity(part)
            with os.scandir(current) as entries:
                for index, entry in enumerate(entries):
                    if index >= 16384:
                        raise ProjectPathError("PATH_SCAN_LIMIT")
                    if path_identity(entry.name) == key and entry.name != part:
                        raise ProjectPathError("PATH_ALIAS_DENIED")
            current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            return
        if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
            raise ProjectPathError("PATH_ALIAS_DENIED")
    except OSError as exc:
        raise ProjectPathError("SOURCE_UNAVAILABLE") from exc


def check_path_set(names: tuple[str, ...]) -> None:
    """Reject alternate spellings of any shared path prefix, not just leaves."""
    seen: dict[str, str] = {}
    for name in names:
        validate_read_path(name)
        parts = name.split("/")
        for index in range(1, len(parts) + 1):
            prefix = "/".join(parts[:index])
            prior = seen.setdefault(path_identity(prefix), prefix)
            if prior != prefix:
                raise ProjectPathError("PATH_ALIAS_DENIED")
