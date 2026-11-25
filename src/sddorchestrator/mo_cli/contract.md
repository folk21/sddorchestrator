---
type: Module Contract
title: CLI Contract
description: Public bootstrap inspection and guarded manual context export commands.
---
# CLI Contract

`CliProtocol.run(argv)` returns `0` on success and `2` for failed inspection or
blocked operations. `doctor [root] [--json]` inspects required scaffolding and
optional tools without running a model, tests, `apatch` or Git mutations.

`context export <root> <destination> --authorization-file <path>` supports
repeatable `--owner`, `--dependency`, `--focused-test`, `--change-path`, and
`--no-feature-discovery`. It requires independently verified, Git-pinned
operator authorization and an eligible selected SDD task, then writes a new
private UTF-8 snapshot outside the checkout. Stale source, unsafe output,
invalid scope, missing approval or budget exhaustion fail with a bounded
`BLOCKED` code without logging source or prompts. Export never runs a model.

No live `task run` or public `apatch` execution command is exposed.
