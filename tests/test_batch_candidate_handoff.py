"""T04 boundaries for untrusted candidates and trusted apatch metadata."""

import hashlib
import io
import json
import stat
import warnings
import zipfile
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_changes.api import (
    CandidateKind,
    CandidatePayload,
    ChangeAction,
    ChangeValidationError,
)
from sddorchestrator.mo_changes.normalize import BatchCandidateNormalizer
from sddorchestrator.mo_changes.validate import ChangeSetValidator
from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_handoff.api import (
    BatchHandoffRequest,
    HandoffError,
    HandoffObservationError,
    HandoffRequest,
    HandoffResult,
    review_candidate,
)
from sddorchestrator.mo_handoff.batch import BatchCandidateHandoff
from sddorchestrator.mo_handoff.zip_producer import ChangeSetZipProducer
from sddorchestrator.mo_sdd.api import BatchSelectedTask, GitSnapshot

_HEAD = "a" * 40
_OWNER = "src/sample/mo_owner/service.py"
_ADDED = "src/sample/mo_owner/extra.py"
_OTHER = "src/sample/mo_owner/other.py"
_MESSAGE = (
    "Normalize model candidates into trusted apatch handoffs\n\n"
    "Validate structured edits, exact diffs and archives against pinned source\n"
    "and scope before deriving ZIP metadata from approved SDD records."
)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _zip(*members: tuple[str, bytes, int]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for path, data, kind in members:
            info = zipfile.ZipInfo(path)
            info.create_system = 3
            info.external_attr = (kind | 0o644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return output.getvalue()


class GitFixture:
    def __init__(self) -> None:
        self.head = _HEAD
        self.branch = "main"
        self.clean = True

    def inspect(self, repository: Path) -> GitSnapshot:
        return GitSnapshot(self.head, self.branch, self.clean)


class IndexFixture:
    def __init__(self) -> None:
        self.tracked = {_OWNER}

    def file_mode(self, repository: Path, path: str) -> str | None:
        return "100644" if path in self.tracked else None

    def verify_source(
        self, repository: Path, commit: str, path: str, content: bytes | None
    ) -> None:
        # Synthetic index fixture; committed blob behavior is exercised by real Git tests.
        if (path in self.tracked) != (content is not None):
            raise AssertionError("Fixture source membership mismatch")


class BatchCandidateTests(TestCase):
    def setUp(self) -> None:
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out_temp = TemporaryDirectory()
        self.addCleanup(self.out_temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "sample"
        self.root.mkdir()
        self.out = Path(self.out_temp.name).resolve()
        source = self.root / _OWNER
        source.parent.mkdir(parents=True)
        source.write_bytes(b"first\nsecond\nthird\n")
        self.git = GitFixture()
        self.index = IndexFixture()
        self.validator = ChangeSetValidator(self.git, self.index)
        self.normalizer = BatchCandidateNormalizer(self.git, self.index, self.validator)
        self.producer = ChangeSetZipProducer(self.git, self.index)
        self.handoff = BatchCandidateHandoff(self.normalizer, self.producer)

    def context(self, *paths: str) -> ContextBundle:
        return ContextBundle(
            repository=self.root,
            task_id="MVP02-BT-T04",
            base_commit=_HEAD,
            branch="main",
            area="CODE",
            task_type="GEN_CODE",
            run_type="DEVELOP",
            feature_ids=("CHANGES.VALIDATION", "CHANGES.ZIP_HANDOFF"),
            files=(),
            manifest_sha256="b" * 64,
            byte_count=0,
            change_paths=paths,
        )

    def task(self) -> BatchSelectedTask:
        return BatchSelectedTask(
            task_id="MVP02-BT-T04",
            workstream_id="batch-task-implementation",
            source_commit=_HEAD,
            source_branch="main",
            feature_branch="feature/batch-sdd-task-implementation",
            commit_message=_MESSAGE,
            subspec_path=self.root / "docs/specs/active/batch/subspec.md",
            plan_path=self.root / "docs/specs/active/batch/task_impl_plan_04.md",
            task_type="GEN_CODE",
            area="CODE",
            run_type="DEVELOP",
            dependencies=("MVP02-BT-T01", "MVP02-BT-T02"),
            task_section="T04",
            plan_text="T04 plan",
            checkpoint_writes_authorized=False,
        )

    def candidate(self, kind: CandidateKind, data: str | bytes) -> CandidatePayload:
        return CandidatePayload(kind=kind, base_commit=_HEAD, payload=data)

    def test_valid_structured_diff_archive_produce_identical_final_changes(self) -> None:
        expected = b"first\nchanged\nthird\n"
        old = (self.root / _OWNER).read_bytes()
        formats = (
            self.candidate(
                CandidateKind.STRUCTURED,
                json.dumps(
                    {
                        "changes": [
                            {
                                "action": "modify",
                                "path": _OWNER,
                                "old_sha256": _sha(old),
                                "new_content": expected.decode(),
                            }
                        ]
                    }
                ),
            ),
            self.candidate(
                CandidateKind.UNIFIED_DIFF,
                f"--- a/{_OWNER}\n+++ b/{_OWNER}\n@@ -1,3 +1,3 @@\n first\n-second\n+changed\n third\n",
            ),
            self.candidate(CandidateKind.ZIP, _zip((_OWNER, expected, stat.S_IFREG))),
        )
        outcomes = [self.normalizer.normalize(self.context(_OWNER), value) for value in formats]
        self.assertEqual(outcomes[0], outcomes[1])
        self.assertEqual(outcomes[1], outcomes[2])
        self.assertEqual(expected, outcomes[0].files[0].new_content)
        self.assertEqual(old, (self.root / _OWNER).read_bytes())

    def test_exact_diff_supports_add_delete_and_rejects_fuzzy_hunks(self) -> None:
        original = (self.root / _OWNER).read_bytes()
        diff = (
            f"--- a/{_OWNER}\n+++ /dev/null\n"
            "@@ -1,3 +0,0 @@\n-first\n-second\n-third\n"
            f"--- /dev/null\n+++ b/{_ADDED}\n@@ -0,0 +1,1 @@\n+new\n"
        )
        result = self.normalizer.normalize(
            self.context(_OWNER, _ADDED), self.candidate(CandidateKind.UNIFIED_DIFF, diff)
        )
        self.assertEqual((_OWNER,), result.delete_paths)
        self.assertEqual(ChangeAction.ADD, result.files[0].action)
        self.assertEqual(b"new\n", result.files[0].new_content)
        self.assertEqual(original, (self.root / _OWNER).read_bytes())
        bad = diff.replace("-second", "-different")
        with self.assertRaises(ChangeValidationError) as found:
            self.normalizer.normalize(
                self.context(_OWNER, _ADDED), self.candidate(CandidateKind.UNIFIED_DIFF, bad)
            )
        self.assertEqual("DIFF_HUNK_MISMATCH", found.exception.code)

    def test_separate_diff_hunks_are_applied_at_exact_line_positions(self) -> None:
        patch = (
            f"--- a/{_OWNER}\n+++ b/{_OWNER}\n"
            "@@ -1,1 +1,1 @@\n-first\n+first-changed\n"
            "@@ -3,1 +3,1 @@\n-third\n+third-changed\n"
        )
        changes = self.normalizer.normalize(
            self.context(_OWNER), self.candidate(CandidateKind.UNIFIED_DIFF, patch)
        )
        self.assertEqual(b"first-changed\nsecond\nthird-changed\n", changes.files[0].new_content)
        self.assertEqual(b"first\nsecond\nthird\n", (self.root / _OWNER).read_bytes())

    def test_unified_diff_rejects_untrusted_git_headers_and_wrong_positions(self) -> None:
        patch = f"--- a/{_OWNER}\n+++ b/{_OWNER}\n@@ -1,1 +1,1 @@\n-first\n+new\n"
        examples = (
            "diff --git a/file b/file\n" + patch,
            patch.replace("@@ -1,1 +1,1 @@", "@@ -2,1 +1,1 @@"),
            patch.replace("-first", "-missing"),
            patch.replace(f"+++ b/{_OWNER}", "+++ b/src/sample/mo_owner/other.py"),
        )
        for candidate in examples:
            with self.subTest(candidate=candidate[:70]):
                with self.assertRaises(ChangeValidationError):
                    self.normalizer.normalize(
                        self.context(_OWNER), self.candidate(CandidateKind.UNIFIED_DIFF, candidate)
                    )

    def test_rejects_stale_base_out_of_scope_metadata_and_changed_git(self) -> None:
        payload = _zip((_OWNER, b"new\n", stat.S_IFREG))
        with self.assertRaises(ChangeValidationError) as stale:
            self.normalizer.normalize(
                self.context(_OWNER), CandidatePayload(CandidateKind.ZIP, "f" * 40, payload)
            )
        self.assertEqual("INVALID_REPLY_BASE", stale.exception.code)
        for forbidden in (_OTHER, ".apatch/params.json", "../unsafe.py"):
            with self.subTest(path=forbidden):
                with self.assertRaises(ChangeValidationError):
                    self.normalizer.normalize(
                        self.context(_OWNER),
                        self.candidate(
                            CandidateKind.ZIP, _zip((forbidden, b"new\n", stat.S_IFREG))
                        ),
                    )
        self.git.head = "c" * 40
        with self.assertRaises(ChangeValidationError) as drift:
            self.normalizer.normalize(
                self.context(_OWNER), self.candidate(CandidateKind.ZIP, payload)
            )
        self.assertEqual("STALE_REVISION", drift.exception.code)

    def test_zip_rejects_duplicate_case_collision_symlink_and_bomb(self) -> None:
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="Duplicate name:")
            duplicate = _zip((_OWNER, b"new\n", stat.S_IFREG), (_OWNER, b"new\n", stat.S_IFREG))
        examples = (
            duplicate,
            _zip((_OWNER, b"new\n", stat.S_IFREG), (_OWNER.upper(), b"new\n", stat.S_IFREG)),
            _zip((_OWNER, b"new\n", stat.S_IFLNK)),
            _zip((_OWNER, b"a" * 200000, stat.S_IFREG)),
        )
        for payload in examples:
            with self.subTest(size=len(payload)):
                with self.assertRaises(ChangeValidationError):
                    self.normalizer.normalize(
                        self.context(_OWNER, _OWNER.upper()),
                        self.candidate(CandidateKind.ZIP, payload),
                    )

    def test_handoff_uses_trusted_subspec_metadata_not_candidate_claims(self) -> None:
        old = (self.root / _OWNER).read_bytes()
        structured = self.candidate(
            CandidateKind.STRUCTURED,
            json.dumps(
                {
                    "changes": [
                        {
                            "action": "modify",
                            "path": _OWNER,
                            "old_sha256": _sha(old),
                            "new_content": "updated\n",
                        }
                    ]
                }
            ),
        )
        destination = self.out / "sddorchestrator-PATCH-2026-11-27-10-25-batch-t04-fixture.zip"
        result = self.handoff.produce(
            BatchHandoffRequest(self.context(_OWNER), self.task(), structured, destination)
        )
        self.assertEqual(self.task().feature_branch, result.feature_branch)
        self.assertEqual(_sha(destination.read_bytes()), result.sha256)
        with zipfile.ZipFile(destination) as archive:
            self.assertEqual(
                {_OWNER, ".apatch/params.json"},
                {name.removeprefix(self.root.name + "/") for name in archive.namelist()},
            )
            params = json.loads(archive.read(f"{self.root.name}/.apatch/params.json"))
            self.assertEqual(self.task().feature_branch, params["feature_branch"])
            self.assertEqual(_MESSAGE, params["commit_message"])
            self.assertEqual(destination.name, params["patch_file"])
        self.assertEqual(old, (self.root / _OWNER).read_bytes())

    def test_shared_review_rejects_unverified_publication_observation(self) -> None:
        candidate = self.candidate(
            CandidateKind.STRUCTURED,
            json.dumps({"changes": [{"action": "add", "path": _ADDED, "new_content": "x = 1\n"}]}),
        )
        context = self.context(_ADDED)
        changes = self.normalizer.normalize(context, candidate)
        destination = self.out / "sddorchestrator-PATCH-unknown.zip"
        producer = self.producer

        class WrongObservation:
            def produce(self, request: HandoffRequest) -> HandoffResult:
                return replace(producer.produce(request), delete_paths=(_ADDED,))

        with self.assertRaises(HandoffObservationError):
            review_candidate(
                WrongObservation(),
                context,
                lambda: changes,
                destination,
                _MESSAGE,
                feature_branch=self.task().feature_branch,
            )
        self.assertTrue(destination.exists())
        self.assertFalse((self.root / _ADDED).exists())

    def test_shared_candidate_gate_runs_before_and_after_actual_publication(self) -> None:
        candidate = self.candidate(
            CandidateKind.STRUCTURED,
            json.dumps({"changes": [{"action": "add", "path": _ADDED, "new_content": "x = 1\n"}]}),
        )
        for deny_before in (True, False):
            with self.subTest(deny_before=deny_before):
                destination = self.out / f"sddorchestrator-PATCH-gate-{deny_before}.zip"
                observations: list[bool] = []

                def recheck() -> None:
                    observations.append(destination.exists())
                    if deny_before or destination.exists():
                        raise HandoffError("TEST_GRANT_REVOKED")

                expected = HandoffError if deny_before else HandoffObservationError
                with self.assertRaises(expected) as failure:
                    self.handoff.produce(
                        BatchHandoffRequest(
                            self.context(_ADDED), self.task(), candidate, destination, recheck
                        )
                    )
                self.assertEqual("TEST_GRANT_REVOKED", failure.exception.code)
                self.assertEqual([False] if deny_before else [False, True], observations)
                self.assertEqual(not deny_before, destination.exists())
                self.assertFalse((self.root / _ADDED).exists())

    def test_invalid_unicode_input_cannot_publish_handoff(self) -> None:
        destination = self.out / "sddorchestrator-PATCH-2026-11-27-10-28-unicode.zip"
        for kind in (CandidateKind.STRUCTURED, CandidateKind.UNIFIED_DIFF):
            with self.subTest(kind=kind):
                candidate = self.candidate(kind, "\ud800")
                with self.assertRaises(ChangeValidationError) as refused:
                    self.handoff.produce(
                        BatchHandoffRequest(
                            self.context(_OWNER), self.task(), candidate, destination
                        )
                    )
                self.assertEqual("INVALID_ENCODING", refused.exception.code)
                self.assertFalse(destination.exists())

    def test_mismatched_task_cannot_emit_handoff(self) -> None:
        payload = self.candidate(CandidateKind.ZIP, _zip((_OWNER, b"updated\n", stat.S_IFREG)))
        destination = self.out / "sddorchestrator-PATCH-2026-11-27-10-27-mismatch.zip"
        task = self.task()
        from dataclasses import replace

        bad = replace(task, source_branch="feature/unrelated")
        with self.assertRaises(HandoffError) as rejected:
            self.handoff.produce(
                BatchHandoffRequest(self.context(_OWNER), bad, payload, destination)
            )
        self.assertEqual("BATCH_TASK_CONTEXT_MISMATCH", rejected.exception.code)
        self.assertFalse(destination.exists())
