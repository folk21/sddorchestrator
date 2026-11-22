---
type: GEN_CODE
title: MVP01-T04 — Task Implementation Plan (Advisory)
description: Advisory technical plan and test inventory for MVP01-T04.
area: CODE
runType: DEVELOP
---
# MVP01-T04 — Task Implementation Plan (Advisory)

- **Normative task:** [MVP01-T04](subspec.md#mvp01-t04).

## Implementation design and file scope

### Interfaces and files

**Inspect:** `mo_context/api.py`, T01 capability decision, `mo_logging/api.py`, `src/sddorchestrator/bootstrap.py`. **Propose:** `src/sddorchestrator/mo_models/{api.py,contract.md,codex_cli.py,codec.py}` and `tests/test_codex_executor.py`. Do not hardcode CLI flags until verified in T01.

### Result boundary (provisional)

```python
from dataclasses import dataclass
from enum import Enum

class EditKind(str, Enum):
    PATCH = "PATCH"
    NEEDS_CONTEXT = "NEEDS_CONTEXT"
    BLOCKED = "BLOCKED"

@dataclass(frozen=True)
class ModelReply:
    kind: EditKind
    payload: str
    base_commit: str
```

The wire schema and supported editing syntax must be selected from T01 evidence. The executor transports and validates response data only; `mo_changes` owns patch application and path authorization. JSON parse failure is not an empty successful patch.

### Executor sequence (conditional)

1. Confirm the executable/version and enforceable tool-denial capability; if unverified, return a blocked result without spawning Codex.
2. When eligible, use a fixed argument vector, constrained working directory and environment, deadline, and bounded output capture rather than interpolating model text into a shell command.
3. Decode one terminal reply, classify cancellation/timeouts/nonzero exit status separately, and report measured usage only when available.
4. Keep any full prompt or response in separately protected optional artifacts rather than general logs.

### Test inventory

| Test | Behavior checked |
| --- | --- |
| `tests/test_codex_executor.py::test_valid_patch_reply_from_fake_cli` | Decode a structured response without changing repository files |
| `::test_needs_context_and_blocked_are_distinct` | Keep additional-context requests separate from blocked results |
| `::test_invalid_json_and_oversized_stdout_fail` | Reject malformed or oversized executor replies |
| `::test_timeout_cancel_nonzero_exit` | Classify timeout, cancellation and nonzero exits independently |
| `::test_no_proven_tool_denial_blocks_execution` | Refuse execution when strict tool denial has not been verified |
| `::test_usage_unknown_is_not_zero` | Distinguish unavailable usage metrics from measured zero |


## Proposed v2 executor plugin contract (inactive)

Refactor only through a separately approved CODE task: preserve the public
`mo_models` response data boundary while introducing a narrow trusted plugin
protocol (`probe`, `execute`) and explicit `codex_cli` implementation. The
adapter must distinguish final message, machine-readable event stream,
structured PATCH schema, actual isolated-workspace edits and unknown effects.
`--json` alone is not schema validation; `--ephemeral` is not evidence of token
savings. Plugin-owned capabilities are probed on the installed executable;
profiles `luna` and `sol` resolve to independently verified model identifiers.
Map unverified tool-denial and unsupported agent environments to an explicit
`PluginCapabilityError` before process creation. Proposed fixtures cover
unavailable models, malformed JSONL/schema, process
interruption, duplicate root instructions, tool-attempt detection and a blocked
agent workspace without granting new privilege to the current T04 task.
