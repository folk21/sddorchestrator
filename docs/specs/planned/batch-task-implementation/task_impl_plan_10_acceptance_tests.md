---
type: GEN_TESTS
title: MVP02-BT-T10 — Batch Acceptance Test Plan (Advisory)
description: Reconcile fixture coverage, authorized installed-tool evidence and final clean-HEAD checks.
area: E2E_TESTS
runType: ACCEPT
---
# MVP02-BT-T10 — Batch Acceptance Test Plan (Advisory)

- **Normative task:** [MVP02-BT-T10](subspec.md#mvp02-bt-t10).

## Source and ownership

**Read:** `tests/integration/{fixture_repo.py,test_single_task_flow.py,test_failures_and_recovery.py}`, `tests/test_{task_loop,apatch_lifecycle,context_builder,change_validation,zip_handoff,run_persistence,cli,executor_selection}.py`, `run-tests.sh`, `docs/specs/STATE.json`, `AGENTS.md`, `docs/specs/AGENTS.md`, the batch sub-spec and the final public module contracts. **Candidate E2E_TESTS changes:** isolated integration fixtures, acceptance tests and minimally required test-only helpers. CODE defects return to their owning task; do not modify production logic to force passing tests.

## Candidate acceptance procedure

1. Create disposable, fully isolated Git fixtures with approved synthetic SDD task tables, task commit text, module map, public dependencies and fake worker/apatch transports; keep credentials and the developer's repository out of the model context.
2. Exercise `BT-A01`–`BT-A09`: four distinct tasks and mid-session resume; absent/stale module map; bounded context request; forged ZIP/metadata; unavailable model/isolation; initial versus follow-up branch; failed `CHK` with exactly two corrections; interrupted `APL` with `UNKNOWN`; checkpoint authorization and private diagnostic persistence.
3. Inject failures at every operation boundary and verify exact persisted intents/observations before and after process restart, including no duplicated `APL`, `CMT` or task selection. Review cleanup and local permission failures without weakening security assertions.
4. If separately authorized, perform a disposable installed-`apatch` compatibility canary and Codex containment/entitlement canary; capture exact version/flags, source SHA, commands, exit codes and redacted evidence. A skipped real canary remains `NOT_RUN`, never fixture-backed `PASS`.
5. Run focused tests, complete canonical `sh ./run-tests.sh`, SDD structural validators and final post-commit `apatch CHK` on the exact clean feature HEAD. Report actual success/failure and unresolved isolation/authorization gates without changing `featureAcceptances`.

## Acceptance evidence matrix

| Oracle | Required evidence |
| --- | --- |
| `BT-A01`, `BT-A06`, `BT-A08` | Task iteration/retry/resume and separate SDD progression fixtures |
| `BT-A02`, `BT-A03` | Context safety and executor refusal/authorized fake tests |
| `BT-A04`, `BT-A05` | Unsafe input, ZIP metadata and apatch recovery fixtures |
| `BT-A07` | Durable report, redaction and interruption evidence |
| `BT-A09` | Full checks and explicitly labeled installed-tool/live gaps |
