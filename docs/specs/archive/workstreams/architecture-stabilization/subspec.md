---
type: Specification
title: Architecture and SDD Stabilization
description: Bounded correction of architecture, SDD governance and source integrity before native execution.
---
# Architecture and SDD Stabilization

- **Stage:** `MVP-01` (stabilization before the first working vertical slice).
- **Workstream:** `architecture-stabilization`.
- **Status:** APPROVED for bounded stabilization on 2026-11-30; completed and archived on 2026-12-01.
- **Requirements approval:** APPROVED.
- **Implementation authorization:** GRANTED for `STAB-S01` manual governance and checks and `STAB-S02` manual selector consolidation and `STAB-S03` manual source-context consolidation and `STAB-S04` manual authorization/path consolidation and `STAB-S05` manual execution-boundary consolidation and `STAB-S06` for the completed manual documentation and acceptance scope. These grants are historical; no further dispatch is authorized.
- **Acceptance:** ACCEPTED by the developer on 2026-12-01 for the bounded offline stabilization scope, with the remaining limitations recorded in [engineering history](../../engineering-history.md). This does not accept individual product features or grant live execution.
- **Historical manual branch:** `feature/native-codex-policy-20261130` (local commits; publication is not authorized).
- **Umbrella:** [Product specification](../../../umbrella_spec_sddorchestrator.md).

## Scope and constraints

Restore one generic, source-pinned task lifecycle before expanding execution modes or batch automation. The existing single-task, executor, pilot and batch workstreams are suspended, not accepted. Their previously approved requirements and actual code remain inputs to reconciliation; no historical authorization permits dispatch while suspended. Do not add speculative layers, duplicate engines or new execution modes. Prefer deletion or replacement over compatibility paths without a demonstrated consumer. Native proposal-agent is the first future live route; strict controlled and isolated execution remain blocked pending their own evidence. No model invocation, automated `apatch` operation or publication is authorized here. External `apatch` remains the lifecycle owner.

## Task boundaries

