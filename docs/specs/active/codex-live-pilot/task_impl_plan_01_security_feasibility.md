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

**Inspect:** `src/sddorchestrator/mo_models/{api.py,contract.md,codex_probe.py,registry.py,codex_cli.py}`, `src/sddorchestrator/mo_orchestration/{api.py,approval.py}`, and the current SDD task/approval contracts. **Candidate changes after authorization:** CODE-owned typed preflight/evidence definitions in `mo_models/api.py` and `mo_models/contract.md`, with focused fake-evidence tests in `tests/test_codex_pilot_security.py`. Avoid touching the blocked executor during feasibility research.

### Feasibility procedure

Treat the previously reported Codex 0.171.0 as historical, not the current installation. Inspect the actual installed version/help and version-specific event contract without invoking a model. Use the native macOS executable; Docker/VM setup is not required. Observe login status without accessing token material. Investigate a private scratch directory, read-only Codex sandbox and native OS protections for target writes using synthetic markers and harmless commands. Verify actual denied writes and effective configuration; test permitted reads as a positive control. Record residual read, credential and network risks rather than claiming isolation. Reuse `PilotNativeProtectionEvidence`, `PilotNativeRiskApproval`, `PilotSecurityPreflight` and the metadata-only `CodexCliProbe`. Typed claims and matching digests alone are not proof of native protection or model entitlement. Keep existing refusal-only and strict-mode behavior unchanged until separately authorized implementation. No real model process in T01.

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

Local installation and protection evidence are currently outstanding. Do not
advance T01 or enable a live transport on the strength of the existing synthetic
fixtures or metadata-only help. Prepare the exact reviewed policy and its residual
risk decision once local evidence is available.

### Boundary and regression inventory

| Candidate fixture | Expected observation |
| --- | --- |
| `tests/test_codex_pilot_security.py` native-policy fixtures | Missing, stale or unapproved protection/risk evidence refuses before subprocess creation |
| Existing isolation-attestation fixtures | Existing isolated-mode refusal stays intact |
| `::test_untrusted_or_stale_policy_evidence_blocks` | No reuse of untrusted or expired proof |
| `::test_ambient_credentials_do_not_authorize_execution` | Privilege decisions remain external to the plugin |
| `tests/test_codex_executor.py` | Existing controlled-mode refusal remains intact |

Collect a concise operator-facing decision record; use the existing engineering history only for a durable approved boundary decision, not a new routine evidence file.
