---
type: Specification
title: SDD Orchestrator — Umbrella Specification (Draft)
description: Long-term architecture, operating constraints and staged capabilities.
---
# SDD Orchestrator — Umbrella Specification (Draft)

- **Status:** DRAFT for the broader roadmap; the previously approved MVP-01 baseline is unchanged. A cost-aware plugin execution revision is proposed, not approved.
- **Date:** 2026-11-18.
- **Scope:** Product goals, architectural invariants, staged delivery, and unresolved decisions. Detailed sub-specifications and task plans are approved separately; the 2026-11-22 revision proposal is not an implementation authorization.
- **Requirements approval:** MVP-01 approved on 2026-11-19; later stages remain pending.
- **Implementation authorization:** Granted only within approved MVP-01 scope, starting with selected `MVP01-T01`; no authorization for later stages or unrelated tasks.
- **Acceptance:** PENDING; no features accepted.

## 1. Existing development process

The developer currently prepares architecture and SDD documents with strong-model
assistance, transfers reviewed incremental ZIP changes through external `apatch`,
and returns check failures for correction. The product should reduce repeated
context transfers, recovery work and evidence collection **without** replacing
developer approval, architectural review or the authoritative Git/`apatch` lifecycle.
See the [external handoff guide](../APATCH.md) for operational details.

## 2. Product goals

- **G-01 — Delegation:** Execute already-approved, narrowly scoped SDD tasks using simpler models and their individual task implementation plans.
- **G-02 — Determinism:** Select tasks and advance workflows from explicit state, dependencies, policies, and verification rather than model improvisation.
- **G-03 — apatch compatibility:** Preserve the existing incremental ZIP, verification, recovery, and Git/GitHub lifecycle; avoid duplicating it.
- **G-04 — Execution modes:** Support strict context-controlled editing, a separately authorized native proposal-agent mode for MVP delivery, and future independently isolated full agents for complex changes.
- **G-05 — Independent validation:** Support non-LLM checks, independent model review, static analysis, and scheduled E2E/UI test runners.
- **G-06 — Evidence:** Persist model attempts, Git identities, changes, check results, logs, and review findings for subsequent analysis.
- **G-07 — Documentation:** Record change impact during implementation; package README, installation, contracts, and other documentation for a separate strong-model synchronization pass after a sub-spec.
- **G-08 — Multiple projects:** Coordinate several local projects without mixing workspace, state, secrets, or access permissions.
- **G-09 — Extensibility:** Keep cohesive modules and narrow replaceable interfaces.
- **G-10 — Efficiency:** Minimize model context, route approved tasks to appropriately capable models, bound attempts, record actual usage/cache evidence, and measure cost and quality per accepted task.

## 3. Non-goals

The product does not replace the strong model's architecture or requirements decisions; it is not a general-purpose autonomous software engineering framework. It does not replace `apatch` or bypass its safety checks. Direct OpenAI API and custom OAuth model calls are explicitly outside the initial plan; Codex CLI with the user's existing sign-in is the initial candidate model transport. LiteLLM is not a mandatory MVP dependency. A web interface, distributed queue, and always-on service are not required for MVP-01. Passing tests, a positive model verdict, generated ZIP, or successful command return code is not developer acceptance.

## 4. Concepts and sources of truth

| Term | Meaning |
| --- | --- |
| Project | A registered target Git repository and its execution policy |
| Sub-spec / Scope | An approved, bounded development workstream |
| Task | One stable-ID unit of implementation with dependencies and acceptance criteria |
| Task plan | The task's individual implementation plan, prepared by a strong model |
| Job | A coding, validation, review, E2E, or documentation operation |
| Run / Attempt | Concrete execution and individual try with its outcomes and telemetry |
| ChangeSet | Normalized additions, modifications, and deletions tied to a known base |
| Artifact | Diff, event stream, check output, finding, screenshot, trace, or report |
| Checkpoint | Verified stage of a distinct SDD, `apatch`, or orchestrator lifecycle |
| Executor plugin | Trusted, explicitly registered transport implementing a narrow capability and execution contract |
| Execution profile | Verified plugin/model/mode and resource limits chosen by task policy, not model discretion |
| Module context session | Reproducible source snapshots plus bounded task-to-task deltas and provider session evidence |
| Verification policy | Risk-based minimum checks, allowed execution environment and final acceptance gates |

