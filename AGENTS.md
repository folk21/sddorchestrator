# Repository Engineering Guidance

## Authority and scope

- Read the active task requirements, its task implementation plan, applicable module public API/contract, and relevant tests before changing code. Read only modules actually affected; use public API and contract for dependencies.
- Respect `docs/specs/AGENTS.md` for SDD changes. Draft requirements do not authorize implementation. Keep requirements approval, implementation authorization, observed results, and developer acceptance separate.
- Organize the active SDD workstream under `docs/specs/active/<scope-name>/`, with `subspec.md`, `implementation_plan.md`, paired `tasks/` and `implementation_plans/` files. Keep significant decision history and superseded/accepted workstreams in non-normative `docs/specs/archive/` as directed by `docs/specs/AGENTS.md`.
- Never change any `AGENTS.md` without an explicit developer request. Do not add or implement future work solely because it is on the roadmap.
- Keep all repository files, code comments, docstrings, and configuration comments in English.

## Module naming and public boundaries

- Every immediate child directory of `src/sddorchestrator/` representing a module MUST start with `m_`. Never introduce unprefixed module directories at that level.
- Every `m_*` module MUST contain `api.py` and `contract.md`. `api.py` owns public data types and narrow `typing.Protocol` contracts for replaceable dependencies; `contract.md` describes observable guarantees, errors, and side effects for consumers without private implementation detail.
- Inter-module dependencies MUST go through the target module's `api.py`; do not import private implementation files or mutable state across modules. Keep dependencies acyclic.
- Concrete adapters belong inside owning modules. The package-level composition root may import concrete implementations only to wire dependencies. Do not put implementation behavior in `api.py`.
- Avoid speculative abstractions, generic catch-all modules, mutable service locators, and unnecessary runtime dependencies. Add modules only for a selected, implemented capability.

## SDD, execution, and external tools

- The approved task and its specific task plan are the unit of coding work. Do not pass unrelated task plans as routine context.
- In controlled execution, file selection, file writes, validation, and application of changes belong to the orchestrator. Model output is untrusted and must be validated before application.
- Full agent execution must have explicit policy and isolation. A Git worktree is not a sandbox.
- Use the documented, installed external `apatch` interface for archive handoff and Git/GitHub lifecycle. Do not bypass a rejected gate with direct Git mutations.
- A ZIP creation, successful process exit, test pass, or model review does not automatically mean task or scope acceptance.
- Keep SDD checkpoint changes consistent with verified work, and keep orchestrator run state separate from Git and the target project's SDD state.

## Verification and evidence

- Check type safety, module imports, error paths, and boundary cases. Architectural rules must be enforced by tests, including invalid examples.
- Keep logs bounded and structured. Never put credentials, private source contents, or raw prompts in routine logs.
- Never weaken tests or check policies to make a task appear successful. Report the exact checks run, their results, and environment limitations.
- Do not copy application-domain code from example projects. Reuse proven engineering patterns only when applicable.
