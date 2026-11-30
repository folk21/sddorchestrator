"""Offline Codex profile resolution and a refusal-only batch transport boundary."""

from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from collections.abc import Callable
from datetime import datetime, timezone
from typing import cast

from sddorchestrator.mo_context.api import BatchContextArchive
from sddorchestrator.mo_models.api import (
    BatchCodexProfile,
    BatchCodexProfileError,
    BatchCodexProfilePolicy,
    BatchCodexResolvedProfiles,
    BatchCodexTransportRequest,
    CapabilityState,
    ExecutionMode,
    ExecutorCapabilities,
    ExecutorPlugin,
    ModelResult,
    RunStatus,
)
from sddorchestrator.mo_models.registry import CodexCliPlugin, TrustedExecutorRegistry

_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_VERSION = re.compile(r"\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.]+)?\Z")
_MAX_CONFIG_BYTES = 16384
_MAX_ARCHIVE_BYTES = 2 * 1024 * 1024
_PROFILE_FIELDS = frozenset(
    {
        "alias",
        "model_id",
        "mode",
        "output_protocol",
        "timeout_seconds",
        "max_output_bytes",
        "max_input_tokens",
        "max_output_tokens",
    }
)
_POLICY_FIELDS = frozenset(
    {"schema_version", "executable_version", "installation_fingerprint", "profiles"}
)


def _external(value: object) -> object:
    """Treat declared plugin fields as untrusted runtime values."""
    return value


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Deny duplicate config keys rather than silently overriding authority."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
        result[key] = value
    return result


def _text(value: object) -> str:
    if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
        raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
    return value


