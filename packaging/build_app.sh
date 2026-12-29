#!/bin/bash
# Build the double-clickable "Linnie Finances.app" with PyInstaller.
#
# PyInstaller builds for the Mac it runs on: an Apple Silicon Mac makes an
# Apple Silicon app, an Intel Mac makes an Intel app. Only Apple Silicon has
# been tested. Needs `pip install -r requirements-dev.txt` first.
#
# Usage (from the repo root):
#   ./packaging/build_app.sh
#
# Output: dist/Linnie Finances.app

set -euo pipefail

cd "$(dirname "$0")/.."

if [[ "$(uname -m)" != "arm64" ]]; then
  echo "warning: not running on arm64 (uname -m says $(uname -m))." >&2
  echo "The app will only run on Macs like this one, and that hasn't been tested." >&2
fi

rm -rf build dist

pyinstaller \
  --windowed \
  --name "Linnie Finances" \
  --add-data "app/templates:app/templates" \
  --add-data "app/static:app/static" \
  --osx-bundle-identifier "com.linniefinances.app" \
  desktop.py

echo
echo "Built: dist/Linnie Finances.app"
echo "Try it: open 'dist/Linnie Finances.app'"
