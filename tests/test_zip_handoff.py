"""Deferred T06 regression scenarios for safely published apatch handoffs."""

import hashlib
import json
import stat
import zipfile
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_changes.api import ChangeAction, ChangeSet, FileChange
from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_handoff.api import HandoffError, HandoffLimits, HandoffRequest
from sddorchestrator.mo_handoff.verify import validate_request, verify_archive
from sddorchestrator.mo_handoff.zip_producer import ChangeSetZipProducer
from sddorchestrator.mo_sdd.api import GitSnapshot

_HEAD = "a" * 40
_BRANCH = "feature/work"
_OLD = "src/demo/mo_owner/service.py"
_DELETE = "src/demo/mo_owner/deleted.py"
_ADD = "src/demo/mo_owner/extra.py"
_MESSAGE = "Package a task edit\n\nInclude only verified source bytes and tracked deletions."


def _sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


class GitFixture:
    def __init__(self) -> None:
        self.head = _HEAD
        self.branch = _BRANCH
        self.clean = True
        self.reads = 0

    def inspect(self, repository: Path) -> GitSnapshot:
        self.reads += 1
        return GitSnapshot(self.head, self.branch, self.clean)


class IndexFixture:
    def __init__(self, paths: tuple[str, ...]) -> None:
        self.paths = set(paths)

    def file_mode(self, repository: Path, path: str) -> str | None:
        return "100644" if path in self.paths else None

    def verify_source(
        self, repository: Path, commit: str, path: str, content: bytes | None
    ) -> None:
        # Synthetic index fixture; committed blob behavior is exercised by real Git tests.
        if (path in self.paths) != (content is not None):
            raise AssertionError("Fixture source membership mismatch")


def _change(
    path: str, action: ChangeAction, old: bytes | None = None, new: bytes | None = None
) -> FileChange:
    return FileChange(
        path,
        action,
        _sha(old) if old is not None else None,
        new,
        _sha(new) if new is not None else None,
    )


def _request(root: Path, out: Path, *files: FileChange) -> HandoffRequest:
    sorted_files = tuple(sorted(files, key=lambda file: file.path))
    bundle = ContextBundle(
        repository=root,
        task_id="MVP01-T06",
        base_commit=_HEAD,
        branch=_BRANCH,
        area="CODE",
        task_type="GEN_CODE",
        run_type="DEVELOP",
        feature_ids=("CHANGES.ZIP_HANDOFF",),
        files=(),
        manifest_sha256="b" * 64,
        byte_count=0,
        change_paths=tuple(file.path for file in sorted_files),
    )
    return HandoffRequest(bundle, ChangeSet(_HEAD, sorted_files), out, _MESSAGE)


def _write(root: Path, name: str, content: bytes) -> None:
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def _producer(*tracked: str) -> tuple[ChangeSetZipProducer, GitFixture]:
    git = GitFixture()
    return ChangeSetZipProducer(git, IndexFixture(tracked)), git


