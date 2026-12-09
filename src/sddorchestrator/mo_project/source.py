"""Read and verify bounded regular source against one committed Git tree."""

from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess
from pathlib import Path

from sddorchestrator.mo_project.paths import (
    SOURCE_SUFFIXES,
    ProjectPathError,
    check_path_spelling,
    validate_read_path,
)


def safe_resolve(root: Path, name: str) -> Path:
    relative = Path(validate_read_path(name))
    check_path_spelling(root, name)
    candidate = root
    for part in relative.parts:
        candidate = candidate / part
        if candidate.is_symlink():
            raise ProjectPathError("SYMLINK_DENIED")
    if not candidate.resolve(strict=False).is_relative_to(root):
        raise ProjectPathError("UNSAFE_PATH")
    return candidate


def _read_worktree_source(root: Path, name: str, max_bytes: int) -> str:
    path = safe_resolve(root, name)
    try:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(path, flags), "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise ProjectPathError("NOT_REGULAR_FILE")
            if info.st_nlink != 1:
                raise ProjectPathError("PATH_ALIAS_DENIED")
            if info.st_size > max_bytes:
                raise ProjectPathError("FILE_BUDGET_EXCEEDED")
            raw = stream.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raise ProjectPathError("FILE_BUDGET_EXCEEDED")
        if b"\x00" in raw:
            raise ProjectPathError("BINARY_SOURCE")
        return raw.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise ProjectPathError("SOURCE_UNAVAILABLE") from exc


# Git tree/index mode for a regular non-executable file.
GIT_REGULAR_MODE = "100644"

# Git tree/index mode for a regular executable file.
GIT_EXECUTABLE_MODE = "100755"

# Only these modes can represent tracked regular source content.
GIT_REGULAR_MODES = frozenset({GIT_REGULAR_MODE, GIT_EXECUTABLE_MODE})

# Git tree mode for a symbolic link, never admitted as source.
_GIT_SYMLINK_MODE = "120000"

# Exact object identifiers accepted for SHA-1 and SHA-256 Git repositories.
_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


class PinnedSource:
    """Enumerate one committed tree and verify exact working-file blob identities."""

    def __init__(self, root: Path, commit: str, paths: tuple[str, ...] = ()) -> None:
        if not _SHA.fullmatch(commit):
            raise ProjectPathError("TASK_IDENTITY_INVALID")
        for name in paths:
            validate_read_path(name)
        self.root = root
        self._commit = commit
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
        try:
            result = subprocess.run(
                [
                    "git",
                    "--literal-pathspecs",
                    "ls-tree",
                    "-r",
                    "-z",
                    "--full-tree",
                    commit,
                    "--",
                    *paths,
                ],
                cwd=root,
                env=env,
                capture_output=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ProjectPathError("GIT_UNAVAILABLE") from exc
        if result.returncode:
            raise ProjectPathError("GIT_UNAVAILABLE")
        if len(result.stdout) > 8 * 1024 * 1024:
            raise ProjectPathError("TREE_BUDGET_EXCEEDED")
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
            raise ProjectPathError("GIT_TREE_INVALID") from exc

    def has(self, name: str) -> bool:
        validate_read_path(name)
        return name in self._entries

    def paths_under(self, directory: str) -> tuple[str, ...]:
        validate_read_path(directory)
        prefix = directory + "/"
        return tuple(sorted(name for name in self._entries if name.startswith(prefix)))

    def _regular_oid(self, name: str) -> str:
        entry = self._entries.get(validate_read_path(name))
        if entry is None:
            raise ProjectPathError("SOURCE_NOT_TRACKED")
        mode, oid = entry
        if mode == _GIT_SYMLINK_MODE:
            raise ProjectPathError("SYMLINK_DENIED")
        if mode not in GIT_REGULAR_MODES:
            raise ProjectPathError("NOT_REGULAR_FILE")
        return oid

    def verify(self, name: str, raw: bytes) -> None:
        """Require regular tracked content to match the selected Git blob."""
        oid = self._regular_oid(name)
        blob = b"blob " + str(len(raw)).encode("ascii") + b"\x00" + raw
        actual = hashlib.new("sha1" if len(self._commit) == 40 else "sha256", blob).hexdigest()
        if actual != oid:
            raise ProjectPathError("SOURCE_DRIFT")

    def read(self, name: str, max_bytes: int) -> str:
        self._regular_oid(name)
        text = _read_worktree_source(self.root, name, max_bytes)
        self.verify(name, text.encode("utf-8"))
        return text

    def module_files(self, module: str) -> tuple[str, ...]:
        directory = safe_resolve(self.root, module)
        if not directory.is_dir():
            raise ProjectPathError("OWNER_UNAVAILABLE")
        paths = self.paths_under(module)
        if not paths:
            raise ProjectPathError("OWNER_UNAVAILABLE")
        if len(paths) > 256:
            raise ProjectPathError("MODULE_SCOPE_TOO_LARGE")
        files: list[str] = []
        for name in paths:
            path = Path(validate_read_path(name))
            mode, _ = self._entries[name]
            if mode == _GIT_SYMLINK_MODE:
                raise ProjectPathError("SYMLINK_DENIED")
            if mode not in GIT_REGULAR_MODES:
                raise ProjectPathError("NOT_REGULAR_FILE")
            safe_resolve(self.root, name)
            if path.suffix.lower() in SOURCE_SUFFIXES:
                files.append(name)
        return tuple(files)
