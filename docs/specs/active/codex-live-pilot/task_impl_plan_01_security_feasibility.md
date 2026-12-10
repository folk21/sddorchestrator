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

Inspect `src/sddorchestrator/mo_models/{api.py,contract.md,codex_probe.py,registry.py,codex_cli.py,pilot_security.py,native_process.py}` and the public task/approval contracts in `mo_orchestration` and `mo_sdd`. Reuse the existing `PilotNativeProtectionEvidence`, `PilotNativeRiskApproval` and `PilotSecurityPreflight`. Focus regression changes on `tests/test_codex_pilot_security.py`, `tests/test_codex_probe.py` and the existing executor refusal tests. The manual governance increment resolves the decision questions; executable changes belong to the later native consolidation increment. Prior observations are in [engineering history](../../archive/engineering-history.md), not a second policy source.

## Focused feasibility decision

1. Enumerate the actual installed launcher and resolved executable components and the exact version-specific configuration inputs. For a wrapper, verify the executable it actually dispatches, not merely the wrapper stat. Hash approved non-secret policy files and executable bytes with bounded regular-file reads, rejecting unsafe or changing inputs. Distinguish content identity from authenticity; exclude credentials and authentication state from reads/digests. Treat unobservable managed inputs as unknown.
2. Reuse existing metadata, catalog and native write-denial observations. Investigate a supported version-matched effective configuration view or an independently enforced native policy for the actual `exec` path. Inspect the exact installed CLI help and applicable implementation where available. Do not invent flags, parse additional prose merely to accumulate matches, or rely on model assertions. Compare each observation to the finite eligibility matrix in the owning sub-spec.
3. Capture the exact policy/argv identity (including the actual schema digest and approved launch environment), source and protected-state identity, and independent issuer/approval binding. Revalidate them immediately before launch and before candidate handoff. Keep the current refusal behavior until a reviewed positive evidence path exists. If any required enforcement or model eligibility remains unobservable, return the missing control and the alternative-design decision; do not continue open-ended diagnostic work.
4. Use positive host-side read/write controls and harmless denied create/modify/delete fixtures under the selected enforcement mechanism. Record only sanitized results, not credentials, raw config or provider messages. A separate sandbox probe is corroboration, not necessarily proof of authenticated exec policy.

The existing `inspect_local_launch_review()` and `inspect_local_native_canary()` remain version-specific corroborating tools. Keep unsupported output/version fail-closed. The existing metadata-only model catalog is not model entitlement. Preserve the installed-version diagnostics and their separate output ceilings until a verified replacement is available. The consumed synthetic experiment is historical; do not invoke it again during this task.

## Verification inventory

| Fixture | Expected observation |
| --- | --- |
| Trusted host evidence and exact policy identity | Only matching independently established required controls can reach an eligible decision |
| Changed executable bytes, config bytes or managed policy | Refusal before launch even if stat/directory identity is unchanged |
| Missing effective policy, unsupported version or ambiguous model evidence | Explicit blocked outcome, no subprocess launch for a task |
| Stale, malformed or untrusted evidence and ambient login | Existing refusal behavior retained |
| Synthetic file protection and protected-state drift | Denied writes, positive read controls and no handoff on drift |
| Existing controlled-mode and registry tests | Strict tool-free refusal unchanged |

Record the remaining unknowns and exact decision. Do not mark T01 accepted from the governance edit or metadata results.
