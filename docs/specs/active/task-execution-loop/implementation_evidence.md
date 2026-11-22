---
type: Verification Report
title: MVP-01 — Implementation and Feasibility Evidence
description: Historical observations collected during task planning, not normative requirements or acceptance.
---
# MVP-01 — Implementation and Feasibility Evidence

This non-normative report preserves the existing task-plan observations that
would otherwise mix dated implementation status with technical instructions.
It does not independently revalidate the developer's installed tools, Git HEAD,
feature acceptance, or task authorizations. The normative authority is
[subspec.md](subspec.md); the [T11 acceptance report](acceptance_evidence.md)
separately records its own local verification results.

## T01 feasibility observations

Source: [`task_impl_plan_01_cli_feasibility.md`](task_impl_plan_01_cli_feasibility.md) (existing recorded observations).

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

## T01 apatch source observations

Source: [`task_impl_plan_01_cli_feasibility.md`](task_impl_plan_01_cli_feasibility.md) (existing recorded observations).

The separately supplied `apatch_files.txt` repository snapshot reports Git commit
`962cd631cedc1add8e9ef6ea09bad7e5d9ab8d34` on a clean `main`, generated
2026-11-20 17:19:53 UTC. It is **source evidence**, not the identity of the
operator's installed `apatch` executable.

The reference `apatch_lib/cli_request.py` accepts explicit LOOSE
`disabledWithoutChk=MRG`. `apatch_lib/check_gates.py` permits guarded local
commits without canonical CHK under a deferred-check policy and requires
verification of the final clean feature HEAD before merge when unchecked
commits exist. `apatch_lib/branch_patch.py` confirms ZIP-first `APL,BRN`
and later matching-branch follow-up operation. The operator must verify the
installed version and configuration before relying on this behavior; do
not silently rewrite `.apatch/config.yaml` or claim any local execution PASS.

## T04 model boundary evidence

Source: [`task_impl_plan_04_controlled_executor.md`](task_impl_plan_04_controlled_executor.md) (existing recorded observations).

`mo_models/api.py` now defines a provider-neutral request, result and usage
boundary. `mo_models/codec.py` validates bounded replies and classifies an
already-captured process result without executing it; `mo_models/codex_cli.py`
refuses execution with `TOOL_FREE_ISOLATION_UNVERIFIED`. No model process is
spawned or claimed as verified. The actual Codex transport, CLI flags,
installed-version compatibility and proof of strict tool denial remain
**BLOCKED pending T01 local evidence and separate authorization**. Existing
`tests/test_codex_executor.py` cases are deferred and have not been executed.

### Execution sequence

1. Confirm discovered executable/version and an enforceable tool-denial mechanism. If unavailable, report `BLOCKED` and do not spawn an unrestricted agent.
2. Launch a fixed argument vector, scoped workdir, bounded environment, timeout and captured output bytes; never compose shell strings from model text.
3. Decode exactly one terminal response and explicit outcome; preserve cancellation and nonzero exit status distinctly.
4. Return model usage values when emitted, otherwise `unknown`. Keep prompt/response in protected optional artifacts, not normal logs.

