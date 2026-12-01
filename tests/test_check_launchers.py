"""Check launchers select one explicit environment and never install dependencies."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase


class CheckLauncherTests(TestCase):
    def setUp(self) -> None:
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.trace = self.root / "commands.txt"
        source = Path(__file__).resolve().parents[1]
        for name in ("run-format.sh", "run-tests.sh", "scripts/check-python.sh"):
            target = self.root / name
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(source / name, target)
        self.env = dict(os.environ)
        self.env.pop("SDDO_PYTHON", None)
        self.env.pop("VIRTUAL_ENV", None)
        self.env["TRACE"] = str(self.trace)
        self.env["PREFLIGHT_EXIT"] = "0"

    def interpreter(self, name: str) -> Path:
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(
            "#!/bin/sh\n"
            'printf "%s|%s\\n" "$0" "$*" >> "$TRACE"\n'
            'if [ "$1" = "-B" ] && [ "$2" = "-" ]; then\n'
            "    cat >/dev/null\n"
            '    exit "$PREFLIGHT_EXIT"\n'
            "fi\n"
            "exit 0\n",
            encoding="utf-8",
        )
        path.chmod(0o700)
        return path

    def invoke(self, script: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", script],
            cwd=self.root,
            env=self.env,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )

    def test_format_uses_project_environment_without_activation(self) -> None:
        python = self.interpreter(".venv/bin/python3")
        result = self.invoke("run-format.sh")
        self.assertEqual(0, result.returncode, result.stderr)
        lines = self.trace.read_text(encoding="utf-8").splitlines()
        self.assertEqual(3, len(lines))
        self.assertTrue(all(line.startswith(f"{python}|") for line in lines))
        self.assertIn("|-B - ruff", lines[0])
        self.assertIn("|-m ruff check --fix", lines[1])

    def test_check_uses_explicit_override_for_every_stage(self) -> None:
        self.interpreter("active/bin/python3")
        self.env["VIRTUAL_ENV"] = str(self.root / "active")
        python = self.interpreter("explicit python")
        self.env["SDDO_PYTHON"] = str(python)
        result = self.invoke("run-tests.sh")
        self.assertEqual(0, result.returncode, result.stderr)
        lines = self.trace.read_text(encoding="utf-8").splitlines()
        self.assertEqual(7, len(lines))
        self.assertTrue(all(line.startswith(f"{python}|") for line in lines))
        self.assertIn("|-B - yaml jsonschema ruff pyright pytest", lines[0])
        self.assertIn("|-m pyright", lines[-2])
        self.assertIn("|-B -m pytest", lines[-1])

    def test_missing_or_failed_preflight_never_runs_a_formatter(self) -> None:
        missing = self.invoke("run-format.sh")
        self.assertNotEqual(0, missing.returncode)
        self.assertIn("Check interpreter unavailable", missing.stderr)
        self.assertFalse(self.trace.exists())
        self.interpreter(".venv/bin/python3")
        self.env["PREFLIGHT_EXIT"] = "1"
        failed = self.invoke("run-format.sh")
        self.assertNotEqual(0, failed.returncode)
        self.assertEqual(1, len(self.trace.read_text(encoding="utf-8").splitlines()))

    def test_real_preflight_reports_missing_dependency(self) -> None:
        self.env["SDDO_PYTHON"] = sys.executable
        result = subprocess.run(
            ["sh", "-c", ". ./scripts/check-python.sh; select_check_python sddo_absent_fixture"],
            cwd=self.root,
            env=self.env,
            text=True,
            capture_output=True,
            timeout=10,
            check=False,
        )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("Missing check dependencies: sddo_absent_fixture", result.stderr)
        self.assertIn("pip install", result.stderr)
