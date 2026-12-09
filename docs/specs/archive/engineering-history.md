---
type: Decision Log
title: SDD Engineering History (Non-normative)
description: Dated design decisions and their current authoritative references.
---
# SDD Engineering History (Non-normative)

This dated record captures meaningful SDD decisions and their rationale. It is not an active requirement source, generated PATCH registry, implementation diary or replacement for Git. Current requirements live in [`../umbrella_spec_sddorchestrator.md`](../umbrella_spec_sddorchestrator.md) and the selected workstream in [`../active/task-execution-loop/`](../active/task-execution-loop/).

## 2026-11-18 — Initial task decomposition proposal

- **Scope:** `MVP-01`, `mvp-01-task-loop`.
- **Decision proposed:** Move from the original monolithic starter sub-spec to one named active workstream, with bounded task requirements and individually linked implementation plans. Task creation does not authorize implementation.
- **Rationale:** An executor must load a single task and plan, not unrelated tasks. The earlier unapproved drafts remain recoverable through Git and the generated source archives; no duplicate snapshot is needed in `archive/`.
- **Authoritative source:** [`../active/task-execution-loop/subspec.md`](../active/task-execution-loop/subspec.md).

## 2026-11-19 — Flat task pairs, concrete plans and feature traceability

- **Scope:** `MVP-01`, all `MVP01-T01`–`MVP01-T10` draft task pairs.
- **Previous proposal:** Sibling `tasks/` and `implementation_plans/` directories, plus historical copies of unapproved drafts under `archive/superseded/`.
- **Decision requested by developer:** Store `subspec.md`, `impl_plan.md`, `task_<nn>_<slug>.md`, and `task_impl_plan_<nn>_<slug>.md` together in one flat active workstream directory. Keep requirements and implementation approaches nonduplicative; make each individual plan actionable with code-level boundaries and named tests. Remove prematurely archived draft copies and obsolete active compatibility paths.
- **Feature tracking:** Use the MelliAtlas-style stable feature catalog; track concrete planned/partial/verified status and evidence separately via `feature-cross-ref.yaml` and `STATE.json`.
- **Rationale:** Reduce navigation friction, send only a selected task and its detailed plan to a coding worker, and prevent duplicate/false history or acceptance claims.
- **Authoritative sources:** [`../AGENTS.md`](../AGENTS.md), [`../active/task-execution-loop/subspec.md`](../active/task-execution-loop/subspec.md), [`../../FEATURES.md`](../../FEATURES.md).
- **Authorization:** The requirements are still DRAFT and implementation remains NOT GRANTED.

## 2026-11-19 — Approve MVP-01 and authorize T01 feasibility research

