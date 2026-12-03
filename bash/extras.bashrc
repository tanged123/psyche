# shellcheck shell=bash
# .bashrc additions for Psyche

# 1. FZF Setup (Fuzzy Finder)
if command -v fzf >/dev/null 2>&1; then
    if _psyche_fzf=$(fzf --bash 2>/dev/null); then
        eval "$_psyche_fzf"
    fi
    unset _psyche_fzf
    
    # Use fd instead of find (faster, ignores .git)
    if command -v fd >/dev/null 2>&1; then
        export FZF_DEFAULT_COMMAND='fd --type f --hidden --follow --exclude .git'
        export FZF_CTRL_T_COMMAND="$FZF_DEFAULT_COMMAND"
    fi
fi

# 2. Modern Replacements
if command -v eza >/dev/null 2>&1; then
    alias ls='eza'
    alias ll='eza -l --git'
    alias la='eza -la --git'
    alias tree='eza --tree'
fi

if command -v bat >/dev/null 2>&1; then
    alias cat='bat --style=plain'
fi

# 3. Direnv (Auto-loads environment)
if command -v direnv >/dev/null 2>&1; then
    eval "$(direnv hook bash)"
fi

# 4. Zoxide (Smarter cd)
if command -v zoxide >/dev/null 2>&1; then
    eval "$(zoxide init bash)"
    alias cd='z'
fi

# 5. Lazygit
if command -v lazygit >/dev/null 2>&1; then
    alias lg='lazygit'
fi

# 6. Modern Replacements (ps, du)
if command -v procs >/dev/null 2>&1; then
    alias ps='procs'
fi

if command -v dust >/dev/null 2>&1; then
    alias du='dust'
fi

# 7. Productivity Aliases
if command -v hyperfine >/dev/null 2>&1; then
    alias bench='hyperfine --warmup 3'
fi



if command -v ncdu >/dev/null 2>&1; then
    alias diskuse='ncdu'
fi

if command -v glow >/dev/null 2>&1; then
    alias md='glow'
fi

# 8. Entr (file watcher) convenience function
# Usage: watch-run "*.cpp" make
if command -v entr >/dev/null 2>&1; then
    watch-run() {
        find . -name "$1" | entr -c "${@:2}"
    }
fi

# 9. Coding agents: give the GitHub MCP server a token from `gh` (keychain)
# for the agent process only, instead of exporting it to every shell.
_psyche_agent() {
    local token="${GITHUB_MCP_TOKEN:-}"
    if [ -z "$token" ] && command -v gh >/dev/null 2>&1; then
        token="$(gh auth token 2>/dev/null)"
    fi
    GITHUB_MCP_TOKEN="$token" command "$@"
}
claude() { _psyche_agent claude "$@"; }
codex() { _psyche_agent codex "$@"; }
gemini() { _psyche_agent gemini "$@"; }

# 10. Manual review: check out a PR (number or URL) and open it in VS Code.
prr() { gh pr checkout "$@" && code . && gh pr view | head -20; }
