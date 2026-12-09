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

**Current state:** the single-task library and offline batch foundation provide
Git-pinned SDD selection, bounded tracked-only context, candidate validation and verified ZIP
handoffs, local `apatch` planning, and durable SQLite evidence. Both `sddo` and
`sddorchestrator` expose `doctor`, `--version`, guarded `context export`, and
batch `impl-tasks` preview/status. The default batch run is **BLOCKED** with
`BATCH_LIVE_EXECUTION_UNAVAILABLE`; no live `task run` is available. Trusted
Luna/Sol profile resolution and bounded repair coordination exist as library
interfaces, not verified live model execution. Context caching and adaptive
verification remain proposals.

The developer accepted the bounded offline [stabilization workstream](docs/specs/archive/workstreams/architecture-stabilization/subspec.md).
[Executor Foundation](docs/specs/archive/workstreams/executor-foundation/subspec.md) is accepted in its offline scope. [Live Codex Pilot](docs/specs/active/codex-live-pilot/subspec.md) is approved for manual offline alignment before native transport consolidation. T06 is selected in the blocked automated-dispatch checkpoint; T01 native-policy evidence remains unresolved and the first synthetic attempt failed. Other execution workstreams remain suspended. The [checkpoint](docs/specs/STATE.json) and [specification index](docs/specs/README.md) own current selection; neither passing checks nor committed code grants live execution or product-wide feature acceptance.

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
to export. The current BLOCKED feasibility checkpoint is not dispatchable. The
selectors use data-driven task metadata and repository-pinned authorization.

For syntax, scope selectors, approval-file requirements and limitations see
[installation and manual export](docs/INSTALLATION.md) and the
[CLI contract](src/sddorchestrator/mo_cli/contract.md).

## Batch CLI (offline)

From the target Git repository root, after installing or refreshing the package:

```sh
sddo action=impl-tasks iterations=4 retryOnFail=2 executor=codex workModel=luna retryModel=sol mode=preview
```

Preview returns `BLOCKED` / `BATCH_PREVIEW_ONLY` (exit 2) with requested
limits when checkout inspection succeeds; it does not authorize or run a task.
Existing private sessions can be inspected with
`sddo action=impl-tasks mode=status sessionId=ID`. Neither command starts a
model or `apatch`. See the [batch CLI guide](docs/INSTALLATION.md#batch-cli-offline)
for limits, status interpretation and the remaining live gates.

## Library and execution boundaries

The offline single-task, batch and pilot paths share guarded model dispatch,
context identity checks and candidate validation/review publication. Their
outer coordination, retries and evidence policies are not fully unified.
Target layouts support configurable source/test roots and public entrypoints;
non-Python batch targets use a declared module graph. See the
[context contract](src/sddorchestrator/mo_context/contract.md).

Git provenance is not permission to disclose source. Model dispatch requires
independent host read grants, and a review ZIP does not authorize application.
Native Codex is the intended first live mode, but the production executor and
preflight still refuse. See [installation and pilot limits](docs/INSTALLATION.md)
and [external apatch](docs/APATCH.md). Local automated application, remote
publication and feature acceptance require separate authorization and evidence.

## Project documentation

- [Installation and context export](docs/INSTALLATION.md)
- [Verification and stage policy](docs/TESTS.md)
- [External apatch integration](docs/APATCH.md)
- [Feature catalog](docs/FEATURES.md)
- [Specification index](docs/specs/README.md)
- [Repository engineering guidance](AGENTS.md)
