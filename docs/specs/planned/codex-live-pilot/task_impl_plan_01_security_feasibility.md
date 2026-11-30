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

Inspect the locally observed Codex 0.171.0 version/help and version-specific event contract without invoking a model. Use the native macOS executable; Docker/VM setup is not required. Observe login status without accessing token material. Investigate a private scratch directory, read-only Codex sandbox and native OS protections for target writes using synthetic markers and harmless commands. Verify actual denied writes and effective configuration; test permitted reads as a positive control. Record residual read, credential and network risks rather than claiming isolation. Propose a distinct `NATIVE_PROPOSAL_AGENT` capability and typed, trusted policy evidence (issuer, policy identity, expiry, source/workspace digest, verified protections and separately recorded operator risk approval). Keep existing refusal-only and strict-mode behavior unchanged until separately authorized implementation. No real model process in T01.

### Boundary and regression inventory

| Candidate fixture | Expected observation |
| --- | --- |
| `tests/test_codex_pilot_security.py` native-policy fixtures | Missing, stale or unapproved protection/risk evidence refuses before subprocess creation |
| Existing isolation-attestation fixtures | Existing isolated-mode refusal stays intact |
| `::test_untrusted_or_stale_policy_evidence_blocks` | No reuse of untrusted or expired proof |
| `::test_ambient_credentials_do_not_authorize_execution` | Privilege decisions remain external to the plugin |
| `tests/test_codex_executor.py` | Existing controlled-mode refusal remains intact |

Collect a concise operator-facing decision record; use the existing engineering history only for a durable approved boundary decision, not a new routine evidence file.
