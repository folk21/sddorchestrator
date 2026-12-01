#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1

. ./scripts/check-python.sh
select_check_python yaml jsonschema ruff pyright pytest
export PYTHONPATH="${PWD}/src${PYTHONPATH:+:${PYTHONPATH}}"

run_with_heartbeat() {
    "$@" &
    check_pid=$!
    (
        timer_pid=
        trap 'if [ -n "$timer_pid" ]; then kill "$timer_pid" 2>/dev/null || :; fi; exit 0' INT TERM
        while kill -0 "$check_pid" 2>/dev/null; do
            sleep 10 &
            timer_pid=$!
            wait "$timer_pid" || exit 0
            timer_pid=
            if kill -0 "$check_pid" 2>/dev/null; then
                printf '\n%s\n' '==> Check still running (no result implied)'
            fi
        done
    ) &
    heartbeat_pid=$!
    check_status=0
    wait "$check_pid" || check_status=$?
    kill "$heartbeat_pid" 2>/dev/null || :
    wait "$heartbeat_pid" 2>/dev/null || :
    return "$check_status"
}

printf '%s\n' '==> SDD structural validation'
run_with_heartbeat "$CHECK_PYTHON" -B tools/specs/validate_docs.py
run_with_heartbeat "$CHECK_PYTHON" -B tools/specs/validate_state.py
printf '%s\n' '==> Ruff check'
run_with_heartbeat "$CHECK_PYTHON" -m ruff check --no-cache src tests scripts tools/specs
printf '%s\n' '==> Ruff format check'
run_with_heartbeat "$CHECK_PYTHON" -m ruff format --check src tests scripts tools/specs
printf '%s\n' '==> Pyright strict type check'
run_with_heartbeat "$CHECK_PYTHON" -m pyright --project pyproject.toml
printf '%s\n' '==> Pytest (unit, architecture and integration)'
run_with_heartbeat "$CHECK_PYTHON" -B -m pytest -p no:cacheprovider tests
