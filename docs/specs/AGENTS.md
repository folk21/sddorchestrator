# Specification Engineering Guidance

Extends `../../AGENTS.md`. These are repository SDD/feature-maintenance rules, not ChatGPT response instructions.

## Authority and approvals

- The umbrella specification is the roadmap; only a developer-selected, explicitly approved sub-spec and task authorize implementation. Do not infer authorization from a draft, task pointer, ZIP, passing check, commit, model review, or proposed plan.
- Separate requirements approval, implementation authorization, verification evidence, and final developer acceptance. Obtain explicit approval for material changes to requirements, public architecture, security gates, runtime dependencies, or publication policy.
- All repository documents and comments must be in English. Use stable requirement IDs, task IDs, feature IDs, acceptance oracles, precise exclusions, and observable negative/boundary cases.

## Flat active sub-spec layout

- Give each active sub-spec one short lowercase kebab-case directory: `docs/specs/active/<scope-name>/`. Its **only SDD document layout** is a flat set of files; do not create nested `tasks/`, `implementation_plans/`, `subspecs/`, or a separate global `active/tasks/` folder.
- In that directory keep `subspec.md` (normative workstream requirements and acceptance criteria), `impl_plan.md` (short cross-task dependency/integration map), and one pair for each task:
  - `task_<nn>_<slug>.md` — normative bounded task requirements.
  - `task_impl_plan_<nn>_<slug>.md` — **concrete implementation plan** for that same task.
- The numeric ID and slug must match exactly between each pair, with one-to-one mapping and working relative links. Preserve stable task IDs when files move or are archived. File names are paths, not task IDs; task IDs such as `MVP01-T02` remain stable.
- Do not produce a second active normative copy or compatibility stub in `active/subspecs/`. Avoid unnecessary placeholders and extra directories.

## Separation of requirements and implementation details

- `subspec.md` owns cross-task requirements, acceptance oracles, scope boundaries, and decisions requiring approval. `impl_plan.md` owns only workstream integration, ordering, major interfaces, and gates, not repeated task contents.
- Each `task_*.md` states **what** this one task must deliver: requirement IDs, acceptance IDs with independently verifiable oracles, dependencies, non-goals, and authorization status. It does **not** list detailed code edits, interface examples, test-function inventories, or implementation algorithms.
- Each `task_impl_plan_*.md` states **how** to implement that task: exact existing files to inspect, proposed added/modified/removed files, module ownership, typed public interface sketches where needed, data/error contracts, interaction design, explicit read/change/execution boundaries, and a test inventory. Link to the task and normative IDs instead of duplicating their prose or acceptance text.
- Write task plans detailed enough for a coding model to receive **only the selected task and its plan** (plus explicitly selected source, contract, test and rule files). Name concrete test files/functions and state what positive, failure, boundary, architecture, and integration behaviors each test must prove. Add short example API/data/code snippets for complex boundaries when they materially reduce ambiguity, but do not overdesign private implementation or inflate plans unnecessarily.
- A plan is advisory, never a replacement for approved requirements. Public `api.py` declarations, `contract.md`, and tests become the implementation source of truth after code exists. Do not keep duplicate proposed signatures once actual contracts are established; link to them instead.
- Record existing paths separately from **proposed** paths. Do not invent current modules, claim unrun checks, or add implementation plans for unselected future sub-specs. A selected draft task may be prepared for approval without permission to implement.

## Task selection, context, and tests

- `STATE.json` is the developer-controlled workstream checkpoint. Its optional `selectedTaskPath` must name a `task_*.md` file in the currently selected flat sub-spec directory. Resolve the matching `task_impl_plan_*.md` deterministically. A selection pointer is not an approval.
- Before coding, read the selected task and paired plan, applicable `AGENTS.md`, referenced umbrella/sub-spec sections, relevant README and module `api.py`/`contract.md`, and only necessary implementation/test files. Do not routinely load unrelated task plans, archived material, or the whole repository.
- For every changed public boundary, inspect actual typed declarations, imports, error behavior, compatibility and ownership; write contract-first positive/negative tests. Use TDD for behavior rather than dummy failing tests or skipped assertions. Execute relevant task-scoped tests and project checks; record exact observed results.
- Keep context/read scope, candidate change scope, and execution privileges separate. A task plan cannot widen model privileges or silently change approved requirements. Block when required information or approval is missing.

## Feature catalog and traceability (from the MelliAtlas convention)

- Keep `docs/FEATURES.md` as a concise **stable feature ID → brief capability description** table, spanning the roadmap; do not turn it into a stage progress report, implementation diary, or an acceptance registry. IDs remain stable across rewording and implementation.
- Keep `docs/specs/feature-cross-ref.yaml` aligned with actual planned/partial/verified features in the selected sub-spec and with its schema. Every entry must use an ID present in `docs/FEATURES.md`; refer to real stage IDs and canonical sub-spec paths. Use `owners` and `test_files` only for verified existing paths, not speculative modules or test suites. A catalog-only future feature need not have a cross-ref until an active or archived concrete sub-spec owns it.
- `implementation_status: planned` means no implementation evidence; `partial` means observed incomplete implementation without accepted completion; `verified` requires matching `STATE.json.featureAcceptances` with concrete evidence and an explicit developer approval reference. Do not mark features verified from passing tests alone. Preserve the catalog when changing a feature implementation, and update traceability, owners, tests, documentation and accepted state independently where justified.
- Check catalog IDs, mapping uniqueness, existence of spec/owner/test paths, current workstream, and acceptance evidence mechanically. Keep `state.schema.json`, `feature-cross-ref.schema.json`, `STATE.json`, feature mapping, sub-spec and index consistent. Never advance SDD status as a side effect of a documentation reorganization.

## Related documents

- Read and update relevant `README.md`, `docs/INSTALLATION.md`, `docs/TESTS.md`, `docs/APATCH.md`, and public module `contract.md` when actual setup, checks, external tool behavior or public behavior changes. Keep installation instructions executable (use a virtual environment on externally managed Python installations).
- Keep `README` and feature/catalog pages focused on current behavior and the roadmap, not chronological handoff logs. Do not claim future capabilities already work. Changes to `AGENTS.md` require explicit developer request.

## History and archive

- `docs/specs/archive/` is non-normative. Keep **one** `archive/engineering-history.md` with concise dated records of meaningful requirement/design decisions: affected stable IDs, old/new decision, rationale and current authoritative links. Git remains the exact file and diff history.
- **Do not proactively copy drafts into `archive/superseded/` or manufacture historical snapshots.** An unapproved draft revised during design generally needs a brief decision log, not a second copy. Preserve a retired accepted sub-spec under `archive/workstreams/<scope-name>/` only after explicit developer acceptance, retaining its flat task/plan pairs and updating canonical references.
- If an approved design is later superseded, record the rationale and archived contract only when actually necessary; no routine old-plan snapshots. Never store conversations, PATCH ZIP files, full diffs, private prompts/source data or runtime logs in `archive/`.
- Do not read the archive in normal task-context assembly. Consult it only for an explicitly requested historical investigation or deep architectural review. Archived decisions never override current specs and code contracts.
