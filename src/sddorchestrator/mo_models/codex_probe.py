"""Non-model Codex CLI discovery with bounded, installation-pinned evidence."""

from __future__ import annotations

import errno
import hashlib
import os
import re
import selectors
import shutil
import signal
import stat
import subprocess
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from sddorchestrator.mo_models.api import (
    CapabilityEvidence,
    CapabilityState,
    ExecutorCapabilities,
    ExecutorIdentity,
    ProbeCommandResult,
    ProbeTransportProtocol,
)

_VERSION = re.compile(
    r"(?:codex-cli|(?:openai\s+)?codex(?:\s+cli)?)\s+v?"
    r"(\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.]+)?)\Z",
    flags=re.IGNORECASE,
)
_ALLOWED = frozenset({("--version",), ("exec", "--help")})


@dataclass(frozen=True)
class CodexProbeLimits:
    """Small upper bounds for CLI discovery, not model execution budgets."""

    version_timeout_seconds: int = 5
    help_timeout_seconds: int = 5
    max_output_bytes: int = 16384

    def __post_init__(self) -> None:
        if not (
            1 <= self.version_timeout_seconds <= 15
            and 1 <= self.help_timeout_seconds <= 15
            and 1024 <= self.max_output_bytes <= 65536
        ):
            raise ValueError("CODEX_PROBE_LIMIT_INVALID")


def _unavailable_reason(phase: str, error: OSError | subprocess.SubprocessError) -> str:
    """Return a bounded failure category without paths or exception messages."""
    if isinstance(error, OSError) and error.errno is not None:
        return f"{phase}:{errno.errorcode.get(error.errno, 'OS_ERROR')}"
    return f"{phase}:SUBPROCESS_ERROR"


