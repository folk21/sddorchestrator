---
type: Specification
title: MVP-02 — Batch SDD Task Implementation
description: Candidate bounded multi-task implementation, model routing, apatch recovery, and durable progress.
---
# MVP-02 — Batch SDD Task Implementation

- **Stage:** `MVP-02`; **workstream:** `batch-task-implementation`.
- **Status:** APPROVED for staged implementation; not selected in `docs/specs/STATE.json`.
- **Requirements approval:** APPROVED by developer on 2026-11-26.
- **Implementation authorization:** GRANTED for `MVP02-BT-T01`, `MVP02-BT-T02`, and `MVP02-BT-T03` offline profile/transport preparation, and `MVP02-BT-T04` candidate normalization/handoff, plus `MVP02-BT-T05` offline apatch planning/diagnostics and `MVP02-BT-T06` private journal preparation, and `MVP02-BT-T07` offline coordination and bounded repair, and `MVP02-BT-T08` guarded CLI composition, and `MVP02-BT-T09` documentation synchronization, and `MVP02-BT-T10` offline acceptance-test implementation and verification; acceptance pending. No live Codex execution authorized.
- **Acceptance:** PENDING.
- **Feature branch:** `feature/batch-sdd-task-implementation` (trusted ZIP target metadata, not permission to create it).
- **Umbrella:** [Product architecture](../../umbrella_spec_sddorchestrator.md).
- **Predecessors:** The [MVP-01 task loop](../../active/task-execution-loop/subspec.md), [Executor Foundation](../../archive/workstreams/executor-foundation/subspec.md), and, for any live agent path, [Live Codex Pilot](../../active/codex-live-pilot/subspec.md). Their authorization and acceptance gates remain independent.

Batch execution planning remains on hold while the separately approved [Live Codex Pilot](../../active/codex-live-pilot/subspec.md) is selected. Existing approval history is retained; no task is selected here and no batch live execution is authorized.

## Desired outcome

An operator runs `sddo action=impl-tasks iterations=4 retryOnFail=2 executor=codex workModel=luna retryModel=sol` from a target repository. The controller processes at most four distinct, individually preauthorized tasks in dependency order, uses bounded model/context budgets, validates every candidate, coordinates only permitted local external `apatch` operations, and persists evidence for interruption and review. No model may approve work, expand permissions, perform Git operations on the target, or force a retry after uncertain effects.

The guarded CLI syntax is implemented for offline preview, status and refusal; live batch execution remains an **approved design target** subject to independent gates. Only T01, T02, refusal-only T03, offline T04/T05, private T06 journal preparation, offline T07 coordination and guarded T08 CLI composition, plus T09 documentation synchronization and offline T10 acceptance-test implementation and verification, are currently authorized. Model names such as `luna` and `sol` are trusted logical profile aliases, not assumed Codex model IDs. The operator's target repository is distinct from the sddorchestrator package executing the flow.

## Requirements

