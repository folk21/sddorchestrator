---
type: GEN_CODE
title: MVP02-LP-T01 — Security and CLI Feasibility (Advisory)
description: Investigate installed CLI contracts and isolation evidence without granting model execution.
area: CODE
runType: DEVELOP
---
# MVP02-LP-T01 — Security and CLI Feasibility (Advisory)

- **Normative task:** [MVP02-LP-T01](subspec.md#mvp02-lp-t01).

## Implementation design and file scope

**Inspect:** `src/sddorchestrator/mo_models/{api.py,contract.md,codex_probe.py,registry.py,codex_cli.py}`, `src/sddorchestrator/mo_orchestration/{api.py,approval.py}`, and the current SDD task/approval contracts. **Candidate changes after authorization:** CODE-owned typed preflight/evidence definitions in `mo_models/api.py` and `mo_models/contract.md`, with focused fake-evidence tests in `tests/test_codex_pilot_security.py`. Avoid touching the blocked executor during feasibility research.

### Feasibility procedure

Inspect locally verified `codex --version`/`codex exec --help` evidence and version-specific machine-event documentation without invoking a coding model. Record whether the host can enforce disposable-root, filesystem, network, credential and process containment independently of Codex flags. Design a typed attestation with issuer, trusted policy ID, bounded expiry and workspace identity; distinguish actual host enforcement from plugin-reported claims. Identify authentication material available inside the proposed execution boundary without copying ambient configuration into it. Do not fabricate evidence or enable `ISOLATED_AGENT` as a side effect of metadata observation.

### Boundary and regression inventory

| Candidate fixture | Expected observation |
| --- | --- |
| `tests/test_codex_pilot_security.py::test_missing_isolation_attestation_blocks` | Preflight refuses before subprocess creation |
| `::test_untrusted_or_stale_policy_evidence_blocks` | No reuse of untrusted or expired proof |
| `::test_ambient_credentials_do_not_authorize_execution` | Privilege decisions remain external to the plugin |
| `tests/test_codex_executor.py` | Existing controlled-mode refusal remains intact |

Collect a concise operator-facing decision record; use the existing engineering history only for a durable approved boundary decision, not a new routine evidence file.