The **target Git repository** is authoritative for files and source SHA. The target **SDD checkpoint** is authoritative for authorized development progress. **`apatch` and Git/GitHub** are authoritative for their actual external operations. Orchestrator **SQLite** stores local Jobs, Runs, attempts, budgets, scheduling, and artifact references; it is not a substitute for Git or the target SDD state. A strong-model repository snapshot may be stale and cannot serve as the source of truth for local automated execution.

## 5. Architectural invariants

- `sddorchestrator` remains a deterministic controller with narrow, replaceable module interfaces and no cyclic dependencies. Module naming and package contracts are governed by [repository guidance](../../AGENTS.md).
- The external `apatch` tool, Git and target SDD state remain independent authorities; neither model responses nor local persistence can override them.
- Execute only selected, authorized SDD work; context visibility never grants file, tool, network or publication privileges.
- All execution modes converge on verified `ChangeSet` validation and independent handoff checks.
- Interrupted or uncertain external effects remain unresolved until reconciled with their actual owner.
- Resource limits, private evidence and trustworthy audit trails apply to every executable stage.

The umbrella defines architectural constraints, not a required inventory of
concrete packages or their methods. Approved sub-specifications define stage
scope; advisory implementation plans select modules and API shapes.

## 6. SDD tasks and individual plans

- **SDD-01–04:** Resolve one authorized workstream/task and its linked technical plan from verifiable state and dependencies; reject inconsistent or missing selection evidence.
- **SDD-05–07:** Support separately authorized execution modes without privilege escalation, prohibit unilateral requirement changes, and advance progress only on verified developer-controlled decisions.

The [specification engineering rules](AGENTS.md) define document ownership.
The [active MVP-01 sub-specification](active/task-execution-loop/subspec.md)
owns its actual task IDs, classifications, prerequisites, approval gates and
acceptance criteria. Individual task plans describe the implementation approach;
the umbrella does not repeat their file layout, parser schema or checkpoint rules.

## 7. Controlled execution

- **EX-01:** Supply bounded context from one authorized task, its plan, repository policies and relevant source contracts.
- **EX-02:** Tool-free proposal mode requires enforceable denial of model filesystem, shell, Git and network tools; return structured proposals or an explicit blocked result.
- **EX-03–04:** Independently validate edits and gate additional context by read policy and resource budgets.
- **EX-05:** Treat CLI capabilities as installation-specific evidence; read-only filesystem controls alone do not prove tool-free execution. A separately approved native proposal-agent mode may use a trusted local CLI with verified file protections, bounded structured proposals and explicit residual-risk acceptance; containers and VMs are not mandatory. See the [Live Pilot draft](planned/codex-live-pilot/subspec.md).

The exact supported executor mode, output schema and task acceptance gates belong
to the [active sub-specification](active/task-execution-loop/subspec.md), not
this roadmap.

## 8. Full agent execution

- **EX-06–07:** Future coding agents require independently approved, resource-limited and genuinely isolated workspaces.
- **EX-08–09:** Inspect real workspace changes and independently verify results; agents cannot approve, commit or publish their own output.
- **EX-10:** Escalation from proposal to agent mode requires an explicit policy decision, never a model-initiated fallback.

This is a future capability, not an authorized fallback for MVP-01.

## 9. Context policy and minimization

- **CTX-01:** The target repository may contain a versioned file such as `.sddorchestrator/context.yaml` defining deterministic context-selection rules. Exact schema and trusted fields require approval.
- **CTX-02:** Prioritize task-plan references, owning module, public dependency contracts, required code, and tests. Record why each file was included and excluded.
- **CTX-03:** Distinguish context/read scope from change scope and tool-execution scope.
- **CTX-04:** Deduplicate and bound prompts by tokens; never silently truncate mandatory contracts or source context needed for correctness.
- **CTX-05:** Limit additional context rounds and reject requests for protected files or other projects.
- **CTX-06:** Symbol search, import graphs, Tree-sitter/repo maps, and embeddings are potential later improvements, not MVP prerequisites.

