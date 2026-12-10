"""Safe path selection, bounded source reads and read-only index inspection."""

from __future__ import annotations

import os
import re
import stat
import subprocess
from pathlib import Path

from sddorchestrator.mo_changes.api import ChangeValidationError
from sddorchestrator.mo_project.api import (
    GIT_REGULAR_MODES,
    PinnedSource,
    ProjectPathError,
    TargetLayout,
    check_path_spelling,
    validate_write_path,
)

_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
# Reuse the project-owned set of admitted regular Git modes.
TRACKED_MODES = GIT_REGULAR_MODES


def validate_path(value: object, area: str, layout: TargetLayout = TargetLayout()) -> str:
    try:
        return validate_write_path(value, area, layout)
    except ProjectPathError as exc:
        raise ChangeValidationError(exc.code) from exc


def candidate_path(root: Path, name: str) -> Path:
    """Reject symlinked ancestors, symlink leaves and special file types."""
    try:
        check_path_spelling(root, name)
    except ProjectPathError as exc:
        raise ChangeValidationError(exc.code) from exc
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
            if before.st_nlink != 1:
                raise ChangeValidationError("PATH_ALIAS_DENIED")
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
                env={
                    **{
                        key: value
                        for key, value in os.environ.items()
                        if not key.startswith("GIT_")
                    },
                    "GIT_OPTIONAL_LOCKS": "0",
                    "GIT_TERMINAL_PROMPT": "0",
                    "GIT_NO_REPLACE_OBJECTS": "1",
                },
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

    def verify_source(
        self, repository: Path, commit: str, path: str, content: bytes | None
    ) -> None:
        try:
            source = PinnedSource(repository, commit, (path,))
            if content is None:
                if source.has(path) or source.paths_under(path):
                    raise ChangeValidationError("ADD_TARGET_EXISTS")
            else:
                source.verify(path, content)
        except ProjectPathError as exc:
            raise ChangeValidationError(exc.code) from exc
