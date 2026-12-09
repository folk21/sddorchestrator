---
type: GEN_CODE
title: MVP02-LP-T08 — Project Configuration and Inspection (Advisory)
description: Separate target structure inspection, Git marker discovery and trusted host-tool diagnostics.
area: CODE
runType: DEVELOP
---
# MVP02-LP-T08 — Project Configuration and Inspection (Advisory)

- **Normative task:** [MVP02-LP-T08](subspec.md#mvp02-lp-t08).

## Implementation design and file scope

Inspect `src/sddorchestrator/mo_project/{api.py,contract.md,inspector.py,paths.py,source.py}`, `mo_cli/{api.py,contract.md,runner.py}`, `bootstrap.py`, and the public Git reader interfaces in `mo_sdd/api.py` and `mo_apatch/api.py`. Read `tests/test_project_inspection.py`, `tests/test_cli.py`, `tests/test_project_path_policy.py` and the external target fixture. Reuse existing `TargetLayout` and `parse_target_layout` where compatible; inspect current configuration consumers and packaging before choosing the precise file/schema extension.

## Procedure

1. Define typed structural requirements and host-tool requirements separately. Prefer extending the existing optional `docs/specs/project-layout.json` contract for target structure, with a neutral documented default and bounded validation. If a packaged declarative default or separate trusted operator file is needed for host requirements, choose one explicit source/precedence and test installed-package availability. Do not require a Python manifest or a repository-specific umbrella filename in a generic target. Do not introduce duplicate layout authority or read credentials. Reject malformed, duplicate, unsafe and oversized settings; configuration never expands source disclosure, change or tool privileges.
2. Separate required-file inspection, root/marker observation, tool availability and report assembly. A filesystem-only marker observation must be named as such; `shutil.which` is discovery, not trusted executable or capability verification. Keep default `doctor` non-executing. Where a workflow already needs verified Git identity, reuse the existing Git reader via composition; do not import another module's private adapter or create a third Git inspection pipeline.
3. Preserve the existing report envelope and exit semantics where possible. Explicitly document any corrected label/field change and migration implications; do not retain misleading `git_checkout` success solely for compatibility. Distinguish missing optional tools, required tool failures, malformed configuration and missing structure. Keep project inspection independent of the orchestrator's own installation checks.
4. Exercise a configured non-Python fixture and the orchestrator's own layout, missing/invalid paths, symlinks and malformed configuration, missing optional/required tools, directory versus worktree-file marker, and an invalid `.git` marker. Spy on process creation to verify the default doctor does not execute Git, Codex, apatch or tests. Run focused tests, Ruff and Pyright; update CODE-owned contracts with the chosen configuration/report semantics and defer full operator-guide sync to T04.

No automatic apatch generalization, new executor profile system or new security-policy authority is part of this task.
