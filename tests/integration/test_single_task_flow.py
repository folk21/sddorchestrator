"""MVP01-A01/A02/A03/A05/A06: compose real local boundaries end to end."""

from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_changes.source import LocalGitIndexReader
from sddorchestrator.mo_changes.validate import ChangeSetValidator
from sddorchestrator.mo_context.builder import ContextBuilder
from sddorchestrator.mo_context.exporter import ManualContextExporter
from sddorchestrator.mo_handoff.zip_producer import ChangeSetZipProducer
from sddorchestrator.mo_models.api import (
    ModelReply,
    ModelRequest,
    ModelResult,
    ReplyKind,
    RunStatus,
)
from sddorchestrator.mo_orchestration.api import (
    LoopStatus,
    TaskContextScope,
    TaskRunRequest,
)
from sddorchestrator.mo_orchestration.runner import TaskContextService, TaskLoop
from sddorchestrator.mo_sdd.api import TaskSelectionError
from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader, TaskSelector
from sddorchestrator.mo_storage.api import UsageSource
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

from .fixture_repo import (
    CHANGE,
    OWNER,
    SPEC,
    FixtureApproval,
    ProposedFileModel,
    prepare_repository,
)


class SingleTaskAcceptanceTests(TestCase):
    def setUp(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("Git is required for disposable repository acceptance")
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.private = Path(temporary.name)
        self.root = self.private / "repo"
        prepare_repository(self.root)
        self.git = LocalGitRevisionReader()
        self.store_path = self.private / "evidence.db"
        self.store = SqliteRunStore(self.store_path)
        self.addCleanup(self.store.close)
        self.model = ProposedFileModel()
        self.output = self.private / "sddorchestrator-PATCH-fixture-acceptance.zip"
        self.approval = FixtureApproval()

    def service(self) -> TaskContextService:
        return TaskContextService(
            TaskSelector(self.approval, self.git),
            ContextBuilder(self.git),
            ManualContextExporter(),
        )

    def scope(self) -> TaskContextScope:
        return TaskContextScope(
            owning_modules=(OWNER,),
            dependency_modules=("src/sample/mo_dep",),
            change_paths=(CHANGE,),
            discover_feature_owners=False,
        )

    def loop(self) -> TaskLoop:
        index = LocalGitIndexReader()
        return TaskLoop(
            self.service(),
            self.model,
            ChangeSetValidator(self.git, index),
            ChangeSetZipProducer(self.git, index),
            self.store,
        )

    def request(self) -> TaskRunRequest:
        return TaskRunRequest(
            repository=self.root,
            scope=self.scope(),
            model="fixture-model",
            handoff_destination=self.output,
            commit_message="Implement fixture task\n\nProduce one verified addition.",
            runtime_lock=self.private / "run.lock",
        )

    def test_successful_approved_task_produces_zip(self) -> None:
        before = (self.root / "docs/specs/STATE.json").read_bytes()
        git_before = self.git.inspect(self.root)
        report = self.loop().run(self.request())
        self.assertEqual(LoopStatus.REVIEW_REQUIRED, report.status)
        self.assertEqual((CHANGE,), report.changed_paths)
        self.assertEqual(git_before.head, report.base_commit)
        handoff_path = report.handoff_path
        if handoff_path is None:
            raise AssertionError("Successful run must include a handoff path")
        self.assertEqual(
            self.output.resolve(strict=True),
            Path(handoff_path).resolve(strict=True),
        )
        self.assertEqual(
            hashlib.sha256(self.output.read_bytes()).hexdigest(), report.handoff_sha256
        )
        with zipfile.ZipFile(self.output) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(
                {f"repo/{CHANGE}", "repo/.apatch/params.json"},
                set(archive.namelist()),
            )
            params = json.loads(archive.read("repo/.apatch/params.json"))
            self.assertEqual(self.output.name, params["patch_file"])
            self.assertEqual(git_before.head, params["base_commit"])
            self.assertEqual("feature/acceptance-fixture", params["feature_branch"])
            self.assertNotIn("patch_sha256", params)
        self.assertFalse((self.root / CHANGE).exists())
        self.assertEqual(before, (self.root / "docs/specs/STATE.json").read_bytes())
        self.assertTrue(self.git.inspect(self.root).clean)
        self.assertIsNotNone(report.run_id)
        if report.run_id is None:
            self.fail("Run was not persisted")
        self.store.close()
        reopened = SqliteRunStore(self.store_path)
        self.addCleanup(reopened.close)
        persisted = reopened.get_run(report.run_id)
        self.assertIsNotNone(persisted)
        if persisted is not None:
            self.assertEqual("REVIEW_REQUIRED", persisted.status)
            self.assertEqual(git_before.head, persisted.base_commit)
        usage = reopened.get_usage(report.run_id, 1)
        self.assertIsNotNone(usage)
        if usage is not None:
            self.assertEqual(UsageSource.UNKNOWN, usage.source)
            self.assertIsNone(usage.input_tokens)
        self.assertEqual((CHANGE,), reopened.list_changes(report.run_id)[0].changed_paths)

    def test_only_selected_pair_and_allowlisted_files(self) -> None:
        bundle = self.service().prepare(self.root, self.scope())
        files = {file.path: file for file in bundle.files}
        self.assertIn(f"{SPEC}#MVP01-T02", files)
        self.assertNotIn("MVP01-T03", files[f"{SPEC}#MVP01-T02"].content)
        self.assertIn("docs/specs/active/example/" + "task_impl_plan_02_example.md", files)
        self.assertIn(f"{OWNER}/api.py", files)
        self.assertIn("src/sample/mo_dep/api.py", files)
        self.assertIn("src/sample/mo_dep/contract.md", files)
        self.assertNotIn("src/sample/mo_dep/private.py", files)
        self.assertNotIn("src/sample/mo_other/private.py", files)
        manual = ManualContextExporter().render(bundle)
        self.assertEqual(len(manual.encode("utf-8")), bundle.byte_count)
        for file in bundle.files:
            self.assertEqual(hashlib.sha256(file.content.encode()).hexdigest(), file.sha256)
        self.assertEqual(bundle, self.service().prepare(self.root, self.scope()))

    def test_offline_manual_snapshot_matches_provider_context(self) -> None:
        bundle = self.service().prepare(self.root, self.scope())
        exporter = ManualContextExporter()
        expected = exporter.render(bundle).encode("utf-8")
        destination = self.private / "manual-context.txt"

        exported = exporter.export(bundle, destination)

        self.assertEqual(destination, exported)
        self.assertEqual(expected, destination.read_bytes())
        self.assertEqual(bundle.byte_count, len(expected))
        self.assertEqual(0, destination.stat().st_mode & 0o077)
        self.assertEqual([], self.model.contexts)
        self.assertTrue(self.git.inspect(self.root).clean)
        self.assertIn(f"manifest_sha256: {bundle.manifest_sha256}", expected.decode("utf-8"))
        self.assertNotIn(b"src/sample/mo_other/private.py", expected)
        self.assertEqual(
            expected,
            exporter.render(self.service().prepare(self.root, self.scope())).encode("utf-8"),
        )

    def test_scope_edits_rejected(self) -> None:
        self.model.change_path = "src/sample/mo_dep/private.py"
        report = self.loop().run(self.request())
        self.assertEqual(LoopStatus.FAILED, report.status)
        self.assertEqual("CHANGE_SCOPE_DENIED", report.error_code)
        self.assertFalse(self.output.exists())
        self.assertTrue(self.git.inspect(self.root).clean)

    def test_stale_base_and_symlinked_source_rejected(self) -> None:
        class StaleBaseModel(ProposedFileModel):
            def execute(self, request: ModelRequest) -> ModelResult:
                return ModelResult(
                    RunStatus.COMPLETED,
                    "fixture",
                    request.model,
                    ModelReply(
                        ReplyKind.PATCH,
                        json.dumps(
                            {
                                "changes": [
                                    {
                                        "action": "add",
                                        "path": CHANGE,
                                        "new_content": "value = 1\n",
                                    }
                                ]
                            }
                        ),
                        "f" * 40,
                    ),
                )

        self.model = StaleBaseModel()
        rejected = self.loop().run(self.request())
        self.assertEqual(LoopStatus.FAILED, rejected.status)
        self.assertEqual("INVALID_REPLY_BASE", rejected.error_code)
        self.assertFalse(self.output.exists())
        self.assertFalse((self.root / CHANGE).exists())
        (self.root / CHANGE).symlink_to(self.private / "external-secret.py")
        with self.assertRaises(TaskSelectionError) as blocked:
            self.loop().run(self.request())
        self.assertEqual("GIT_DIRTY", blocked.exception.code)
        self.assertFalse(self.output.exists())

    def test_no_remote_or_sdd_acceptance_without_gate(self) -> None:
        self.approval.approved = False
        with self.assertRaises(TaskSelectionError) as rejected:
            self.loop().run(self.request())
        self.assertEqual("TASK_UNAUTHORIZED", rejected.exception.code)
        self.assertFalse(self.output.exists())
        self.assertFalse((self.root / CHANGE).exists())
