---
type: Specification Index
title: SDD Orchestrator — Specification Index
description: Current workstream, suspended references and developer-controlled checkpoint.
---
# SDD Orchestrator — Specification Index

## Current work

[Executor Foundation](active/executor-foundation/subspec.md) has approved requirements and offline authorization for T01–T05. [STATE.json](STATE.json) selects the final acceptance-test task for review. Canonical clean-HEAD verification and developer acceptance remain pending. No task is dispatchable and no product feature is accepted. [Architecture and SDD Stabilization](archive/workstreams/architecture-stabilization/subspec.md) is archived after the developer accepted its bounded offline scope; remaining limits are recorded in [engineering history](archive/engineering-history.md).

## Suspended workstreams

| Workstream | Retained scope |
| --- | --- |
| [Single Task Execution Loop](active/task-execution-loop/subspec.md) | Previously approved requirements; only historical T01 authorization, now on hold. |
| [Live Codex Pilot](planned/codex-live-pilot/subspec.md) | Unaccepted native protection, transport and review candidates. |
| [Batch Task Implementation](planned/batch-task-implementation/subspec.md) | Previously approved offline preparation, not selected or accepted. |

These references retain distinct requirements and linked plans; no superseded plan is removed without verifying its retained obligations. They are not routine worker context. No live Codex run or automated publication is approved by this transition.

## Authorities

- [Umbrella specification](umbrella_spec_sddorchestrator.md): product direction and cross-project invariants.
- [SDD engineering guidance](AGENTS.md): document roles and verification policy.
- [Feature catalog](../FEATURES.md) and [cross-reference](feature-cross-ref.yaml): stable capabilities and implementation traceability, not acceptance.
- [Engineering history](archive/engineering-history.md): durable historical decisions; Git owns exact changes.

Run `python3 tools/specs/validate_docs.py` and `python3 tools/specs/validate_state.py` for structural verification. Final acceptance also requires the canonical checks on the intended clean HEAD and a separate developer decision.
