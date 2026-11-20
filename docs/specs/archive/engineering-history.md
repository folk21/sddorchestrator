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
- **Authoritative sources:** [`../active/task-execution-loop/subspec.md`](../active/task-execution-loop/subspec.md), [`../active/task-execution-loop/task_01_cli_feasibility.md`](../active/task-execution-loop/task_01_cli_feasibility.md), [`../STATE.json`](../STATE.json).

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
  [`../active/task-execution-loop/impl_plan.md`](../active/task-execution-loop/impl_plan.md).

Future entries should summarize meaningful decisions, not raw diffs, copied drafts, generated ZIP filenames, model conversations or routine operation logs.
