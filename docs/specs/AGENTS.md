---
type: Development Guide
title: Specification Engineering Guidance
description: Normative task ownership, metadata, branch lifecycle, deferred tests and SDD acceptance policy.
---
# Specification Engineering Guidance

These rules govern `docs/specs/` and extend the [repository guidance](../../AGENTS.md).
The [SDD index](README.md) is navigational; workstream `subspec.md` is the normative source for detailed requirements and task acceptance.

## Authority and active workstream

- The [umbrella specification](umbrella_spec_sddorchestrator.md) owns cross-project requirements and roadmap. Each selected `docs/specs/active/<scope>/subspec.md` owns its entire workstream's requirements, task sequence, dependencies, stable IDs and acceptance oracles. The umbrella is not itself an implementation authorization.
- An active workstream has one normative `subspec.md` and exactly one adjacent, **advisory** `task_impl_plan_<nn>_<slug>.md` for each task. Do **not** create `task_<nn>_*.md`, `impl_plan.md`, nested `tasks/`, nested `implementation_plans/`, or duplicated normative documents. Keep each task section in `subspec.md` and its matching advisory plan in the same directory.
- A task section defines **WHAT** and owns the task ID, `type`, `area`, `rtype`, dependencies, required behavior, safety rules and independently verifiable acceptance oracles. Its plan defines **HOW** through source paths, proposed edits, typed boundaries, algorithms, fixtures and concrete procedures. The plan links to the task heading and cannot add normative scope.
- Only the developer may approve requirements, authorize task execution or accept outcomes. These are separate decisions. A task pointer, ZIP, commit, model verdict, passing check or proposed plan proves none of them. Preserve approved T01 feasibility authorization; T02 onward remains draft until separately authorized.
- Send the worker **one selected task section plus its matching plan**, applicable `AGENTS.md`, relevant module public APIs/contracts and the minimum verified implementation source. Do not routinely load all tasks, sibling plans, old archives or unrelated modules.

## Specification layers: WHAT versus HOW

Use **one authoritative level for each kind of information**. The document
layers form a one-way refinement, not three copies of the same requirements:

| Layer | Owns | Must not contain |
| --- | --- | --- |
| [Umbrella specification](umbrella_spec_sddorchestrator.md) | Product purpose, broad capabilities, cross-project invariants, roadmap, high-level risks and unresolved product decisions | Per-task requirements or acceptance oracles, concrete task status, exact file lists, implementation algorithms, code sketches, or copied active sub-spec rules |
| Workstream `subspec.md` | **Normative WHAT:** bounded outcomes, detailed testable requirements, constraints, permissions, dependencies, task IDs and classifications, lifecycle/approval gates, acceptance oracles and scope exclusions | Proposed code/DTO/SQL shapes, files-to-create instructions, step-by-step algorithms, test fixtures or implementation sequencing |
| `task_impl_plan_<nn>_<slug>.md` | **Advisory HOW:** files and modules to inspect/create/change, API/DTO/SQL sketches, data flow, algorithm, dependency integration, failure handling, test names/fixtures and execution/evidence collection procedure | Independent requirements, duplicated acceptance criteria/status, new permissions or policy, invented quality gates, repeated normative verification rules |

The `subspec.md` task section is the sole authority for the task's identity,
acceptance and authorization. A plan **links to that section** and may cite its
requirement/oracle IDs for test traceability, but must not redefine or paraphrase
normative rules as a second specification. Only the permitted `type`, `area`,
`runType` classification is repeated in task-plan front matter because the
validator explicitly compares it with the normative task. Code examples and
proposed structures in plans remain technical options until accepted through
the normal source-contract process.

When review finds a requirement, limitation, permission rule, acceptance gate
or product decision stated only in a plan, **move it to the owning sub-spec**
before implementing it. When an umbrella section repeats workstream-specific
details, retain the broad product direction there and link to the sub-spec.
If two documents conflict, preserve the normative source, flag the discrepancy
and obtain explicit developer approval for any semantic change; editorial
refactoring must not silently change approved scope, statuses or acceptance.

Do **not** create standalone implementation, acceptance or per-task evidence
files by default. A task plan specifies **how to collect** verification evidence;
its normal output is a concise operator-facing result with actual commands,
versions, Git/source identity, outcomes and unresolved gates. Preserve raw logs,
patch histories and routine status in their existing tooling or Git records,
not duplicated Markdown. Do not convert task plans into progress journals.

