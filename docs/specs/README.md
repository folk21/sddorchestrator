---
type: Specification Index
title: SDD Orchestrator — Specification Index
description: Current workstream, suspended references and developer-controlled checkpoint.
---
# SDD Orchestrator — Specification Index

## Current work

[Live Codex Pilot](active/codex-live-pilot/subspec.md) retains the approved pilot and adds the three manual offline alignment tasks T06–T08. The [checkpoint](STATE.json) selects T06 in `BLOCKED`: manual semantic alignment is authorized, automated dispatch is not. T01 production evidence remains unresolved; the first synthetic attempt failed and its one-shot approval is consumed. No new invocation or SDD task dispatch is authorized.

[Executor Foundation](archive/workstreams/executor-foundation/subspec.md) and [Architecture and SDD Stabilization](archive/workstreams/architecture-stabilization/subspec.md) are archived after developer acceptance of their bounded offline scopes. No product-wide feature is accepted. See [engineering history](archive/engineering-history.md) for decisions and residual limits.

## Suspended workstreams

| Workstream | Retained scope |
| --- | --- |
| [Single Task Execution Loop](active/task-execution-loop/subspec.md) | Previously approved requirements; only historical T01 authorization, now on hold. |
| [Batch Task Implementation](planned/batch-task-implementation/subspec.md) | Previously approved offline preparation, not selected or accepted. |

These references retain distinct requirements and linked plans; no superseded plan is removed without verifying its retained obligations. They are not routine worker context. No production task dispatch or automated publication is approved by this transition.

## Authorities

- [Umbrella specification](umbrella_spec_sddorchestrator.md): product direction and cross-project invariants.
- [SDD engineering guidance](AGENTS.md): document roles and verification policy.
- [Feature catalog](../FEATURES.md) and [cross-reference](feature-cross-ref.yaml): stable capabilities and implementation traceability, not acceptance.
- [Engineering history](archive/engineering-history.md): durable historical decisions; Git owns exact changes.

Run `python3 tools/specs/validate_docs.py` and `python3 tools/specs/validate_state.py` for structural verification. Final acceptance also requires the canonical checks on the intended clean HEAD and a separate developer decision.
