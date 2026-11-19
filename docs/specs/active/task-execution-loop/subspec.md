# MVP-01 — Single Task Execution Loop (Approved Sub-specification)

- **Stage:** `MVP-01`.
- **Workstream:** `mvp-01-task-loop`.
- **Status:** APPROVED on 2026-11-19 for bounded implementation.
- **Requirements approval:** APPROVED.
- **Implementation authorization:** GRANTED for selected `MVP01-T01` only; subsequent tasks require explicit selection and approval.
- **Acceptance:** PENDING; no feature or task accepted.
- **Umbrella:** [Product specification](../../umbrella_spec_sddorchestrator.md).
- **Integration plan:** [Workstream implementation plan](impl_plan.md).
- **Task index:** [Task decomposition](#task-decomposition).

## Outcome and constraints

Deliver the first verifiable local vertical slice: choose **one** developer-authorized SDD task and its individual implementation plan from a Git repository; build scoped context; invoke a confirmed CLI model route; validate resulting changes against the same base; prepare an `apatch` ZIP; run authorized local checks; and persist truthful evidence, status, and bounded correction attempts. The initial scaffold's `doctor` command is not this result.

The initial CLI route is Codex CLI using the user's existing ChatGPT login; **no direct OpenAI API, homemade OAuth gateway, or mandatory LiteLLM**. A strict no-tools Controlled Mode is only eligible if a local feasibility check actually proves it. Agent Mode and multi-project execution are future stages, not fallback privileges for this sub-spec.

## Normative requirements

- **MVP01-R01 — Source and authorization:** Parse the selected canonical workstream, task, matching plan, dependencies, read/change scope, and state. Reject absent or unapproved selections; never send unrelated task plans to the worker.
- **MVP01-R02 — Context:** Build a minimal, bounded prompt from allowed task plan references, `AGENTS.md`, relevant `api.py`/`contract.md`, implementation and tests; support a policy-checked, bounded `NEEDS_CONTEXT` path when the chosen CLI route permits it.
- **MVP01-R03 — Model boundary:** Establish exactly what the installed Codex CLI can do with structured output, filesystem/tool isolation, usage reports, and subscription access. Mark strict controlled mode unsupported if it cannot be enforced; do not substitute a privileged agent unnoticed.
- **MVP01-R04 — Change integrity:** Normalize additions/changes/deletions with verified base identity. Reject stale hunks, unsafe files, traversal, symlinks, wrong scope, protected metadata, and ambiguous edits without silent fuzzy application.
- **MVP01-R05 — `apatch` handoff:** Generate the installed tool's actual accepted incremental ZIP layout including full changed-file bytes and reserved `params.json`; use verified metadata and deletion semantics, never invent patch history, branch, or Git SHA.
- **MVP01-R06 — Verification and recovery:** Invoke only approved local `apatch`/check operations. Distinguish `APL`, `BRN`, `FMT`, `CHK`, `STS`, and corrections; inspect actual state after errors and never blindly replay an already-applied ZIP or auto-publish remotely.
- **MVP01-R07 — Durable evidence:** Persist task/run/attempt state in SQLite; record bounded structured events, process outcomes, hashes, check results and available model usage as measured/estimated/unknown. Keep a basic change journal for later documentation review.
- **MVP01-R08 — Operator interface:** Provide CLI entrypoints for choosing/starting an eligible task and inspecting errors/results, with interruption-safe resume or explicit `BLOCKED`/`UNKNOWN` outcomes. Task/sub-spec acceptance and SDD checkpoint updates remain separately authorized.

## Acceptance oracles

- **MVP01-A01 — Demonstrated success:** On an intentionally small isolated Git fixture with a real approved task, an allowed executor produces a reviewed change set and a structurally valid `apatch` handoff, and the CLI reports actual results and version identities.
- **MVP01-A02 — Context isolation:** Exactly one task and its individual plan are selected; denied paths, excess context and an unauthorized task fail closed. Absent strict tool isolation is reported as a blocker.
- **MVP01-A03 — Rejected edits:** An altered base, invalid ZIP member, symlink/deletion attempt, unrelated path, or invalid diff cannot mark the run successful or alter protected files.
- **MVP01-A04 — Failed checks and replay:** A failing canonical check or interrupted `apatch` step remains inspectable, and retry does not reapply confirmed side-effecting stages.
- **MVP01-A05 — Durable reporting:** The task, attempt, baseline, run status, available usage, error type, patch identity and evidence can be inspected after a process restart.
- **MVP01-A06 — Permission and acceptance gates:** No implicit remote push/PR/merge, no implicit Agent Mode escalation, no fabricated acceptance, and no SDD checkpoint advancement from an unverified model response.

These are approved acceptance criteria, **not completed outcomes**. Each task plan lists narrower test evidence. Verification and final developer acceptance must be established separately.

## Task decomposition

| ID | Task requirements | Individual implementation plan | Depends on |
| --- | --- | --- | --- |
| MVP01-T01 | [CLI and handoff feasibility](task_01_cli_feasibility.md) | [Plan](task_impl_plan_01_cli_feasibility.md) | None |
| MVP01-T02 | [SDD task discovery](task_02_sdd_discovery.md) | [Plan](task_impl_plan_02_sdd_discovery.md) | T01 |
| MVP01-T03 | [Bounded context assembly](task_03_context_builder.md) | [Plan](task_impl_plan_03_context_builder.md) | T02 |
| MVP01-T04 | [Controlled Codex execution](task_04_controlled_executor.md) | [Plan](task_impl_plan_04_controlled_executor.md) | T01, T03 |
| MVP01-T05 | [ChangeSet and edit validation](task_05_change_validation.md) | [Plan](task_impl_plan_05_change_validation.md) | T01 |
| MVP01-T06 | [`apatch` ZIP producer](task_06_zip_handoff.md) | [Plan](task_impl_plan_06_zip_handoff.md) | T01, T05 |
| MVP01-T07 | [Local `apatch` lifecycle](task_07_apatch_recovery.md) | [Plan](task_impl_plan_07_apatch_recovery.md) | T01, T06 |
| MVP01-T08 | [Durable state and evidence](task_08_durable_evidence.md) | [Plan](task_impl_plan_08_durable_evidence.md) | T02 |
| MVP01-T09 | [Task loop and CLI control](task_09_task_loop.md) | [Plan](task_impl_plan_09_task_loop.md) | T02–T08 |
| MVP01-T10 | [Acceptance integration suite](task_10_acceptance_suite.md) | [Plan](task_impl_plan_10_acceptance_suite.md) | T09 |

Dependencies identify prerequisites for implementation, not permission to begin. `MVP01-T01` and its plan are approved and selected in `STATE.json` for feasibility research; `MVP01-T02`–`MVP01-T10` remain draft, unselected and unauthorized. No task is completed or accepted.

## Out of scope

Full Agent Mode, multiple simultaneous projects, unattended remote Git publication, independent overnight review, UI/E2E scheduling, full documentation rewrites, RAG/embeddings, dashboard, direct LLM API access, and a generalized provider marketplace are excluded.

## Decision gates before implementation

1. Verify the actual installed Codex CLI and `apatch` behavior; record findings before settling an executor command, patch response format, or registry policy.
2. This sub-spec and the `MVP01-T01` task/plan are approved; separately approve each later task and its plan before implementation. The task index does not authorize unselected tasks.
3. Agree on how local successful verification relates to the target repository's SDD state and optional local commit; no automatic remote publication by default.
