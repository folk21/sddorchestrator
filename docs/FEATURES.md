---
type: Feature Catalog
title: Features
description: Stable capability IDs and their brief intended purposes.
---
# Features

| Feature ID | Brief description |
| --- | --- |
| `CLI.HEALTH` | Inspect the local scaffold and report optional external tool availability. |
| `CLI.TASK_CONTROL` | Select, launch, inspect, pause and safely resume authorized SDD tasks. |
| `SDD.TASK_DISCOVERY` | Resolve one authorized task, its individual plan and dependency checkpoint. |
| `SDD.SCOPE_PROGRESS` | Keep verified task/scope progression separate from orchestration run status. |
| `CONTEXT.RULE_BASED` | Choose bounded source, contract and test context from repository rules. |
| `CONTEXT.ON_DEMAND` | Provide allowlisted additional file or symbol context on explicit request. |
| `CONTEXT.SESSIONS` | Reuse source-hashed context blocks across sequential module tasks with drift detection and full-refresh fallback. |
| `EXECUTION.CONTROLLED` | Run a tool-restricted model against prepared context and receive structured edits. |
| `EXECUTION.PLUGINS` | Select only trusted, capability-probed executor adapters; initially Codex CLI. |
| `EXECUTION.MODEL_ROUTING` | Route architect-classified complexity to verified lower-cost/stronger model profiles with explicit escalation policy. |
| `EXECUTION.BOUNDED_REPAIR` | Limit revisions, context extensions and model escalation using verified diagnostic evidence. |
| `EXECUTION.AGENT` | Run a fully capable coding agent inside an explicitly isolated workspace. |
| `EXECUTION.TASK_LOOP` | Perform bounded single-task implementation, validation and correction attempts. |
| `EXECUTION.MULTI_PROJECT` | Manage independent projects and sequential dependent tasks. |
| `CHANGES.VALIDATION` | Validate change sets against base contents and authorized change scope. |
| `CHANGES.ZIP_HANDOFF` | Create verified incremental ZIP artifacts compatible with external apatch. |
| `APATCH.LOCAL_WORKFLOW` | Coordinate verified local apatch operations and canonical checks. |
| `APATCH.RECOVERY` | Reconcile failures and continue or correct without replaying applied operations. |
| `APATCH.PUBLICATION` | Allow separately authorized push, pull request and merge workflow. |
| `CHECKS.NON_LLM` | Execute independent formatting, static, architecture, unit and build checks. |
| `CHECKS.ADAPTIVE` | Select risk-aware FAST, SCOPED and FULL verification without weakening canonical acceptance gates. |
| `OBS.DURABLE_RUNS` | Persist jobs, runs, attempts, operation state and evidence references. |
| `OBS.STRUCTURED_LOGS` | Emit bounded correlated operational logs without revealing secrets. |
| `OBS.USAGE` | Account for available model token, cache and runtime measurements. |
| `REVIEW.INDEPENDENT` | Perform read-only independent model and static code review. |
| `REVIEW.SCOPE_PACKAGE` | Prepare a verified evidence bundle for stronger-model scope review. |
| `SCHEDULING.DEFERRED` | Run bounded deferred, overnight and recurring jobs. |
| `TESTING.E2E` | Execute UI and end-to-end regression suites and retain traces. |
| `DOCS.CHANGE_JOURNAL` | Record task-level implementation deltas and documentation impact. |
| `DOCS.CONTRACT_GATE` | Check consistency of public API declarations and module contracts. |
| `DOCS.SCOPE_SYNC` | Prepare documentation synchronization packages after a sub-spec. |
| `DOCS.CHATGPT_SYNC` | Prepare updated repository snapshots or concise change packages for strong-model sessions. |

Feature IDs are stable product capability identifiers, **not** proof of implementation or acceptance. Active feature ownership, tests, and implementation status are tracked in [`specs/feature-cross-ref.yaml`](specs/feature-cross-ref.yaml); developer-approved acceptance is tracked in [`specs/STATE.json`](specs/STATE.json).
