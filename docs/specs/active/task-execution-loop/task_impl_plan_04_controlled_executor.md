---
type: GEN_CODE
title: MVP01-T04 — Task Implementation Plan (Draft)
description: Advisory technical plan and test inventory for MVP01-T04.
area: CODE
runType: DEVELOP
---
# MVP01-T04 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Normative task:** [MVP01-T04](subspec.md#mvp01-t04).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T04-A01`, `MVP01-T04-A02`.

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

### Current partial implementation and unresolved capability gate

`mo_models/api.py` now defines a provider-neutral request, result and usage
boundary. `mo_models/codec.py` validates bounded replies and classifies an
already-captured process result without executing it; `mo_models/codex_cli.py`
refuses execution with `TOOL_FREE_ISOLATION_UNVERIFIED`. No model process is
spawned or claimed as verified. The actual Codex transport, CLI flags,
installed-version compatibility and proof of strict tool denial remain
**BLOCKED pending T01 local evidence and separate authorization**. Existing
`tests/test_codex_executor.py` cases are deferred and have not been executed.

### Execution sequence

1. Confirm discovered executable/version and an enforceable tool-denial mechanism. If unavailable, report `BLOCKED` and do not spawn an unrestricted agent.
2. Launch a fixed argument vector, scoped workdir, bounded environment, timeout and captured output bytes; never compose shell strings from model text.
3. Decode exactly one terminal response and explicit outcome; preserve cancellation and nonzero exit status distinctly.
4. Return model usage values when emitted, otherwise `unknown`. Keep prompt/response in protected optional artifacts, not normal logs.

### Test inventory

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_codex_executor.py::test_valid_patch_reply_from_fake_cli` | `A01`: structured output decoded without source mutation |
| `::test_needs_context_and_blocked_are_distinct` | `A01`: no silent conversion to `PATCH` |
| `::test_invalid_json_and_oversized_stdout_fail` | `A02`: malformed output rejected before ChangeSet |
| `::test_timeout_cancel_nonzero_exit` | `A02`: no false success on process failure |
| `::test_no_proven_tool_denial_blocks_execution` | `A02`: sandbox read-only is not a strict no-tools guarantee |
| `::test_usage_unknown_is_not_zero` | `A02`: faithful subscription/usage telemetry |

Record the proposed tests without executing or debugging them in this `DEVELOP` task; full verification belongs to MVP01-T11.

## Proposed v2 executor plugin contract (inactive)

Refactor only through a separately approved CODE task: preserve the public
`mo_models` response data boundary while introducing a narrow trusted plugin
protocol (`probe`, `execute`) and explicit `codex_cli` implementation. The
adapter must distinguish final message, machine-readable event stream,
structured PATCH schema, actual isolated-workspace edits and unknown effects.
`--json` alone is not schema validation; `--ephemeral` is not evidence of token
savings. Plugin-owned capabilities are probed on the installed executable;
profiles `luna` and `sol` resolve to independently verified model identifiers.
`CONTROLLED_PROPOSAL` remains blocked pending demonstrated no-tools mode;
`ISOLATED_AGENT` requires a new authorization and a reviewed execution sandbox.
No direct API or second executor plugin is part of the first implementation.
Proposed fixtures cover unavailable models, malformed JSONL/schema, process
interruption, duplicate root instructions, tool-attempt detection and a blocked
agent workspace without granting new privilege to the current T04 task.

## Deferred execution rule

Write the tests listed above as real deterministic assertions during this DEVELOP task,
but do **not** execute, debug or tune them to implementation results. Do not run
`run-tests.sh`, pytest, unittest or canonical `apatch CHK`; the final GEN_TESTS
task MVP01-T11 owns verification. When a prerequisite cannot be established
without an executable local feasibility probe, record it as BLOCKED and request
explicit authorization for that bounded research probe (not a test-suite run).
