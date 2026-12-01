"""Cross-boundary regression checks for project paths and committed source identity."""

import hashlib
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from integration.fixture_repo import FixtureApproval, fixture_git, prepare_repository

from sddorchestrator.mo_changes.api import (
    ChangeAction,
    ChangeSet,
    ChangeValidationError,
    FileChange,
)
from sddorchestrator.mo_changes.source import LocalGitIndexReader, candidate_path, validate_path
from sddorchestrator.mo_changes.validate import ChangeSetValidator
from sddorchestrator.mo_context.api import ContextBundle, ContextError
from sddorchestrator.mo_context.policy import relative_path, safe_resolve
from sddorchestrator.mo_handoff.api import HandoffError, HandoffLimits, HandoffRequest
from sddorchestrator.mo_handoff.verify import safe_change_path, validate_request
from sddorchestrator.mo_handoff.zip_producer import ChangeSetZipProducer
from sddorchestrator.mo_models.api import ModelReply, ReplyKind
from sddorchestrator.mo_project.api import (
    ProjectPathError,
    check_path_set,
    parse_target_layout,
    validate_write_path,
)
from sddorchestrator.mo_sdd.api import TaskSelectionError
from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader, TaskSelector, read_sdd_file


class ProjectPathPolicyTests(TestCase):
    def test_global_protection_reaches_independent_boundaries(self) -> None:
        for name in (
            "docs/specs/state.JSON",
            "DOCS/specs/STATE.json",
            "docs/specs/STATE.json/child.md",
            "docs/specs/PROJECT-LAYOUT.json",
            "docs/agents.md",
            "docs/AGENTS.md/child.md",
            "docs/Secrets/notes.md",
            "docs/credentials.json/notes.md",
            "docs/token.txt",
            "docs/.sddo/data.md",
            "docs//file.md",
            "docs/file.md.",
            "docs/file.md:stream",
        ):
            with self.subTest(path=name):
                with self.assertRaises(ContextError):
                    relative_path(name)
                with self.assertRaises(ChangeValidationError):
                    validate_path(name, "DOCS")
                with self.assertRaises(HandoffError):
                    safe_change_path(name, "DOCS")
        for name in ("docs/specs/STATE.json", "docs/specs/project-layout.json", "docs/AGENTS.md"):
            with self.subTest(path=name):
                self.assertEqual(Path(name), relative_path(name))
                with self.assertRaises(ChangeValidationError):
                    validate_path(name, "DOCS")
                with self.assertRaises(HandoffError):
                    safe_change_path(name, "DOCS")

    def test_custom_layout_cannot_reclassify_protected_roots(self) -> None:
        good = {
            "source_roots": ["androidApp", "backend-go"],
            "module_root": "androidApp",
            "import_package": None,
            "public_entrypoints": ["api.kt"],
            "test_roots": ["checks"],
        }
        layout = parse_target_layout(json.dumps(good))
        self.assertEqual(
            "androidApp/owner/api.kt",
            validate_write_path("androidApp/owner/api.kt", "CODE", layout),
        )
        self.assertEqual(
            "checks/owner_test.dart", validate_write_path("checks/owner_test.dart", "CODE", layout)
        )
        for root in (
            "docs",
            "DOCS",
            "tests",
            ".git",
            "secrets",
            "build",
            "credentials",
            "a/b",
            "../x",
        ):
            with self.subTest(root=root), self.assertRaises(ProjectPathError):
                parse_target_layout(
                    json.dumps({**good, "source_roots": [root], "module_root": root})
                )
        for altered in (
            {**good, "source_roots": ["androidApp", "ANDROIDAPP"]},
            {**good, "test_roots": ["AndroidApp"]},
            {**good, "public_entrypoints": ["../api.kt"]},
            {**good, "public_entrypoints": ["private.key"]},
        ):
            with self.subTest(altered=altered), self.assertRaises(ProjectPathError):
                parse_target_layout(json.dumps(altered))
        for path in (
            "docs/specs/STATE.json",
            "androidApp/owner/AGENTS.md",
            "androidApp/owner/secrets.json",
            "androidApp/owner/.env",
            "foreign/owner/api.kt",
        ):
            with self.subTest(path=path), self.assertRaises(ProjectPathError):
                validate_write_path(path, "CODE", layout)

    def test_parent_aliases_and_unicode_collisions_are_refused(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "docs/Owner").mkdir(parents=True)
            (root / "docs/Owner/guide.md").write_text("content", encoding="utf-8")
            alias = "docs/owner/guide.md"
            with self.assertRaises(ContextError) as read:
                safe_resolve(root, alias)
            self.assertEqual("PATH_ALIAS_DENIED", read.exception.code)
            with self.assertRaises(ChangeValidationError) as change:
                candidate_path(root, alias)
            self.assertEqual("PATH_ALIAS_DENIED", change.exception.code)
            with self.assertRaises(TaskSelectionError) as metadata:
                read_sdd_file(root, alias, 1024)
            self.assertEqual("PATH_ALIAS_DENIED", metadata.exception.code)
        for names in (
            ("docs/New/a.md", "docs/new/b.md"),
            ("docs/caf\u00e9/a.md", "docs/cafe\u0301/b.md"),
        ):
            with self.assertRaises(ProjectPathError):
                check_path_set(names)

    def test_hardlinked_file_is_not_an_independent_source(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "docs").mkdir()
            target = root / "docs/guide.md"
            target.write_text("content", encoding="utf-8")
            os.link(target, root / "docs/alias.md")
            with self.assertRaises(ContextError) as read:
                safe_resolve(root, "docs/guide.md")
            self.assertEqual("PATH_ALIAS_DENIED", read.exception.code)
            with self.assertRaises(ChangeValidationError) as change:
                candidate_path(root, "docs/alias.md")
            self.assertEqual("PATH_ALIAS_DENIED", change.exception.code)

    def test_forged_changeset_cannot_package_case_equivalent_state(self) -> None:
        root = Path("/fixture")
        path = "docs/specs/State.json"
        content = b"{}"
        context = ContextBundle(
            root,
            "EXTERNAL-Q01",
            "a" * 40,
            "feature/work",
            "DOCS",
            "UPD_DOCS",
            "DEVELOP",
            (),
            (),
            "b" * 64,
            0,
            (path,),
        )
        change = FileChange(
            path, ChangeAction.ADD, None, content, hashlib.sha256(content).hexdigest()
        )
        request = HandoffRequest(
            context,
            ChangeSet(context.base_commit, (change,)),
            Path("/outside/candidate.zip"),
            "Propose edit\n\nFixture only.",
        )
        with self.assertRaises(HandoffError) as rejected:
            validate_request(request, HandoffLimits())
        self.assertEqual("PROTECTED_PATH", rejected.exception.code)

    def test_clean_git_does_not_authorize_hidden_metadata_or_source_drift(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("Git required")
        with TemporaryDirectory() as directory:
            private = Path(directory).resolve()
            root = private / "target"
            prepare_repository(root)
            git = LocalGitRevisionReader()
            selector = TaskSelector(FixtureApproval(), git)
            task = selector.select(root)
            original = git.inspect(root)
            state = "docs/specs/STATE.json"
            fixture_git(root, "update-index", "--assume-unchanged", state)
            state_path = root / state
            raw = state_path.read_bytes()
            state_path.write_bytes(raw + b"\n")
            self.assertEqual(original, git.inspect(root))
            with self.assertRaises(TaskSelectionError) as stale:
                selector.select(root)
            self.assertEqual("SOURCE_DRIFT", stale.exception.code)
            state_path.write_bytes(raw)
            name = "src/sample/mo_owner/api.py"
            fixture_git(root, "update-index", "--assume-unchanged", name)
            target = root / name
            target.write_bytes(target.read_bytes() + b"\n# Hidden change\n")
            self.assertEqual(original, git.inspect(root))
            old = hashlib.sha256(target.read_bytes()).hexdigest()
            new = b"# Proposal\n"
            context = ContextBundle(
                root,
                task.task_id,
                task.base_commit,
                task.branch,
                "CODE",
                "GEN_CODE",
                "DEVELOP",
                task.feature_ids,
                (),
                "b" * 64,
                0,
                (name,),
            )
            reply = ModelReply(
                ReplyKind.PATCH,
                json.dumps(
                    {
                        "changes": [
                            {
                                "action": "modify",
                                "path": name,
                                "old_sha256": old,
                                "new_content": new.decode(),
                            }
                        ]
                    }
                ),
                task.base_commit,
            )
            index = LocalGitIndexReader()
            with self.assertRaises(ChangeValidationError) as rejected:
                ChangeSetValidator(git, index).validate(context, reply)
            self.assertEqual("SOURCE_DRIFT", rejected.exception.code)
            change = FileChange(
                name, ChangeAction.MODIFY, old, new, hashlib.sha256(new).hexdigest()
            )
            request = HandoffRequest(
                context,
                ChangeSet(task.base_commit, (change,)),
                private / "candidate.zip",
                "Propose edit\n\nFixture only.",
                feature_branch="feature/work",
            )
            with self.assertRaises(HandoffError) as refused:
                ChangeSetZipProducer(git, index).produce(request)
            self.assertEqual("SOURCE_DRIFT", refused.exception.code)
            self.assertFalse(request.destination.exists())
