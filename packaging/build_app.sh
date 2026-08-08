#!/bin/bash
# Build the double-clickable "Linnie Finances.app" with PyInstaller.
#
# Apple Silicon (arm64) only, per the captain's direction - both real
# users are on Apple Silicon Macs, so this deliberately doesn't attempt a
# universal2/Intel build. Run this on an Apple Silicon Mac with the dev
# dependencies installed (`pip install -r requirements-dev.txt`).
#
# Usage (from the repo root):
#   ./packaging/build_app.sh
#
# Output: dist/Linnie Finances.app

set -euo pipefail

cd "$(dirname "$0")/.."

if [[ "$(uname -m)" != "arm64" ]]; then
  echo "warning: not running on arm64 (uname -m says $(uname -m))." >&2
  echo "PyInstaller builds for the architecture it runs on - v1 targets Apple Silicon only." >&2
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
