"""Deferred MVP02-EF-T02 tests for non-model Codex installation discovery."""

from __future__ import annotations

import errno
import os
import subprocess
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast
from unittest import TestCase
from unittest.mock import patch

from sddorchestrator.mo_models.api import (
    CapabilityState,
    ProbeCommandResult,
)
from sddorchestrator.mo_models.codex_probe import (
    CodexCliProbe,
    CodexProbeLimits,
    LocalCodexProbeTransport,
)

_NOW = datetime(2026, 11, 23, 14, 0, tzinfo=timezone.utc)
_VERSION = ProbeCommandResult(exit_code=0, stdout=b"codex-cli 0.171.0\n")
_HELP = ProbeCommandResult(exit_code=0, stdout=b"Usage: codex exec\n--json\n")


class FakeProbeTransport:
    """Return canned metadata outputs, never invoke a real process."""

    def __init__(
        self,
        version: ProbeCommandResult = _VERSION,
        help_result: ProbeCommandResult = _HELP,
        after_version: Callable[[], None] | None = None,
    ) -> None:
        self.version = version
        self.help_result = help_result
        self.after_version = after_version
        self.calls: list[tuple[Path, tuple[str, ...], int, int]] = []

    def run(
        self,
        executable: Path,
        args: tuple[str, ...],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> ProbeCommandResult:
        self.calls.append((executable, args, timeout_seconds, max_output_bytes))
        if args == ("--version",):
            if self.after_version is not None:
                self.after_version()
            return self.version
        if args == ("exec", "--help"):
            return self.help_result
        raise AssertionError("Probe tried to run an unexpected command")


def executable(root: Path) -> Path:
    """Create only a harmless filesystem identity, not a functioning CLI binary."""
    binary = root / "codex"
    binary.write_bytes(b"fixture executable identity")
    binary.chmod(0o755)
    return binary


class CodexCapabilityProbeTests(TestCase):
    def test_missing_binary_reports_unknown_without_spawn(self) -> None:
        transport = FakeProbeTransport()
        probe = CodexCliProbe(transport, locator=lambda _: None)
        result = probe.probe()
        self.assertEqual("CODEX_NOT_FOUND", result.error_code)
        self.assertEqual(CapabilityState.UNKNOWN, result.identity.verification.state)
        self.assertIsNone(result.identity.executable_path)
        self.assertEqual([], transport.calls)

    def test_version_only_does_not_prove_tool_free_mode(self) -> None:
        with TemporaryDirectory() as directory:
            binary = executable(Path(directory))
            transport = FakeProbeTransport()
            result = CodexCliProbe(
                transport, locator=lambda _: str(binary), clock=lambda: _NOW
            ).probe()
        self.assertEqual("codex_cli", result.identity.plugin_id)
        self.assertEqual("0.171.0", result.identity.version)
        self.assertEqual(CapabilityState.SUPPORTED, result.identity.verification.state)
        self.assertEqual(64, len(result.identity.installation_fingerprint or ""))
        self.assertEqual("2026-11-23T14:00:00+00:00", result.identity.observed_at_utc)
        self.assertEqual("HELP_FLAG_ONLY", result.structured_output.reason_code)
        self.assertEqual(CapabilityState.UNKNOWN, result.structured_output.state)
        self.assertEqual(CapabilityState.UNKNOWN, result.tool_free_isolation.state)
        self.assertEqual(CapabilityState.UNKNOWN, result.controlled_proposal.state)
        self.assertEqual(CapabilityState.UNKNOWN, result.isolated_agent.state)
        self.assertEqual(CapabilityState.UNKNOWN, result.usage_reporting.state)
        self.assertEqual(CapabilityState.UNKNOWN, result.model_evidence("gpt-5.6-sol").state)
        self.assertEqual(
            [("--version",), ("exec", "--help")],
            [args for _, args, _, _ in transport.calls],
        )

    def test_identity_change_invalidates_evidence(self) -> None:
        with TemporaryDirectory() as directory:
            binary = executable(Path(directory))

            def replace_binary() -> None:
                alternate = binary.with_suffix(".new")
                alternate.write_bytes(b"different installed executable")
                alternate.replace(binary)

            transport = FakeProbeTransport(after_version=replace_binary)
            result = CodexCliProbe(transport, locator=lambda _: str(binary)).probe()
            self.assertEqual("CODEX_IDENTITY_CHANGED", result.error_code)
            self.assertEqual(CapabilityState.UNKNOWN, result.identity.verification.state)
            self.assertIsNone(result.identity.version)
            self.assertEqual(1, len(transport.calls))

    def test_probe_timeout_and_output_bound(self) -> None:
        cases = (
            (ProbeCommandResult(None, timed_out=True), "CODEX_VERSION_TIMEOUT"),
            (ProbeCommandResult(0, output_exceeded=True), "CODEX_VERSION_OUTPUT_LIMIT"),
            (ProbeCommandResult(0, stdout=b"x" * 2048), "CODEX_VERSION_OUTPUT_LIMIT"),
            (ProbeCommandResult(1), "CODEX_VERSION_FAILED"),
            (ProbeCommandResult(0, stdout=b"arbitrary response"), "CODEX_VERSION_UNRECOGNIZED"),
        )
        with TemporaryDirectory() as directory:
            binary = executable(Path(directory))
            for version, expected in cases:
                with self.subTest(expected=expected):
                    probe = CodexCliProbe(
                        FakeProbeTransport(version=version),
                        locator=lambda _: str(binary),
                        limits=CodexProbeLimits(max_output_bytes=1024),
                    )
                    self.assertEqual(expected, probe.probe().error_code)

    def test_help_failure_and_invalid_timestamp_remain_unknown(self) -> None:
        with TemporaryDirectory() as directory:
            binary = executable(Path(directory))
            broken = CodexCliProbe(
                FakeProbeTransport(help_result=ProbeCommandResult(None, timed_out=True)),
                locator=lambda _: str(binary),
            ).probe()
            self.assertEqual("CODEX_HELP_TIMEOUT", broken.error_code)
            self.assertEqual(CapabilityState.UNKNOWN, broken.identity.verification.state)
            naive = CodexCliProbe(
                FakeProbeTransport(),
                locator=lambda _: str(binary),
                clock=lambda: datetime(2026, 11, 23),
            ).probe()
            self.assertEqual("CODEX_CLOCK_INVALID", naive.error_code)

    def test_probe_does_not_mutate_repository_or_git(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            binary = executable(root)
            repository = root / "repository"
            repository.mkdir()
            (repository / ".git").mkdir()
            (repository / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
            (repository / "source.py").write_text("answer = 42\n")
            before = {
                file.relative_to(repository): file.read_bytes()
                for file in repository.rglob("*")
                if file.is_file()
            }
            result = CodexCliProbe(
                FakeProbeTransport(), locator=lambda _: str(binary), clock=lambda: _NOW
            ).probe()
            after = {
                file.relative_to(repository): file.read_bytes()
                for file in repository.rglob("*")
                if file.is_file()
            }
            self.assertIsNone(result.error_code)
            self.assertEqual(before, after)

    def test_not_executable_and_disallowed_command(self) -> None:
        with TemporaryDirectory() as directory:
            binary = executable(Path(directory))
            binary.chmod(0o644)
            observed = CodexCliProbe(FakeProbeTransport(), locator=lambda _: str(binary)).probe()
            self.assertEqual("CODEX_PATH_INVALID", observed.error_code)
            with self.assertRaises(ValueError):
                LocalCodexProbeTransport().run(binary, ("exec", "example"), 2, 1024)
            with self.assertRaises(ValueError):
                CodexProbeLimits(help_timeout_seconds=20)


class ProbeTransportIsolationTests(TestCase):
    def test_real_metadata_transport_captures_both_streams(self) -> None:
        with TemporaryDirectory() as directory:
            script = Path(directory) / "codex"
            script.write_text(
                '#!/bin/sh\nprintf "codex-cli 0.171.0\\n"\nprintf "diagnostic\\n" >&2\n',
                encoding="utf-8",
            )
            script.chmod(0o755)
            observed = LocalCodexProbeTransport().run(script, ("--version",), 10, 1024)
            self.assertFalse(
                observed.unavailable or observed.timed_out,
                f"unavailable={observed.unavailable}, timed_out={observed.timed_out}, "
                f"exit_code={observed.exit_code}, "
                f"captured={len(observed.stdout) + len(observed.stderr)}, "
                f"unavailable_reason={observed.unavailable_reason}",
            )
            self.assertEqual(0, observed.exit_code)
            self.assertEqual(b"codex-cli 0.171.0\n", observed.stdout)
            self.assertEqual(b"diagnostic\n", observed.stderr)
            self.assertFalse(observed.output_exceeded)
            self.assertFalse(observed.timed_out)

    def test_real_metadata_transport_rejects_oversized_output(self) -> None:
        with TemporaryDirectory() as directory:
            script = Path(directory) / "codex"
            script.write_text(
                "#!/bin/sh\n"
                "count=0\n"
                'while [ "$count" -lt 32 ]; do\n'
                "  printf 'XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX'\n"
                "  count=$((count + 1))\n"
                "done\n",
                encoding="utf-8",
            )
            script.chmod(0o755)
            expected = subprocess.run(
                [str(script), "--version"],
                capture_output=True,
                check=True,
                timeout=10,
            )
            self.assertEqual(2048, len(expected.stdout))
            observed = LocalCodexProbeTransport().run(script, ("--version",), 10, 1024)
            self.assertTrue(
                observed.output_exceeded,
                f"exit_code={observed.exit_code}, unavailable={observed.unavailable}, "
                f"timed_out={observed.timed_out}, "
                f"captured={len(observed.stdout) + len(observed.stderr)}, "
                f"unavailable_reason={observed.unavailable_reason}",
            )
            self.assertLessEqual(len(observed.stdout) + len(observed.stderr), 1024)

    def test_group_cleanup_eperm_fails_closed_after_direct_child_reap(self) -> None:
        with TemporaryDirectory() as directory:
            script = Path(directory) / "codex"
            script.write_text(
                '#!/bin/sh\nprintf "' + "X" * 2048 + '"\nexec sleep 3\n',
                encoding="utf-8",
            )
            script.chmod(0o755)
            original_popen = subprocess.Popen
            spawned: list[subprocess.Popen[bytes]] = []

            def track_spawn(*args: Any, **kwargs: Any) -> subprocess.Popen[bytes]:
                child = cast(subprocess.Popen[bytes], original_popen(*args, **kwargs))
                spawned.append(child)
                return child

            with (
                patch(
                    "sddorchestrator.mo_models.codex_probe.os.killpg",
                    side_effect=PermissionError(errno.EPERM, "private-path-in-error"),
                ) as group_kill,
                patch(
                    "sddorchestrator.mo_models.codex_probe.subprocess.Popen",
                    side_effect=track_spawn,
                ),
            ):
                observed = LocalCodexProbeTransport().run(script, ("--version",), 5, 1024)
            group_kill.assert_called_once()
            self.assertTrue(observed.unavailable)
            self.assertEqual("cleanup:EPERM", observed.unavailable_reason)
            self.assertFalse(observed.output_exceeded)
            self.assertEqual(b"", observed.stdout)
            self.assertEqual(1, len(spawned))
            self.assertIsNotNone(spawned[0].returncode)

    def test_fixed_metadata_flags_use_private_cwd_and_sanitized_env(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / "codex"
            script.write_text(
                '#!/bin/sh\nprintf "%s|%s|%s\\n" "${OPENAI_API_KEY:-absent}" "$HOME" "$PWD"\n',
                encoding="utf-8",
            )
            script.chmod(0o755)
            with patch.dict(os.environ, {"OPENAI_API_KEY": "SHOULD_NOT_BE_INHERITED"}):
                result = LocalCodexProbeTransport().run(script, ("--version",), 10, 2048)
            self.assertFalse(
                result.unavailable or result.timed_out,
                f"unavailable={result.unavailable}, timed_out={result.timed_out}, "
                f"exit_code={result.exit_code}, "
                f"unavailable_reason={result.unavailable_reason}",
            )
            self.assertEqual(0, result.exit_code)
            secret, home, cwd = result.stdout.decode("utf-8").strip().split("|")
            self.assertEqual("absent", secret)
            self.assertNotEqual(str(root), cwd)
            self.assertEqual(Path(home).resolve(), Path(cwd).resolve())
            self.assertFalse(Path(home).exists())

    def test_spawn_failure_reports_bounded_errno_without_leaking_paths(self) -> None:
        with TemporaryDirectory() as directory:
            script = Path(directory) / "codex"
            with patch(
                "sddorchestrator.mo_models.codex_probe.subprocess.Popen",
                side_effect=PermissionError(errno.EACCES, "private-path-in-error"),
            ):
                result = LocalCodexProbeTransport().run(script, ("--version",), 10, 1024)
            self.assertTrue(result.unavailable)
            self.assertEqual("spawn:EACCES", result.unavailable_reason)
            self.assertNotIn("private-path-in-error", result.unavailable_reason or "")

    def test_operator_observed_banner_is_accepted_as_version_only(self) -> None:
        with TemporaryDirectory() as directory:
            binary = executable(Path(directory))
            transport = FakeProbeTransport(
                version=ProbeCommandResult(0, stdout=b"OpenAI Codex v0.171.0\n")
            )
            observed = CodexCliProbe(transport, locator=lambda _: str(binary)).probe()
            self.assertEqual("0.171.0", observed.identity.version)
            self.assertEqual(CapabilityState.UNKNOWN, observed.tool_free_isolation.state)
