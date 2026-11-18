"""Public CLI contract."""

from collections.abc import Sequence
from typing import Protocol


class CliProtocol(Protocol):
    """Run an in-process command and return a conventional exit status."""

    def run(self, argv: Sequence[str] | None = None) -> int: ...
