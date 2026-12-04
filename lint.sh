#!/usr/bin/env bash

set -e

if [[ -z "${PYTHON:-}" ]]; then
    if command -v python >/dev/null 2>&1; then
        PYTHON="python"
    else
        PYTHON="python3"
    fi
fi
PYTHON_EXE="$("${PYTHON}" -c 'import sys; print(sys.executable)')"

SOURCES="mhcgnomes scripts tests deploy.py release_utils.py"

echo "Running ruff check..."
"${PYTHON_EXE}" -m ruff check $SOURCES

echo "Running ruff format check..."
"${PYTHON_EXE}" -m ruff format --check $SOURCES

echo "Running ty check..."
"${PYTHON_EXE}" -m ty check --python "${PYTHON_EXE}" --error-on-warning

echo "All checks passed!"
