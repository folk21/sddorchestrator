"""Private bounded POSIX process mechanics for a future authorized native pilot.

No default executor uses this module. The caller must independently authorize
and pin the executable, command, environment, workspace and input before use.
"""

from __future__ import annotations

import os
import re
import selectors
import signal
import stat
import subprocess
import time
from collections.abc import Mapping
from pathlib import Path

from sddorchestrator.mo_models.api import PilotCapturedProcess, PilotTransportLimits
from sddorchestrator.mo_models.pilot_transport import valid_pilot_transport_limits

_MAX_INPUT_BYTES = 262144
_MAX_WORKSPACE_ENTRIES = 4096


def candidate_codex_args(model: str, schema: Path) -> tuple[str, ...]:
    """Build a candidate 0.171.0 argv; metadata is not effective-policy proof."""
    if (
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", model) is None
        or not schema.is_absolute()
    ):
        raise ValueError("PILOT_INVOCATION_INVALID")
    return (
        "exec",
        "--model",
        model,
        "--sandbox",
        "read-only",
        "--ephemeral",
        "--ignore-user-config",
        "--ignore-rules",
        "--json",
        "--output-schema",
        str(schema),
        "--skip-git-repo-check",
        "-c",
        'approval_policy="never"',
        "--color",
        "never",
        "-",
    )


def _workspace_bytes(root: Path, maximum: int, deadline: float) -> int | None:
    """Bound inspection of regular scratch files; links and special files fail closed."""
    pending = [root]
    count = total = 0
    try:
        while pending:
            if time.monotonic() >= deadline:
                return None
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    count += 1
                    if count > _MAX_WORKSPACE_ENTRIES or time.monotonic() >= deadline:
                        return None
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISDIR(info.st_mode):
                        pending.append(Path(entry.path))
                    elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                        total += info.st_size
                        if total > maximum:
                            return total
                    else:
                        return None
    except OSError:
        return None
    return total


def _stop_group(process: subprocess.Popen[bytes]) -> bool:
    """Reap the child and check its group; do not claim containment of escaped children."""
    confirmed = True
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError:
        confirmed = False
        try:
            process.kill()
        except OSError:
            pass
    try:
        process.wait(timeout=1)
    except (OSError, subprocess.TimeoutExpired):
        confirmed = False
    try:
        os.killpg(process.pid, 0)
    except ProcessLookupError:
        pass
    except OSError:
        confirmed = False
    else:
        confirmed = False
    for stream in (process.stdin, process.stdout, process.stderr):
        if stream is not None:
            try:
                stream.close()
            except OSError:
                confirmed = False
    return confirmed


def capture_bounded_process(
    executable: Path,
    args: tuple[str, ...],
    *,
    workspace: Path,
    environment: Mapping[str, str],
    input_bytes: bytes,
    limits: PilotTransportLimits,
) -> PilotCapturedProcess:
    """Capture one trusted invocation without shell, inherited environment or retries.

    This private mechanism is not an authorization or OS protection verifier.
    Only harmless fixture commands are currently composed with it. A process
    group is a cleanup aid, not an independent security boundary.
    """
    if (
        not valid_pilot_transport_limits(limits)
        or os.name != "posix"
        or len(input_bytes) > _MAX_INPUT_BYTES
    ):
        return PilotCapturedProcess()
    try:
        info = workspace.lstat()
        if (
            not executable.is_absolute()
            or executable.resolve(strict=True) != executable
            or not workspace.is_absolute()
            or workspace.resolve(strict=True) != workspace
            or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o700
        ):
            return PilotCapturedProcess()
    except (OSError, RuntimeError):
        return PilotCapturedProcess()
    start = time.monotonic()
    deadline = start + limits.timeout_seconds
    size = _workspace_bytes(workspace, limits.max_workspace_bytes, deadline)
    if size is None or size > limits.max_workspace_bytes or time.monotonic() >= deadline:
        return PilotCapturedProcess()
    process: subprocess.Popen[bytes] | None = None
    output = bytearray()
    stderr_size = 0
    position = 0
    timed_out = cancelled = exceeded = failed = False
    cleanup = False
    exit_code: int | None = None
    elapsed = 0
    try:
        process = subprocess.Popen(
            [str(executable), *args],
            cwd=workspace,
            env=dict(environment),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
            shell=False,
        )
        assert process.stdin is not None and process.stdout is not None
        assert process.stderr is not None
        with selectors.SelectSelector() as selector:
            for stream in (process.stdin, process.stdout, process.stderr):
                os.set_blocking(stream.fileno(), False)
            if input_bytes:
                selector.register(process.stdin, selectors.EVENT_WRITE, "stdin")
            else:
                process.stdin.close()
            selector.register(process.stdout, selectors.EVENT_READ, "stdout")
            selector.register(process.stderr, selectors.EVENT_READ, "stderr")
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    timed_out = True
                    break
                for key, _ in selector.select(min(remaining, 0.1)):
                    if time.monotonic() >= deadline:
                        timed_out = True
                        break
                    try:
                        if key.data == "stdin":
                            position += os.write(key.fd, input_bytes[position : position + 4096])
                            if position == len(input_bytes):
                                selector.unregister(key.fd)
                                process.stdin.close()
                            continue
                        chunk = os.read(key.fd, 4096)
                    except BlockingIOError:
                        continue
                    except BrokenPipeError:
                        failed = True
                        break
                    if not chunk:
                        selector.unregister(key.fd)
                        continue
                    if len(output) + stderr_size + len(chunk) > limits.max_output_bytes:
                        exceeded = True
                        break
                    if key.data == "stdout":
                        output.extend(chunk)
                    else:
                        stderr_size += len(chunk)
                if timed_out or exceeded or failed:
                    break
                size = _workspace_bytes(workspace, limits.max_workspace_bytes, deadline)
                if time.monotonic() >= deadline:
                    timed_out = True
                    break
                if size is None or size > limits.max_workspace_bytes:
                    failed = True
                    break
        if not (timed_out or exceeded or failed):
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    timed_out = True
                    break
                exit_code = process.poll()
                if exit_code is not None:
                    break
                size = _workspace_bytes(workspace, limits.max_workspace_bytes, deadline)
                if time.monotonic() >= deadline:
                    timed_out = True
                    break
                if size is None or size > limits.max_workspace_bytes:
                    failed = True
                    break
                time.sleep(min(remaining, 0.05))
    except KeyboardInterrupt:
        cancelled = True
    except (OSError, ValueError, subprocess.SubprocessError):
        failed = True
    finally:
        elapsed = int((time.monotonic() - start) * 1000)
        if process is not None:
            cleanup = _stop_group(process)
    if process is None:
        return PilotCapturedProcess(cancelled=cancelled)
    # A failed read, write or inspection must not be treated as successful exit.
    if failed:
        exit_code = None
    final_size = _workspace_bytes(workspace, limits.max_workspace_bytes, time.monotonic() + 1)
    if size is not None and size > limits.max_workspace_bytes:
        final_size = max(size, final_size or 0)
    return PilotCapturedProcess(
        stdout=bytes(output),
        stderr_size_bytes=stderr_size,
        exit_code=exit_code,
        process_started=True,
        timed_out=timed_out,
        cancelled=cancelled,
        output_exceeded=exceeded,
        cleanup_confirmed=cleanup,
        attempts=1,
        elapsed_ms=elapsed,
        workspace_bytes=final_size,
    )
