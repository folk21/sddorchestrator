"""Exclusive OS-level lock for one source repository's local task operations."""

from __future__ import annotations

import fcntl
import os
import stat
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from sddorchestrator.mo_orchestration.api import LoopError


@contextmanager
def exclusive_run_lock(repository: Path, lock_path: Path) -> Generator[None, None, None]:
    """Hold a private nonblocking lock; never create it inside the checkout."""
    root = repository.expanduser().resolve()
    if not lock_path.is_absolute() or lock_path.resolve(strict=False).is_relative_to(root):
        raise LoopError("LOCK_PATH_INVALID")
    # The directory inode is independent of a caller's choice of lock filename.
    # Retain the private file lock for compatibility with existing local clients.
    try:
        root_descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as exc:
        raise LoopError("LOCK_UNAVAILABLE") from exc
    try:
        try:
            fcntl.flock(root_descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise LoopError("PROJECT_BUSY") from exc
        except OSError as exc:
            raise LoopError("LOCK_UNAVAILABLE") from exc
        with _private_lock(lock_path):
            yield
    finally:
        os.close(root_descriptor)


@contextmanager
def _private_lock(lock_path: Path) -> Generator[None, None, None]:
    parent = lock_path.parent
    try:
        if (
            parent.is_symlink()
            or not parent.is_dir()
            or parent.stat().st_mode & 0o077
            or parent.stat().st_uid != os.getuid()
        ):
            raise LoopError("LOCK_DIRECTORY_UNSAFE")
        if lock_path.is_symlink():
            raise LoopError("LOCK_PATH_UNSAFE")
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(lock_path, flags, 0o600)
    except OSError as exc:
        raise LoopError("LOCK_UNAVAILABLE") from exc
    try:
        info = os.fstat(descriptor)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_mode & 0o077
            or info.st_uid != os.getuid()
        ):
            raise LoopError("LOCK_PATH_UNSAFE")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError, OSError) as exc:
            raise LoopError("PROJECT_BUSY") from exc
        yield
    finally:
        os.close(descriptor)
