---
type: Module Overview
title: SDD Orchestrator
description: Current local SDD orchestration components, supported CLI and project guides.
---
# SDD Orchestrator

SDD Orchestrator is a local, specification-driven controller for bounded coding
work. It separates developer authorization, source-context preparation, model
execution, proposed code changes, external `apatch` operations and durable run
evidence. The long-term goal is lower-cost task implementation without delegating
project policy or Git authority to a model.

**Current state:** modules for SDD task selection, bounded context assembly,
structured model replies, ChangeSet validation, ZIP handoff, guarded local
`apatch` operations, SQLite evidence and a dependency-injected single-task loop
are present. The public CLI supports `doctor`, `--version` and guarded manual
`context export`. **It does not offer a live `task run` command.** The Codex CLI
executor deliberately returns `TOOL_FREE_ISOLATION_UNVERIFIED` without launching
Codex. The library also contains draft `ExecutorPlugin`/capability DTOs,
a metadata-only `CodexCliProbe` and a trusted, refusal-only executor registry.
These do not add a CLI command or authorize running a model. Luna/Sol routing,
context sessions and adaptive checks remain proposals, not operational features.
The injected library loop pins task identity and authorized write scope when
additional context is requested. Its SQLite evidence store blocks successful
review transitions when external operation outcomes remain unresolved; these
guards do not establish live executor or `apatch` compatibility.

Implementation is not the same as acceptance. The normative
[active sub-specification](docs/specs/active/task-execution-loop/subspec.md)
and [checkpoint](docs/specs/STATE.json) still record only T01 as explicitly
authorized; T02-T11 remain DRAFT in the repository documents. Local PATCHes,
commits, pushes or green tests do not change that approval state or establish
feature acceptance. The [feature cross-reference](docs/specs/feature-cross-ref.yaml)
uses `partial` for implemented-but-unaccepted surfaces.

## Install and inspect

Python 3.12+ is required. From a local checkout:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
python -m sddorchestrator --version
python -m sddorchestrator doctor .
```

`doctor` inspects local prerequisites; it does not invoke models, tests or
`apatch`. An extracted starter archive is not necessarily a Git repository.
See [installation details](docs/INSTALLATION.md).

## Available CLI workflow

`context export` selects the current SDD task through the real authorization
and Git gates, builds a bounded, source-hashed context, and writes a private
UTF-8 file **outside** the repository. It takes a separately supplied,
Git-pinned operator approval file, not a self-approval flag. If the selected
task is DRAFT, or the checkpoint/approval does not match, the command refuses
to export.

For syntax, scope selectors, approval-file requirements and limitations see
[installation and manual export](docs/INSTALLATION.md) and the
[CLI contract](src/sddorchestrator/mo_cli/contract.md).

## Optional Codex installation discovery (library only)

`mo_models.codex_probe.CodexCliProbe` can inspect an optional local `codex`
installation by running only `codex --version` and `codex exec --help` in a
private temporary directory with a restricted environment. It records the
observed version and a stat-based executable fingerprint, but leaves model
entitlement, structured output, usage reporting and tool-free isolation
`UNKNOWN`. The pre-execution `TrustedExecutorRegistry` checks trusted selection,
SDD authorization and installation evidence, then still refuses live execution;
`CodexCliExecutor` does not spawn Codex. A successful manual Codex smoke test
or `--sandbox read-only` does not establish tool-free isolation. See the
[optional inspection procedure](docs/INSTALLATION.md#optional-codex-discovery).

These components belong to the unselected
[Executor Foundation draft](docs/specs/planned/executor-foundation/subspec.md).
Their presence in source code is not workstream activation, acceptance or
permission for an automated run.

## Draft Live Codex Pilot (offline library only)

The [Live Codex Pilot draft](docs/specs/planned/codex-live-pilot/subspec.md)
has candidate T01-T03 library interfaces, not an approved live runner:

- `PilotSecurityPreflight` inspects task and claimed containment evidence, but
  **always returns `BLOCKED`**. Its shape and freshness checks are not
  independent proof of filesystem, network, process or credential isolation.
- `inspect_pilot_capture` classifies **already captured** Codex JSONL events
  with bounded limits and explicit unknown/failure outcomes.
  `RefusalOnlyCodexPilotTransport` does not start a process or workspace.
- `PilotProposalReviewer` checks task/source identity and can pass a validated
  candidate to the existing review-only ZIP producer **only after** an
  independently trusted, successful security decision. The built-in preflight
  never grants that decision; fake positive gates are test seams, not an
  operational execution path.

There is no approved live workspace adapter, credential injection, isolated
`codex exec` invocation, or public `task run` command. Codex CLI metadata help
showing `--json` does not verify safe execution, structured event compatibility
or model entitlement. Any future live attempt requires separate developer
authorization, independently attested disposable containment and task-pinned
review gates. See [installation and pilot boundaries](docs/INSTALLATION.md#draft-live-codex-pilot-boundaries)
and [pilot verification](docs/TESTS.md#live-codex-pilot-regression-inventory-draft).

The developer chose a **separate offline-only foundation release** following
operator-reported successful post-commit checks. The full Live Codex Pilot is
still `DRAFT`, and publishing this bounded library subset does not approve
live execution, SDD tasks or feature acceptance. The
[scoped release boundary](docs/specs/planned/codex-live-pilot/subspec.md#scoped-offline-foundation-release-decision-2026-11-24)
requires final checks on the release commit before external publication.

## Implementation boundaries

The provider-neutral library can compose an authorized selected task, context,
model result, validated ChangeSet, ZIP and SQLite evidence with injected
adapters. An emitted ZIP has status `REVIEW_REQUIRED`, not accepted or merged.
Optional external local `apatch` activity requires explicit approval and
reconciliation; uncertain effects remain `UNKNOWN`. There is no general
self-healing loop, multi-task scheduler, automatic model selection or authorized
live agent workspace in this version. Public interfaces and limitations live
in each `src/sddorchestrator/mo_*/contract.md`.

External `apatch` remains the only Git/check lifecycle owner. This repository
never treats a successful model response as permission to apply, commit, push
or merge. See [external apatch guidance](docs/APATCH.md) and
[verification policy](docs/TESTS.md).

## Project documentation

- [Installation and context export](docs/INSTALLATION.md)
- [Verification and stage policy](docs/TESTS.md)
- [External apatch integration](docs/APATCH.md)
- [Feature catalog](docs/FEATURES.md)
- [Specification index](docs/specs/README.md)
- [Repository engineering guidance](AGENTS.md)
