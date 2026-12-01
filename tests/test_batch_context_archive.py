"""Fixture-only coverage for bounded and reproducible batch context archives."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest import TestCase
from zipfile import ZipFile, ZipInfo

from integration.fixture_repo import fixture_git

from sddorchestrator.mo_changes.api import CandidateKind, CandidatePayload, ChangeValidationError
from sddorchestrator.mo_changes.normalize import BatchCandidateNormalizer
from sddorchestrator.mo_changes.source import LocalGitIndexReader
from sddorchestrator.mo_changes.validate import ChangeSetValidator
from sddorchestrator.mo_context.api import (
    BatchContextArchiveRequest,
    BatchContextExtension,
    ContextError,
    ContextLimits,
    ContextRequest,
)
from sddorchestrator.mo_context.archive import BatchContextArchiveBuilder
from sddorchestrator.mo_context.builder import ContextBuilder
from sddorchestrator.mo_handoff.api import BatchHandoffRequest, HandoffError, HandoffRequest
from sddorchestrator.mo_handoff.batch import BatchCandidateHandoff
from sddorchestrator.mo_handoff.zip_producer import ChangeSetZipProducer
from sddorchestrator.mo_sdd.api import BatchSelectedTask, GitSnapshot, SelectedTask
from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader

_BRANCH = "feature/context-fixture"
_SPEC = "docs/specs/active/batch/subspec.md"
_PLAN = "docs/specs/active/batch/task_impl_plan_02_bounded_context_archive.md"
_SECTION = (
    "### MVP02-BT-T02\n"
    "**Task:** Context archive. **Feature IDs:** `CONTEXT.RULE_BASED`.\n"
    "#### Required outcome\nThe selected task only.\n"
)
_PLAN_TEXT = (
    "---\ntype: GEN_CODE\ntitle: Context Plan\ndescription: Focused plan.\n"
    "area: CODE\nrunType: DEVELOP\n---\n# Context Plan\n"
)
_MAP = (
    "## CODE\n"
    "| Module | Responsibility | Direct dependencies |\n"
    "| --- | --- | --- |\n"
    "| `mo_dep` | Public dependency | None |\n"
    "| `mo_other` | Unrelated module | None |\n"
    "| `mo_owner` | Owning module | `mo_dep` |\n"
    "\n## Test support\n"
)


class FakeGit:
    def __init__(self, head: str) -> None:
        self.snapshot = GitSnapshot(head, _BRANCH, True)
        self.drift = False
        self.calls = 0

    def inspect(self, repository: Path) -> GitSnapshot:
        self.calls += 1
        if self.drift and self.calls >= 3:
            return replace(self.snapshot, head="b" * 40)
        return self.snapshot


def _write(root: Path, path: str, text: str) -> None:
    destination = root / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")


def _fixture(root: Path) -> BatchSelectedTask:
    files = {
        "AGENTS.md": "# Root rules\n",
        "docs/specs/AGENTS.md": "# Specification rules\n",
        _SPEC: (
            "# Batch sub-spec\n## Requirements\nPolicy bound to workstream.\n"
            + _SECTION
            + "### MVP02-BT-T03\nUnrelated task.\n"
            + "## Activation and scope exclusions\nNo automatic Git actions.\n"
        ),
        _PLAN: _PLAN_TEXT,
        "docs/specs/feature-cross-ref.yaml": (
            "features:\n  - feature_id: CONTEXT.RULE_BASED\n"
            "    owners:\n      - src/sddorchestrator/mo_owner/api.py\n"
            "    test_files:\n      - tests/test_owner.py\n"
        ),
        "src/sddorchestrator/MODULES.md": _MAP,
        "src/sddorchestrator/mo_owner/api.py": (
            "from sddorchestrator.mo_dep.api import public_value\n"
            "def own_value() -> int:\n    return public_value()\n"
        ),
        "src/sddorchestrator/mo_owner/contract.md": "# Owner contract\n",
        "src/sddorchestrator/mo_owner/internal.py": "LOCAL = 3\n",
        "src/sddorchestrator/mo_dep/api.py": "def public_value() -> int:\n    return 7\n",
        "src/sddorchestrator/mo_dep/contract.md": "# Dependency contract\n",
        "src/sddorchestrator/mo_dep/internal.py": "PRIVATE = 99\n",
        "src/sddorchestrator/mo_other/api.py": "UNRELATED = True\n",
        "src/sddorchestrator/mo_other/contract.md": "# Unrelated contract\n",
        "src/sddorchestrator/mo_other/internal.py": "SECRET = True\n",
        "tests/test_owner.py": "def test_owner() -> None:\n    assert True\n",
        "docs/EXTRA.md": "# Independently approved extra read\n",
        "docs/SECOND.md": "# Second extra read\n",
    }
    for name, contents in files.items():
        _write(root, name, contents)
    fixture_git(root, "init", "--quiet", f"--initial-branch={_BRANCH}")
    fixture_git(root, "add", "-A")
    fixture_git(root, "commit", "--quiet", "-m", "Initialize disposable archive fixture")
    return BatchSelectedTask(
        task_id="MVP02-BT-T02",
        workstream_id="batch",
        source_commit=fixture_git(root, "rev-parse", "HEAD"),
        source_branch=_BRANCH,
        feature_branch="feature/batch-fixture",
        commit_message="Build context\n\nBounded batch context.",
        subspec_path=root / _SPEC,
        plan_path=root / _PLAN,
        task_type="GEN_CODE",
        area="CODE",
        run_type="DEVELOP",
        dependencies=("MVP02-BT-T01",),
        task_section=_SECTION,
        plan_text=_PLAN_TEXT,
        checkpoint_writes_authorized=False,
    )


class BatchContextArchiveTests(TestCase):
    def setUp(self) -> None:
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "checkout"
        self.root.mkdir()
        self.task = _fixture(self.root)
        self.git = FakeGit(self.task.source_commit)
        self.builder = BatchContextArchiveBuilder(self.git)

    def commit_fixture(self) -> None:
        fixture_git(self.root, "add", "-A")
        fixture_git(self.root, "commit", "--quiet", "-m", "Update disposable archive fixture")
        head = fixture_git(self.root, "rev-parse", "HEAD")
        self.task = replace(self.task, source_commit=head)
        self.git.snapshot = GitSnapshot(head, _BRANCH, True)

    def request(self, **options: Any) -> BatchContextArchiveRequest:
        return BatchContextArchiveRequest(
            task=self.task,
            owning_modules=("src/sddorchestrator/mo_owner",),
            change_paths=("src/sddorchestrator/mo_owner/api.py",),
            **options,
        )

    def test_selected_task_owners_and_public_direct_deps_only(self) -> None:
        result = self.builder.build(self.root, self.request())
        by_path = {item.path: item for item in result.context.files}
        self.assertEqual("direct", result.dependency_mode)
        self.assertIn("src/sddorchestrator/mo_owner/internal.py", by_path)
        self.assertIn("src/sddorchestrator/mo_dep/api.py", by_path)
        self.assertIn("src/sddorchestrator/mo_dep/contract.md", by_path)
        self.assertIn("tests/test_owner.py", by_path)
        self.assertIn(_SPEC + "#MVP02-BT-T02", by_path)
        self.assertIn(_SPEC + "#workstream", by_path)
        self.assertIn("src/sddorchestrator/MODULES.md", by_path)
        self.assertNotIn("src/sddorchestrator/mo_dep/internal.py", by_path)
        self.assertNotIn("src/sddorchestrator/mo_other/api.py", by_path)
        self.assertNotIn("### MVP02-BT-T03", "\n".join(item.content for item in by_path.values()))
        self.assertIn("Policy bound to workstream", by_path[_SPEC + "#workstream"].content)
        self.assertIn("No automatic Git actions", by_path[_SPEC + "#workstream"].content)

    def test_parent_directory_alias_preserves_task_paths(self) -> None:
        alias = self.root.parent / "alias"
        alias.symlink_to(self.root.parent, target_is_directory=True)
        aliased_root = alias / self.root.name
        aliased_task = replace(
            self.task,
            subspec_path=aliased_root / _SPEC,
            plan_path=aliased_root / _PLAN,
        )
        request = replace(self.request(), task=aliased_task)
        result = self.builder.build(aliased_root, request)
        self.assertIn(
            _SPEC + "#MVP02-BT-T02",
            {item.path for item in result.context.files},
        )
        self.assertEqual(self.task.source_commit, result.context.base_commit)

    def test_deterministic_verified_archive_and_manifest(self) -> None:
        first = self.builder.build(self.root, self.request())
        second = self.builder.build(self.root, self.request())
        self.assertEqual(first.zip_bytes, second.zip_bytes)
        self.assertEqual(first.sha256, hashlib.sha256(first.zip_bytes).hexdigest())
        with ZipFile(io.BytesIO(first.zip_bytes)) as archive:
            self.assertIsNone(archive.testzip())
            manifest_raw = archive.read("manifest.json")
            self.assertEqual(first.manifest_sha256, hashlib.sha256(manifest_raw).hexdigest())
            manifest = json.loads(manifest_raw)
            self.assertEqual(self.task.source_commit, manifest["git_sha"])
            self.assertEqual("direct", manifest["dependency_mode"])
            self.assertEqual(first.module_map_sha256, manifest["module_map_sha256"])
            for item in manifest["files"]:
                contents = archive.read(item["member"])
                self.assertEqual(item["sha256"], hashlib.sha256(contents).hexdigest())
                self.assertEqual(item["size_bytes"], len(contents))
            self.assertEqual(len(manifest["files"]) + 1, len(archive.namelist()))

    def test_no_map_uses_public_only_bounded_fallback(self) -> None:
        (self.root / "src/sddorchestrator/MODULES.md").unlink()
        self.commit_fixture()
        result = self.builder.build(self.root, self.request())
        paths = {item.path for item in result.context.files}
        self.assertEqual("fallback", result.dependency_mode)
        self.assertIsNone(result.module_map_sha256)
        self.assertIn("src/sddorchestrator/mo_other/api.py", paths)
        self.assertIn("src/sddorchestrator/mo_other/contract.md", paths)
        self.assertNotIn("src/sddorchestrator/mo_other/internal.py", paths)
        self.assertNotIn("src/sddorchestrator/mo_dep/internal.py", paths)
        with self.assertRaises(ContextError) as rejected:
            BatchContextArchiveBuilder(self.git, ContextLimits(max_files=5)).build(
                self.root, self.request()
            )
        self.assertEqual("FILE_COUNT_EXCEEDED", rejected.exception.code)

    def test_map_staleness_and_cycles_are_refused(self) -> None:
        mapping = self.root / "src/sddorchestrator/MODULES.md"
        mapping.write_text(
            _MAP.replace(
                "| `mo_owner` | Owning module | `mo_dep` |", "| `mo_owner` | Owning module | None |"
            ),
            encoding="utf-8",
        )
        self.commit_fixture()
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(self.root, self.request())
        self.assertEqual("MODULE_MAP_STALE", rejected.exception.code)
        mapping.write_text(
            _MAP.replace(
                "`mo_dep` | Public dependency | None", "`mo_dep` | Public dependency | `mo_owner`"
            ),
            encoding="utf-8",
        )
        self.commit_fixture()
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(self.root, self.request())
        self.assertEqual("MODULE_MAP_CYCLE", rejected.exception.code)

    def test_public_import_aliases_and_private_cross_module_imports(self) -> None:
        owner_api = self.root / "src/sddorchestrator/mo_owner/api.py"
        owner_api.write_text(
            "import sddorchestrator.mo_dep.api as other_api\n",
            encoding="utf-8",
        )
        self.commit_fixture()
        self.assertEqual("direct", self.builder.build(self.root, self.request()).dependency_mode)
        owner_api.write_text(
            "from sddorchestrator.mo_dep.internal import PRIVATE\n",
            encoding="utf-8",
        )
        self.commit_fixture()
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(self.root, self.request())
        self.assertEqual("MODULE_PRIVATE_IMPORT", rejected.exception.code)

    def test_allowlisted_context_expansion_does_not_change_write_scope(self) -> None:
        base = self.builder.build(self.root, self.request())
        expanded = self.builder.build(
            self.root,
            self.request(
                allowed_extra_paths=("docs/EXTRA.md",),
                symbol_paths=(("ExtraDocumentation", "docs/EXTRA.md"),),
                extension=BatchContextExtension(
                    requested_symbols=("ExtraDocumentation",), reason="Need extra docs"
                ),
                extra_round=1,
                previous=base,
            ),
        )
        self.assertEqual(base.context.change_paths, expanded.context.change_paths)
        self.assertIn("docs/EXTRA.md", {item.path for item in expanded.context.files})
        self.assertNotEqual(base.sha256, expanded.sha256)
        self.assertEqual(1, expanded.extra_round)

    def test_extra_reads_require_allowlist_and_budgets(self) -> None:
        original = self.builder.build(self.root, self.request())
        for path in ("../outside", ".env", "docs/EXTRA.md"):
            with self.subTest(path=path), self.assertRaises(ContextError):
                self.builder.build(
                    self.root,
                    self.request(
                        allowed_extra_paths=("docs/OTHER.md",),
                        extension=BatchContextExtension(
                            requested_paths=(path,), reason="Need context"
                        ),
                        extra_round=1,
                        previous=original,
                    ),
                )
        with self.assertRaises(ContextError) as rejected:
            BatchContextArchiveBuilder(self.git, max_extra_bytes=3).build(
                self.root,
                self.request(
                    allowed_extra_paths=("docs/EXTRA.md",),
                    extension=BatchContextExtension(
                        requested_paths=("docs/EXTRA.md",), reason="Need context"
                    ),
                    extra_round=1,
                    previous=original,
                ),
            )
        self.assertEqual("EXTRA_CONTEXT_BUDGET_EXCEEDED", rejected.exception.code)
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(
                self.root,
                self.request(
                    allowed_extra_paths=("docs/EXTRA.md",),
                    extension=BatchContextExtension(
                        requested_paths=("docs/EXTRA.md",), reason="Need context"
                    ),
                    extra_round=3,
                ),
            )
        self.assertEqual("CONTEXT_ROUND_EXCEEDED", rejected.exception.code)

    def test_stale_source_and_git_drift_are_refused(self) -> None:
        self.git.snapshot = replace(self.git.snapshot, head="b" * 40)
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(self.root, self.request())
        self.assertEqual("STALE_REVISION", rejected.exception.code)
        self.git.snapshot = GitSnapshot(self.task.source_commit, _BRANCH, True)
        self.git.calls = 0
        self.git.drift = True
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(self.root, self.request())
        self.assertEqual("GIT_DRIFT", rejected.exception.code)

    def test_symlink_and_invalid_owner_are_refused(self) -> None:
        root = self.root / "src/sddorchestrator"
        (root / "mo_other/internal.py").unlink()
        (root / "mo_other/internal.py").symlink_to(root / "mo_dep/api.py")
        self.commit_fixture()
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(self.root, self.request())
        self.assertEqual("SYMLINK_DENIED", rejected.exception.code)
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(
                self.root,
                BatchContextArchiveRequest(
                    task=self.task, owning_modules=("src/sddorchestrator/mo_unknown",)
                ),
            )
        self.assertEqual("OWNER_SCOPE_REQUIRED", rejected.exception.code)

    def test_successive_context_rounds_preserve_prior_reads(self) -> None:
        base = self.builder.build(self.root, self.request())
        first = self.builder.build(
            self.root,
            self.request(
                allowed_extra_paths=("docs/EXTRA.md", "docs/SECOND.md"),
                extension=BatchContextExtension(("docs/EXTRA.md",), reason="First need"),
                extra_round=1,
                previous=base,
            ),
        )
        second = self.builder.build(
            self.root,
            self.request(
                allowed_extra_paths=("docs/EXTRA.md", "docs/SECOND.md"),
                extension=BatchContextExtension(("docs/SECOND.md",), reason="Second need"),
                extra_round=2,
                previous=first,
            ),
        )
        self.assertEqual(base.context.change_paths, second.context.change_paths)
        self.assertTrue(
            {"docs/EXTRA.md", "docs/SECOND.md"} <= {item.path for item in second.context.files}
        )
        with ZipFile(io.BytesIO(second.zip_bytes)) as archive:
            manifest = json.loads(archive.read("manifest.json"))
        self.assertEqual(first.manifest_sha256, manifest["parent_manifest_sha256"])
        (self.root / "docs/EXTRA.md").write_text("# Changed after approval\n", encoding="utf-8")
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(
                self.root,
                self.request(
                    allowed_extra_paths=("docs/EXTRA.md", "docs/SECOND.md"),
                    extension=BatchContextExtension(("docs/SECOND.md",), reason="Second need"),
                    extra_round=2,
                    previous=first,
                ),
            )
        self.assertEqual("SOURCE_DRIFT", rejected.exception.code)

    def test_structured_context_request_is_bounded(self) -> None:
        from sddorchestrator.mo_context.archive import parse_context_extension

        good = parse_context_extension(
            json.dumps(
                {
                    "requested_paths": ["docs/EXTRA.md"],
                    "requested_symbols": ["ExtraDocumentation"],
                    "reason": "Need a referenced file",
                }
            )
        )
        self.assertEqual(("docs/EXTRA.md",), good.requested_paths)
        for bad in (
            '{"requested_paths":[],"requested_symbols":[],"reason":"missing"}',
            '{"requested_paths":["x"],"requested_symbols":[],"reason":"ok","extra":true}',
            '{"requested_paths":["x"],"requested_paths":[],"requested_symbols":[],"reason":"ok"}',
            "x" * 4100,
        ):
            with self.subTest(bad=bad[:25]), self.assertRaises(ContextError) as rejected:
                parse_context_extension(bad)
            self.assertEqual("CONTEXT_REQUEST_INVALID", rejected.exception.code)
        for non_text in (None, 42):
            with self.subTest(non_text=non_text), self.assertRaises(ContextError) as rejected:
                parse_context_extension(non_text)
            self.assertEqual("CONTEXT_REQUEST_INVALID", rejected.exception.code)

    def test_other_package_layout_and_generic_task_heading(self) -> None:
        old = self.root / "src/sddorchestrator"
        new = self.root / "backend/services/acme"
        new.parent.mkdir(parents=True)
        old.rename(new)
        for name in ("owner", "dep", "other"):
            (new / f"mo_{name}").rename(new / name)
        mapping = new / "MODULES.md"
        mapping.write_text(mapping.read_text().replace("mo_", ""), encoding="utf-8")
        owner = "backend/services/acme/owner"
        _write(self.root, owner + "/api.py", "from company.acme.dep.api import public_value\n")
        feature_path = self.root / "docs/specs/feature-cross-ref.yaml"
        feature_path.write_text(
            feature_path.read_text().replace("src/sddorchestrator/mo_", "backend/services/acme/"),
            encoding="utf-8",
        )
        section = self.task.task_section.replace("MVP02-BT-T02", "ACME-Q01")
        spec = self.root / _SPEC
        spec.write_text(
            spec.read_text()
            .replace("MVP02-BT-T02", "ACME-Q01")
            .replace("MVP02-BT-T03", "ACME-Q02"),
            encoding="utf-8",
        )
        _write(
            self.root,
            "docs/specs/project-layout.json",
            json.dumps(
                {
                    "source_roots": ["backend"],
                    "module_root": "backend/services/acme",
                    "import_package": "company.acme",
                }
            ),
        )
        self.task = replace(self.task, task_id="ACME-Q01", task_section=section)
        self.commit_fixture()
        request = BatchContextArchiveRequest(self.task, (owner,), change_paths=(owner + "/api.py",))
        result = self.builder.build(self.root, request)
        paths = {item.path for item in result.context.files}
        self.assertEqual("direct", result.dependency_mode)
        self.assertIn("backend/services/acme/dep/api.py", paths)
        self.assertNotIn("backend/services/acme/dep/internal.py", paths)
        self.assertIn("docs/specs/project-layout.json", paths)
        self.assertNotIn("### ACME-Q02", "\n".join(item.content for item in result.context.files))
        _write(
            self.root,
            "docs/specs/project-layout.json",
            json.dumps(
                {
                    "source_roots": ["docs"],
                    "module_root": "docs/specs",
                    "import_package": "company.acme",
                }
            ),
        )
        self.commit_fixture()
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(self.root, replace(request, task=self.task))
        self.assertEqual("TARGET_LAYOUT_INVALID", rejected.exception.code)

    def test_non_python_layout_through_context_candidate_and_review_zip(self) -> None:
        shutil.rmtree(self.root / "src")
        owner = "shared/owner"
        change = owner + "/service.kt"
        dependency = "shared/dep/public/api.kt"
        test_path = "checks/OwnerTest.kt"
        for module in ("owner", "dep", "other"):
            _write(self.root, f"shared/{module}/public/api.kt", f"interface {module.title()}Api\n")
            _write(self.root, f"shared/{module}/private.kt", "// Private implementation\n")
        _write(self.root, change, "fun value() = 1\n")
        _write(self.root, test_path, "fun testValue() = Unit\n")
        _write(self.root, "web/view.dart", "// Approved extra context\n")
        mapping = _MAP.replace("mo_", "").splitlines(keepends=True)
        mapping = [
            line[:-1] + " Navigation |\n"
            if line.startswith("| Module ")
            else line[:-1] + " --- |\n"
            if line.startswith("| --- ")
            else line[:-1] + " Public API |\n"
            if line.startswith("| `")
            else line
            for line in mapping
        ]
        _write(self.root, "shared/MODULES.md", "".join(mapping))
        _write(
            self.root,
            "docs/specs/feature-cross-ref.yaml",
            (
                "features:\n  - feature_id: CONTEXT.RULE_BASED\n"
                f"    owners: [{change}]\n    test_files: [{test_path}]\n"
            ),
        )
        layout_path = "docs/specs/project-layout.json"
        layout = {
            "source_roots": ["shared", "web"],
            "module_root": "shared",
            "import_package": None,
            "public_entrypoints": ["public/api.kt"],
            "test_roots": ["checks"],
        }
        _write(self.root, layout_path, json.dumps(layout))
        self.commit_fixture()
        git = LocalGitRevisionReader()
        index = LocalGitIndexReader()
        builder = BatchContextArchiveBuilder(git)
        request = BatchContextArchiveRequest(
            self.task,
            (owner,),
            change_paths=(change, test_path),
            allowed_extra_paths=("web/view.dart",),
        )
        base = builder.build(self.root, request)
        self.assertEqual("declared", base.dependency_mode)
        paths = {item.path for item in base.context.files}
        self.assertIn(change, paths)
        self.assertIn(dependency, paths)
        self.assertIn(test_path, paths)
        self.assertNotIn("shared/dep/private.kt", paths)
        self.assertNotIn("shared/other/public/api.kt", paths)
        extended = builder.build(
            self.root,
            replace(
                request,
                previous=base,
                extra_round=1,
                extension=BatchContextExtension(("web/view.dart",), reason="Approved extra"),
            ),
        )
        self.assertIn("web/view.dart", {item.path for item in extended.context.files})
        selected = SelectedTask(
            task_id=self.task.task_id,
            workstream_id=self.task.workstream_id,
            base_commit=self.task.source_commit,
            branch=self.task.source_branch,
            subspec_path=self.task.subspec_path,
            plan_path=self.task.plan_path,
            task_type="GEN_CODE",
            area="CODE",
            run_type="DEVELOP",
            dependencies=self.task.dependencies,
            requirements=(),
            feature_ids=("CONTEXT.RULE_BASED",),
            task_section=self.task.task_section,
            plan_text=self.task.plan_text,
        )
        single = ContextBuilder(git).build(
            self.root,
            ContextRequest(
                selected,
                owning_modules=(owner,),
                dependency_modules=("shared/dep",),
                change_paths=(change, test_path),
            ),
        )
        self.assertIn(dependency, {item.path for item in single.files})
        validator = ChangeSetValidator(git, index)
        normalizer = BatchCandidateNormalizer(git, index, validator)
        producer = ChangeSetZipProducer(git, index)
        handoff = BatchCandidateHandoff(normalizer, producer)
        old = (self.root / change).read_bytes()
        new = b"fun value() = 2\n"
        payload = json.dumps(
            {
                "changes": [
                    {
                        "action": "modify",
                        "path": change,
                        "old_sha256": hashlib.sha256(old).hexdigest(),
                        "new_content": new.decode(),
                    }
                ]
            }
        )
        archive_bytes = io.BytesIO()
        with ZipFile(archive_bytes, "w") as archive:
            member = ZipInfo(change)
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            archive.writestr(member, new)
        candidates = (
            CandidatePayload(CandidateKind.STRUCTURED, self.task.source_commit, payload),
            CandidatePayload(
                CandidateKind.UNIFIED_DIFF,
                self.task.source_commit,
                f"--- a/{change}\n+++ b/{change}\n@@ -1 +1 @@\n-fun value() = 1\n+fun value() = 2\n",
            ),
            CandidatePayload(CandidateKind.ZIP, self.task.source_commit, archive_bytes.getvalue()),
        )
        for i, candidate in enumerate(candidates):
            with self.subTest(kind=candidate.kind):
                destination = self.root.parent / f"review-{i}.zip"
                result = handoff.produce(
                    BatchHandoffRequest(base.context, self.task, candidate, destination)
                )
                self.assertEqual((change,), result.files)
                with ZipFile(destination) as archive:
                    self.assertEqual(new, archive.read(f"{self.root.name}/{change}"))
        self.assertEqual(old, (self.root / change).read_bytes())
        self.assertTrue(git.inspect(self.root).clean)
        # A caller cannot widen or omit the committed layout at the change/ZIP boundary.
        entry = next(item for item in base.context.files if item.path == layout_path)
        altered = json.dumps({**layout, "source_roots": ["shared", "web", "foreign"]})
        forged = replace(
            entry, content=altered, sha256=hashlib.sha256(altered.encode()).hexdigest()
        )
        other_files = tuple(item for item in base.context.files if item.path != layout_path)
        changes = normalizer.normalize(base.context, candidates[0])
        for files in (other_files, other_files + (forged,)):
            fake = replace(base.context, files=files)
            with self.assertRaises(ChangeValidationError):
                normalizer.normalize(fake, candidates[0])
            with self.assertRaises(HandoffError):
                producer.produce(
                    HandoffRequest(
                        fake, changes, self.root.parent / "forged.zip", self.task.commit_message
                    )
                )
        self.assertFalse((self.root.parent / "forged.zip").exists())
        (self.root / "shared/MODULES.md").unlink()
        self.commit_fixture()
        with self.assertRaises(ContextError) as rejected:
            builder.build(self.root, replace(request, task=self.task))
        self.assertEqual("MODULE_MAP_REQUIRED", rejected.exception.code)

    def test_ignored_module_map_and_extra_file_never_enter_archive(self) -> None:
        mapping = self.root / "src/sddorchestrator/MODULES.md"
        mapping.unlink()
        _write(self.root, ".gitignore", "MODULES.md\nprivate_settings.json\n")
        self.commit_fixture()
        mapping.write_text("PRIVATE_SENTINEL", encoding="utf-8")
        private = "src/sddorchestrator/mo_owner/private_settings.json"
        _write(self.root, private, "PRIVATE_SENTINEL")
        base = self.builder.build(self.root, self.request())
        self.assertEqual("fallback", base.dependency_mode)
        self.assertNotIn(b"PRIVATE_SENTINEL", base.zip_bytes)
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(
                self.root,
                self.request(
                    allowed_extra_paths=(private,),
                    extension=BatchContextExtension((private,), reason="Extra"),
                    extra_round=1,
                    previous=base,
                ),
            )
        self.assertEqual("SOURCE_NOT_TRACKED", rejected.exception.code)

    def test_extension_cannot_add_an_owner(self) -> None:
        base = self.builder.build(self.root, self.request())
        extension = self.request(
            allowed_extra_paths=("docs/EXTRA.md",),
            extension=BatchContextExtension(("docs/EXTRA.md",), reason="Extra"),
            extra_round=1,
            previous=base,
        )
        with self.assertRaises(ContextError) as rejected:
            self.builder.build(
                self.root,
                replace(
                    extension,
                    owning_modules=extension.owning_modules + ("src/sddorchestrator/mo_other",),
                ),
            )
        self.assertEqual("CONTEXT_ROUND_MISMATCH", rejected.exception.code)