class ZipHandoffTests(TestCase):
    def test_roundtrip_matches_changeset(self) -> None:
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "demo"
            root.mkdir()
            old, removed = b"original\n", b"remove me\n"
            _write(root, _OLD, old)
            _write(root, _DELETE, removed)
            final = b"updated\n"
            included = b"new file\n"
            output = workspace / "task-2026-11-21.zip"
            request = _request(
                root,
                output,
                _change(_OLD, ChangeAction.MODIFY, old, final),
                _change(_DELETE, ChangeAction.DELETE, removed),
                _change(_ADD, ChangeAction.ADD, new=included),
            )
            producer, git = _producer(_OLD, _DELETE)
            result = producer.produce(request)
            self.assertEqual((_DELETE,), result.delete_paths)
            self.assertEqual((_ADD, _OLD), result.files)
            self.assertGreater(git.reads, 2)
            self.assertFalse(result.includes_registry)
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(
                    {"demo/.apatch/params.json", f"demo/{_ADD}", f"demo/{_OLD}"},
                    set(archive.namelist()),
                )
                self.assertEqual(final, archive.read(f"demo/{_OLD}"))
                self.assertEqual(included, archive.read(f"demo/{_ADD}"))
                self.assertIsNone(archive.testzip())
                params = json.loads(archive.read("demo/.apatch/params.json"))
            self.assertEqual([_DELETE], params["delete_paths"])
            self.assertEqual(_HEAD, params["base_commit"])
            self.assertNotIn("patch_sha256", params)
            self.assertEqual(old, (root / _OLD).read_bytes())
            self.assertEqual(removed, (root / _DELETE).read_bytes())
            self.assertFalse((root / _ADD).exists())

    def test_metadata_basename_branch_and_commit_body(self) -> None:
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "demo"
            root.mkdir()
            filename = "handoff-unique.zip"
            request = _request(
                root,
                workspace / filename,
                _change(_ADD, ChangeAction.ADD, new=b"content\n"),
            )
            producer, _ = _producer()
            producer.produce(request)
            with zipfile.ZipFile(request.destination) as archive:
                params = json.loads(archive.read("demo/.apatch/params.json"))
            self.assertEqual(filename, params["patch_file"])
            self.assertEqual("demo", params["repository"])
            self.assertEqual(_BRANCH, params["feature_branch"])
            self.assertEqual(_MESSAGE, params["commit_message"])
            self.assertEqual(1, params["schema_version"])
            with self.assertRaises(HandoffError) as rejected:
                producer.produce(request)
            self.assertEqual("ZIP_ALREADY_EXISTS", rejected.exception.code)

    def test_commit_message_character_bound_and_control_codes(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory) / "demo"
            root.mkdir()
            request = _request(
                root,
                root.parent / "candidate.zip",
                _change(_ADD, ChangeAction.ADD, new=b"content\n"),
            )
            # The bound counts Unicode characters, not encoded bytes.
            at_limit = "s\n\n" + "é" * 8189
            for message in (at_limit, "subject\n\nbody\twith tab\nand newline"):
                with self.subTest(length=len(message)):
                    validate_request(replace(request, commit_message=message), HandoffLimits())
            for message in (
                at_limit + "é",
                "subject only",
                " \n\nbody",
                "subject\n\n ",
                "subject\n\nbody\r",
                "subject\n\nbody\x1f",
                "subject\n\nbody\x00",
            ):
                with self.subTest(length=len(message)), self.assertRaises(HandoffError) as error:
                    validate_request(replace(request, commit_message=message), HandoffLimits())
                self.assertEqual("INVALID_COMMIT_MESSAGE", error.exception.code)
                self.assertIs(type(error.exception.code), str)

    def test_registry_rejection_codes_preserve_plain_strings(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory) / "demo"
            root.mkdir()
            request = _request(
                root,
                root.parent / "candidate.zip",
                _change(_ADD, ChangeAction.ADD, new=b"content\n"),
            )
            producer, _ = _producer()
            _write(root, ".apatch/applied_patches.txt", b"previous.zip\n")
            for raw, expected in (
                (b"previous.zip\nprevious.zip\n", "REGISTRY_DUPLICATE"),
                (b"../previous.zip\n", "REGISTRY_INVALID"),
                (b"\xff\n", "REGISTRY_INVALID"),
            ):
                _write(root, ".apatch/created_patches.txt", raw)
                with self.subTest(raw=raw), self.assertRaises(HandoffError) as error:
                    producer.produce(request)
                self.assertEqual(expected, error.exception.code)
                self.assertIs(type(error.exception.code), str)
                self.assertFalse(request.destination.exists())

    def test_symlink_traversal_duplicate_and_runtime_paths_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "demo"
            root.mkdir()
            producer, _ = _producer()
            paths = (
                "../elsewhere.py",
                "src/demo/../escaped.py",
                "src/demo/.apatch/params.json",
                "src/demo/mo_owner/AGENTS.md",
                "src/demo/mo_owner/private.key",
            )
            for index, path in enumerate(paths):
                with self.subTest(path=path):
                    request = _request(
                        root,
                        workspace / f"bad-{index}.zip",
                        _change(path, ChangeAction.ADD, new=b"x\n"),
                    )
                    with self.assertRaises(HandoffError):
                        producer.produce(request)
                    self.assertFalse(request.destination.exists())
            _write(root, _OLD, b"source\n")
            link = root / _ADD
            link.symlink_to(root / _OLD)
            request = _request(
                root,
                workspace / "symlink.zip",
                _change(_ADD, ChangeAction.ADD, new=b"x\n"),
            )
            with self.assertRaises(HandoffError) as rejected:
                producer.produce(request)
            self.assertEqual("SYMLINK_DENIED", rejected.exception.code)
            colliding = "src/demo/mo_owner/EXTRA.py"
            request = _request(
                root,
                workspace / "duplicate.zip",
                _change(_ADD, ChangeAction.ADD, new=b"x\n"),
                _change(colliding, ChangeAction.ADD, new=b"y\n"),
            )
            with self.assertRaises(HandoffError):
                producer.produce(request)

    def test_untracked_delete_and_invalid_sha_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "demo"
            root.mkdir()
            _write(root, _DELETE, b"existing\n")
            producer, _ = _producer()
            request = _request(
                root,
                workspace / "untracked.zip",
                _change(_DELETE, ChangeAction.DELETE, b"existing\n"),
            )
            with self.assertRaises(HandoffError) as rejected:
                producer.produce(request)
            self.assertEqual("NOT_TRACKED", rejected.exception.code)
            self.assertFalse(request.destination.exists())
            changed = replace(request.changes.files[0], old_sha256="0" * 64)
            request = replace(
                request,
                changes=ChangeSet(_HEAD, (changed,)),
                destination=workspace / "bad-sha.zip",
            )
            producer, _ = _producer(_DELETE)
            with self.assertRaises(HandoffError) as invalid:
                producer.produce(request)
            self.assertEqual("STALE_SOURCE_HASH", invalid.exception.code)

    def test_sha256_computed_after_zip_finalization(self) -> None:
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "demo"
            root.mkdir()
            request = _request(
                root,
                workspace / "digest.zip",
                _change(_ADD, ChangeAction.ADD, new=b"verified\n"),
            )
            producer, _ = _producer()
            result = producer.produce(request)
            self.assertEqual(_sha(request.destination.read_bytes()), result.sha256)
            self.assertEqual(request.destination.stat().st_size, result.size_bytes)
            self.assertEqual(_HEAD, result.base_commit)
            self.assertEqual(_BRANCH, result.feature_branch)

    def test_existing_registry_prefix_must_match(self) -> None:
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "demo"
            root.mkdir()
            registry = root / ".apatch" / "created_patches.txt"
            journal = registry.with_name("applied_patches.txt")
            registry.parent.mkdir()
            registry.write_text("before.zip\n", encoding="utf-8")
            journal.write_text("before.zip\n", encoding="utf-8")
            request = _request(
                root,
                workspace / "after.zip",
                _change(_ADD, ChangeAction.ADD, new=b"new\n"),
            )
            producer, _ = _producer()
            result = producer.produce(request)
            self.assertTrue(result.includes_registry)
            with zipfile.ZipFile(request.destination) as archive:
                names = archive.read("demo/.apatch/created_patches.txt")
            self.assertEqual(b"before.zip\nafter.zip\n", names)
            self.assertEqual(b"before.zip\n", registry.read_bytes())

    def test_unverified_registry_history_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "demo"
            root.mkdir()
            registry = root / ".apatch" / "created_patches.txt"
            registry.parent.mkdir()
            registry.write_text("before.zip\n", encoding="utf-8")
            request = _request(
                root,
                workspace / "blocked.zip",
                _change(_ADD, ChangeAction.ADD, new=b"new\n"),
            )
            producer, _ = _producer()
            with self.assertRaises(HandoffError) as missing:
                producer.produce(request)
            self.assertEqual("APPLIED_HISTORY_REQUIRED", missing.exception.code)
            registry.with_name("applied_patches.txt").write_text("other.zip\n", encoding="utf-8")
            with self.assertRaises(HandoffError) as inconsistent:
                producer.produce(request)
            self.assertEqual("UNAPPLIED_REGISTRY_PREDECESSOR", inconsistent.exception.code)
            self.assertFalse(request.destination.exists())

    def test_independent_archive_verifier_rejects_corruption(self) -> None:
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "demo"
            root.mkdir()
            request = _request(
                root,
                workspace / "forged.zip",
                _change(_ADD, ChangeAction.ADD, new=b"expected\n"),
            )
            producer, _ = _producer()
            producer.produce(request)
            with zipfile.ZipFile(request.destination, "a") as archive:
                bad_member = zipfile.ZipInfo("demo/surprise.txt")
                bad_member.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(bad_member, "unexpected")
            with self.assertRaises(HandoffError) as rejected:
                verify_archive(request.destination, request, HandoffLimits(), None)
            self.assertEqual("UNEXPECTED_MEMBERS", rejected.exception.code)

    def test_symlink_zip_member_rejected_even_with_expected_name(self) -> None:
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "demo"
            root.mkdir()
            request = _request(
                root,
                workspace / "valid.zip",
                _change(_ADD, ChangeAction.ADD, new=b"expected\n"),
            )
            producer, _ = _producer()
            producer.produce(request)
            corrupted = workspace / "bad-member.zip"
            with zipfile.ZipFile(request.destination) as original:
                metadata_bytes = original.read("demo/.apatch/params.json")
            with zipfile.ZipFile(corrupted, "w") as archive:
                linked = zipfile.ZipInfo(f"demo/{_ADD}")
                linked.create_system = 3
                linked.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(linked, b"expected\n")
                parameters = zipfile.ZipInfo("demo/.apatch/params.json")
                parameters.create_system = 3
                parameters.external_attr = (stat.S_IFREG | 0o600) << 16
                archive.writestr(parameters, metadata_bytes)
            with self.assertRaises(HandoffError) as rejected:
                verify_archive(corrupted, request, HandoffLimits(), None)
            self.assertEqual("INVALID_MEMBER_TYPE", rejected.exception.code)

    def test_stale_head_or_dirty_checkout_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            workspace = Path(directory)
            root = workspace / "demo"
            root.mkdir()
            request = _request(
                root,
                workspace / "stale.zip",
                _change(_ADD, ChangeAction.ADD, new=b"hello\n"),
            )
            producer, git = _producer()
            git.clean = False
            with self.assertRaises(HandoffError) as rejected:
                producer.produce(request)
            self.assertEqual("STALE_REVISION", rejected.exception.code)
            self.assertFalse(request.destination.exists())
            git.clean = True
            git.head = "f" * 40
            with self.assertRaises(HandoffError) as wrong_head:
                producer.produce(request)
            self.assertEqual("STALE_REVISION", wrong_head.exception.code)
