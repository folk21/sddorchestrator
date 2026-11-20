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

## T01 feasibility decision record (partial, 2026-11-20)

**Evidence boundaries:** The Codex findings below come from published CLI documentation
reviewed on 2026-11-20; no developer-machine Codex version or authenticated run has been
observed. The `apatch` findings come from a supplied, unversioned reference source archive
(SHA-256 `72429170aaa6fa1ad4b9fd33e5913ddd02fcc552321d3b10e358dbf7a482d049`),
**not** from the executable installed on the developer machine. Its actual build identity,
local configuration, Git branch, registry and operation behavior remain unverified.

| Capability | Documentary/source observation | Developer-installation verification | Decision |
| --- | --- | --- | --- |
| Codex non-interactive execution | `codex exec` is documented | Binary/version, login and successful run pending | Candidate only |
| Structured final message | `--output-schema` and `--output-last-message` are documented | Valid/invalid schema probes pending | Candidate only |
| Machine-readable events | `codex exec --json` emits JSONL; examples include item and turn events | Actual stream shape and terminal outcomes pending | Candidate only |
| Token usage | Documentation shows `turn.completed.usage` with input, cached-input, output and reasoning-output counts | Field presence and zeros on this installation pending; no monetary estimate | Unknown locally |
| Model availability and ChatGPT login | CLI has `--model`; authentication and model entitlement are account-specific | `codex login status`, model list and safe test pending | Unknown locally |
| Strict no-tools Controlled Mode | Documented `--sandbox read-only` restricts command permissions, not the availability of reads, shell or other tools; no tool-free contract established | Isolated tool canary and policy/source verification pending | **BLOCKED** |
| `apatch` ZIP handoff | Reference `handoff/parsing.py` accepts schema v1; embedded ZIP metadata forbids `patch_sha256`; `delete_paths` are repository-relative | Installed source/help and disposable handoff pending | Source-inspected only |
| `apatch` created-patch ordering | Reference `handoff/history/registry.py` requires registered predecessors to have been applied; a missing incoming registry does not override an existing one | Local registry and ledger must be inspected before further handoffs | Source-inspected only |
| `apatch` actions and recovery | Reference `workflows/actions.py` enumerates `APL`, `BRN`, `FMT`, `CHK`, `REV`, `STS` and more; contract describes separate journal and state ownership | Installed `STS`, safe failure/follow-up exercise pending | Source-inspected only |
| Cancellation and timeout | No stable developer-installation evidence for interruption behavior | Disposable run and error classification pending | Unknown locally |

Codex documentation source: https://developers.openai.com/codex/cli/reference
(`codex exec` options) and the non-interactive mode guide. Source-code evidence for
`apatch`: `apatch_lib/handoff/parsing.py`,
`apatch_lib/handoff/history/registry.py`, `apatch_lib/workflows/actions.py`, and
`apatch_lib/handoff/contract.md` in the above identified reference snapshot.

**Gate decision (`MVP01-T01-A02`):** Strict no-tools Controlled Mode is **BLOCKED**, not
accepted. `read-only` cannot be used as a substitute for a demonstrably tool-free invocation.
Do not implement or invoke a privileged agent as an implicit MVP-01 fallback. If no
verified tool-free mechanism is available, a different executor route or a revised
execution-policy scope requires explicit developer approval. This is a provisional
safety gate, not the completion of `MVP01-T01-A01` or acceptance of T01.

**Remaining evidence for `MVP01-T01-A01`:** Obtain sanitized output of the read-only
operator preflight in `task_impl_plan_01_cli_feasibility.md`, then separately authorize
isolated structured-output/tool-canary probes and a disposable `apatch` failure/recovery
exercise. Record actual executable versions and observed outcomes before selecting T04's
implementation route or marking T01 complete.

## Current design gates

- Published Codex options and the inspected `apatch` reference code now have a partial matrix above, but installed-version behavior, model access and usage are unverified. Strict Controlled Mode is blocked pending positive isolation evidence and an explicit developer decision if a tool-free route is unavailable. `MVP01-T01` remains authorized for read-only investigation and separately authorized isolated probes, not production coding.
- `apatch` is an external operator-controlled program. Its local configuration, installed launcher and workflow history must be inspected at execution time. No generated ZIP implies application or Git publication.
- The task document format and selected task schema must be approved before T02 enforces them for target repositories.
- The local correction-loop budget, allowed check commands, and Git publication policy must be explicit before unattended T09 execution.

## Verification strategy

Every task plan specifies its positive, negative, boundary, contract and architectural tests; T10 verifies integration against a disposable Git repository and a controlled tool fixture, with a separately authorized optional live Codex/`apatch` smoke test. Run the project's canonical `run-tests.sh` for changes that can execute in this environment, reporting unavailable dependencies rather than claiming success.

## Completion and history

Task evidence and accepted outcomes belong in their actual test/run records, not in an ever-growing plan. Record significant design changes in [`archive/engineering-history.md`](../../archive/engineering-history.md); archive the complete sub-spec tree under `archive/workstreams/task-execution-loop/` only after explicit developer acceptance and update all normative references.
