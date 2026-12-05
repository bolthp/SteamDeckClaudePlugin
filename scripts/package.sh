#!/usr/bin/env bash
# Build an installable zip in out/ with the layout Decky Loader expects:
#   <package name>/{dist/index.js, main.py, plugin.json, package.json, LICENSE, README.md, py_modules/}
# Run `pnpm build` and scripts/vendor_deps.sh first.
set -euo pipefail
cd "$(dirname "$0")/.."

NAME="$(python3 -c 'import json;print(json.load(open("package.json"))["name"])')"
VERSION="$(python3 -c 'import json;print(json.load(open("package.json"))["version"])')"
[ -f dist/index.js ] || { echo "dist/index.js missing: run pnpm build" >&2; exit 1; }
[ -d py_modules/anthropic ] || { echo "py_modules not vendored: run scripts/vendor_deps.sh" >&2; exit 1; }

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
DEST="$STAGE/$NAME"
mkdir -p "$DEST/dist"
cp dist/index.js "$DEST/dist/"
cp main.py plugin.json package.json LICENSE README.md "$DEST/"
cp -r py_modules "$DEST/py_modules"
find "$DEST" -name '__pycache__' -type d -prune -exec rm -rf {} +

mkdir -p out
# Stable file name, so releases/latest/download/<name>.zip always points at the newest build.
ZIP="out/${NAME}.zip"
rm -f "$ZIP"
(cd "$STAGE" && python3 -m zipfile -c "$OLDPWD/$ZIP" "$NAME")
echo "Built $ZIP (version $VERSION)"
