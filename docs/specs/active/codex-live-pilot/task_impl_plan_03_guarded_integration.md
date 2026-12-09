---
type: GEN_CODE
title: MVP02-LP-T03 — Guarded Single-Task Integration (Advisory)
description: Connect native model evidence to existing independent proposal validation and review.
area: CODE
runType: DEVELOP
---
# MVP02-LP-T03 — Guarded Single-Task Integration (Advisory)

- **Normative task:** [MVP02-LP-T03](subspec.md#mvp02-lp-t03).

## Implementation design and file scope

**Inspect:** `src/sddorchestrator/mo_sdd/{api.py,contract.md}`, `mo_orchestration/{api.py,contract.md,runner.py}`, `mo_context/{api.py,contract.md}`, `mo_changes/{api.py,contract.md}`, `mo_handoff/{api.py,contract.md}` and `mo_models/{api.py,contract.md}`. **Candidate changes after authorization:** CODE-owned integration adapter in `mo_orchestration`, relevant public DTOs/contracts and fake-candidate tests in `tests/test_task_loop.py`; add a narrow test fixture under `tests/integration/` for final acceptance.

### Integration outline

Reuse `TaskLoop`, `invoke_model()`, `require_completed_reply()`, `require_context_extension()`, `usage_evidence()` and `review_candidate()` through their existing owning boundaries; inspect actual interfaces before wiring. Pin the selected task, verified dependencies, clean source commit, context manifest and change paths independently of Codex output. Compose an approved `NATIVE_PROPOSAL_AGENT` transport only after native policy and explicit authorization gates succeed. Translate only the bounded structured final proposal into a candidate `ModelResult`; use the existing validated `ChangeSet` and `ChangeSetZipProducer` rather than copying the agent workspace. Reject paths outside the selected task, unexpected Git/SDD files, source drift and unconfirmed external effects. Independently recheck protected state before handoff; never copy scratch workspace files into the target. Batch integration remains separately authorized under the batch specification. Keep `apatch` and target Git operations outside the agent runtime. Do not add a public task-run CLI before its own authorization.

Prepare a small disposable independently configured target with an approved SDD task and actual source-pinned context. After T01/T02 and T06–T08 evidence is verified, obtain separate exact model/invocation and residual-risk authorization. Run the same shared path with the real transport, independently validate the ChangeSet and ZIP, preserve the run evidence using existing storage, and stop at `REVIEW_REQUIRED`. Do not execute candidate code or invoke apatch as part of this experiment. If unavailable or blocked, record that result without fallback or acceptance.

### Test inventory

| Candidate fixture | Expected observation |
| --- | --- |
| `tests/test_task_loop.py` pinned-context regressions | Task and allowed change scope cannot drift |
| `tests/integration/test_codex_live_pilot.py::test_fake_candidate_enters_review_only` | Candidate ZIP requires independent validation |
| `::test_candidate_cannot_modify_target_repository` | No direct target source or Git mutation |
| `::test_executor_refusal_prevents_handoff` | No ZIP when required protection/authorization is missing |
