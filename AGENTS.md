---
type: Development Guide
title: Repository Engineering Guidance
description: Repository ownership, module contracts, SDD boundaries, verification, and safe external-tool use.
---
# Repository Engineering Guidance

## Source of truth and ownership

- Read `README.md`, the selected task **section** in `docs/specs/active/<scope>/subspec.md`, its `task_impl_plan_<nn>_<slug>.md`, applicable `AGENTS.md`, and owning public module contracts before changing code. Read only relevant implementations; inspect dependency interfaces through `api.py`/`contract.md` rather than deep imports. The normative sub-spec owns WHAT, its advisory plan owns HOW.
- Follow [SDD agent guidance](docs/specs/AGENTS.md) for task metadata, file layout, lifecycle, developer approvals, checkpoint, testing and archiving. The active workstream has one normative `subspec.md`, no `task_*.md` and no global `impl_plan.md`.
- Repository Markdown files use `type`, `title`, `description`; only `task_impl_plan_*.md` additionally require `area` and `runType`. In task plans, `type` is the execution task type (`GEN_CODE`, `UPD_DOCS`, `GEN_TESTS`), while other Markdown files use it for the document kind. The first H1 matches `title`. Task IDs, dependencies, feature IDs, approvals and task-plan links remain normative in `subspec.md`; validate each plan’s machine-readable classification against that source. Write all repository files, comments, docstrings and software documentation in English.
- Never change any `AGENTS.md` without an explicit developer request. Do not implement roadmap ideas or cross-area changes beyond an authorized task.

## Module naming and architecture

- Every immediate module directory under `src/sddorchestrator/` MUST be named `mo_*` and contain `api.py` and `contract.md`.
- Each `api.py` declares narrow typed public DTOs and appropriate `typing.Protocol` interfaces. Keep `contract.md` concise and limited to public behavioral guarantees, input/output constraints, errors and refusals, and externally visible side effects. Do not repeat `api.py` declarations or include implementation details, test inventories, task procedures, roadmap plans or history. Keep concrete adapters inside their owning module and use the package composition root to wire them.
- Never import another module's private implementation. Keep dependencies acyclic, reuse real existing abstractions, and avoid speculative layers, catch-all modules or mutable service locators.
- Use the [module map](src/sddorchestrator/MODULES.md) to identify owning `CODE` modules, their direct `mo_*` dependencies and relevant test scopes. Verify the map against current source; it does not grant read or edit permissions.
- Implement general capabilities from validated target inputs, never production rules keyed to this repository's task IDs, workstreams, task count or package layout. Keep specific examples in fixtures.
- Reuse the existing task lifecycle; batch adds sequencing and budgets, and executor adapters add transport, not independent orchestration. Before adding a DTO, interface or layer, identify its existing owner and demonstrate why reuse cannot meet the requirement.
- Give each invariant and transition one authoritative owner. Bind approvals, context and candidate validation to the same verified source identity; a clean worktree does not prove file provenance.
- Replace superseded implementations and obsolete documentation when their replacement is verified. Retain a compatibility path only for a demonstrated consumer and document its retirement condition. Prefer a verified end-to-end capability to additional variants.
- Tests must enforce durable invariants and negative cases, not freeze a temporary development checkpoint. Review dependency changes, duplicated logic, retained compatibility and net scope before accepting each task.
- CODE tasks own module `contract.md` and focused unit tests alongside their implementation. DOCS owns general user/developer guides, not source contracts. E2E_TESTS owns integration/acceptance test execution.

## Semantic constants and type safety

- Name non-obvious semantic literals, including protocol markers, field names, limits, delimiters, schema versions, regular expressions and parser column positions. Document every semantic constant in English with its meaning, purpose and units where applicable.
- Prefer enums for closed sets of error codes, states, operation types and protocol events; preserve serialized values and externally visible behavior. Use typed values directly where compatible, rather than repeatedly converting them to strings.
- Keep constants with their authoritative owner; expose shared public values through the owner's API. Do not create a global constants module or replace obvious arithmetic, language syntax or localized human-facing text with meaningless aliases.

## Configuration and project independence

