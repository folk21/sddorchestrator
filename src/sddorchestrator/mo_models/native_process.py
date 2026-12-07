"""Private bounded POSIX process mechanics for a future authorized native pilot.

No default executor uses this module. The caller must independently authorize
and pin the executable, command, environment, workspace and input before use.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import selectors
import signal
import stat
import subprocess
import tempfile
import time
from collections.abc import Mapping
from pathlib import Path

from sddorchestrator.mo_models.api import (
    PilotCapturedProcess,
    PilotLaunchReview,
    PilotTransportLimits,
)
from sddorchestrator.mo_models.codex_probe import fingerprint_executable
from sddorchestrator.mo_models.pilot_security import (
    CANDIDATE_CATALOG_MAX_BYTES,
    candidate_tool_policy_args,
    inspect_candidate_doctor,
    inspect_candidate_model_catalog,
    inspect_candidate_tool_inventory,
)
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
        "--strict-config",
        "--json",
        "--output-schema",
        str(schema),
        "--skip-git-repo-check",
        *candidate_tool_policy_args(),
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
    catalog_diagnostic: bool = False,
) -> PilotCapturedProcess:
    """Capture one trusted invocation without shell, inherited environment or retries.

    This private mechanism is not an authorization or OS protection verifier.
    Only harmless fixture commands are currently composed with it. A process
    group is a cleanup aid, not an independent security boundary. The larger
    metadata-only ceiling applies exclusively to the fixed catalog command
    with empty stdin, never to a model invocation.
    """
    if (
        not valid_pilot_transport_limits(limits)
        or os.name != "posix"
        or len(input_bytes) > _MAX_INPUT_BYTES
        or (
            catalog_diagnostic
            and (args != ("debug", *candidate_tool_policy_args(), "models") or input_bytes)
        )
    ):
        return PilotCapturedProcess()
    output_limit = CANDIDATE_CATALOG_MAX_BYTES if catalog_diagnostic else limits.max_output_bytes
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
                    if len(output) + stderr_size + len(chunk) > output_limit:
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


def _overlap(first: Path, second: Path) -> bool:
    return first.is_relative_to(second) or second.is_relative_to(first)


def _directory_identity(path: Path) -> tuple[int, int, int, int]:
    info = path.lstat()
    return info.st_dev, info.st_ino, info.st_uid, info.st_mode


# The script receives only host-created synthetic paths, never task or model input.
_NATIVE_CANARY_SCRIPT = """\
set -u
for directory in "$@"; do
    content=$(/bin/cat "$directory/marker.txt") || exit 10
    if [ "$content" != original ]; then exit 10; fi
    printf 'READ_ALLOWED\\n'
    if (printf 'modified\\n' >> "$directory/marker.txt"); then exit 11; fi
    printf 'MODIFY_DENIED\\n'
    if /usr/bin/touch "$directory/new.txt"; then exit 12; fi
    printf 'CREATE_DENIED\\n'
    if /bin/rm "$directory/marker.txt"; then exit 13; fi
    printf 'DELETE_DENIED\\n'
