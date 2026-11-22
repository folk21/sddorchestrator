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

The current process already works and must remain available:

1. A strong model uses periodically refreshed, concatenated repository snapshots to help produce the project scaffold, umbrella specification, sub-specifications, tasks, and implementation plans.
2. The model generates incremental ZIP handoffs containing complete new/modified files and reserved `apatch` metadata, including deletions and Git workflow parameters.
3. The developer uses the external `apatch` tool to apply the archive, select a feature branch, run formatting and checks, and perform separately authorized commit/push/PR/merge/sync operations.
4. When a check fails, the developer currently copies the failure back to the model and obtains another incremental correcting ZIP. Approved SDD checkpoints advance only on confirmed work.
5. The developer and strong models conduct periodic broader reviews; manual observations become additional work items. Repository snapshots are periodically refreshed so subsequent architectural work is based on newer files.

This process works but involves repeated manual transfers, failure diagnosis, task coordination, and preparation of test/review evidence. The orchestrator must automate these repetitive parts without replacing architectural review, developer decisions, or `apatch`.

## 2. Product goals

- **G-01 — Delegation:** Execute already-approved, narrowly scoped SDD tasks using simpler models and their individual task implementation plans.
- **G-02 — Determinism:** Select tasks and advance workflows from explicit state, dependencies, policies, and verification rather than model improvisation.
- **G-03 — apatch compatibility:** Preserve the existing incremental ZIP, verification, recovery, and Git/GitHub lifecycle; avoid duplicating it.
- **G-04 — Dual execution:** Support a strict context-controlled editing mode and a separately authorized full agent mode for complex changes.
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

- `sddorchestrator` is the deterministic controller; execution adapters perform bounded work.
- The external `apatch` program remains owner of its handoff checks, evidence, and Git/GitHub workflow.
- Every module directory immediately below `src/sddorchestrator/` begins with `mo_` and has `api.py` and `contract.md`. Public replaceable ports use narrow `typing.Protocol` declarations; cross-module imports go through `api.py`. Concrete wiring belongs to a package-level composition root, and module dependency cycles are prohibited.
- The coding unit is one approved Task and **its own** task plan; unrelated plans and entire repository snapshots are excluded from routine model context.
- A context selection policy never grants write, tool, network, Git, or secret access. Model output and target-repository instructions cannot raise privileges.
- Both execution modes produce the same verified `ChangeSet` abstraction, then pass through consistent policy validation, handoff, checks, and evidence recording.
- Unknown, interrupted, or failing external operations never become a success by assumption.
- Structured logs and bounded artifacts exist from the first real workflow.

Only modules justified by an approved implementation stage should be created. Planned modules may later cover orchestration, SDD parsing, context, executors, workspaces, changes, handoffs, checks, persistence, artifacts, reviews, scheduling, testing, documentation tracking, and notifications. The package names and exact public methods are not fixed by this umbrella document.

## 6. SDD tasks and individual plans

- **SDD-01:** Discover an explicitly selected active sub-spec, tasks, task plans, dependencies, and current checkpoint.
- **SDD-02:** Every delegated task has a stable ID, requirement references, acceptance criteria, modules/files to inspect, allowed changes, checks, and execution permissions.
- **SDD-03:** Keep normative requirements in Markdown; add only minimal machine-readable task indexing metadata. Do not duplicate a specification as a second YAML document.
- **SDD-04:** Block missing, conflicting, unauthorized, or dependency-incomplete tasks.
- **SDD-05:** Support `controlled` and `agent` execution modes, with later `auto` policy routing. A model cannot silently escalate its own mode.
- **SDD-06:** Coding work cannot silently revise approved architecture, requirements, or acceptance criteria.
- **SDD-07:** SDD progress changes occur only at agreed, verified checkpoints, not merely when a candidate diff modifies the state file.

