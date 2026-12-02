---
type: UPD_DOCS
title: MVP02-EF-T04 — Executor Foundation Documentation Sync (Advisory)
description: Synchronize guides with observed implementation boundaries after the CODE tasks.
area: DOCS
runType: DEVELOP
---
# MVP02-EF-T04 — Executor Foundation Documentation Sync (Advisory)

- **Normative task:** [MVP02-EF-T04](subspec.md#mvp02-ef-t04).

## Implementation design and file scope

**Inspect:** `README.md`, `docs/{INSTALLATION.md,TESTS.md,FEATURES.md,APATCH.md}`, `docs/specs/README.md`, public `mo_models/contract.md` and CODE task results. **Propose:** updates only to operator-facing guides and navigation that demonstrably differ from actual interfaces; do not edit CODE-owned contracts, selected state or protected `AGENTS.md`.

Describe the supported discovery interface, report that Codex installation is optional for offline development, and distinguish installation observation from tool-free execution eligibility. Do not present proposed models, live `task run`, fallback or automated publication as shipped behavior.

### Documentation review inventory

| Candidate review | Expected observation |
| --- | --- |
| `README.md` CLI feature statement | Public commands match implemented commands |
| `docs/INSTALLATION.md` tool prerequisites | No mandatory Codex installation for offline validation |
| `docs/TESTS.md` safety notes | Development-test deferral and final checks remain accurate |
| `docs/specs/README.md` workstream navigation | Current approval, selection and pending acceptance remain explicit |
