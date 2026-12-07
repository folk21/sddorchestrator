---
type: Specification
title: MVP-02 — Executor Foundation
description: Approved offline executor plugin, capability evidence, and fail-closed selection requirements.
---
# MVP-02 — Executor Foundation

- **Stage:** `MVP-02` (bounded Stage 2 workstream).
- **Workstream:** `mvp-02-executor-foundation` (completed offline workstream).
- **Status:** APPROVED on 2026-12-02 for bounded offline implementation and verification; accepted and archived on 2026-12-02.
- **Requirements approval:** APPROVED for EF-R01–EF-R08 and EF-A01–EF-A05 on 2026-12-02.
- **Implementation authorization:** GRANTED on 2026-12-02 for `MVP02-EF-T01`, `MVP02-EF-T02`, `MVP02-EF-T03`, `MVP02-EF-T04`, and `MVP02-EF-T05` in the existing offline scope only; historical grant, no further dispatch.
- **Acceptance:** ACCEPTED by the developer on 2026-12-02 for the bounded offline Foundation (T01–T05, EF-A01–EF-A05). See [engineering history](../../engineering-history.md) for operator-reported verification and source identity. No product-wide feature acceptance or live execution is granted.
- **Roadmap:** [Umbrella specification](../../../umbrella_spec_sddorchestrator.md#20-delivery-stages).
- **Related candidate policy:** [MVP-01 v2 draft](../../../active/task-execution-loop/subspec.md#proposed-v2-amendment-cost-aware-execution-draft-not-operative), especially `MVP01-V2-R01`, `MVP01-V2-R02` and `MVP01-V2-A01`.

[Architecture stabilization](../architecture-stabilization/subspec.md) is accepted for its bounded offline scope. The developer approved the requirements, authorized all five offline tasks and accepted their bounded offline result. No live execution is authorized.

## Purpose and boundaries

Define a trusted, provider-neutral plugin interface, observable executor capabilities,
and fail-closed local selection for an initial Codex CLI plugin. This
workstream narrows the executor foundation portion of Stage 2; it does **not**
approve or replace the existing MVP-01 requirements, task sequence, or acceptance
oracles. Its requirements and task decomposition are approved only within the
bounded offline scope.

The previously selected `mvp-01-task-loop` remains on hold. Its v2 amendment remains non-operative; this narrower workstream does not activate or amend it. The safe no-execution Codex boundary remains operative. Requirements approval, task authorization and acceptance remain separate developer decisions.

## Normative requirements

- **EF-R01 — Trusted plugin contract:** An executor plugin exposes typed
  `probe` and `execute` operations with normalized results. It cannot choose a
  task, grant authorization, change read/write scope, select additional model
  privileges, or override budgets. Preserve compatibility with the existing
  `ModelRequest`/`ModelResult` and `ModelExecutorProtocol` boundary unless a
  separately approved contract migration establishes a verified replacement.
- **EF-R02 — Installation identity:** Capability evidence identifies the
  observed executable and version, collection method, and unavailable fields.
  A missing executable, ambiguous identity, unrecognized version, or stale
  evidence is not a supported capability. Evidence must be bound to the
  installation inspected, not to an unverified model assertion.
- **EF-R03 — Explicit capability states:** Represent each relevant execution
  mode, structured-output behavior, usage reporting, and requested model ID as
  supported, unsupported, or unknown, with source and limits. Missing evidence
  remains unknown; a successful `--version` or `--help` response alone cannot
  establish a safe tool-free execution path or model entitlement.
- **EF-R04 — Non-executing capability discovery:** Safe discovery is read-only
  with respect to project and Git state and must not invoke a model, start an
  agent, edit source, execute repository commands, or access credentials.
  Unavailable or contradictory observations are recorded as blocked or unknown,
  with bounded diagnostics; unexpected behavior must not trigger an alternate
  execution mode.
- **EF-R05 — Fail-closed selection:** Select from explicitly trusted plugin IDs;
  initially `codex_cli` is the only candidate. Unknown plugin IDs, unknown
  installation identity, unsupported mode or model ID, stale probes, or
  missing explicit operator/task authorization must block before model process
  creation. No automatic Agent Mode, direct API or provider fallback is allowed.
- **EF-R06 — Controlled-mode proof:** `CONTROLLED_PROPOSAL` cannot execute
  until an independently demonstrated, installation-specific mechanism prevents
  model tool invocation. Read-only sandboxing, prompt instructions and CLI JSON
  output are insufficient evidence. `ISOLATED_AGENT` is out of scope and needs
  a separate approved isolation/workspace policy.
- **EF-R07 — Truthful outcomes and telemetry:** Preserve distinct completed,
  blocked, failed, timeout and cancelled outcomes. Do not claim verified edits,
  accepted SDD tasks, supported model IDs, token counts or cache hits without
  corresponding evidence. Protect source, prompts and secrets from routine logs.
- **EF-R08 — Boundary preservation:** Any future plugin execution still uses
  independently authorized context, shared ChangeSet validation and external
  `apatch` handoff/verification gates. A probe or plugin result cannot alter
  `docs/specs/STATE.json`, run tests, mutate Git, publish remotely or mark an
  operation accepted.

## Acceptance oracles

- **EF-A01 — Contract compatibility:** An injectable fake plugin and existing
  model request/result adapters preserve task and context identity, declared
  budgets and normalized terminal outcomes without filesystem or Git effects.
- **EF-A02 — Unknown capability refusal:** Missing CLI, unsupported model,
  ambiguous or changed version, missing structured-output evidence and unknown
  tool isolation each produce an explicit blocked or unknown result before any
  coding-model process is spawned.
- **EF-A03 — Read-only probe evidence:** A deterministic fixture verifies that
  discovery collects installation identity, bounded observations and reason
  codes without modifying repository source, Git status, authorization or
  external `apatch` state.
- **EF-A04 — Selection safety:** Unregistered plugins, stale observations,
  unsupported mode/profile and attempted privilege escalation are refused;
  trusted registry membership alone does not make a mode executable.
- **EF-A05 — Regression and final checks:** Existing blocked Codex execution,
  model reply decoding and task-loop guardrails remain intact. The final
  acceptance stage records exact suite and canonical `apatch CHK` evidence for
  the intended clean HEAD; none of these checks grants developer acceptance.

## Authorized task sequence

The developer authorized these tasks in dependency order for offline verification
and completion. APPROVED denotes authorization, not acceptance.

| Task | Type | Area | Run type | Advisory plan | Dependencies | Status |
| --- | --- | --- | --- | --- | --- | --- |
| [MVP02-EF-T01](#mvp02-ef-t01) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_01_executor_contract.md) | None | APPROVED |
| [MVP02-EF-T02](#mvp02-ef-t02) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_02_codex_probe.md) | MVP02-EF-T01 | APPROVED |
| [MVP02-EF-T03](#mvp02-ef-t03) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_03_fail_closed_selection.md) | MVP02-EF-T01, MVP02-EF-T02 | APPROVED |
| [MVP02-EF-T04](#mvp02-ef-t04) | `UPD_DOCS` | `DOCS` | `DEVELOP` | [Plan](task_impl_plan_04_documentation_sync.md) | MVP02-EF-T01, MVP02-EF-T02, MVP02-EF-T03 | APPROVED |
| [MVP02-EF-T05](#mvp02-ef-t05) | `GEN_TESTS` | `E2E_TESTS` | `ACCEPT` | [Plan](task_impl_plan_05_acceptance_tests.md) | MVP02-EF-T01, MVP02-EF-T02, MVP02-EF-T03, MVP02-EF-T04 | APPROVED |

### MVP02-EF-T01

**Task:** Public plugin protocol and typed capabilities · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** None. · **Requirements:** `EF-R01`, `EF-R03`, `EF-R07`. · **Advisory plan:** [task_impl_plan_01_executor_contract.md](task_impl_plan_01_executor_contract.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `EXECUTION.CONTROLLED`.

**Acceptance oracles:** `EF-A01`.

#### Required outcome

Specify a trusted, injectable plugin protocol with typed probe evidence; preserve the current request, result and blocked Codex behavior.

### MVP02-EF-T02

**Task:** Safe local Codex installation discovery · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `MVP02-EF-T01`. · **Requirements:** `EF-R02`, `EF-R03`, `EF-R04`, `EF-R06`, `EF-R07`. · **Advisory plan:** [task_impl_plan_02_codex_probe.md](task_impl_plan_02_codex_probe.md).

**Feature IDs:** `EXECUTION.PLUGINS`.

**Acceptance oracles:** `EF-A02`, `EF-A03`.

#### Required outcome

Record bounded, installation-specific identity and UNKNOWN capabilities without model invocation or source effects; unavailable Codex remains blocked.

### MVP02-EF-T03

**Task:** Trusted registry and pre-execution selection · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `MVP02-EF-T01`, `MVP02-EF-T02`. · **Requirements:** `EF-R03`, `EF-R05`, `EF-R06`, `EF-R08`. · **Advisory plan:** [task_impl_plan_03_fail_closed_selection.md](task_impl_plan_03_fail_closed_selection.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `EXECUTION.CONTROLLED`.

**Acceptance oracles:** `EF-A02`, `EF-A04`.

#### Required outcome

Select only explicitly trusted executors when live capability evidence and separate operator authorization permit; unknown modes remain blocked.

### MVP02-EF-T04

**Task:** Operator-facing documentation sync · **type:** `UPD_DOCS` · **area:** `DOCS` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `MVP02-EF-T01`, `MVP02-EF-T02`, `MVP02-EF-T03`. · **Requirements:** `EF-R07`, `EF-R08`. · **Advisory plan:** [task_impl_plan_04_documentation_sync.md](task_impl_plan_04_documentation_sync.md).

**Feature IDs:** `EXECUTION.PLUGINS`.

**Acceptance oracles:** `EF-A05`.

#### Required outcome

Describe observed capabilities and limitations without implying live task execution or acceptance.

### MVP02-EF-T05

**Task:** Regression reconciliation and acceptance checks · **type:** `GEN_TESTS` · **area:** `E2E_TESTS` · **rtype:** `ACCEPT` · **Status:** APPROVED.

**Dependencies:** `MVP02-EF-T01`, `MVP02-EF-T02`, `MVP02-EF-T03`, `MVP02-EF-T04`. · **Requirements:** `EF-R01`, `EF-R02`, `EF-R03`, `EF-R04`, `EF-R05`, `EF-R06`, `EF-R07`, `EF-R08`. · **Advisory plan:** [task_impl_plan_05_acceptance_tests.md](task_impl_plan_05_acceptance_tests.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `EXECUTION.CONTROLLED`.

**Acceptance oracles:** `EF-A01`, `EF-A02`, `EF-A03`, `EF-A04`, `EF-A05`.

#### Required outcome

Reconcile planned unit and integration assertions, run final configured checks, record evidence and leave acceptance to the developer.

The source and task selection gates stay unchanged. This archived workstream
is not dispatchable; an approved plan alone never grants model privileges.

## Out of scope and activation gates

- No live Codex invocation, agent workspace, automatic tool enablement,
  `task run` CLI exposure, provider/model routing, Luna/Sol profile resolution,
  bounded repair, adaptive checks, multi-task scheduling or context sessions.
- Implementation tasks do not modify the suspended MVP-01 sub-spec, its task IDs,
  `docs/specs/STATE.json`, either `AGENTS.md`, or accepted-feature records.
  Developer-directed checkpoint changes remain manual governance.
- Requirements approval and offline task authorization are recorded above.
  Final verification was reported by the operator and the separate developer acceptance is recorded above; these are historical results, not evidence for a later HEAD.
- The generic task and checkpoint validators established during stabilization
  support the selected Stage 2 workstream. Any remaining implementation defect
  discovered during review must return to its owning authorized CODE task.
- The feature index links this selected specification for navigation only;
  traceability does not approve requirements, grant context access or accept features.
- Preserve the current `DEVELOP` test deferral and final clean-HEAD canonical
  check rules. Any change to protected `AGENTS.md` policies needs a distinct
  explicit developer request.