For this repository, each active sub-specification is one `docs/specs/active/<scope-name>/` directory with **one normative `subspec.md` containing all tasks**, and separate linked `task_impl_plan_<nn>_<slug>.md` advisory plans. No duplicate `task_*.md` documents or global `impl_plan.md` exist. Each task declares `task_type` (`GEN_CODE`, `UPD_DOCS`, `GEN_TESTS`), `area` (`CODE`, `DOCS`, `E2E_TESTS`) and `rtype` (`DEVELOP` or final `ACCEPT`). `STATE.json.selectedTaskId` identifies one task section; that pointer does not itself authorize implementation. All Markdown documents begin with YAML front matter. See `docs/specs/AGENTS.md`.

The particular task metadata schema and selection rules require a separate sub-spec.

## 7. Controlled execution

- **EX-01:** The orchestrator selects files and builds a bounded prompt from the current task, its individual plan, repository policy, relevant `AGENTS.md`, owning `api.py`/`contract.md`, dependent public APIs, code, and tests.
- **EX-02:** In strict controlled mode, the model must not read arbitrary files or invoke shell, Git, network, or workspace-editing tools. It returns a structured `PATCH`, `NEEDS_CONTEXT`, or `BLOCKED` response (names provisional).
- **EX-03:** Edits are validated against exact base content and allowed paths. The model does not apply changes itself.
- **EX-04:** `NEEDS_CONTEXT` may request limited additional files, symbols, usages, or tests; the orchestrator checks policy and token budgets before providing any material.
- **EX-05:** Confirm actual Codex CLI support for tool-free, structured execution in a local feasibility spike. Read-only permissions alone do not prove that a model is unable to inspect files. If strict isolation cannot be established, do not mislabel an agent session as controlled execution.

## 8. Full agent execution

- **EX-06:** Complex tasks may run through a real coding agent, with Codex CLI the initial candidate. The agent can inspect files, edit code, and run explicitly allowed commands inside a separately isolated workspace.
- **EX-07:** Limit workspace visibility, secrets, command access, network, wall time, token use, and resources. A Git worktree is a separation mechanism, not a security sandbox.
- **EX-08:** Collect actual post-run changes as a `ChangeSet`; agent-controlled commit, push, merge, PR, and SDD acceptance are prohibited.
- **EX-09:** Independent verification must occur at the authorized acceptance boundary, never inferred from an agent's self-report. For MVP-01 this is the final GEN_TESTS task, not each DEVELOP iteration.
- **EX-10:** Allow controlled-to-agent escalation only under explicit project policy and authorization.

The shared lifecycle is `Task selection → Context/workspace → Executor → ChangeSet → Policy guards → apatch handoff → Follow-up task ZIPs on one branch → Final tests/CHK → Authorized publication`. Intermediate DEVELOP tasks do not run checks/test suites. A verified checkpoint requires actual final evidence; no check is inferred from a successful unverified commit. Failures lead to bounded correction or `BLOCKED`, not an unbounded agent conversation.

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

**Proposal status:** DRAFT on 2026-11-22. The already approved MVP-01 task
sequence, its `DEVELOP` test deferral, T01 tool-free isolation block, and one-branch
`apatch` rules remain effective until the developer separately approves a revised
active sub-spec and explicitly authorizes the necessary repository-guidance changes.
This section specifies the candidate target architecture, not installed capabilities.

### 10A.1. Trusted executor plugins

- The orchestration core selects tasks, context, permissions, execution mode,
  verification and budgets. It MUST NOT be an always-on LLM coordinator.
- The first registered executor is `codex_cli`; additional executors are future
  implementations of one typed `ExecutorPlugin` protocol. An explicit allowlisted
  registry is sufficient; no dynamic third-party code discovery or package marketplace
  is required. A plugin MUST NOT choose its own authorization or broaden scope.
- A `probe()` result describes *observed* executable version, supported CLI flags,
  login route, model availability, output schema/JSONL events, usage fields and
  enforceable tool/workspace restrictions. Unknown capabilities are unsupported
  until independently verified on the operator's installed version.
