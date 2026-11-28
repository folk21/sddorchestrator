---
type: GEN_CODE
title: MVP02-BT-T08 — CLI Composition Plan (Advisory)
description: Expose explicit impl-tasks parameters and truthful operator reports without widening permissions.
area: CODE
runType: DEVELOP
---
# MVP02-BT-T08 — CLI Composition Plan (Advisory)

- **Normative task:** [MVP02-BT-T08](subspec.md#mvp02-bt-t08).

## Source and ownership

**Read:** `src/sddorchestrator/mo_cli/{api.py,contract.md,runner.py}`, `src/sddorchestrator/{bootstrap.py,__main__.py}`, `pyproject.toml`, `mo_orchestration/{api.py,contract.md}`, `mo_project/{api.py,contract.md}`, `mo_logging/{api.py,contract.md}`, `tests/{test_cli.py,test_project_inspection.py}`. **Candidate CODE changes:** CLI parser, bootstrap composition, command registration, `pyproject.toml` entrypoint and focused tests. Keep `doctor` and `context export` backward compatible.

## Candidate design

- Support `sddo action=impl-tasks iterations=4 retryOnFail=2 executor=codex workModel=luna retryModel=sol` in the current working directory. Optionally expose an equivalent explicit subcommand, but do not introduce a second independent parser. Reject unknown action keys, repeated conflicting fields, negative/oversized limits, unsupported executors and model aliases.
- Derive the repository root from the verified working directory/explicit safe override, not from a model response. Inject trusted authorization, registered executor/profile resolver, context/handoff validators, installed `apatch` client and private journal through the composition root.
- Provide a read-only preview/status option for operators when runtime prerequisites are unapproved; a blocked live path must not partially run a model or apply a patch.
- Print the session ID, current task, attempted/remaining tasks, committed/check outcomes, retry budget, terminal reason and private report path. Use nonzero conventional exit codes for `BLOCKED`, `UNKNOWN` and failed checks, with no raw prompt or secret output.
- `sddo` remains a convenience console alias to the same implementation; no background daemon, unattended network publication or independent Git commands are added.

## Verification inventory (to author, not to run in DEVELOP)

| Fixture | Expected result |
| --- | --- |
| `test_impl_tasks_key_value_cli_is_bounded` | Correct parsing and rejection of unknown keys |
| `test_cli_refuses_unapproved_codex_without_side_effects` | Block before model or apatch launch |
| `test_cli_report_uses_durable_session_status` | Accurate terminal output and report path |
| `test_existing_doctor_and_context_export_unchanged` | Prior public commands preserved |
