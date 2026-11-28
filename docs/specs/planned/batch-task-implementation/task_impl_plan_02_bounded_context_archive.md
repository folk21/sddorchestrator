---
type: GEN_CODE
title: MVP02-BT-T02 — Bounded Context Archive Plan (Advisory)
description: Proposed source-pinned owner and public-dependency context packaging with bounded extensions.
area: CODE
runType: DEVELOP
---
# MVP02-BT-T02 — Bounded Context Archive Plan (Advisory)

- **Normative task:** [MVP02-BT-T02](subspec.md#mvp02-bt-t02).

## Source and ownership

**Read:** `src/sddorchestrator/MODULES.md`, `mo_context/{api.py,contract.md,builder.py,policy.py,exporter.py}`, `mo_sdd/{api.py,contract.md}`, `mo_models/{api.py,contract.md}`, `docs/specs/feature-cross-ref.yaml` and `tests/test_context_builder.py`. Inspect adjacent implementation only where the requested context assembly is owned. **Candidate CODE changes:** `mo_context/{api.py,contract.md,builder.py,policy.py}`, a narrow artifact builder, and focused tests.

## Candidate design

- Add an immutable context manifest containing target Git SHA, selected task-section and plan hashes, included paths with reasons, per-file SHA-256, area, read/edit scope, module-map hash and deterministic archive digest. Preserve the existing manual text export API.
- Resolve explicit owner modules from trusted task metadata and verified cross-reference ownership; include their complete allowed regular text files and focused tests. For dependencies, parse only **direct** `mo_*` edges in the module map and include `api.py`/`contract.md`, not private implementations. Reject stale, malformed, cyclic or contradictory map entries rather than treating them as permissions.
- If the map is missing, discover immediate `mo_*` directories under the approved code root and add bounded `api.py`/`contract.md` pairs of other modules; refuse missing public boundaries, unexpected symlinks or excess aggregate bytes. Never widen write permissions with a dependency fallback.
- Build a portable, deterministic archive plus a human-inspectable manifest. Delivery to Codex depends on the independently authorized transport: materialize only inside a verified disposable workspace or use supported bounded structured input, never pass an unrestricted path to the live target checkout.
- Normalize a structured `NEEDS_CONTEXT` request (`requested_paths`/`symbols`, `reason`), resolve against explicit independent read allowlists with separate round and byte limits, and append verified content to a new versioned manifest. Reject secret names, traversal, changed SHA and requests spanning unapproved owners.

## Verification inventory (run only with authorized batch checks)

| Fixture | Expected result |
| --- | --- |
| `test_context_archive_contains_one_task_and_owners` | No unrelated task/plan/private dependency code |
| `test_direct_dependency_map_and_fallback_budgets` | Stable public-only graph or explicit refusal |
| `test_context_request_cannot_expand_write_scope` | Additional read leaves edit scope invariant |
| `test_archive_digest_and_source_drift` | Stable bytes/hash or stale-source refusal |
| Existing `test_context_builder.py` | Manual export and read protections preserved |