- An execution request carries the exact selected task, Git/manifest identity,
  input artifact or prompt, read/write/execution scopes, profile, deadline,
  per-attempt budgets and explicit mode. The result distinguishes terminal
  model output, actual workspace changes, cancellation/timeout, unknown side
  effects, and measured versus unknown usage.
- `CONTROLLED_PROPOSAL` is a structured PATCH-producing path with **proven**
  tool-free execution; until proven it remains `BLOCKED`. `ISOLATED_AGENT` is a
  separately approved, explicitly sandboxed route with no access to the target
  checkout or credentials. Model-side statements not to use tools are not a
  security boundary. A read-only worktree or `--sandbox read-only` does not
  establish a tool-free invocation. No automatic escalation between modes.
- The CLI plugin MUST NOT assume that stdin suppresses ordinary Codex instruction
  discovery, that `--ephemeral` saves tokens or provides a provider cache hit, or
  that `--json` enforces a PATCH schema. Exact input conventions, supported flags,
  structured-output controls and tool events require versioned local probes.
  The plugin must avoid duplicate `AGENTS.md` instructions when equivalence is
  verifiable, without removing required policy content from the effective context.

### 10A.2. Complexity, routing and subscription limits

- A strong architectural model proposes `complexity: LOW | NORMAL | HIGH` for
  every task in the normative `subspec.md`, with a short justification and
  independently assessed risk. Task plans must not duplicate the classification
  in front matter; current `type`, `area`, `runType` remain unchanged.
- Candidate routing: `LOW` and `NORMAL` -> `luna`, `HIGH` -> `sol`. These are
  logical **profiles**, not fixed CLI model identifiers or a promise that a model
  is available under the user's ChatGPT subscription. Concrete IDs, allowed
  reasoning effort and runtime settings are configured and probed per installation.
- Routing is deterministic, without an LLM classifier on every execution. Missing
  complexity, unavailable model or unverified subscription route yields `BLOCKED`
  (or an explicit developer policy decision), not silent substitution with a
  more expensive model. Upgrading `luna` to `sol` requires a separately declared
  bounded escalation policy and evidence of the triggering failure.
- Complexity predicts worker capability; verification intensity is additionally
  determined by **risk** (public API/contract changes, security, data migrations,
  multi-module edits and external effects). Low complexity is not low risk.

### 10A.3. Module-scoped context and sessions

- Each worker invocation loads exactly one authorized SDD task section and its
  individual plan. Its default source scope is the complete explicitly selected
  owning module; other modules contribute only `api.py` and `contract.md`.
  `FOCUSED` is a smaller opt-in selection for bounded local tasks. `MULTI_OWNER`
  requires explicit owners and per-owner read/write permissions; imports never
  confer ownership or permission to edit a dependency.
- Split the representation into a stable, content-addressed prefix (rules,
  module sources and public dependency contracts) and a task-specific suffix
  (selected task, plan, current Git identity and change scope). Preserve stable
  ordering and byte identity, and record per-file SHA-256 plus selection-policy
  version. A content cache is an optimization, **not** Git authority.
- A module context session groups sequential tasks and tracks previous manifests,
  verified task deltas and the installed provider's continuation capabilities.
  For independent/ephemeral calls, send a complete **current** authorized context;
  do not assume the model remembers files from previous invocations. A delta-only
  call requires an actually verified continuation session, explicit drift checks
  and recovery by full resynchronization when needed.
- After every verified source change, invalidate affected source blocks and public
  dependency contracts. Bind edit validation and acceptance evidence to the
  observed current Git HEAD, regardless of cache/session reuse. Model provider
  cache hits cannot be inferred from matching prompt strings alone.
- Context overflow must fail with actionable diagnostics; no silent truncation
  of task requirements or required contracts. Never optimize by dropping secrets
  policy or developer authorization checks.

### 10A.4. Adaptive non-LLM feedback and repair

