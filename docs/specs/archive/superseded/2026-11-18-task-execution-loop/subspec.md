# MVP-01 — Single Task Execution Loop (Draft Sub-specification)

- **Stage:** `MVP-01`
- **Status:** DRAFT — not approved or authorized for implementation.
- **Requirements approval:** PENDING.
- **Implementation authorization:** NOT GRANTED.
- **Acceptance:** PENDING.
- **Umbrella:** [SDD Orchestrator umbrella](../../umbrella_spec_sddorchestrator.md).
- **Plan:** [MVP-01 implementation plan](subspec-01-task-execution-loop_implementation_plan.md).

## Objective

Implement the smallest complete local workflow that takes one pre-approved SDD task and its individual task plan, builds a bounded context, delegates coding through an explicitly verified CLI route, validates changes, prepares an `apatch`-compatible handoff, runs the approved check gates, and persists results. It must not claim SDD completion or Git publication without verified evidence and authorization.

## Preliminary requirements (pending approval)

- **MVP01-R01:** Read the selected task and its own task implementation plan from the target repository, validate IDs, references, prerequisites, and allowed scope.
- **MVP01-R02:** Select relevant module contracts, public APIs, code, and tests under an explicit repository context policy, with token budgets and bounded `NEEDS_CONTEXT` requests.
- **MVP01-R03:** Verify whether the installed Codex CLI can deliver strict no-file/no-tool controlled execution and structured edits. If not, report the limitation and require a new execution decision; never silently grant agent capabilities.
- **MVP01-R04:** Convert accepted model edits into a base-bound change set; reject unsafe paths, invalid edits, stale contents, and scope expansion before preparing a ZIP.
- **MVP01-R05:** Build a valid incremental `apatch` handoff and coordinate only confirmed permitted operations. Reconcile failures and unknown results before retrying.
- **MVP01-R06:** Run configured non-LLM checks; collect process exit, bounded stdout/stderr, artifacts, model telemetry where actually available, and structured logs.
- **MVP01-R07:** Persist job/run/attempt state and a basic change journal for documentation review. Survive interruption without claiming success.
- **MVP01-R08:** Expose CLI status/result inspection and keep publication, task acceptance, and SDD checkpoint movement behind verified authorized gates.

## Explicit non-goals

Full Agent Mode, multi-project scheduling, nightly E2E/UI, automated independent review, automatic documentation edits, web UI, direct model API access, and mandatory LiteLLM are outside MVP-01.

## Proposed acceptance gates

- **MVP01-A01:** One selected, authorized test task produces verified code changes and a valid handoff; no other task plan is sent routinely.
- **MVP01-A02:** An out-of-scope or stale patch is rejected without marking the task successful.
- **MVP01-A03:** Failed checks, interrupted subprocesses, and unknown `apatch` state remain inspectable and cannot advance the SDD checkpoint.
- **MVP01-A04:** Re-running after an interruption does not blindly repeat externally effective operations.
- **MVP01-A05:** The CLI and persisted records identify the task, baseline, attempts, check results, change set, and evidence available for review.

These acceptance criteria are proposals, not evidence of implementation. Developer approval and a task-specific plan are required before coding.