- Do not hardcode target repository names, project-specific filenames, language manifests, layouts or tool requirements in reusable logic. Use validated target configuration for structure and trusted operator configuration for execution policy, tool paths and budgets.
- Reuse existing configuration contracts before adding a file or schema. Keep configurable defaults separate from mandatory security and protocol invariants; target-controlled settings must not grant privileges or weaken limits.
- Keep configuration loading and validation separate from the operations that consume it. Explain each configuration field in English and document precedence, defaults and failure behavior.

## Single responsibility and semantic readability

- Separate project structure inspection, Git inspection, environment discovery, configuration loading and diagnostic composition. Reuse the existing Git identity boundary instead of treating a marker as proof of a checkout.
- Distinguish parsing, semantic interpretation, validation and side effects. Express format grammar through named values and focused, independently testable functions.
- Prefer cohesive functions with clear inputs, outputs and failure semantics. Preserve observable behavior during structural refactoring unless an explicit approved task requires a change.
- Review new unexplained literals, duplicated invariants, oversized multipurpose functions and target-specific assumptions. Static analysis is a review aid, not a substitute for understanding semantics.

## Experimental code and delivery discipline

- Keep experiment-specific prompts, model identifiers, dated approvals, fixtures and replay guards outside reusable production contracts and task orchestration. Retain the fixed restrictions until an approved experiment is retired.
- Reuse process execution, protocol parsing, authorization, candidate validation and evidence mechanisms; do not introduce parallel pipelines for feasibility probes or canaries.
- Define the evidence required to resolve feasibility before expanding diagnostics. If a required guarantee cannot be established, report the limitation and request an explicit design decision.
- Distinguish observed behavior, inferred capability, accepted residual risk and independently verified enforcement.
- Define retirement conditions for temporary experiment code; remove obsolete diagnostic and compatibility branches when their purpose has been fulfilled.
- Prioritize the smallest authorized end-to-end capability over speculative infrastructure. Expand only in response to demonstrated needs and measured limitations.

## Execution, verification and feature branch

- Treat the selected, approved SDD task section and its plan as the one worker job. A batch session may process multiple tasks only if the separate workstream and each selected task are authorized, in dependency order; each model call still receives exactly one task and plan. Operational task progress never confers approval or changes `STATE.json`. Separate allowed reads, edits and execution privileges; validate untrusted model output and external ZIPs against verified source identity.
- The **first** task establishes one feature branch via `apatch` `APL,BRN`; all subsequent task ZIPs are `followup=true` on **that same branch**, with local commits but no intermediate push, PR or merge. Reuse a branch that is already created; never create an extra branch just to reorganize documentation.
- DEVELOP runs authorized static and focused tests early; DOCS runs structural and link checks; ACCEPT runs the full canonical suite. Do not execute unreviewed target scripts or live models merely to check code. Preserve final clean-HEAD verification and independent acceptance. FMT is mutating; CHK is read-only.
- Update current guides in their DOCS task or an explicitly authorized manual documentation step before acceptance; the last task reconciles test coverage and runs the entire suite and final `CHK` (`GEN_TESTS/E2E_TESTS`). Failed final verification reopens the owning CODE task as a new follow-up ZIP, not a weakened assertion. Confirm the **final clean HEAD** is checked before any authorized merge.
- `apatch` is separately installed and owns ZIP application, checks, Git and GitHub actions. No blind replay after failures, no implicit remote publication, no direct Git fallback, and no automated workstream/feature acceptance.
- Strict Controlled Mode is blocked without demonstrated tool-free isolation; a read-only sandbox does not prove no-tools execution. Never silently escalate to Agent Mode or direct OpenAI API access.

## Evidence and project documentation

- Record model/tool versions, actual outcomes, hashes and bounded diagnostics. Missing checks or telemetry remain NOT_RUN or UNKNOWN, not PASS. Protect credentials, prompts and private source in normal logs.
- Maintain `docs/FEATURES.md` as the stable feature-ID catalog, `docs/specs/feature-cross-ref.yaml` as traceability and `docs/specs/STATE.json` as developer-directed processing/acceptance state. They are distinct authorities.
- Keep README and `docs/INSTALLATION.md`, `docs/TESTS.md`, `docs/APATCH.md` accurate and concise. Update module contracts in the owning CODE task; later documentation synchronization does not edit them.
- Record meaningful decisions under `docs/specs/archive/engineering-history.md`; Git owns exact diffs. Archive complete workstreams only after explicit acceptance. Do not place generated ZIPs, raw logs, prompts or duplicate unapproved snapshots in the archive.
