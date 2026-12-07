---
type: Specification Index
title: SDD Orchestrator — Specification Index
description: Current workstream, suspended references and developer-controlled checkpoint.
---
# SDD Orchestrator — Specification Index

## Current work

[Live Codex Pilot](active/codex-live-pilot/subspec.md) has approved requirements and T01–T05 authorization in dependency order. [STATE.json](STATE.json) selects T01 in `BLOCKED` pending local CLI and native protection evidence. Manual feasibility work and preparation of one bounded synthetic canary are approved, including the stated native residual risks; effective exec evidence and separate launch permission remain pending. No task is dispatchable.

[Executor Foundation](archive/workstreams/executor-foundation/subspec.md) and [Architecture and SDD Stabilization](archive/workstreams/architecture-stabilization/subspec.md) are archived after developer acceptance of their bounded offline scopes. No product-wide feature is accepted. See [engineering history](archive/engineering-history.md) for decisions and residual limits.

## Suspended workstreams

| Workstream | Retained scope |
| --- | --- |
| [Single Task Execution Loop](active/task-execution-loop/subspec.md) | Previously approved requirements; only historical T01 authorization, now on hold. |
| [Batch Task Implementation](planned/batch-task-implementation/subspec.md) | Previously approved offline preparation, not selected or accepted. |

These references retain distinct requirements and linked plans; no superseded plan is removed without verifying its retained obligations. They are not routine worker context. No live Codex run or automated publication is approved by this transition.

## Authorities

- [Umbrella specification](umbrella_spec_sddorchestrator.md): product direction and cross-project invariants.
- [SDD engineering guidance](AGENTS.md): document roles and verification policy.
- [Feature catalog](../FEATURES.md) and [cross-reference](feature-cross-ref.yaml): stable capabilities and implementation traceability, not acceptance.
- [Engineering history](archive/engineering-history.md): durable historical decisions; Git owns exact changes.

Run `python3 tools/specs/validate_docs.py` and `python3 tools/specs/validate_state.py` for structural verification. Final acceptance also requires the canonical checks on the intended clean HEAD and a separate developer decision.
