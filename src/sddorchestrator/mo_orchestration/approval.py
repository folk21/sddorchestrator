"""Explicit owner-private, Git-pinned developer decision evidence for local CLI."""

from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path
from typing import cast

from sddorchestrator.mo_sdd.api import (
    TASK_ID,
    GitRevisionReaderProtocol,
    GitSnapshot,
    TaskAuthorization,
    TaskSelectionError,
)

_SHA = re.compile(r"[0-9a-f]{40}\Z")
_TASK = re.compile(TASK_ID)
_ALLOWED = frozenset(
    {
        "schema_version",
        "workstream_id",
        "task_id",
        "base_commit",
        "base_branch",
        "repository",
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
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            with os.fdopen(os.open(path, flags), "rb") as stream:
                info = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_nlink != 1
                    or info.st_uid != os.getuid()
                    or info.st_mode & 0o077
                ):
                    raise TaskSelectionError("AUTHORIZATION_FILE_UNSAFE")
                if info.st_size > 4096:
                    raise TaskSelectionError("AUTHORIZATION_FILE_INVALID")
                raw = stream.read(4097)
            if len(raw) > 4096:
                raise TaskSelectionError("AUTHORIZATION_FILE_INVALID")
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
        branch = record["base_branch"]
        repo = record["repository"]
        if (
            not isinstance(task_id, str)
            or not _TASK.fullmatch(task_id)
            or not isinstance(workstream, str)
            or not workstream
            or not isinstance(commit, str)
            or not _SHA.fullmatch(commit)
            or not isinstance(repo, str)
            or repo != str(root)
            or not isinstance(branch, str)
            or not branch
            or type(record["schema_version"]) is not int
            or record["schema_version"] != 2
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
        if not observed.clean or observed.head != commit or observed.branch != branch:
            raise TaskSelectionError("AUTHORIZATION_STALE")
        self._git = git
        self._decision = TaskAuthorization(
            workstream_id=workstream,
            task_id=task_id,
            requirements_approved=record["requirements_approved"] is True,
            implementation_authorized=record["implementation_authorized"] is True,
            verified_dependencies=frozenset(cast(list[str], values)),
            repository=root,
            source_commit=commit,
            source_branch=branch,
        )

    def assess(
        self, repository: Path, snapshot: GitSnapshot, workstream_id: str, task_id: str
    ) -> TaskAuthorization | None:
        if (self._decision.workstream_id, self._decision.task_id) != (workstream_id, task_id):
            return None
        if not self._decision.matches(repository, snapshot):
            raise TaskSelectionError("AUTHORIZATION_STALE")
        if not self._decision.matches(repository, self._git.inspect(repository)):
            raise TaskSelectionError("AUTHORIZATION_STALE")
        return self._decision
