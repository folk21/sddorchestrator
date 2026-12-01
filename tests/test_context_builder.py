"""Deferred regression coverage for bounded source context and manual export."""

import hashlib
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest import TestCase

from integration.fixture_repo import fixture_git

from sddorchestrator.mo_context.api import (
    ContextError,
    ContextLimits,
    ContextRequest,
    require_disclosure,
)
from sddorchestrator.mo_context.builder import ContextBuilder
from sddorchestrator.mo_context.exporter import ManualContextExporter
from sddorchestrator.mo_sdd.api import GitSnapshot, SelectedTask
from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader

_BRANCH = "feature/manual-context"
_SPEC = "docs/specs/active/example/subspec.md"
_PLAN = "docs/specs/active/example/task_impl_plan_03_context_builder.md"
_SECTION = "### MVP01-T03\n**Task:** Context Builder\n**Feature IDs:** `CONTEXT.RULE_BASED`.\n"
_PLAN_BODY = (
    "---\ntype: GEN_CODE\ntitle: Plan\ndescription: Context plan.\n"
    "area: CODE\nrunType: DEVELOP\n---\n# Plan\n"
)


class StableGit:
    """Inject a clean status to exercise blob verification independently."""

    def inspect(self, repository: Path) -> GitSnapshot:
        return replace(LocalGitRevisionReader().inspect(repository), clean=True)


def commit_fixture(root: Path) -> str:
    fixture_git(root, "add", "-A")
    fixture_git(root, "commit", "--quiet", "-m", "Update disposable context fixture")
    return fixture_git(root, "rev-parse", "HEAD")


class DriftingGit:
    def inspect(self, repository: Path) -> GitSnapshot:
        return GitSnapshot("f" * 40, _BRANCH, True)


def make_fixture(root: Path) -> SelectedTask:
    paths = {
        "AGENTS.md": "# Root agent rules\n",
        "docs/specs/AGENTS.md": "# SDD instructions\n",
        _SPEC: "# Example sub-spec\n" + _SECTION + "### MVP01-T04\nNot selected\n",
        _PLAN: _PLAN_BODY,
        "docs/specs/feature-cross-ref.yaml": (
            "schema_version: 2\nfeatures:\n"
            "  - feature_id: CONTEXT.RULE_BASED\n"
            "    owners:\n      - src/sample/mo_owner/api.py\n"
            "    test_files:\n      - tests/test_owner.py\n"
        ),
        "src/sample/mo_owner/api.py": "def public_owner() -> int:\n    return 1\n",
        "src/sample/mo_owner/internal.py": "def private_owner() -> int:\n    return 2\n",
        "src/sample/mo_owner/nested/logic.py": "VALUE = 3\n",
        "src/sample/mo_dep/api.py": "def public_dependency() -> str:\n    return 'ok'\n",
        "src/sample/mo_dep/contract.md": "# Dependency contract\n",
        "src/sample/mo_dep/internal.py": "PRIVATE = True\n",
        "src/sample/mo_other/api.py": "OTHER = 7\n",
        "tests/test_owner.py": "def test_owner() -> None:\n    assert True\n",
        "docs/USAGE.md": "# Usage\n",
        "README.md": "# Example\n",
    }
    for name, content in paths.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    fixture_git(root, "init", "--quiet", f"--initial-branch={_BRANCH}")
    head = commit_fixture(root)
    return SelectedTask(
        task_id="MVP01-T03",
        workstream_id="example",
        base_commit=head,
        branch=_BRANCH,
        subspec_path=root / _SPEC,
        plan_path=root / _PLAN,
        task_type="GEN_CODE",
        area="CODE",
        run_type="DEVELOP",
        dependencies=("MVP01-T02",),
        requirements=("MVP01-R02",),
        feature_ids=("CONTEXT.RULE_BASED",),
        task_section=_SECTION,
        plan_text=_PLAN_BODY,
    )


