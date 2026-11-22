"""Fail-closed Codex CLI boundary pending verified tool-free execution support."""

from sddorchestrator.mo_models.api import ModelRequest, ModelResult, RunStatus


class CodexCliExecutor:
    """Refuse model execution until an independently verified no-tools route exists.

    Codex read-only sandbox permissions do not prohibit agent tool calls. This
    adapter intentionally does not spawn Codex or accept a caller-supplied
    boolean to bypass the missing capability proof.
    """

    def execute(self, request: ModelRequest) -> ModelResult:
        return ModelResult(
            status=RunStatus.BLOCKED,
            provider="codex-cli",
            model=request.model,
            error_code="TOOL_FREE_ISOLATION_UNVERIFIED",
        )
