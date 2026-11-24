#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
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

printf '%s\n' '==> Bootstrap and architecture tests'
run_with_heartbeat python3 -B -m unittest discover -s tests -p 'test_*.py' -v
printf '%s\n' '==> Pytest'
run_with_heartbeat python3 -B -m pytest -p no:cacheprovider tests
printf '%s\n' '==> Ruff check'
run_with_heartbeat python3 -m ruff check --no-cache src tests scripts
printf '%s\n' '==> Ruff format check'
run_with_heartbeat python3 -m ruff format --check src tests scripts
printf '%s\n' '==> Pyright strict type check'
run_with_heartbeat python3 -m pyright --project pyproject.toml
