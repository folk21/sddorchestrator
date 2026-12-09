"""Enforce public module boundaries and naming conventions."""

import ast
from pathlib import Path
from unittest import TestCase

from sddorchestrator.mo_context.api import ContextError
from sddorchestrator.mo_context.archive import (
    module_import_targets,
    module_map_edges,
    validate_dependency_graph,
)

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
    edges: dict[str, set[str]] = {name: set() for name in modules}
    for source in package.rglob("*.py"):
        if "__pycache__" in source.parts:
            continue
        relative = source.relative_to(package)
        if relative.parts[0] not in modules:
            if relative not in {Path("__init__.py"), Path("__main__.py"), Path("bootstrap.py")}:
                errors.append(f"Unapproved package-root source: {relative}")
            if relative == Path("__init__.py"):
                try:
                    if module_import_targets(
                        ast.parse(source.read_text(encoding="utf-8")),
                        "sddorchestrator",
                        relative,
                        modules,
                    ):
                        errors.append("Forbidden package-root re-export")
                except ContextError as exc:
                    errors.append(exc.code)
            continue
        tree = ast.parse(source.read_text(encoding="utf-8"))
        try:
            edges[relative.parts[0]].update(
                module_import_targets(tree, "sddorchestrator", relative, modules)
            )
        except ContextError as exc:
            errors.append(f"Forbidden cross-module import: {relative}: {exc.code}")
    actual = {name: frozenset(deps) for name, deps in edges.items()}
    try:
        validate_dependency_graph(actual)
        module_map = package / "MODULES.md"
        if module_map.is_file():
            declared = module_map_edges(
                module_map.read_text(encoding="utf-8"), {name: name for name in modules}
            )
            if actual != declared:
                errors.append("MODULE_MAP_STALE")
    except ContextError as exc:
        errors.append(exc.code)
    return errors


class ArchitectureTests(TestCase):
    def test_current_package_respects_module_boundaries(self) -> None:
        self.assertTrue((PACKAGE / "MODULES.md").is_file())
        self.assertEqual([], architecture_errors(PACKAGE))

    def test_module_map_grammar_preserves_columns_and_section_boundary(self) -> None:
        text = (
            "## CODE\n"
            "| `alpha` | Description | `beta` | ignored column |\n"
            "| `beta` | Description | None | ignored column |\n"
            "## Other\n"
            "| `alpha` | Ignored duplicate | None |\n"
        )
        modules = {"alpha": "alpha", "beta": "beta"}
        self.assertEqual(
            {"alpha": frozenset({"beta"}), "beta": frozenset()},
            module_map_edges(text, modules),
        )
        for invalid, code in (
            (text.replace("## CODE", "## OTHER"), "MODULE_MAP_INVALID"),
            (
                text.replace("`beta` | ignored column", "beta | ignored column"),
                "MODULE_MAP_INVALID",
            ),
            (
                text.replace("| `beta` | Description | None | ignored column |\n", ""),
                "MODULE_MAP_STALE",
            ),
        ):
            with self.subTest(code=code), self.assertRaises(ContextError) as error:
                module_map_edges(invalid, modules)
            self.assertEqual(code, error.exception.code)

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

    def test_relative_imports_reexports_and_cycles(self) -> None:
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temporary:
            base = Path(temporary)
            for name in ("mo_one", "mo_two"):
                folder = base / name
                folder.mkdir()
                (folder / "api.py").write_text("", encoding="utf-8")
                (folder / "contract.md").write_text("", encoding="utf-8")
            source = base / "mo_one" / "api.py"
            for text in (
                "from ..mo_two.internal import value",
                "from .. import mo_two",
                "from sddorchestrator import helper",
                "import sddorchestrator",
                "from sddorchestrator.bootstrap import main",
                "from sddorchestrator.mo_two.api import _private",
                "from sddorchestrator.mo_two import value",
            ):
                with self.subTest(text=text):
                    source.write_text(text, encoding="utf-8")
                    self.assertTrue(architecture_errors(base))
            source.write_text("from ..mo_two.api import value", encoding="utf-8")
            self.assertEqual([], architecture_errors(base))
            (base / "mo_two" / "api.py").write_text(
                "from ..mo_one.api import value", encoding="utf-8"
            )
            self.assertIn("MODULE_MAP_CYCLE", architecture_errors(base))

    def test_unapproved_top_level_python_helper_is_rejected(self) -> None:
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temporary:
            base = Path(temporary)
            (base / "helper.py").write_text("value = 1\n", encoding="utf-8")
            self.assertIn("Unapproved package-root source: helper.py", architecture_errors(base))

    def test_module_map_must_match_actual_graph(self) -> None:
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as temporary:
            base = Path(temporary)
            for name in ("mo_one", "mo_two"):
                folder = base / name
                folder.mkdir()
                (folder / "api.py").write_text("", encoding="utf-8")
                (folder / "contract.md").write_text("", encoding="utf-8")
            (base / "MODULES.md").write_text(
                "## CODE\n| `mo_one` | One | `mo_two` |\n| `mo_two` | Two | None |\n",
                encoding="utf-8",
            )
            self.assertIn("MODULE_MAP_STALE", architecture_errors(base))