### Test inventory

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_codex_executor.py::test_valid_patch_reply_from_fake_cli` | `A01`: structured output decoded without source mutation |
| `::test_needs_context_and_blocked_are_distinct` | `A01`: no silent conversion to `PATCH` |
| `::test_invalid_json_and_oversized_stdout_fail` | `A02`: malformed output rejected before ChangeSet |
| `::test_timeout_cancel_nonzero_exit` | `A02`: no false success on process failure |
| `::test_no_proven_tool_denial_blocks_execution` | `A02`: sandbox read-only is not a strict no-tools guarantee |
| `::test_usage_unknown_is_not_zero` | `A02`: faithful subscription/usage telemetry |

Record the proposed tests without executing or debugging them in this `DEVELOP` task; full verification belongs to MVP01-T11.

## T07 apatch integration evidence

Source: [`task_impl_plan_07_apatch_recovery.md`](task_impl_plan_07_apatch_recovery.md) (existing recorded observations).

`mo_apatch/api.py` exposes typed local operation/status boundaries;
`mo_apatch/recovery.py` validates a single observed STS report and rejects
uncertain or conflicting checkpoints. `mo_apatch/client.py` guards a
follow-up APL with exact predecessor `committed` evidence, a clean pinned
Git HEAD and verified handoff SHA/metadata. It supports explicit local
FMT/CHK/CMT continuation after a fresh STS, with DEVELOP CHK disallowed.
`mo_apatch/transport.py` provides bounded fixed-argv subprocess execution
and read-only Git inspection. The adapter does not expose remote operations.
A first-patch APL/BRN ordering is available as a pure plan, but initial
branch creation is not auto-executed without further installed-tool evidence.

The inspected `apatch` reference uses a human-readable STS format, not a
versioned machine protocol. Real installed executable behavior, local
status format, first-branch preflight, persistent pre-effect intent and
crash recovery require separate verification and T08 persistence integration.
The in-memory single-attempt guard does not survive process restart.
Existing mo_sdd public `api.py` has been restored from its exact T02 handoff
bytes because the fresh source snapshot omitted it despite live imports;
this is a baseline repair, not acceptance of T02. Test scenarios have been
written but NOT RUN. Features remain partial; T07 oracles are pending.

## T08 persistence evidence

Source: [`task_impl_plan_08_durable_evidence.md`](task_impl_plan_08_durable_evidence.md) (existing recorded observations).

The local T08 increment adds `mo_storage` (`api.py`, `schema.py`,
`sqlite_store.py`, `contract.md`) and `mo_artifacts` (`api.py`,
`local_store.py`, `contract.md`) plus deferred regression tests
`tests/test_run_persistence.py` and `tests/test_artifact_store.py`.
The SQLite adapter stores versioned run/attempt/operation records, typed
nullable usage, bounded identifier-only events, a change-path index and
private artifact references. An external operation is `UNKNOWN` from the
moment its intent is persisted, and an explicit separately verified result
is required before it is `CONFIRMED`.

The artifact adapter creates owner-only files, verifies bytes and digests,
and supports explicit expiration cleanup. The two stores are not a single
transaction; T09 must coordinate artifact registration, runtime locks, intent
persistence, live `apatch STS` reconciliation and external execution.
No CLI wiring, local model invocation, automatic recovery, or SDD acceptance is
claimed. Tests and canonical CHK remain deferred by the effective policy.

## T09 task loop evidence

Source: [`task_impl_plan_09_task_loop.md`](task_impl_plan_09_task_loop.md) (existing recorded observations).

The implementation now provides `mo_orchestration/{api.py,runner.py,states.py,lock.py,approval.py}`
and its public `contract.md`, with focused `tests/test_task_loop.py`. The
`mo_cli.runner` and `bootstrap.py` composition root expose `context export`
using private, Git-pinned operator approval evidence. Existing `doctor` behavior
is preserved and SDD dependencies are imported lazily by the context command.

The task loop accepts independently injected `TaskSourceProtocol`,
`ContextBuilderProtocol`, `ModelExecutorProtocol`, ChangeSet validation, ZIP
handoff, SQLite evidence and optional `ApatchClientProtocol` implementations.
It enforces at most three model calls and two allowlisted extra-context rounds,
binds produced ZIPs to the selected source revision, and records observed
model outcomes and change indices. Under explicitly authorized, guarded local
follow-up execution, it persists each `APL`, `FMT` or `CMT` intent **before**
the external call and halts on `UNKNOWN`. The default remains no external
operations. A nonblocking private lock prevents concurrent task execution.

**Current limitations:** the only real Codex adapter is still fail-closed with
`TOOL_FREE_ISOLATION_UNVERIFIED`. A live model-driven task is not operational;
no default approval or development task status is inferred from the current
checkpoint. First-task `BRN`, checked acceptance `CHK`, installed apatch
version compatibility, error-diagnostic repair, restart-time reconciliation,
full workstream acceptance, and a live `task run` CLI are **not implemented**.
The existing partial T07/T08 contracts do not establish those capabilities.
`MVP01-T09-A01/A02` are NOT VERIFIED. No canonical or focused tests were run
under the presently effective DEVELOP policy. T11 must reconcile the new
fixture tests and real boundary evidence before declaring acceptance.
