"""Provider-neutral model request, reply, usage and outcome contracts."""

from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from sddorchestrator.mo_context.api import ContextBundle


class ReplyKind(str, Enum):
    """An explicit model decision; none may be inferred from missing data."""

    PATCH = "PATCH"
    NEEDS_CONTEXT = "NEEDS_CONTEXT"
    BLOCKED = "BLOCKED"


class RunStatus(str, Enum):
    """Transport and capability outcomes separate from reply intent."""

    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    CANCELLED = "CANCELLED"


class ModelProtocolError(ValueError):
    """A bounded error code without raw provider output."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class TokenUsage:
    """Reported token counts, or explicit absence of provider telemetry."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None
    source: str = "unknown"


@dataclass(frozen=True)
class ModelReply:
    """Parsed untrusted response; patch application belongs to mo_changes."""

    kind: ReplyKind
    payload: str
    base_commit: str


@dataclass(frozen=True)
class ModelRequest:
    """A pinned context and bounded executor options, not a privilege grant."""

    context: ContextBundle
    model: str
    timeout_seconds: int = 120
    max_output_bytes: int = 65536


@dataclass(frozen=True)
class ModelResult:
    """Observed outcome; a successful reply is not verified or applied code."""

    status: RunStatus
    provider: str
    model: str
    reply: ModelReply | None = None
    usage: TokenUsage = TokenUsage()
    version: str | None = None
    error_code: str | None = None


class ModelExecutorProtocol(Protocol):
    """Provider adapters cannot implicitly gain source or shell permissions."""

    def execute(self, request: ModelRequest) -> ModelResult: ...
