---
type: Module Contract
title: CLI Contract
description: Public bootstrap inspection and guarded manual context export commands.
---
# CLI Contract

**Public API:** `sddorchestrator.mo_cli.api`.

`CliProtocol.run(argv)` parses operator commands and returns `0` on success or
`2` for incomplete scaffolds or blocked context exports. `doctor [root] --json`
reports structural checks and optional-tool availability with no model,
`apatch`, test or Git mutations. The composition root lazily wires SDD adapters
only when a context command is selected, preserving the bootstrap health check
without optional model transport dependencies.

`context export <root> <destination> --authorization-file <absolute-path>`
accepts optional repeatable `--owner`, `--dependency`, `--focused-test` and
`--change-path` selectors, and `--no-feature-discovery`. It calls the trusted
`TaskSelector` and bounded `ContextBuilder` with an operator-owned Git-pinned
approval decision, then writes the exact private UTF-8 source snapshot outside
the checkout. It cannot turn a DRAFT task into an approved one. Invalid task,
missing approvals, stale source, budget exhaustion and unsafe destinations
report a stable `BLOCKED` code; neither prompts nor source contents appear in
normal stderr events. `context export` never starts a model or runs a test.

A live task execution CLI command is intentionally not exposed until the
approved tool-isolation, apatch compatibility and user authorization gates have
been resolved. The provider-neutral library composition lives in
`mo_orchestration` and may be exercised with injected fixture adapters.
