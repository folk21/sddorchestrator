"""Deferred regression scenarios for guarded local apatch lifecycle decisions."""

import hashlib
import json
import tempfile
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path

from sddorchestrator.mo_apatch.api import (
    ApatchError,
    CommandResult,
    GitState,
    LocalWorkflowRequest,
    StepOutcome,
)
from sddorchestrator.mo_apatch.client import LocalApatchClient
from sddorchestrator.mo_apatch.recovery import (
    parse_status,
    permitted_continuation,
    planned_local_actions,
)

PATCH_OLD = "sddorchestrator-PATCH-2026-11-22-10-00-old.zip"
PATCH_NEW = "sddorchestrator-PATCH-2026-11-22-11-00-new.zip"
BRANCH = "feature/sdd-task-plan-routing-metadata"
HEAD = "a" * 40


def report(patch: str, phase: str, *, conflict: bool = False) -> str:
    """Mirror the inspected human-readable apatch STS output structure."""
    evidence = "CONFLICT" if conflict else "VERIFIED"
    applied = "YES" if phase not in {"new", "applying"} else "PENDING"
    return (
        "==> PATCH STATUS 10 [STS]\n"
        f"Patch: {patch}\n"
        f"Planned branch: {BRANCH}\n"
        f"Recorded phase: {phase}\n"
        f"Current branch: {BRANCH} [VERIFIED]\n"
        f"Actual patch branch: {BRANCH} [{evidence}]\n"
        f"Patch applied: {applied} [RECORDED]\n"
        "==> Next suggested: NONE\n"
    )


class FakeGit:
    def __init__(self) -> None:
        self.state = GitState(head=HEAD, branch=BRANCH, clean=True)

    def inspect(self, repository: Path) -> GitState:
        return self.state


class FakeTransport:
    def __init__(self) -> None:
        self.phases = {PATCH_OLD: "committed", PATCH_NEW: "new"}
        self.calls: list[tuple[str, ...]] = []
        self.fail_operation = False
        self.git: FakeGit | None = None

    def run(
        self, repository: Path, args: tuple[str, ...], timeout_seconds: int, max_output_bytes: int
    ) -> CommandResult:
        self.calls.append(args)
        if args[0] == "op=STS":
            patch = args[1].split("=", 1)[1]
            return CommandResult(0, report(patch, self.phases[patch]), "")
        action = next(arg[3:] for arg in args if arg.startswith("op="))
        if not self.fail_operation:
            if self.git is not None:
                if action == "CMT":
                    self.git.state = replace(self.git.state, head="b" * 40, clean=True)
                else:
                    self.git.state = replace(self.git.state, clean=False)
            self.phases[PATCH_NEW] = {
                "APL": "patch_applied",
                "FMT": "patch_applied",
                "CHK": "verified",
                "CMT": "committed",
            }[action]
        number = {"APL": 3, "FMT": 12, "CHK": 4, "CMT": 5}[action]
        outcome = "ERROR" if self.fail_operation else "SUCCESS"
        return CommandResult(
            1 if self.fail_operation else 0,
            f"==> RESULT {number} [{action}]: {outcome} (0.01s)",
            "",
        )


class ApatchLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        archive = root / PATCH_NEW
        metadata = {
            "schema_version": 1,
            "repository": "sddorchestrator",
            "feature_branch": BRANCH,
            "patch_file": PATCH_NEW,
            "commit_message": "Complete local change\n\nPreserve provenance.",
        }
        with zipfile.ZipFile(archive, "w") as output:
            output.writestr(
                "sddorchestrator/.apatch/params.json", json.dumps(metadata).encode("utf-8")
            )
            output.writestr("sddorchestrator/src/project/module.py", "value = 1\n")
        from sddorchestrator.mo_handoff.api import HandoffResult

        self.handoff = HandoffResult(
            destination=archive,
            sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
            size_bytes=archive.stat().st_size,
            files=("src/project/module.py",),
            delete_paths=(),
            base_commit=HEAD,
            feature_branch=BRANCH,
            includes_registry=False,
        )
        self.git = FakeGit()
        self.transport = FakeTransport()
        self.transport.git = self.git
        self.client = LocalApatchClient(self.transport, self.git)
        self.request = LocalWorkflowRequest(
            repository=self.repo,
            handoff=self.handoff,
            previous_patch=PATCH_OLD,
            authorize_local_operations=True,
        )

    def test_new_branch_uses_apl_before_brn(self) -> None:
        operations = planned_local_actions(False, "DEVELOP")
        self.assertEqual(operations[:2], ("APL", "BRN"))
        self.assertNotIn("CHK", operations)

    def test_unfinished_followup_does_not_create_branch(self) -> None:
        result = self.client.apply_followup(self.request)
        self.assertEqual(result.outcome, StepOutcome.CONFIRMED)
        self.assertEqual(result.status.phase if result.status else None, "patch_applied")
        self.assertFalse(any("BRN" in arg for call in self.transport.calls for arg in call))
        self.assertTrue(any("followup=true" in call for call in self.transport.calls))

    def test_branch_mismatch_blocks_followup(self) -> None:
        self.git.state = replace(self.git.state, branch="feature/other")
        with self.assertRaisesRegex(ApatchError, "BASE_DRIFT"):
            self.client.apply_followup(self.request)
        self.assertEqual(self.transport.calls, [])

    def test_unknown_status_requires_reconciliation(self) -> None:
        self.transport.fail_operation = True
        result = self.client.apply_followup(self.request)
        self.assertEqual(result.outcome, StepOutcome.UNKNOWN)
        self.assertEqual(sum("op=APL" in call for call in self.transport.calls), 1)
        with self.assertRaisesRegex(ApatchError, "PATCH_REPLAY_OR_UNKNOWN"):
            self.client.apply_followup(self.request)
        self.assertNotIn("CMT", " ".join(" ".join(call) for call in self.transport.calls))

    def test_failed_chk_resumes_without_replaying_apl(self) -> None:
        self.transport.phases[PATCH_NEW] = "patch_applied"
        request = replace(self.request, run_type="ACCEPT")
        result = self.client.continue_local(request, "CHK")
        self.assertEqual(result.outcome, StepOutcome.CONFIRMED)
        self.assertEqual(result.status.phase if result.status else None, "verified")
        self.assertFalse(any("op=APL" in call for call in self.transport.calls))

    def test_unresolved_effect_blocks_continuation(self) -> None:
        self.transport.fail_operation = True
        self.client.apply_followup(self.request)
        with self.assertRaisesRegex(ApatchError, "UNRESOLVED_EXTERNAL_EFFECT"):
            self.client.continue_local(self.request, "FMT")

    def test_develop_does_not_run_chk(self) -> None:
        self.transport.phases[PATCH_NEW] = "patch_applied"
        with self.assertRaisesRegex(ApatchError, "RECOVERY_REQUIRES_REVIEW"):
            self.client.continue_local(self.request, "CHK")

    def test_remote_operations_are_denied_by_default(self) -> None:
        with self.assertRaisesRegex(ApatchError, "OPERATION_DENIED"):
            self.client.continue_local(self.request, "PSH")
        self.assertFalse(self.transport.calls)

    def test_deferred_commit_has_explicit_guard(self) -> None:
        self.transport.phases[PATCH_NEW] = "patch_applied"
        result = self.client.continue_local(self.request, "CMT")
        self.assertEqual(result.outcome, StepOutcome.CONFIRMED)
        self.assertTrue(any("disabledWithoutChk=MRG" in call for call in self.transport.calls))

    def test_missing_authorization_blocks_before_apatch(self) -> None:
        request = replace(self.request, authorize_local_operations=False)
        with self.assertRaisesRegex(ApatchError, "LOCAL_OPERATION_NOT_AUTHORIZED"):
            self.client.apply_followup(request)
        self.assertFalse(self.transport.calls)

    def test_uncertain_or_duplicate_sts_never_authorizes_replay(self) -> None:
        with self.assertRaisesRegex(ApatchError, "STS_UNVERIFIABLE"):
            parse_status(report(PATCH_NEW, "patch_applied") * 2, PATCH_NEW)
        self.assertFalse(
            permitted_continuation(
                parse_status(report(PATCH_NEW, "applying"), PATCH_NEW), "FMT", "DEVELOP"
            )
        )

    def test_synced_main_status_is_readable_but_never_actionable(self) -> None:
        synced_output = report(PATCH_OLD, "synced").replace(
            f"Current branch: {BRANCH} [VERIFIED]", "Current branch: main [VERIFIED]"
        )
        status = parse_status(synced_output, PATCH_OLD)
        self.assertEqual("synced", status.phase)
        self.assertEqual("main", status.current_branch)
        self.assertEqual(BRANCH, status.actual_branch)
        self.assertTrue(status.patch_applied)
        self.assertFalse(status.conflicts)
        for operation in ("APL", "FMT", "CHK", "CMT", "PSH"):
            self.assertFalse(permitted_continuation(status, operation, "ACCEPT"))

    def test_main_status_requires_completed_sync_and_applied_patch(self) -> None:
        for phase in ("patch_applied", "verified", "committed", "merged"):
            output = report(PATCH_OLD, phase).replace(
                f"Current branch: {BRANCH} [VERIFIED]", "Current branch: main [VERIFIED]"
            )
            with self.subTest(phase=phase):
                with self.assertRaisesRegex(ApatchError, "STS_UNVERIFIABLE"):
                    parse_status(output, PATCH_OLD)
        unapplied = report(PATCH_OLD, "synced")
        unapplied = unapplied.replace(
            f"Current branch: {BRANCH} [VERIFIED]", "Current branch: main [VERIFIED]"
        )
        unapplied = unapplied.replace(
            "Patch applied: YES [RECORDED]", "Patch applied: PENDING [RECORDED]"
        )
        with self.assertRaisesRegex(ApatchError, "STS_UNVERIFIABLE"):
            parse_status(unapplied, PATCH_OLD)
