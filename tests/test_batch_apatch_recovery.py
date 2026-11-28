"""T05 offline local-operation planning, diagnostics and journal boundaries."""

import hashlib
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from sddorchestrator.mo_apatch.api import (
    ApatchError,
    ApatchStatus,
    BatchApatchPlan,
    BatchApatchPlanEvidence,
    CommandResult,
    GitState,
    LocalWorkflowRequest,
    StepOutcome,
    StepResult,
)
from sddorchestrator.mo_apatch.batch import (
    BatchApatchRecoveryPlanner,
    JournaledBatchApatchClient,
    classify_batch_check,
)
from sddorchestrator.mo_handoff.api import HandoffResult

_BRANCH = "feature/batch-implementation"
_PATCH = "sddorchestrator-PATCH-2026-11-27-11-55-task.zip"
_PRIOR = "sddorchestrator-PATCH-2026-11-27-11-00-prior.zip"
_HEAD = "a" * 40
_AUTHORIZED = frozenset({"APL", "BRN", "FMT", "CHK", "CMT"})


def _status(patch: str, phase: str = "patch_applied") -> ApatchStatus:
    return ApatchStatus(
        patch=patch,
        planned_branch=_BRANCH,
        actual_branch=_BRANCH,
        current_branch=_BRANCH,
        phase=phase,
        patch_applied=True,
        conflicts=False,
        output_sha256="b" * 64,
    )


class _Journal:
    def __init__(self) -> None:
        self.events: list[tuple[str, str, StepResult | None]] = []
        self.fail_begin = False
        self.fail_finish = False

    def begin(self, patch_name: str, operation: str) -> None:
        if self.fail_begin:
            raise OSError("journal offline")
        self.events.append((patch_name, operation, None))

    def finish(self, patch_name: str, operation: str, result: StepResult | None) -> None:
        if self.fail_finish:
            raise OSError("journal offline")
        self.events.append((patch_name, operation, result))


class _Client:
    def __init__(self, journal: _Journal) -> None:
        self.journal = journal
        self.calls: list[str] = []
        self.fail = False

    def inspect(self, repository: Path, patch: str) -> ApatchStatus:
        return _status(patch)

    def apply_followup(self, request: LocalWorkflowRequest) -> StepResult:
        self.calls.append("APL")
        if self.fail:
            raise ApatchError("EXTERNAL_UNAVAILABLE")
        return StepResult("APL", StepOutcome.CONFIRMED, 0, None, _status(_PATCH))

    def continue_local(self, request: LocalWorkflowRequest, operation: str) -> StepResult:
        self.calls.append(operation)
        if self.fail:
            raise ApatchError("EXTERNAL_UNAVAILABLE")
        return StepResult(operation, StepOutcome.CONFIRMED, 0, None, _status(_PATCH))


class BatchApatchRecoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.handoff = HandoffResult(
            destination=self.root / _PATCH,
            sha256="c" * 64,
            size_bytes=500,
            files=("src/package.py",),
            delete_paths=(),
            base_commit=_HEAD,
            feature_branch=_BRANCH,
            includes_registry=False,
        )
        self.planner = BatchApatchRecoveryPlanner()

    def evidence(
        self,
        *,
        git: GitState | None = None,
        predecessor: ApatchStatus | None = None,
        status: ApatchStatus | None = None,
        last_confirmed_operation: str | None = None,
        unknown_external_effect: bool = False,
        failed_check: bool = False,
        synchronized_base_verified: bool = True,
        installed_contract_verified: bool = True,
        authorized_operations: frozenset[str] = _AUTHORIZED,
    ) -> BatchApatchPlanEvidence:
        return BatchApatchPlanEvidence(
            handoff=self.handoff,
            git=git if git is not None else GitState(_HEAD, "main", True),
            predecessor=predecessor,
            status=status,
            last_confirmed_operation=last_confirmed_operation,
            unknown_external_effect=unknown_external_effect,
            failed_check=failed_check,
            synchronized_base_verified=synchronized_base_verified,
            installed_contract_verified=installed_contract_verified,
            authorized_operations=authorized_operations,
        )

    def test_initial_apl_then_brn_and_explicit_tool_gate(self) -> None:
        planned = self.planner.plan(self.evidence())
        self.assertEqual(("APL", "BRN"), planned.operations)
        self.assertFalse(planned.followup)
        denied = self.planner.plan(self.evidence(installed_contract_verified=False))
        self.assertEqual("BATCH_APATCH_COMPATIBILITY_UNVERIFIED", denied.reason)
        self.assertFalse(denied.operations)
        denied = self.planner.plan(self.evidence(synchronized_base_verified=False))
        self.assertEqual("BATCH_APATCH_BASE_UNVERIFIED", denied.reason)

    def test_followup_requires_committed_predecessor_and_clean_matching_branch(self) -> None:
        evidence = self.evidence(
            git=GitState(head=_HEAD, branch=_BRANCH, clean=True),
            predecessor=_status(_PRIOR, "committed"),
        )
        planned = self.planner.plan(evidence)
        self.assertEqual(("APL",), planned.operations)
        self.assertTrue(planned.followup)
        for state in (
            replace(evidence, predecessor=_status(_PRIOR)),
            replace(evidence, git=GitState(_HEAD, _BRANCH, False)),
            replace(evidence, git=GitState(_HEAD, "feature/other", True)),
        ):
            with self.subTest(state=state):
                self.assertEqual("BLOCKED", self.planner.plan(state).status)

    def test_confirmed_fmt_chk_commit_sequence_never_replays_apl(self) -> None:
        partial = self.evidence(
            git=GitState(_HEAD, _BRANCH, False),
            status=_status(_PATCH),
            last_confirmed_operation="APL",
        )
        self.assertEqual(("FMT",), self.planner.plan(partial).operations)
        self.assertEqual(
            ("CHK",), self.planner.plan(replace(partial, last_confirmed_operation="FMT")).operations
        )
        verified = replace(
            partial, status=_status(_PATCH, "verified"), last_confirmed_operation="CHK"
        )
        self.assertEqual(("CMT",), self.planner.plan(verified).operations)
        committed = replace(
            verified,
            status=_status(_PATCH, "committed"),
            last_confirmed_operation="CMT",
            git=GitState("d" * 40, _BRANCH, True),
        )
        self.assertEqual("DONE", self.planner.plan(committed).status)
        self.assertEqual((), self.planner.plan(committed).operations)

    def test_unknown_apl_and_failed_check_block_replay_and_retry(self) -> None:
        applied = self.evidence(
            git=GitState(_HEAD, _BRANCH, False),
            status=_status(_PATCH),
            last_confirmed_operation="FMT",
        )
        self.assertEqual(
            "BATCH_APATCH_EFFECT_UNKNOWN",
            self.planner.plan(replace(applied, unknown_external_effect=True)).reason,
        )
        self.assertEqual(
            "BATCH_APATCH_CORRECTION_REQUIRED",
            self.planner.plan(replace(applied, failed_check=True)).reason,
        )

    def test_status_mismatch_git_drift_and_remote_operations_refuse(self) -> None:
        applied = self.evidence(
            git=GitState(_HEAD, _BRANCH, False),
            status=_status(_PATCH),
            last_confirmed_operation="FMT",
        )
        self.assertEqual(
            "BATCH_APATCH_REMOTE_DENIED",
            self.planner.plan(replace(applied, authorized_operations=_AUTHORIZED | {"PSH"})).reason,
        )
        self.assertEqual(
            "BATCH_APATCH_STATUS_CONFLICT",
            self.planner.plan(replace(applied, status=_status(_PRIOR))).reason,
        )
        self.assertEqual(
            "BATCH_APATCH_GIT_DRIFT",
            self.planner.plan(replace(applied, git=GitState("e" * 40, _BRANCH, False))).reason,
        )

    def test_failed_chk_is_classified_without_leaking_source_or_credentials(self) -> None:
        output = (
            "secret=123456; /private/source/path.py:13:5 - error: Wrong argument "
            "(reportArgumentType)\n"
            "==> RESULT 4 [CHK]: ERROR (3.02s)\n"
        )
        observation = classify_batch_check(
            CommandResult(1, output, "token=another-secret\n"),
            _status(_PATCH),
            GitState(_HEAD, _BRANCH, False),
            expected_branch=_BRANCH,
            expected_base=_HEAD,
            expected_patch=_PATCH,
        )
        self.assertEqual("CHECK_FAILED", observation.outcome)
        self.assertEqual(("reportArgumentType",), observation.issue_codes)
        self.assertTrue(observation.can_request_correction)
        self.assertNotIn("secret", repr(observation))
        self.assertEqual(hashlib.sha256(output.encode()).hexdigest(), observation.stdout_sha256)

    def test_unknown_failure_and_conflicting_status_cannot_enable_correction(self) -> None:
        output = "==> RESULT 4 [CHK]: ERROR (3.02s)\n"
        base = CommandResult(1, output, "")
        for command, status, git in (
            (replace(base, timed_out=True), _status(_PATCH), GitState(_HEAD, _BRANCH, False)),
            (replace(base, output_exceeded=True), _status(_PATCH), GitState(_HEAD, _BRANCH, False)),
            (base, replace(_status(_PATCH), conflicts=True), GitState(_HEAD, _BRANCH, False)),
            (base, None, GitState(_HEAD, _BRANCH, False)),
            (base, _status(_PATCH), GitState(_HEAD, _BRANCH, True)),
            (
                replace(base, stdout="invalid marker"),
                _status(_PATCH),
                GitState(_HEAD, _BRANCH, False),
            ),
        ):
            with self.subTest(command=command, status=status):
                result = classify_batch_check(
                    command,
                    status,
                    git,
                    expected_branch=_BRANCH,
                    expected_base=_HEAD,
                    expected_patch=_PATCH,
                )
                self.assertEqual("UNKNOWN", result.outcome)
                self.assertFalse(result.can_request_correction)
                self.assertEqual((), result.issue_codes)

    def test_environment_check_failure_is_not_model_correctable(self) -> None:
        command = CommandResult(
            1,
            "No module named ruff\n==> RESULT 4 [CHK]: ERROR (0.10s)\n",
            "",
        )
        result = classify_batch_check(
            command,
            _status(_PATCH),
            GitState(_HEAD, _BRANCH, False),
            expected_branch=_BRANCH,
            expected_base=_HEAD,
            expected_patch=_PATCH,
        )
        self.assertEqual("CHECK_FAILED", result.outcome)
        self.assertFalse(result.can_request_correction)
        self.assertEqual((), result.issue_codes)

    def test_journaled_client_records_intent_before_any_transport_call(self) -> None:
        journal = _Journal()
        client = _Client(journal)
        wrapped = JournaledBatchApatchClient(client, journal, installed_contract_verified=True)
        request = LocalWorkflowRequest(
            self.root, self.handoff, previous_patch=_PRIOR, authorize_local_operations=True
        )
        plan = BatchApatchPlan(("APL",), True, "READY")
        result = wrapped.execute(request, plan)
        self.assertEqual(StepOutcome.CONFIRMED, result.outcome)
        self.assertEqual(2, len(journal.events))
        self.assertEqual("APL", journal.events[0][1])
        self.assertEqual(["APL"], client.calls)
        self.assertIsNone(journal.events[0][2])
        self.assertIsNotNone(journal.events[1][2])

    def test_journal_failure_blocks_external_call_and_unknown_result_is_recorded(self) -> None:
        journal = _Journal()
        client = _Client(journal)
        wrapped = JournaledBatchApatchClient(client, journal, installed_contract_verified=True)
        request = LocalWorkflowRequest(
            self.root, self.handoff, previous_patch=_PRIOR, authorize_local_operations=True
        )
        plan = BatchApatchPlan(("APL",), True, "READY")
        journal.fail_begin = True
        with self.assertRaisesRegex(ApatchError, "BATCH_APATCH_INTENT_NOT_PERSISTED"):
            wrapped.execute(request, plan)
        self.assertEqual([], client.calls)
        journal.fail_begin = False
        client.fail = True
        with self.assertRaisesRegex(ApatchError, "EXTERNAL_UNAVAILABLE"):
            wrapped.execute(request, plan)
        self.assertEqual(
            [("APL", None), ("APL", None)],
            [(operation, result) for _, operation, result in journal.events],
        )

    def test_unverified_tool_contract_prevents_external_calls(self) -> None:
        journal = _Journal()
        client = _Client(journal)
        wrapped = JournaledBatchApatchClient(client, journal)
        request = LocalWorkflowRequest(
            self.root, self.handoff, previous_patch=_PRIOR, authorize_local_operations=True
        )
        with self.assertRaisesRegex(ApatchError, "BATCH_APATCH_COMPATIBILITY_UNVERIFIED"):
            wrapped.execute(request, BatchApatchPlan(("APL",), True, "READY"))
        self.assertEqual([], journal.events)
        self.assertEqual([], client.calls)

    def test_initial_or_remote_stage_never_invokes_client(self) -> None:
        journal = _Journal()
        client = _Client(journal)
        wrapped = JournaledBatchApatchClient(client, journal, installed_contract_verified=True)
        request = LocalWorkflowRequest(self.root, self.handoff, authorize_local_operations=True)
        for plan in (
            BatchApatchPlan(("APL", "BRN"), False, "READY"),
            BatchApatchPlan(("APL",), False, "READY"),
            BatchApatchPlan(("PSH",), True, "READY"),
            BatchApatchPlan((), True, "BLOCKED"),
        ):
            with self.subTest(plan=plan):
                with self.assertRaisesRegex(ApatchError, "BATCH_APATCH_STAGE_DENIED"):
                    wrapped.execute(request, plan)
        self.assertEqual([], client.calls)
        self.assertEqual([], journal.events)


