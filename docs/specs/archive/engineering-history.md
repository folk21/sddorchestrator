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
