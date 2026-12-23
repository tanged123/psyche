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

install -D "$here/bin/omarchy-agent" ~/.local/share/psyche/bin/omarchy-agent
cp "$here/hypr/psyche.lua" "$here/hypr/psyche-titlebars.lua" "$here/hypr/hyprsunset.conf" ~/.config/hypr/
grep -qF 'require("hypr.psyche-titlebars")' ~/.config/hypr/hyprland.lua ||
    sed -i '/^require("default.hypr.toggles")/i require("hypr.psyche-titlebars")\n' ~/.config/hypr/hyprland.lua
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
code_font="FiraCode Nerd Font"
text_font="Fira Sans"
omarchy pkg add ttf-fira-sans
omarchy font set "$code_font"
# Omarchy's T3 Code styling makes all text monospace; keep that for code only.
mkdir -p ~/.config/omarchy/themed
sed "s/--font-sans: monospace, monospace;/--font-sans: \"$text_font\", sans-serif;/" \
    "${OMARCHY_PATH:-/usr/share/omarchy}/default/themed/t3code.css.tpl" >~/.config/omarchy/themed/t3code.css.tpl
mkdir -p ~/.config/omarchy/icons/papercraft
cp "$here"/icons/papercraft/*.svg.tpl ~/.config/omarchy/icons/papercraft/
omarchy theme set september-steel
appearance="${PSYCHE_BRAIN:-$HOME/Documents/obsidian}/.obsidian/appearance.json"
if [[ -f $appearance ]]; then
    omarchy-theme-set-obsidian
    cp "$appearance" "$backup/obsidian-appearance.json"
    jq --arg code "$code_font" --arg text "$text_font" '. + {theme: "obsidian", cssTheme: "Omarchy", accentColor: "",
        interfaceFontFamily: $text, textFontFamily: $text, monospaceFontFamily: $code}' \
        "$backup/obsidian-appearance.json" >"$appearance"
fi
# xdg-open splits the quoted shell command in Paper's launcher, which drops its paper:// sign-in link.
# The packaged launcher also turns the sandbox off where user namespaces are disabled; leave it alone there.
paper=/usr/share/applications/paper-desktop.desktop
override="$HOME/.local/share/applications/paper-desktop.desktop"
if [[ -f $paper ]] && unshare -Ur true 2>/dev/null; then
    [[ ! -e $override ]] || cp -a "$override" "$backup/"
    sed 's|^Exec=.*|Exec=/opt/Paper/paper-desktop %U|' "$paper" | install -Dm644 /dev/stdin "$override"
elif [[ -f $override ]] && grep -qx 'Exec=/opt/Paper/paper-desktop %U' "$override"; then
    mv "$override" "$backup/"
fi
omarchy default editor zed
omarchy dock pinned folio omarchy-browser omarchy-terminal t3code dev.zed.Zed obsidian btop spotify discord
# Windows float with native title bars; workspaces that already hold windows keep their layout.
omarchy hyprland workspace layout default floating
mkdir -p ~/.config/omarchy/plugins
cp -r "$here/plugins/psyche.window-switcher" "$here/plugins/psyche.flight-clock" ~/.config/omarchy/plugins/
omarchy-shell shell rescanPlugins
omarchy plugin enable psyche.window-switcher
omarchy plugin enable psyche.flight-clock
omarchy restart shell >/dev/null 2>&1 </dev/null # Picks up the new PATH.