| Task | Type | Area | Run type | Advisory plan | Dependencies | Status |
| --- | --- | --- | --- | --- | --- | --- |
| [STAB-S01](#stab-s01) | `UPD_DOCS` | `DOCS` | `DEVELOP` | [Plan](task_impl_plan_01_governance.md) | None | APPROVED |
| [STAB-S02](#stab-s02) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_02_task_discovery.md) | STAB-S01 | APPROVED |
| [STAB-S03](#stab-s03) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_03_source_context.md) | STAB-S02 | APPROVED |
| [STAB-S04](#stab-s04) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_04_authorization_paths.md) | STAB-S03 | APPROVED |
| [STAB-S05](#stab-s05) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_05_execution_boundaries.md) | STAB-S04 | APPROVED |
| [STAB-S06](#stab-s06) | `GEN_TESTS` | `E2E_TESTS` | `ACCEPT` | [Plan](task_impl_plan_06_acceptance.md) | STAB-S05 | APPROVED |

## Normative tasks and acceptance oracles

### STAB-S01

**Task:** Reconcile SDD state, architecture and engineering rules · **type:** `UPD_DOCS` · **area:** `DOCS` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** None. · **Advisory plan:** [task_impl_plan_01_governance.md](task_impl_plan_01_governance.md).

**Feature IDs:** `SDD.TASK_DISCOVERY`, `CHECKS.NON_LLM`.

#### Required outcome

Select one manual stabilization workstream, suspend prior execution plans without accepting them, and replace checkpoint-specific structural checks with data-driven document validation. Permit early focused verification and require evidence-based reuse and retirement decisions.

#### Acceptance oracle

**STAB-A01:** The selected checkpoint and linked plan resolve without a fixed task ID; an unrelated valid fixture passes and malformed references fail. Current guides identify the blocked live path; no acceptance or execution privilege is promoted.

### STAB-S02

**Task:** Generalize SDD task discovery and dependencies · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `STAB-S01`. · **Advisory plan:** [task_impl_plan_02_task_discovery.md](task_impl_plan_02_task_discovery.md).

**Feature IDs:** `SDD.TASK_DISCOVERY`, `CLI.TASK_CONTROL`.

#### Required outcome

Use one data-driven SDD metadata interpretation for single and batch selection. Task identities, counts, dependencies and branch metadata come from normative input; task dependencies are separate from execution prerequisites. Reject duplicate keys, ambiguous links, unknown dependencies and cycles.

#### Acceptance oracle

**STAB-A02:** At least two different synthetic target workstreams with different IDs and counts resolve using the same production code; invalid dependencies, authorization and format fail closed. The legacy T03 prerequisite is not interpreted as a task ID.

### STAB-S03

**Task:** Generalize target project layout and Git-pinned context · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `STAB-S02`. · **Advisory plan:** [task_impl_plan_03_source_context.md](task_impl_plan_03_source_context.md).

**Feature IDs:** `CONTEXT.RULE_BASED`, `CONTEXT.ON_DEMAND`, `CHANGES.VALIDATION`.

#### Required outcome

Use validated target layout metadata and source identities rather than the orchestrator package name. Context reads use tracked content of the approved Git revision; local ignored or untracked files are not admitted by default. Preserve explicit read and change scope, budgets and extension ancestry.

#### Acceptance oracle

**STAB-A03:** A second package/layout builds correct bounded context without changing orchestrator code. Ignored files, mismatched content, symlinks and scope expansion are refused.

### STAB-S04

**Task:** Unify authorization and protected path policy · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `STAB-S03`. · **Advisory plan:** [task_impl_plan_04_authorization_paths.md](task_impl_plan_04_authorization_paths.md).

**Feature IDs:** `SDD.TASK_DISCOVERY`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`.

#### Required outcome

Bind all decisions to exact repository, commit, branch and task at use time. Give path classification one authoritative owner, preserving distinct read, write and archive permissions. Refuse aliases and case-equivalent protected paths; do not trust model or target policy to widen global protection.

#### Acceptance oracle

**STAB-A04:** Stale approvals and source drift fail before context or execution; protected-path aliases and case variants fail at independent read/change/handoff boundaries.

### STAB-S05

**Task:** Consolidate task execution boundaries and verification · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `STAB-S04`. · **Advisory plan:** [task_impl_plan_05_execution_boundaries.md](task_impl_plan_05_execution_boundaries.md).

**Feature IDs:** `EXECUTION.TASK_LOOP`, `EXECUTION.PLUGINS`, `CHECKS.NON_LLM`.

#### Required outcome

Converge existing single-task, pilot and batch candidate processing on one task lifecycle; batch owns sequencing and session budget, executor owns transport, policies own mode gates. Remove superseded paths once equivalent behavior is tested. Strengthen dependency graph and invariant checks. No live invocation or automatic publication.

#### Acceptance oracle

**STAB-A05:** The same fixture candidate path produces consistent validation and review ZIP outcomes for single and batch entry points. Refusals and recovery invariants survive removal of duplicate paths. Architecture checks reject cycles and illegal dependency edges.

### STAB-S06

**Task:** Documentation sync and stabilization acceptance · **type:** `GEN_TESTS` · **area:** `E2E_TESTS` · **rtype:** `ACCEPT` · **Status:** APPROVED.

**Dependencies:** `STAB-S05`. · **Advisory plan:** [task_impl_plan_06_acceptance.md](task_impl_plan_06_acceptance.md).

**Feature IDs:** `CHECKS.NON_LLM`, `EXECUTION.TASK_LOOP`.

#### Required outcome

Reconcile current guides, module map and traceability before final verification. Retire superseded specs, plans and code only after confirming references, coverage and retained requirements. Demonstrate an external synthetic target through the unified offline lifecycle. Report remaining native live prerequisites separately.

#### Acceptance oracle

**STAB-A06:** All P0 findings have regression evidence, current documents and code agree, the full canonical suite passes on the final clean HEAD, and the developer makes an independent acceptance decision. No live claim follows from fixture success.
