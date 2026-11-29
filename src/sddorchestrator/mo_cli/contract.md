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

## Batch command

Both console aliases (`sddo` and `sddorchestrator`) dispatch the same parser.
From the repository root, `action=impl-tasks iterations=4 retryOnFail=2
executor=codex workModel=luna retryModel=sol` requires all five execution
parameters. Duplicate or unknown keys, unsupported aliases/executors and
invalid budgets are refused before runtime dispatch. `iterations` is 1–32;
`retryOnFail` is 0–8. Optional `maxContextRounds` (0–2), `maxArchiveBytes`
(1–2097152), `maxSessionModelCalls` (1–1024) and `maxSessionSeconds` (1–86400)
are further constrained by the trusted runtime policy. Defaults are 2,
1048576, 128 and 3600 respectively. Aliases are logical names, not model IDs.

`mode=preview` validates syntax and checkout identity and displays the requested
limits without evaluating or creating authorization, a session or a model call.
`action=impl-tasks mode=status sessionId=ID` reads an existing private journal
and, if available and matching, its existing terminal report. It never creates
or migrates a store, writes reports, resumes operations or checks live apatch
status. Run mode accepts an optional `sessionId` for an existing session; the
trusted host must supply the same pinned envelope on resume. The default
launcher refuses all run requests with `BATCH_LIVE_EXECUTION_UNAVAILABLE`:
there is no independently approved live worker, authorization source or
initial-branch/recovery adapter. An independently authorized host may inject
the typed service and trusted adapters; CLI fields are not grants.

Batch output is a JSON object with recorded task/attempt and check/commit
outcomes, remaining task and retry budgets, session ID, terminal reason and
private report path where available. A missing report or reason remains
explicitly unavailable; a recoverable running session has no terminal report.
`remaining_tasks` counts uncommitted slots, not guaranteed eligible tasks.
`CONFIRMED` describes recorded operation evidence, not a fresh check of Git or
apatch. Unknown effects remain `UNKNOWN`. Exit status is 0 only for a recorded
`LIMIT_REACHED` result with no report error; preview, blocked, incomplete,
failed and unknown outcomes use 2. Developer acceptance is not tracked by
this CLI. No publication or SDD checkpoint mutation is available.
