#!/bin/sh
set -eu
cd "$(dirname "$0")"

launch() {
    python_executable=$1
    shift
    case "${1:-}" in
        --print-python) "$python_executable" -c 'import sys; print(sys.executable)' ;;
        start|restart)
            "$python_executable" -m database init
            exec "$python_executable" scripts/macos_service.py "$@" ;;
        stop|status) exec "$python_executable" scripts/macos_service.py "$@" ;;
        *)
            "$python_executable" -m database init
            exec "$python_executable" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502 "$@" ;;
    esac
}

if [ -n "${LEARNING_GAP_PYTHON:-}" ]; then
    if "$LEARNING_GAP_PYTHON" scripts/check_python.py; then
        launch "$LEARNING_GAP_PYTHON" "$@"
        exit
    fi
    printf '%s\n' 'LEARNING_GAP_PYTHON must point to Python 3.12 or newer with the application dependencies.' >&2
    exit 1
fi

active_python=
if [ -n "${VIRTUAL_ENV:-}" ]; then
    active_python="$VIRTUAL_ENV/bin/python"
fi
system_preferred=$(command -v python3.12 || true)
system_default=$(command -v python3 || true)
for preference in --preferred ""; do
    for candidate in .venv-py312/bin/python .venv/bin/python .venv-clean/bin/python .venv-verify/bin/python \
            "$active_python" "$system_preferred" "$system_default"; do
        if [ -x "$candidate" ] && "$candidate" scripts/check_python.py $preference >/dev/null 2>&1; then
            launch "$candidate" "$@"
            exit
        fi
    done
done

printf '%s\n' 'No usable Python environment found. Run sh setup_macos.sh.' >&2
exit 1
