#!/usr/bin/env python3
"""Install portable settings. Standard library only; never runs package managers."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import stat
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parent.parent
if sys.version_info < (3, 9):
    sys.exit('Python 3.9+ is required.')


def absolute(value):
    return Path(os.path.abspath(os.path.expanduser(str(value))))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def atomic_write(path, data, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.psyche-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        os.chmod(name, mode)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def read_text(path):
    data = path.read_bytes() if path.exists() else b''
    encoding = 'utf-16' if data.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
    text = data.decode(encoding)
    newline = '\r\n' if '\r\n' in text else '\n'
    # Preserve a preexisting BOM, but don't add one to ordinary UTF-8 files.
    if encoding == 'utf-8-sig' and not data.startswith(b'\xef\xbb\xbf'):
        encoding = 'utf-8'
    return text.replace('\r\n', '\n'), encoding, newline


def without_block(text):
    return re.sub(r'^# >>> psyche >>>\n.*?^# <<< psyche <<<(?:\n|$)', '', text, flags=re.M | re.S)


def managed(text, body, markdown=False, last=False):
    start, end = ('<!-- psyche:start -->', '<!-- psyche:end -->') if markdown else (
        '# >>> psyche >>>', '# <<< psyche <<<')
    if text.count(start) != text.count(end) or text.count(start) > 1:
        raise ValueError('malformed or duplicate Psyche markers; repair them first')
    block = start + '\n' + body.rstrip() + '\n' + end + '\n'
    if last and text.startswith(start):
        # An earlier install put the block first; settings the user added below a later one stay put.
        text = without_block(text)
    if start in text:
        pattern = re.compile(r'^' + re.escape(start) + r'\n.*?^' + re.escape(end) + r'(?:\n|$)', re.M | re.S)
        text, count = pattern.subn(lambda _: block, text)
        if count != 1:
            raise ValueError('Psyche markers must be on separate lines and in order')
        return text
    if last and text.strip():
        return text.rstrip('\n') + '\n\n' + block
    # Defaults precede machine overrides, and Bash's usual early return.
    return block + text


def legacy_paths(relative):
    return {str(ROOT / relative), str(ROOT.parent / 'pysche' / relative)}


def is_legacy(path, relative):
    # Any checkout of this repo under its old or new name, wherever it was moved from.
    path = str(path).replace('\\', '/')
    return path in legacy_paths(relative) or bool(re.search(r'/(?:pysche|psyche)/' + re.escape(relative) + '$', path))


def remove_legacy(text, relative, kind):
    # A quoted Windows path in .gitconfig escapes each backslash.
    separator = r'(?:/|\\{1,2})'
    tail = separator + '(?:pysche|psyche)' + separator + re.escape(relative).replace('/', separator)
    # The old installer wrote paths unquoted; the line-end anchor bounds them.
    quoted = '(?:' + r'[^\'"\n]*' + tail + "|'[^'\\n]*" + tail + "'|\"[^\"\\n]*" + tail + '")'
    if kind == 'git':
        pattern = r'^\[include\]\n[ \t]*path[ \t]*=[ \t]*' + quoted + r'[ \t]*\n'
    else:
        command = 'source-file' if kind == 'tmux' else '(?:source|\\.)'
        pattern = r'^' + command + r'\s+' + quoted + r'[ \t]*\n'
    text = re.sub(pattern, '', text, flags=re.M)
    return re.sub(r'^# Pysche (?:Tools(?: \(zsh\))?|Tmux)\n', '', text, flags=re.M)


HOOK_SCRIPT = 'ai/hooks/compact.py'


def merge_hooks(text, command):
    """Register the plugin's hooks (ai/hooks/hooks.json) in user settings, with a local command."""
    plugin = json.loads((ROOT / 'ai/hooks/hooks.json').read_text(encoding='utf-8'))['hooks']
    settings = json.loads(text) if text.strip() else {}
    hooks = settings.setdefault('hooks', {})
    for event, groups in plugin.items():
        kept = []
        for group in hooks.get(event, []):
            handlers = [h for h in group.get('hooks', []) if 'psyche/' + HOOK_SCRIPT not in h.get('command', '')]
            if handlers or not group.get('hooks'):
                kept.append(dict(group, hooks=handlers))
        for group in groups:
            kept.append(dict(group, hooks=[dict(h, command=command) for h in group['hooks']]))
        hooks[event] = kept
    return json.dumps(settings, indent=2) + '\n'


