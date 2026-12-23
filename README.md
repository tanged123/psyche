# Psyche

Personal shell, Git, prompt and AI preferences for Linux, WSL, macOS and Windows.
Keep the useful defaults small; let individual projects own their toolchains.

## Install settings

Clone `https://github.com/tanged123/psyche.git`, then run from the checkout:

| Platform | Entry point | Prerequisite |
| --- | --- | --- |
| Linux / WSL / macOS | `bash scripts/install.sh` | Python 3.9+ or Nix |
| Native Windows | `powershell -NoProfile -File scripts/install.ps1` | Python 3.9+ |
| PowerShell 7 | `pwsh -NoProfile -File scripts/install.ps1` | Python 3.9+ |

Start with `--dry-run` to see paths without changing anything. Installation is
noninteractive and needs no administrator access. It installs **configuration
only**; it does not install packages, fonts, AI clients, credentials or plugins.

The Unix entry point detects Linux/macOS and uses Python on `PATH`, or this repo's
locked Nix Python package when only Nix is available. Nix may download Python
on first use; an existing Python installation needs no network.
To use Nix explicitly, from the checkout:

```sh
nix --extra-experimental-features 'nix-command flakes' shell .#python3 --command python3 scripts/install.py
nix shell .#python3 --command python3 scripts/tools.py --manager nix
```

