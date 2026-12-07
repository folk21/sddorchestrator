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

Pin the selected task, verified dependencies, clean source commit, context manifest and change paths independently of Codex output. Compose an approved `NATIVE_PROPOSAL_AGENT` transport only after native policy and explicit authorization gates succeed. Translate only the bounded structured final proposal into a candidate `ModelResult`; use the existing validated `ChangeSet` and `ChangeSetZipProducer` rather than copying the agent workspace. Reject paths outside the selected task, unexpected Git/SDD files, source drift and unconfirmed external effects. Independently recheck protected state before handoff; never copy scratch workspace files into the target. Batch integration remains separately authorized under the batch specification. Keep `apatch` and target Git operations outside the agent runtime. Do not add a public task-run CLI before its own authorization.

### Test inventory

| Candidate fixture | Expected observation |
| --- | --- |
| `tests/test_task_loop.py` pinned-context regressions | Task and allowed change scope cannot drift |
| `tests/integration/test_codex_live_pilot.py::test_fake_candidate_enters_review_only` | Candidate ZIP requires independent validation |
| `::test_candidate_cannot_modify_target_repository` | No direct target source or Git mutation |
| `::test_executor_refusal_prevents_handoff` | No ZIP when required protection/authorization is missing |
