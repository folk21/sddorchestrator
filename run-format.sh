#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1

python3 -m ruff check --fix --no-cache src tests scripts tools/specs
python3 -m ruff format src tests scripts tools/specs