On a fresh machine without either runtime, install Python through the OS package
manager, [python.org](https://www.python.org/downloads/), or use an existing Nix
installation. On Windows, install Python with the launcher and open a new terminal;
`install.ps1` supports `python3`, `python` and `py -3`. Nix supports this workflow
on Linux/macOS and inside WSL; native Windows uses Python directly.

PowerShell uses the current host's `$PROFILE.CurrentUserAllHosts`, including
redirected Documents/OneDrive folders. Run the entry point once with each host
(Windows PowerShell and/or PowerShell 7) you use. If local policy blocks scripts,
use the Python entry directly from that host; the installer doesn't change policy:

```powershell
py -3 scripts/install.py --powershell-profile $PROFILE.CurrentUserAllHosts
```

Existing hand-written shell files are kept by default; the installer prints the
path to `~/.config/psyche/INTEGRATION.md` with loaders you can review and add.
Use `--adopt-shell` to explicitly back up and prepend those loaders instead.
Already-managed Psyche files update normally.

Open a **new terminal** after installation. Existing shells retain old aliases and
functions until restarted. Rerun the installer after pulling changes: deployed
settings are copies, so moving the checkout won't break shell startup.

## What's included

- **Starship:** a P10K-style segmented prompt with a clock, the familiar decorative
  symbols, Git diff counts, commit hash, Nix context and slow-command duration.
- **Ghostty on Unix:** September Steel colors, FiraCode Nerd Font, readable text, modest padding
  and a steady cursor. Existing local terminal settings override these defaults.
- **Bash / Zsh:** history settings and all original navigation, Git, Nix and utility shortcuts,
  and guarded integration
  for Starship, direnv, zoxide and supported fzf shell bindings. Zsh completion is
  enabled. Older fzf packages remain usable as standalone commands.
- **PowerShell:** history search on arrow keys, plus Starship and zoxide when present.
- **Git:** `main` for new repos, prune deleted remote refs on fetch, fast-forward-only
  pulls, `zdiff3` conflicts and the original Git aliases. A diverged pull stops for an explicit
  merge/rebase decision. Identity, editor, pager and line endings remain local.
- **Tmux on Unix:** the existing mouse support, `Ctrl-a` prefix and pane bindings.
- **AI:** the same [personal preferences](ai/preferences.md) deployed to Codex and
  Claude Code's native user instruction files.

All original shell macros and shorthands are preserved, including `search`, `f`,
`loc`, `mk`, `new`, `copy`, `move`, `del`, `logrun`, the navigation aliases, Nix
helpers, `aliases`, `reload`, `bashconfig`/`zshconfig`, and `git-nuke`/`gwipe`.
The repository-wipe helper retains its confirmation prompt. The original Git
wrapper also retains its `master` to `main` mapping when only `main` exists.

Optional-tool shortcuts and replacements return when their tools are installed:
`lg`, `bench`, `diskuse`, `md`, `watch-run`, eza's listing aliases, bat's `cat`,
zoxide's `cd`, procs' `ps` and dust's `du`. They are not mandatory packages.
`bashconfig`/`zshconfig` edit this checkout in VS Code, reinstall shell settings
when the editor closes, and reload the shell. Keep the checkout at the installed
path for those editing helpers; rerun installation after moving it.

Git shortcuts in Bash and Zsh:

| Shortcut | Command |
| --- | --- |
| `gs` | `git status` |
| `ga` / `gaa` | `git add` / `git add .` |
| `gc "message"` | `git commit -m "message"` |
| `gp` / `gpl` | `git push` / `git pull` |
| `gd` / `gco` | `git diff` / `git checkout` |
| `gl` | `git log --oneline --graph --decorate` |
| `gsu` | `git submodule update --init --recursive` |

Native Git aliases work in every shell: `git s`, `git co`, `git c`, `git a`,
`git b`, `git p` and `git l`. After pulling updates, rerun the installer and open
a new terminal to refresh aliases.

## Optional packages

Core tools are **Git, ripgrep, Starship**. Install only what you want:

```sh
python3 scripts/tools.py --dry-run                 # plan missing core tools
python3 scripts/tools.py                          # install missing core tools
python3 scripts/tools.py fzf jq zoxide             # explicit extras
python3 scripts/tools.py direnv tmux              # Unix only
python3 scripts/tools.py --manager brew           # macOS with Homebrew
python3 scripts/tools.py --manager nix            # pinned Nix packages
python3 scripts/tools.py ghostty --manager brew   # macOS app, installed as a cask
python3 scripts/tools.py ghostty --manager nix    # Linux GUI, separate from core
```

On native Windows use `py -3 scripts/tools.py --manager winget` (or `python` if
that's how Python is installed). WinGet uses exact package IDs. It may request
OS elevation for individual packages; reopen the terminal afterward for PATH changes.

Automatic manager selection uses WinGet on Windows, Homebrew then Nix on macOS,
Nix on NixOS, and apt/dnf/pacman/Homebrew/Nix elsewhere. `--manager` makes selection
explicit. apt refreshes metadata; other managers use their existing repositories.
The script checks executable names (`rg`, not `ripgrep`), skips installed tools,
stops on failure and never falls back to a remote shell installer.

Package availability and versions depend on the OS release. In particular,
[Starship's package guide](https://starship.rs/guide/#step-1-install-starship) lists
apt support for Ubuntu 25.04+: older apt releases may need Nix or a separate
Starship installation. Configuration still works without Starship or any extras.
Use the locked Nix packages when matching versions across Unix machines matters:

```sh
nix profile install .#default   # Git, ripgrep, Starship
nix profile install .#extras    # fzf, jq, zoxide, direnv, tmux
```

The flake supports Linux and macOS on x86_64 and aarch64. The existing `flake.lock`
is retained. Changing its pins is an explicit maintenance task.

## Terminal and shell choices

Use **Ghostty with Bash on Linux or Zsh on macOS**, and **Windows Terminal with
PowerShell on native Windows**. Ghostty is the window hosting the shell; Starship
draws the prompt. Keep these independent so SSH, WSL, an editor terminal and a
desktop terminal share the same shell behavior. The installer doesn't change your
login shell or system default terminal.

The [Ghostty package guide](https://ghostty.org/docs/install/binary) documents
Linux/macOS support. Use the Homebrew cask on macOS and your distribution's package
on Linux when available. Ubuntu's official package starts at 26.04; older apt
releases may lack it. Fedora needs a separately configured community repository;
this installer doesn't add one. On NixOS the pinned Nix package works directly;
other Linux distributions may need graphics-driver integration such as nixGL.
Nix supplies Python on macOS too, but this lock's Ghostty output targets Linux.

Ghostty settings use `~/.config/ghostty/config`, or `config.ghostty` if that file
already exists. Both names are supported by current Ghostty. On macOS, a config
under `~/Library/Application Support/com.mitchellh.ghostty` can override the XDG
file. This [load order](https://ghostty.org/docs/config) lets existing machine
preferences remain authoritative. Install only these defaults with:

```sh
bash scripts/install.sh --components terminal
```

Starship's segmented layout follows
[Jessica Wang's P10K-style guide](https://dev.to/therubberduckiee/how-to-configure-starship-to-look-exactly-like-p10k-zsh-warp-h9h).
The colors use [Catppuccin Mocha](https://github.com/catppuccin/palette): muted
lavender and blue accents on dark segments, including a charcoal Git background.
The prompt keeps your decorative status symbols and both added/deleted line counts,
plus username/hostname, commit hash, C and Nix context. Diff counts deliberately
cost more work on each prompt in large repositories; they are a chosen preference.
Ghostty, kitty and Zed use September Steel.

Powerline separators and icons need a Nerd Font. Ghostty is configured for
**FiraCode Nerd Font**; select that font in Windows Terminal or another host
too. On Unix with Nix, `nix profile install .#font` supplies the pinned font. If
your desktop doesn't discover Nix profile fonts, link its
`~/.nix-profile/share/fonts/truetype/NerdFonts/FiraCode` directory into
`~/.local/share/fonts/` on Linux (or install the font files through Font Book on
macOS). Alternatively install FiraCode from [Nerd Fonts](https://www.nerdfonts.com/).
Restart the terminal after installing or changing fonts. Starship changes appear
at the next prompt; refresh deployed settings with `bash scripts/install.sh --components prompt terminal`.

With WSL, install the font on the **Windows host** if Windows Terminal or VS Code
renders your terminal. Installing it only inside Linux does not supply Windows
with the glyphs. In VS Code's user settings, set
`"terminal.integrated.fontFamily": "FiraCode Nerd Font"`. Add the same font
as a fallback in `editor.fontFamily` if icons look missing when editing TOML.
In Windows Terminal, set the profile's Appearance → Font face to that family.
Restart the host app after installing fonts. Question-mark boxes with intact
Unicode in the TOML indicate missing glyph coverage, not a reason to remove icons.

## Local settings, migration and recovery

The installer copies shared settings into `~/.config/psyche`. New shell files get
one marked loader; already-managed files update that block. Existing hand-written
Bash, Zsh, PowerShell and login files are left intact unless you use `--adopt-shell`.
The generated `INTEGRATION.md` gives you the exact loaders to place yourself.

Git, tmux, Ghostty and AI defaults are prepended in managed blocks; local settings
outside the blocks are preserved. Use `--manual` to deploy shared files and write
integration instructions without editing any user config. This is useful with
another dotfile manager or a heavily customized startup sequence. Unrelated file
symlinks are kept and get integration instructions, rather than blocking the setup.
Known symlinks and source lines from the old `pysche` installer are still migrated.

An existing Starship config is replaced automatically only when its checksum matches
the last Psyche installation (or it is a known legacy repo symlink). Unmanaged files
and local edits are preserved; `--replace-prompt` explicitly backs them up and
replaces them. This applies to `STARSHIP_CONFIG` overrides too.

When adopting a hand-written shell file, the loader goes before your settings so
later aliases and values normally win. Inspect overlapping alias/function names
and existing prompt initialization first: arbitrary shell code cannot be merged
semantically. Use manual integration when startup order matters. No existing
macros, PATH additions, credentials or custom functions are deleted.

Custom `XDG_CONFIG_HOME`, `ZDOTDIR`, `CODEX_HOME`, `CLAUDE_CONFIG_DIR`,
`GIT_CONFIG_GLOBAL` and `STARSHIP_CONFIG` are respected. With `--home`, environment
path overrides are ignored, so a test install stays isolated. Explicit path flags
still work; on Windows an isolated shell install also needs `--powershell-profile`.

```sh
bash scripts/install.sh --components shell git prompt   # only shell/Git/prompt
bash scripts/install.sh --components ai                 # only personal AI rules
bash scripts/install.sh --components hooks              # only the Claude Code compaction hook
bash scripts/install.sh --home /tmp/psyche-demo --dry-run
bash scripts/install.sh --zsh-dir "$HOME/custom-zsh"
bash scripts/install.sh --manual                       # keep all user configs
bash scripts/install.sh --adopt-shell --dry-run         # preview shell adoption
bash scripts/install.sh --adopt-shell                   # explicit, backed-up adoption
bash scripts/install.sh --components prompt --replace-prompt
```

Every changed existing file is backed up before writing any configuration. Backup
sets live in `~/.local/state/psyche/backups/<timestamp-id>` and contain a manifest
mapping numbered copies to original paths. On Unix the backup directory is private;
on Windows it inherits the user's profile ACLs. Backups can contain private local
settings: keep them on the machine. Unchanged reruns create no backups.

```sh
bash scripts/install.sh --restore /path/to/backup-set --dry-run
bash scripts/install.sh --restore /path/to/backup-set
```

Restore recovers original bytes/symlinks and removes files first created in that
installation. It refuses the entire restore if any target has since changed;
recover those numbered backups manually after inspecting your local edits. Restore
successive installs in reverse order. A filesystem failure during installation may
leave only some files updated; use the saved manifest and numbered copies for
manual recovery. Package installations are separate and are not rolled back.
If restoring a backup from before the directory rename, recreate the old `pysche`
path as a link to `psyche` first: those original configs can reference the old path.

Keep secrets, machine PATH additions and identity outside this repository. Put
shell overrides below the managed block and Git overrides below the include.
Don't edit deployed copies; edit this checkout and rerun installation. Check the
dry run when migrating an older clone at a different path; automatic migration
recognizes the current checkout and its sibling named `pysche`.

### Omarchy

Omarchy ships its own Bash, Git, tmux and Starship files. When the installer finds
`~/.local/state/omarchy` it loads Psyche's shell, Git and tmux settings *after* those
defaults, leaves the kitty font to `omarchy font set`, and writes the AI rules once to
the `~/.agents/AGENTS.md` that Omarchy links into each agent:

```sh
bash scripts/install.sh --adopt-shell --replace-prompt
```

`omarchy/apply.sh [wallpaper directory]` then sets up the desktop: floating
windows that open full size with title bars, an Alt+Tab switcher with previews, Windows-style keys (`omarchy/hypr/psyche.lua`), an evening color
temperature schedule, the September Steel theme for Omarchy, Zed and Obsidian, Fira Code for code with
Fira Sans for text, and the dock, and sends Omarchy's agent launches to T3 Code. It backs up what it replaces and stops if Hyprland reports a config error.

Empty workspaces show a translucent flight clock with local time, a moving minute scale
and UTC (Zulu) below. The clock hides when a window opens. Run
`omarchy plugin disable psyche.flight-clock` to turn it off until the next desktop apply.

cmux is macOS-only; use kitty splits or Omarchy's bundled `herdr` for agent panes.

## AI preferences and skills

[ai/preferences.md](ai/preferences.md) holds the always-on defaults for any coding
agent, independent of domain: communication, the factory loop (the
verification pyramid from Lauren Tan's *All Code Is Slop (Except Mine)*:
codebase, static analysis, verification, prose, then human review, each layer
costlier than the last, so every correction becomes a deterministic check),
ownership and validation. Domain rules live in skills, loaded only when
they apply. The installer embeds it in managed
blocks in `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md` and `~/.gemini/GEMINI.md`,
keeping existing instructions outside the block. Codex's `AGENTS.override.md` takes
precedence; the installer reports it without changing it.

Task-specific guidance lives in [Agent Skills](ai/skills) (`SKILL.md` standard),
copied to `~/.claude/skills`, `~/.agents/skills` (Codex) and `~/.gemini/skills`:

| Skill | Use |
| --- | --- |
| `refine` | `/refine <rambling request>`: restructure into a high-impact prompt, show it, start work |
| `delusional` | `/delusional <goal>`: raise it to a 10-100x target with a hard measured bar, then pursue it in verified steps |
| `create-verification-skill` | Write a repo-specific skill, feature map and driver for running and checking the app |
| `how` | `/how <thing>`: trace the real code path with `file:line` before fixing anything |
| `text-audit` | Convert agent-facing prose into checks, then ablate what's left with blinded evals |
| `voice` | etang-voice for PRs, docs and messages |
| `pr` | Small, interpretable pull requests with evidence |
| `critique` | Code review that ends in enforced checks |
| `ratchet` | Turn a correction into a lint rule, type, test or boundary |
| `verify` | Run it and capture evidence; baselines, property tests, model checks |
| `frontend` | UI and websites: design restraint, accessibility, client state |
| `backend` | Services and data: contracts, idempotency, migrations, operability |
| `sim` | Deterministic simulation and numerics: seeds, units, frames, references |
| `embedded` | Flight/embedded software: Power of 10, Ada/SPARK, timing, FDIR, MC/DC |
| `diagram` | Local Excalidraw (with LaTeX) or Mermaid diagrams |
| `chart`, `slides` | Data visualization and presentation shorthand |
| `brain` | The Obsidian vault as shared agent memory |

`refine`, `delusional`, `create-verification-skill`, `how` and `text-audit` load only when
invoked by name, so they cost no context otherwise. The last four follow Lauren Tan's pstack
and posts.

### Compaction hook

[ai/hooks/compact.py](ai/hooks/compact.py) keeps an agent on task through Claude Code's
context compaction. `PreCompact` tells the summarizer to keep user requests, corrections,
the step in progress, decisions and verification state, and saves a snapshot from the
transcript. `SessionStart` (source `compact`) injects that snapshot with the live Git
state, the skills in use and a reminder that CLAUDE.md and AGENTS.md still apply.

- **Local:** the `hooks` component (on by default) copies the script and registers it in
  `~/.claude/settings.json`, keeping your other settings and hooks. On a Nix-only machine,
  `install.sh` keeps its Python at `~/.local/state/psyche/python` (a GC root) for the hook.
- **Cloud and claude.ai:** user settings don't reach cloud sessions; synced plugins do.
  `ai/` is a plugin (`ai/.claude-plugin/plugin.json`, skills, `hooks/hooks.json`): zip
  the contents of `ai/` and upload it over the existing `psyche` plugin in claude.ai.

When both are installed, only the first hook to claim the snapshot injects it.

## MCP servers

[ai/mcp.json](ai/mcp.json) lists servers; `python3 scripts/mcp.py` registers them
at user scope with every installed agent CLI (Claude Code, Codex, Gemini), removing
and re-adding so reruns are idempotent. No tokens are written to config:

- **GitHub:** prefer the `gh` CLI (keychain auth: `gh auth login`). For MCP,
  `psyche-github-mcp` (in `.#agent`) runs GitHub's server over stdio with the
  `gh` token read at launch, so it works in Claude Desktop and every CLI without
  exporting a token. Toolsets: default plus `actions` for CI.
- **Paper:** the design canvas agents read and edit. Install Paper Desktop
  (`yay -S paper-desktop-bin` on Arch, else [paper.design/downloads](https://paper.design/downloads)),
  open it once to create `~/.paper/bin/paper`, then run `scripts/mcp.py`. Desktop
  has to be running and signed in. On Omarchy, run
  `omarchy/apply.sh` before signing in: it fixes Paper's launcher so the browser
  can hand the sign-in back. It skips the fix where user namespaces are disabled,
  and browser sign-in doesn't work there.
- **Sourcegraph:** Enterprise-only; registered when `SRC_ENDPOINT` is set.
- **Codecov:** no official server; CI uploads coverage and agents read the PR comment.
- **Web search** is built into each agent.

## Pull request reviewer

[review/](review/README.md) reviews new pull requests through T3 Code with Codex and
posts the findings as a GitHub App.

## Repo template

```sh
nix flake init -t github:tanged123/psyche#repo   # or path/to/your/checkout#repo
```

Pinned toolchain via `nix develop`/direnv, git-hooks.nix (same hooks locally and in
`nix flake check`), CI that runs `nix flake check`, an `AGENTS.md` skeleton with
enforced boundaries and banned patterns, a feature map and PR
template. `CLAUDE.md` and `GEMINI.md` import `AGENTS.md`.

## Agent toolchain, editor and macOS defaults

- `nix profile add .#agent` installs `gh`, the `psyche-github-mcp` launcher, Node (for `npx` MCP servers), `uv`,
  shellcheck, mermaid-cli and nixfmt from the lock.
- [vscode/extensions.txt](vscode/extensions.txt) lists review extensions; `prr <pr>`
  checks out a PR and opens it in VS Code.
- On macOS, `brew install --cask zed paper-design font-fira-code-nerd-font font-fira-sans`
  adds the editor, design canvas and fonts. `macos/apply.sh` installs the September Steel
  theme for Zed and, when Zed has no settings yet, [zed/settings.json](zed/settings.json).
- `macos/apply.sh` also applies [macos/duti.conf](macos/duti.conf): `.md` opens in VS Code
  even though OpenEmu also claims `.md` for Genesis ROMs (OpenEmu still imports ROMs
  added to its library).
- kitty and Ghostty share the September Steel theme; kitty adds splits and remote
  control (`kitten @`) for running agents side by side.

## Weekly maintenance

```sh
python3 scripts/maintain.py --dry-run     # report only
python3 scripts/maintain.py --schedule    # launchd / systemd timer / Task Scheduler
```

Sunday 10:00 local, caught up after sleep. Prunes Nix generations older than 30 days
and collects garbage, prunes stale Git worktree metadata under `~/sources` (never
worktree directories), and reports storage, SMART and battery health to the vault's
`Areas/Machines/<host>/` (`$PSYCHE_BRAIN`, or Google Drive's `My Drive/obsidian`) plus
`~/.local/state/psyche/reports/`. Exit status 1 means the report needs attention.

On Linux, `scripts/brain-sync.sh setup` keeps `~/Documents/obsidian` in two-way sync
with the vault's Drive folder every five minutes (rclone and a systemd user timer).
It refuses a run that would delete more than 25% of the files. Theme and font settings stay per machine.

## Validation

```sh
python3 scripts/test.py
shellcheck scripts/*.sh bash/.bashrc bash/extras.bashrc
# Or use the locked development environment:
nix develop --command python3 scripts/test.py
```

The suite uses temporary homes and mocked package managers. It exercises reruns,
legacy migration, preserved local overrides, quoting/Unicode paths, encoding,
private backups, restore conflicts, package failure propagation and shell startup
with absent/older optional tools. CI runs on Linux, macOS and Windows. It does not
install packages on test machines or prove every distribution's package availability.
