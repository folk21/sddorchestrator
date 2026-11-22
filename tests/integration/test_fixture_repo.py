"""Check that disposable Git fixtures ignore operator-specific Git settings."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from .fixture_repo import prepare_repository


class GitFixtureIsolationTests(TestCase):
    def test_commit_ignores_global_hooks_signing_and_template(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("Git is required for disposable repository acceptance")
        with TemporaryDirectory() as directory:
            base = Path(directory)
            template = base / "custom-template"
            hooks = template / "hooks"
            hooks.mkdir(parents=True)
            hook = hooks / "pre-commit"
            hook.write_text(
                "#!/bin/sh\nprintf 'called' > .unwanted-hook\nexit 73\n",
                encoding="utf-8",
            )
            hook.chmod(0o755)
            config = base / "global.gitconfig"
            config.write_text(
                f"[core]\n\thooksPath = {hooks}\n[commit]\n\tgpgsign = true\n",
                encoding="utf-8",
            )
            repository = base / "repo"
            with patch.dict(
                os.environ,
                {
                    "GIT_CONFIG_GLOBAL": str(config),
                    "GIT_TEMPLATE_DIR": str(template),
                    "GIT_CONFIG_COUNT": "2",
                    "GIT_CONFIG_KEY_0": "core.hooksPath",
                    "GIT_CONFIG_VALUE_0": str(hooks),
                    "GIT_CONFIG_KEY_1": "commit.gpgSign",
                    "GIT_CONFIG_VALUE_1": "true",
                },
            ):
                prepare_repository(repository)
            self.assertFalse((repository / ".unwanted-hook").exists())
            self.assertEqual(
                "Initialize disposable SDD fixture",
                subprocess.run(
                    ["git", "-C", str(repository), "log", "-1", "--format=%s"],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=10,
                ).stdout.strip(),
            )
