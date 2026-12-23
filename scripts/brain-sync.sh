#!/usr/bin/env bash
# Two-way sync of the Obsidian vault with Google Drive on Linux, which has no Drive client.
# Usage: brain-sync.sh setup | sync
# Before setup, connect the vault folder once (opens a browser):
#   rclone config create obsidian drive scope=drive root_folder_id=<id from the folder's URL>
set -euo pipefail
remote=${PSYCHE_BRAIN_REMOTE:-obsidian:}
vault=${PSYCHE_BRAIN:-$HOME/Documents/obsidian}
# Both sides keep an edit made on two machines at once: the older copy is renamed, not dropped.
options=(--resilient --recover --max-lock 2m --conflict-resolve newer --conflict-loser num
    --create-empty-src-dirs --max-delete 25 --drive-skip-gdocs
    --exclude '.obsidian/workspace*.json' --exclude '.obsidian/appearance.json'
    --exclude '.obsidian/themes/Omarchy/**' --exclude '.trash/**' --exclude '.DS_Store')

case ${1:-} in
sync)
    exec rclone bisync "$remote" "$vault" "${options[@]}"
    ;;
setup)
    rclone lsf "$remote" --max-depth 1 >/dev/null
    mkdir -p "$vault"
    rclone bisync "$remote" "$vault" "${options[@]}" --resync
    units="$HOME/.config/systemd/user"
    # A copy, so moving the checkout or switching branches doesn't stop the timer.
    script="$HOME/.local/share/psyche/brain-sync.sh"
    install -Dm755 "$0" "$script"
    mkdir -p "$units"
    cat >"$units/psyche-brain.service" <<UNIT
[Unit]
Description=Sync the Obsidian vault with Google Drive

[Service]
Type=oneshot
Environment="PSYCHE_BRAIN_REMOTE=${remote//%/%%}" "PSYCHE_BRAIN=${vault//%/%%}"
ExecStart=/usr/bin/env bash "${script//%/%%}" sync
UNIT
    cat >"$units/psyche-brain.timer" <<'UNIT'
[Unit]
Description=Sync the Obsidian vault every five minutes

[Timer]
OnStartupSec=1min
OnUnitInactiveSec=5min

[Install]
WantedBy=timers.target
UNIT
    systemctl --user daemon-reload
    systemctl --user enable --now psyche-brain.timer
    ;;
*)
    sed -n '2,5s/^# //p' "$0" >&2
    exit 2
    ;;
esac
