#!/bin/sh
set -eu
cd "$(dirname "$0")"

if [ "${1:-}" = "--offline-conda" ]; then
    conda_python="${LEARNING_GAP_CONDA_PYTHON:-/opt/anaconda3/bin/python}"
    if [ ! -x "$conda_python" ]; then
        printf '%s\n' 'Set LEARNING_GAP_CONDA_PYTHON to the Python executable in your existing Anaconda installation.' >&2
        exit 1
    fi
    if [ ! -d .venv-verify ]; then
        "$conda_python" -m venv --system-site-packages .venv-verify
    fi
    app_python=.venv-verify/bin/python
else
    command -v python3.12 >/dev/null 2>&1 || {
        printf '%s\n' 'Install Python 3.12 and make python3.12 available on PATH.' >&2
        exit 1
    }
    destination=.venv
    if [ -e "$destination" ] && ! "$destination/bin/python" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' >/dev/null 2>&1; then
        destination=.venv-py312
    fi
    app_python="$destination/bin/python"
    if [ ! -e "$destination" ]; then
        python3.12 -m venv "$destination"
    fi
    if ! "$app_python" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))'; then
        printf 'Cannot reuse %s. Set LEARNING_GAP_PYTHON to a working Python environment.\n' "$destination" >&2
        exit 1
    fi
    "$app_python" -m pip install -r requirements-installer.txt
    "$app_python" -m pip install -r requirements.txt
    "$app_python" -m pip check
fi

"$app_python" scripts/check_python.py
"$app_python" -m database init
printf 'Setup complete using %s. Run sh start_macos.sh.\n' "$app_python"
