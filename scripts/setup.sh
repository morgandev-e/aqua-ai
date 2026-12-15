#!/usr/bin/env bash
# One-command setup: creates .venv, installs dependencies, runs the test suite.
# Usage: bash scripts/setup.sh [--with-browser]   (from anywhere)
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-python3}"
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else "Aqua needs Python 3.12 or newer, found " + sys.version.split()[0])'
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements-sync.txt
if [ "${1:-}" = "--with-browser" ]; then
  .venv/bin/python -m pip install --quiet playwright
  .venv/bin/python -m playwright install chromium
fi
echo "Running tests..."
set +e
PYTHONPATH=core:tests .venv/bin/python -m unittest handoff_test
PYTHONPATH=core:tests .venv/bin/python tests/operation_suite.py 2>&1 | grep -E "^(Ran|OK|FAILED|FAIL:|ERROR:|Observed)"
set -e
echo "Setup done. Start Aqua with: bash scripts/run.sh"
