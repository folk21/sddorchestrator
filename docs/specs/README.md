---
type: Specification Index
title: SDD Orchestrator — Specification Index
description: Active workstream, roadmap, checkpoint and archive navigation.
---
# SDD Orchestrator — Specification Index

## Authority and current status

- [Umbrella specification](umbrella_spec_sddorchestrator.md): **DRAFT** broader roadmap; `MVP-01` is separately approved.
- [Checkpoint](STATE.json): `mvp-01-task-loop`, phase `READY_FOR_IMPLEMENTATION`, selected `MVP01-T01`, no accepted features.
- [Feature catalog](../FEATURES.md): stable capability IDs and brief descriptions, following the MelliAtlas pattern.
- [Feature cross-reference](feature-cross-ref.yaml): traceability for features in the active sub-spec (planned, partial or developer-verified), not a substitute for acceptance.
- [SDD guidance](AGENTS.md): authoritative layout, task/plan responsibility, feature traceability, approval and archive rules.

**MVP-01 requirements approval:** APPROVED on 2026-11-19. **Implementation authorization:** GRANTED for selected `MVP01-T01` feasibility research only. **Acceptance:** PENDING.

## Active workstream

The only active sub-spec is [`MVP-01 — Single Task Execution Loop`](active/task-execution-loop/subspec.md) containing the [normative task index](active/task-execution-loop/subspec.md#task-boundaries) and eleven individual advisory plans.

The flat directory holds **one** normative `subspec.md` and one `task_impl_plan_<nn>_<slug>.md` per task, without separate `task_*.md` or an aggregate implementation plan. Each advisory plan exposes `type`, `area` and `runType` in its YAML header for deterministic task routing; the structural validator requires them to agree with the normative task table. The [task table](active/task-execution-loop/subspec.md#task-boundaries) maps eleven stable task IDs to types, areas, advisory plans and dependencies. Load only the selected task section and its individual plan as worker context.

`STATE.json.selectedTaskId: MVP01-T01` selects [the T01 task section](active/task-execution-loop/subspec.md#mvp01-t01) and its [advisory plan](active/task-execution-loop/task_impl_plan_01_cli_feasibility.md). T02–T11 remain DRAFT and unauthorized **in the normative specification**;
source modules through the T09 design have been authored as unaccepted partial
implementations. The committed code and the developer-controlled checkpoint are
separate evidence channels. Selecting a task does not itself establish
completion, authorization or acceptance.

**One-branch rule:** the first task creates the feature branch, all later tasks use incremental `followup=true` without merge. `DEVELOP` writes tests but does not execute or debug them. The penultimate T10 synchronizes DOCS; the final T11 reconciles tests, runs all checks and gates any later authorized publication. If checks fail, return to the owning task on the same branch, then repeat final verification.

## Proposed execution design revision (not operative)

The [umbrella plugin/cost-aware proposal](umbrella_spec_sddorchestrator.md#10a-proposed-cost-aware-plugin-oriented-execution-design-draft)
and [MVP-01 v2 amendment](active/task-execution-loop/subspec.md#proposed-v2-amendment-cost-aware-execution-draft-not-operative)
describe a **draft**, not an update to the approved task/check policy. Candidate
requirements cover trusted Codex CLI plugins, Luna/Sol profile routing, reusable
module context sessions, bounded repairs and risk-aware FAST/SCOPED/FULL checks.
Nine affected advisory task plans contain matching future technical notes.
The v2 amendment remains inactive. Some shared features have partial offline
implementations from separately scoped work; those do not activate or accept
the proposed v2 workflow. See the [current CLI boundary](../../README.md#available-cli-workflow).

Activation requires a separate developer requirements decision and an **explicit
request to change** protected root/spec `AGENTS.md` guidance, affected validators,
and acceptance tests. In particular, the present `DEVELOP` test-deferral rule
continues to apply. Existing T01-T06 code and local Git history are preserved;
there is no automatic switch to agent mode, Codex model entitlement or push.

## Planned executor foundation (draft only)

[**MVP-02 — Executor Foundation**](planned/executor-foundation/subspec.md) is a
separate, unselected **DRAFT** focused on `ExecutorPlugin`, installation/capability
evidence and fail-closed selection. It contains five draft task sections and matching
advisory plans. T01–T03 have candidate library implementations (typed API,
metadata-only Codex discovery and refusal-only registry), but the task index
is not selected or authorized and no live executor is enabled. T04 documentation
is a candidate update; T05 acceptance checks remain a proposed final stage. The existing `MVP-01 v2`
amendment remains a candidate, not silently replaced by this draft.

The active MVP-01 checkpoint and all authorization/acceptance statuses are
unchanged. Before this future workstream can be selected, its requirements
must be approved separately and its task/plan validation, activation gates and
traceability reconciled. The current `feature-cross-ref.yaml` schema does not
accept `planned/` spec paths, so no feature status or owner is promoted here.

## Planned live Codex pilot (draft only)

[**MVP-02 — Live Codex Pilot**](planned/codex-live-pilot/subspec.md) is an
unselected **DRAFT** for a first bounded Codex invocation through an
private native CLI workspace with verified file protection and explicit residual-risk approval. It defines candidate security,
transport, authorization and review-only handoff requirements, with five
draft task sections and five matching advisory plans. These documents do
not authorize Agent Mode, claim tool-free Controlled Mode, activate a CLI
task run, or change the current checkpoint.

The developer chose to publish the independently checked **offline
foundation only** as a scoped deliverable, subject to checks on its final
release HEAD and the separate `apatch` publication lifecycle. The
[scope boundary](planned/codex-live-pilot/subspec.md#scoped-offline-foundation-release-decision-2026-11-24)
keeps the full Live Pilot in `DRAFT`; this does not select or accept an SDD
workstream, activate a live runner or promote any feature status.

The pilot still requires a separate developer acceptance decision for its
Executor Foundation predecessor, verified branch/SDD transition, approval of
the native protection policy and residual risks, and explicit live-execution authorization. A successful
manual Codex smoke test or final Python checks do not satisfy those gates.

## Approved batch SDD task implementation (not selected)

[**MVP-02 — Batch SDD Task Implementation**](planned/batch-task-implementation/subspec.md)
is an unselected approved design with ten tasks and individual plans. T01–T08
provide the offline library foundation and guarded CLI; T09 synchronizes
operator documentation. Their individual implementation grants do not activate
batch execution or accept features. T10 is authorized for offline acceptance-test implementation and verification;
formal acceptance and live canaries remain separate decisions. See the [batch CLI guide](../INSTALLATION.md#batch-cli-offline),
[recovery guidance](../APATCH.md#batch-planning-and-recovery) and
[regression inventory](../TESTS.md#batch-foundation-regression-inventory-not-accepted).

The installed launcher supports preview and read-only status but refuses live
run requests. The active MVP-01 checkpoint and all acceptance records are
unchanged. Executor Foundation and Live Codex Pilot capability gates remain
independent; per-task batch verification requires an activated workstream and
explicit operation authorization. Planned spec paths are not supported by the
current feature cross-reference schema, so existing partial code/test mappings
do not establish batch activation or formal feature acceptance.

## History and archive

[`archive/engineering-history.md`](archive/engineering-history.md) records durable design decisions and the historical MVP-01 implementation/T11 verification snapshots. It is not a current acceptance report or part of routine worker context; Git and the installed check tools own exact revisions and check results. No superseded draft snapshot is created by default. After explicit developer acceptance, retired workstream documentation may move together under `archive/workstreams/<scope-name>/`; the task/plan pairs remain flat.

Archived material is not normative and is not the default context for coding tasks. Old `active/subspecs/` compatibility documents and the global `active/tasks/` placeholder are obsolete and should be removed when their tracked status has been confirmed.

## Checkpoint and acceptance

A generated document, passing check, ZIP, model response or Git commit does not approve requirements, authorize implementation or establish acceptance. Validate [state schema](state.schema.json), [cross-reference schema](feature-cross-ref.schema.json), feature IDs and file links before recording a checkpoint.

## Structural validation

`python3 tools/specs/validate_docs.py` checks Markdown front matter, the single
normative task list and normative task-to-plan links. `python3 tools/specs/validate_state.py`
validates the developer checkpoint and selected task. These read-only structural
checks do not substitute for application tests or canonical `apatch CHK`; the
complete test suite is deferred until MVP01-T11 for the active MVP-01 workstream.
Batch-specific checks and final acceptance follow the separate batch policy.
