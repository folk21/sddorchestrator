"""MVP01-A01/A02/A03/A05/A06: compose real local boundaries end to end."""

from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_changes.api import CandidateKind, CandidatePayload, ChangeValidationError
from sddorchestrator.mo_changes.normalize import BatchCandidateNormalizer
from sddorchestrator.mo_changes.source import LocalGitIndexReader
from sddorchestrator.mo_changes.validate import ChangeSetValidator
from sddorchestrator.mo_context.builder import ContextBuilder
from sddorchestrator.mo_context.exporter import ManualContextExporter
from sddorchestrator.mo_handoff.api import BatchHandoffRequest
from sddorchestrator.mo_handoff.batch import BatchCandidateHandoff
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
from sddorchestrator.mo_orchestration.approval import OperatorApprovalFile
from sddorchestrator.mo_orchestration.runner import TaskContextService, TaskLoop
from sddorchestrator.mo_sdd.api import BatchSelectedTask, TaskSelectionError
from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader, TaskSelector
from sddorchestrator.mo_storage.api import UsageSource
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

from .fixture_repo import (
    CHANGE,
    FIXTURE_READ_PATHS,
    OWNER,
    SPEC,
    FixtureApproval,
    ProposedFileModel,
    fixture_git,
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
            approved_read_paths=FIXTURE_READ_PATHS,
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

    def test_single_and_batch_review_the_same_candidate(self) -> None:
        request = self.request()
        task, bundle = self.service().select_and_build(self.root, self.scope())
        candidate = self.model.execute(ModelRequest(bundle, request.model)).reply
        assert candidate is not None
        report = self.loop().run(request)
        self.assertEqual(LoopStatus.REVIEW_REQUIRED, report.status)
        batch_task = BatchSelectedTask(
            task_id=task.task_id,
            workstream_id=task.workstream_id,
            source_commit=task.base_commit,
            source_branch=task.branch,
            feature_branch=task.branch,
            commit_message=request.commit_message,
            subspec_path=task.subspec_path,
            plan_path=task.plan_path,
            task_type=task.task_type,
            area=task.area,
            run_type=task.run_type,
            dependencies=task.dependencies,
            task_section=task.task_section,
            plan_text=task.plan_text,
            checkpoint_writes_authorized=False,
        )
        index = LocalGitIndexReader()
        batch = BatchCandidateHandoff(
            BatchCandidateNormalizer(self.git, index, ChangeSetValidator(self.git, index)),
            ChangeSetZipProducer(self.git, index),
        )
        destination = self.private / "sddorchestrator-PATCH-batch-equivalent.zip"
        result = batch.produce(
            BatchHandoffRequest(
                bundle,
                batch_task,
                CandidatePayload(
                    CandidateKind.STRUCTURED, candidate.base_commit, candidate.payload
                ),
                destination,
            )
        )
        self.assertEqual(report.changed_paths, result.files)
        with zipfile.ZipFile(self.output) as single_zip, zipfile.ZipFile(destination) as batch_zip:
            self.assertEqual(set(single_zip.namelist()), set(batch_zip.namelist()))
            self.assertEqual(single_zip.read(f"repo/{CHANGE}"), batch_zip.read(f"repo/{CHANGE}"))
            single_metadata = json.loads(single_zip.read("repo/.apatch/params.json"))
            batch_metadata = json.loads(batch_zip.read("repo/.apatch/params.json"))
            single_metadata.pop("patch_file")
            batch_metadata.pop("patch_file")
            self.assertEqual(single_metadata, batch_metadata)
        self.model.change_path = "src/sample/mo_dep/private.py"
        invalid = self.model.execute(ModelRequest(bundle, request.model)).reply
        assert invalid is not None
        denied = self.private / "sddorchestrator-PATCH-denied-equivalent.zip"
        with self.assertRaises(ChangeValidationError) as failure:
            batch.produce(
                BatchHandoffRequest(
                    bundle,
                    batch_task,
                    CandidatePayload(
                        CandidateKind.STRUCTURED, invalid.base_commit, invalid.payload
                    ),
                    denied,
                )
            )
        self.assertEqual("CHANGE_SCOPE_DENIED", failure.exception.code)
        self.assertFalse(denied.exists())
        self.assertTrue(self.git.inspect(self.root).clean)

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


class ExternalTargetAcceptanceTests(TestCase):
    def test_kotlin_target_with_real_operator_approval(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("Git is required for disposable repository acceptance")
        with TemporaryDirectory() as directory:
            private = Path(directory)
            root = private / "atlas-fixture"
            prepare_repository(root)
            old_spec = root / SPEC
            spec_dir = root / "docs/specs/active/catalog"
            old_spec.parent.rename(spec_dir)
            for path in (root / "docs/specs/STATE.json", *spec_dir.glob("*.md")):
                text = path.read_text(encoding="utf-8")
                text = (
                    text.replace("mvp-01-task-loop", "catalog-refresh")
                    .replace("MVP01-T01", "CAT-T01")
                    .replace("MVP01-T02", "CAT-T02")
                    .replace("mvp01-t01", "cat-t01")
                    .replace("mvp01-t02", "cat-t02")
                    .replace("active/example/", "active/catalog/")
                    .replace(
                        "Add a small, authorized Python file.",
                        "Add a small, authorized Kotlin file.",
                    )
                )
                path.write_text(text, encoding="utf-8")
            shutil.rmtree(root / "src")
            owner = "shared/catalog"
            dep = "shared/types"
            change = f"{owner}/Generated.kt"
            test_path = "checks/CatalogTest.kt"
            layout_path = "docs/specs/project-layout.json"
            layout = {
                "source_roots": ["shared"],
                "module_root": "shared",
                "import_package": None,
                "public_entrypoints": ["public/api.kt", "contract.md"],
                "test_roots": ["checks"],
            }
            sources = {
                layout_path: json.dumps(layout),
                f"{owner}/public/api.kt": "interface Catalog\n",
                f"{owner}/contract.md": "# Catalog contract\n",
                f"{dep}/public/api.kt": "interface Item\n",
                f"{dep}/contract.md": "# Item contract\n",
                f"{dep}/private.kt": "// Unapproved dependency implementation\n",
                test_path: "fun testCatalog() = Unit\n",
                "shared/MODULES.md": (
                    "## CODE\n| Module | Responsibility | Direct dependencies |\n"
                    "| --- | --- | --- |\n| `types` | Types | None |\n"
                    "| `catalog` | Catalog | `types` |\n"
                ),
            }
            for name, content in sources.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            fixture_git(root, "add", "-A")
            fixture_git(root, "commit", "--quiet", "-m", "Prepare Kotlin target")
            git = LocalGitRevisionReader()
            before = git.inspect(root)
            approval_path = private / "approval.json"
            approval_path.write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "repository": str(root.resolve()),
                        "base_branch": before.branch,
                        "base_commit": before.head,
                        "workstream_id": "catalog-refresh",
                        "task_id": "CAT-T02",
                        "requirements_approved": True,
                        "implementation_authorized": True,
                        "verified_dependencies": ["CAT-T01"],
                    }
                ),
                encoding="utf-8",
            )
            approval_path.chmod(0o600)
            approval = OperatorApprovalFile(root, approval_path, git)
            service = TaskContextService(
                TaskSelector(approval, git), ContextBuilder(git), ManualContextExporter()
            )
            spec = "docs/specs/active/catalog/subspec.md"
            scope = TaskContextScope(
                owning_modules=(owner,),
                dependency_modules=(dep,),
                focused_tests=(test_path,),
                change_paths=(change,),
                discover_feature_owners=False,
                approved_read_paths=(
                    owner + "/",
                    f"{dep}/public/api.kt",
                    f"{dep}/contract.md",
                    test_path,
                    layout_path,
                    "AGENTS.md",
                    "docs/specs/AGENTS.md",
                    spec,
                    "docs/specs/active/catalog/task_impl_plan_02_example.md",
                ),
            )
            generated = "fun generated() = 42\n"
            calls: list[tuple[str, ...]] = []

            class KotlinProposalModel:
                def execute(self, request: ModelRequest) -> ModelResult:
                    calls.append(tuple(file.path for file in request.context.files))
                    payload = json.dumps(
                        {"changes": [{"action": "add", "path": change, "new_content": generated}]}
                    )
                    return ModelResult(
                        RunStatus.COMPLETED,
                        "fixture",
                        request.model,
                        ModelReply(ReplyKind.PATCH, payload, request.context.base_commit),
                    )

            index = LocalGitIndexReader()
            store = SqliteRunStore(private / "external.db")
            try:
                loop = TaskLoop(
                    service,
                    KotlinProposalModel(),
                    ChangeSetValidator(git, index),
                    ChangeSetZipProducer(git, index),
                    store,
                )
                destination = private / "atlas-fixture-PATCH-catalog.zip"
                request = TaskRunRequest(
                    root,
                    scope,
                    "fixture-model",
                    destination,
                    "Add catalog value\n\nExercise the external Kotlin review boundary.",
                    private / "external.lock",
                )
                protected = {
                    name: (root / name).read_bytes()
                    for name in (
                        "AGENTS.md",
                        "docs/specs/AGENTS.md",
                        "docs/specs/STATE.json",
                        spec,
                        layout_path,
                        f"{dep}/private.kt",
                    )
                }
                denied = loop.run(replace(request, scope=replace(scope, approved_read_paths=())))
                self.assertEqual(LoopStatus.BLOCKED, denied.status)
                self.assertEqual("CONTEXT_DISCLOSURE_DENIED", denied.error_code)
                self.assertFalse(calls)
                self.assertFalse(destination.exists())
                result = loop.run(request)
                self.assertEqual(LoopStatus.REVIEW_REQUIRED, result.status, result.error_code)
                self.assertEqual("CAT-T02", result.task_id)
                self.assertEqual(before.head, result.base_commit)
                self.assertEqual((change,), result.changed_paths)
                self.assertEqual(1, len(calls))
                self.assertIn(test_path, calls[0])
                self.assertIn(f"{dep}/public/api.kt", calls[0])
                self.assertNotIn(f"{dep}/private.kt", calls[0])
                self.assertEqual(
                    hashlib.sha256(destination.read_bytes()).hexdigest(), result.handoff_sha256
                )
                with zipfile.ZipFile(destination) as archive:
                    self.assertIsNone(archive.testzip())
                    self.assertEqual(
                        {f"atlas-fixture/{change}", "atlas-fixture/.apatch/params.json"},
                        set(archive.namelist()),
                    )
                    self.assertEqual(generated.encode(), archive.read(f"atlas-fixture/{change}"))
                    params = json.loads(archive.read("atlas-fixture/.apatch/params.json"))
                    self.assertEqual("atlas-fixture", params["repository"])
                    self.assertEqual(destination.name, params["patch_file"])
                    self.assertEqual(before.head, params["base_commit"])
                    self.assertEqual(before.branch, params["feature_branch"])
                assert result.run_id is not None
                persisted = store.get_run(result.run_id)
                assert persisted is not None
                self.assertEqual("REVIEW_REQUIRED", persisted.status)
                self.assertEqual(before, git.inspect(root))
                self.assertFalse((root / change).exists())
                for name, data in protected.items():
                    self.assertEqual(data, (root / name).read_bytes(), name)
            finally:
                store.close()