## 10. Model execution, limits, and caching

- **LLM-01:** Prefer supported non-interactive local Codex CLI operations with the user's existing sign-in. Confirm the installed model list, structured output behavior, and sandbox controls before committing to a particular model identifier.
- **LLM-02:** CLI executors must be replaceable; alternative coding engines may be added later under the same result contract.
- **LLM-03:** Do not introduce direct model API transport, OAuth gateway, or mandatory LiteLLM into the first version.
- **LLM-04:** Persist reported input, output, reasoning, cache read/write tokens, duration, model, attempt, and outcome when truly available. Missing values remain unknown; estimates are identified as estimates. Subscription usage must not be misrepresented as ordinary API monetary cost.
- **LLM-05:** Bound prompt size, response size, attempts, context requests, run timeout, process output, and cumulative per-project budgets.
- **LLM-06:** Reuse stable prompt prefixes when beneficial, but assert caching only from actual provider/CLI evidence.
- **LLM-07:** Local context caches are keyed by Git/content hashes and rules versions; never reuse a patch against an unmatched base.
- **LLM-08:** Track successful accepted tasks, retry counts, review findings, manual interventions, and resources per accepted task.

## 10A. Proposed cost-aware, plugin-oriented execution design (draft)

**Status: DRAFT (2026-11-22); not operative.** The proposal would add
trusted, capability-probed executor plugins; architect-classified task complexity
and deterministic Luna/Sol profiles; scoped reusable context; risk-based
candidate verification; bounded repair; and honest usage/cache accounting.

