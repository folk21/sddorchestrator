"""Offline Codex profile resolution and transport refusal regression tests."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_context.api import BatchContextArchive, ContextBundle, pack_context_archive
from sddorchestrator.mo_models.api import (
    BatchCodexProfileError,
    BatchCodexTransportProtocol,
    BatchCodexTransportRequest,
    CapabilityEvidence,
    CapabilityState,
    ExecutionMode,
    ExecutorCapabilities,
    ExecutorIdentity,
    ModelCapability,
    ModelReply,
    ModelRequest,
    ModelResult,
    ReplyKind,
    RunStatus,
)
from sddorchestrator.mo_models.batch_codex import (
    CodexBatchProfileResolver,
    RefusalOnlyBatchCodexTransport,
    parse_trusted_codex_profiles,
    prepare_batch_codex_request,
)
from sddorchestrator.mo_models.codex_probe import fingerprint_executable

_NOW = datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc)
_SUPPORTED = CapabilityEvidence(CapabilityState.SUPPORTED, "trusted-fixture")


class FakeCodexPlugin:
    """Probe-only source; executing through this plugin is a test failure."""

    def __init__(self, capabilities: ExecutorCapabilities) -> None:
        self.capabilities = capabilities
        self.probe_count = 0
        self.execute_count = 0

    def probe(self) -> ExecutorCapabilities:
        self.probe_count += 1
        return self.capabilities

    def execute(self, request: ModelRequest) -> ModelResult:
        self.execute_count += 1
        raise AssertionError("Profile resolution must never execute a model")


class FakeBatchTransport:
    """Check immutable request/result plumbing without a process launch."""

    def __init__(self) -> None:
        self.requests: list[object] = []

    def execute(self, request: BatchCodexTransportRequest) -> ModelResult:
        self.requests.append(request)
        return ModelResult(
            status=RunStatus.COMPLETED,
            provider="fixture",
            model=request.profile.model_id,
            reply=ModelReply(
                ReplyKind.PATCH, '{"changes":[]}', request.archive.context.base_commit
            ),
        )


def policy_bytes(fingerprint: str, **changes: object) -> bytes:
    data: dict[str, object] = {
        "schema_version": 1,
        "executable_version": "0.171.0",
        "installation_fingerprint": fingerprint,
        "profiles": [
            {
                "alias": alias,
                "model_id": model,
                "mode": "CONTROLLED_PROPOSAL",
                "output_protocol": "codex_jsonl_v1",
                "timeout_seconds": 90,
                "max_output_bytes": 65536,
                "max_input_tokens": 30000,
                "max_output_tokens": 3000,
            }
            for alias, model in (("luna", "model-a"), ("sol", "model-b"))
        ],
    }
    data.update(changes)
    return json.dumps(data).encode("utf-8")


class BatchCodexProfileTests(TestCase):
    def setUp(self) -> None:
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.binary = Path(self.temp.name) / "codex"
        self.binary.write_bytes(b"synthetic codex fixture")
        self.binary.chmod(0o700)
        self.binary = self.binary.resolve(strict=True)
        self.fingerprint = fingerprint_executable(self.binary)
        self.policy = parse_trusted_codex_profiles(policy_bytes(self.fingerprint))
        self.observed = ExecutorCapabilities(
            identity=ExecutorIdentity(
                plugin_id="codex_cli",
                executable_path=str(self.binary.resolve()),
                version="0.171.0",
                verification=_SUPPORTED,
                installation_fingerprint=self.fingerprint,
                observed_at_utc=_NOW.isoformat(),
            ),
            controlled_proposal=_SUPPORTED,
            structured_output=_SUPPORTED,
            models=(ModelCapability("model-a", _SUPPORTED), ModelCapability("model-b", _SUPPORTED)),
        )
        self.fake = FakeCodexPlugin(self.observed)
        self.resolver = CodexBatchProfileResolver(self.fake, clock=lambda: _NOW)

    def resolve(self) -> None:
        resolved = self.resolver.resolve(self.policy, work_model="luna", retry_model="sol")
        self.assertEqual("model-a", resolved.work.model_id)
        self.assertEqual("model-b", resolved.retry.model_id)
        self.assertEqual(90, resolved.work.timeout_seconds)
        self.assertEqual(0, self.fake.execute_count)

    def reject(self, code: str) -> None:
        with self.assertRaises(BatchCodexProfileError) as error:
            self.resolver.resolve(self.policy, work_model="luna", retry_model="sol")
        self.assertEqual(code, error.exception.code)
        self.assertEqual(0, self.fake.execute_count)

    def test_fixture_fingerprint_is_pinned_to_resolved_executable(self) -> None:
        original = Path(self.temp.name) / "codex"
        self.assertEqual(self.binary, original.resolve(strict=True))
        self.assertEqual(self.fingerprint, fingerprint_executable(self.binary))
        self.assertEqual(self.observed.identity.executable_path, str(self.binary))

        alias = Path(self.temp.name) / "parent-alias"
        alias.symlink_to(self.binary.parent, target_is_directory=True)
        aliased_binary = alias / self.binary.name
        self.assertEqual(self.binary, aliased_binary.resolve(strict=True))
        alias_fingerprint = fingerprint_executable(aliased_binary)
        self.assertNotEqual(self.fingerprint, alias_fingerprint)
        self.fake.capabilities = replace(
            self.observed,
            identity=replace(self.observed.identity, installation_fingerprint=alias_fingerprint),
        )
        self.reject("EXECUTOR_INSTALLATION_CHANGED")

    def test_aliases_resolve_only_with_exact_installation_and_evidence(self) -> None:
        self.resolve()
        self.assertEqual(1, self.fake.probe_count)
        self.assertEqual(ExecutionMode.CONTROLLED_PROPOSAL, self.policy.profiles[0].mode)

    def test_invalid_config_and_profile_budgets_are_denied(self) -> None:
        for raw in (
            b'{"schema_version":1,"schema_version":1}',
            b"{}",
            b"\xff",
            b"{}" * 10000,
            policy_bytes(self.fingerprint, extra=1),
            policy_bytes(self.fingerprint, profiles=[]),
            policy_bytes(
                self.fingerprint,
                profiles=[
                    dict(
                        alias="luna",
                        model_id="m",
                        mode="CONTROLLED_PROPOSAL",
                        output_protocol="codex_jsonl_v1",
                        timeout_seconds=0,
                        max_output_bytes=65536,
                        max_input_tokens=10,
                        max_output_tokens=10,
                    )
                ],
            ),
        ):
            with self.subTest(raw=raw[:80]):
                with self.assertRaises(BatchCodexProfileError):
                    parse_trusted_codex_profiles(raw)
        with self.assertRaises(BatchCodexProfileError) as missing:
            self.resolver.resolve(self.policy, work_model="unknown", retry_model="sol")
        self.assertEqual("BATCH_PROFILE_ALIAS_UNMAPPED", missing.exception.code)
        self.assertEqual(0, self.fake.probe_count)

    def test_native_candidate_is_not_admitted_to_existing_batch_policy(self) -> None:
        raw = policy_bytes(self.fingerprint).replace(
            b"CONTROLLED_PROPOSAL", b"NATIVE_PROPOSAL_AGENT"
        )
        with self.assertRaises(BatchCodexProfileError) as parsed:
            parse_trusted_codex_profiles(raw)
        self.assertEqual("BATCH_PROFILE_CONFIG_INVALID", parsed.exception.code)
        native = replace(self.policy.profiles[0], mode=ExecutionMode.NATIVE_PROPOSAL_AGENT)
        self.policy = replace(self.policy, profiles=(native, self.policy.profiles[1]))
        self.fake.capabilities = replace(self.observed, native_proposal_agent=_SUPPORTED)
        self.reject("BATCH_PROFILE_CONFIG_INVALID")
        self.assertEqual(0, self.fake.probe_count)

    def test_model_output_and_mode_must_have_explicit_supported_evidence(self) -> None:
        self.fake.capabilities = replace(self.observed, structured_output=CapabilityEvidence())
        self.reject("BATCH_CODEX_OUTPUT_UNVERIFIED")
        self.fake.capabilities = replace(
            self.observed,
            models=(ModelCapability("model-a"), ModelCapability("model-b", _SUPPORTED)),
        )
        self.reject("BATCH_CODEX_MODEL_UNVERIFIED")
        self.fake.capabilities = replace(self.observed, controlled_proposal=CapabilityEvidence())
        self.reject("BATCH_CODEX_MODE_UNVERIFIED")

    def test_installation_drift_and_observation_expiration_are_rejected(self) -> None:
        self.fake.capabilities = replace(
            self.observed, identity=replace(self.observed.identity, version="0.170.0")
        )
        self.reject("BATCH_CODEX_INSTALLATION_DRIFT")
        self.fake.capabilities = replace(
            self.observed,
            identity=replace(
                self.observed.identity,
                observed_at_utc=(_NOW - timedelta(minutes=2)).isoformat(),
            ),
        )
        self.reject("EXECUTOR_OBSERVATION_STALE")
        self.fake.capabilities = self.observed
        self.binary.write_bytes(b"changed executable")
        self.reject("EXECUTOR_INSTALLATION_CHANGED")

    def test_unknown_default_capabilities_do_not_launch(self) -> None:
        self.fake.capabilities = replace(
            self.observed,
            models=(),
            structured_output=CapabilityEvidence(),
        )
        self.reject("BATCH_CODEX_OUTPUT_UNVERIFIED")
        self.assertEqual(0, self.fake.execute_count)

    def test_request_binds_archive_and_default_transport_is_refusal_only(self) -> None:
        self.resolve()
        manifest = json.dumps(
            {
                "schema_version": 1,
                "task_id": "MVP02-BT-T03",
                "git_sha": "a" * 40,
                "git_branch": "feature/test",
                "area": "CODE",
                "extra_round": 0,
                "dependency_mode": "fallback",
                "module_map_sha256": None,
                "plan_sha256": "b" * 64,
                "task_section_sha256": "c" * 64,
                "parent_manifest_sha256": None,
                "files": [],
                "change_paths": ["src/sddorchestrator/mo_models/batch_codex.py"],
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        content = pack_context_archive(manifest, ())
        context = ContextBundle(
            repository=Path(self.temp.name),
            task_id="MVP02-BT-T03",
            base_commit="a" * 40,
            branch="feature/test",
            area="CODE",
            task_type="GEN_CODE",
            run_type="DEVELOP",
            feature_ids=("EXECUTION.MODEL_ROUTING",),
            files=(),
            manifest_sha256=hashlib.sha256(manifest).hexdigest(),
            byte_count=0,
            change_paths=("src/sddorchestrator/mo_models/batch_codex.py",),
        )
        archive = BatchContextArchive(
            context=context,
            zip_bytes=content,
            sha256=hashlib.sha256(content).hexdigest(),
            manifest_sha256=context.manifest_sha256,
            module_map_sha256=None,
            dependency_mode="fallback",
            extra_round=0,
        )
        native = replace(self.policy.profiles[0], mode=ExecutionMode.NATIVE_PROPOSAL_AGENT)
        with self.assertRaises(BatchCodexProfileError) as invalid:
            prepare_batch_codex_request(archive, native, role="work")
        self.assertEqual("BATCH_CODEX_REQUEST_INVALID", invalid.exception.code)
        request = prepare_batch_codex_request(archive, self.policy.profiles[0], role="work")
        real = RefusalOnlyBatchCodexTransport()
        self.assertEqual(RunStatus.BLOCKED, real.execute(request).status)
        self.assertEqual("TOOL_FREE_ISOLATION_UNVERIFIED", real.execute(request).error_code)
        self.assertIsNone(real.execute(request).usage.input_tokens)
        fake = FakeBatchTransport()
        transport: BatchCodexTransportProtocol = fake
        result = transport.execute(request)
        self.assertEqual(RunStatus.COMPLETED, result.status)
        self.assertEqual(1, len(fake.requests))
        self.assertIs(request, fake.requests[0])
        with self.assertRaises(BatchCodexProfileError):
            prepare_batch_codex_request(
                replace(archive, sha256="a" * 64), self.policy.profiles[0], role="work"
            )

    def test_refusal_does_not_claim_usage_or_success(self) -> None:
        self.assertEqual(0, self.fake.execute_count)
        self.resolve()
        self.assertEqual(0, self.fake.execute_count)
