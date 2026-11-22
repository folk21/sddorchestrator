"""Small JSONL event sink for the bootstrap CLI."""

import json
import sys
from dataclasses import asdict
from typing import TextIO

from sddorchestrator.mo_logging.api import LogEvent


class StderrJsonSink:
    def __init__(self, stream: TextIO | None = None) -> None:
        self._stream = stream if stream is not None else sys.stderr

    def emit(self, event: LogEvent) -> None:
        self._stream.write(json.dumps(asdict(event), ensure_ascii=True, sort_keys=True) + "\n")
        self._stream.flush()
