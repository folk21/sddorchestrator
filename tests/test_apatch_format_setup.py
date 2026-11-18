"""Regression tests for non-destructive local formatter setup."""

import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/enable-apatch-fmt.py"


class ApatchFormatterTests(TestCase):
    def test_existing_checks_are_preserved_and_formatter_is_idempotent(self) -> None:
        spec = importlib.util.spec_from_file_location("enable_apatch_fmt", SCRIPT)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with TemporaryDirectory() as temporary:
            config = Path(temporary) / "config.yaml"
            config.write_text(
                'schema_version: 1\nchecks:\n  - ["sh", "./run-tests.sh"]\n', encoding="utf-8"
            )
            self.assertTrue(module.enable_formatter(config))
            self.assertFalse(module.enable_formatter(config))
            content = config.read_text(encoding="utf-8")
            self.assertIn('checks:\n  - ["sh", "./run-tests.sh"]', content)
            self.assertIn('format_commands:\n  - ["sh", "./run-format.sh"]', content)

    def test_conflicting_format_settings_are_not_replaced(self) -> None:
        spec = importlib.util.spec_from_file_location("enable_apatch_fmt_2", SCRIPT)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with TemporaryDirectory() as temporary:
            config = Path(temporary) / "config.yaml"
            content = 'schema_version: 1\nchecks: []\nformat_commands:\n  - ["other"]\n'
            config.write_text(content, encoding="utf-8")
            with self.assertRaises(ValueError):
                module.enable_formatter(config)
            self.assertEqual(content, config.read_text(encoding="utf-8"))