- Candidate verification profiles are `FAST` (format/lint/static), `SCOPED`
  (`FAST` plus relevant unit and contract tests), and `FULL` (complete configured
  suite including applicable integration/E2E checks). Each task declares a
  minimum profile, which risk rules can raise but no plugin can lower.
- Once the repository policy is explicitly revised, execute bounded early
  checks on the candidate in a disposable or otherwise approved isolated
  environment. Test/build scripts execute repository code; read/write/network
  limitations must be reviewed. Preliminary passing checks are not canonical
  `apatch CHK` evidence. The actual applied revision still requires the
  installed `apatch` safety gates and a final clean-HEAD `CHK` before merge.
- Feedback to the worker is a short, deterministic error classification with
  relevant source/trace excerpts and references to complete protected logs.
  Never use an arbitrary 'last 20 lines' heuristic as the only diagnosis.
- Allow a small configured repair budget (initial candidate plus bounded
  corrections); each attempt is revalidated against the current source and
  declared scope. Escalation to a stronger model and additional context have
  separate explicit budgets. Persistent defects or unknown external effects
  stop at `BLOCKED`/`UNKNOWN`, never at fabricated success.
- The current MVP-01 `DEVELOP` prohibition on executing tests remains effective
  until `AGENTS.md`, the active sub-spec, individual plans and canonical check
  policies are jointly revised with explicit developer authorization.

### 10A.5. Accounting and comparison

Record plugin/version/model/profile/effort, context bytes and manifest, duration,
turns/attempts, successful fixes, static/test outcomes, reported input/output/
reasoning/cache usage and whether the value was measured, estimated or unknown.
Subscription limits must be reported separately from API monetary costs. Optimize
resources **per accepted task**, not by assuming a short prompt, subagent or cache
hit is always cheaper. Compare full-owner, focused, and continued-session
strategies on the same tasks before expanding the complexity of the runtime.

### 10A.6. Migration and authorization gates

Preserve the already committed T01-T06 public interfaces and historical `apatch`
commits. Propose narrow compatible adapters; do not rewrite old overlays or mark
incomplete tasks accepted. The pending v2 amendment in the active MVP-01 sub-spec
is a design candidate only. Activation requires: developer approval of revised
requirements, a separate explicit request to update protected `AGENTS.md`
policies, compatible validation/test expectations, and observed Codex CLI
capabilities. Until then, do not run `DEVELOP` tests, invoke unapproved workspace
agents, select unproven CLI model IDs, or create additional Git branches.

## 11. Change sets and `apatch` handoff

- **PATCH-01:** Both executors yield a normalized base-bound `ChangeSet` describing added, modified, deleted, and moved files with source identity and verifiable contents.
- **PATCH-02:** Validate edits exactly before any write: paths, content hashes, format, allowed scopes, unsafe file types, symlinks, and stale contexts. No uncontrolled fuzzy patching.
- **PATCH-03:** In agent mode inspect the actual workspace diff, including untracked, deleted, and renamed files, rather than trusting an agent summary.
- **PATCH-04:** Produce an `apatch`-compatible **incremental** ZIP with full new/modified regular files, optional `delete_paths` in reserved `.apatch/params.json`, branch and commit message metadata, and required registry metadata when verifiable. Check archive safety, byte equality, integrity, and SHA-256.
- **PATCH-05:** Respect the installed `apatch` command contract, confirmed branch state, follow-up history, failed `CHK` recovery, and developer approval. Do not blindly reapply or bypass a failed/unknown handoff.
- **PATCH-06:** Do not declare commit, push, PR, merge, sync, or scope acceptance from ZIP creation alone.

## 12. Checks, independent review, and approval

