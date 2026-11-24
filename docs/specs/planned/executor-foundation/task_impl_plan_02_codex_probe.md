---
type: GEN_CODE
title: MVP02-EF-T02 — Codex CLI Capability Discovery (Advisory)
description: Design an installation probe that cannot run a coding task.
area: CODE
runType: DEVELOP
---
# MVP02-EF-T02 — Codex CLI Capability Discovery (Advisory)

- **Normative task:** [MVP02-EF-T02](subspec.md#mvp02-ef-t02).

## Implementation design and file scope

**Inspect:** `mo_models/{api.py,contract.md,codex_cli.py}`, `mo_project/{api.py,contract.md}` and the existing `doctor` boundary through `mo_cli/api.py`. **Propose:** `src/sddorchestrator/mo_models/codex_probe.py`, necessary public API/contract additions, and `tests/test_codex_probe.py`.

### Probe shape and execution boundary

Inject a small trusted process-inspection transport and a clock for reproducible tests. Candidate probes read the resolved executable identity and version/help output through fixed bounded argv, a deadline, private output capture and no shell interpolation. The installed CLI may be absent; the current operator observation is `codex: command not found`, not a compatible capability. A version/help response alone must not assert tool-free isolation, model entitlement, or authorization to execute.

Represent missing binary, timeouts, malformed output, executable replacement and unsupported/unknown flags by stable reason codes and `UNKNOWN`/`UNSUPPORTED` fields. Avoid reading credentials, calling `codex login`, invoking `codex exec`, or consulting remote services as part of discovery. A later separately authorized live compatibility experiment is outside this plan.

### Test inventory

| Candidate test | Expected observation |
| --- | --- |
| `tests/test_codex_probe.py::test_missing_binary_reports_unknown_without_spawn` | No subprocess when CLI cannot be resolved |
| `::test_identity_change_invalidates_evidence` | Changed executable does not inherit previous capabilities |
| `::test_version_only_does_not_prove_tool_free_mode` | Version success leaves tool-free eligibility unknown |
| `::test_probe_timeout_and_output_bound` | Fail closed on untrusted or excessive output |
| `::test_probe_does_not_mutate_repository_or_git` | No observed project, Git or apatch effects |
