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

    def test_non_private_directory_is_rejected(self) -> None:
        with TemporaryDirectory() as temporary:
            directory = Path(temporary) / "evidence"
            directory.mkdir()
            os.chmod(directory, 0o755)
            with self.assertRaises(ArtifactError):
                LocalArtifactStore(directory)
