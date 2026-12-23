#!/usr/bin/env bash
# Apply the Omarchy desktop: Hyprland keys and layout, theme, font, editor and dock.
# Usage: omarchy/apply.sh [directory of wallpapers to darken for the theme]
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
command -v omarchy >/dev/null || { echo "Omarchy only" >&2; exit 1; }

backup="$HOME/.local/state/psyche/backups/omarchy-$(date +%Y%m%dT%H%M%S)"
mkdir -p "$backup"
cp -a ~/.config/hypr ~/.config/omarchy/shell.json "$backup/"
echo "Backup: $backup"

cp "$here/hypr/psyche.lua" "$here/hypr/hyprsunset.conf" ~/.config/hypr/
grep -qF 'require("hypr.psyche")' ~/.config/hypr/hyprland.lua ||
    printf '\nrequire("hypr.psyche")\n' >>~/.config/hypr/hyprland.lua
hyprctl reload >/dev/null
errors=$(hyprctl configerrors)
if [[ -n ${errors//[[:space:]]/} ]]; then
    printf '%s\nRestore with: cp -a %q/hypr/. ~/.config/hypr/\n' "$errors" "$backup" >&2
    exit 1
fi
# Detached from this script's output, or it dies on its next log line.
omarchy restart hyprsunset >/dev/null 2>&1 </dev/null

theme="$HOME/.config/omarchy/themes/september-steel"
mkdir -p "$theme/backgrounds" ~/.config/zed/themes
cp "$here/themes/september-steel/colors.toml" "$theme/"
cp "$here/../zed/themes/september-steel.json" ~/.config/zed/themes/
if [[ -n ${1:-} ]]; then
    for image in "$1"/*.{jpg,jpeg,png}; do
        [[ -f $image ]] || continue
        name=$(basename "${image%.*}")
        # Scale brightness, not saturation; the noise hides gradient banding.
        magick "$image" -resize 3840x2160 -evaluate multiply 0.36 -attenuate 0.12 +noise Gaussian \
            -quality 94 "$theme/backgrounds/${name// /-}-dark.jpg"
    done
fi
omarchy font set "FiraCode Nerd Font"
omarchy theme set september-steel
omarchy default editor zed
omarchy dock pinned folio omarchy-browser omarchy-terminal t3code dev.zed.Zed obsidian btop spotify discord
# Apps draw their own close button. Hyprland ignores their minimize requests, so
# minimize and maximize live on the bar.
gsettings set org.gnome.desktop.wm.preferences button-layout ':close'
mkdir -p ~/.config/omarchy/plugins
cp -r "$here/plugins/psyche.window-buttons" ~/.config/omarchy/plugins/
omarchy bar put psyche.window-buttons --section right
