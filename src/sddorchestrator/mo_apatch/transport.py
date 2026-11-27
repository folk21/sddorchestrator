"""Read-only Git preflight and bounded external process transport for apatch."""

from __future__ import annotations

import os
import re
import selectors
import signal
import subprocess
import time
from pathlib import Path

from sddorchestrator.mo_apatch.api import ApatchError, CommandResult, GitState
from sddorchestrator.mo_apatch.recovery import valid_branch

_SHA = re.compile(r"[0-9a-f]{40}\Z")


class LocalGitStateReader:
    """Inspect Git without modifying the checkout or replacing apatch's Git lifecycle."""

    def inspect(self, repository: Path) -> GitState:
        def read(*args: str) -> str:
            try:
                result = subprocess.run(
                    ["git", *args],
                    cwd=repository,
                    capture_output=True,
                    timeout=10,
                    check=False,
                    env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"},
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise ApatchError("GIT_UNAVAILABLE") from exc
            if result.returncode != 0 or len(result.stdout) > 8192:
                raise ApatchError("GIT_UNAVAILABLE")
            return result.stdout.decode("utf-8", errors="strict").strip()

        try:
            resolved = repository.resolve(strict=True)
            top = Path(read("rev-parse", "--show-toplevel")).resolve(strict=True)
            head = read("rev-parse", "--verify", "HEAD")
            branch = read("symbolic-ref", "--quiet", "--short", "HEAD")
            dirty = read("status", "--porcelain=v1", "--untracked-files=all")
        except (OSError, UnicodeError) as exc:
            raise ApatchError("GIT_UNAVAILABLE") from exc
        if (
            top != resolved
            or _SHA.fullmatch(head) is None
            or (not valid_branch(branch) and branch not in {"main", "master"})
        ):
            raise ApatchError("GIT_IDENTITY_INVALID")
        return GitState(head=head, branch=branch, clean=not dirty)


class SubprocessApatchTransport:
    """Use a fixed argv, bounded process output and process-group timeout cleanup."""

    def __init__(self, executable: str = "apatch") -> None:
        if executable != "apatch":
            raise ApatchError("EXECUTABLE_NOT_APPROVED")
        self.executable = executable

    def run(
        self,
        repository: Path,
        args: tuple[str, ...],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> CommandResult:
        if timeout_seconds <= 0 or not 1024 <= max_output_bytes <= 131072:
            raise ApatchError("TRANSPORT_LIMIT_INVALID")
        process: subprocess.Popen[bytes] | None = None
        captured: list[bytearray] = [bytearray(), bytearray()]
        timed_out = False
        exceeded = False
        try:
            process = subprocess.Popen(
                [self.executable, *args],
                cwd=repository,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
                env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            )
            assert process.stdout is not None and process.stderr is not None
            deadline = time.monotonic() + timeout_seconds
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ, 0)
                selector.register(process.stderr, selectors.EVENT_READ, 1)
                while selector.get_map():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        timed_out = True
                        break
                    for key, _ in selector.select(timeout=min(remaining, 0.25)):
                        chunk = os.read(key.fd, 4096)
                        if not chunk:
                            selector.unregister(key.fileobj)
                            continue
                        total = len(captured[0]) + len(captured[1]) + len(chunk)
                        if total > max_output_bytes:
                            exceeded = True
                            break
                        channel: object = key.data
                        if not isinstance(channel, int) or channel not in (0, 1):
                            raise ApatchError("TRANSPORT_CHANNEL_INVALID")
                        captured[channel].extend(chunk)
                    if exceeded:
                        break
            if not timed_out and not exceeded:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    timed_out = True
                else:
                    try:
                        process.wait(timeout=remaining)
                    except subprocess.TimeoutExpired:
                        timed_out = True
        except OSError as exc:
            raise ApatchError("APATCH_UNAVAILABLE") from exc
        finally:
            if process is not None:
                if process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
                if process.stdout is not None:
                    process.stdout.close()
                if process.stderr is not None:
                    process.stderr.close()
        return CommandResult(
            exit_code=process.returncode if process is not None else None,
            stdout=bytes(captured[0]).decode("utf-8", errors="replace"),
            stderr=bytes(captured[1]).decode("utf-8", errors="replace"),
            timed_out=timed_out,
            output_exceeded=exceeded,
        )
