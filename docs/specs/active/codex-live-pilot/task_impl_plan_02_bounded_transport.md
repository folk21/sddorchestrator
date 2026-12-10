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

Inspect `src/sddorchestrator/mo_models/{api.py,contract.md,codex_probe.py,registry.py,codex_cli.py,native_process.py,pilot_security.py,pilot_transport.py,codec.py}`; use `mo_artifacts`, `mo_storage` and `mo_orchestration` public APIs/contracts for evidence and integration boundaries. Candidate code changes remain within owning modules, with focused security, probe and transport regressions. Read the three completed manual alignment tasks' outcomes before editing.

### Consolidation procedure

1. Separate the existing bounded process mechanics from version-specific diagnostics, exec argument construction and protocol interpretation inside `mo_models`. Reuse one bounded reader/deadline/cleanup implementation for metadata and native capture while retaining different command allowlists, stderr handling, budgets and evidence semantics. Do not create a generic process module or combine apatch/Git effects with model capture.
2. Wire the verified host-side T01 decision into the existing transport interfaces; preserve refusal-only defaults and strict-mode refusal. Reuse private disposable workspace preparation and source/protected-state checks. Bind actual execution identity, authorized request, context manifest, schema and exact invocation. Do not introduce a parallel executor lifecycle.
3. Validate the installed version's JSONL/usage contract using exact versioned sources and bounded synthetic fixtures. Investigate the first attempt's `PILOT_USAGE_INVALID` without assuming its original raw object. If additional counters are supported, validate their types, ranges and relationship to reported totals without double-counting. Preserve refusal for unknown fields or malformed events unless an explicitly documented compatible protocol rule applies. Do not fabricate or recover the missing first-attempt usage.
4. Retain available sanitized process identity, duration, exit, byte counts, sampled workspace and usage independently of candidate acceptance. Use existing evidence types and storage, not a new journal. Raw stream/prompt/source/credentials stay private. Keep limits and cleanup semantics unchanged unless explicitly approved.
5. Retire the consumed dated experiment wrapper and obsolete experiment-only DTOs after preserving evidence and tests of relevant restrictions. Remove corresponding public documentation from stable contracts. Leave the external private receipt intact. If separately approved live verification is necessary, use the reusable transport boundary with an exact operator grant rather than another dated pipeline. No replay or new model invocation is authorized by this plan.

### Regression inventory

| Fixture | Expected observation |
| --- | --- |
| Harmless process and fake capture tests | Bounds, cleanup, cancellation and output overflow preserve classifications |
| Exact version-specific JSONL and usage fixtures | Valid counters retained; invalid, unknown, duplicate or contradictory fields rejected |
| Failed candidate with valid telemetry | Available measurements preserved, failure not promoted to success |
| Missing or stale T01 evidence | No task model launch |
| Consumed experiment and retirement | No replay path, no lost historical evidence, no new production experiment policy |
