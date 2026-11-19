# MVP-01 — Current Workstream Integration Plan (Approved Scope)

- **Status:** APPROVED for the MVP-01 workstream; later task plans remain subject to individual approval.
- **Normative requirements:** [MVP-01 sub-spec](subspec.md).
- **Umbrella:** [Product specification](../../umbrella_spec_sddorchestrator.md).
- **Selected task:** [`MVP01-T01`](task_01_cli_feasibility.md), with its [approved feasibility plan](task_impl_plan_01_cli_feasibility.md).
- **Acceptance:** PENDING; feasibility probes and production checks are not yet verified.

## Existing baseline and public boundaries

The starter repository has `m_cli` (CLI bootstrap), `m_project` (read-only project inspection), and `m_logging` (structured event sink). These are foundation capabilities only. No task runner, Codex adapter, prompt builder, patch applier, `apatch` subprocess integration, SQLite state or task scheduler exists.

| Existing module | Public contract | What is currently implemented |
| --- | --- | --- |
| `m_cli` | [`api.py`](../../../../src/sddorchestrator/m_cli/api.py), [`contract.md`](../../../../src/sddorchestrator/m_cli/contract.md) | `doctor` and version bootstrap only |
| `m_project` | [`api.py`](../../../../src/sddorchestrator/m_project/api.py), [`contract.md`](../../../../src/sddorchestrator/m_project/contract.md) | Read-only scaffold inspection |
| `m_logging` | [`api.py`](../../../../src/sddorchestrator/m_logging/api.py), [`contract.md`](../../../../src/sddorchestrator/m_logging/contract.md) | Bounded stderr event output; no durable store |

The links above are relative to this document. New module names are **proposed** in the individual task plans; do not generate empty modules simply to match a diagram. All immediate module directories under `src/sddorchestrator/` must begin with `m_` and own `api.py` plus `contract.md`.

## Execution boundaries and dependency order

1. **T01:** Research real CLI/tool boundaries and choose a safe response/hand-off contract before implementing external calls.
2. **T02–T03:** Make task identity and authorized read/context scope deterministic.
3. **T04–T05:** Keep the CLI model adapter and response processing independent of file-change validation. Strict Controlled Mode is conditional on observed isolation.
4. **T06–T07:** Translate validated change sets into actual installed `apatch` ZIPs and coordinate its existing operation/recovery state rather than duplicating Git control.
5. **T08:** Store durable job/run/attempt history and evidence IDs for external operations; join it to T09's execution lifecycle.
6. **T09–T10:** Connect one user-visible coding path, implement bounded corrections, and verify the complete positive and negative acceptance oracles.

For details read **only the selected task's** `task_<nn>_<slug>.md` and `task_impl_plan_<nn>_<slug>.md` plus its relevant dependencies' public contracts and actual source code. The task matrix in `subspec.md` is for navigation, not automatic bulk context.

## Current design gates

- The exact installed Codex CLI sandbox/tool permissions, structured response output, model access, and usage fields are unknown until T01 evidence is recorded. `MVP01-T01` is authorized for read-only investigation and explicitly isolated probes, not production coding. Never claim full Controlled Mode without demonstrating isolation.
- `apatch` is an external operator-controlled program. Its local configuration, installed launcher and workflow history must be inspected at execution time. No generated ZIP implies application or Git publication.
- The task document format and selected task schema must be approved before T02 enforces them for target repositories.
- The local correction-loop budget, allowed check commands, and Git publication policy must be explicit before unattended T09 execution.

## Verification strategy

Every task plan specifies its positive, negative, boundary, contract and architectural tests; T10 verifies integration against a disposable Git repository and a controlled tool fixture, with a separately authorized optional live Codex/`apatch` smoke test. Run the project's canonical `run-tests.sh` for changes that can execute in this environment, reporting unavailable dependencies rather than claiming success.

## Completion and history

Task evidence and accepted outcomes belong in their actual test/run records, not in an ever-growing plan. Record significant design changes in [`archive/engineering-history.md`](../../archive/engineering-history.md); archive the complete sub-spec tree under `archive/workstreams/task-execution-loop/` only after explicit developer acceptance and update all normative references.
