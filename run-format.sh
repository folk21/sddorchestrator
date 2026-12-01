#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1

. ./scripts/check-python.sh
select_check_python ruff

"$CHECK_PYTHON" -m ruff check --fix --no-cache src tests scripts tools/specs
"$CHECK_PYTHON" -m ruff format src tests scripts tools/specs