def make_plan(args):
    home = absolute(args.home or Path.home())
    isolated = args.home is not None

    def location(option, env, fallback):
        return absolute(option or (None if isolated else os.environ.get(env)) or fallback)

    config = location(args.config_home, 'XDG_CONFIG_HOME', home / '.config')
    bundle = config / 'psyche'
    codex = location(args.codex_home, 'CODEX_HOME', home / '.codex')
    claude = location(args.claude_home, 'CLAUDE_CONFIG_DIR', home / '.claude')
    gemini = location(args.gemini_home, 'GEMINI_HOME', home / '.gemini')
    agents = location(args.agents_home, 'AGENTS_HOME', home / '.agents')
    zsh_dir = location(args.zsh_dir, 'ZDOTDIR', home)
    state = home / '.local/state/psyche'
    # Omarchy seeds these files with distro defaults, not the user's choices, so
    # Psyche's shell, Git and tmux settings load after them.
    omarchy = (home / '.local/state/omarchy').is_dir()
    plan = {}
    snippets = []

    def keep(path, body=None):
        print(f'Keep existing {path}')
        if body is not None:
            snippets.append(f'## {path}\n\n```text\n{body.rstrip()}\n```\n')

    def known_link(path, relative):
        return path.is_symlink() and relative and is_legacy(absolute(path.parent / os.readlink(path)), relative)

    def unchanged_install(path):
        if not path.is_file():
            return False
        for manifest in sorted((state / 'backups').glob('*/manifest.json'), reverse=True):
            for entry in json.loads(manifest.read_text(encoding='utf-8')):
                if entry['path'] == str(path):
                    return entry['after'] == digest(path.read_bytes())
        return False

    def add(path, data, legacy=None):
        path = absolute(path)
        # Don't follow user symlinks and accidentally edit a different repository.
        if path.is_symlink():
            target = absolute(path.parent / os.readlink(path))
            if legacy is None or not is_legacy(target, legacy):
                raise ValueError(f'{path}: unrelated symlink; manage this file separately')
        elif path.exists() and not path.is_file():
            raise ValueError(f'{path}: expected a file')
        for parent in path.parents:
            if parent.exists() and not parent.is_dir():
                raise ValueError(f'{parent}: expected a directory')
        if path in plan and plan[path] != data:
            raise ValueError(f'{path}: conflicting installation destinations')
        plan[path] = data

    def copy(relative, destination=None):
        path = destination or bundle / relative
        add(path, (ROOT / relative).read_bytes(), relative)
        return path

    def merge(path, body, relative=None, kind='shell', markdown=False, shell=False, last=False):
        if markdown and path.is_symlink() and os.path.realpath(path) == os.path.realpath(agents / 'AGENTS.md'):
            path = agents / 'AGENTS.md'  # One shared rules file, linked into each agent's home.
        legacy_link = known_link(path, relative)
        if (path.is_symlink() and not legacy_link) or args.manual:
            keep(path, body)
            return
        if legacy_link:
            text, encoding, newline = '', 'utf-8', '\n'
        else:
            text, encoding, newline = read_text(path)
        legacy_source = relative and remove_legacy(text, relative, kind) != text
        if shell and path.exists() and text.strip() and '# >>> psyche >>>' not in text and not legacy_link and not legacy_source and not args.adopt_shell:
            keep(path, body)
            return
        if relative:
            text = remove_legacy(text, relative, kind)
        result = managed(text, body, markdown, last).replace('\n', newline).encode(encoding)
        add(path, result, relative)

    components = args.components or ['shell', 'git', 'prompt', 'ai', 'hooks'] + ([] if os.name == 'nt' else ['tmux', 'terminal'])
    if 'shell' in components:
        if os.name != 'nt':
            for relative, dest in [('bash/.bashrc', home / '.bashrc'), ('zsh/.zshrc', zsh_dir / '.zshrc')]:
                shell = relative.split('/')[0]
                copy(f'{shell}/extras.{shell}rc')
                source = shlex.quote(str(copy(relative)))
                merge(dest, f'PSYCHE_REPO_ROOT={shlex.quote(str(ROOT))}\n[ ! -f {source} ] || . {source}', relative, shell=True, last=omarchy)
            if platform.system() == 'Darwin':
                login = next((home / name for name in ['.bash_profile', '.bash_login', '.profile']
                              if (home / name).exists()), home / '.bash_profile')
                source = shlex.quote(str(home / '.bashrc'))
                merge(login, f'[ -z "${{BASH_VERSION:-}}" ] || [ ! -f {source} ] || . {source}', shell=True)
        if args.powershell_profile:
            source = str(copy('powershell/profile.ps1')).replace("'", "''")
            merge(absolute(args.powershell_profile), f"if (Test-Path -LiteralPath '{source}') {{ . '{source}' }}", shell=True)
        elif os.name == 'nt':
            raise ValueError('use install.ps1 or provide --powershell-profile on Windows')
    if 'git' in components:
        source = copy('git/.gitconfig')
        ignore = copy('git/.gitignore_global')
        body = '[include]\n    path = ' + json.dumps(source.as_posix(), ensure_ascii=False)
        git_default = home / '.gitconfig'
        if not git_default.exists() and (config / 'git/config').exists():
            git_default = config / 'git/config'
        git_config = location(None, 'GIT_CONFIG_GLOBAL', git_default)
        # The user's own excludesFile wins: it sits below this block, except on Omarchy.
        existing = without_block(read_text(git_config)[0]) if omarchy and git_config.is_file() else ''
        if not re.search(r'^\s*excludesfile\s*=', existing, re.M | re.I):
            body += '\n[core]\n    excludesFile = ' + json.dumps(ignore.as_posix(), ensure_ascii=False)
        merge(git_config, body, 'git/.gitconfig', 'git', last=omarchy)
        old_ignore = home / '.gitignore_global'
        if not args.manual and old_ignore.is_symlink() and is_legacy(absolute(old_ignore.parent / os.readlink(old_ignore)), 'git/.gitignore_global'):
            copy('git/.gitignore_global', old_ignore)
    if 'prompt' in components:
        prompt = location(None, 'STARSHIP_CONFIG', config / 'starship.toml')
        source = copy('starship/starship.toml')
        if args.manual or (prompt.is_symlink() and not known_link(prompt, 'starship/starship.toml')):
            keep(prompt, f'Set STARSHIP_CONFIG to {source} in your shell to use Psyche\'s prompt.')
        elif prompt.exists() and not known_link(prompt, 'starship/starship.toml') and not unchanged_install(prompt) and not args.replace_prompt:
            keep(prompt, 'Use --replace-prompt to back up and replace this config with Psyche\'s prompt.')
        else:
            copy('starship/starship.toml', prompt)
    if 'terminal' in components:
        if os.name == 'nt':
            raise ValueError('Ghostty settings target Linux/macOS; use Windows Terminal on native Windows')
        # The legacy filename also works with Ghostty versions before 1.2.3.
        target = config / 'ghostty/config.ghostty'
        if not target.exists():
            target = config / 'ghostty/config'
        merge(target, (ROOT / 'ghostty/config').read_text(encoding='utf-8'))
        kitty = (ROOT / 'kitty/kitty.conf').read_text(encoding='utf-8')
        if omarchy:
            # `omarchy font set` owns the font; its tools find kitty by socket name.
            kitty = re.sub(r'^(?:font_family|listen_on) .*\n', '', kitty, flags=re.M)
        merge(config / 'kitty/kitty.conf', kitty)
    if 'tmux' in components:
        if os.name == 'nt':
            raise ValueError('tmux is supported in Linux/WSL, not native Windows')
        source = copy('tmux/.tmux.conf')
        target = home / '.tmux.conf'
        # tmux reads only the first of these it finds; a new ~/.tmux.conf would hide the other.
        if not (target.exists() or target.is_symlink()) and (config / 'tmux/tmux.conf').exists():
            target = config / 'tmux/tmux.conf'
        body = 'source-file ' + shlex.quote(str(source))
        body += '\nbind r source-file ' + shlex.quote(str(target)) + ' \\; display "Reloaded!"'
        merge(target, body, 'tmux/.tmux.conf', 'tmux', last=omarchy)
    if 'ai' in components:
        if (codex / 'AGENTS.override.md').exists():
            print(f'Notice: {codex / "AGENTS.override.md"} takes precedence over AGENTS.md.', file=sys.stderr)
        preferences = (ROOT / 'ai/preferences.md').read_text(encoding='utf-8')
        merge(codex / 'AGENTS.md', preferences, markdown=True)
        merge(claude / 'CLAUDE.md', preferences, markdown=True)
        merge(gemini / 'GEMINI.md', preferences, markdown=True)
        # Agent Skills standard: Claude Code, Codex (~/.agents) and Gemini CLI.
        skill_homes = [claude / 'skills', agents / 'skills', gemini / 'skills']
        for skill in sorted((ROOT / 'ai/skills').glob('*/SKILL.md')):
            relative = skill.relative_to(ROOT).as_posix()
            if args.manual:
                copy(relative)
                continue
            for skills in skill_homes:
                copy(relative, skills / skill.parent.name / 'SKILL.md')
        if args.manual:
            homes = ', '.join(map(str, skill_homes))
            snippets.append(f'## Agent skills\n\nCopy the folders under {bundle / "ai/skills"} into {homes}.\n')
    if 'hooks' in components:
        script = copy(HOOK_SCRIPT).as_posix()
        if os.name == 'nt':
            command = f'"{Path(sys.executable).as_posix()}" "{script}"'
        else:
            # install.sh sets PSYCHE_PYTHON to a GC-rooted Nix Python when python3 is not on PATH.
            command = shlex.join([os.environ.get('PSYCHE_PYTHON') or 'python3', script])
        settings = claude / 'settings.json'
        if args.manual or settings.is_symlink():
            keep(settings, merge_hooks('', command))
        else:
            add(settings, merge_hooks(read_text(settings)[0], command).encode('utf-8'))
    if snippets:
        guide = bundle / 'INTEGRATION.md'
        add(guide, ('# Manual integration\n\nExisting files were kept. Add the relevant loader where it fits your\nstartup order, or use --adopt-shell for a backed-up prepend. Inspect overlapping\nalias/function names before adopting; arbitrary shell programs cannot be merged\nsemantically. Local settings below a loader normally override Psyche defaults.\n\n'
                    + '\n'.join(snippets)).encode('utf-8'))
        print(f'Integration instructions: {guide}')
    return plan, state


