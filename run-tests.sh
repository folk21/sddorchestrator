#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="${PWD}/src${PYTHONPATH:+:${PYTHONPATH}}"

printf '%s\n' '==> Bootstrap and architecture tests'
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
printf '%s\n' '==> Pytest'
python3 -B -m pytest -p no:cacheprovider tests
printf '%s\n' '==> Ruff check'
python3 -m ruff check --no-cache src tests scripts
printf '%s\n' '==> Ruff format check'
python3 -m ruff format --check src tests scripts
printf '%s\n' '==> Pyright strict type check'
python3 -m pyright --project pyproject.toml
