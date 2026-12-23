#!/usr/bin/env bash
# Apply the Zed theme and fonts, then default-app associations with the flake-pinned duti.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ "$(uname)" = Darwin ] || { echo "macOS only" >&2; exit 1; }
zed="$HOME/.config/zed"
mkdir -p "$zed/themes"
cp "$here/../zed/themes/september-steel.json" "$zed/themes/"
if [ -e "$zed/settings.json" ]; then
  echo "Keep existing $zed/settings.json; merge zed/settings.json by hand"
else
  cp "$here/../zed/settings.json" "$zed/settings.json"
fi
while read -r bundle uti role; do
  case "$bundle" in '' | '#'*) continue ;; esac
  nix shell "path:$here/..#duti" --command duti -s "$bundle" "$uti" "$role"
done <"$here/duti.conf"
nix shell "path:$here/..#duti" --command duti -x md | head -1
