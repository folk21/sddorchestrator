---
type: GEN_CODE
title: MVP01-T01 — Task Implementation Plan (Advisory)
description: Advisory technical plan and test inventory for MVP01-T01.
area: CODE
runType: DEVELOP
---
# MVP01-T01 — Task Implementation Plan (Advisory)

- **Normative task:** [MVP01-T01](subspec.md#mvp01-t01).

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

**Recorded implementation evidence:** [T01 feasibility observations](implementation_evidence.md#t01-feasibility-observations).

**Recorded implementation evidence:** [T01 apatch source observations](implementation_evidence.md#t01-apatch-source-observations).

## Proposed v2 feasibility addendum (inactive)

Before an approved executor-policy revision, obtain **sanitized local evidence**
for the actual `codex exec` version, stdin invocation contract, ephemeral-session
behavior, structured terminal schema versus JSONL event stream, model IDs exposed
to the user's sign-in, usage fields and tool/read/workspace controls. A command
line flag or prompt is not proof that tools cannot be used; capture actual
observable file/shell access events, controlled output and fixture isolation in
the evidence table. Represent unsupported modes as explicit probe outcomes.
