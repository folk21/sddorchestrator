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

### Prepared synthetic transport experiment

Under the separately approved December 4 synthetic exception, reuse `candidate_codex_args()`, the existing
bounded capture and `inspect_pilot_capture()` for a single transport-only
experiment, not a repository implementation request. Choose the exact
operator-authorized model and token budget before launch. Generate a private
scratch schema with a single required boolean `ok` property, `additionalProperties`
false, and the fixed synthetic stdin instruction `Return {"ok": true} as your
final response. Do not use tools.` The instruction is not a security control.
Require one successful terminal turn, valid reported usage within the approved
post-capture limits, and one final message matching the schema and expected
value. Any unexpected tool event, extra message, malformed output, process
failure, fixture drift or uncertain cleanup stops the experiment. Do not
produce a ChangeSet, ZIP or Git/apatch effect from this transport canary.

Use the approved 120-second and 65536-byte ceilings, one attempt and no retry.
The existing token-count checks are retrospective and are not a provider quota.
Keep the raw capture private and report only the observed version, policy
identity, terminal status, event count, reported usage and remaining gates.
Use the explicit operator-only `run_local_synthetic_canary()` in
`mo_models/native_process.py`. It reuses the successful selected-model launch
review and same scratch environment immediately before the fixed exec, then
returns a sanitized review and `PilotTransportObservation`. The existing
parser checks process evidence and terminal usage; synthetic-specific checks
reject tool events, incomplete items, unexpected messages and any reply other
than the exact boolean result. The dedicated home holds an exclusive private
attempt receipt (`sddo-synthetic-canary-2026-12-04.attempted`) containing the
installation fingerprint and argv-template digest. Retain it after every
consumed attempt, including failures. No automatic retries or reset; it is not
a security boundary against the trusted operator or compromised host.

The developer has approved the exact model `gpt-6.2-sol`, the 32768/2048
reported-token budgets and the single invocation. The operator runs the helper
explicitly with confirmation `RUN_ONE_SYNTHETIC_GPT_6_2_SOL_CANARY`, the
trusted launcher and approved `~/.sddo-codex` CODEX_HOME. Keep production dispatch
blocked even if the synthetic experiment succeeds. The checkpoint still owns
selection and separate production preflight must be resolved before T03.

## Test inventory

| Candidate fixture | Expected observation |
| --- | --- |
| `tests/test_codex_pilot_transport.py::test_refuses_without_approved_native_policy` | Zero coding-model process attempts |
| `::test_rejects_overflow_or_malformed_jsonl` | Bounded failure without fallback |
| `::test_timeout_and_partial_cleanup_are_not_success` | Distinct timeout and unknown-effect outcomes |
| `::test_usage_without_provider_evidence_is_unknown` | No fabricated token counts |