- **Scope:** `MVP-01`, `MVP01-T01` (`MVP01-T01-A01` and `MVP01-T01-A02`).
- **Decision:** Approve the MVP-01 requirements and integration scope, select T01 in `STATE.json`, and authorize only its bounded Codex CLI / `apatch` feasibility investigation. T02–T10 still require their own task/plan approvals before implementation.
- **Rationale:** Validate local CLI capabilities and the installed external handoff contract before choosing an executor or making claims about strict tool isolation. A read-only filesystem permission does not prove tool-free execution.
- **Evidence gate:** Installed-version help, sanitized local observations, and disposable isolation/recovery probes remain pending. No task or feature is accepted, and broader umbrella stages remain draft.
- **Authoritative sources:** [`../active/task-execution-loop/subspec.md`](../active/task-execution-loop/subspec.md), [`MVP01-T01`](../active/task-execution-loop/subspec.md#mvp01-t01), [`../STATE.json`](../STATE.json).

## 2026-11-20 — T01 documentary feasibility gate, pending local verification

- **Scope:** `MVP01-T01`, especially `MVP01-T01-A01` and `MVP01-T01-A02`.
- **Evidence:** Public Codex CLI reference documents structured `codex exec` output,
  JSONL events and sandbox modes; an independently supplied `apatch` source snapshot
  establishes candidate handoff and patch-history behavior. Neither proves the
  developer's installed versions or configuration.
- **Decision:** Keep strict no-tools Controlled Mode **BLOCKED**: a read-only sandbox
  does not prohibit tool use. No implicit escalation to Agent Mode is authorized.
- **Remaining gate:** Collect sanitized local executable versions and help, then run
  separately approved disposable canaries for tools, malformed output and recovery.
  T01 and all feature acceptances remain pending.
- **Authoritative decision record:**
  [`../active/task-execution-loop/task_impl_plan_01_cli_feasibility.md`](../active/task-execution-loop/task_impl_plan_01_cli_feasibility.md).

## 2026-11-20 — Normative task consolidation and deferred final verification

- **Scope:** `MVP-01`, tasks `MVP01-T01`–`MVP01-T11`, `STATE.json`, repository Markdown metadata and branch lifecycle.
- **Previous design:** Separate `task_*.md` requirement files, one `impl_plan.md`, `selectedTaskPath`, and individual task-level test execution.
- **Developer decision:** Consolidate normative task requirements and acceptance oracles in the approved `subspec.md`; retain eleven separate advisory task plans with `task_type`, `area`, `rtype` and feature IDs. Require Open Knowledge Format YAML headers for all repository Markdown. `STATE.json.selectedTaskId` identifies the normative selected task.
- **Test and Git gates:** Keep one feature branch from first task through final acceptance; later ZIPs use follow-up local commits without merging. DEVELOP tasks write tests but do not run/debug them; the penultimate task synchronizes documentation, and the final task reconciles and runs all tests and canonical `CHK` before any separately authorized publication. Source-code defects found in the final stage return to the owning CODE task on the same branch.
- **Task ID migration:** Previous draft `MVP01-T10` acceptance-suite work moved to `MVP01-T11`, with its draft acceptance IDs renamed; new `MVP01-T10` is the DOCS synchronization task. T01 remains the only currently approved, selected task; no task or feature is accepted by this reorganization.
- **Reason:** Reduce task-context duplication, prevent test-fitting during development and defer expensive verification to one evidence-based final gate, while preserving the installed `apatch` safety rules.
- **Authoritative source:** [`MVP-01 normative sub-spec`](../active/task-execution-loop/subspec.md), [`SDD guidance`](../AGENTS.md), and [`STATE.json`](../STATE.json).

Future entries should summarize meaningful decisions, not raw diffs, copied drafts, generated ZIP filenames, model conversations or routine operation logs.

## 2026-11-20 — Minimal Markdown front matter

- **Developer decision:** Limit all repository Markdown YAML headers to `type`, `title` and `description`. Keep task ID, type, area, run type and feature IDs only in the normative `subspec.md`; identify an advisory plan by its filename and task link rather than duplicate YAML fields.
- **Reason:** Avoid contradictory status and ownership copies while preserving task-to-plan validation and developer-owned checkpoint state. `STATE.json` remains unchanged.
- **Authoritative source:** [`../active/task-execution-loop/subspec.md`](../active/task-execution-loop/subspec.md) and [`../AGENTS.md`](../AGENTS.md).

## 2026-11-21 — Machine-readable task-plan execution classification

- **Developer decision:** Keep the common Markdown header minimal, but require `type`, `area` and `runType` in each task implementation plan. In task plans `type` denotes the task kind, not the general Markdown document role; the filename identifies the plan.
- **Reason:** Allow a context builder and apatch workflow planner to read task classification directly from the selected plan without parsing the normative task table for every routing decision.
- **Consistency rule:** `subspec.md` remains normative for classification and authorization. Reject mismatches rather than silently trusting one of two conflicting copies. Do not restore redundant IDs, feature lists or lifecycle-status fields in YAML.
- **Authoritative source:** [`../active/task-execution-loop/subspec.md`](../active/task-execution-loop/subspec.md) and [`../AGENTS.md`](../AGENTS.md).

## 2026-11-22 — Proposed cost-aware plugin execution design (not approved)

- **Scope:** Future revision of MVP-01 and the draft wider execution roadmap.
- **Proposal:** Keep a deterministic SDD/controller core; add a trusted Codex CLI executor plugin, architect-assigned task complexity with Luna/Sol logical profiles, reproducible module-context reuse, adaptive candidate verification and bounded repair. Preserve the existing ChangeSet and external `apatch` authority.
- **Governance:** Existing T01-T11 approval and DEVELOP test deferral remain operative. The proposal cannot become effective without explicit requirements approval and separately authorized changes to protected `AGENTS.md` rules, validators and acceptance coverage. No existing model, sandbox, cache hit or checks are asserted to be verified.
- **Sources:** [Umbrella design](../umbrella_spec_sddorchestrator.md#10a-proposed-cost-aware-plugin-oriented-execution-design-draft) and [v2 amendment](../active/task-execution-loop/subspec.md#proposed-v2-amendment-cost-aware-execution-draft-not-operative).

## 2026-11-20–22 — MVP-01 feasibility and implementation observations (historical)

**Provenance and limits:** These are dated findings from the T01, T04, T07,
T08 and T09 development handoffs, not a current source audit, approved design
change or evidence of developer acceptance. Consult the current code and the
selected [normative task](../active/task-execution-loop/subspec.md) for actual
behavior and authority. The old feasibility material was based on published
Codex documentation and separately supplied `apatch` sources, **not** a live
installed-tool or authenticated-model probe.

- **T01 / Codex (2026-11-20):** Published CLI documentation described
  `codex exec`, `--output-schema`, `--output-last-message`, JSONL events with
  `turn.completed.usage`, `--model` and `--sandbox read-only`. Model availability,
  login, structured-output and usage behavior were not verified locally.
  Read-only filesystem permissions did not establish tool-free execution;
  strict Controlled Mode was therefore **BLOCKED**, not accepted.
- **T01 / apatch source inspection:** A supplied reference archive had SHA-256
  `72429170aaa6fa1ad4b9fd33e5913ddd02fcc552321d3b10e358dbf7a482d049`.
  A separate `apatch_files.txt` snapshot identified a clean `main` at
  `962cd631cedc1add8e9ef6ea09bad7e5d9ab8d34`, generated on
  2026-11-20 17:19:53 UTC. Source inspection supported schema-v1 ZIP metadata
  without embedded `patch_sha256`, tracked `delete_paths`, registry ordering,
  `APL,BRN` sequencing, matching-branch follow-ups, and the inspected-version
  deferred-check option `disabledWithoutChk=MRG`. The STS output was human-readable,
  not a versioned machine protocol. **None** of those observations established
  compatibility with the operator's installed `apatch` or local registry.
- **T04:** At recording time, `mo_models/api.py` defined the provider-neutral
  model boundary; `codec.py` classified captured results; `codex_cli.py` refused
  to launch without proven tool-free isolation (`TOOL_FREE_ISOLATION_UNVERIFIED`).
  Live process execution and subscription-based model access remained unverified.
- **T07:** `mo_apatch` contained status parsing, guarded local follow-up and
  continuation paths plus bounded subprocess transport, but not automated
  first-branch creation or independently verified installed-tool compatibility.
  An in-memory attempt guard did not by itself survive restart; unknown external
  effects required live status reconciliation. The then-missing public
  `mo_sdd/api.py` had been restored from the T02 handoff bytes after an omitted
  snapshot section; that repair was not T02 acceptance.
- **T08:** `mo_storage` recorded SQLite run/attempt/operation state with nullable
  usage and change-path indices; `mo_artifacts` handled restricted private
  artifacts and hashes. External-operation intent started as `UNKNOWN` until
  independently confirmed. The stores were not one atomic transaction.
- **T09:** The dependency-injected `mo_orchestration` task loop and guarded
  `context export` had a recorded limit of three model calls and two additional
  context rounds. Local operations required pre-effect intent recording. No live
  Codex-backed `task run` CLI, verified initial `BRN`, completed repair/restart
  reconciliation or automatic publication was established. T09 oracles remained
  unverified in that record.

The T04 executor's **implementation sequence and test inventory** belong to
[`task_impl_plan_04_controlled_executor.md`](../active/task-execution-loop/task_impl_plan_04_controlled_executor.md),
not this history. Earlier feasibility descriptions and implementation status
must not be loaded as routine worker context or substituted for current code.

## 2026-11-22 — MVP-01 T11 local acceptance snapshot (historical)

**Source identity:** The recorded check used an earlier virtual MVP-01 source
chain beginning at `c058fba88e2b2435980315532631111f77ef0b39`, after T10
and the original T11 integration fixtures. Its 84-file `src/` plus `tests/`
content manifest had SHA-256
`f9789b1ee2d73f68890e70d179746777640a3a709eac6c46018901e0ed29f819`.
This was **not** an observed final developer-checkout HEAD; it predates later
T11 fixes, `mo_*` renaming and SDD documentation changes.

| Historical check | Recorded outcome and boundary |
| --- | --- |
| `PYTHONPATH=src python3 -B -m unittest discover -s tests -p 'test_*.py' -q` | PASS: 113 tests on disposable fixtures |
| `PYTHONPATH=src python3 -B -m pytest -p no:cacheprovider tests -q` | PASS: 113 tests, 60 subtests on the same fixtures |
| `python3 -B tools/specs/validate_docs.py` | PASS: 11 task sections and 11 plans |
| `python3 -B tools/specs/validate_state.py` | PASS: selected checkpoint remained T01 |
| `sh ./run-tests.sh` | FAIL: `No module named ruff` after the unittest and pytest phases |
| Ruff, Pyright, installed `apatch CHK`, live Codex, post-commit clean-HEAD `CHK` | NOT_RUN to completion or unavailable; not evidence of acceptance |

The recorded environment was CPython 3.13.5 / Git 2.47.3. No remote
operations were run. The oracle-to-fixture matrix reported:

| MVP-01 oracle | Historical fixture coverage and important missing evidence |
| --- | --- |
| `MVP01-A01` | Real selector/context/ChangeSet/ZIP/SQLite in `test_successful_approved_task_produces_zip`; executor was fake and no live `task run` was tested |
| `MVP01-A02` | Task/plan and allowlist isolation fixtures; actual no-tools isolation remained unproved |
| `MVP01-A03` | Rejected scope, stale base and symlinked-source fixtures; installed `apatch` ZIP parser untested |
| `MVP01-A04` | Unconfirmed APL restart/replay fixtures and local client tests; installed-tool failed-CHK recovery untested |
| `MVP01-A05` | SQLite reopen and unknown-usage fixtures; live token telemetry and process recovery untested |
| `MVP01-A06` | No remote/SDD acceptance fixtures; developer acceptance was separate and `STATE.json` unchanged |

The report treated `MVP01-T11-A01` as partially evidenced by fixtures,
`MVP01-T11-A02` as documented, and `MVP01-T11-A03` as **BLOCKED** pending a
full canonical check on the final committed feature HEAD. Those statuses
refer **only to this historical snapshot**, not to later operator-reported
successful checks. Feature acceptance, authorization and publication still
require explicit current evidence and developer decisions; the inactive v2
proposal was not part of this test snapshot. No new routine evidence file is
required to preserve a future check result.

## 2026-11-24 — Offline Codex foundation scoped release decision

- **Developer decision:** Publish the verified offline-only library foundation as
  a separately bounded deliverable rather than representing the Live Codex Pilot
  as complete. This is a scope/publication decision, not requirements approval,
  SDD task authorization, full workstream acceptance or feature acceptance.
- **Observed evidence:** The operator reported a successful post-commit canonical
  `apatch CHK` on the `feature/mvp02-codex-live-pilot-spec` branch at abbreviated
  commit `42bc44fe4d5a`. The `STS` recorded a committed, applied PATCH with
  checks passed; remote publication and sync were still pending. This check
  predates the present release-documentation change.
- **Boundary:** Refusal-only security preflight, offline JSONL classification,
  synthetic review-only handoff and regression coverage are in scope. Actual
  Codex execution, host isolation, restricted credentials/network, live canary
  and formal Live Pilot acceptance remain unverified and unauthorized.
- **Release condition:** Verify the exact new clean HEAD, rerun canonical checks
  after the release-documentation update, review the scoped result and use only
  the separately authorized `apatch` publication lifecycle. The active MVP-01
  checkpoint and `featureAcceptances` stay unchanged.
- **Normative source:** [Live Pilot draft](../active/codex-live-pilot/subspec.md#purpose-and-entry-conditions).

## 2026-11-30 — Native Codex proposal-agent direction

- **Developer decision:** Containers and virtual machines are not required for
  the MVP; protect target files by other verified means. The Live Pilot draft
  proposes native Codex with independent proposal validation. Strict tool-free
  and isolated modes retain their separate requirements.
- **Operator observations:** Codex CLI 0.171.0 on macOS Intel reported ChatGPT
  login and non-interactive JSONL/schema options. Offline OrbStack canaries
  reported resource limits, scoped read-only mounts and native Linux CLI
  startup; nested Bubblewrap failed to create a namespace (exit 1). These
  observations are not native file-protection or live transport proof.
- **Limits:** No model was invoked by these probes. Exact native file protection,
  authentication/tool policy, residual-risk acceptance, model entitlement and
  live event evidence remain open. Existing refusal-only adapters, checkpoint,
  task authorizations, acceptance and publication gates are unchanged.
- **Normative source:** [Live Pilot draft](../active/codex-live-pilot/subspec.md#candidate-operating-mode).

## 2026-11-30 — Stabilization before live execution

At baseline `b9b2de153cbf5581aeca205089a733a461d4e884`, independent review identified repository-specific selectors, source-provenance and authorization gaps, duplicated execution paths and checkpoint-bound checks. The developer approved bounded stabilization and early focused verification, suspending the existing workstreams without accepting their features. The next product objective remains one separately authorized native proposal, followed by the local lifecycle and only then batch automation. No live execution or publication was granted. The normative scope is the [stabilization sub-specification](workstreams/architecture-stabilization/subspec.md).


## 2026-12-01 — Bounded stabilization acceptance and successor selection

The developer explicitly accepted the stabilization workstream, including
STAB-S05 and STAB-S06, and selected Executor Foundation for review. The
operator reported successful checks after the acceptance-preparation ZIP
was committed. The supplied STS identified branch
`feature/native-codex-policy-20261130`, abbreviated commit `39b1c4213fb3`,
and a recorded successful check and committed phase; push, merge and sync
were pending. STS did not recheck current bytes, and the full commit SHA and
fresh clean-worktree output were not supplied. Prior virtual-source testing
reported 363 tests and 257 subtests passing; Ruff, Pyright and installed
`apatch` were not available in that verification environment.

The accepted scope covers the offline stabilization corrections and external
Kotlin fixture. Shared dispatch, continuation admission and candidate review
boundaries exist, but retry, session and evidence loops remain partly separate.
No live Codex, actual external-target local lifecycle, or product feature
acceptance is implied. The developer accepted these residual limitations.
See the [archived normative specification](workstreams/architecture-stabilization/subspec.md).

The [Executor Foundation](workstreams/executor-foundation/subspec.md) is selected
in DESIGN; its existing implementation will be reviewed rather than rebuilt.
Requirements approval, task authorization and acceptance remain separate.
The transition is a manual governance change on the existing unfinished
feature branch, not authorization to dispatch a new implementation task or
publish remotely.

## 2026-12-02 — Executor Foundation offline authorization

The developer approved EF-R01–EF-R08 and authorized MVP02-EF-T01–T05
for completion within the existing offline scope. The existing plugin,
metadata-only probe, refusal-only registry, guides and integration tests
are reused rather than rebuilt. Final clean-HEAD canonical verification
and developer acceptance remain separate. No live model invocation,
agent-mode fallback, external `apatch` operation or publication is granted.
See the [normative specification](workstreams/executor-foundation/subspec.md).

## 2026-12-02 — Accept Executor Foundation and authorize Live Codex Pilot

The developer reported passing tests and completion of commit, push and merge
for the offline Foundation. The supplied clean `main` snapshot identifies
`edeeff62f964f15640fada7246999ae5294db14c` (2026-12-02 09:29:29 UTC).
The exact final-HEAD canonical CHK transcript was not supplied; verification
is operator-reported, not independently observed. The developer explicitly
accepted the bounded offline Foundation and approved LP-R01–LP-R08,
LP-A01–LP-A06 and T01–T05 in dependency order.

The [accepted Foundation](workstreams/executor-foundation/subspec.md) is archived;
[Live Codex Pilot](../active/codex-live-pilot/subspec.md) is selected with T01
blocked pending installed-CLI and native protection evidence. The existing
refusal-only preflight, transport and registry remain in effect. Exact native
policy, residual risks, authentication, model entitlement and live invocation
are separate decisions. No individual product feature is promoted to verified,
and no new publication or automatic `apatch` authority is granted.


## 2026-12-02 — Native Codex diagnostic policy

The operator reported Codex CLI 0.171.0 on Darwin x86_64, supported exec
metadata flags, ChatGPT login and reachable provider endpoints. A native
`codex sandbox --permission-profile :read-only` canary with a temporary
CODEX_HOME completed with exit 0: reads succeeded, all six create/modify/delete
attempts across two synthetic directories were denied, marker contents were
unchanged, no new files existed and fixture cleanup completed. A prior canary
with exit 2 and no execution markers did not establish protection. The
ordinary configuration still listed MCP integrations despite an empty-table
override; a clean CODEX_HOME listed none. The operator separately authenticated
in a dedicated CODEX_HOME and reported an empty MCP list there. No raw user
paths, config contents or credentials are retained here.

The proposed native policy uses a dedicated operator-owned CODEX_HOME, explicit
feature overrides, a minimal environment and version-specific metadata
inspection. This is a candidate, not an approved effective exec policy. The
canary establishes only the tested sandbox behavior, not tool-free execution
or protection of all host paths under the actual authenticated exec command.
The production gate remains refusal-only; exact effective configuration,
model entitlement, risk acceptance, live authorization and authenticated
fresh evidence remain open. See [T01](../active/codex-live-pilot/subspec.md#mvp02-lp-t01).

## 2026-12-02 — Approve bounded synthetic native canary preparation

The developer reported the candidate metadata diagnostic successful after
PATCH 16 and explicitly approved the proposed `NATIVE_PROPOSAL_AGENT` policy,
accepted the stated residual host-read, credential, process and network risks,
and approved preparation of one synthetic canary. The exact diagnostic
transcript and local final HEAD were not supplied. The accepted preparation
limits are Codex 0.171.0, a dedicated operator-owned CODEX_HOME, read-only
sandbox, no approval escalation, one model call, 120 seconds, 65536 output
bytes, no retry, no real source disclosure and no Git or apatch mutation.

The [Live Pilot decision](../active/codex-live-pilot/subspec.md#consumed-synthetic-transport-experiment)
retains T01's blocked checkpoint. The reusable native fixture diagnostic
checks fresh metadata and harmless denied writes together; its result is not
proof of the exact authenticated exec configuration. T02's prepared synthetic
experiment is not authorized for launch until the outstanding policy, model,
usage and invocation gates are resolved. No production live execution or
feature acceptance is granted.


## 2026-12-03 — Review version-specific native configuration defaults

The operator reported that the automated native fixture check after PATCH 17
was normal; the exact reason-code transcript and current Git HEAD were not
provided. The verified virtual source remains the December 2 main snapshot
with the subsequent pilot overlays.

Inspection of the upstream [Codex 0.171.0 exec implementation](https://raw.githubusercontent.com/openai/codex/rust-v0.171.0/codex-rs/exec/src/lib.rs)
identified a configuration rebuild when the effective reviewer is AutoReview.
The candidate shared overrides now explicitly select the user reviewer,
OpenAI provider and ChatGPT authentication method, in addition to the existing
approval and tool restrictions. These are requested controls, not observations
of the installed effective exec configuration. Managed requirements still
need independent review; no model entitlement, live invocation permission,
or production eligibility follows from this source review. The current T01
checkpoint remains blocked. See the [T01 plan](../active/codex-live-pilot/task_impl_plan_01_security_feasibility.md).


## 2026-12-04 — Authorize one synthetic transport experiment

The operator supplied a matching launch-review result and a catalog containing
`gpt-6.2-sol` after the doctor/catalog corrections. The developer approved
one invocation of that exact model, with fixed synthetic input, the previously
accepted native residual risks, and retrospective 32768/2048 token budgets.
The developer accepted the limited pre-launch entitlement/effective exec
attestation exception for this experiment only. See the normative
[Live Pilot decision](../active/codex-live-pilot/subspec.md).
No real model invocation result or production policy attestation was observed.
The T01 production checkpoint remains blocked, and no source disclosure,
proposal handoff, Git/apatch mutation or acceptance is authorized.


## 2026-12-09 — Reconcile the first synthetic attempt and align delivery

The clean snapshot generated at 12:11:59 UTC identifies source commit
`9611aa0d73b1f6e72767df988ec43dca80c88f68` on
`feature/synthetic-live-canary-20261204`. This is the alignment baseline, not
proof of the exact invocation HEAD or canonical CHK on that HEAD. The December 7
operator-reported result of the previously authorized one-shot experiment was:

| Evidence | Observed or reported value |
| --- | --- |
| Launch review | `PILOT_LAUNCH_REVIEW_MATCHED` |
| Selected model | `gpt-6.2-sol` |
| Candidate CLI version | `0.171.0` (previously observed, not independently re-probed here) |
| Installation stat fingerprint | `8ee49bb3c61322fd9a274fe8a4c8a32786c66e5eaa143d4ad60747b2c34d8fc8` |
| Candidate argv-template SHA-256 | `096ee23a3553851c6d74d20ce400aba05fd820cc0a22de69dae45765e1d9b714` |
| Observation | `FAILED / PILOT_USAGE_INVALID`, four events, terminal event null |
| Usage | Unknown; input, output and cached counts null |
| Raw stream, duration, byte counts, exact invocation HEAD | Not supplied |

The existing parser reaches this usage error while processing `turn.completed`
after its process checks, but the original usage object is unavailable. An
extended-field mismatch is a hypothesis, not a reproduced cause. The proposed
usage compatibility correction is absent from the new baseline; re-evaluate it
against the actual versioned protocol during T02 rather than reapply an old
archive. No successful final reply or effective exec attestation is inferred.

The consumed December 4 exception was restricted to Codex 0.171.0 on macOS,
operator-approved dedicated CODEX_HOME, fixed synthetic input/schema, one exec
attempt for `gpt-6.2-sol`, read-only native sandbox, never-approve policy and
explicit integration restrictions. Bounds were 120 seconds, 65536 combined
output bytes, 128 events of 8192 bytes each, 1048576 sampled workspace bytes,
and retrospective input/output limits of 32768/2048 tokens. It required fresh
matching diagnostic and fixture observations, unchanged fixture/schema and
installation/home identity, exact reply, valid usage, no reported tool events
and confirmed cleanup. No real task, source disclosure, Git/apatch operation,
proposal or ZIP was permitted. It was a narrow pre-launch entitlement and
effective exec attestation exception, not a general policy change. Preserve the
one-shot receipt; no retry or additional invocation was authorized. Receipt
presence and provider-internal request count were not independently verified.

The developer approved the alignment amendment, the root engineering-guidance
additions and manual offline implementation of three new tasks within the
existing Live Pilot. The December 9 review found local executor complexity,
missing positive native evidence, stale documentation and incomplete external
apatch generalization; the developer additionally identified semantic literals,
parser readability and project-specific inspection configuration. Retain the
existing twelve-module architecture and shared lifecycle; defer universal
apatch application, storage redesign and optimization until the review-only
vertical slice. The governance increment establishes the finite native decision
boundary; it does not establish enforcement or accept T01. See the current
[normative workstream](../active/codex-live-pilot/subspec.md). No feature
acceptance, live dispatch or publication is granted.
