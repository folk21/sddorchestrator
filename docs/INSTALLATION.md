---
type: Reference Guide
title: Local Installation
description: 'INSTALLATION: current repository reference and usage guidance.'
---
# Local Installation

## Requirements

- Python 3.12 or newer.
- Git for future repository workflows; the unpacked starter itself does not contain a `.git` directory.
- External `apatch` and Codex CLI only when an approved later-stage capability needs them. Neither is required by the bootstrap `doctor` command.

From the extracted `sddorchestrator/` directory:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
python -m sddorchestrator --version
python -m sddorchestrator doctor .
```

The package has no required runtime third-party dependencies in the scaffold. `.[dev]` installs the format, type, schema, and test tools.

## Project checks

```sh
sh ./run-tests.sh
sh ./run-format.sh
```

`run-format.sh` modifies source formatting; `run-tests.sh` is read-only. External `apatch` setup is described in [APATCH](APATCH.md). No Git branch, commit, remote, or credentials are created by extraction.
