---
type: GEN_CODE
title: MVP01-T01 — Task Implementation Plan (Approved)
description: Advisory technical plan and test inventory for MVP01-T01.
area: CODE
runType: DEVELOP
---
# MVP01-T01 — Task Implementation Plan (Approved)

- **Status:** APPROVED on 2026-11-19 for bounded, local feasibility research; probes NOT YET VERIFIED.
- **Normative task:** [MVP01-T01](subspec.md#mvp01-t01).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T01-A01`, `MVP01-T01-A02`.

## Implementation design and file scope

### Files and investigation scope

**Inspect:** `docs/APATCH.md`, `docs/specs/umbrella_spec_sddorchestrator.md`, local `codex --help`, `codex exec --help`, `codex --version`, installed `apatch` help/`STS`, and the real `apatch` validation/producer code where available. Do not include tokens, account details or local secrets in evidence.

**Modify:** only its own advisory evidence/decision record and `docs/specs/archive/engineering-history.md` when findings alter a meaningful design choice. No runtime module is proposed here.

### Probe sequence

1. Capture executable path and version; distinguish missing installation, missing login, model unavailable, and unsupported flags.
2. Run an **isolated, harmless** structured-output probe against a disposable directory and an expressly authorized model. Inspect actual filesystem reads/tool events: `--sandbox read-only` alone is insufficient proof of no-tools.
3. Test invalid schema/response, cancellation and timeout; note whether output and token counts are available from a supported machine-readable stream.
4. Inspect `apatch` metadata (including `delete_paths` and conditional registry), operation ordering (`APL` before `BRN`), `FMT`, `CHK`, `REV`, `STS` and continuation on a *disposable* checkout. Compare documented behavior to installed source/version. Avoid commands with remote side effects.
5. Record a decision table: supported / unsupported / requires approval, supporting evidence and the accepted fallback (if any). Do not select an unverified CLI flag in later plans.

### Test inventory (probes, no application code)

| Probe or evidence | What it must establish |
| --- | --- |
| `codex exec --help` + recorded version | Which output, sandbox and tool-policy controls actually exist; no assumption of unlisted flags |
| Disposable tool-isolation canary | Whether the model can invoke a read, shell or other tool despite a read-only workspace |
| Invalid structured-output canary | Invalid output fails closed; no change is applied |
| `apatch` help + safe `STS` inspection | Operation availability and truthful state reporting; no branch/status guessing |
| Disposable `apatch` failure/follow-up exercise | `CHK` failure recovery and registry rules without blindly repeating `APL` |

**Evidence:** versioned sanitized command transcript, capability matrix, unsupported features, local environment limitations and explicit developer decision points. Do not treat missing executables as a passed probe.

### Operator preflight (pending local evidence)

Run the following read-only inventory commands in the target developer environment. Record sanitized versions and supported flags; **do not** infer tool isolation from help text alone. `codex login status` may reveal account information and must be redacted before sharing.

```sh
command -v codex
codex --version
codex exec --help
codex login status
command -v apatch
apatch op=STS skipApproves=true
```

A missing executable or unsupported command is an explicit finding, not a passing test. Do not run `codex exec`, change the local `apatch` configuration, start `APL`, or publish Git changes during preflight. The disposable tool-isolation and failure-recovery experiments require an explicitly prepared sandbox and separate safety review. All local probe results remain **PENDING** until observed on the developer's installation.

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



## Additional apatch source evidence (2026-11-20)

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

## Proposed v2 feasibility addendum (inactive)

Before an approved executor-policy revision, obtain **sanitized local evidence**
for the actual `codex exec` version, stdin invocation contract, ephemeral-session
behavior, structured terminal schema versus JSONL event stream, model IDs exposed
to the user's sign-in, usage fields and tool/read/workspace controls. A command
line flag or prompt is not proof that tools cannot be used; record what file or
shell accesses are actually possible. `CONTROLLED_PROPOSAL` remains blocked
without a proven tool-free route. An isolated agent is a distinct future
permission requiring a reviewed disposable workspace and no access to the
source checkout, credentials or unsupported network resources. No live agent
probe is authorized by this addendum.

## Deferred execution rule

Write the tests listed above as real deterministic assertions during this DEVELOP task,
but do **not** execute, debug or tune them to implementation results. Do not run
`run-tests.sh`, pytest, unittest or canonical `apatch CHK`; the final GEN_TESTS
task MVP01-T11 owns verification. When a prerequisite cannot be established
without an executable local feasibility probe, record it as BLOCKED and request
explicit authorization for that bounded research probe (not a test-suite run).
