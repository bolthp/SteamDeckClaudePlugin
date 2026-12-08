#!/usr/bin/env bash
# Vendor the Python dependencies into py_modules/ (Decky adds it to sys.path).
# Wheels are fetched for the Steam Deck (x86_64 Linux). Decky Loader's bundled
# Python differs between releases (3.11 for a long time, 3.14 now), so the
# native modules (pydantic_core, jiter) are shipped for every version in PYVERS:
# CPython picks the .so whose tag matches it. All versions must resolve to the
# same packages, otherwise the pure-Python parts would not fit every .so.
set -euo pipefail
cd "$(dirname "$0")/.."

PYVERS="${PYVERS:-3.14 3.13 3.12 3.11}"
PIP="${PIP:-python3 -m pip}"

# Remove previously vendored packages, keep our own sources.
find py_modules -mindepth 1 -maxdepth 1 ! -name claude_deck -exec rm -rf {} +

install() { # <python version> <target dir>
  $PIP install \
  --quiet \
  --target "$2" \
  --platform manylinux2014_x86_64 \
  --platform manylinux_2_17_x86_64 \
  --platform manylinux_2_28_x86_64 \
  --implementation cp \
  --python-version "$1" \
  --only-binary=:all: \
  --upgrade \
  -r requirements.txt
}
dists() { (cd "$1" && ls -d *.dist-info | sort); }

read -r FIRST REST <<<"$PYVERS"
install "$FIRST" py_modules
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
for v in $REST; do
  install "$v" "$TMP/$v"
  if [ "$(dists py_modules)" != "$(dists "$TMP/$v")" ]; then
    echo "Python $v resolves to different packages than $FIRST:" >&2
    diff <(dists py_modules) <(dists "$TMP/$v") >&2 || true
    exit 1
  fi
  (cd "$TMP/$v" && find . -name '*.so' -exec cp --parents {} "$OLDPWD/py_modules/" \;)
done

# Not needed at runtime.
find py_modules -name '__pycache__' -type d -prune -exec rm -rf {} +
rm -rf py_modules/bin
echo "Vendored into py_modules/:"
ls py_modules