class BatchCheckAuthorizationTests(unittest.TestCase):
    def test_batch_develop_check_is_independently_authorized(self) -> None:
        from sddorchestrator.mo_apatch.recovery import permitted_continuation

        current = _status(_PATCH)
        self.assertFalse(permitted_continuation(current, "CHK", "DEVELOP"))
        self.assertTrue(
            permitted_continuation(current, "CHK", "DEVELOP", batch_check_authorized=True)
        )
        self.assertFalse(
            permitted_continuation(current, "CMT", "DEVELOP", batch_check_authorized=True)
        )
        self.assertTrue(
            permitted_continuation(
                _status(_PATCH, "verified"), "CMT", "DEVELOP", batch_check_authorized=True
            )
        )
        self.assertFalse(
            permitted_continuation(current, "PSH", "DEVELOP", batch_check_authorized=True)
        )

    def test_wrapper_does_not_allow_develop_chk_without_batch_grant(self) -> None:
        journal = _Journal()
        client = _Client(journal)
        wrapped = JournaledBatchApatchClient(client, journal, installed_contract_verified=True)
        request = LocalWorkflowRequest(
            Path("/tmp"),
            HandoffResult(Path("/tmp") / _PATCH, "c" * 64, 500, (), (), _HEAD, _BRANCH, False),
            authorize_local_operations=True,
        )
        plan = BatchApatchPlan(("CHK",), True, "READY")
        with self.assertRaisesRegex(ApatchError, "BATCH_APATCH_STAGE_DENIED"):
            wrapped.execute(request, plan)
        self.assertEqual([], client.calls)
        self.assertEqual([], journal.events)
        result = wrapped.execute(replace(request, authorize_batch_checks=True), plan)
        self.assertEqual("CHK", result.operation)
        self.assertEqual(["CHK"], client.calls)


if __name__ == "__main__":
    unittest.main()
