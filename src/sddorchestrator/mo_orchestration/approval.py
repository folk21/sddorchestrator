"""Explicit owner-private, Git-pinned developer decision evidence for local CLI."""

from __future__ import annotations

import json
import re
import stat
from pathlib import Path
from typing import cast

from sddorchestrator.mo_sdd.api import (
    GitRevisionReaderProtocol,
    TaskAuthorization,
    TaskSelectionError,
)

_SHA = re.compile(r"[0-9a-f]{40}\Z")
_TASK = re.compile(r"MVP01-T[0-9]{2}\Z")
_ALLOWED = frozenset(
    {
        "schema_version",
        "workstream_id",
        "task_id",
        "base_commit",
        "requirements_approved",
        "implementation_authorized",
        "verified_dependencies",
    }
)


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise TaskSelectionError("AUTHORIZATION_FILE_INVALID")
        result[key] = value
    return result


class OperatorApprovalFile:
    """Read one independently supplied operator decision; never create approval state."""

    def __init__(self, repository: Path, path: Path, git: GitRevisionReaderProtocol) -> None:
        root = repository.expanduser().resolve()
        if not path.is_absolute() or path.is_symlink():
            raise TaskSelectionError("AUTHORIZATION_FILE_UNSAFE")
        target = path.resolve(strict=False)
        if target.is_relative_to(root):
            raise TaskSelectionError("AUTHORIZATION_FILE_UNSAFE")
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & 0o077:
                raise TaskSelectionError("AUTHORIZATION_FILE_UNSAFE")
            if info.st_size > 4096:
                raise TaskSelectionError("AUTHORIZATION_FILE_INVALID")
            raw = path.read_bytes()
        except OSError as exc:
            raise TaskSelectionError("AUTHORIZATION_FILE_UNAVAILABLE") from exc
        try:
            parsed: object = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        except (ValueError, UnicodeDecodeError) as exc:
            raise TaskSelectionError("AUTHORIZATION_FILE_INVALID") from exc
        if not isinstance(parsed, dict):
            raise TaskSelectionError("AUTHORIZATION_FILE_INVALID")
        record = cast(dict[str, object], parsed)
        if frozenset(record) != _ALLOWED:
            raise TaskSelectionError("AUTHORIZATION_FILE_INVALID")
        task_id = record["task_id"]
        workstream = record["workstream_id"]
        commit = record["base_commit"]
        deps = record["verified_dependencies"]
        if (
            not isinstance(task_id, str)
            or not _TASK.fullmatch(task_id)
            or not isinstance(workstream, str)
            or not workstream
            or not isinstance(commit, str)
            or not _SHA.fullmatch(commit)
            or type(record["schema_version"]) is not int
            or record["schema_version"] != 1
            or type(record["requirements_approved"]) is not bool
            or type(record["implementation_authorized"]) is not bool
            or not isinstance(deps, list)
        ):
            raise TaskSelectionError("AUTHORIZATION_FILE_INVALID")
        values = cast(list[object], deps)
        if any(not isinstance(item, str) or not _TASK.fullmatch(item) for item in values):
            raise TaskSelectionError("AUTHORIZATION_FILE_INVALID")
        if len(values) != len(set(cast(list[str], values))):
            raise TaskSelectionError("AUTHORIZATION_FILE_INVALID")
        observed = git.inspect(root)
        if not observed.clean or observed.head != commit:
            raise TaskSelectionError("AUTHORIZATION_STALE")
        self._decision = TaskAuthorization(
            workstream_id=workstream,
            task_id=task_id,
            requirements_approved=record["requirements_approved"] is True,
            implementation_authorized=record["implementation_authorized"] is True,
            verified_dependencies=frozenset(cast(list[str], values)),
        )

    def assess(self, workstream_id: str, task_id: str) -> TaskAuthorization | None:
        if (self._decision.workstream_id, self._decision.task_id) != (workstream_id, task_id):
            return None
        return self._decision
