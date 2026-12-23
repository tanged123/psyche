# Psyche

Portable shell, Git, prompt and AI preferences. Shared personal defaults live in
[ai/preferences.md](ai/preferences.md). Machine secrets and project toolchains
belong elsewhere; package installation stays separate from configuration.

Check everything with `nix flake check` (or `python3 scripts/test.py`,
`python3 review/test_review.py` and
`shellcheck scripts/*.sh bash/.bashrc bash/extras.bashrc` without Nix).
Try the installer only against a temporary `--home`, never the real one unless
the user asked for a real install.

Ghostty and kitty are terminals, not shells: shell behavior goes in the shell
configs. Keep installer changes and shell-habit changes in separate commits.