Use the existing [engineering history](archive/engineering-history.md) only
for durable decisions, exceptional capability findings or historical acceptance
snapshots that would otherwise be lost. Summarize them with source identity,
date and limitations, without copying requirements, schemas, algorithms,
test inventories or ordinary check logs. Create a separate evidence document
**only when explicitly requested by the developer or required as a named
artifact by an approved specification**, explaining its unique purpose;
otherwise an acceptance summary need not be another repository file.
Archived evidence is not part of routine worker context and cannot authorize
implementation or establish acceptance.

## Task classification and document metadata

- All repository `*.md` begins with `type`, `title`, `description`; only `task_impl_plan_*.md` adds `area` and `runType`. In a task plan, `type` is the task type (`GEN_CODE`, `UPD_DOCS`, `GEN_TESTS`); the task-plan document role is established by the filename. In other Markdown files `type` remains the document kind. `title` must match the first H1. Do not add task IDs, parent, status or feature IDs to front matter. Write all repository files and code/configuration comments in English.
- File location identifies task-plan document roles. The umbrella and active sub-spec record approvals and status in their bodies; `STATE.json` owns the selected processing checkpoint. The normative `subspec.md` owns task IDs, classification, dependencies, feature IDs and links to each advisory plan. Plan identity derives from its `task_impl_plan_<nn>_<slug>.md` filename and the corresponding link in `subspec.md`. Repeat only `type`, `area`, `runType` in plan front matter for efficient executor/context routing, and reject any mismatch with `subspec.md`.
- Each task declares exactly one `type`, `area` and `runType` in its plan header; equivalent normative values use `type`, `area` and `rtype` in the `subspec.md` task table and section. Valid triples are `GEN_CODE/CODE/DEVELOP`, `UPD_DOCS/DOCS/DEVELOP`, and `GEN_TESTS/E2E_TESTS/ACCEPT`. `DEVELOP` defers test execution for MVP-01; separately authorized batch per-task checks are governed below. `ACCEPT` identifies the final acceptance-test task. This metadata guides context and proposed `apatch` parameters but **never** grants tool privileges, authorization or permission to merge.
- `CODE` owns application/CLI modules, their `api.py` and `contract.md`, and focused unit/regression test creation. `DOCS` owns current human/developer guides, indexes and feature navigation, not module contracts or implementation. `E2E_TESTS` owns integration/E2E test code, test verification and final canonical checks. A failure cannot authorize editing a second area's files; reopen the corresponding task.
- Task-plan filenames and links must match the normative task table and sections in `subspec.md`; the task sections own their feature IDs. Use only feature IDs declared in [FEATURES.md](../FEATURES.md) and tracked by [feature-cross-ref.yaml](feature-cross-ref.yaml). Task classification or plan existence does not imply implementation or developer acceptance.

## Selected checkpoint and workstream state

- [`STATE.json`](STATE.json) is a Git-tracked **processing pointer**, not `.apatch` runtime state. `mode: SINGLE` selects one active workstream; its `specPath` points to canonical `active/<scope>/subspec.md`. the optional `selectedTaskId` identifies exactly one normative task section and its advisory plan through the sub-spec task table and plan filename. **No `selectedTaskPath` is used.**
- Preserve the selected `MVP01-T01` and phase `READY_FOR_IMPLEMENTATION` until the developer directs a state transition. The existing T01 tool-isolation blocker is a capability gate, not permission to mark other tasks or the whole workstream accepted.
- Valid phases: `DESIGN`, `READY_FOR_IMPLEMENTATION`, `READY_FOR_REVIEW`, `AWAITING_DEVELOPER_DECISION`, `BLOCKED`, `PAUSED`, `ON_HOLD`. There is no implicit `DONE`. `featureAcceptances` requires explicit developer evidence; do not infer it from tests.
- Validate state schema, actual task-heading/plan linkage, metadata, relative paths and feature references when changing SDD documents. Use `python3 tools/specs/validate_docs.py` and `python3 tools/specs/validate_state.py` for read-only structural checks; the canonical test suite remains deferred until the final task. Missing or contradictory source evidence is a blocker, not a license to invent completion.

## Branch lifecycle: one workstream, one feature branch