def install(plan, state, dry_run):
    changes = [(path, data) for path, data in plan.items()
               if path.is_symlink() or not path.exists() or path.read_bytes() != data]
    for path, _ in changes:
        print(f'{"Would update" if dry_run else "Update"} {path}')
    if dry_run or not changes:
        print(f'{len(changes)} file(s) would change.' if dry_run else 'Already up to date.')
        return
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup = state / 'backups' / (stamp + '-' + uuid.uuid4().hex[:8])
    backup.mkdir(parents=True, mode=0o700)
    entries = []
    # Back up every original before writing any destination. Backups may contain secrets.
    for index, (path, data) in enumerate(changes):
        entry = {'path': str(path), 'after': digest(data), 'existed': path.exists() or path.is_symlink()}
        if path.is_symlink():
            entry['link'] = os.readlink(path)
        if path.exists():
            entry['mode'] = stat.S_IMODE(path.stat().st_mode)
            entry['backup'] = str(index)
            atomic_write(backup / str(index), path.read_bytes())
        entries.append(entry)
    atomic_write(backup / 'manifest.json', json.dumps(entries, indent=2).encode())
    print(f'Backups: {backup}')
    for (path, data), entry in zip(changes, entries):
        atomic_write(path, data, entry.get('mode', 0o600))
    print('Installed. Open a new shell. Rerun after updating this repo.')


