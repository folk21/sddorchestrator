"""Authoritative project path classification and conservative alias rejection."""

import json
import os
import re
import stat
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import cast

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
        ".kts",
        ".dart",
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
TARGET_LAYOUT_PATH = "docs/specs/project-layout.json"
_OPERATOR_PATHS = frozenset(
    {
        "docs/specs/STATE.json",
        "docs/specs/state.schema.json",
        "docs/specs/feature-cross-ref.schema.json",
        TARGET_LAYOUT_PATH,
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


@dataclass(frozen=True)
class TargetLayout:
    """Committed navigation metadata; never an authorization to read or write."""

    source_roots: frozenset[str] = SOURCE_ROOTS
    module_root: str | None = None
    import_package: str | None = None
    public_entrypoints: tuple[str, ...] = ("api.py", "contract.md")
    test_roots: frozenset[str] = frozenset({"tests"})


def parse_target_layout(text: str) -> TargetLayout:
    """Decode the bounded layout protocol, rejecting unsafe or ambiguous roots."""

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ProjectPathError("TARGET_LAYOUT_INVALID")
            result[key] = value
        return result

    def names(raw: object) -> tuple[str, ...]:
        if not isinstance(raw, list):
            raise ProjectPathError("TARGET_LAYOUT_INVALID")
        values = cast(list[object], raw)
        if not 1 <= len(values) <= 32:
            raise ProjectPathError("TARGET_LAYOUT_INVALID")
        result = tuple(validate_read_path(value) for value in values)
        if len(set(map(path_identity, result))) != len(result):
            raise ProjectPathError("TARGET_LAYOUT_INVALID")
        return result

    try:
        if len(text.encode("utf-8")) > 4096:
            raise ProjectPathError("TARGET_LAYOUT_INVALID")
        raw: object = json.loads(text, object_pairs_hook=unique)
        if not isinstance(raw, dict):
            raise ProjectPathError("TARGET_LAYOUT_INVALID")
        data = cast(dict[str, object], raw)
        required = {"source_roots", "module_root", "import_package"}
        if not required <= data.keys() or data.keys() - required - {
            "public_entrypoints",
            "test_roots",
        }:
            raise ProjectPathError("TARGET_LAYOUT_INVALID")
        roots = frozenset(names(data["source_roots"]))
        tests = frozenset(names(data.get("test_roots", ["tests"])))
        root_ids = {path_identity(name) for name in roots}
        test_ids = {path_identity(name) for name in tests}
        if (
            any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name) for name in roots | tests)
            or root_ids & (test_ids | {"docs", "tests"})
            or test_ids & {"docs"}
        ):
            raise ProjectPathError("TARGET_LAYOUT_INVALID")
        module = validate_read_path(data["module_root"])
        package = data["import_package"]
        if module.split("/")[0] not in roots or (
            package is not None
            and (
                not isinstance(package, str)
                or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*", package)
            )
        ):
            raise ProjectPathError("TARGET_LAYOUT_INVALID")
        public = names(data.get("public_entrypoints", ["api.py", "contract.md"]))
        if (
            any(
                Path(name).suffix.lower() not in SOURCE_SUFFIXES or Path(name).name == "AGENTS.md"
                for name in public
            )
            or (package is None and "public_entrypoints" not in data)
            or (package is not None and "api.py" not in public)
        ):
            raise ProjectPathError("TARGET_LAYOUT_INVALID")
        check_path_set(public)
        return TargetLayout(roots, module, package, public, tests)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ProjectPathError("TARGET_LAYOUT_INVALID") from exc


def validate_write_path(value: object, area: str, layout: TargetLayout = TargetLayout()) -> str:
    """Apply global protection and area rules; callers still enforce explicit scope."""
    name = validate_read_path(value)
    parts = name.split("/")
    filename = parts[-1]
    if filename == "AGENTS.md" or name in _OPERATOR_PATHS:
        raise ProjectPathError("PROTECTED_PATH")
    if Path(filename).suffix.lower() not in SOURCE_SUFFIXES:
        raise ProjectPathError("UNSUPPORTED_FILE_TYPE")
    if area == "CODE":
        valid = (
            parts[0] in layout.source_roots
            and path_identity(parts[0]) not in {"docs", "tests"}
            and len(parts) >= (3 if layout.module_root is None else 2)
        ) or (
            parts[0] in layout.test_roots
            and path_identity(parts[0]) != "docs"
            and len(parts) >= 2
            and (
                layout.module_root is not None
                or (filename.startswith("test_") and filename.endswith(".py"))
            )
        )
    elif area == "DOCS":
        valid = name == "README.md" or (parts[0] == "docs" and len(parts) >= 2)
    elif area == "E2E_TESTS":
        valid = (
            parts[0] in layout.test_roots and path_identity(parts[0]) != "docs" and len(parts) >= 2
        )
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
