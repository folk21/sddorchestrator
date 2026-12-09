---
type: GEN_TESTS
title: MVP02-LP-T05 — Native Protection and Integration Acceptance (Advisory)
description: Reconcile native pilot security, transport and review-only handoff evidence.
area: E2E_TESTS
runType: ACCEPT
---
# MVP02-LP-T05 — Native Protection and Integration Acceptance (Advisory)

- **Normative task:** [MVP02-LP-T05](subspec.md#mvp02-lp-t05).

## Implementation design and file scope

**Inspect:** `tests/test_codex_executor.py`, T01–T03 unit regressions, `tests/integration/test_executor_capabilities.py`, `tests/integration/test_single_task_flow.py`, SDD validators and the CODE-owned module contracts. **Candidate changes after authorization:** `tests/integration/test_codex_live_pilot.py` plus narrowly justified E2E test adjustments; return production defects to their owning CODE task.

### Verification procedure

Reconcile LP-A07–LP-A10 against the alignment inventory, parser equivalence regressions, independent target inspection fixtures and consolidated native evidence. Verify the real T03 review-only run evidence, not merely a fake transport. Use fake transports and a disposable fixture checkout to exercise denied authorization, unsupported or changed CLI, missing workspace or approved native policy evidence, bounded JSONL parsing, cancellation/timeout, unknown cleanup, source drift and review-only handoff without any target source or Git mutation. Use the separately approved actual T03 evidence. If additional live verification is genuinely required, obtain separate exact authorization and bounded model budget; report `NOT_RUN` otherwise. Never replay the consumed canary. Check protected state before and after, and retain strict-mode refusal regressions. A successful canary is evidence for that environment only, not universal isolation proof.

Execute focused tests, `sh ./run-tests.sh`, both structural SDD validators and the installed canonical `apatch CHK` on the exact final clean HEAD. Distinguish recorded check results from developer authorization, acceptance and GitHub publication.

### Test inventory

| Candidate fixture | Expected observation |
| --- | --- |
| `tests/integration/test_codex_live_pilot.py::test_unauthorized_live_attempt_blocks` | No coding-model process |
| `::test_untrusted_workspace_changes_never_enter_zip` | Independent ChangeSet gate rejects scope violations |
| `::test_interruption_leaves_review_unresolved` | No success or blind replay |
| `tests/integration/test_executor_capabilities.py` | Existing refusal-only foundation still passes |
