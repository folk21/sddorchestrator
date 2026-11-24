"""Deferred MVP02-EF-T01 contract tests for provider-neutral plugin DTOs."""

from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest import TestCase

from sddorchestrator.mo_context.api import ContextBundle
from sddorchestrator.mo_models.api import (
    CapabilityEvidence,
    CapabilityState,
    ExecutionMode,
    ExecutorCapabilities,
    ExecutorIdentity,
    ExecutorPlugin,
    ModelCapability,
    ModelReply,
    ModelRequest,
    ModelResult,
    ReplyKind,
    RunStatus,
)


class FakePlugin:
    """Exercise the injectable protocol without any subprocess or file I/O."""

    def __init__(self) -> None:
        self.requests: list[ModelRequest] = []
        self.observed = ExecutorCapabilities(identity=ExecutorIdentity(plugin_id="fixture"))

    def probe(self) -> ExecutorCapabilities:
        return self.observed

    def execute(self, request: ModelRequest) -> ModelResult:
        self.requests.append(request)
        reply = ModelReply(ReplyKind.PATCH, '{"changes":[]}', request.context.base_commit)
        return ModelResult(
            status=RunStatus.COMPLETED,
            provider="fixture",
            model=request.model,
            reply=reply,
        )


class ExecutorPluginContractTests(TestCase):
    def test_protocol_fake_preserves_request_and_result(self) -> None:
        fake = FakePlugin()
        plugin: ExecutorPlugin = fake
        context = ContextBundle(
            repository=Path("/fixture"),
            task_id="MVP02-EF-T01",
            base_commit="a" * 40,
            branch="feature/fixture",
            area="CODE",
            task_type="GEN_CODE",
            run_type="DEVELOP",
            feature_ids=("EXECUTION.PLUGINS",),
            files=(),
            manifest_sha256="b" * 64,
            byte_count=0,
            change_paths=("src/sddorchestrator/mo_models/api.py",),
        )
        request = ModelRequest(
            context=context,
            model="test-model",
            timeout_seconds=19,
            max_output_bytes=512,
        )
        capabilities = plugin.probe()
        result = plugin.execute(request)
        self.assertEqual("fixture", capabilities.identity.plugin_id)
        self.assertIsNone(capabilities.identity.executable_path)
        self.assertIsNone(capabilities.identity.version)
        self.assertEqual(CapabilityState.UNKNOWN, capabilities.identity.verification.state)
        self.assertEqual(RunStatus.COMPLETED, result.status)
        self.assertEqual("test-model", result.model)
        self.assertIsNotNone(result.reply)
        if result.reply is not None:
            self.assertEqual(context.base_commit, result.reply.base_commit)
        self.assertEqual([request], fake.requests)
        self.assertIs(context, fake.requests[0].context)
        self.assertEqual(19, fake.requests[0].timeout_seconds)
        self.assertEqual(512, fake.requests[0].max_output_bytes)

    def test_unknown_capability_never_becomes_supported(self) -> None:
        capabilities = ExecutorCapabilities(identity=ExecutorIdentity("codex_cli"))
        observations = (
            capabilities.identity.verification,
            capabilities.controlled_proposal,
            capabilities.isolated_agent,
            capabilities.mode_evidence(ExecutionMode.CONTROLLED_PROPOSAL),
            capabilities.mode_evidence(ExecutionMode.ISOLATED_AGENT),
            capabilities.tool_free_isolation,
            capabilities.structured_output,
            capabilities.usage_reporting,
            capabilities.model_evidence("unobserved-model"),
        )
        self.assertTrue(all(item.state == CapabilityState.UNKNOWN for item in observations))
        for observation in observations:
            with self.assertRaises(TypeError):
                bool(observation.state)
        self.assertNotEqual(CapabilityState.UNKNOWN, CapabilityState.SUPPORTED)
        self.assertEqual("unknown", capabilities.model_evidence("missing").source)

    def test_conflicting_model_observations_remain_unknown(self) -> None:
        supported = CapabilityEvidence(CapabilityState.SUPPORTED, source="fixture")
        conflicting = ExecutorCapabilities(
            identity=ExecutorIdentity("fixture"),
            models=(ModelCapability("model-a", supported), ModelCapability("model-a")),
        )
        self.assertEqual(CapabilityState.UNKNOWN, conflicting.model_evidence("model-a").state)
        unique = ExecutorCapabilities(
            identity=ExecutorIdentity("fixture"), models=(ModelCapability("model-a", supported),)
        )
        self.assertEqual(CapabilityState.SUPPORTED, unique.model_evidence("model-a").state)
        with self.assertRaises(FrozenInstanceError):
            setattr(unique, "error_code", "overridden")

    def test_terminal_results_remain_distinct(self) -> None:
        self.assertEqual(
            {"COMPLETED", "BLOCKED", "FAILED", "TIMED_OUT", "CANCELLED"},
            {status.value for status in RunStatus},
        )
        for status in RunStatus:
            result = ModelResult(status=status, provider="fixture", model="test-model")
            self.assertEqual(status, result.status)
            self.assertIsNone(result.reply)
            self.assertIsNone(result.usage.input_tokens)
            self.assertIsNone(result.usage.output_tokens)
