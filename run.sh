#!/usr/bin/env bash
# Start the API and the frontend, then open the application in a browser.
#     ./run.sh --no-browser
set -euo pipefail
cd "$(dirname "$0")"

PY=python3
if [ -x app/.venv/bin/python ]; then PY=app/.venv/bin/python; fi
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; fi

exec "$PY" scripts/run_dev.py "$@"
