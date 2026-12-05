#!/usr/bin/env bash
# Vendor the Python dependencies into py_modules/ (Decky adds it to sys.path).
# Wheels are fetched for the Steam Deck: x86_64 Linux and the Python version
# Decky Loader is built with (3.14 at the time of writing; override with PYVER).
set -euo pipefail
cd "$(dirname "$0")/.."

PYVER="${PYVER:-3.14}"
PIP="${PIP:-python3 -m pip}"

# Remove previously vendored packages, keep our own sources.
find py_modules -mindepth 1 -maxdepth 1 ! -name claude_deck -exec rm -rf {} +

$PIP install \
  --quiet \
  --target py_modules \
  --platform manylinux2014_x86_64 \
  --platform manylinux_2_17_x86_64 \
  --platform manylinux_2_28_x86_64 \
  --implementation cp \
  --python-version "$PYVER" \
  --only-binary=:all: \
  --upgrade \
  -r requirements.txt

# Not needed at runtime.
find py_modules -name '__pycache__' -type d -prune -exec rm -rf {} +
rm -rf py_modules/bin
echo "Vendored into py_modules/:"
ls py_modules
