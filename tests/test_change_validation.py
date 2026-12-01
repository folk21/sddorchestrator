"""Deferred regression tests for task-scoped, read-only change validation."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_changes.api import (
    ChangeAction,
    ChangeLimits,
    ChangeValidationError,
)
from sddorchestrator.mo_changes.validate import ChangeSetValidator
from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_models.api import ModelReply, ReplyKind
from sddorchestrator.mo_sdd.api import GitSnapshot

_BASE = "a" * 40
_OWNER = "src/sample/mo_owner/service.py"
_DELETED = "src/sample/mo_owner/unused.py"
_ADDED = "src/sample/mo_owner/new.py"
_MOVED = "src/sample/mo_owner/renamed.py"


class StableGit:
    def __init__(self) -> None:
        self.calls = 0
        self.clean = True
        self.head = _BASE

    def inspect(self, repository: Path) -> GitSnapshot:
        self.calls += 1
        return GitSnapshot(head=self.head, branch="feature/work", clean=self.clean)


class IndexedFiles:
    def __init__(self, names: tuple[str, ...]) -> None:
        self.names = set(names)

    def file_mode(self, repository: Path, path: str) -> str | None:
        return "100644" if path in self.names else None

    def verify_source(
        self, repository: Path, commit: str, path: str, content: bytes | None
    ) -> None:
        # Synthetic index fixture; committed blob behavior is exercised by real Git tests.
        if (path in self.names) != (content is not None):
            raise AssertionError("Fixture source membership mismatch")


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _reply(*changes: dict[str, object]) -> ModelReply:
    return ModelReply(ReplyKind.PATCH, json.dumps({"changes": changes}), _BASE)


def _context(root: Path, *allowed: str) -> ContextBundle:
    return ContextBundle(
        repository=root,
        task_id="MVP01-T05",
        base_commit=_BASE,
        branch="feature/work",
        area="CODE",
        task_type="GEN_CODE",
        run_type="DEVELOP",
        feature_ids=("CHANGES.VALIDATION",),
        files=(),
        manifest_sha256="b" * 64,
        byte_count=0,
        change_paths=allowed,
    )


def _fixture(root: Path) -> ChangeSetValidator:
    for name, contents in ((_OWNER, b"one\ntwo\n"), (_DELETED, b"unused\n")):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
    return ChangeSetValidator(StableGit(), IndexedFiles((_OWNER, _DELETED)))


class ChangeValidationTests(TestCase):
    def test_exact_edit_has_stable_final_bytes(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            validator = _fixture(root)
            original = (root / _OWNER).read_bytes()
            result = validator.validate(
                _context(root, _OWNER),
                _reply(
                    {
                        "action": "modify",
                        "path": _OWNER,
                        "old_sha256": _digest(original),
                        "old_text": "two\n",
                        "new_text": "three\n",
                    }
                ),
            )
            self.assertEqual((_OWNER,), tuple(item.path for item in result.files))
            item = result.files[0]
            self.assertEqual(ChangeAction.MODIFY, item.action)
            self.assertEqual(b"one\nthree\n", item.new_content)
            self.assertEqual(_digest(b"one\nthree\n"), item.new_sha256)
            self.assertEqual(original, (root / _OWNER).read_bytes())

    def test_add_modify_delete_and_rename_normalization(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            validator = _fixture(root)
            original = (root / _OWNER).read_bytes()
            unused = (root / _DELETED).read_bytes()
            result = validator.validate(
                _context(root, _OWNER, _DELETED, _ADDED, _MOVED),
                _reply(
                    {"action": "add", "path": _ADDED, "new_content": "added\n"},
                    {
                        "action": "modify",
                        "path": _OWNER,
                        "old_sha256": _digest(original),
                        "new_content": "modified\n",
                    },
                    {
                        "action": "rename",
                        "from_path": _DELETED,
                        "path": _MOVED,
                        "old_sha256": _digest(unused),
                        "new_content": "moved\n",
                    },
                ),
            )
            self.assertEqual((_DELETED,), result.delete_paths)
            self.assertEqual(4, len(result.files))
            self.assertEqual(
                {
                    _OWNER: ChangeAction.MODIFY,
                    _DELETED: ChangeAction.DELETE,
                    _ADDED: ChangeAction.ADD,
                    _MOVED: ChangeAction.ADD,
                },
                {item.path: item.action for item in result.files},
            )
            self.assertEqual(unused, (root / _DELETED).read_bytes())
            self.assertFalse((root / _ADDED).exists())
            self.assertFalse((root / _MOVED).exists())

    def test_stale_hunk_or_wrong_base_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            validator = _fixture(root)
            old = _digest((root / _OWNER).read_bytes())
            examples = (
                _reply(
                    {
                        "action": "modify",
                        "path": _OWNER,
                        "old_sha256": "0" * 64,
                        "new_content": "updated",
                    }
                ),
                _reply(
                    {
                        "action": "modify",
                        "path": _OWNER,
                        "old_sha256": old,
                        "old_text": "missing",
                        "new_text": "new",
                    }
                ),
            )
            for item in examples:
                with self.subTest(payload=item.payload):
                    with self.assertRaises(ChangeValidationError):
                        validator.validate(_context(root, _OWNER), item)
            wrong_base = replace(
                _reply({"action": "add", "path": _ADDED, "new_content": "hello"}),
                base_commit="f" * 40,
            )
            with self.assertRaises(ChangeValidationError) as mismatch:
                validator.validate(_context(root, _ADDED), wrong_base)
            self.assertEqual("INVALID_REPLY_BASE", mismatch.exception.code)

    def test_duplicate_path_traversal_and_symlink_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            validator = _fixture(root)
            link = root / "src/sample/mo_owner/link.py"
            link.symlink_to(root / _OWNER)
            unsafe = (
                ("../outside.py", "UNSAFE_PATH"),
                ("src/sample/mo_owner/link.py", "SYMLINK_DENIED"),
                ("src/sample/mo_owner/AGENTS.md", "PROTECTED_PATH"),
                ("src/sample/mo_owner/private.key", "PROTECTED_PATH"),
            )
            for name, code in unsafe:
                with self.subTest(name=name):
                    with self.assertRaises(ChangeValidationError) as rejected:
                        validator.validate(
                            _context(root, name),
                            _reply({"action": "add", "path": name, "new_content": "x"}),
                        )
                    self.assertEqual(code, rejected.exception.code)
            colliding = "src/sample/mo_owner/NEW.py"
            duplicate = _reply(
                {"action": "add", "path": _ADDED, "new_content": "first"},
                {"action": "add", "path": colliding, "new_content": "second"},
            )
            with self.assertRaises(ChangeValidationError) as repeated:
                validator.validate(_context(root, _ADDED, colliding), duplicate)
            self.assertEqual("DUPLICATE_OR_COLLIDING_PATH", repeated.exception.code)

    def test_reserved_and_unapproved_paths_fail(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            validator = _fixture(root)
            with self.assertRaises(ChangeValidationError) as unapproved:
                validator.validate(
                    _context(root, _OWNER),
                    _reply({"action": "add", "path": _ADDED, "new_content": "x"}),
                )
            self.assertEqual("CHANGE_SCOPE_DENIED", unapproved.exception.code)
            with self.assertRaises(ChangeValidationError) as area:
                validator.validate(
                    _context(root, "docs/FEATURES.md"),
                    _reply({"action": "add", "path": "docs/FEATURES.md", "new_content": "hello"}),
                )
            self.assertEqual("AREA_SCOPE_DENIED", area.exception.code)
            state_context = replace(
                _context(root, "docs/specs/STATE.json"),
                area="DOCS",
                task_type="UPD_DOCS",
            )
            with self.assertRaises(ChangeValidationError) as protected:
                validator.validate(
                    state_context,
                    _reply({"action": "add", "path": "docs/specs/STATE.json", "new_content": "{}"}),
                )
            self.assertEqual("PROTECTED_PATH", protected.exception.code)

    def test_one_invalid_file_keeps_all_files_unchanged(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            validator = _fixture(root)
            original = (root / _OWNER).read_bytes()
            with self.assertRaises(ChangeValidationError):
                validator.validate(
                    _context(root, _OWNER, _DELETED),
                    _reply(
                        {
                            "action": "modify",
                            "path": _OWNER,
                            "old_sha256": _digest(original),
                            "new_content": "changed\n",
                        },
                        {"action": "delete", "path": _DELETED, "old_sha256": "0" * 64},
                    ),
                )
            self.assertEqual(original, (root / _OWNER).read_bytes())
            self.assertEqual(b"unused\n", (root / _DELETED).read_bytes())

    def test_wrong_index_and_ambiguous_fragment_are_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            validator = _fixture(root)
            original = (root / _OWNER).read_bytes()
            with self.assertRaises(ChangeValidationError) as rejected:
                validator.validate(
                    _context(root, _ADDED),
                    _reply({"action": "delete", "path": _ADDED, "old_sha256": _digest(b"x")}),
                )
            self.assertEqual("NOT_TRACKED", rejected.exception.code)
            (root / _OWNER).write_bytes(b"dup\ndup\n")
            with self.assertRaises(ChangeValidationError) as ambiguous:
                validator.validate(
                    _context(root, _OWNER),
                    _reply(
                        {
                            "action": "modify",
                            "path": _OWNER,
                            "old_sha256": _digest(b"dup\ndup\n"),
                            "old_text": "dup\n",
                            "new_text": "another\n",
                        }
                    ),
                )
            self.assertEqual("AMBIGUOUS_FRAGMENT", ambiguous.exception.code)
            self.assertNotEqual(original, (root / _OWNER).read_bytes())

    def test_invalid_json_limits_and_git_drift_rejected(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            git = StableGit()
            validator = _fixture(root)
            corrupt = ModelReply(ReplyKind.PATCH, '{"changes":[],"changes":[]}', _BASE)
            with self.assertRaises(ChangeValidationError) as duplicated:
                validator.validate(_context(root, _ADDED), corrupt)
            self.assertEqual("DUPLICATE_JSON_KEY", duplicated.exception.code)
            short = ChangeSetValidator(git, IndexedFiles(()), ChangeLimits(max_payload_bytes=10))
            with self.assertRaises(ChangeValidationError) as oversized:
                short.validate(
                    _context(root, _ADDED),
                    _reply({"action": "add", "path": _ADDED, "new_content": "hello"}),
                )
            self.assertEqual("PAYLOAD_TOO_LARGE", oversized.exception.code)
            git.clean = False
            with self.assertRaises(ChangeValidationError) as dirty:
                short.validate(_context(root, _ADDED), _reply())
            self.assertEqual("STALE_REVISION", dirty.exception.code)

    def test_add_must_not_overwrite_an_untracked_file(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            validator = _fixture(root)
            destination = root / _ADDED
            destination.write_text("manual\n", encoding="utf-8")
            with self.assertRaises(ChangeValidationError) as conflict:
                validator.validate(
                    _context(root, _ADDED),
                    _reply({"action": "add", "path": _ADDED, "new_content": "replacement\n"}),
                )
            self.assertEqual("ADD_TARGET_EXISTS", conflict.exception.code)
            self.assertEqual("manual\n", destination.read_text(encoding="utf-8"))