1. The **first** workstream task starts from a clean synchronized base and uses the new ZIP with `APL,BRN` to create a named `feature/...` branch. If that branch already exists and the first task is committed, **reuse** it; do not issue a second `BRN`.
2. Each later task and correction uses a **new** incremental ZIP and `followup=true` on the same verified unfinished feature branch, without `BRN` and without merging into `main`. Each successfully applied task may be locally committed; the next task's ZIP is based on the preceding committed/current virtual image. Do not infer local branch status from a proposed ZIP.
3. For `rtype: DEVELOP` in the existing MVP-01 workstream, tests are **written but neither executed nor debugged**. Do not run pytest, unittest, `run-tests.sh` or canonical `CHK` as a routine MVP-01 development step. `FMT` is permitted as source formatting; it is not test verification. A local unchecked commit is allowed only if the **installed** `apatch` supports an explicit deferred-check policy (for example LOOSE `disabledWithoutChk=MRG`); never disable or weaken required final merge verification and never bypass gates using raw Git commands.
4. The **penultimate** task is `UPD_DOCS/DOCS`; it synchronizes documentation against observed code and contracts, without executing tests. The **last** is `GEN_TESTS/E2E_TESTS` with `rtype: ACCEPT`: reconcile all previously written tests, make narrowly justified test refactors, add missing E2E/integration tests, run focused and complete suites plus canonical `CHK`, and record precise result evidence.
5. If final verification fails, preserve failures and **return to the owning GEN_CODE task** via another follow-up ZIP on the same branch; do not change correct expectations to fit bugs. Repeat affected docs and the final full checks after any correction. A failed `CHK` resumes only after verifying actual `STS` state; never blindly replay `APL`.
6. Push, PR, merge and sync are separately developer-authorized **only after** the final task's checks pass on the exact final clean feature HEAD, including a post-commit `CHK` required for previously unchecked commits. This policy is not a remote-publishing instruction. No merge at a development-task boundary.

## Separately authorized batch workstreams

- The Batch SDD Task Implementation requirements and `MVP02-BT-T01` are developer-approved for preparation and read-only metadata/eligibility implementation. Other batch tasks are not authorized by that approval; the active MVP-01 checkpoint remains unchanged until a separately controlled transition.
- Batch runs must use an independently approved authorization envelope for exact repository/workstream, source identity, task IDs, operations and budgets. A successful commit or `apatch CHK` records operational evidence, not a task acceptance decision.
- Per-task `FMT`/`CHK` is permissible only for an activated batch workstream with explicitly granted local operations. Never silently waive the final post-commit clean-HEAD `CHK`, enable remote actions, replay an uncertain `APL`, or write `STATE.json` from the model or an uncommitted post-operation side effect.

## Implementation preparation and independent boundaries

- Verify `AGENTS.md` rules, owning spec and selected plan before editing. Inspect only affected implementation modules; dependencies are read via public `api.py` and `contract.md` and must remain acyclic.
- Draft advisory plans with concrete file ownership, typed API/data sketches where relevant, named unit/boundary/security/recovery tests and comments explaining expected assertions. For uncertain Codex and `apatch` flags, keep proposals conditional until verified; distinguish a harmless feasibility probe from running the project's tests.
- Separate task-read allowance, candidate edit allowance and tool privileges. Model output and external ZIPs are untrusted. The model must not silently escalate to Agent Mode, access secrets, create branches, or perform external Git publication.
- Preserve accurate local failure evidence with bounded logs. Keep private credentials, source dumps and prompts out of ordinary logs. Do not claim tests passed merely because they were written.

## Documentation, feature traceability and archive

- Keep [FEATURES.md](../FEATURES.md) a concise stable ID catalog. `feature-cross-ref.yaml` owns planned/partial/verified traceability with verified code/test paths. `STATE.json` owns separately approved feature acceptance. No task metadata field automatically promotes feature status.
- Keep root `README.md` an entry point; `docs/INSTALLATION.md`, `docs/APATCH.md` and `docs/TESTS.md` are current practical references. Do not turn them into changelogs or paste large specs. Maintain module `contract.md` in its originating `GEN_CODE` task, never as part of `UPD_DOCS`.
- `docs/specs/archive/engineering-history.md` captures concise dated design decisions, not routine patches or duplicate drafts. Unselected new work may live in `docs/specs/planned/`; archive a full accepted workstream only after explicit developer confirmation, under `archive/workstreams/<scope>/`, with its normative spec and all plans. Do not create premature `superseded/` snapshots. Repair relative links and feature mappings on an approved move.
- Broad umbrella scope remains draft outside explicitly approved MVP-01. Do not implement roadmap items or expand the target project's `apatch` permissions without developer approval.