class LocalCodexProbeTransport:
    """Execute only metadata flags in a private temporary cwd and clean environment."""

    def run(
        self,
        executable: Path,
        args: tuple[str, ...],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> ProbeCommandResult:
        if args not in _ALLOWED or not (1 <= timeout_seconds <= 15):
            raise ValueError("CODEX_PROBE_COMMAND_DENIED")
        if not (1024 <= max_output_bytes <= 65536):
            raise ValueError("CODEX_PROBE_LIMIT_INVALID")

        captured = (bytearray(), bytearray())
        exceeded = False
        timed_out = False
        phase = "setup"
        try:
            with tempfile.TemporaryDirectory(prefix="sddorchestrator-codex-probe-") as private:
                env = {
                    "HOME": private,
                    "CODEX_HOME": private,
                    "XDG_CONFIG_HOME": private,
                    "XDG_CACHE_HOME": private,
                    "TMPDIR": private,
                    "PATH": f"{executable.parent}{os.pathsep}/usr/bin{os.pathsep}/bin",
                    "LC_ALL": "C",
                    "LANG": "C",
                    "GIT_TERMINAL_PROMPT": "0",
                }
                process: subprocess.Popen[bytes] | None = None
                try:
                    phase = "spawn"
                    process = subprocess.Popen(
                        [str(executable), *args],
                        cwd=private,
                        env=env,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        start_new_session=True,
                    )
                    assert process.stdout is not None and process.stderr is not None
                    deadline = time.monotonic() + timeout_seconds
                    # Use select for POSIX pipes instead of the platform-default kqueue.
                    phase = "register"
                    with selectors.SelectSelector() as selector:
                        selector.register(process.stdout, selectors.EVENT_READ, 0)
                        selector.register(process.stderr, selectors.EVENT_READ, 1)
                        while selector.get_map():
                            remaining = deadline - time.monotonic()
                            if remaining <= 0:
                                timed_out = True
                                break
                            phase = "select"
                            ready = selector.select(timeout=min(remaining, 0.2))
                            for key, _ in ready:
                                phase = "read"
                                chunk = os.read(key.fd, 4096)
                                if not chunk:
                                    selector.unregister(key.fileobj)
                                    continue
                                total = len(captured[0]) + len(captured[1]) + len(chunk)
                                if total > max_output_bytes:
                                    exceeded = True
                                    break
                                channel = key.data
                                if not isinstance(channel, int) or channel not in (0, 1):
                                    raise ValueError("CODEX_PROBE_CHANNEL_INVALID")
                                captured[channel].extend(chunk)
                            if exceeded:
                                break
                    if not timed_out and not exceeded:
                        phase = "wait"
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            timed_out = True
                        else:
                            try:
                                process.wait(timeout=remaining)
                            except subprocess.TimeoutExpired:
                                timed_out = True
                    return ProbeCommandResult(
                        exit_code=process.returncode,
                        stdout=bytes(captured[0]),
                        stderr=bytes(captured[1]),
                        timed_out=timed_out,
                        output_exceeded=exceeded,
                    )
                except (OSError, subprocess.SubprocessError) as error:
                    return ProbeCommandResult(
                        exit_code=None,
                        unavailable=True,
                        unavailable_reason=_unavailable_reason(phase, error),
                    )
                finally:
                    phase = "cleanup"
                    if process is not None:
                        _cleanup_probe_process(process, output_exceeded=exceeded)
        except (OSError, subprocess.SubprocessError) as error:
            return ProbeCommandResult(
                exit_code=None,
                unavailable=True,
                unavailable_reason=_unavailable_reason(phase, error),
            )


def _cleanup_probe_process(process: subprocess.Popen[bytes], *, output_exceeded: bool) -> None:
    """Reap the probe without hiding a failed process-group cleanup."""
    try:
        if output_exceeded and process.poll() is None:
            # A fast metadata command may have exited before its output was read.
            try:
                process.wait(timeout=0.25)
            except subprocess.TimeoutExpired:
                pass
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            except OSError:
                # Reap the direct child even if group termination is denied.
                # The caller still reports cleanup as unavailable.
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                process.wait(timeout=1)
                raise
            process.wait(timeout=1)
    finally:
        if process.stdout is not None:
            process.stdout.close()
        if process.stderr is not None:
            process.stderr.close()


def fingerprint_executable(path: Path) -> str:
    """Fingerprint resolved path and stat identity, not binary contents or code signing."""
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or not os.access(path, os.X_OK):
        raise OSError("Not a regular executable")
    detail = f"{path}\0{info.st_dev}\0{info.st_ino}\0{info.st_size}\0{info.st_mtime_ns}"
    return hashlib.sha256(detail.encode("utf-8")).hexdigest()


def _failure_code(result: ProbeCommandResult, phase: str, limit: int) -> str | None:
    if result.timed_out:
        return f"CODEX_{phase}_TIMEOUT"
    if result.output_exceeded or len(result.stdout) + len(result.stderr) > limit:
        return f"CODEX_{phase}_OUTPUT_LIMIT"
    if result.unavailable or result.exit_code is None:
        return f"CODEX_{phase}_UNAVAILABLE"
    if result.exit_code != 0:
        return f"CODEX_{phase}_FAILED"
    return None


class CodexCliProbe:
    """Read installation identity, never run a model or authorize any execution mode."""

    def __init__(
        self,
        transport: ProbeTransportProtocol | None = None,
        *,
        locator: Callable[[str], str | None] = shutil.which,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        limits: CodexProbeLimits = CodexProbeLimits(),
    ) -> None:
        self.transport = transport if transport is not None else LocalCodexProbeTransport()
        self.locator = locator
        self.clock = clock
        self.limits = limits

    def probe(self) -> ExecutorCapabilities:
        """Return bounded observations; unavailable and contradictory inputs fail closed."""

        def unknown(code: str, *, path: str | None = None) -> ExecutorCapabilities:
            return ExecutorCapabilities(
                identity=ExecutorIdentity(plugin_id="codex_cli", executable_path=path),
                error_code=code,
            )

        try:
            found = self.locator("codex")
        except (OSError, ValueError):
            return unknown("CODEX_NOT_FOUND")
        if not found:
            return unknown("CODEX_NOT_FOUND")
        try:
            path = Path(found).resolve(strict=True)
            before = fingerprint_executable(path)
        except (OSError, ValueError, RuntimeError):
            return unknown("CODEX_PATH_INVALID")

        try:
            version_result = self.transport.run(
                path,
                ("--version",),
                self.limits.version_timeout_seconds,
                self.limits.max_output_bytes,
            )
        except (OSError, ValueError, RuntimeError):
            return unknown("CODEX_VERSION_UNAVAILABLE", path=str(path))
        try:
            if before != fingerprint_executable(path):
                return unknown("CODEX_IDENTITY_CHANGED")
        except (OSError, ValueError):
            return unknown("CODEX_IDENTITY_CHANGED")
        failed = _failure_code(version_result, "VERSION", self.limits.max_output_bytes)
        if failed:
            return unknown(failed, path=str(path))
        try:
            version_text = version_result.stdout.decode("utf-8", errors="strict").strip()
        except UnicodeDecodeError:
            return unknown("CODEX_VERSION_UNRECOGNIZED", path=str(path))
        match = _VERSION.fullmatch(version_text)
        if match is None:
            return unknown("CODEX_VERSION_UNRECOGNIZED", path=str(path))
        version = match.group(1)

        try:
            help_result = self.transport.run(
                path,
                ("exec", "--help"),
                self.limits.help_timeout_seconds,
                self.limits.max_output_bytes,
            )
        except (OSError, ValueError, RuntimeError):
            return unknown("CODEX_HELP_UNAVAILABLE", path=str(path))
        try:
            if before != fingerprint_executable(path):
                return unknown("CODEX_IDENTITY_CHANGED")
        except (OSError, ValueError):
            return unknown("CODEX_IDENTITY_CHANGED")

        failed = _failure_code(help_result, "HELP", self.limits.max_output_bytes)
        if failed:
            return unknown(failed, path=str(path))
        try:
            help_text = help_result.stdout.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            return unknown("CODEX_HELP_UNRECOGNIZED", path=str(path))
        if not help_text.strip():
            return unknown("CODEX_HELP_UNRECOGNIZED", path=str(path))
        try:
            observed_at = self.clock()
            if observed_at.tzinfo is None or observed_at.utcoffset() is None:
                return unknown("CODEX_CLOCK_INVALID", path=str(path))
            timestamp = observed_at.astimezone(timezone.utc).isoformat()
        except (ValueError, OverflowError, TypeError):
            return unknown("CODEX_CLOCK_INVALID", path=str(path))
        identity = ExecutorIdentity(
            plugin_id="codex_cli",
            executable_path=str(path),
            version=version,
            verification=CapabilityEvidence(
                CapabilityState.SUPPORTED, source="local-executable-stat-and-version"
            ),
            installation_fingerprint=before,
            observed_at_utc=timestamp,
        )
        return ExecutorCapabilities(
            identity=identity,
            structured_output=CapabilityEvidence(
                CapabilityState.UNKNOWN,
                source="codex-exec-help",
                reason_code=(
                    "HELP_FLAG_ONLY" if "--json" in help_text else "HELP_FEATURE_UNVERIFIED"
                ),
            ),
            tool_free_isolation=CapabilityEvidence(
                CapabilityState.UNKNOWN,
                source="non-executing-probe",
                reason_code="TOOL_FREE_ISOLATION_UNVERIFIED",
            ),
            usage_reporting=CapabilityEvidence(
                CapabilityState.UNKNOWN,
                source="non-executing-probe",
                reason_code="USAGE_NOT_OBSERVED",
            ),
        )
