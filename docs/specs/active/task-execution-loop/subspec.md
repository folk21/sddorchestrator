---
type: Specification
title: MVP-01 — Single Task Execution Loop
description: Approved MVP-01 requirements and authoritative task acceptance oracles.
---
# MVP-01 — Single Task Execution Loop

- **Stage:** `MVP-01`.
- **Workstream:** `mvp-01-task-loop`.
- **Status:** APPROVED on 2026-11-19 for bounded implementation; ON_HOLD since 2026-11-30.
- **Requirements approval:** APPROVED.
- **Implementation authorization:** GRANTED historically for `MVP01-T01` only; suspended since stabilization. No task in this workstream is currently selected.
- **Acceptance:** PENDING; no feature or task accepted.
- **Umbrella:** [Product specification](../../umbrella_spec_sddorchestrator.md).
- **Task index:** [Task boundaries](#task-boundaries).

The [stabilization workstream](../../archive/workstreams/architecture-stabilization/subspec.md) superseded the execution order. This workstream remains on hold; historical stage-specific test rules below are not operative while it is suspended.

## Outcome and constraints

Deliver the first verifiable local vertical slice: choose **one** developer-authorized SDD task and its individual implementation plan from a Git repository; build scoped context; invoke a confirmed CLI model route; validate resulting changes against the same base; prepare an `apatch` ZIP; defer canonical checks until the final acceptance task; and persist truthful evidence, status, and bounded correction attempts. The initial scaffold's `doctor` command is not this result.

The initial CLI route is Codex CLI using the user's existing ChatGPT login; **no direct OpenAI API, homemade OAuth gateway, or mandatory LiteLLM**. A strict no-tools Controlled Mode is only eligible if a local feasibility check actually proves it. Agent Mode and multi-project execution are future stages, not fallback privileges for this sub-spec.

## Normative requirements

- **MVP01-R01 — Source and authorization:** Parse the selected canonical workstream, task section, matching plan, dependencies, read/change scope, and state. Reject absent or unapproved selections; never send unrelated task plans to the worker.
- **MVP01-R02 — Context:** Build a minimal, bounded prompt from the selected task section and plan, `AGENTS.md`, the full owning module only, other modules' `api.py`/`contract.md`, and focused tests; support a policy-checked, bounded `NEEDS_CONTEXT` path. Produce a provider-independent, compact concatenated UTF-8 snapshot for manual ChatGPT review **before** integrating any model transport, with source paths, inclusion reasons, content hashes and an exact Git revision. Model context and write permission remain separate.
- **MVP01-R03 — Model boundary:** Establish exactly what the installed Codex CLI can do with structured output, filesystem/tool isolation, usage reports, and subscription access. Mark strict controlled mode unsupported if it cannot be enforced; do not substitute a privileged agent unnoticed.
- **MVP01-R04 — Change integrity:** Normalize additions/changes/deletions with verified base identity. Reject stale hunks, unsafe files, traversal, symlinks, wrong scope, protected metadata, and ambiguous edits without silent fuzzy application.
- **MVP01-R05 — `apatch` handoff:** Generate the installed tool's actual accepted incremental ZIP layout including full changed-file bytes and reserved `params.json`; use verified metadata and deletion semantics, never invent patch history, branch, or Git SHA.
- **MVP01-R06 — Verification and recovery:** Invoke only approved local `apatch`/check operations. Distinguish `APL`, `BRN`, `FMT`, `CHK`, `STS`, and corrections; inspect actual state after errors and never blindly replay an already-applied ZIP or auto-publish remotely.
- **MVP01-R07 — Durable evidence:** Persist task/run/attempt state in SQLite; record bounded structured events, process outcomes, hashes, check results and available model usage as measured/estimated/unknown. Keep a basic change journal for later documentation review.
- **MVP01-R08 — Operator interface:** Provide CLI entrypoints for choosing/starting an eligible task and inspecting errors/results, with interruption-safe resume or explicit `BLOCKED`/`UNKNOWN` outcomes. Task/sub-spec acceptance and SDD checkpoint updates remain separately authorized.

## Acceptance oracles

- **MVP01-A01 — Demonstrated success:** On an intentionally small isolated Git fixture with a real approved task, an allowed executor produces a reviewed change set and a structurally valid `apatch` handoff, and the CLI reports actual results and version identities.
- **MVP01-A02 — Context isolation:** Exactly one task section and its individual plan are selected; denied paths, excess context and an unauthorized task fail closed. Absent strict tool isolation is reported as a blocker.
- **MVP01-A03 — Rejected edits:** An altered base, invalid ZIP member, symlink/deletion attempt, unrelated path, or invalid diff cannot mark the run successful or alter protected files.
- **MVP01-A04 — Failed checks and replay:** A failing final canonical check or interrupted `apatch` step remains inspectable, and retry does not reapply confirmed side-effecting stages.
- **MVP01-A05 — Durable reporting:** The task, attempt, baseline, run status, available usage, error type, patch identity and evidence can be inspected after a process restart.
- **MVP01-A06 — Permission and acceptance gates:** No implicit remote push/PR/merge, no implicit Agent Mode escalation, no fabricated acceptance, and no SDD checkpoint advancement from an unverified model response.

These are approved acceptance criteria, **not completed outcomes**. Each task plan lists narrower test evidence. Verification and final developer acceptance must be established separately.

## Proposed v2 amendment: cost-aware execution (DRAFT; not operative)

**Decision boundary:** The existing MVP-01 requirements approved on 2026-11-19,
the eleven task definitions below, and the authorized T01 feasibility research
remain the only effective baseline. This section defines a **candidate replacement
policy** for subsequent approval, not a new selected task, acceptance decision,
permission to execute models or permission to run `DEVELOP` tests. The root and
`docs/specs/AGENTS.md` guides currently prohibit those tests and changes to
their policies without an explicit developer request; the proposed adaptive
policy MUST NOT be acted on before that separate governance change.

### Proposed requirements (not yet binding)

- **MVP01-V2-R01 — Plugin executor boundary:** The worker transport is a trusted
  explicitly registered `ExecutorPlugin`, initially only `codex_cli`. It exposes
  a capability probe, typed request/result, normalized error/usage fields and
  verified installation identity. Only the orchestration core chooses task,
  model profile, execution mode, scopes and budgets.
- **MVP01-V2-R02 — Tool mode safety:** Keep `CONTROLLED_PROPOSAL` blocked until a
  tool-free invocation is empirically proven. An `ISOLATED_AGENT` mode may be
  proposed separately, with disposable least-privilege workspace, observed
  changes and independent ChangeSet validation; it MUST NOT be enabled by a
  prompt asking the agent not to inspect files or by `--sandbox read-only` alone.
- **MVP01-V2-R03 — Complexity routing:** A strong architectural planning model
  assigns `LOW`, `NORMAL` or `HIGH` with rationale in the normative task. Route
  LOW/NORMAL to a verified `luna` profile and HIGH to a verified `sol` profile;
  concrete Codex model IDs depend on installed capability/entitlement probes.
  No unapproved automatic upgrade or cost assumption from subscription usage.
- **MVP01-V2-R04 — Context policy:** Support `FULL_OWNER` and bounded `FOCUSED`
  source scopes, dependency `api.py`/`contract.md` only, and an explicit
  `MULTI_OWNER` scope for genuinely cross-module edits. Never infer write rights
  from read access. Retain one selected task section and its plan per worker call.
- **MVP01-V2-R05 — Reusable context:** Partition content into a deterministic
  stable prefix and task suffix; track module/dependency file digests, selection
  policy version, source Git identity, manifest SHA and task-specific permissions.
  An independent Codex process must receive a complete current task context;
  delta-only transmission requires verified provider continuation and drift
  detection. No claimed cache hit without reported telemetry.
- **MVP01-V2-R06 — Risk-aware verification:** Introduce task-level minimum
  `FAST`, `SCOPED`, `FULL` checks independent of complexity. Risk rules may
  raise but never lower that minimum. When separately authorized, run early
  candidate checks in approved isolation and preserve final apatch full/clean-HEAD
  verification and developer publication gates. Existing DEVELOP test deferral
  remains in effect until governance and check contracts are explicitly revised.
- **MVP01-V2-R07 — Bounded repair:** Recheck current file hashes, change scope
  and Git revision for every attempt; send classified, bounded diagnostics;
  limit attempts/context extensions and require explicit policy for model
  escalation. Fail closed on unknown external effects or unauthorized changes.
- **MVP01-V2-R08 — Durable economics:** Persist actual plugin/profile/model,
  task complexity, verification choice, attempts, source/context identities,
  measured/estimated/unknown input/output/cache usage and check outcomes. Do not
  translate subscription limits into unsupported API cost claims.
- **MVP01-V2-R09 — Preserve handoff authority:** All accepted candidate changes
  must still pass the shared `ChangeSet` scope/hash validator and external
  `apatch` lifecycle. Neither a model result, sandbox execution, ZIP, quick
  test nor local commit may advance `STATE.json` or imply acceptance/merge.

### Proposed workload classification and minimum checks

The table below is a **review proposal**, not an active task-schema extension.
The architectural model must justify classifications during a future approved
plan revision. Complexity and verification are distinct and MUST NOT be copied
into the task-plan YAML header; `type`, `area`, `runType` remain unchanged.

| Existing task | Proposed complexity | Proposed minimum verification | Reason |
| --- | --- | --- | --- |
| T01 CLI feasibility | HIGH | FAST | Tool semantics and isolation must be proven separately |
| T02 SDD discovery | NORMAL | SCOPED | Parsing and authorization invariants |
| T03 Context builder | NORMAL | SCOPED | Read-scoping and disclosure boundaries |
| T04 Model executor | HIGH | SCOPED | External process and capability isolation |
| T05 Change validation | HIGH | SCOPED | Untrusted input and Git integrity |
| T06 ZIP handoff | HIGH | SCOPED | Archive safety and registry integrity |
| T07 apatch recovery | HIGH | SCOPED | Side-effect recovery and branch safety |
| T08 Durable evidence | NORMAL | SCOPED | Transactions and replay evidence |
| T09 Task loop and CLI | HIGH | SCOPED | End-to-end integration and bounded retries |
| T10 Documentation sync | LOW | FAST | Metadata and local-link checks; no code execution |
| T11 Acceptance | HIGH | FULL | Complete suite and final clean-HEAD CHK |

### Proposed acceptance oracles (not yet accepted or active)

- **MVP01-V2-A01:** A fake or verified installed `codex_cli` plugin yields the
  same typed terminal outcomes via capability-checked, bounded execution;
  unsupported/unknown modes and model IDs fail closed.
- **MVP01-V2-A02:** The same approved task routes deterministically to Luna or
  Sol profiles from declared complexity; an absent profile or unauthorized
  escalation does not initiate a model call.
- **MVP01-V2-A03:** Identical unchanged module scopes produce byte-stable
  reusable blocks; source/contract changes invalidate the correct blocks,
  and a fresh or ephemeral process receives full current context.
- **MVP01-V2-A04:** `FOCUSED` and explicit multi-owner reads preserve all task
  authorizations, never leak a dependency implementation or enlarge edit scope,
  and reject unbounded/unsafe source requests.
- **MVP01-V2-A05:** In a separately authorized test environment, FAST/SCOPED
  checks select deterministic safe suites, report full evidence, and never
  substitute for required final `apatch CHK` on clean HEAD.
- **MVP01-V2-A06:** Repair attempts are bounded, use exact current sources,
  preserve prior failures, and stop on stale context or uncertain side effects.
- **MVP01-V2-A07:** Restart preserves verified execution/profile/cache/check
  telemetry and distinguishes UNKNOWN from zero, PASS and developer acceptance.

### Activation and compatibility constraints

T01-T06 partial implementation and all earlier local commits remain historical
inputs, not something to replay or overwrite. The future approved amendment
would revise the task table/sections and relevant individual implementation
plans *before* code changes. It also requires a **separately explicitly approved**
update to root and `docs/specs/AGENTS.md`, the task/document validators,
applicable architecture tests and T10/T11 check procedure. Until this happens,
existing `MVP01-R01`–`MVP01-R08`, `MVP01-A01`–`MVP01-A06` and T01–T11 gates below
remain the operative requirements.

## Task boundaries

| Task | Type | Area | Run type | Advisory plan | Dependencies | Status |
| --- | --- | --- | --- | --- | --- | --- |
| [MVP01-T01](#mvp01-t01) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_01_cli_feasibility.md) | None | APPROVED — suspended; evidence pending |
| [MVP01-T02](#mvp01-t02) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_02_sdd_discovery.md) | MVP01-T01 | DRAFT — not authorized |
| [MVP01-T03](#mvp01-t03) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_03_context_builder.md) | MVP01-T02 | DRAFT — not authorized |
| [MVP01-T04](#mvp01-t04) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_04_controlled_executor.md) | MVP01-T01, MVP01-T03 | DRAFT — not authorized |
| [MVP01-T05](#mvp01-t05) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_05_change_validation.md) | MVP01-T01 | DRAFT — not authorized |
| [MVP01-T06](#mvp01-t06) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_06_zip_handoff.md) | MVP01-T01, MVP01-T05 | DRAFT — not authorized |
| [MVP01-T07](#mvp01-t07) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_07_apatch_recovery.md) | MVP01-T01, MVP01-T06 | DRAFT — not authorized |
| [MVP01-T08](#mvp01-t08) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_08_durable_evidence.md) | MVP01-T02 | DRAFT — not authorized |
| [MVP01-T09](#mvp01-t09) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_09_task_loop.md) | MVP01-T02, MVP01-T03, MVP01-T04, MVP01-T05, MVP01-T06, MVP01-T07, MVP01-T08 | DRAFT — not authorized |
| [MVP01-T10](#mvp01-t10) | `UPD_DOCS` | `DOCS` | `DEVELOP` | [Plan](task_impl_plan_10_documentation_sync.md) | MVP01-T01, MVP01-T02, MVP01-T03, MVP01-T04, MVP01-T05, MVP01-T06, MVP01-T07, MVP01-T08, MVP01-T09 | DRAFT — not authorized |
| [MVP01-T11](#mvp01-t11) | `GEN_TESTS` | `E2E_TESTS` | `ACCEPT` | [Plan](task_impl_plan_11_acceptance_tests.md) | MVP01-T01, MVP01-T02, MVP01-T03, MVP01-T04, MVP01-T05, MVP01-T06, MVP01-T07, MVP01-T08, MVP01-T09, MVP01-T10 | DRAFT — not authorized |

Task-plan YAML headers repeat only `type`, `area`, and `runType` for deterministic
context and execution routing. The adjacent plan filename identifies the task,
and the normative task table above remains authoritative. A mismatched plan header
blocks task selection; these fields never grant execution or publication authority.

## Existing baseline and implementation boundaries

The initial scaffold exposes `mo_cli` (`doctor` entrypoint), `mo_project`
(read-only inspection) and `mo_logging` (structured stderr events). Subsequent
partial T02 work adds `mo_sdd` task selection, and T03 introduces a provider-neutral
`mo_context` builder/manual exporter. Their existence is not proof of task
acceptance or end-to-end verification. The original [CLI contract](../../../../src/sddorchestrator/mo_cli/contract.md),
[project contract](../../../../src/sddorchestrator/mo_project/contract.md) and
[logging contract](../../../../src/sddorchestrator/mo_logging/contract.md) remain
public dependencies. Every immediate `src/sddorchestrator/mo_*` module must have
`api.py` and `contract.md`.

The only approved executor candidate is Codex CLI through the existing ChatGPT login.
A read-only Codex sandbox does **not** establish tool-free isolation; strict Controlled
Mode remains **BLOCKED** until T01 establishes a stronger contract. No implicit Agent
Mode fallback, unknown remote side effects, or automatic publication is permitted.

## Branch lifecycle and verification policy

- **First task:** start from a clean synchronized `main`, apply its first ZIP with
  `APL`, then `BRN` to one `feature/...` branch. An already-created workstream branch
  must be reused; do not create a replacement branch because documents are reorganized.
- **Intermediate tasks (`DEVELOP`):** each new ZIP is an explicitly selected
  `followup=true` on the **same** unfinished feature branch. `FMT` may run; changes may
  be locally committed when `apatch` explicitly allows an unverified commit, but **no
  canonical CHK, test execution, push, PR, merge or sync** is performed at these stages.
  Write focused tests with the implementation but do not run, debug or weaken them.
- **Documentation task:** T10 synchronizes non-code guides; it does not execute tests.
  Module `contract.md` remains code-owned, updated alongside its implementing task.
- **Final acceptance task:** T11 reconciles and adds E2E tests, runs the focused and
  complete project tests plus the configured canonical `CHK`, and produces evidence.
  After the last commit, repeat `CHK` against the exact clean feature HEAD before any
  permitted merge; a checked pre-commit worktree is not proof of a checked final HEAD.
- **Failures:** a defect reopens its owning CODE task with another follow-up ZIP on
  the same branch, followed by fresh DOCS/GEN_TESTS review as needed. No historical
  test result survives a source or policy change. Developer acceptance and explicit
  publication authorization remain separate final gates.

The installed `apatch` version must support deferred-check commits (for example,
LOOSE `disabledWithoutChk=MRG` on versions documenting that option). Never silently
change unknown `.apatch/config.yaml` settings or bypass a gate with raw Git commands.
If this capability is absent, stop at the commit boundary and request a developer
workflow decision; do not claim that a successful earlier `CHK` covers new edits.

## Normative tasks and acceptance oracles

### MVP01-T01

**Task:** CLI and handoff feasibility · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED: bounded feasibility research only; results pending.

**Dependencies:** None. · **Requirements:** `MVP01-R03`, `MVP01-R05`, `MVP01-R06`. · **Advisory plan:** [task_impl_plan_01_cli_feasibility.md](task_impl_plan_01_cli_feasibility.md)

**Feature IDs:** `EXECUTION.CONTROLLED`, `APATCH.LOCAL_WORKFLOW`, `APATCH.RECOVERY`.

#### Required outcome

Produce a version-scoped decision record for invoking the installed Codex CLI and `apatch` safely. Determine whether a **tool-free** controlled invocation is actually enforceable, how structured replies/usage are exposed, and which `apatch` commands, follow-up rules and registry constraints the installed tool accepts.

#### Normative constraints

- The decision is based on observed local help/output or inspected installed source, with command/version and sanitized evidence.
- Record the difference between read-only workspace permissions and a genuine prohibition on all tools.
- If strict controlled execution cannot be demonstrated, mark that mode unsupported and request a developer decision rather than invoking a privileged agent.

#### Non-goals

- Do not build an executor, vendor tools, modify `apatch`, or run production coding tasks.
- Do not publish Git changes or expose authentication tokens.

#### Acceptance oracles

- **MVP01-T01-A01:** A versioned compatibility matrix covers structured output, tool policy, model availability, usage, `apatch` ZIP/STS/FMT/CHK/REV/follow-up behavior.
- **MVP01-T01-A02:** An unsupported or ambiguous no-tools mechanism results in a recorded `BLOCKED` decision, not a claim of strict Controlled Mode.

### MVP01-T02

**Task:** SDD task discovery · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT: implementation NOT GRANTED.

**Dependencies:** `MVP01-T01`. · **Requirements:** `MVP01-R01`, `MVP01-R08`. · **Advisory plan:** [task_impl_plan_02_sdd_discovery.md](task_impl_plan_02_sdd_discovery.md)

**Feature IDs:** `SDD.TASK_DISCOVERY`.

#### Required outcome

Resolve the active `STATE.json` workstream and a single selected task to a stable, read-only task identity, exact task/plan pair, requirement links, dependency status and verified source Git identity.

#### Normative constraints

- Accept only a task file inside the selected active workstream with its uniquely named sibling plan.
- Reject missing/ambiguous pointers, conflicting task IDs, incomplete prerequisites and an unapproved execution gate.
- Never read other task files as routine context; separate deliberate design selection from permission to execute.

#### Non-goals

- No automatic task selection, approval, Git mutation, model call or archive scanning.

#### Acceptance oracles

- **MVP01-T02-A01:** Valid developer-authorized selection resolves to exactly one canonical task and matching plan at one Git revision.
- **MVP01-T02-A02:** Malformed, cross-workstream, unauthorized or unmatched selection fails closed without reading unrelated tasks.

### MVP01-T03

**Task:** Bounded context assembly · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT: implementation NOT GRANTED.

**Dependencies:** `MVP01-T02`. · **Requirements:** `MVP01-R02`. · **Advisory plan:** [task_impl_plan_03_context_builder.md](task_impl_plan_03_context_builder.md)

**Feature IDs:** `CONTEXT.RULE_BASED`, `CONTEXT.ON_DEMAND`.

#### Required outcome

Build reproducible, budgeted context from exactly the selected task section and plan, applicable repository rules, complete explicitly scoped owning modules, and only public APIs/contracts of dependency modules plus focused tests. Provide a portable concatenated UTF-8 file for **manual ChatGPT context upload**, independent of Codex CLI, direct APIs or any other model provider. Support bounded additional context requests.

#### Normative constraints

- Enforce separate read, change and execution scopes; never equate a readable path with an editable one.
- Resolve scope from the task `area`, selected feature IDs, verified cross-references and explicit owning/dependency module paths. `CODE` may target a `src/`, `backend/` or `frontend/` module without adding new area values; `DOCS` and `E2E_TESTS` use their own permitted roots. Never recursively include unrelated modules.
- Provide stable ordering, content hashes, reasons and a manifest bound to the observed Git revision. The manual export must preserve the one-task boundary and avoid hidden source or log side effects.
- Refuse secret/protected/symlink paths, stale source revisions and oversized critical context without silent truncation. Manual output must be explicitly chosen outside the repository and never silently overwrite another file.

#### Non-goals

- No embeddings, RAG index, broad recursive repository dump or direct model filesystem tool.

#### Acceptance oracles

- **MVP01-T03-A01:** Identical task revision and rules produce a stable, auditable ordered context manifest within the configured budget.
- **MVP01-T03-A02:** Denied, stale, cyclic/symlinked and over-budget requests fail closed with actionable diagnostics.
- **MVP01-T03-A03:** A source-identical, reproducible concatenated text snapshot contains one selected task section/plan, just the authorized owning code/module and public dependency contracts, with explicit path, reason, content hashes and Git HEAD; it can be prepared and inspected without invoking a model.

### MVP01-T04

**Task:** Controlled Codex execution · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT: implementation NOT GRANTED.

**Dependencies:** `MVP01-T01`, `MVP01-T03`. · **Requirements:** `MVP01-R03`. · **Advisory plan:** [task_impl_plan_04_controlled_executor.md](task_impl_plan_04_controlled_executor.md)

**Feature IDs:** `EXECUTION.CONTROLLED`, `OBS.USAGE`.

#### Required outcome

Execute one bounded coding request with the installed Codex CLI only if Stage-0 evidence confirms tool-free isolation. Return an explicit `PATCH`, `NEEDS_CONTEXT` or `BLOCKED` result without writing repository files.

#### Normative constraints

- Validate the model response schema, bounded size, timeout and declared base revision.
- Do not claim a read-only agent is a tool-free controlled executor.
- Persist CLI version, model and measured/unknown usage evidence without credentials or raw secrets.

#### Non-goals

- No direct OpenAI API, homemade OAuth gateway, shell access granted to the model or automatic agent-mode fallback.

#### Acceptance oracles

- **MVP01-T04-A01:** A supported tool-free CLI invocation returns a schema-validated result without modifying source or running model tools.
- **MVP01-T04-A02:** Unsupported capabilities, invalid replies, timeouts or model unavailability yield explicit failure and no changes.

### MVP01-T05

**Task:** ChangeSet and edit validation · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT: implementation NOT GRANTED.

**Dependencies:** `MVP01-T01`. · **Requirements:** `MVP01-R04`. · **Advisory plan:** [task_impl_plan_05_change_validation.md](task_impl_plan_05_change_validation.md)

**Feature IDs:** `CHANGES.VALIDATION`.

#### Required outcome

Normalize proposed additions, edits and deletions against a verified baseline, with strict path and content validation. Produce a complete, inspectable `ChangeSet` without mutating protected repository state.

#### Normative constraints

- Reject stale base hashes, overlapping edits, fuzzy application, unexpected paths, special files and out-of-scope changes.
- Distinguish additions, modifications, deletions and moves with complete final file bytes.
- Ensure all validation failures leave the original workspace unchanged.

#### Non-goals

- No Git commit, `apatch` packaging, heuristic patch repair or binary file handling.

#### Acceptance oracles

- **MVP01-T05-A01:** A valid exact edit produces deterministic final bytes and correct added/modified/deleted paths.
- **MVP01-T05-A02:** Unsafe, ambiguous and stale edits are rejected atomically without modifying the target checkout.

### MVP01-T06

**Task:** apatch ZIP producer · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT: implementation NOT GRANTED.

**Dependencies:** `MVP01-T01`, `MVP01-T05`. · **Requirements:** `MVP01-R05`. · **Advisory plan:** [task_impl_plan_06_zip_handoff.md](task_impl_plan_06_zip_handoff.md)

**Feature IDs:** `CHANGES.ZIP_HANDOFF`.

#### Required outcome

Turn a validated `ChangeSet` into exactly one safe incremental archive accepted by the installed external `apatch` contract, with full files, reserved metadata and separately declared tracked deletions.

#### Normative constraints

- Use one target-repository root with regular-file ZIP members for complete added/modified files; never package unchanged files, secrets, symlinks, runtime directories or deletion placeholders.
- The reserved `.apatch/params.json` uses schema version 1 and contains `repository`, `feature_branch`, exact `patch_file` basename and full `commit_message`. Optional `base_commit` requires verified Git identity; optional `delete_paths` names only verified tracked regular-file removals or moves. Never include the ZIP's own final `patch_sha256` inside it.
- Verify safe paths, exact file bytes, the archive's final external SHA-256 and registry ordering. Include `created_patches.txt` only with a completely verified creation history; never invent or reset the local registry.

#### Non-goals

- No Git application, branch creation, publishing or self-referential archive hash.

#### Acceptance oracles

- **MVP01-T06-A01:** A valid produced archive passes independent content/metadata/integrity checks and matches the `ChangeSet`.
- **MVP01-T06-A02:** Unsafe entries, missing provenance, incorrect registry/history or invalid deletions fail before handoff.

### MVP01-T07

**Task:** Local apatch workflow and recovery · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT: implementation NOT GRANTED.

**Dependencies:** `MVP01-T01`, `MVP01-T06`. · **Requirements:** `MVP01-R06`. · **Advisory plan:** [task_impl_plan_07_apatch_recovery.md](task_impl_plan_07_apatch_recovery.md)

**Feature IDs:** `APATCH.LOCAL_WORKFLOW`, `APATCH.RECOVERY`.

#### Required outcome

Drive only approved local `apatch` operations, record observed stage results and safely recover after interrupted or failed checks without applying the same ZIP twice.

#### Normative constraints

- Distinguish new-branch and existing-branch follow-up flows using live `STS` and branch identity.
- Never infer success from process exit alone when the external state is unknown.
- Keep remote publish/PR/merge disabled by default and never bypass apatch gates with raw Git commands.

#### Non-goals

- No reimplementation of Git/apply/check logic; no unattended remote publication.

#### Acceptance oracles

- **MVP01-T07-A01:** A clean local handoff uses validated operation ordering and records observed stage transitions.
- **MVP01-T07-A02:** Failed/unknown steps are reconciled by `STS` and cannot trigger blind replay or unauthorized publication.

### MVP01-T08

**Task:** Durable state and evidence · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT: implementation NOT GRANTED.

**Dependencies:** `MVP01-T02`. · **Requirements:** `MVP01-R07`. · **Advisory plan:** [task_impl_plan_08_durable_evidence.md](task_impl_plan_08_durable_evidence.md)

**Feature IDs:** `OBS.DURABLE_RUNS`, `OBS.STRUCTURED_LOGS`, `OBS.USAGE`, `DOCS.CHANGE_JOURNAL`.

#### Required outcome

Persist a minimal lifecycle of task attempts, external operations, bounded structured logs and evidence references so an interrupted process can be inspected after restart and documentation change history can later be reconstructed.

#### Normative constraints

- Track each run by project, task, plan revision, baseline SHA and attempts.
- Preserve `UNKNOWN`/`INTERRUPTED` for uncertain external side effects and never fabricate token or monetary costs.
- Keep secrets and source contents out of routine logs; store private artifacts with restricted access and hashes.

#### Non-goals

- No distributed queue, cloud telemetry service or global model-prompt archive.

#### Acceptance oracles

- **MVP01-T08-A01:** After restart, a run retains exact IDs, attempts, operation outcomes and evidence identities.
- **MVP01-T08-A02:** Interrupted/unknown operations cannot be marked successful; missing telemetry and private data are handled safely.

### MVP01-T09

**Task:** Single-task CLI loop · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT: implementation NOT GRANTED.

**Dependencies:** `MVP01-T02`, `MVP01-T03`, `MVP01-T04`, `MVP01-T05`, `MVP01-T06`, `MVP01-T07`, `MVP01-T08`. · **Requirements:** `MVP01-R01`, `MVP01-R02`, `MVP01-R03`, `MVP01-R04`, `MVP01-R05`, `MVP01-R06`, `MVP01-R07`, `MVP01-R08`. · **Advisory plan:** [task_impl_plan_09_task_loop.md](task_impl_plan_09_task_loop.md)

**Feature IDs:** `EXECUTION.TASK_LOOP`, `CLI.TASK_CONTROL`, `CHECKS.NON_LLM`.

#### Required outcome

Integrate the approved selection, context, executor, ChangeSet validation, apatch workflow and durable evidence behind a single CLI-facing task run with limited corrective attempts. Expose a separate **manual context export** CLI path that builds the same bounded snapshot without calling any model or granting execution privileges.

#### Normative constraints

- On success report actual baseline, changed files, validated ZIP, checks, review requirements and run IDs.
- On failed checks collect bounded diagnostics and retry only within task policy, on the same verified workstream/branch.
- Halt on blocked scope, unknown external effect, exhausted budget or missing authorization without changing SDD acceptance.

#### Non-goals

- No multi-task autonomous scheduling, parallelism, implicit Agent Mode escalation or remote publication.

#### Acceptance oracles

- **MVP01-T09-A01:** An authorized task executes end-to-end on an isolated fixture with accurate status and evidence.
- **MVP01-T09-A02:** All correction paths remain bounded, crash-safe and gated by verified apatch/SDD state.

### MVP01-T10

**Task:** Documentation synchronization · **type:** `UPD_DOCS` · **area:** `DOCS` · **rtype:** `DEVELOP` · **Status:** DRAFT; implementation NOT GRANTED.

**Dependencies:** `MVP01-T01`, `MVP01-T02`, `MVP01-T03`, `MVP01-T04`, `MVP01-T05`, `MVP01-T06`, `MVP01-T07`, `MVP01-T08`, `MVP01-T09`. · **Requirements:** `MVP01-R07`, `MVP01-R08` · **Advisory plan:** [task_impl_plan_10_documentation_sync.md](task_impl_plan_10_documentation_sync.md)

**Feature IDs:** `DOCS.CHANGE_JOURNAL`, `CLI.TASK_CONTROL`, `EXECUTION.TASK_LOOP`.

#### Required outcome

Synchronize the concise README, installation, external-tool integration, architecture/usage and testing guides with verified MVP-01 behavior, public interfaces and current feature IDs. Preserve source-owned module contracts as part of their original CODE tasks.

#### Normative constraints

- Restrict edits to human/developer guides, SDD index and feature navigation: do not edit application code, code-owned `contract.md` or integration tests.
- Mark unavailable, unverified or policy-blocked functionality explicitly; do not claim live Codex capabilities, acceptance, publication or test success without evidence.
- Fix affected relative documentation links and remove obsolete statements; preserve significant decisions in `archive/engineering-history.md`, not the README.

#### Non-goals

- Do not change application logic, write E2E tests, run canonical CHK or merge.

#### Acceptance oracles

- **MVP01-T10-A01:** Every user-facing and developer-facing claim about MVP-01 is supported by an implemented public interface, observed evidence or an explicit documented limitation.
- **MVP01-T10-A02:** Documentation ownership and links are consistent; source `contract.md`, application code and tests remain unchanged by the DOCS task.

### MVP01-T11

**Task:** MVP-01 acceptance tests · **type:** `GEN_TESTS` · **area:** `E2E_TESTS` · **rtype:** `ACCEPT` · **Status:** DRAFT; implementation NOT GRANTED.

**Dependencies:** `MVP01-T01`, `MVP01-T02`, `MVP01-T03`, `MVP01-T04`, `MVP01-T05`, `MVP01-T06`, `MVP01-T07`, `MVP01-T08`, `MVP01-T09`, `MVP01-T10`. · **Requirements:** `MVP01-R01`, `MVP01-R02`, `MVP01-R03`, `MVP01-R04`, `MVP01-R05`, `MVP01-R06`, `MVP01-R07`, `MVP01-R08` · **Advisory plan:** [task_impl_plan_11_acceptance_tests.md](task_impl_plan_11_acceptance_tests.md)

**Feature IDs:** `SDD.TASK_DISCOVERY`, `CONTEXT.RULE_BASED`, `CONTEXT.ON_DEMAND`, `EXECUTION.CONTROLLED`, `EXECUTION.TASK_LOOP`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`, `APATCH.LOCAL_WORKFLOW`, `APATCH.RECOVERY`, `CHECKS.NON_LLM`, `OBS.DURABLE_RUNS`, `OBS.STRUCTURED_LOGS`, `OBS.USAGE`, `CLI.TASK_CONTROL`, `DOCS.CHANGE_JOURNAL`.

#### Required outcome

Produce an executable acceptance suite for MVP-01 on a disposable repository, including successful single-task implementation, rejected edits, failed checks and crash recovery, with a truthful summary for developer review. Reconcile focused tests written earlier, refactor only tests that have become redundant or invalid, add missing acceptance/E2E tests, run the entire canonical test/check suite on the final intended feature revision, and report exact evidence.

#### Normative constraints

- Map every sub-spec acceptance oracle to a named test or explicitly outstanding manual evidence.
- Never treat mocked CLI/apatch output as proof of live product capability.
- The report distinguishes verified implementation facts, missing evidence and developer acceptance.
- This is the first task that executes the full test suites and canonical `apatch CHK`. Resolve test failures through evidence, never by weakening valid assertions.
- Application bugs and missing CODE-owned unit coverage return to their owning GEN_CODE task via a new follow-up PATCH on the same feature branch; then repeat the documentation/acceptance checks as affected.
- A successful CHK does not itself authorize or perform push, PR or merge; publish only after developer approval and a fresh final-head verification.

#### Non-goals

- No new product feature scope, automatic approval, or unattended remote Git publishing.
- Do not change application code from this E2E_TESTS task to make tests pass.

#### Acceptance oracles

- **MVP01-T11-A01:** Every `MVP01-A01`–`MVP01-A06` has a deterministic test and/or identified manual gate with observed evidence.
- **MVP01-T11-A02:** The final report explicitly identifies still-unapproved features, unavailable live checks and acceptance ownership.
- **MVP01-T11-A03:** The full canonical `CHK` succeeds on the final feature HEAD, or the workstream remains blocked with recorded failed/not-run checks; no unchecked intermediate commit is merged.

## Scope exclusions and decision gates

- Full Agent Mode, concurrent projects, unattended remote publication, nightly UI runs,
  generalized provider integrations, direct model APIs and autonomous acceptance are out of scope.
- `MVP01-T01` alone is authorized for bounded CLI feasibility research; T02–T11
  require separate approval. Live tool-isolation canaries and `apatch` recovery probes
  require an explicitly prepared disposable environment.
- Keep T01 source-scoped findings in [its advisory plan](task_impl_plan_01_cli_feasibility.md);
  do not present a documentary capability as an installed-version verification.
- Archive this complete selected workstream only after explicit developer acceptance,
  not merely after passing tests or a merge.
