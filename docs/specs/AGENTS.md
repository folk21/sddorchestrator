# Specification Engineering Guidance

Extends `../../AGENTS.md`. These rules govern SDD documents, not chat response formatting.

## Authority, scope, and approval

- The umbrella specification is the product roadmap; it does not authorize implementation of future stages. Only a developer-selected and explicitly approved sub-spec and task may be implemented.
- Keep **requirements approval**, **implementation authorization**, **verification**, and **developer acceptance** separate. A draft, generated ZIP, green tests, Git commit, or LLM review is not approval or acceptance.
- Use English for every repository specification, plan, history entry, and related README. Use stable requirement, task, and acceptance IDs; define observable outcomes, negative cases, and scope exclusions.
- Developer approval is required to relax or materially change approved requirements, security gates, public contracts, external access policy, or runtime dependencies.

## Active sub-spec directory convention

- Each active sub-spec occupies exactly one descriptive, short, lowercase kebab-case directory: `docs/specs/active/<scope-name>/` (for example, `active/task-execution-loop/`). Avoid parallel normative copies in `active/subspecs/` or `active/tasks/`.
- Required active files: `subspec.md` for normative requirements and acceptance criteria; `implementation_plan.md` for the concise current cross-task integration design, dependencies, selected-task pointer (if any), and verification strategy.
- Put every task in `tasks/task-<nn>-<slug>.md` and its *individual* corresponding implementation plan in `implementation_plans/task-<nn>-<slug>.md` under that same sub-spec directory. IDs and stems must match one-to-one. A task requirement file is not an implementation plan.
- Task requirements own the bounded behavior, linked sub-spec requirement IDs, acceptance oracles, non-goals, dependencies, and authorization status. Task plans own proposed affected modules and exact files, public contract/integration design, context/read/change boundaries, tests, evidence, and execution assumptions. Do not duplicate normative sub-spec text in every task.
- The approved sub-spec/task set may be decomposed into independently testable task pairs in advance for planning. **Creation of all draft task pairs does not select or authorize any task.** Add plans only for the current selected sub-spec, not speculative future stages.
- Keep task IDs stable across renames, completion, and archival. Prefer small coherent tasks; neither individual PATCH iterations nor trivial text fixes require new task IDs.

## Selected task and context

- `docs/specs/STATE.json` records the selected workstream's canonical `specPath`, `stageId`, phase, and optionally one `selectedTaskPath`. The path must refer to the `subspec.md` or a task file in the same selected workstream; it is **not** an approval record.
- A selected task has an exact matching plan in `implementation_plans/`. Validate the pair, dependency links, referenced requirement IDs, checkpoint schema, and actual repository paths before coding.
- Read the selected task and its own plan first. Read the relevant umbrella/sub-spec sections, applicable `AGENTS.md` and README, affected implementations/tests, and peer modules' `api.py`/`contract.md` as necessary. Do not routinely load unrelated tasks/plans or all archived documents.
- For every new or materially changed public boundary, the task plan must examine public typed declarations and import paths, inputs/outputs, errors, dependency direction, compatibility, and positive/negative/architecture tests **before** implementation. Exact signatures live in code `api.py`; `contract.md` explains consumer-observable behavior.
- Separate `read/context scope`, `change scope`, and allowed command/execution policy. A task plan must not silently widen model permissions or override the sub-spec. Mark existing paths separately from proposed paths.
- The task can request information or flag a blocker, but changes to approved architecture or acceptance criteria require developer authorization. Do not invent acceptance results.

## State, feature mapping, and verification

- Keep `STATE.json`, `state.schema.json`, `feature-cross-ref.yaml`, its schema, the specification index, and relevant feature documentation mutually consistent. Update pointers when canonical paths move, preserving previous decisions in the archive.
- Keep the selected workstream in `DESIGN` and omit `selectedTaskPath` until the developer explicitly selects and authorizes the next state; design selection alone does not grant coding permission.
- Only record `implementation_status: verified` with evidence and corresponding developer-approved acceptance in `STATE.json`. A candidate code change or completed check does not advance a checkpoint by itself.
- Give each task a requirement-linked test inventory with success, failure, boundary, integration, and architectural cases where applicable. Use actual observed check results; never weaken a required check to make it pass.
- Keep active specs and plans *current-state documents*: no chronological implementation diaries, previous PATCH logs, duplicated old plans, or claims about unverified features.

## Archive and historical continuity

- `docs/specs/archive/` is **non-normative**. Maintain `archive/engineering-history.md` as a dated summary of meaningful SDD changes: scope/task/requirement IDs, previous and new decision, rationale, consequences, and pointers to current authoritative sources. Git remains the source of complete file-by-file change history.
- When a sub-spec or task is explicitly accepted and retired, move its normative documents and linked plans to `archive/workstreams/<scope-name>/`, retaining the `tasks/` and `implementation_plans/` relationship; update `STATE.json`, schemas/references, and the index coherently. Do not archive work solely because tests passed.
- For superseded drafts or rejected architecture, retain a concise historical record and, where helpful, a named snapshot under `archive/superseded/`; clearly label it non-normative. Do not silently erase material reasoning.
- Do not store conversations, private source data, model prompts, generated PATCH archives, full diffs, or routine run logs in the specification archive. Use Git and the orchestrator's private artifacts for those records.
- The archive is not default task context and never overrides active requirements or public code contracts. Consult it only for historical investigation or an explicitly requested review.
