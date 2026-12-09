"""Deferred regression scenarios for private immutable evidence artifacts."""

import os
import stat
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_artifacts.api import ArtifactError, ArtifactLimits
from sddorchestrator.mo_artifacts.local_store import LocalArtifactStore


class ArtifactStoreTests(TestCase):
    def test_private_mode_and_sha256(self) -> None:
        with TemporaryDirectory() as temporary:
            directory = Path(temporary) / "evidence"
            store = LocalArtifactStore(directory)
            reference = store.put("check_log", b"restricted diagnostic")
            self.assertEqual(b"restricted diagnostic", store.get(reference))
            self.assertEqual(0o700, stat.S_IMODE(directory.stat().st_mode))
            self.assertEqual(0o600, stat.S_IMODE((directory / reference.filename).stat().st_mode))
            self.assertNotIn("diagnostic", reference.filename)

    def test_oversized_or_modified_evidence_is_rejected(self) -> None:
        with TemporaryDirectory() as temporary:
            directory = Path(temporary) / "evidence"
            store = LocalArtifactStore(directory, ArtifactLimits(max_bytes=4))
            with self.assertRaises(ArtifactError):
                store.put("diff", b"too many bytes")
            reference = store.put("diff", b"safe")
            (directory / reference.filename).write_bytes(b"evil")
            with self.assertRaises(ArtifactError):
                store.get(reference)

    def test_symlinked_artifact_is_denied(self) -> None:
        with TemporaryDirectory() as temporary:
            directory = Path(temporary) / "evidence"
            store = LocalArtifactStore(directory)
            reference = store.put("diff", b"safe")
            target = directory / reference.filename
            target.unlink()
            target.symlink_to(Path(temporary) / "other")
            with self.assertRaises(ArtifactError):
                store.get(reference)

    def test_expiration_requires_explicit_cleanup(self) -> None:
        with TemporaryDirectory() as temporary:
            directory = Path(temporary) / "evidence"
            store = LocalArtifactStore(directory)
            reference = store.put("diff", b"safe")
            self.assertFalse(store.remove_expired(reference))
            expired = replace(
                reference,
                expires_at=(datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
            )
            self.assertTrue(store.remove_expired(expired))
            self.assertFalse((directory / reference.filename).exists())

    def test_retention_bound_and_opaque_identifier_contract(self) -> None:
        with TemporaryDirectory() as temporary:
            directory = Path(temporary) / "evidence"
            for days in (0, 366):
                with self.subTest(days=days), self.assertRaises(ArtifactError) as error:
                    LocalArtifactStore(directory, ArtifactLimits(retention_days=days))
                self.assertEqual("ARTIFACT_LIMITS_INVALID", error.exception.code)
                self.assertIs(type(error.exception.code), str)
            for days in (1, 365):
                with self.subTest(days=days):
                    store = LocalArtifactStore(directory, ArtifactLimits(retention_days=days))
                    reference = store.put("evidence", b"safe")
                    self.assertRegex(reference.artifact_id, r"^[0-9a-f]{32}$")
                    self.assertEqual(reference.artifact_id + ".bin", reference.filename)
                    self.assertEqual(
                        timedelta(days=days),
                        datetime.fromisoformat(reference.expires_at)
                        - datetime.fromisoformat(reference.created_at),
                    )

    def test_non_private_directory_is_rejected(self) -> None:
        with TemporaryDirectory() as temporary:
            directory = Path(temporary) / "evidence"
            directory.mkdir()
            os.chmod(directory, 0o755)
            with self.assertRaises(ArtifactError):
                LocalArtifactStore(directory)
