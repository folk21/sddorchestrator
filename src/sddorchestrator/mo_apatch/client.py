"""Guarded local apatch CLI adapter; no remote operations or implicit retries."""

from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from pathlib import Path
from typing import cast

from sddorchestrator.mo_apatch.api import (
    ApatchError,
    ApatchLimits,
    ApatchStatus,
    CommandResult,
    CommandTransportProtocol,
    GitState,
    GitStateReaderProtocol,
    LocalWorkflowRequest,
    StepOutcome,
    StepResult,
)
from sddorchestrator.mo_apatch.recovery import (
    parse_status,
    permitted_continuation,
    valid_branch,
    valid_patch_name,
)

_SHA = re.compile(r"[0-9a-f]{40}\Z")
_RESULTS = {"APL": 3, "CHK": 4, "CMT": 5, "FMT": 12}


class LocalApatchClient:
    """Require observed STS and Git evidence before and after each local stage."""

    def __init__(
        self,
        transport: CommandTransportProtocol,
        git: GitStateReaderProtocol,
        limits: ApatchLimits = ApatchLimits(),
    ) -> None:
        self.transport = transport
        self.git = git
        self.limits = limits
        self._attempted_apl: set[str] = set()
        self._unresolved: set[str] = set()

    def inspect(self, repository: Path, patch: str) -> ApatchStatus:
        if not valid_patch_name(patch):
            raise ApatchError("PATCH_NAME_INVALID")
        result = self.transport.run(
            repository,
            ("op=STS", f"patch={patch}", "skipApproves=true"),
            self.limits.status_timeout_seconds,
            self.limits.max_output_bytes,
        )
        if result.exit_code != 0 or result.timed_out or result.output_exceeded:
            raise ApatchError("STS_UNAVAILABLE")
        return parse_status(result.stdout, patch)

    def _preflight(self, request: LocalWorkflowRequest, *, clean: bool) -> GitState:
        handoff = request.handoff
        name = handoff.destination.name
        if not request.authorize_local_operations:
            raise ApatchError("LOCAL_OPERATION_NOT_AUTHORIZED")
        if request.run_type not in {"DEVELOP", "ACCEPT"}:
            raise ApatchError("RUN_TYPE_INVALID")
        if not valid_patch_name(name) or not valid_branch(handoff.feature_branch):
            raise ApatchError("HANDOFF_INVALID")
        if _SHA.fullmatch(handoff.base_commit) is None:
            raise ApatchError("BASE_UNVERIFIED")
        if not re.fullmatch(r"[0-9a-f]{64}", handoff.sha256):
            raise ApatchError("HANDOFF_INVALID")
        destination = handoff.destination
        try:
            root = request.repository.resolve(strict=True)
            target = destination.resolve(strict=True)
            if (
                destination.is_symlink()
                or not destination.is_file()
                or target.is_relative_to(root)
                or destination.stat().st_size > self.limits.max_zip_bytes
                or destination.stat().st_size != handoff.size_bytes
            ):
                raise ApatchError("HANDOFF_UNSAFE")
            content = destination.read_bytes()
            if hashlib.sha256(content).hexdigest() != handoff.sha256:
                raise ApatchError("HANDOFF_CHANGED")
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                infos = archive.infolist()
                names = archive.namelist()
                if (
                    len(infos) > 66
                    or sum(item.file_size for item in infos) > 1048576
                    or any(item.file_size > 524288 for item in infos)
                    or names.count("sddorchestrator/.apatch/params.json") != 1
                    or len(names) != len(set(names))
                    or any(
                        not name.startswith("sddorchestrator/")
                        or name.endswith("/")
                        or any(part in {"", ".", ".."} for part in name.split("/"))
                        for name in names
                    )
                    or archive.testzip() is not None
                ):
                    raise ApatchError("HANDOFF_CORRUPT")
                raw_metadata: object = json.loads(
                    archive.read("sddorchestrator/.apatch/params.json")
                )
                if not isinstance(raw_metadata, dict):
                    raise ApatchError("HANDOFF_INVALID")
                metadata = cast(dict[str, object], raw_metadata)
                if (
                    metadata.get("schema_version") != 1
                    or metadata.get("repository") != "sddorchestrator"
                    or metadata.get("feature_branch") != handoff.feature_branch
                    or metadata.get("patch_file") != name
                    or metadata.get("base_commit", handoff.base_commit) != handoff.base_commit
                ):
                    raise ApatchError("HANDOFF_INVALID")
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
            if isinstance(exc, ApatchError):
                raise
            raise ApatchError("HANDOFF_UNAVAILABLE") from exc
        git = self.git.inspect(request.repository)
        if git.branch != handoff.feature_branch or git.head != handoff.base_commit:
            raise ApatchError("BASE_DRIFT")
        if clean and not git.clean:
            raise ApatchError("WORKTREE_DIRTY")
        return git

    def _result(
        self,
        request: LocalWorkflowRequest,
        operation: str,
        cmd: CommandResult,
    ) -> StepResult:
        status = None
        try:
            status = self.inspect(request.repository, request.handoff.destination.name)
        except ApatchError:
            pass
        marker = f"==> RESULT {_RESULTS[operation]} [{operation}]: SUCCESS"
        success_marker = (
            len(re.findall(r"(?m)^" + re.escape(marker) + r"(?:[ (]|$)", cmd.stdout)) == 1
        )
        expected = {
            "APL": "patch_applied",
            "FMT": "patch_applied",
            "CHK": "verified",
            "CMT": "committed",
        }
        try:
            git = self.git.inspect(request.repository)
        except ApatchError:
            git = None
        git_confirmed = (
            git is not None
            and git.branch == request.handoff.feature_branch
            and (
                (operation == "CMT" and git.head != request.handoff.base_commit and git.clean)
                or (
                    operation != "CMT" and git.head == request.handoff.base_commit and not git.clean
                )
            )
        )
        confirmed = (
            git_confirmed
            and cmd.exit_code == 0
            and not cmd.timed_out
            and not cmd.output_exceeded
            and success_marker
            and status is not None
            and not status.conflicts
            and status.phase == expected[operation]
            and status.actual_branch == request.handoff.feature_branch
            and status.current_branch == request.handoff.feature_branch
        )
        if operation == "FMT" and status is not None and status.patch_applied is not True:
            confirmed = False
        if not confirmed:
            self._unresolved.add(request.handoff.destination.name)
        return StepResult(
            operation=operation,
            outcome=StepOutcome.CONFIRMED if confirmed else StepOutcome.UNKNOWN,
            exit_code=cmd.exit_code,
            error_code=None if confirmed else "STAGE_UNCONFIRMED",
            status=status,
            stdout_sha256=hashlib.sha256(cmd.stdout.encode("utf-8")).hexdigest(),
        )

    def apply_followup(self, request: LocalWorkflowRequest) -> StepResult:
        """Apply a new ZIP only after a clean, committed predecessor is observed."""
        self._preflight(request, clean=True)
        if request.handoff.destination.name in self._attempted_apl:
            raise ApatchError("PATCH_REPLAY_OR_UNKNOWN")
        if request.previous_patch is None or not valid_patch_name(request.previous_patch):
            raise ApatchError("PREDECESSOR_REQUIRED")
        if request.previous_patch == request.handoff.destination.name:
            raise ApatchError("PATCH_REPLAY")
        prior = self.inspect(request.repository, request.previous_patch)
        if (
            prior.conflicts
            or prior.phase != "committed"
            or prior.patch_applied is not True
            or prior.current_branch != request.handoff.feature_branch
            or prior.actual_branch != request.handoff.feature_branch
        ):
            raise ApatchError("PREDECESSOR_UNCONFIRMED")
        self._attempted_apl.add(request.handoff.destination.name)
        cmd = self.transport.run(
            request.repository,
            (
                str(request.handoff.destination.resolve(strict=True)),
                "op=APL",
                "followup=true",
                "skipApproves=true",
            ),
            self.limits.operation_timeout_seconds,
            self.limits.max_output_bytes,
        )
        return self._result(request, "APL", cmd)

    def continue_local(self, request: LocalWorkflowRequest, operation: str) -> StepResult:
        """Resume only a permitted stage after freshly inspecting its patch status."""
        if operation not in {"FMT", "CHK", "CMT"}:
            raise ApatchError("OPERATION_DENIED")
        self._preflight(request, clean=False)
        if request.handoff.destination.name in self._unresolved:
            raise ApatchError("UNRESOLVED_EXTERNAL_EFFECT")
        current = self.inspect(request.repository, request.handoff.destination.name)
        if not permitted_continuation(
            current,
            operation,
            request.run_type,
            batch_check_authorized=request.authorize_batch_checks,
        ):
            raise ApatchError("RECOVERY_REQUIRES_REVIEW")
        args = [f"op={operation}", "skipApproves=true"]
        if (
            operation == "CMT"
            and request.run_type == "DEVELOP"
            and not request.authorize_batch_checks
        ):
            args.append("disabledWithoutChk=MRG")
        cmd = self.transport.run(
            request.repository,
            tuple(args),
            self.limits.operation_timeout_seconds,
            self.limits.max_output_bytes,
        )
        return self._result(request, operation, cmd)
