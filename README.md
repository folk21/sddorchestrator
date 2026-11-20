---
type: Module Overview
title: SDD Orchestrator
description: Project introduction, quick start and documentation index.
---
# SDD Orchestrator

SDD Orchestrator is a planned local controller for implementing approved SDD tasks with smaller coding models, validating changes, coordinating `apatch`, and preserving evidence for later review by a stronger model and the developer.

**Current status: foundation scaffold, not an implementation of the SDD task execution loop.** MVP-01 is approved for implementation and `MVP01-T01` (local CLI and `apatch` feasibility) is selected and authorized. The broader umbrella roadmap and tasks T02–T11 remain draft proposals; no feature has been accepted. Tasks are normative sections of the selected `subspec.md`, with separate advisory plans. Requirements, implementation, and acceptance are separate decisions.

## Intended workflow

1. The developer and a strong model author an umbrella specification, active sub-specification, and individual task requirements/plans.
2. The orchestrator selects one authorized task and supplies a bounded context to the chosen executor.
3. Controlled mode requests edits from a model without granting file/shell tools; agent mode may use a separately isolated coding agent for complex work.
4. The orchestrator validates a unified change set, prepares a compatible ZIP handoff, and uses the existing external `apatch` lifecycle for checks and Git operations.
5. Results, logs, usage telemetry, review evidence, and documentation-impact notes are retained for subsequent tasks and scope review.

Neither model output nor a passing check constitutes developer acceptance.

## What this scaffold contains

- A small, working CLI with `doctor` and `--version` commands.
- Typed module boundaries (`m_*` with `api.py` and consumer-facing `contract.md`).
- Structured event logging to stderr (no source contents or secrets in ordinary events).
- A draft SDD document tree with `STATE.json`, JSON schemas, and a feature cross-reference.
- Strict module/architecture tests plus a standard formatter and check entrypoint.

It does **not** yet execute coding tasks, call Codex CLI, run `apatch`, maintain SQLite job state, or schedule tests. These are future approved implementation stages, not capabilities implied by the scaffold.

## Quick start

Python 3.12+ is required. From this repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
python -m sddorchestrator --version
python -m sddorchestrator doctor .
sh ./run-tests.sh
```

The `doctor` command checks the local documentation scaffold and reports optional external tool discovery. A newly extracted archive is not a Git checkout; that is reported as informational rather than as a failure.

See [Installation](docs/INSTALLATION.md), [Tests](docs/TESTS.md), [Feature catalog](docs/FEATURES.md), and [Specification index](docs/specs/README.md).

## Architectural boundaries

Each direct child package under `src/sddorchestrator/` begins with `m_` and owns an `api.py` and `contract.md`. Other modules import public APIs only. The package-level composition root is the sole exception for wiring concrete implementations. See [AGENTS.md](AGENTS.md).

## External `apatch`

`apatch` is a separate developer-controlled tool, not vendored code. The **initial archive is not an `apatch` PATCH ZIP**: unpack it to obtain the `sddorchestrator/` directory, then initialize the repository under your own Git workflow. Later incremental changes may use `apatch` ZIP handoffs. See [integration guidance](docs/APATCH.md).
