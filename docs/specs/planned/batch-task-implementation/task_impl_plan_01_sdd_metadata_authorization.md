---
type: GEN_CODE
title: MVP02-BT-T01 — SDD Metadata and Authorization Plan (Advisory)
description: Proposed trusted workstream metadata, task eligibility and explicit batch authorization.
area: CODE
runType: DEVELOP
---
# MVP02-BT-T01 — SDD Metadata and Authorization Plan (Advisory)

- **Normative task:** [MVP02-BT-T01](subspec.md#mvp02-bt-t01).

## Source and ownership

**Read:** `docs/specs/AGENTS.md`, active task `subspec.md` and its matching plan, `docs/specs/state.schema.json`, `docs/specs/feature-cross-ref.yaml`, `src/sddorchestrator/mo_sdd/{api.py,contract.md,selection.py}`, `mo_project/{api.py,contract.md}`, `tests/test_sdd_selection.py`, and `tools/specs/{validate_docs.py,validate_state.py}`. **Candidate CODE changes:** `mo_sdd/{api.py,contract.md,selection.py}`, focused selection tests and approved validators. Update protected `AGENTS.md` only after a distinct explicit developer request.

## Candidate design

- Parse the single normative workstream `Feature branch` field and each selected task section's `Commit message` fenced body without duplicating task identity in plan front matter. Validate branch syntax, nonempty subject and body, task ID, plan association, dependency references and uniqueness. Do not accept a model-supplied commit message.
- Extend read-only selection with an immutable eligibility result (`task_id`, `plan_path`, `authorized`, `dependencies_verified`, `source_sha`, `feature_branch`, `commit_message`, `checkpoint_policy`). Keep the existing `TaskSourceProtocol.select()` behavior unchanged until its caller explicitly opts into batch selection.
- Take candidate task IDs from the target active sub-spec's normative task table; verify each dependency against approved durable evidence rather than a model status or mere commit existence. An interrupted task takes precedence over a new task.
- Introduce a separately supplied operator-signed/controlled batch authorization input bound to exact repository/workstream/branch, task IDs, allowed operations, limits and a source-policy version. A command-line `skipApproves` flag is not authorization.
- Resolve the `STATE.json` transition policy independently. The controller may propose an ordered checkpoint update only when permission and source identity are verified; use the subsequent external handoff mechanism, never direct Git mutation.

## Verification inventory (to author, not to run in DEVELOP)

| Fixture | Expected result |
| --- | --- |
| `test_batch_task_metadata_and_plan_match` | Branch and full commit body bind to one task/plan |
| `test_reject_missing_or_model_overridden_handoff_metadata` | Cannot synthesize branch or trust model text |
| `test_batch_dependencies_and_unfinished_task_precede_next` | No skip of unknown/incomplete predecessors |
| `test_batch_authorization_and_sdd_checkpoint_are_independent` | Draft task and unapproved state writes are blocked |
| Existing `test_sdd_selection.py` | One-task behavior remains unchanged |

**Governance boundary:** Developer approval permits read-only T01 metadata selection and a narrowly scoped batch per-task-check policy update. A separately authorized `STATE.json` transition, live Codex execution and T02–T10 implementation are not implied.