- **BT-R01 — Session and authorization:** `action=impl-tasks` has explicit executor, primary/retry profile, `iterations`, `retryOnFail`, context-round, timeout and resource limits. `iterations` caps distinct tasks; `retryOnFail` caps additional corrective attempts per task beyond the initial attempt. No automatic batch task may start without a separately authorized workstream, task scope, dependency policy and operator-approved unattended-operation envelope. The controller refuses unrecognized or conflicting inputs.
- **BT-R02 — Task order and progress:** Resolve the target repository's selected active sub-spec, each task section and one linked implementation plan, then pick only the earliest eligible not-started or incomplete task in verified dependency order. Reconcile any previously interrupted task before selecting another. An accepted/completed state cannot be inferred from file presence, model claims, ZIP production or commit alone. Respect existing `DEVELOP`/`ACCEPT` classifications.
- **BT-R03 — SDD handoff metadata:** A selected workstream declares one feature branch in normative sub-spec body metadata, and each task section declares a complete subject-and-body commit message. Metadata is independently parsed, validated and bound to the authorized task; arbitrary agent output cannot supply or override it. The metadata extension requires approved updates to relevant task parsers, validators and policies; existing active specs remain valid until deliberately migrated.
- **BT-R04 — Bounded contextual archive:** Build an immutable, source-pinned context artifact containing applicable root/ancestor `AGENTS.md`, workstream-wide constraints, exactly the chosen task section, its own plan, full explicitly owned `mo_*` modules and focused tests, plus only `api.py` and `contract.md` of direct dependencies listed in the verified `MODULES.md` map. Read scope, edit scope and execution privileges are independent. If the map is absent, a bounded policy-authorized fallback may include public API/contract pairs for other discovered `mo_*` modules; oversized, ambiguous or unsafe context fails explicitly without partial silent truncation. Do not routinely include unrelated task sections or plans.
- **BT-R05 — Additional context:** A model may return a machine-readable `NEEDS_CONTEXT` request for named file paths or symbols with a reason. A trusted resolver may add only safe, separately read-authorized files under a round/byte budget; new reads never widen edit scope. Report missing or disallowed references rather than letting the model browse the source tree or escalating privileges. A stale Git revision invalidates the bundle.
- **BT-R06 — Executor and profile evidence:** Resolve `executor=codex` and `workModel`/`retryModel` from trusted local configuration with installation, model entitlement, invocation format and mode evidence. A CLI flag, read-only sandbox or model instruction is not evidence of tool-free isolation. Live execution requires independently verified no-tools containment or an independently authorized disposable agent environment with filesystem, process, network and credential limits. The [native proposal-agent candidate](../../active/codex-live-pilot/subspec.md#candidate-operating-mode) is an additional proposed path, not covered by existing batch implementation grants; it requires acceptance of the applicable pilot evidence and separately approved batch integration and execution policy. When unavailable, return `BLOCKED` before spawning a coding model; never substitute another executor silently.
- **BT-R07 — Untrusted candidate normalization:** Parse a bounded structured edit, exact diff or archive into a source-pinned `ChangeSet`. Reject stale bases, invalid/ambiguous hunks, unsafe ZIP members, symlinks, unapproved paths, binary/special files, protected metadata and model-authored `apatch` parameters. Re-emit only a verified incremental handoff ZIP with reserved `.apatch/params.json` from trusted workstream/task metadata; the candidate itself never mutates the target checkout.
- **BT-R08 — External operation authority:** `apatch` remains the sole authority for patch application, branch selection, formatting, checks, commit and any separately approved publication. The first task uses verified `APL` before `BRN` from a clean synchronized base; later tasks and corrections use unique ZIPs on the same unfinished branch without repeating `BRN`. Reconcile fresh `STS` and Git evidence before any side effect. Neither the controller nor executor performs raw Git mutations. Remote push/PR/merge/sync are outside an unattended batch by default.
- **BT-R09 — Check and retry policy:** The developer has approved per-task local `FMT`, `CHK` and `CMT` for the batch workstream subject to explicit task and operation authorization and the new root/spec `AGENTS.md` rules. This does not alter the existing MVP-01 `DEVELOP` test-deferral rule or activate any unselected workstream; until a target workstream is activated, the controller refuses incompatible automatic check/advance modes. Retry only deterministically classified, fixable model, validation or check failures with a new attempt and, when needed, a new ZIP. Always reconcile a failed or interrupted `apatch` step first. `UNKNOWN` external effects, missing privileges and exhausted budgets stop the session; retries may not replay a confirmed `APL` or weaken a test.
- **BT-R10 — Durable state and operator report:** Store a resumable session cursor, task/attempt IDs, pinned source/context identities, profile evidence, operation intents, confirmed external outcomes and nullable usage in a private bounded `.sddo/` runtime directory (or an explicitly migrated equivalent). The existing SQLite evidence mechanism is the primary operational journal; artifacts contain only bounded, sanitized check results and diagnostics with protected permissions. Print a concise terminal status and report path on failure or exhaustion. Notifications beyond terminal/file output are not required.
- **BT-R11 — Checkpoint separation:** A successful task's operational cursor advances only after the required installed-tool outcomes have been confirmed. Automated `docs/specs/STATE.json` selection/progress changes are separately gated, deterministic controller-owned transitions through the authorized `apatch` lifecycle, never a direct post-commit dirty-worktree write and never model-authored task acceptance. If that policy or transition is not approved or cannot be committed safely, preserve operational progress in `.sddo/` and block any next task requiring the normative checkpoint. `featureAcceptances` remains developer-controlled.
- **BT-R12 — Final evidence:** Exercise the deterministic multi-task cycle, context fallback, profile refusal, invalid candidates, failure classification, retry budgets, `STS` reconciliation, restart and checkpoint gates in disposable fixtures. Any approved live canary requires its own disposable fixture, mode-specific verified protections and explicit budget/authorization; native proposal-agent integration remains a separate decision. Final acceptance requires full canonical checks on the intended clean feature HEAD and a separate developer decision.

## Acceptance oracles

- **BT-A01:** An authorized four-task fixture processes at most four different eligible tasks in dependency order; interrupted/ineligible tasks block advancement, and a second run resumes without duplicate effects.
- **BT-A02:** A pinned context archive contains precisely the selected task, its plan, owning modules and public direct dependencies; the absent-map fallback is bounded and safe, and context requests cannot widen write rights.
- **BT-A03:** Unknown Codex mode, executable drift, unsupported `luna`/`sol` mapping or missing mode-specific required protection or approval blocks a coding-model process; a trusted fake executor obeys the same request/result contract.
- **BT-A04:** A valid structured result/diff/archive yields verified complete ChangeSet bytes and exactly one safe `apatch` ZIP with workstream branch and full task commit message; malformed or hostile output yields no handoff.
- **BT-A05:** A new-branch flow uses `APL,BRN` in order and subsequent tasks use new ZIPs with safe follow-ups; a failed check can be classified without replay, while uncertain external effects block further calls.
- **BT-A06:** With `retryOnFail=2`, at most two corrective model attempts occur for one task; `NEEDS_CONTEXT` uses a separate budget; failure reports remain durable after process restart.
- **BT-A07:** The runtime journal/console report accurately separate `COMMITTED`, `CHECK_FAILED`, `BLOCKED`, `UNKNOWN`, `NOT_RUN`, and developer acceptance; no silent publication or secret leakage occurs.
- **BT-A08:** A confirmed task result can advance the operational cursor, while unauthorized, dirty or inconsistent `STATE.json` transitions are refused; neither commit nor CHK promotes feature acceptance.
- **BT-A09:** A final fixture and any explicitly approved live evidence pass the full validation gates on exact source identity, or the scope remains unaccepted with precise blocked/not-run evidence.

## Candidate task sequence and individual authorization

Task authorizations are listed individually below. Their order is a proposed implementation plan, **not** an approval to change code, SDD checkpoints, executor isolation rules or `apatch` behavior. Each task's `Commit message` is the proposed trusted source for that task's future ZIP; it is not a request to commit this draft now.

| Task | Type | Area | Run type | Advisory plan | Dependencies | Status |
| --- | --- | --- | --- | --- | --- | --- |
| [MVP02-BT-T01](#mvp02-bt-t01) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_01_sdd_metadata_authorization.md) | None | APPROVED |
| [MVP02-BT-T02](#mvp02-bt-t02) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_02_bounded_context_archive.md) | MVP02-BT-T01 | APPROVED |
| [MVP02-BT-T03](#mvp02-bt-t03) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_03_codex_profiles_transport.md) | MVP02-BT-T01 | APPROVED |
| [MVP02-BT-T04](#mvp02-bt-t04) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_04_candidate_normalization_handoff.md) | MVP02-BT-T01, MVP02-BT-T02 | APPROVED |
| [MVP02-BT-T05](#mvp02-bt-t05) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_05_apatch_diagnostics_recovery.md) | MVP02-BT-T01, MVP02-BT-T04 | APPROVED |
| [MVP02-BT-T06](#mvp02-bt-t06) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_06_session_journal.md) | MVP02-BT-T01 | APPROVED |
| [MVP02-BT-T07](#mvp02-bt-t07) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_07_batch_coordinator_retry.md) | MVP02-BT-T02, MVP02-BT-T03, MVP02-BT-T04, MVP02-BT-T05, MVP02-BT-T06 | APPROVED |
| [MVP02-BT-T08](#mvp02-bt-t08) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_08_cli_composition.md) | MVP02-BT-T07 | APPROVED |
| [MVP02-BT-T09](#mvp02-bt-t09) | `UPD_DOCS` | `DOCS` | `DEVELOP` | [Plan](task_impl_plan_09_documentation_sync.md) | MVP02-BT-T01, MVP02-BT-T02, MVP02-BT-T03, MVP02-BT-T04, MVP02-BT-T05, MVP02-BT-T06, MVP02-BT-T07, MVP02-BT-T08 | APPROVED |
| [MVP02-BT-T10](#mvp02-bt-t10) | `GEN_TESTS` | `E2E_TESTS` | `ACCEPT` | [Plan](task_impl_plan_10_acceptance_tests.md) | MVP02-BT-T01, MVP02-BT-T02, MVP02-BT-T03, MVP02-BT-T04, MVP02-BT-T05, MVP02-BT-T06, MVP02-BT-T07, MVP02-BT-T08, MVP02-BT-T09 | APPROVED |

### MVP02-BT-T01

**Task:** SDD metadata, authorization and task eligibility · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED for implementation; acceptance pending.

**Dependencies:** None. **Requirements:** `BT-R01`, `BT-R02`, `BT-R03`, `BT-R11`. **Oracle:** `BT-A01`, `BT-A08`. **Feature IDs:** `SDD.TASK_DISCOVERY`, `SDD.SCOPE_PROGRESS`. **Plan:** [task_impl_plan_01_sdd_metadata_authorization.md](task_impl_plan_01_sdd_metadata_authorization.md).

**Commit message:**

```text
Add authorized batch task metadata and selection

Parse trusted workstream branches and task commit messages, then resolve
eligible tasks without treating operational progress as acceptance.
```

**Execution prerequisite:** Approved governance transition.

#### Required outcome

Provide deterministic task metadata and eligibility decisions bound to one verified target revision; preserve existing single-task selection and refuse any unapproved batch policy or checkpoint transition.

### MVP02-BT-T02

**Task:** Bounded module-map context archive · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED for implementation; acceptance pending.

**Dependencies:** `MVP02-BT-T01`. **Requirements:** `BT-R04`, `BT-R05`. **Oracle:** `BT-A02`. **Feature IDs:** `CONTEXT.RULE_BASED`, `CONTEXT.ON_DEMAND`. **Plan:** [task_impl_plan_02_bounded_context_archive.md](task_impl_plan_02_bounded_context_archive.md).

**Commit message:**

```text
Build bounded task context archives from module ownership

Package only approved task content, owning modules and direct public
dependencies, with source integrity and limited context extensions.
```

#### Required outcome

Produce verified portable context input from owning modules and direct public dependencies, including a budgeted, explicit fallback when `MODULES.md` is absent.

### MVP02-BT-T03

**Task:** Verified Codex transport and model profiles · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED for offline profile/transport preparation; live execution blocked; acceptance pending.

**Dependencies:** `MVP02-BT-T01`. **Requirements:** `BT-R01`, `BT-R06`. **Oracle:** `BT-A03`. **Feature IDs:** `EXECUTION.PLUGINS`, `EXECUTION.MODEL_ROUTING`. **Plan:** [task_impl_plan_03_codex_profiles_transport.md](task_impl_plan_03_codex_profiles_transport.md).

**Commit message:**

```text
Resolve trusted Codex model profiles and execution gates

Bind work and retry aliases to verified installed capabilities and refuse
coding execution when isolation or entitlement remains unknown.
```

**Live execution prerequisite:** Independent executor isolation gate; offline preparation does not establish or waive this gate.

#### Required outcome

Expose trusted model-profile resolution and a bounded, typed transport request with an injectable fake-process boundary. The built-in transport remains refusal-only: successful capability probes and profile mapping do not establish independent host isolation, model entitlement, or permission to spawn Codex. A separate approved mode-specific protection gate and integration task are required for any live process; the native proposal-agent candidate does not change current offline authorization.

### MVP02-BT-T04

**Task:** Candidate parsing and trusted ZIP handoff · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED for offline implementation; acceptance pending.

**Dependencies:** `MVP02-BT-T01`, `MVP02-BT-T02`. **Requirements:** `BT-R03`, `BT-R07`. **Oracle:** `BT-A04`. **Feature IDs:** `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`. **Plan:** [task_impl_plan_04_candidate_normalization_handoff.md](task_impl_plan_04_candidate_normalization_handoff.md).

**Commit message:**

```text
Normalize model candidates into trusted apatch handoffs

Validate structured edits, exact diffs and archives against pinned source
and scope before deriving ZIP metadata from approved SDD records.
```

#### Required outcome

Accept bounded candidate formats without trusting embedded metadata and emit only independently verified incremental ZIPs.

### MVP02-BT-T05

**Task:** Safe apatch sequencing, diagnostics and recovery · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED for offline preparation; acceptance pending.

**Dependencies:** `MVP02-BT-T01`, `MVP02-BT-T04`. **Requirements:** `BT-R08`, `BT-R09`, `BT-R10`. **Oracle:** `BT-A05`, `BT-A07`. **Feature IDs:** `APATCH.LOCAL_WORKFLOW`, `APATCH.RECOVERY`. **Plan:** [task_impl_plan_05_apatch_diagnostics_recovery.md](task_impl_plan_05_apatch_diagnostics_recovery.md).

**Commit message:**

```text
Guard apatch batch steps and retain bounded failure evidence

Plan branch-aware operations from fresh status, classify confirmed check
failures and block replay when external side effects remain uncertain.
```

#### Required outcome

Provide inspected-version-compatible local operation planning, bounded evidence collection and fail-closed recovery; never run remote publication automatically.

### MVP02-BT-T06

**Task:** Durable batch session journal · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED for offline implementation; acceptance pending.

**Dependencies:** `MVP02-BT-T01`. **Requirements:** `BT-R01`, `BT-R02`, `BT-R10`, `BT-R11`. **Oracle:** `BT-A01`, `BT-A07`, `BT-A08`. **Feature IDs:** `OBS.DURABLE_RUNS`, `OBS.STRUCTURED_LOGS`. **Plan:** [task_impl_plan_06_session_journal.md](task_impl_plan_06_session_journal.md).

**Commit message:**

```text
Persist bounded batch sessions and task attempts

Keep recoverable task cursors, operation intents, outcomes and private
diagnostic references separate from normative SDD acceptance state.
```

#### Required outcome

Persist bounded task sessions, retries, statuses, evidence identities and summaries without duplicating Git or `apatch` authority.

### MVP02-BT-T07

**Task:** Batch orchestration and bounded repair · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED for offline implementation; acceptance pending.

**Dependencies:** `MVP02-BT-T02`, `MVP02-BT-T03`, `MVP02-BT-T04`, `MVP02-BT-T05`, `MVP02-BT-T06`. **Requirements:** `BT-R01`, `BT-R02`, `BT-R05`, `BT-R09`, `BT-R11`. **Oracle:** `BT-A01`, `BT-A06`, `BT-A08`. **Feature IDs:** `EXECUTION.TASK_LOOP`, `EXECUTION.BOUNDED_REPAIR`. **Plan:** [task_impl_plan_07_batch_coordinator_retry.md](task_impl_plan_07_batch_coordinator_retry.md).

**Commit message:**

```text
Coordinate authorized tasks with bounded repair attempts

Execute eligible tasks sequentially, respect retry and context budgets,
and stop on uncertain external results or unauthorized advancement.
```

#### Required outcome

Coordinate up to `iterations` distinct tasks, use the retry profile only for authorized fixable failures, and preserve deterministic resume semantics.

### MVP02-BT-T08

**Task:** Batch CLI and dependency composition · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED for guarded offline implementation; acceptance pending.

**Dependencies:** `MVP02-BT-T07`. **Requirements:** `BT-R01`, `BT-R06`, `BT-R10`. **Oracle:** `BT-A01`, `BT-A03`, `BT-A07`. **Feature IDs:** `CLI.TASK_CONTROL`. **Plan:** [task_impl_plan_08_cli_composition.md](task_impl_plan_08_cli_composition.md).

**Commit message:**

```text
Expose guarded impl-tasks CLI session control

Parse explicit batch limits and profile aliases, compose trusted adapters
and report durable results without enabling unauthorized model access.
```

#### Required outcome

Provide the proposed CLI syntax and truthful terminal/session reports while retaining existing `doctor` and `context export` behavior.

### MVP02-BT-T09

**Task:** Batch workflow documentation synchronization · **type:** `UPD_DOCS` · **area:** `DOCS` · **rtype:** `DEVELOP` · **Status:** APPROVED for documentation synchronization; acceptance pending.

**Dependencies:** `MVP02-BT-T01`, `MVP02-BT-T02`, `MVP02-BT-T03`, `MVP02-BT-T04`, `MVP02-BT-T05`, `MVP02-BT-T06`, `MVP02-BT-T07`, `MVP02-BT-T08`. **Requirements:** `BT-R03`, `BT-R06`, `BT-R08`, `BT-R10`, `BT-R11`. **Oracle:** `BT-A07`, `BT-A08`. **Feature IDs:** `DOCS.SCOPE_SYNC`. **Plan:** [task_impl_plan_09_documentation_sync.md](task_impl_plan_09_documentation_sync.md).

**Commit message:**

```text
Document verified batch execution and recovery boundaries

Update operator guides with observed CLI syntax, context limits, runtime
evidence and apatch behavior without claiming unverified execution.
```

#### Required outcome

Synchronize operator-facing guides and navigation with observed supported and blocked batch behavior; leave module contracts with their owning CODE tasks.

### MVP02-BT-T10

**Task:** Batch integration and acceptance tests · **type:** `GEN_TESTS` · **area:** `E2E_TESTS` · **rtype:** `ACCEPT` · **Status:** APPROVED for offline acceptance-test implementation and verification; acceptance pending.

**Dependencies:** `MVP02-BT-T01`, `MVP02-BT-T02`, `MVP02-BT-T03`, `MVP02-BT-T04`, `MVP02-BT-T05`, `MVP02-BT-T06`, `MVP02-BT-T07`, `MVP02-BT-T08`, `MVP02-BT-T09`. **Requirements:** `BT-R01`, `BT-R02`, `BT-R03`, `BT-R04`, `BT-R05`, `BT-R06`, `BT-R07`, `BT-R08`, `BT-R09`, `BT-R10`, `BT-R11`, `BT-R12`. **Oracle:** `BT-A01`–`BT-A09`. **Feature IDs:** `TESTING.E2E`, `CHECKS.NON_LLM`. **Plan:** [task_impl_plan_10_acceptance_tests.md](task_impl_plan_10_acceptance_tests.md).

**Commit message:**

```text
Verify bounded batch sessions and safe recovery end to end

Reconcile fixture coverage, complete the canonical checks on the final
feature HEAD and report remaining live isolation or approval blockers.
```

#### Required outcome

Produce a fixture-backed acceptance matrix, isolated installed-tool evidence where authorized, and final clean-HEAD checks without promoting any unapproved task or feature.

## Activation and scope exclusions

1. The developer approved this workstream's requirements and authorized `MVP02-BT-T01` on 2026-11-26, then separately directed implementation of `MVP02-BT-T02`, offline `MVP02-BT-T03`, and `MVP02-BT-T04`, followed by offline T05 recovery planning, T06 private journal preparation and T07 coordination, followed by guarded T08 CLI composition and T09 documentation synchronization, then T10 offline acceptance-test implementation and verification. Live canaries, predecessor acceptance decisions and any unattended execution envelope still require separate authorization. At that time the `MVP01-T01` selection and acceptance records were unchanged.
2. The developer explicitly approved batch-specific per-task verification and corresponding root/spec `AGENTS.md` updates. The existing MVP-01 `DEVELOP` rule remains unchanged; per-task `CHK` for a batch requires an activated workstream and trusted operation authorization. The separate `STATE.json` selection/transition and later acceptance tests are not authorized by the T01 approval.
3. Before real Codex execution, independently verify the installed CLI, model IDs, prompt/context delivery, authentication and the approved mode-specific protection policy. The Live Pilot refusal-only code and `--sandbox read-only` alone are insufficient. Native proposal-agent integration requires a separate approved amendment/authorization; until then the existing isolation gate remains operative. Missing required evidence remains `BLOCKED`; fake executors may test non-executing paths.
4. No background scheduling, cross-project batching, implicit model escalation, direct model API, web UI, automatic remote publication, raw Git fallback, self-approval or test weakening is in scope. Source edits cannot modify the controller's authorization rules, the target's hidden runtime or approval records.
5. This planned sub-spec is not a `STATE.json` selection and is not tracked as implemented by `feature-cross-ref.yaml`; its activation requires a separately authorized stage-aware validator, state-schema and traceability update.