class ContextBuilderTests(TestCase):
    def _build(self, root: Path, task: SelectedTask, **kwargs: Any):
        request = ContextRequest(task=task, **kwargs)
        return ContextBuilder(git=StableGit()).build(root, request)

    def test_aliased_parent_preserves_selected_task_scope(self) -> None:
        with TemporaryDirectory() as temporary:
            parent = Path(temporary) / "real"
            parent.mkdir()
            alias = Path(temporary) / "alias"
            alias.symlink_to(parent, target_is_directory=True)
            root = alias / "repo"
            root.mkdir()
            task = make_fixture(root)
            bundle = self._build(root, task)
            self.assertIn(_SPEC + "#MVP01-T03", {item.path for item in bundle.files})

    def test_symlinked_task_source_is_rejected(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            link = root / "docs/specs/active/linked"
            link.symlink_to(root / "docs/specs/active/example", target_is_directory=True)
            modified = replace(task, subspec_path=link / "subspec.md")
            with self.assertRaises(ContextError) as rejected:
                self._build(root, modified)
            self.assertEqual("SYMLINK_DENIED", rejected.exception.code)

    def test_selected_task_section_and_owning_module_only(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            bundle = self._build(root, task, dependency_modules=("src/sample/mo_dep",))
            paths = {item.path for item in bundle.files}
            self.assertIn(_SPEC + "#MVP01-T03", paths)
            self.assertIn(_PLAN, paths)
            self.assertIn("src/sample/mo_owner/internal.py", paths)
            self.assertIn("src/sample/mo_owner/nested/logic.py", paths)
            self.assertIn("src/sample/mo_dep/api.py", paths)
            self.assertIn("src/sample/mo_dep/contract.md", paths)
            self.assertIn("tests/test_owner.py", paths)
            self.assertNotIn("src/sample/mo_dep/internal.py", paths)
            self.assertEqual(_SECTION, bundle.files[0].content)
            self.assertNotIn("### MVP01-T04", "\n".join(item.content for item in bundle.files))

    def test_feature_index_cannot_grant_disclosure_of_tracked_test(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            bundle = self._build(root, task, owning_modules=("src/sample/mo_owner",))
            grants = (_SPEC, _PLAN, "AGENTS.md", "docs/specs/AGENTS.md", "src/sample/mo_owner/")
            self.assertIn("tests/test_owner.py", {item.path for item in bundle.files})
            with self.assertRaises(ContextError) as rejected:
                require_disclosure(bundle, grants)
            self.assertEqual("CONTEXT_DISCLOSURE_DENIED", rejected.exception.code)
            require_disclosure(bundle, grants + ("tests/test_owner.py",))

    def test_duplicate_feature_index_keys_are_rejected(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            index = root / "docs/specs/feature-cross-ref.yaml"
            index.write_text(index.read_text() + "    owners: []\n", encoding="utf-8")
            task = replace(task, base_commit=commit_fixture(root))
            with self.assertRaises(ContextError) as rejected:
                self._build(root, task)
            self.assertEqual("FEATURE_INDEX_INVALID", rejected.exception.code)

    def test_manifest_and_manual_snapshot_are_repeatable(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            first = self._build(root, task, dependency_modules=("src/sample/mo_dep",))
            second = self._build(root, task, dependency_modules=("src/sample/mo_dep",))
            self.assertEqual(first, second)
            self.assertEqual(first.manifest_sha256, second.manifest_sha256)
            rendered = ManualContextExporter().render(first)
            self.assertEqual(len(rendered.encode()), first.byte_count)
            self.assertIn("=== FILE: src/sample/mo_owner/internal.py ===", rendered)
            for item in first.files:
                self.assertEqual(hashlib.sha256(item.content.encode()).hexdigest(), item.sha256)

    def test_area_and_read_scope_are_separate_from_write_scope(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            with self.assertRaises(ContextError) as invalid:
                self._build(
                    root,
                    task,
                    dependency_modules=("src/sample/mo_dep",),
                    change_paths=("src/sample/mo_dep/api.py",),
                )
            self.assertEqual("CHANGE_SCOPE_DENIED", invalid.exception.code)
            tests_bundle = self._build(root, task, change_paths=("tests/test_owner.py",))
            self.assertEqual(("tests/test_owner.py",), tests_bundle.change_paths)
            docs_task = replace(task, task_type="UPD_DOCS", area="DOCS")
            docs_bundle = self._build(
                root,
                docs_task,
                owning_modules=("docs/USAGE.md",),
                discover_feature_owners=False,
            )
            self.assertIn("docs/USAGE.md", {item.path for item in docs_bundle.files})
            self.assertNotIn(
                "src/sample/mo_owner/internal.py", {item.path for item in docs_bundle.files}
            )

    def test_symlink_secret_traversal_and_binary_are_denied(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            with self.assertRaises(ContextError) as traversal:
                self._build(root, task, owning_modules=("../outside",))
            self.assertEqual("UNSAFE_PATH", traversal.exception.code)
            link = root / "src/sample/mo_owner/link.py"
            link.symlink_to(root / "src/sample/mo_dep/internal.py")
            task = replace(task, base_commit=commit_fixture(root))
            with self.assertRaises(ContextError) as symlink:
                self._build(root, task)
            self.assertEqual("SYMLINK_DENIED", symlink.exception.code)
            link.unlink()
            (root / "src/sample/mo_owner/token.json").write_text("secret", encoding="utf-8")
            task = replace(task, base_commit=commit_fixture(root))
            with self.assertRaises(ContextError) as secret:
                self._build(root, task)
            self.assertEqual("PROTECTED_PATH", secret.exception.code)
            (root / "src/sample/mo_owner/token.json").unlink()
            (root / "src/sample/mo_owner/binary.py").write_bytes(b"a\x00b")
            task = replace(task, base_commit=commit_fixture(root))
            with self.assertRaises(ContextError) as binary:
                self._build(root, task)
            self.assertEqual("BINARY_SOURCE", binary.exception.code)

    def test_budget_and_git_drift_fail_explicitly(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            with self.assertRaises(ContextError) as budget:
                ContextBuilder(StableGit(), ContextLimits(max_total_bytes=120)).build(
                    root, ContextRequest(task)
                )
            self.assertEqual("TOTAL_BUDGET_EXCEEDED", budget.exception.code)
            with self.assertRaises(ContextError) as stale:
                ContextBuilder(git=DriftingGit()).build(root, ContextRequest(task))
            self.assertEqual("STALE_REVISION", stale.exception.code)

    def test_extra_context_requires_allowlist_and_bounded_rounds(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            extra = "src/sample/mo_other/api.py"
            with self.assertRaises(ContextError) as denied:
                self._build(root, task, extra_read_paths=(extra,))
            self.assertEqual("EXTRA_CONTEXT_DENIED", denied.exception.code)
            included = self._build(
                root, task, extra_read_paths=(extra,), allowed_extra_paths=(extra,), extra_round=1
            )
            self.assertIn(extra, {item.path for item in included.files})
            with self.assertRaises(ContextError) as exhausted:
                self._build(root, task, extra_round=3)
            self.assertEqual("CONTEXT_ROUND_EXCEEDED", exhausted.exception.code)

    def test_backend_owner_and_frontend_dependency_are_separated(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            for name, content in (
                ("backend/payments/service.py", "AMOUNT = 1\n"),
                ("frontend/widgets/api.py", "WIDGET = 2\n"),
                ("frontend/widgets/contract.md", "# Widgets\n"),
                ("frontend/widgets/private.ts", "const hidden = true;\n"),
            ):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            task = replace(task, base_commit=commit_fixture(root))
            bundle = self._build(
                root,
                task,
                owning_modules=("backend/payments",),
                dependency_modules=("frontend/widgets",),
            )
            files = {item.path for item in bundle.files}
            self.assertIn("backend/payments/service.py", files)
            self.assertIn("frontend/widgets/api.py", files)
            self.assertIn("frontend/widgets/contract.md", files)
            self.assertNotIn("frontend/widgets/private.ts", files)
            self.assertNotIn("src/sample/mo_owner/internal.py", files)

    def test_ignored_python_caches_do_not_expand_module_context(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            cache = root / "src/sample/mo_owner/__pycache__"
            cache.mkdir()
            (cache / "api.cpython-312.pyc").write_bytes(b"cache")
            bundle = self._build(root, task)
            self.assertFalse(any("__pycache__" in item.path for item in bundle.files))

    def test_manual_export_is_private_and_cannot_overwrite(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            task = make_fixture(root)
            bundle = self._build(root, task)
            exporter = ManualContextExporter()
            output = Path(temporary) / "MVP01-T03-context.txt"
            self.assertEqual(output, exporter.export(bundle, output))
            self.assertEqual(exporter.render(bundle), output.read_text(encoding="utf-8"))
            self.assertEqual(0o600, output.stat().st_mode & 0o777)
            with self.assertRaises(ContextError) as overwrite:
                exporter.export(bundle, output)
            self.assertEqual("EXPORT_ALREADY_EXISTS", overwrite.exception.code)
            with self.assertRaises(ContextError) as in_checkout:
                exporter.export(bundle, root / "snapshot.txt")
            self.assertEqual("EXPORT_INSIDE_REPOSITORY", in_checkout.exception.code)

    def test_ignored_and_untracked_sources_are_not_context(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            task = make_fixture(root)
            (root / ".gitignore").write_text("private_settings.json\n", encoding="utf-8")
            task = replace(task, base_commit=commit_fixture(root))
            owner = root / "src/sample/mo_owner"
            (owner / "private_settings.json").write_text('"PRIVATE_SENTINEL"', encoding="utf-8")
            git = LocalGitRevisionReader()
            self.assertTrue(git.inspect(root).clean)
            bundle = ContextBuilder(git).build(root, ContextRequest(task))
            self.assertNotIn("PRIVATE_SENTINEL", ManualContextExporter().render(bundle))
            (owner / "untracked.py").write_text("UNTRACKED = True\n", encoding="utf-8")
            with self.assertRaises(ContextError) as dirty:
                ContextBuilder(git).build(root, ContextRequest(task))
            self.assertEqual("STALE_REVISION", dirty.exception.code)
            bundle = self._build(root, task)
            self.assertNotIn("PRIVATE_SENTINEL", ManualContextExporter().render(bundle))
            self.assertNotIn("untracked.py", ManualContextExporter().render(bundle))
            extra = "src/sample/mo_dep/api.py"
            (root / extra).unlink()
            fixture_git(root, "add", "-A", "--", extra)
            fixture_git(root, "commit", "--quiet", "-m", "Remove tracked extra")
            task = replace(task, base_commit=fixture_git(root, "rev-parse", "HEAD"))
            (root / extra).write_text("UNTRACKED = True\n", encoding="utf-8")
            with self.assertRaises(ContextError) as rejected:
                self._build(
                    root,
                    task,
                    extra_read_paths=(extra,),
                    allowed_extra_paths=(extra,),
                    extra_round=1,
                )
            self.assertEqual("SOURCE_NOT_TRACKED", rejected.exception.code)

    def test_clean_status_cannot_hide_modified_tracked_bytes(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            task = make_fixture(root)
            path = "src/sample/mo_owner/internal.py"
            fixture_git(root, "update-index", "--assume-unchanged", path)
            (root / path).write_text("PRIVATE_SENTINEL = True\n", encoding="utf-8")
            git = LocalGitRevisionReader()
            self.assertTrue(git.inspect(root).clean)
            with self.assertRaises(ContextError) as rejected:
                ContextBuilder(git).build(root, ContextRequest(task))
            self.assertEqual("SOURCE_DRIFT", rejected.exception.code)
