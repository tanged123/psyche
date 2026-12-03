#!/usr/bin/env bash
# Apply macOS default-app associations with the flake-pinned duti.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ "$(uname)" = Darwin ] || { echo "macOS only" >&2; exit 1; }
nix shell "path:$here/..#duti" --command duti "$here/duti.conf"
nix shell "path:$here/..#duti" --command duti -x md | head -1
