"""Public structured-event type and sink protocol."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LogEvent:
    event: str
    outcome: str
    scope: str


class EventSinkProtocol(Protocol):
    """Accept a bounded structured event without source content."""

    def emit(self, event: LogEvent) -> None: ...