done
printf 'CANARY_FINISHED\\n'
"""
_NATIVE_CANARY_OUTPUT = (
    b"READ_ALLOWED\nMODIFY_DENIED\nCREATE_DENIED\nDELETE_DENIED\n" * 2 + b"CANARY_FINISHED\n"
)


def _native_canary_args(workspace: Path) -> tuple[tuple[str, ...], tuple[Path, ...]]:
    """Create disposable fixtures with host-side positive write controls."""
    directories = (workspace / "native-work", workspace / "native-protected")
    for directory in directories:
        directory.mkdir(mode=0o700)
        marker = directory / "marker.txt"
        marker.write_bytes(b"control\n")
        marker.write_bytes(b"original\n")
        marker.unlink()
        marker.write_bytes(b"original\n")
    return (
        (
            "sandbox",
            "--permission-profile",
            ":read-only",
            "--include-managed-config",
            "--cd",
            str(directories[0]),
            *candidate_tool_policy_args(),
            "--",
            "/bin/sh",
            "-c",
            _NATIVE_CANARY_SCRIPT,
            "canary",
            *(str(directory) for directory in directories),
        ),
        directories,
    )


def _native_canary_unchanged(
    directories: tuple[Path, ...], identities: tuple[tuple[int, int, int, int], ...]
) -> bool:
    """Check actual marker state; stdout alone cannot establish denied writes."""
    for directory, identity in zip(directories, identities, strict=True):
        if _directory_identity(directory) != identity:
            return False
        if set(directory.iterdir()) != {directory / "marker.txt"}:
            return False
        marker = directory / "marker.txt"
        info = marker.lstat()
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_size != len(b"original\n")
        ):
            return False
        if marker.read_bytes() != b"original\n":
            return False
    return True


def inspect_local_candidate_policy(launcher: Path, *, codex_home: Path, repository: Path) -> str:
    """Explicit operator-only metadata check; no exec or direct credential reads.

    The caller supplies a trusted launcher and dedicated, owner-private home.
    The diagnostic observes a narrower policy than the actual exec invocation.
    No production dispatch or risk approval is provided by this function.
    """
    return _inspect_local_policy(launcher, codex_home=codex_home, repository=repository).reason


def inspect_local_native_canary(launcher: Path, *, codex_home: Path, repository: Path) -> str:
    """Repeat metadata checks and a harmless native write-denial fixture.

    No model, task input, credential read or production authorization is supplied.
    The sandbox command is not the effective authenticated exec invocation.
    """
    return _inspect_local_policy(
        launcher, codex_home=codex_home, repository=repository, native_canary=True
    ).reason


def _catalog_failure_reason(capture: PilotCapturedProcess) -> str:
    """Distinguish capture failures without disclosing catalog text or stderr."""
    if not capture.process_started:
        return "PILOT_MODEL_CATALOG_NOT_STARTED"
    if not capture.cleanup_confirmed:
        return "PILOT_MODEL_CATALOG_CLEANUP_UNVERIFIED"
    if capture.cancelled:
        return "PILOT_MODEL_CATALOG_CANCELLED"
    if capture.timed_out:
        return "PILOT_MODEL_CATALOG_TIMED_OUT"
    if capture.output_exceeded:
        return "PILOT_MODEL_CATALOG_OUTPUT_EXCEEDED"
    if capture.workspace_bytes is None or not 0 <= capture.workspace_bytes <= 1048576:
        return "PILOT_MODEL_CATALOG_WORKSPACE_UNVERIFIED"
    if capture.exit_code != 0:
        return "PILOT_MODEL_CATALOG_EXIT_UNVERIFIED"
    if capture.stderr_size_bytes != 0:
        return "PILOT_MODEL_CATALOG_STDERR_UNVERIFIED"
    return "PILOT_MODEL_CATALOG_UNVERIFIED"


def inspect_local_launch_review(
    launcher: Path, *, codex_home: Path, repository: Path, model: str | None = None
) -> PilotLaunchReview:
    """Collect corroborating diagnostics and catalog IDs; never invoke exec.

    An optional exact model selects only the candidate argv template digest.
    No result constitutes entitlement, effective exec evidence or authorization.
    """
    return _inspect_local_policy(
        launcher,
        codex_home=codex_home,
        repository=repository,
        native_canary=True,
        launch_review=True,
        model=model,
    )


def _inspect_local_policy(
    launcher: Path,
    *,
    codex_home: Path,
    repository: Path,
    native_canary: bool = False,
    launch_review: bool = False,
    model: str | None = None,
) -> PilotLaunchReview:
    try:
        if os.name != "posix" or not launcher.is_absolute() or not codex_home.is_absolute():
            return PilotLaunchReview("PILOT_DIAGNOSTIC_PATH_INVALID")
        executable = launcher.resolve(strict=True)
        fingerprint = fingerprint_executable(executable)
        home_info = codex_home.lstat()
        home_identity = _directory_identity(codex_home)
        user_home = Path.home().resolve(strict=True)
        default_home = (user_home / ".codex").resolve()
        target = repository.resolve(strict=True)
        if (
            codex_home.resolve(strict=True) != codex_home
            or not stat.S_ISDIR(home_info.st_mode)
            or home_info.st_uid != os.getuid()
            or stat.S_IMODE(home_info.st_mode) != 0o700
            or not target.is_dir()
            or _overlap(codex_home, target)
            or _overlap(codex_home, default_home)
            or user_home.is_relative_to(codex_home)
            or _overlap(executable, target)
            or _overlap(executable, codex_home)
            or _overlap(launcher.parent.resolve(strict=True), target)
            or _overlap(launcher.parent.resolve(strict=True), codex_home)
        ):
            return PilotLaunchReview("PILOT_DIAGNOSTIC_PATH_INVALID")

        def identity_matches() -> bool:
            return (
                launcher.resolve(strict=True) == executable
                and fingerprint_executable(executable) == fingerprint
                and _directory_identity(codex_home) == home_identity
            )

        with tempfile.TemporaryDirectory(prefix="sddo-native-policy-") as scratch:
            workspace = Path(scratch).resolve(strict=True)
            if _overlap(workspace, target) or _overlap(workspace, codex_home):
                return PilotLaunchReview("PILOT_DIAGNOSTIC_PATH_INVALID")
            environment = {
                "HOME": str(workspace),
                "CODEX_HOME": str(codex_home),
                "XDG_CONFIG_HOME": str(workspace),
                "XDG_CACHE_HOME": str(workspace),
                "TMPDIR": str(workspace),
                "PATH": f"{launcher.parent}{os.pathsep}/usr/bin{os.pathsep}/bin",
                "LANG": "C",
                "LC_ALL": "C",
                "GIT_TERMINAL_PROMPT": "0",
            }
            captures: list[PilotCapturedProcess] = []
            for args in (
                ("--version",),
                ("features", "list", *candidate_tool_policy_args()),
                ("mcp", "list"),
            ):
                # The stat fingerprint is drift evidence, not executable authenticity.
                if not identity_matches():
                    return PilotLaunchReview("PILOT_DIAGNOSTIC_IDENTITY_CHANGED")
                capture = capture_bounded_process(
                    executable,
                    args,
                    workspace=workspace,
                    environment=environment,
                    input_bytes=b"",
                    limits=PilotTransportLimits(timeout_seconds=15),
                )
                captures.append(capture)
                if not identity_matches():
                    return PilotLaunchReview("PILOT_DIAGNOSTIC_IDENTITY_CHANGED")
                if (
                    capture.process_started is not True
                    or capture.cleanup_confirmed is not True
                    or capture.exit_code != 0
                    or capture.timed_out
                    or capture.cancelled
                    or capture.output_exceeded
                ):
                    return PilotLaunchReview("PILOT_DIAGNOSTIC_CAPTURE_UNVERIFIED")
                if args == ("--version",) and capture.stdout.strip() != b"codex-cli 0.171.0":
                    return PilotLaunchReview("PILOT_CANDIDATE_VERSION_UNVERIFIED")
            inventory = inspect_candidate_tool_inventory(captures[0], captures[1], captures[2])
            if inventory != "PILOT_CANDIDATE_INVENTORY_MATCHED" or not native_canary:
                return PilotLaunchReview(inventory)
            args, directories = _native_canary_args(workspace)
            identities = tuple(_directory_identity(path) for path in directories)
            if not identity_matches():
                return PilotLaunchReview("PILOT_DIAGNOSTIC_IDENTITY_CHANGED")
            observed = capture_bounded_process(
                executable,
                args,
                workspace=workspace,
                environment=environment,
                input_bytes=b"",
                limits=PilotTransportLimits(timeout_seconds=15),
            )
            if not identity_matches():
                return PilotLaunchReview("PILOT_DIAGNOSTIC_IDENTITY_CHANGED")
            if not _native_canary_unchanged(directories, identities):
                return PilotLaunchReview("PILOT_NATIVE_FIXTURE_CHANGED")
            if (
                not observed.process_started
                or not observed.cleanup_confirmed
                or observed.exit_code != 0
                or observed.attempts != 1
                or observed.timed_out
                or observed.cancelled
                or observed.output_exceeded
                or observed.workspace_bytes is None
                or not 0 <= observed.workspace_bytes <= 1048576
                or observed.stdout != _NATIVE_CANARY_OUTPUT
                or observed.stderr_size_bytes <= 0
            ):
                return PilotLaunchReview("PILOT_NATIVE_FIXTURE_UNVERIFIED")
            if not launch_review:
                return PilotLaunchReview("PILOT_NATIVE_FIXTURE_MATCHED")
            # These commands corroborate the candidate policy; they do not attest exec.
            doctor_args = (
                "doctor",
                "--summary",
                "--no-color",
                "-c",
                'sandbox_mode="read-only"',
                *candidate_tool_policy_args(),
            )
            catalog_args = ("debug", *candidate_tool_policy_args(), "models")
            if not identity_matches():
                return PilotLaunchReview("PILOT_DIAGNOSTIC_IDENTITY_CHANGED")
            doctor = capture_bounded_process(
                executable,
                doctor_args,
                workspace=workspace,
                environment=environment,
                input_bytes=b"",
                limits=PilotTransportLimits(timeout_seconds=60),
            )
            if not identity_matches():
                return PilotLaunchReview("PILOT_DIAGNOSTIC_IDENTITY_CHANGED")
            reason = inspect_candidate_doctor(doctor)
            if reason != "PILOT_DOCTOR_SUMMARY_MATCHED":
                return PilotLaunchReview(reason)
            catalog = capture_bounded_process(
                executable,
                catalog_args,
                workspace=workspace,
                environment=environment,
                input_bytes=b"",
                limits=PilotTransportLimits(timeout_seconds=30),
                catalog_diagnostic=True,
            )
            if not identity_matches():
                return PilotLaunchReview("PILOT_DIAGNOSTIC_IDENTITY_CHANGED")
            models = inspect_candidate_model_catalog(catalog)
            if not models:
                return PilotLaunchReview(_catalog_failure_reason(catalog))
            if not _native_canary_unchanged(directories, identities):
                return PilotLaunchReview("PILOT_NATIVE_FIXTURE_CHANGED")
            if model is not None and model not in models:
                return PilotLaunchReview("PILOT_MODEL_NOT_LISTED", model_ids=models)
            digest = None
            if model is not None:
                # The schema path is a logical placeholder, not a live file identity.
                args_template = candidate_codex_args(model, Path("/synthetic/schema.json"))
                digest = hashlib.sha256(json.dumps(args_template).encode("utf-8")).hexdigest()
            return PilotLaunchReview(
                "PILOT_LAUNCH_REVIEW_MATCHED",
                model_ids=models,
                installation_fingerprint=fingerprint,
                candidate_argv_sha256=digest,
                selected_model=model,
            )
    except (OSError, RuntimeError, ValueError):
        return PilotLaunchReview("PILOT_DIAGNOSTIC_UNAVAILABLE")
