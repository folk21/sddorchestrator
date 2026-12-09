---
type: GEN_CODE
title: MVP02-LP-T01 — Native CLI Feasibility and Security Policy (Advisory)
description: Investigate native CLI contracts, file protection and explicit trust without granting model execution.
area: CODE
runType: DEVELOP
---
# MVP02-LP-T01 — Native CLI Feasibility and Security Policy (Advisory)

- **Normative task:** [MVP02-LP-T01](subspec.md#mvp02-lp-t01).

## Implementation design and file scope

**Inspect:** `src/sddorchestrator/mo_models/{api.py,contract.md,codex_probe.py,registry.py,codex_cli.py}`, `src/sddorchestrator/mo_orchestration/{api.py,approval.py}`, and the current SDD task/approval contracts. **Candidate changes after authorization:** CODE-owned policy and diagnostic inspection in `mo_models/{pilot_security.py,native_process.py,contract.md}`, reusing the existing capture DTO and bounded process mechanism, with focused tests in `tests/test_codex_pilot_security.py`. Avoid touching the blocked executor during feasibility research.

### Feasibility procedure

Use the operator-observed Codex 0.171.0 as the initial candidate version; revalidate the current installation before each diagnostic or future launch. Inspect the actual installed version/help and version-specific event contract without invoking a model. Use the native macOS executable; Docker/VM setup is not required. Observe login status without accessing token material. Investigate a private scratch directory, read-only Codex sandbox and native OS protections for target writes using synthetic markers and harmless commands. Verify actual denied writes and effective configuration; test permitted reads as a positive control. Record residual read, credential and network risks rather than claiming isolation. Reuse `PilotNativeProtectionEvidence`, `PilotNativeRiskApproval`, `PilotSecurityPreflight` and the metadata-only `CodexCliProbe`. Typed claims and matching digests alone are not proof of native protection or model entitlement. Keep existing refusal-only and strict-mode behavior unchanged until separately authorized implementation. No real model process in T01.

### Local evidence collection

Run the metadata-only inventory on the actual developer host, using an independently
trusted Codex installation and no repository task or source in the invocation:

```sh
uname -s
uname -m
command -v codex
codex --version
codex exec --help
codex sandbox --help
```

If the sandbox command is unavailable, record that result. Do not infer platform
subcommands, sandbox flags or config overrides from another version. Inspect
platform-specific help only for a subcommand actually advertised. Login status,
if separately inspected, should be summarized as authenticated or unavailable;
never collect or share tokens, config contents, account identifiers or raw
credential files. Login is not model entitlement.

Use the returned help to prepare the exact harmless native canary command before
running it. Use only synthetic marker files in a private temporary fixture, an
independent sibling protected fixture (not the actual checkout), and positive
read controls. Verify a denied write, unchanged marker bytes and cleanup using
host observations. Record the executable/version, argv, exit status, before/after
marker hashes and whether effective tool/config restrictions were independently
observed. A generic OS sandbox canary alone does not prove the full Codex exec
configuration; untested controls remain UNKNOWN. No coding-model request, real
checkout write attempt, `apatch` operation or credential export belongs here.

The operator reported Codex 0.171.0 on Darwin x86_64, a completed native
`:read-only` sandbox canary with successful reads and denied create, modify and
delete operations on both synthetic directories, and unchanged markers. Login
and provider connectivity were observed separately. The ordinary configuration
retained MCP servers after `mcp_servers={}`; the operator prepared an independent
owner-private `CODEX_HOME` with ChatGPT login and no listed MCP servers. See the
[engineering decision record](../../archive/engineering-history.md#2026-12-02--native-codex-diagnostic-policy).
These are version-scoped operator observations, not authenticated fresh launch
attestations.

Reuse `candidate_tool_policy_args()` and `inspect_local_candidate_policy()` in
`mo_models` to check the proposed feature overrides and empty MCP inventory
without starting a model. The explicit operator-only diagnostic uses the
existing bounded process mechanism with a private scratch HOME, independently
chosen dedicated CODEX_HOME, minimal environment, and executable/home identity
checks. It does not use the real checkout as a working directory. It returns a
sanitized reason code only. `PILOT_CANDIDATE_INVENTORY_MATCHED` means the
selected version and named metadata checks matched, not effective exec policy
or live eligibility. Unrecognized output, version drift, warnings, missing
controls or nonempty MCP inventory are not successful checks. The candidate
exec argv uses the same explicit configuration overrides plus the previously
observed read-only, strict-config, ignore-user-config and ignore-rules flags.
The separate diagnostic commands cannot demonstrate the effective `exec`
configuration, exact auth behavior with the scratch HOME, managed settings,
all tool entrypoints, or native process/credential/network isolation.

The upstream `rust-v0.171.0` exec implementation loads a layered configuration
and can rebuild it without the default headless approval override when the
resolved reviewer is AutoReview. Keep the candidate overrides explicit:
`approval_policy="never"`, `approvals_reviewer="user"`,
`model_provider="openai"` and `forced_login_method="chatgpt"`, together with
the existing integration restrictions. Check them against the installed CLI;
configuration conflicts must block, not be worked around. See the upstream
[exec configuration implementation](https://raw.githubusercontent.com/openai/codex/rust-v0.171.0/codex-rs/exec/src/lib.rs)
and [configuration reference](https://developers.openai.com/codex/config-reference).
Source inspection establishes intended behavior, not installed effective policy.

For the remaining operator review, use `inspect_local_launch_review()` with
the dedicated CODEX_HOME. This composes the native canary with bounded
`codex doctor --summary --no-color` and `codex debug models` observations in
the same private scratch environment. The result contains only a reason,
validated catalog IDs, and, when matched, the executable stat fingerprint.
An optional exact listed model also yields the candidate argv-template digest
with a logical schema-path placeholder. This replaces ad hoc unbounded capture
of the diagnostic output; it is corroborating evidence, not an exec attestation.
The doctor summary shape must match, including the operator-observed successful
`config loaded` row whose value is `loaded`; a generic config-loaded warning is
not an effective-policy pass. Raw `debug models` entries can include extensive
instruction templates. Use a separate 2 MiB combined-output ceiling only for
the fixed metadata catalog command with empty stdin; retain existing model-call
limits and fail closed on overflow or incomplete captures. Return a sanitized
catalog failure reason rather than raw diagnostic data. Catalog entries and
configured authentication are
not entitlement proof. Review the exact chosen model and explicit retrospective
token limits for the separate T02 synthetic launch. The December 4 operator
review matched and the developer approved the exact synthetic exception in
the normative sub-spec. No further general diagnostic-only approval is needed.

Use `inspect_local_native_canary()` to repeat the metadata checks and the
native write-denial experiment within the same bounded scratch environment and
dedicated CODEX_HOME. It invokes the fixed `:read-only` sandbox profile with
managed configuration included, tests only synthetic sibling directories,
requires positive host-side write controls and successful sandboxed reads,
then independently checks the original marker bytes and directory contents.
A nonzero exit, missing markers, unexpected output, changed fixture, identity
drift or uncertain process cleanup cannot match. The script uses fixed commands
and paths created by the host, never task text. A matching result is fresh
fixture evidence for this diagnostic, not the effective authenticated `exec`
configuration. No credential contents or raw stderr are exposed.

The developer accepted the stated residual risks and separately approved the
single synthetic experiment on December 4; see the owning sub-spec. T01
remains diagnostics-only. T02 owns the scoped manual invocation.
Do not set `tool_policy_verified` from a metadata match, native fixture match,
or a model assertion. Preserve the refusal-only production preflight and blocked
checkpoint until required effective controls and installation-bound policy are
established for task dispatch. The explicitly approved synthetic exception
belongs to T02 transport verification, not these diagnostics.

### Boundary and regression inventory

| Candidate fixture | Expected observation |
| --- | --- |
| `tests/test_codex_pilot_security.py` native-policy fixtures | Missing, stale or unapproved protection/risk evidence refuses before subprocess creation |
| Existing isolation-attestation fixtures | Existing isolated-mode refusal stays intact |
| `::test_untrusted_or_stale_policy_evidence_blocks` | No reuse of untrusted or expired proof |
| `::test_ambient_credentials_do_not_authorize_execution` | Privilege decisions remain external to the plugin |
| `tests/test_codex_executor.py` | Existing controlled-mode refusal remains intact |

Collect a concise operator-facing decision record; use the existing engineering history only for a durable approved boundary decision, not a new routine evidence file.
