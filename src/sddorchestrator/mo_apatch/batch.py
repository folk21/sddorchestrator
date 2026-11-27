"""Fail-closed batch operation planning, diagnostic classification and journaling."""

from __future__ import annotations

import hashlib
import re

from sddorchestrator.mo_apatch.api import (
    ApatchClientProtocol,
    ApatchError,
    ApatchStatus,
    BatchApatchDiagnostics,
    BatchApatchIntentJournalProtocol,
    BatchApatchPlan,
    BatchApatchPlanEvidence,
    CommandResult,
    GitState,
    LocalWorkflowRequest,
    StepResult,
)
from sddorchestrator.mo_apatch.recovery import valid_branch, valid_patch_name

_LOCAL = frozenset({"APL", "BRN", "FMT", "CHK", "CMT"})
_CONFIRMED = frozenset({"APL", "BRN", "FMT", "CHK", "CMT"})
_SHA40 = re.compile(r"[0-9a-f]{40}\Z")
_SHA64 = re.compile(r"[0-9a-f]{64}\Z")
_RESULT_ERROR = re.compile(r"(?m)^==> RESULT 4 \[CHK\]: ERROR(?:\s|$)")
_RESULT_SUCCESS = re.compile(r"(?m)^==> RESULT 4 \[CHK\]: SUCCESS(?:\s|$)")
_PYRIGHT_CODE = re.compile(r"\b(report[A-Za-z]{3,48})\b")
_RUFF_CODE = re.compile(r"(?m)^\s*(?:[^\n:]{1,160}:\d+:\d+:\s*)?([A-Z]{1,4}\d{3,4})\b")
_TEST_FAILURE = re.compile(r"(?m)^(?:FAILED \(failures=\d+|=+ \d+ failed\b|FAILED tests/)")


def _block(code: str) -> BatchApatchPlan:
    return BatchApatchPlan(operations=(), followup=False, status="BLOCKED", reason=code)


def _next(operations: tuple[str, ...], *, followup: bool) -> BatchApatchPlan:
    return BatchApatchPlan(operations=operations, followup=followup, status="READY")


class BatchApatchRecoveryPlanner:
    """Plan one local boundary from independently obtained evidence; never invoke apatch."""

    def plan(self, evidence: BatchApatchPlanEvidence) -> BatchApatchPlan:
        handoff = evidence.handoff
        git = evidence.git
        if (
            not valid_patch_name(handoff.destination.name)
            or not valid_branch(handoff.feature_branch)
            or _SHA40.fullmatch(handoff.base_commit) is None
            or _SHA64.fullmatch(handoff.sha256) is None
            or _SHA40.fullmatch(git.head) is None
        ):
            return _block("BATCH_APATCH_IDENTITY_INVALID")
        if not evidence.authorized_operations <= _LOCAL:
            return _block("BATCH_APATCH_REMOTE_DENIED")
        if evidence.unknown_external_effect:
            return _block("BATCH_APATCH_EFFECT_UNKNOWN")
        if evidence.failed_check:
            return _block("BATCH_APATCH_CORRECTION_REQUIRED")
        if not evidence.installed_contract_verified:
            return _block("BATCH_APATCH_COMPATIBILITY_UNVERIFIED")
        if evidence.last_confirmed_operation not in _CONFIRMED | {None}:
            return _block("BATCH_APATCH_HISTORY_INVALID")
        if git.head != handoff.base_commit and evidence.last_confirmed_operation != "CMT":
            return _block("BATCH_APATCH_GIT_DRIFT")

        status = evidence.status
        if status is None:
            if evidence.last_confirmed_operation is not None:
                return _block("BATCH_APATCH_STATUS_MISSING")
            predecessor = evidence.predecessor
            if predecessor is None:
                if (
                    git.branch not in {"main", "master"}
                    or not git.clean
                    or not evidence.synchronized_base_verified
                ):
                    return _block("BATCH_APATCH_BASE_UNVERIFIED")
                if not {"APL", "BRN"} <= evidence.authorized_operations:
                    return _block("BATCH_APATCH_NOT_AUTHORIZED")
                return _next(("APL", "BRN"), followup=False)
            if (
                predecessor.conflicts
                or predecessor.patch == handoff.destination.name
                or predecessor.phase != "committed"
                or predecessor.patch_applied is not True
                or predecessor.planned_branch != handoff.feature_branch
                or predecessor.actual_branch != handoff.feature_branch
                or predecessor.current_branch != handoff.feature_branch
                or git.branch != handoff.feature_branch
                or not git.clean
            ):
                return _block("BATCH_APATCH_PREDECESSOR_UNVERIFIED")
            if "APL" not in evidence.authorized_operations:
                return _block("BATCH_APATCH_NOT_AUTHORIZED")
            return _next(("APL",), followup=True)

        if (
            status.patch != handoff.destination.name
            or status.conflicts
            or status.planned_branch != handoff.feature_branch
            or status.actual_branch != handoff.feature_branch
            or status.current_branch != handoff.feature_branch
            or git.branch != handoff.feature_branch
            or status.patch_applied is not True
        ):
            return _block("BATCH_APATCH_STATUS_CONFLICT")
        if status.phase == "committed":
            if evidence.last_confirmed_operation != "CMT" or not git.clean:
                return _block("BATCH_APATCH_COMMIT_UNVERIFIED")
            return BatchApatchPlan(operations=(), followup=True, status="DONE")
        if status.phase == "patch_applied" and not git.clean:
            last = evidence.last_confirmed_operation
            if last in {"APL", "BRN"}:
                next_operation = "FMT" if evidence.format_configured else "CHK"
            elif last == "FMT":
                next_operation = "CHK"
            else:
                return _block("BATCH_APATCH_HISTORY_CONFLICT")
        elif (
            status.phase == "verified"
            and evidence.last_confirmed_operation == "CHK"
            and not git.clean
        ):
            next_operation = "CMT"
        else:
            return _block("BATCH_APATCH_RECOVERY_REQUIRES_REVIEW")
        if next_operation not in evidence.authorized_operations:
            return _block("BATCH_APATCH_NOT_AUTHORIZED")
        return _next((next_operation,), followup=True)