def _integer(value: object, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise BatchCodexProfileError("BATCH_PROFILE_LIMIT_INVALID")
    return value


def parse_trusted_codex_profiles(raw: object) -> BatchCodexProfilePolicy:
    """Parse finite host-owned bytes, never model-output or repository instructions."""
    if not isinstance(raw, bytes) or not 0 < len(raw) <= _MAX_CONFIG_BYTES:
        raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
    try:
        document: object = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (ValueError, UnicodeError, TypeError, RecursionError) as error:
        raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID") from error
    if not isinstance(document, dict):
        raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
    fields = cast(dict[str, object], document)
    if frozenset(fields) != _POLICY_FIELDS:
        raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
    if fields["schema_version"] != 1 or type(fields["schema_version"]) is not int:
        raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
    version = fields["executable_version"]
    fingerprint = fields["installation_fingerprint"]
    if (
        not isinstance(version, str)
        or _VERSION.fullmatch(version) is None
        or not isinstance(fingerprint, str)
        or _SHA256.fullmatch(fingerprint) is None
    ):
        raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
    items_value: object = fields["profiles"]
    if not isinstance(items_value, list):
        raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
    items = cast(list[object], items_value)
    if not 1 <= len(items) <= 16:
        raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
    profiles: list[BatchCodexProfile] = []
    seen: set[str] = set()
    for entry in items:
        if not isinstance(entry, dict):
            raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
        values = cast(dict[str, object], entry)
        if frozenset(values) != _PROFILE_FIELDS:
            raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
        alias = _text(values["alias"])
        model = _text(values["model_id"])
        if alias in seen or values["output_protocol"] != "codex_jsonl_v1":
            raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
        seen.add(alias)
        mode_value = values["mode"]
        if not isinstance(mode_value, str):
            raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
        try:
            mode = ExecutionMode(mode_value)
        except ValueError as error:
            raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID") from error
        if mode is ExecutionMode.NATIVE_PROPOSAL_AGENT:
            raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
        profiles.append(
            BatchCodexProfile(
                alias=alias,
                model_id=model,
                mode=mode,
                output_protocol="codex_jsonl_v1",
                timeout_seconds=_integer(values["timeout_seconds"], 1, 600),
                max_output_bytes=_integer(values["max_output_bytes"], 1024, 1048576),
                max_input_tokens=_integer(values["max_input_tokens"], 1, 100000),
                max_output_tokens=_integer(values["max_output_tokens"], 1, 10000),
            )
        )
    return BatchCodexProfilePolicy(1, version, fingerprint, tuple(profiles))


class CodexBatchProfileResolver:
    """Check installed identity and model observations without granting execution."""

    def __init__(
        self,
        plugin: ExecutorPlugin | None = None,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self._plugin = plugin if plugin is not None else CodexCliPlugin()
        self._verifier = TrustedExecutorRegistry(self._plugin, clock=clock)

    def resolve(
        self,
        policy: object,
        *,
        work_model: object,
        retry_model: object,
    ) -> BatchCodexResolvedProfiles:
        """Require exact host mapping and observed capabilities for both profiles."""
        if not isinstance(policy, BatchCodexProfilePolicy):
            raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
        version = _external(policy.executable_version)
        fingerprint = _external(policy.installation_fingerprint)
        if (
            type(policy.schema_version) is not int
            or policy.schema_version != 1
            or not isinstance(version, str)
            or _VERSION.fullmatch(version) is None
            or not isinstance(fingerprint, str)
            or _SHA256.fullmatch(fingerprint) is None
            or not 1 <= len(policy.profiles) <= 16
        ):
            raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
        profiles: dict[str, BatchCodexProfile] = {}
        for candidate in cast(tuple[object, ...], policy.profiles):
            if not isinstance(candidate, BatchCodexProfile):
                raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
            alias = _text(candidate.alias)
            if alias in profiles or candidate.mode is ExecutionMode.NATIVE_PROPOSAL_AGENT:
                raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
            profiles[alias] = candidate
        if (
            not isinstance(work_model, str)
            or not isinstance(retry_model, str)
            or work_model not in profiles
            or retry_model not in profiles
        ):
            raise BatchCodexProfileError("BATCH_PROFILE_ALIAS_UNMAPPED")
        try:
            observed_value = _external(self._plugin.probe())
        except Exception as error:
            raise BatchCodexProfileError("BATCH_CODEX_PROBE_UNAVAILABLE") from error
        if not isinstance(observed_value, ExecutorCapabilities):
            raise BatchCodexProfileError("BATCH_CODEX_PROBE_UNAVAILABLE")
        observed = observed_value
        identity_error = self._verifier.verify_installation(observed)
        if identity_error is not None:
            raise BatchCodexProfileError(identity_error)
        if (
            observed.identity.version != policy.executable_version
            or observed.identity.installation_fingerprint != policy.installation_fingerprint
        ):
            raise BatchCodexProfileError("BATCH_CODEX_INSTALLATION_DRIFT")
        if observed.structured_output.state is not CapabilityState.SUPPORTED:
            raise BatchCodexProfileError("BATCH_CODEX_OUTPUT_UNVERIFIED")
        for profile in (profiles[work_model], profiles[retry_model]):
            _text(profile.model_id)
            mode = _external(profile.mode)
            if (
                not isinstance(mode, ExecutionMode)
                or profile.output_protocol != "codex_jsonl_v1"
                or not 1 <= profile.timeout_seconds <= 600
                or not 1024 <= profile.max_output_bytes <= 1048576
                or not 1 <= profile.max_input_tokens <= 100000
                or not 1 <= profile.max_output_tokens <= 10000
            ):
                raise BatchCodexProfileError("BATCH_PROFILE_CONFIG_INVALID")
            if observed.model_evidence(profile.model_id).state is not CapabilityState.SUPPORTED:
                raise BatchCodexProfileError("BATCH_CODEX_MODEL_UNVERIFIED")
            if observed.mode_evidence(profile.mode).state is not CapabilityState.SUPPORTED:
                raise BatchCodexProfileError("BATCH_CODEX_MODE_UNVERIFIED")
        return BatchCodexResolvedProfiles(
            work=profiles[work_model],
            retry=profiles[retry_model],
            identity=observed.identity,
        )


def prepare_batch_codex_request(
    archive: object,
    profile: object,
    *,
    role: str,
) -> BatchCodexTransportRequest:
    """Bind a verified finite context archive to a selected budgeted attempt."""
    if (
        role not in ("work", "retry")
        or not isinstance(archive, BatchContextArchive)
        or not isinstance(profile, BatchCodexProfile)
    ):
        raise BatchCodexProfileError("BATCH_CODEX_REQUEST_INVALID")
    if (
        len(archive.zip_bytes) > _MAX_ARCHIVE_BYTES
        or not archive.zip_bytes
        or hashlib.sha256(archive.zip_bytes).hexdigest() != archive.sha256
        or archive.manifest_sha256 != archive.context.manifest_sha256
        or not archive.context.task_id
        or not archive.context.base_commit
        or not profile.model_id
        or profile.mode is ExecutionMode.NATIVE_PROPOSAL_AGENT
        or not 1 <= profile.timeout_seconds <= 600
        or not 1024 <= profile.max_output_bytes <= 1048576
        or not 1 <= profile.max_input_tokens <= 100000
        or not 1 <= profile.max_output_tokens <= 10000
    ):
        raise BatchCodexProfileError("BATCH_CODEX_REQUEST_INVALID")
    try:
        with zipfile.ZipFile(io.BytesIO(archive.zip_bytes), "r") as packed:
            names = packed.namelist()
            if (
                not 1 <= len(names) <= 64
                or names[0] != "manifest.json"
                or len(names) != len(set(names))
                or any(
                    name not in {"manifest.json"}
                    and re.fullmatch(r"files/[0-9]{4}\.txt", name) is None
                    for name in names
                )
            ):
                raise BatchCodexProfileError("BATCH_CODEX_ARCHIVE_INVALID")
            for item in packed.infolist():
                if (
                    item.is_dir()
                    or (item.external_attr >> 16) & 0o170000 not in (0, 0o100000)
                    or item.file_size > 262144
                ):
                    raise BatchCodexProfileError("BATCH_CODEX_ARCHIVE_INVALID")
            if packed.testzip() is not None:
                raise BatchCodexProfileError("BATCH_CODEX_ARCHIVE_INVALID")
            manifest_bytes = packed.read("manifest.json")
        if hashlib.sha256(manifest_bytes).hexdigest() != archive.manifest_sha256:
            raise BatchCodexProfileError("BATCH_CODEX_ARCHIVE_INVALID")
        manifest: object = json.loads(manifest_bytes)
        if not isinstance(manifest, dict):
            raise BatchCodexProfileError("BATCH_CODEX_ARCHIVE_INVALID")
        fields = cast(dict[str, object], manifest)
        if (
            fields.get("task_id") != archive.context.task_id
            or fields.get("git_sha") != archive.context.base_commit
        ):
            raise BatchCodexProfileError("BATCH_CODEX_ARCHIVE_INVALID")
    except (zipfile.BadZipFile, OSError, ValueError, KeyError, RuntimeError, TypeError) as error:
        raise BatchCodexProfileError("BATCH_CODEX_ARCHIVE_INVALID") from error
    return BatchCodexTransportRequest(archive, profile, role)


class RefusalOnlyBatchCodexTransport:
    """Do not start Codex while independent host containment is unavailable."""

    def execute(self, request: BatchCodexTransportRequest) -> ModelResult:
        return ModelResult(
            status=RunStatus.BLOCKED,
            provider="codex-cli",
            model=request.profile.model_id,
            error_code="TOOL_FREE_ISOLATION_UNVERIFIED",
        )
