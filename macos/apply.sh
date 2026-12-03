#!/usr/bin/env bash
# Apply macOS default-app associations with the flake-pinned duti.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ "$(uname)" = Darwin ] || { echo "macOS only" >&2; exit 1; }
while read -r bundle uti role; do
  case "$bundle" in '' | '#'*) continue ;; esac
  nix shell "path:$here/..#duti" --command duti -s "$bundle" "$uti" "$role"
done <"$here/duti.conf"
nix shell "path:$here/..#duti" --command duti -x md | head -1