def classify_batch_check(
    result: CommandResult,
    status: ApatchStatus | None,
    git: GitState,
    *,
    expected_branch: str,
    expected_base: str,
    expected_patch: str,
    max_output_bytes: int = 65536,
) -> BatchApatchDiagnostics:
    """Recognize a proved local CHK failure without releasing private output."""
    stdout = result.stdout
    stderr = result.stderr
    stdout_digest = hashlib.sha256(stdout.encode("utf-8")).hexdigest()
    stderr_digest = hashlib.sha256(stderr.encode("utf-8")).hexdigest()
    verified = (
        status is not None
        and status.patch == expected_patch
        and status.planned_branch == expected_branch
        and status.phase == "patch_applied"
        and status.patch_applied is True
        and not status.conflicts
        and status.actual_branch == expected_branch
        and status.current_branch == expected_branch
        and git.branch == expected_branch
        and git.head == expected_base
        and not git.clean
        and result.exit_code is not None
        and result.exit_code > 0
        and not result.timed_out
        and not result.output_exceeded
        and len(stdout.encode("utf-8")) + len(stderr.encode("utf-8")) <= max_output_bytes
        and len(_RESULT_ERROR.findall(stdout)) == 1
        and _RESULT_SUCCESS.search(stdout) is None
    )
    if not verified:
        return BatchApatchDiagnostics(
            outcome="UNKNOWN",
            code="BATCH_APATCH_OUTCOME_UNVERIFIED",
            issue_codes=(),
            stdout_sha256=stdout_digest,
            stderr_sha256=stderr_digest,
            status_sha256=status.output_sha256 if status is not None else None,
            can_request_correction=False,
        )
    matching_codes = set(_PYRIGHT_CODE.findall(stdout + "\n" + stderr))
    matching_codes.update(_RUFF_CODE.findall(stdout + "\n" + stderr))
    codes = tuple(sorted(matching_codes)[:16])
    return BatchApatchDiagnostics(
        outcome="CHECK_FAILED",
        code="BATCH_APATCH_CHECK_FAILED",
        issue_codes=codes,
        stdout_sha256=stdout_digest,
        stderr_sha256=stderr_digest,
        status_sha256=status.output_sha256 if status is not None else None,
        can_request_correction=bool(codes or _TEST_FAILURE.search(stdout + "\n" + stderr)),
    )


class JournaledBatchApatchClient:
    """Wrap existing local stages with a required pre-operation intent boundary."""

    def __init__(
        self,
        client: ApatchClientProtocol,
        journal: BatchApatchIntentJournalProtocol,
        *,
        installed_contract_verified: bool = False,
    ) -> None:
        self.client = client
        self.journal = journal
        self.installed_contract_verified = installed_contract_verified

    def _execute(
        self,
        request: LocalWorkflowRequest,
        operation: str,
        plan: BatchApatchPlan,
    ) -> StepResult:
        name = request.handoff.destination.name
        if not self.installed_contract_verified:
            raise ApatchError("BATCH_APATCH_COMPATIBILITY_UNVERIFIED")
        if (
            plan.status != "READY"
            or plan.operations != (operation,)
            or not request.authorize_local_operations
            or operation not in {"APL", "FMT", "CHK", "CMT"}
            or (operation == "APL" and not plan.followup)
            or (
                operation in {"CHK", "CMT"}
                and request.run_type == "DEVELOP"
                and not request.authorize_batch_checks
            )
        ):
            raise ApatchError("BATCH_APATCH_STAGE_DENIED")
        try:
            self.journal.begin(name, operation)
        except Exception as exc:
            raise ApatchError("BATCH_APATCH_INTENT_NOT_PERSISTED") from exc
        result: StepResult | None = None
        try:
            if operation == "APL":
                if not plan.followup:
                    raise ApatchError("BATCH_APATCH_INITIAL_NOT_IMPLEMENTED")
                result = self.client.apply_followup(request)
            else:
                result = self.client.continue_local(request, operation)
        finally:
            try:
                self.journal.finish(name, operation, result)
            except Exception as exc:
                raise ApatchError("BATCH_APATCH_OUTCOME_NOT_PERSISTED") from exc
        if result is None:
            raise ApatchError("BATCH_APATCH_RESULT_UNVERIFIED")
        return result

    def execute(self, request: LocalWorkflowRequest, plan: BatchApatchPlan) -> StepResult:
        """Execute one authorized follow-up/continuation; never issue initial BRN."""
        if len(plan.operations) != 1:
            raise ApatchError("BATCH_APATCH_STAGE_DENIED")
        return self._execute(request, plan.operations[0], plan)