def restore(directory, dry_run):
    backup = absolute(directory)
    entries = json.loads((backup / 'manifest.json').read_text(encoding='utf-8'))
    # Refuse to discard edits made since this installation, before restoring anything.
    for entry in entries:
        path = Path(entry['path'])
        if path.is_symlink() or not path.is_file() or digest(path.read_bytes()) != entry['after']:
            raise ValueError(f'{path}: changed since installation; recover its backup manually')
        if 'backup' in entry:
            (backup / entry['backup']).read_bytes()
    for entry in reversed(entries):
        path = Path(entry['path'])
        print(f'{"Would restore" if dry_run else "Restore"} {path}')
        if dry_run:
            continue
        if 'link' in entry:
            path.unlink()
            path.symlink_to(entry['link'])
        elif entry['existed']:
            atomic_write(path, (backup / entry['backup']).read_bytes(), entry['mode'])
        else:
            path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--manual', action='store_true', help='deploy shared files and write integration snippets without editing user configs')
    parser.add_argument('--adopt-shell', action='store_true', help='back up and prepend loaders to existing hand-written shell files')
    parser.add_argument('--replace-prompt', action='store_true', help='back up and replace an existing or locally edited Starship config')
    parser.add_argument('--components', nargs='+', choices=['shell', 'git', 'prompt', 'tmux', 'terminal', 'ai', 'hooks'])
    parser.add_argument('--home', help='isolated target home; ignores environment path overrides')
    parser.add_argument('--config-home')
    parser.add_argument('--codex-home')
    parser.add_argument('--claude-home')
    parser.add_argument('--gemini-home')
    parser.add_argument('--agents-home', help='shared Agent Skills home used by Codex (default ~/.agents)')
    parser.add_argument('--zsh-dir')
    parser.add_argument('--powershell-profile', help='CurrentUserAllHosts profile path from PowerShell')
    parser.add_argument('--restore', metavar='BACKUP_DIRECTORY')
    args = parser.parse_args()
    try:
        if args.restore:
            restore(args.restore, args.dry_run)
        else:
            plan, state = make_plan(args)
            install(plan, state, args.dry_run)
    except (OSError, ValueError, UnicodeError) as error:
        print(f'psyche: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