- **REV-01:** For MVP-01 `DEVELOP` tasks, write focused tests without executing or debugging them. The penultimate `UPD_DOCS` task synchronizes guides, and the final `GEN_TESTS` / `ACCEPT` task reconciles tests, runs the entire lint/type/unit/integration/architecture suite and canonical `apatch CHK`. Preserve final clean-HEAD verification and explicit publication authorization. Later stages may define different approved check boundaries.
- **REV-02:** Preserve exact commands, exit codes, bounded stdout/stderr, timeouts, environment identity, and results. Do not weaken tests or allow a model to change verification policy to obtain a pass.
- **REV-03:** Offer read-only LLM review of task changes and violations with file/line and rule evidence; retain `PASS`, `WARN`, `BLOCK`, and `INCONCLUSIVE` as distinct outcomes.
- **REV-04:** Use existing `apatch REV` and evidence mechanisms where compatible, without duplicate review or Git implementations.
- **REV-05:** At scope boundaries, package initial/final SHA, changed contracts, diff, task logs, check summaries, review findings, and unresolved issues for a strong model and developer.
- **REV-06:** Human approval is required for completion of the scope; model review is supporting evidence rather than acceptance.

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
- **SEC-02:** Protect credentials, other repositories, local system files, and remote services; agent execution and unattended tests require real isolation.
- **SEC-03:** Validate all additions, modifications, removals, renames, and protected file types; an `allowed_paths` string does not itself enforce OS access boundaries.
- **SEC-04:** Workers cannot change the orchestrator's authorization policy or `apatch` runtime config, and cannot self-approve SDD checkpoints.
- **SEC-05:** Test and build scripts can execute arbitrary repository code; schedule them only with reviewed safety policies.

## 18. CLI and configuration

- **CLI-01:** Plan operations for registering projects, listing/selecting tasks, executing one or several approved tasks, inspecting state/results, pausing/resuming, preparing review/docs packages, and scheduling jobs. Precise command spellings belong to sub-specs.
- **CLI-02:** A project registration references its local Git path, SDD documents, executor profile, applicable `apatch` launcher, and verification policy.
- **CLI-03:** Repository context config cannot weaken global security and resource limits.
- **CLI-04:** A web UI and notifications are optional later capabilities.

## 19. State machines and recovery

Maintain distinct provisional state sets:

- Job/Run: `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `INTERRUPTED`, `UNKNOWN`.
- Task: `READY`, `IN_PROGRESS`, `VALIDATING`, `REVIEW_REQUIRED`, `BLOCKED`, `ACCEPTED`.
- Scope: `READY`, `RUNNING`, `REVIEW_REQUIRED`, `HUMAN_APPROVAL_REQUIRED`, `COMPLETED`, `BLOCKED`, `PAUSED`.
- Documentation sync: `NOT_REQUIRED`, `PENDING`, `IN_PROGRESS`, `VERIFIED`, `BLOCKED`.

State transitions must be explicit and persisted around external effects. Following a crash, re-read actual `apatch STS` and relevant Git/GitHub evidence before resuming. Never blindly repeat operations with side effects.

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

1. Can the installed Codex CLI provide genuinely tool-free, structured controlled execution?
2. Is unified diff or a structured edit operation format more reliable for the selected models?
3. What exact task and task-plan metadata conventions will target projects support?
4. Which verified Git/`apatch` checkpoint advances the target SDD state?
5. What exact local commit and remote publish permissions are allowed by default?
6. What process/file/network isolation is available on the developer's operating system?
7. Which installed `apatch` commands, result files, registry, and `REV` features are stable integration points?
8. What retry, context-request, time, and token limits are appropriate?
9. What checks and review gates are required for an individual task versus the complete scope?
10. How are `api.py` and `contract.md` synchronized before dependent tasks?
11. When will documentation sync packages become available?
12. Which token/cache metrics can Codex CLI actually report under subscription authentication?
13. When may a task escalate from controlled to agent mode?
14. Does each task require independent LLM review before committing in MVP-01?
15. When and how should fresh concatenated repository snapshots be prepared for stronger-model work?

The questions above require evidence and developer decisions. Their presence in this draft is not permission to implement the unresolved feature.
