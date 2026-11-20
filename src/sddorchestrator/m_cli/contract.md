---
type: Module Contract
title: CLI Contract
description: Public module behavior, stable API and integration boundaries for m_cli.
---
# CLI Contract

**Public API:** `sddorchestrator.m_cli.api`.

`CliProtocol.run(argv)` parses commands, writes a user-facing response to stdout, emits a small status event through the injected logging port, and returns `0` for successful inspection or `2` for incomplete required scaffold files. `doctor --json` produces one JSON object on stdout. Missing optional tools are informational. The bootstrap CLI never runs an external program, writes repository files, or performs SDD task execution.
