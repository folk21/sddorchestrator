---
type: Specification
title: MVP-02 — Executor Foundation (Draft)
description: Candidate executor plugin, capability evidence, and fail-closed selection requirements.
---
# MVP-02 — Executor Foundation (Draft)

- **Stage:** `MVP-02` (proposed Stage 2 workstream).
- **Workstream:** `mvp-02-executor-foundation` (proposed; not selected).
- **Status:** DRAFT; requirements approval is pending.
- **Requirements approval:** NOT GRANTED for this workstream.
- **Implementation authorization:** NOT GRANTED for any task below.
- **Acceptance:** PENDING; no new capability or task is accepted.
- **Roadmap:** [Umbrella specification](../../umbrella_spec_sddorchestrator.md#20-delivery-stages).
- **Related candidate policy:** [MVP-01 v2 draft](../../active/task-execution-loop/subspec.md#proposed-v2-amendment-cost-aware-execution-draft-not-operative), especially `MVP01-V2-R01`, `MVP01-V2-R02` and `MVP01-V2-A01`.

## Purpose and boundaries

Define a trusted, provider-neutral plugin interface, observable executor capabilities,
and fail-closed local selection for an initial Codex CLI plugin. This proposed
workstream narrows the executor foundation portion of Stage 2; it does **not**
approve or replace the existing MVP-01 requirements, task sequence, or acceptance
oracles. Its requirements and task decomposition are review candidates until a
developer decision explicitly activates them.

The active `mvp-01-task-loop` workstream, its `MVP01-T01` processing checkpoint,
its `DEVELOP` test-deferral rule, and the current safe no-execution Codex boundary
remain operative. This draft does not assert that the existing MVP-01 vertical
slice has passed its acceptance oracles. The developer must separately resolve
MVP-01 acceptance evidence and decide how to activate this proposal.

## Candidate requirements (not operative)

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

## Candidate acceptance oracles (not yet approved)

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

## Proposed task sequence (not selected or authorized)

| Candidate task | Type | Area | Run type | Dependencies | Required outcome | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `MVP02-EF-T01` | `GEN_CODE` | `CODE` | `DEVELOP` | None | Public plugin protocol, typed capability evidence and compatibility contract | DRAFT |
| `MVP02-EF-T02` | `GEN_CODE` | `CODE` | `DEVELOP` | T01 | Safe Codex CLI installation/capability discovery and evidence classification | DRAFT |
| `MVP02-EF-T03` | `GEN_CODE` | `CODE` | `DEVELOP` | T01, T02 | Trusted registry and pre-execution fail-closed selection | DRAFT |
| `MVP02-EF-T04` | `UPD_DOCS` | `DOCS` | `DEVELOP` | T01–T03 | Sync operator-facing guides with observed capability limits | DRAFT |
| `MVP02-EF-T05` | `GEN_TESTS` | `E2E_TESTS` | `ACCEPT` | T04 and prior tasks | Reconcile regression coverage and final acceptance verification | DRAFT |

This is a planning table, **not** an executable SDD task index. Before any task
is selected, activation must add one matching advisory
`task_impl_plan_<nn>_<slug>.md` per normative task, formal task sections,
dependencies and approved acceptance mappings. No placeholder plan links or
implementation authorization are implied by this draft.

## Out of scope and activation gates

- No live Codex invocation, agent workspace, automatic tool enablement,
  `task run` CLI exposure, provider/model routing, Luna/Sol profile resolution,
  bounded repair, adaptive checks, multi-task scheduling or context sessions.
- No modification of the active MVP-01 sub-spec, its existing task IDs,
  `docs/specs/STATE.json`, either `AGENTS.md`, or accepted-feature records.
- The developer must separately approve these requirements, explicitly
  authorize the selected implementation tasks, and eventually accept results.
- Before activation, reconcile the existing MVP-01 v2 draft with this narrower
  Stage 2 workstream without silently changing its current authority. Update
  the task/plan validators, stage-aware selection, state schema and architecture
  tests as necessary for a new active workstream. These updates require their
  own authorized scope; the current validators target MVP-01.
- Existing `feature-cross-ref.yaml` continues to point to the current v2
  proposal while this file remains under `planned/`: the current schema only
  permits `active/` or `archive/workstreams/` spec paths. Do not misrepresent
  this draft as active by adding an invalid traceability entry.
- Preserve the current `DEVELOP` test deferral and final clean-HEAD canonical
  check rules. Any change to protected `AGENTS.md` policies needs a distinct
  explicit developer request.
