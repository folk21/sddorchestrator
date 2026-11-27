"""Fail-closed parsing and recovery decisions for the observed apatch STS text."""

import hashlib
import re

from sddorchestrator.mo_apatch.api import ApatchError, ApatchStatus

_PHASES = frozenset(
    {
        "new",
        "branch_created",
        "applying",
        "patch_applied",
        "verified",
        "committed",
        "pushed",
        "pr_created",
        "merged",
        "synced",
    }
)
_ZIP = re.compile(r"sddorchestrator-PATCH-[A-Za-z0-9_.-]+\.zip\Z")
_BRANCH = re.compile(r"feature/[A-Za-z0-9][A-Za-z0-9._/-]*\Z")
_MARKER = "==> PATCH STATUS 10 [STS]"


def valid_patch_name(name: str) -> bool:
    """Accept only a literal sddorchestrator handoff basename."""
    return bool(_ZIP.fullmatch(name) and ".." not in name and "/" not in name)


def valid_branch(name: str) -> bool:
    """Validate a normal feature branch without Git ref special syntax."""
    return bool(
        _BRANCH.fullmatch(name)
        and ".." not in name
        and "//" not in name
        and not name.endswith(("/", ".", ".lock"))
    )


def _required(lines: list[str], key: str) -> str:
    prefix = key + ": "
    values = [line[len(prefix) :] for line in lines if line.startswith(prefix)]
    if len(values) != 1 or not values[0].strip():
        raise ApatchError("STS_UNVERIFIABLE")
    return values[0].strip()


def _fact(value: str) -> tuple[str, str]:
    match = re.fullmatch(r"(.*?) \[(VERIFIED|RECORDED|CONFIG|CONFLICT|UNKNOWN)\](?: — .*)?", value)
    if not match:
        raise ApatchError("STS_UNVERIFIABLE")
    return match.group(1), match.group(2)


def parse_status(output: str, expected_patch: str) -> ApatchStatus:
    """Parse exactly one recorded STS block; reject ambiguous or conflicting reports."""
    if output.count(_MARKER) != 1 or not valid_patch_name(expected_patch):
        raise ApatchError("STS_UNVERIFIABLE")
    tail = output.split(_MARKER, 1)[1]
    lines = tail.splitlines()
    patch = _required(lines, "Patch")
    planned = _required(lines, "Planned branch")
    phase = _required(lines, "Recorded phase")
    current, current_proof = _fact(_required(lines, "Current branch"))
    actual, actual_proof = _fact(_required(lines, "Actual patch branch"))
    applied, applied_proof = _fact(_required(lines, "Patch applied"))
    synced_on_main = phase == "synced" and current == "main" and applied in {"YES", "ADOPTED"}
    if (
        patch != expected_patch
        or phase not in _PHASES
        or not valid_branch(planned)
        or not (valid_branch(current) or synced_on_main)
        or not valid_branch(actual)
        or current_proof != "VERIFIED"
        or actual_proof != "VERIFIED"
        or applied not in {"YES", "PENDING", "ADOPTED", "UNKNOWN"}
        or applied_proof not in {"RECORDED", "VERIFIED", "UNKNOWN"}
    ):
        raise ApatchError("STS_UNVERIFIABLE")
    conflict = any(
        " [CONFLICT]" in line or line.startswith("Current verification: STALE") for line in lines
    )
    is_applied = True if applied in {"YES", "ADOPTED"} else False if applied == "PENDING" else None
    return ApatchStatus(
        patch=patch,
        planned_branch=planned,
        current_branch=current,
        actual_branch=actual,
        phase=phase,
        patch_applied=is_applied,
        conflicts=conflict,
        output_sha256=hashlib.sha256(output.encode("utf-8")).hexdigest(),
    )


def permitted_continuation(
    status: ApatchStatus, operation: str, run_type: str, *, batch_check_authorized: bool = False
) -> bool:
    """Refuse replay and remote operations even when apatch itself might allow them."""
    if status.conflicts or status.current_branch != status.actual_branch:
        return False
    if operation == "FMT":
        return status.phase == "patch_applied" and status.patch_applied is True
    if operation == "CHK":
        return (
            (run_type == "ACCEPT" or (run_type == "DEVELOP" and batch_check_authorized))
            and status.phase == "patch_applied"
            and status.patch_applied is True
        )
    if operation == "CMT":
        return status.patch_applied is True and (
            (
                run_type == "DEVELOP"
                and not batch_check_authorized
                and status.phase == "patch_applied"
            )
            or (run_type == "DEVELOP" and batch_check_authorized and status.phase == "verified")
            or (run_type == "ACCEPT" and status.phase == "verified")
        )
    return False


def planned_local_actions(followup: bool, run_type: str) -> tuple[str, ...]:
    """Describe permitted ordering; planning never authorizes execution."""
    if run_type == "DEVELOP":
        trailing = ("FMT", "CMT", "STS")
    elif run_type == "ACCEPT":
        trailing = ("FMT", "CHK", "CMT", "CHK", "STS")
    else:
        raise ApatchError("RUN_TYPE_INVALID")
    return (("APL",) if followup else ("APL", "BRN")) + trailing
