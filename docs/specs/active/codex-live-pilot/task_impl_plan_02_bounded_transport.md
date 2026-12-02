---
type: GEN_CODE
title: MVP02-LP-T02 — Bounded Native Transport (Advisory)
description: Design a replaceable native process and event adapter with verified file protection.
area: CODE
runType: DEVELOP
---
# MVP02-LP-T02 — Bounded Native Transport (Advisory)

- **Normative task:** [MVP02-LP-T02](subspec.md#mvp02-lp-t02).

## Implementation design and file scope

**Inspect:** `src/sddorchestrator/mo_models/{api.py,contract.md,codex_probe.py,codex_cli.py,registry.py}`, `src/sddorchestrator/mo_artifacts/{api.py,contract.md}`, and `mo_orchestration/api.py`. **Candidate changes after authorization:** bounded process/event adapter under `mo_models`, owned public DTOs in `mo_models/api.py` and `contract.md`, and focused fake-transport regressions in `tests/test_codex_pilot_transport.py`. Use existing module boundaries rather than a new top-level package.

### Suggested adapter design

Introduce an injected `CodexEventTransportProtocol` and immutable budget/terminal-evidence DTOs. Accept only an authorized private disposable workspace, verified native policy/risk approval and executable identity; model requests cannot construct them. Build a fixed, separately reviewed argument vector for the tested Codex version. Candidate flags are `exec`, `--sandbox read-only`, `--ephemeral`, `--ignore-user-config`, `--ignore-rules`, `--json`, `--output-schema` and `--skip-git-repo-check`; verify their effective semantics and interactions before use. Use no shell interpolation, no bypass flags, a minimal environment, existing authorized ChatGPT authentication, and stdin context delivery. Treat exit/JSONL, final schema and source integrity as separate gates. Read and parse bounded JSONL events, reject unknown/duplicate terminal events, enforce output/time/attempt limits and sanitize diagnostics. Treat token usage as optional evidence rather than defaulting to zero. Ensure cleanup failures remain `UNKNOWN` or `BLOCKED` as applicable, never success.

Keep transport unavailable without approved native protection/risk policy, verified model/CLI evidence and separate live permission. Retain the existing refusal-only defaults. Transport/cleanup tests must use fake or harmless child processes, not real Codex invocations or model credentials.

### Test inventory

| Candidate fixture | Expected observation |
| --- | --- |
| `tests/test_codex_pilot_transport.py::test_refuses_without_approved_native_policy` | Zero coding-model process attempts |
| `::test_rejects_overflow_or_malformed_jsonl` | Bounded failure without fallback |
| `::test_timeout_and_partial_cleanup_are_not_success` | Distinct timeout and unknown-effect outcomes |
| `::test_usage_without_provider_evidence_is_unknown` | No fabricated token counts |
