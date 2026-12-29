#!/bin/bash
# Sets up Linnie Finances the first time, then opens it.
# macOS: a native window. Linux: your browser.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
if ! "$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
  echo "Linnie Finances needs Python 3.10 or newer. Get it from https://www.python.org/downloads/ and run this again." >&2
  exit 1
fi

if [[ ! -f .venv/.ready || requirements.txt -nt .venv/.ready ]]; then
  echo "Setting up. This takes a minute the first time."
  "$PYTHON" -m venv .venv
  .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
  touch .venv/.ready
fi

if [[ "$(uname -s)" == "Darwin" ]]; then
  exec .venv/bin/python desktop.py
fi
echo "Open http://127.0.0.1:${PORT:-5050} in your browser. Press Ctrl+C here to stop."
exec .venv/bin/python run.py