The umbrella deliberately records only these **product-level directions**.
The [proposed MVP-01 v2 amendment](active/task-execution-loop/subspec.md#proposed-v2-amendment-cost-aware-execution-draft-not-operative)
contains the detailed candidate requirements, profile matrix, acceptance
oracles and activation gates. Individual linked task plans contain proposed
implementation mechanisms and tests. No candidate changes existing approvals,
DEVELOP test deferral, Codex tool-isolation requirements, or the external
`apatch` final verification and publication gates.

## 11. Change sets and `apatch` handoff

- **PATCH-01–03:** Treat model and agent edits as untrusted, source-bound `ChangeSet` candidates; independently reject unsafe, stale or unauthorized changes.
- **PATCH-04–05:** Prepare compatible incremental `apatch` handoffs and recover through observed external status, not assumed effects or replay.
- **PATCH-06:** ZIP creation is neither application nor authorization for Git or SDD acceptance.

The active [MVP-01 requirements](active/task-execution-loop/subspec.md#normative-requirements)
determine exact handoff constraints; file-member layouts and implementation
algorithms belong to the task plan.

## 12. Checks, independent review, and approval

- **REV-01–02:** Enforce stage-appropriate independent checks, exact evidence, policy isolation and developer-controlled final acceptance. Detailed check timing and gates belong to each active sub-specification.
- **REV-03–04:** Support read-only review with explicit findings and reuse compatible external `apatch` review facilities without replacing their owners.
- **REV-05–06:** Summarize checked source identities, contracts, changes and unresolved decisions for periodic strong-model/developer review; no model verdict alone accepts a scope.

## 13. Queue, scheduling, and multiple projects

- **SCH-01:** Jobs may run immediately or at an explicit future time; scheduled/nightly checks and repeated reviews come later.
- **SCH-02:** Initially process projects sequentially and allow one blocked project to remain independent of other projects.
- **SCH-03:** Limit tasks per scope and tasks since the previous human review.
- **SCH-04:** The scheduler may use operating-system scheduling initially instead of a permanent daemon; detect interrupted/stale runs on startup.
- **SCH-05:** Prevent competing jobs on the same workspace or `apatch` state; no simultaneous unsafe Git mutations.
- **SCH-06:** Unattended execution requires explicit time/resource/network/command/security policies and never implies publication authorization.

## 14. E2E and UI testing

- **TEST-01:** Launch E2E/UI testing as independent jobs, for example through Playwright, without requiring a coding job.
- **TEST-02:** Manage startup/readiness/shutdown of test services in an approved isolated environment with resource limits and cleanup.
- **TEST-03:** Collect machine-readable test results, logs, screenshots, traces, and video where provided, with retention limits.
- **TEST-04:** Bind each test result to exact Git SHA and environment configuration; stale results must be labeled.
- **TEST-05:** Produce structured failure findings and optional bounded correction jobs when authorized.

## 15. Durable state, artifacts, and logging

- **OBS-01:** SQLite stores projects, scopes, tasks, jobs, runs, attempts, limits, schedule entries, and references to Git and artifact identities. It must not replace the authoritative external repositories.
- **OBS-02:** Persist project/task/job/run IDs, timestamps, selected executor, mode, model, plan version, baseline SHA, branch, ZIP identity, attempts, exit codes, error categories, token evidence, and outcome.
- **OBS-03:** Structured bounded logging is mandatory from MVP-01, separated from protected prompt/response artifacts and the state database.
- **OBS-04:** Redact secrets and confidential source/prompt material from routine logs; restrict artifact permissions and retention.
- **OBS-05:** Track artifact hashes, incompleteness/truncation, and run correlation.
- **OBS-06:** Persist before and after external effects. Interrupted or unverifiable operations remain `INTERRUPTED`/`UNKNOWN` until reconciled.
- **OBS-07:** Provide CLI inspection and export of diagnostic/evidence packages.

## 16. Change journal and documentation synchronization

- **DOC-01:** Record a task-by-task change journal with purpose, base/final SHA, affected files/modules, actual diff, checks, review evidence, and unresolved issues. Git remains the content history.
- **DOC-02:** Detect probable impacts on public APIs, `contract.md`, CLI, dependencies, installation, configuration, environment settings, and user-facing behavior. A model's documentation-impact statement is a hint, not sole evidence.
- **DOC-03:** Synchronize README, installation, and overview documents as a separate stage after a completed sub-spec rather than after each coding task.
- **DOC-04:** `contract.md` is an active architecture boundary: a public API change requires a consistency gate before dependent tasks proceed. Never rewrite a contract merely to rationalize a specification violation.
- **DOC-05:** Change `AGENTS.md` only through explicitly approved policy changes.
- **DOC-06:** Prepare a documentation-sync package with relevant current docs, change journal, API changes, checks, initial/final SHA, and omissions for strong-model review. Generate documentation-only ZIP updates separately from coding changes.
- **DOC-07:** Maintain a separate documentation sync status; document debt is visible at scope acceptance.
- **DOC-08:** Later support a fresh concatenated repository snapshot or compact update package so the strong model can safely resynchronize with local work.

Implementation changes must be indexed for eventual document synchronization. After a sub-spec, the stronger model receives a bounded documentation-sync package based on verified Git changes and task evidence; README, installation, and general architecture docs are usually updated separately, whereas an approved public `api.py` change must be reconciled with the current `contract.md` before dependent tasks proceed.

Meaningful SDD decisions belong in the non-normative `docs/specs/archive/engineering-history.md`, and developer-accepted retired workstreams may be archived under `docs/specs/archive/workstreams/`; active specs and plans remain current-state guidance, not an implementation diary. The archive stores decision summaries and selected retired normative documents, not generated ZIPs, raw model conversations, complete code diffs, or runtime logs. See `docs/specs/AGENTS.md`.

## 17. Security

- **SEC-01:** Treat model output, repository text, configuration, test logs, and ZIPs as untrusted inputs relative to orchestration policy.
- **SEC-02:** Protect credentials, other repositories, local system files, and remote services. Full agent execution and unattended tests require real isolation. The native proposal-agent candidate requires its own verified protection policy and explicit acceptance of residual read, credential and network risks; it must not be represented as isolated or tool-free.
- **SEC-03:** Validate all additions, modifications, removals, renames, and protected file types; an `allowed_paths` string does not itself enforce OS access boundaries.
- **SEC-04:** Workers cannot change the orchestrator's authorization policy or `apatch` runtime config, and cannot self-approve SDD checkpoints.
- **SEC-05:** Test and build scripts can execute arbitrary repository code; schedule them only with reviewed safety policies.

## 18. CLI and configuration

- **CLI-01:** Plan operations for registering projects, listing/selecting tasks, executing one or several approved tasks, inspecting state/results, pausing/resuming, preparing review/docs packages, and scheduling jobs. Precise command spellings belong to sub-specs.
- **CLI-02:** A project registration references its local Git path, SDD documents, executor profile, applicable `apatch` launcher, and verification policy.
- **CLI-03:** Repository context config cannot weaken global security and resource limits.
- **CLI-04:** A web UI and notifications are optional later capabilities.

## 19. State machines and recovery

Orchestrator runs, SDD tasks, sub-specification scopes and documentation sync
have **distinct** state machines. Every transition requires attributable evidence;
external changes must be journaled before side effects and reconciled after
interruptions. Unknown outcomes cannot silently become success. Exact states,
retry rules and user-visible operations belong to the applicable sub-specification.

## 20. Delivery stages

| Stage | Output | Key capabilities |
| --- | --- | --- |
| 0 — Research and contracts | Approved execution and integration assumptions | Inspect `apatch`/Codex interfaces, task metadata, safe patch formats, context/usage feasibility |
| 1 — Single task working MVP | One real approved task completed with evidence | Strict controlled execution if verified, context requests, change-set validation, ZIP handoff, checks, durable logs and CLI inspection |
| 2 — Cost-aware task execution and multiple tasks | Several scoped tasks with truthful resource and check evidence | Trusted Codex CLI plugin, task complexity/routing, candidate adaptive checks after policy approval, bounded repairs, and multi-task recovery |
| 3 — Review and scheduling | Nightly code review with results | Independent review, scheduled jobs, interrupted-run handling, evidence packages |
| 4 — E2E/UI testing | Reproducible scheduled regression run | Browser runner, lifecycle and resource controls, traces/screenshots/reports |
| 5 — Context reuse and documentation analytics | Verified reuse across sequential module tasks and scope review | Module context sessions, provider cache evidence, contract gate, scope summary, model context resync, usage-quality metrics |
| 6 — Optional expansion | Measured improvements | Additional CLI adapters, richer context indexing, notifications, UI, parallelism |

No future stage is automatically authorized by this roadmap. Stage 1 must deliver a small **working application**; scaffold-only completion does not satisfy it.

The Stage 0 research must include source-level examination of relevant orchestration and coding tools (including Aider, SWE-agent, OpenHands, Continue, OpenCode, and suitable non-Python implementations). Reuse ideas and verified algorithms where appropriate; do not vendor or copy source without license, dependency, and version review. Codex CLI features and `apatch` behavior must be confirmed against installed versions before selecting an execution strategy.

## 21. Product acceptance principles

A successful product must avoid false success and unsafe retries; preserve traceable plan/base/model/changes/check evidence; enforce modular boundaries; prevent privilege escalation; distinguish measured and unknown token/cost/cache data; independently support coding, review, checks, testing, and documentation jobs; and preserve `apatch` ZIP compatibility. Each approved sub-spec requires its own executable acceptance criteria and developer acceptance.

## 22. Principal risks

Insufficient context can produce locally plausible but architecturally invalid code. A separate orchestrator implementation of existing `apatch` behavior can drift. Strict Codex tool prohibition may be infeasible; it requires verification, not assumption. Worktrees do not isolate dangerous commands. A passing test/review can miss defects. The strong model may have stale source snapshots. Outdated `contract.md` files can corrupt dependent tasks. Correction loops and unattended testing can consume unbounded resources without explicit gates. Overbuilding infrastructure before one working execution loop is a major delivery risk.

## 23. Open decisions before authorizing MVP-01

The active [MVP-01 task definition](active/task-execution-loop/subspec.md)
and [T01 feasibility plan](active/task-execution-loop/task_impl_plan_01_cli_feasibility.md)
track the outstanding installed Codex/`apatch` behavior and safety evidence.
Broader future-stage decisions remain open: supported isolation and executor
models; trusted context and task metadata; verification and review costs;
operational budgets, retry limits and caching evidence; and permissioned
scheduling, documentation sync and publication. These questions do not
implicitly authorize an implementation or alter an existing approval.
