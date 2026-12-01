# Sourced by the canonical check and format launchers after entering the repository root.
# Do not silently select a global Python or install dependencies.
select_check_python() {
    if [ -n "${SDDO_PYTHON:-}" ]; then
        CHECK_PYTHON=$SDDO_PYTHON
    elif [ -n "${VIRTUAL_ENV:-}" ]; then
        CHECK_PYTHON=$VIRTUAL_ENV/bin/python3
    else
        CHECK_PYTHON=$PWD/.venv/bin/python3
    fi
    case "$CHECK_PYTHON" in
        /*) ;;
        *) printf '%s\n' 'SDDO_PYTHON must be an absolute executable path.' >&2; return 1 ;;
    esac
    if [ ! -f "$CHECK_PYTHON" ] || [ ! -x "$CHECK_PYTHON" ]; then
        printf '%s\n' "Check interpreter unavailable: $CHECK_PYTHON" \
            'Activate the project environment or set SDDO_PYTHON to an absolute Python path.' \
            'See docs/INSTALLATION.md for environment setup.' >&2
        return 1
    fi
    "$CHECK_PYTHON" -B - "$@" <<'PY'
import importlib.util
import shlex
import sys

if sys.version_info < (3, 12):
    print("Python 3.12 or newer is required.", file=sys.stderr)
    sys.exit(1)
print("==> Check interpreter: " + sys.executable + " (" + sys.version.split()[0] + ")", flush=True)
missing = [name for name in sys.argv[1:] if importlib.util.find_spec(name) is None]
if missing:
    print("Missing check dependencies: " + ", ".join(missing), file=sys.stderr)
    print("Install dev dependencies in the selected environment:", file=sys.stderr)
    print("  " + shlex.quote(sys.executable) + " -m pip install -e '.[dev]'", file=sys.stderr)
    sys.exit(1)
PY
}
