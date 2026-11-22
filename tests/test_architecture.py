"""Enforce public module boundaries and naming conventions."""

import ast
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src/sddorchestrator"


def architecture_errors(package: Path) -> list[str]:
    errors: list[str] = []
    modules = {
        folder.name
        for folder in package.iterdir()
        if folder.is_dir()
        and not folder.name.startswith("__")
        and (
            (folder / "contract.md").is_file()
            or any(
                "__pycache__" not in source.relative_to(folder).parts
                for source in folder.rglob("*.py")
            )
        )
    }
    for module in sorted(modules):
        folder = package / module
        if not module.startswith("mo_"):
            errors.append(f"Unprefixed module: {module}")
        for required in ("api.py", "contract.md"):
            if not (folder / required).is_file():
                errors.append(f"{module}: missing {required}")
    for source in package.rglob("*.py"):
        if "__pycache__" in source.parts:
            continue
        tree = ast.parse(source.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                parts = node.module.split(".")
                if len(parts) >= 3 and parts[0] == "sddorchestrator" and parts[1] in modules:
                    owner = source.relative_to(package).parts[0]
                    target = parts[1]
                    if owner != target and owner != "bootstrap.py" and parts[2] != "api":
                        errors.append(
                            f"Forbidden cross-module import: {source.name} -> {node.module}"
                        )
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    parts = alias.name.split(".")
                    if len(parts) >= 3 and parts[0] == "sddorchestrator" and parts[1] in modules:
                        owner = source.relative_to(package).parts[0]
                        if owner != parts[1] and owner != "bootstrap.py" and parts[2] != "api":
                            errors.append(
                                f"Forbidden cross-module import: {source.name} -> {alias.name}"
                            )
    return errors


class ArchitectureTests(TestCase):
    def test_current_package_respects_module_boundaries(self) -> None:
        self.assertEqual([], architecture_errors(PACKAGE))

    def test_unprefixed_module_is_rejected(self) -> None:
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temporary:
            base = Path(temporary)
            (base / "bad_module").mkdir()
            (base / "bad_module" / "implementation.py").write_text("", encoding="utf-8")
            self.assertTrue(any("Unprefixed" in issue for issue in architecture_errors(base)))

    def test_removed_module_directories_and_caches_are_not_packages(self) -> None:
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temporary:
            base = Path(temporary)
            for name in ("m_apatch", "m_context"):
                (base / name / "__pycache__").mkdir(parents=True)
                (base / name / "__pycache__" / "api.cpython-313.pyc").write_bytes(b"cached")
            self.assertEqual([], architecture_errors(base))
            (base / "m_context" / "api.py").write_text("", encoding="utf-8")
            self.assertIn("Unprefixed module: m_context", architecture_errors(base))

    def test_cross_module_private_import_is_rejected(self) -> None:
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temporary:
            base = Path(temporary)
            for name in ("mo_one", "mo_two"):
                target = base / name
                target.mkdir()
                (target / "api.py").write_text("", encoding="utf-8")
                (target / "contract.md").write_text("", encoding="utf-8")
            (base / "mo_one" / "implementation.py").write_text(
                "from sddorchestrator.mo_two.private import Internal\n", encoding="utf-8"
            )
            issues = architecture_errors(base)
            self.assertTrue(any("Forbidden" in issue for issue in issues))
