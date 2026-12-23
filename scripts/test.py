#!/usr/bin/env python3
"""Behavior tests against temporary homes; no packages or account state touched."""
import contextlib
import io
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import install
import maintain
import tools

ROOT = Path(__file__).resolve().parent.parent

SHELL_ALIASES = ['gs', 'ga', 'gaa', 'gc', 'gp', 'gpl', 'gd', 'gco', 'gl', 'gsu', 'grep', 'search',
                 'll', 'la', 'lla', 'l', '..', '...', '....', 'mk', 'copy', 'move', 'del',
                 'nixdev', 'nixrun', 'nsh', 'nixlock', 'nixup', 'nixcheck', 'nixs', 'rebuild',
                 'nix-hist', 'nix-clean', 'gwipe', 'reload']
SHELL_FUNCTIONS = ['git', 'git-nuke', 'f', 'loc', 'new', 'logrun', 'aliases', 'prr']
SHORTHANDS_KEPT = ('the user types these shorthands daily: restore the missing name instead of removing it as cleanup. '
                   'Drop a name from SHELL_ALIASES or SHELL_FUNCTIONS only when the user asked to remove it.')


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='psyche tests ')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / "home with space and 'quote-é"
        self.home.mkdir()
        self.profile = self.home / 'Documents/PowerShell/profile.ps1'

    def run_install(self, *args, ok=True):
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/install.py'),
                                 '--home', str(self.home), '--powershell-profile', str(self.profile), *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr + result.stdout)
        return result

    def backups(self):
        return sorted((self.home / '.local/state/psyche/backups').glob('*/manifest.json'))

    def write(self, relative, text):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        return path

    def test_dry_run_does_not_create_files(self):
        self.run_install('--dry-run')
        self.assertEqual(list(self.home.iterdir()), [])

    @unittest.skipIf(os.name == 'nt', 'Bash configuration')
    def test_handwritten_shell_is_kept_until_explicit_adoption(self):
        original = '#!/bin/bash\nexport KEEP_ME=yes\nalias gs="git status -sb"\n'
        path = self.write('.bashrc', original)
        self.run_install('--components', 'shell')
        self.assertEqual(path.read_text(encoding='utf-8'), original)
        self.assertTrue((self.home / '.config/psyche/INTEGRATION.md').exists())
        self.run_install('--components', 'shell', '--adopt-shell')
        self.assertTrue(path.read_text(encoding='utf-8').endswith(original))
        self.assertEqual(path.read_text(encoding='utf-8').count('# >>> psyche >>>'), 1)

    def test_manual_mode_keeps_all_user_configs(self):
        paths = {'.gitconfig': '[user]\n name = Mine\n', '.codex/AGENTS.md': 'My rules\n',
                 '.config/starship.toml': 'add_newline = false\n', '.claude/skills/voice/SKILL.md': 'My voice\n'}
        for path, content in paths.items():
            self.write(path, content)
        self.run_install('--manual')
        for path, content in paths.items():
            self.assertEqual((self.home / path).read_text(encoding='utf-8'), content)
        self.assertFalse(self.profile.exists())
        self.assertFalse((self.home / '.gemini/skills').exists())
        self.assertTrue((self.home / '.config/psyche/ai/skills/voice/SKILL.md').exists())

    def test_custom_prompt_and_later_edits_are_preserved(self):
        path = self.write('.config/starship.toml', 'add_newline = false\n')
        self.run_install('--components', 'prompt')
        self.assertEqual(path.read_text(encoding='utf-8'), 'add_newline = false\n')
        self.run_install('--components', 'prompt', '--replace-prompt')
        self.assertEqual(path.read_bytes(), (ROOT / 'starship/starship.toml').read_bytes())
        content = path.read_text(encoding='utf-8') + '\n# My local change\n'
        path.write_text(content, encoding='utf-8')
        self.run_install('--components', 'prompt')
        self.assertEqual(path.read_text(encoding='utf-8'), content)

    @unittest.skipIf(os.name == 'nt', 'Unix entry point')
    def test_unix_entry_point(self):
        result = subprocess.run(['bash', str(ROOT / 'scripts/install.sh'), '--home', str(self.home), '--dry-run'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(list(self.home.iterdir()), [])

    @unittest.skipIf(os.name == 'nt', 'Ghostty targets Unix desktops')
    def test_ghostty_defaults_preserve_local_overrides(self):
        path = self.write('.config/ghostty/config.ghostty', 'font-size = 16\n')
        kitty = self.write('.config/kitty/kitty.conf', 'font_size 15.0\n')
        self.run_install('--components', 'terminal')
        self.assertTrue(path.read_text(encoding='utf-8').endswith('font-size = 16\n'))
        self.assertIn('background = #252930', path.read_text(encoding='utf-8'))
        self.assertFalse((path.parent / 'config').exists())
        self.assertTrue(kitty.read_text(encoding='utf-8').endswith('font_size 15.0\n'))
        self.assertIn('background #252930', kitty.read_text(encoding='utf-8'))
        self.run_install('--components', 'terminal')
        self.assertEqual(len(self.backups()), 1)

    def test_prompt_keeps_symbols_and_both_diff_counts(self):
        prompt = (ROOT / 'starship/starship.toml').read_text(encoding='utf-8')
        kept = 'the user chose these prompt symbols and both Git diff counts; keep them when restyling the prompt'
        for symbol in ['\ue0b6', '\ue0b0', '🌱', '🔖', '❄️', '➜', '✗']:
            self.assertTrue(symbol in prompt, f'starship.toml lost {symbol!r}: {kept}')
        metrics = re.search(r'\[git_metrics\]\n(.*?)\n\n', prompt, re.S)
        self.assertIsNotNone(metrics, f'starship.toml lost [git_metrics]: {kept}')
        for line in ['disabled = false', 'only_nonzero_diffs = false', '$added', '$deleted']:
            self.assertIn(line, metrics.group(1), f'[git_metrics] needs {line!r}: {kept}')

    def test_install_is_idempotent_and_prompt_unchanged(self):
        self.run_install()
        first = {p.relative_to(self.home): p.read_bytes() for p in self.home.rglob('*') if p.is_file()}
        self.run_install()
        second = {p.relative_to(self.home): p.read_bytes() for p in self.home.rglob('*') if p.is_file()}
        self.assertEqual(first, second)
        self.assertEqual((self.home / '.config/starship.toml').read_bytes(),
                         (ROOT / 'starship/starship.toml').read_bytes())

    def test_git_overrides_and_identity_survive(self):
        local = '[user]\n name = Local Name\n email = local@example.invalid\n[pull]\n ff = false\n[core]\n pager = more\n'
        path = self.write('.gitconfig', local)
        self.run_install('--components', 'git')
        self.assertTrue(path.read_text(encoding='utf-8').endswith(local))
        if shutil.which('git'):
            def config(key):
                return subprocess.check_output(['git', 'config', '--file', str(path), '--includes', '--get', key], text=True).strip()
            self.assertEqual(config('user.name'), 'Local Name')
            self.assertEqual(config('pull.ff'), 'false')
            self.assertEqual(config('core.pager'), 'more')
            self.assertEqual(config('init.defaultBranch'), 'main')

    def test_native_ai_rules_preserve_existing_content(self):
        self.write('.codex/AGENTS.md', 'Existing Codex preference.\n')
        self.write('.claude/CLAUDE.md', 'Existing Claude preference.\n')
        self.run_install('--components', 'ai')
        for path in ['.codex/AGENTS.md', '.claude/CLAUDE.md', '.gemini/GEMINI.md']:
            content = (self.home / path).read_text(encoding='utf-8')
            self.assertIn((ROOT / 'ai/preferences.md').read_text(encoding='utf-8'), content)
            if not path.startswith('.gemini'):
                self.assertIn('Existing', content)
        self.run_install('--components', 'ai')
        self.assertEqual(len(self.backups()), 1)

    def test_skills_deploy_to_every_agent(self):
        self.run_install('--components', 'ai')
        names = sorted(p.parent.name for p in (ROOT / 'ai/skills').glob('*/SKILL.md'))
        self.assertIn('refine', names)
        for home in ['.claude/skills', '.agents/skills', '.gemini/skills']:
            for name in names:
                deployed = self.home / home / name / 'SKILL.md'
                self.assertEqual(deployed.read_bytes(), (ROOT / 'ai/skills' / name / 'SKILL.md').read_bytes())

    def test_preferences_keep_the_verification_pyramid(self):
        # The verification pyramid is the foundation of the factory loop; its layers and order are fixed.
        text = (ROOT / 'ai/preferences.md').read_text(encoding='utf-8')
        layers = re.findall(r'^\d\. \*\*(.+?)\.\*\*', text, re.M)
        self.assertEqual(layers, ['Codebase', 'Static analysis', 'Verification', 'Prose', 'Human review'],
                         'ai/preferences.md must list the verification pyramid layers, cheapest first')

    def test_skills_have_standard_frontmatter(self):
        for skill in (ROOT / 'ai/skills').glob('*/SKILL.md'):
            head = skill.read_text(encoding='utf-8').split('---')[1]
            self.assertIn(f'name: {skill.parent.name}\n', head)
            description = re.search(r'\ndescription: (.*)\n', head).group(1)
            if not description.startswith('"'):
                self.assertNotRegex(description, r': | #', f'{skill}: quote a description containing ": " or " #"; plain YAML scalars end there')
            self.assertTrue(40 <= len(description.strip('"')) <= 1024, skill)
            # claude.ai's skill uploader rejects anything that looks like an XML tag.
            self.assertNotRegex(description, r'[<>]', f'{skill}: claude.ai rejects XML-like tags in descriptions')

    def test_compaction_hooks_merge_into_claude_settings(self):
        settings = self.write('.claude/settings.json', json.dumps(
            {'model': 'opus', 'hooks': {'Stop': [{'hooks': [{'type': 'command', 'command': 'mine'}]}]}}))
        self.run_install('--components', 'hooks')
        self.run_install('--components', 'hooks')
        self.assertEqual(len(self.backups()), 1)
        hooks = json.loads(settings.read_text(encoding='utf-8'))['hooks']
        self.assertEqual(hooks['Stop'][0]['hooks'][0]['command'], 'mine')
        plugin = json.loads((ROOT / 'ai/hooks/hooks.json').read_text(encoding='utf-8'))['hooks']
        self.assertEqual(set(plugin) - set(hooks), set())
        script = self.home / '.config/psyche/ai/hooks/compact.py'
        self.assertEqual(script.read_bytes(), (ROOT / 'ai/hooks/compact.py').read_bytes())
        for event, groups in plugin.items():
            self.assertEqual(len(hooks[event]), 1, event)
            self.assertEqual(hooks[event][0]['matcher'], groups[0]['matcher'])
            command = hooks[event][0]['hooks'][0]['command']
            event_json = json.dumps({'hook_event_name': event, 'session_id': 'probe', 'source': 'startup'})
            ran = subprocess.run(command, shell=True, input=event_json, capture_output=True, text=True,
                                 env=dict(os.environ, CLAUDE_CONFIG_DIR=str(self.home / '.claude')))
            self.assertEqual((ran.returncode, ran.stderr), (0, ''), command)

    def test_reinstall_keeps_user_handlers_grouped_with_psyche(self):
        self.run_install('--components', 'hooks')
        settings = self.home / '.claude/settings.json'
        data = json.loads(settings.read_text(encoding='utf-8'))
        data['hooks']['PreCompact'][0]['hooks'].append({'type': 'command', 'command': 'save-my-state'})
        settings.write_text(json.dumps(data), encoding='utf-8')
        self.run_install('--components', 'hooks')
        groups = json.loads(settings.read_text(encoding='utf-8'))['hooks']['PreCompact']
        commands = [h['command'] for g in groups for h in g['hooks']]
        self.assertIn('save-my-state', commands)
        self.assertEqual(sum('compact.py' in c for c in commands), 1)

    @unittest.skipIf(os.name == 'nt', 'install.sh sets PSYCHE_PYTHON on Unix')
    def test_hook_uses_interpreter_from_nix_fallback(self):
        python = '/state/psyche/python/bin/python3'
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/install.py'), '--home', str(self.home),
                                 '--components', 'hooks'], capture_output=True, text=True,
                                env=dict(os.environ, PSYCHE_PYTHON=python))
        self.assertEqual(result.returncode, 0, result.stderr)
        hooks = json.loads((self.home / '.claude/settings.json').read_text(encoding='utf-8'))['hooks']
        self.assertTrue(hooks['PreCompact'][0]['hooks'][0]['command'].startswith(python + ' '))

    def test_plugin_hooks_point_at_shipped_script(self):
        plugin = json.loads((ROOT / 'ai/hooks/hooks.json').read_text(encoding='utf-8'))['hooks']
        for groups in plugin.values():
            for hook in (h for g in groups for h in g['hooks']):
                self.assertIn('"${CLAUDE_PLUGIN_ROOT}/hooks/compact.py"', hook['command'])
        manifest = json.loads((ROOT / 'ai/.claude-plugin/plugin.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['name'], 'psyche')

    def test_maintenance_dry_run_reports_without_changes(self):
        vault = self.home / 'vault'
        vault.mkdir()
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home), PSYCHE_BRAIN='')
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/maintain.py'), '--dry-run',
                                 '--vault', str(vault), '--repos', str(self.home / 'none')],
                                capture_output=True, text=True, env=env)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        reports = list(vault.glob('Areas/Machines/*/*.md'))
        self.assertEqual(len(reports), 1)
        self.assertTrue(reports[0].name.endswith('-dry-run.md'), 'previews must not replace a real report')
        text = reports[0].read_text(encoding='utf-8')
        for heading in ['## Storage', '## Nix garbage collection', '## Git worktrees', 'status: ']:
            self.assertIn(heading, text)
        self.assertEqual(len(list((self.home / '.local/state/psyche/reports').glob('*.md'))), 1)

    def test_no_personal_data_in_repository(self):
        """This repo is public. Generic patterns here; personal terms (name, hostnames,
        accounts) go one per line in the untracked ~/.config/psyche/private-terms."""
        patterns = {
            'email address': r'[A-Za-z0-9._%+-]+@(?!example\.|users\.noreply\.github\.com|noreply\.)[A-Za-z0-9-]+\.[A-Za-z0-9.-]*[A-Za-z]{2,}',
            'home path': r'(?:/Users/|/home/|[A-Z]:\\{1,2}Users\\{1,2})(?!runner\b)[A-Za-z][\w.-]+',
            'cloud account path': r'GoogleDrive-[\w.+-]+@',
            'token': r'\b(?:ghp_|github_pat_|gho_|sk-ant-|AKIA)[A-Za-z0-9_]{12,}',
        }
        private = Path.home() / '.config/psyche/private-terms'
        terms = [t.strip() for t in private.read_text(encoding='utf-8').splitlines()
                 if t.strip() and not t.startswith('#')] if private.is_file() else []
        allowed = ['git@github.com', 'noreply@anthropic.com']
        problems = []
        # Tracked files in a checkout; the Nix sandbox copy has no .git and holds only tracked files.
        if (ROOT / '.git').exists():
            listed = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '-z'], capture_output=True, text=True, check=True)
            files = [ROOT / name for name in listed.stdout.split('\0') if name]
        else:
            files = [p for p in ROOT.rglob('*') if p.is_file()]
        for path in sorted(files):
            if not path.is_file() or path.name == 'flake.lock':
                continue
            text = path.read_text(encoding='utf-8', errors='ignore')
            for allow in allowed:
                text = text.replace(allow, '')
            for label, pattern in patterns.items():
                for match in re.finditer(pattern, text):
                    problems.append(f'{path.relative_to(ROOT)}: {label}: {match.group(0)}')
            lowered = text.lower()
            problems += [f'{path.relative_to(ROOT)}: private term #{i + 1}'
                         for i, term in enumerate(terms) if term.lower() in lowered]
        self.assertEqual(problems, [], 'Personal data in a public repo; use placeholders, $HOME or globs.')

    def test_worktree_pruning_counts_each_repository_once(self):
        root = self.home / 'sources'
        repo = root / 'owner/repo'
        repo.mkdir(parents=True)
        git = ['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', '-C', str(repo)]
        subprocess.run(git + ['init', '-q'], check=True)
        subprocess.run(git + ['commit', '-q', '--allow-empty', '-m', 'init'], check=True)
        subprocess.run(git + ['worktree', 'add', '-q', str(root / 'owner/repo.feature')], check=True)
        lines, warnings = maintain.git_worktrees([root], dry_run=True)
        self.assertIn('Scanned 1 repo(s)', lines[0])
        self.assertEqual(lines[1:], ['- `repo`: would prune 0, 1 linked worktree(s) remain'])
        self.assertEqual(warnings, [])

    def test_udisks_reports_failing_drives(self):
        drives = '/org/freedesktop/UDisks2/drives/'
        answers = {('Good', 'SmartCriticalWarning'): '{"type":"as","data":[]}',
                   ('Worn', 'SmartCriticalWarning'): '{"type":"as","data":["spare"]}',
                   ('Sata', 'SmartFailing'): '{"type":"b","data":true}'}

        def fake(command, timeout=600):
            if 'tree' in command:
                return 0, '\n'.join(drives + name for name in ['Good', 'Worn', 'Sata', 'UsbStick'])
            answer = answers.get((command[4].rsplit('/', 1)[1], command[-1]))
            return (0, answer) if answer else (1, 'no such interface')

        with mock.patch('maintain.run', fake):
            self.assertEqual(maintain.udisks_health(),
                             [('Good', None), ('Worn', 'spare'), ('Sata', 'SMART failing')])

    def test_systemd_quote_survives_specifiers(self):
        self.assertEqual(maintain.systemd_quote('a b%h$X"\\'), '"a b%%h$$X\\"\\\\"')

    def test_escaped_windows_git_include_migrates(self):
        text = '[include]\n\tpath = "C:\\\\src\\\\pysche\\\\git\\\\.gitconfig"\n[user]\n'
        self.assertEqual(install.remove_legacy(text, 'git/.gitconfig', 'git'), '[user]\n')

    @unittest.skipIf(os.name == 'nt', 'POSIX stub executables')
    def test_github_mcp_registers_launcher_by_absolute_path(self):
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        for name in ['claude', 'codex', 'gemini', 'psyche-github-mcp']:
            stub = bin_dir / name
            stub.write_text('#!/bin/sh\n')
            stub.chmod(0o755)
        env = dict(os.environ, PATH=str(bin_dir), SRC_ENDPOINT='')
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/mcp.py'), '--dry-run'],
                                capture_output=True, text=True, env=env, check=True)
        github = [line for line in result.stdout.splitlines() if ' github' in line and ' add' in line]
        launcher = str(bin_dir / 'psyche-github-mcp')
        self.assertEqual(len(github), 3, result.stdout)
        self.assertTrue(all(line.endswith(launcher) or json.dumps(launcher) in line for line in github), github)
        self.assertNotIn('Bearer', ' '.join(github))

    @unittest.skipIf(os.name == 'nt', 'POSIX stub executables')
    def test_paper_mcp_registers_design_cli_not_libpaper(self):
        bin_dir = self.home / 'bin'
        design_cli = self.home / '.paper/bin/paper'
        for stub in [*(bin_dir / name for name in ['claude', 'codex', 'gemini', 'paper']), design_cli]:
            stub.parent.mkdir(parents=True, exist_ok=True)
            stub.write_text('#!/bin/sh\n')
            stub.chmod(0o755)
        env = dict(os.environ, HOME=str(self.home), PATH=str(bin_dir), SRC_ENDPOINT='')
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/mcp.py'), '--dry-run'],
                                capture_output=True, text=True, env=env, check=True)
        paper = [line for line in result.stdout.splitlines() if ' paper ' in line and ' add' in line]
        spec = json.dumps({'type': 'stdio', 'command': str(design_cli), 'args': ['mcp']})
        self.assertEqual(paper, [
            f'Would run: claude mcp add-json -s user paper {spec}',
            f'Would run: codex mcp add paper -- {design_cli} mcp',
            f'Would run: gemini mcp add --scope user paper {design_cli} mcp',
        ])

    def test_xdg_only_git_config_stays_authoritative(self):
        path = self.write('.config/git/config', '[pull]\n ff = false\n')
        self.run_install('--components', 'git')
        self.assertFalse((self.home / '.gitconfig').exists())
        self.assertTrue(path.read_text(encoding='utf-8').endswith('[pull]\n ff = false\n'))

    @unittest.skipIf(os.name == 'nt', 'Omarchy is Linux')
    def test_omarchy_defaults_yield_to_psyche(self):
        (self.home / '.local/state/omarchy').mkdir(parents=True)
        rules = self.write('.agents/AGENTS.md', 'shared rules\n')
        for link in ['.claude/CLAUDE.md', '.codex/AGENTS.md']:
            (self.home / link).parent.mkdir(parents=True)
            (self.home / link).symlink_to(rules)
        bashrc = self.write('.bashrc', '# >>> psyche >>>\nold\n# <<< psyche <<<\nalias gs=distro\n')
        git = self.write('.config/git/config', '[init]\n\tdefaultBranch = master\n[pull]\n\trebase = true\n')
        tmux = self.write('.config/tmux/tmux.conf', 'set -g prefix C-Space\n')
        kitty = self.write('.config/kitty/kitty.conf', 'include theme.conf\n')
        self.run_install('--adopt-shell')
        for path in [bashrc, git, tmux]:
            text = path.read_text(encoding='utf-8')
            self.assertTrue(text.endswith('# <<< psyche <<<\n'), path)
            self.assertEqual(text.count('# >>> psyche >>>'), 1, path)
        for key, value in [('init.defaultBranch', 'main'), ('pull.rebase', 'false')]:
            got = subprocess.run(['git', 'config', '--includes', '--file', str(git), key], capture_output=True, text=True)
            self.assertEqual(got.stdout.strip(), value)
        self.assertFalse((self.home / '.tmux.conf').exists(), 'would hide ~/.config/tmux/tmux.conf')
        self.assertNotRegex(kitty.read_text(encoding='utf-8'), r'(?m)^(font_family|listen_on)')
        self.assertTrue((self.home / '.claude/CLAUDE.md').is_symlink())
        self.assertEqual(rules.read_text(encoding='utf-8').count('<!-- psyche:start -->'), 1)
        self.run_install('--adopt-shell')
        self.assertEqual(len(self.backups()), 1)

    def test_omarchy_keeps_the_users_git_ignore_file(self):
        (self.home / '.local/state/omarchy').mkdir(parents=True)
        git = self.write('.gitconfig', '# >>> psyche >>>\n[core]\n\texcludesFile = /old\n# <<< psyche <<<\n[core]\n\texcludesFile = /mine\n')
        for _ in range(2):
            self.run_install('--components', 'git')
            got = subprocess.run(['git', 'config', '--includes', '--file', str(git), 'core.excludesFile'], capture_output=True, text=True)
            self.assertEqual(got.stdout.strip(), '/mine')

    @unittest.skipIf(os.name == 'nt', 'symlinks need privileges')
    def test_cyclic_agent_link_is_kept(self):
        link = self.home / '.codex/AGENTS.md'
        link.parent.mkdir(parents=True)
        link.symlink_to('other.md')
        (link.parent / 'other.md').symlink_to('AGENTS.md')
        self.run_install('--components', 'ai')
        self.assertEqual(os.readlink(link), 'other.md')

    @unittest.skipUnless(sys.platform == 'linux', 'Omarchy is Linux')
    def test_omarchy_installs_desktop_plugins_before_enabling_them(self):
        self.write('.config/hypr/hyprland.lua', 'require("default.hypr.toggles")\n')
        self.write('.config/omarchy/shell.json', '{}')
        self.write('default/themed/t3code.css.tpl', '')
        self.write('bin/hyprctl', '#!/bin/sh\nexit 0\n').chmod(0o755)
        self.write('bin/omarchy-shell', """#!/bin/sh
if [ "$*" = "shell rescanPlugins" ]; then
    ls "$HOME/.config/omarchy/plugins" > "$HOME/catalog"
fi
""").chmod(0o755)
        self.write('bin/omarchy', """#!/bin/sh
if [ "$1 $2" = "plugin enable" ]; then
    grep -Fx "$3" "$HOME/catalog" >> "$HOME/enabled" || exit 1
fi
""").chmod(0o755)
        env = {**os.environ, 'HOME': str(self.home), 'OMARCHY_PATH': str(self.home),
               'PSYCHE_BRAIN': str(self.home / 'brain'), 'PATH': f'{self.home}/bin:{os.environ["PATH"]}'}
        subprocess.run(['bash', str(ROOT / 'omarchy/apply.sh')], env=env, check=True, capture_output=True)
        enabled = (self.home / 'enabled').read_text().splitlines()
        for plugin in ['psyche.window-switcher', 'psyche.flight-clock']:
            self.assertIn(plugin, enabled)
            path = self.home / '.config/omarchy/plugins' / plugin
            manifest = json.loads((path / 'manifest.json').read_text())
            self.assertEqual(manifest['id'], plugin)
            self.assertTrue((path / manifest['entryPoints']['service']).is_file())

    @unittest.skipIf(os.name == 'nt', 'Linux only')
    def test_omarchy_agent_opens_t3_code(self):
        stubs = Path(self.temp.name) / 'stubs'
        original = Path(self.temp.name) / 'omarchy/bin/omarchy-agent'
        for path in [original, *(stubs / name for name in ['wl-copy', 'omarchy-notification-send', 'omarchy-launch-or-focus'])]:
            path.parent.mkdir(parents=True, exist_ok=True)
            read = 'cat; ' if path.name == 'wl-copy' else ''
            path.write_text(f'#!/bin/sh\n{read}echo "[{path.name}]" "$@"\n', encoding='utf-8')
            path.chmod(0o755)
        env = {**os.environ, 'PATH': f'{stubs}{os.pathsep}{os.environ["PATH"]}', 'OMARCHY_PATH': str(original.parent.parent)}

        def run(*args):
            return subprocess.run(['bash', str(ROOT / 'omarchy/bin/omarchy-agent'), *args], env=env, capture_output=True, text=True, check=True).stdout

        for args in [(), ('--pick',), ('--agent', 'claude')]:
            self.assertTrue(run(*args).startswith('[omarchy-launch-or-focus] com.t3tools.T3Code'), args)
        prompted = run('--pick', '--prompt', 'why did it crash')
        self.assertTrue(prompted.startswith('why did it crash[wl-copy]'), prompted)
        self.assertIn('[omarchy-launch-or-focus]', prompted)
        for args in [('--agent', 'grok'), ('--agent', 'claude', '--app-id=org.omarchy.claude'), ('--pick', '--continue'), ('--inline', '--prompt', 'x')]:
            self.assertEqual(run(*args), f'[omarchy-agent] {" ".join(args)}\n')

    @unittest.skipUnless(os.name == 'posix' and shutil.which('rclone'), 'needs rclone')
    def test_brain_sync_keeps_obsidian_looks_per_machine(self):
        drive, vault = Path(self.temp.name) / 'drive', Path(self.temp.name) / 'vault'
        for side in [drive, vault]:
            (side / '.obsidian/themes/Omarchy').mkdir(parents=True)
            (side / '.obsidian/appearance.json').write_text(side.name, encoding='utf-8')
            (side / f'{side.name}.md').write_text('note', encoding='utf-8')
        theme = vault / '.obsidian/themes/Omarchy/theme.css'
        theme.write_text('colors', encoding='utf-8')
        env = {**os.environ, 'HOME': str(self.home), 'XDG_CACHE_HOME': str(self.home / 'cache'),
               'PSYCHE_BRAIN_REMOTE': str(drive), 'PSYCHE_BRAIN': str(vault)}
        stubs = Path(self.temp.name) / 'stubs'
        stubs.mkdir()
        (stubs / 'systemctl').write_text('#!/bin/sh\n', encoding='utf-8')
        (stubs / 'systemctl').chmod(0o755)
        env['PATH'] = f'{stubs}{os.pathsep}{env["PATH"]}'
        for command in ['setup', 'sync']:
            subprocess.run(['bash', str(ROOT / 'scripts/brain-sync.sh'), command], env=env, capture_output=True, check=True)
        for side in [drive, vault]:
            self.assertEqual((side / '.obsidian/appearance.json').read_text(encoding='utf-8'), side.name)
            self.assertTrue((side / 'drive.md').exists() and (side / 'vault.md').exists())
        self.assertTrue(theme.exists())
        self.assertFalse((drive / '.obsidian/themes/Omarchy/theme.css').exists())

    def test_codex_override_is_reported(self):
        self.write('.codex/AGENTS.override.md', 'Special profile\n')
        result = self.run_install('--components', 'ai')
        self.assertIn('takes precedence', result.stderr)

    def test_explicit_paths_and_isolated_environment(self):
        outside = Path(self.temp.name) / 'must not touch'
        with mock.patch.dict(os.environ, {'CODEX_HOME': str(outside), 'STARSHIP_CONFIG': str(outside / 'prompt')}):
            self.run_install('--components', 'ai', 'prompt')
        self.assertFalse(outside.exists())
        custom = self.home / 'custom codex'
        self.run_install('--components', 'ai', '--codex-home', str(custom))
        self.assertTrue((custom / 'AGENTS.md').exists())

    def test_malformed_block_fails_before_any_writes(self):
        path = self.write('.codex/AGENTS.md', '<!-- psyche:start -->\nbroken\n')
        self.run_install(ok=False)
        self.assertEqual(path.read_text(encoding='utf-8'), '<!-- psyche:start -->\nbroken\n')
        self.assertFalse((self.home / '.config').exists())

    def test_directory_conflict_fails_before_any_writes(self):
        (self.home / '.gitconfig').mkdir()
        self.run_install(ok=False)
        self.assertFalse((self.home / '.config').exists())

    @unittest.skipIf(os.name == 'nt', 'symlink creation can require Windows privileges')
    def test_unrelated_symlink_is_not_modified(self):
        target = self.write('outside', 'untouched\n')
        (self.home / '.bashrc').symlink_to(target)
        self.run_install()
        self.assertEqual(target.read_text(encoding='utf-8'), 'untouched\n')
        self.assertTrue((self.home / '.bashrc').is_symlink())
        self.assertTrue((self.home / '.config/psyche/INTEGRATION.md').exists())

    @unittest.skipIf(os.name == 'nt', 'Unix legacy installation')
    def test_legacy_source_lines_and_links_migrate(self):
        # A checkout under the old name, moved away from this one's directory.
        old = Path(self.temp.name) / 'old sources' / 'pysche'
        self.write('.bashrc', f'# Pysche Tools\nsource {old}/bash/.bashrc\nexport KEEP_ME=yes\n')
        self.write('.gitconfig', f'[include]\n    path = {old}/git/.gitconfig\n[user]\n name = Kept\n')
        (self.home / '.config').mkdir()
        (self.home / '.config/starship.toml').symlink_to(old / 'starship/starship.toml')
        (self.home / '.gitignore_global').symlink_to(old / 'git/.gitignore_global')
        self.run_install()
        self.assertNotIn(str(old), (self.home / '.bashrc').read_text(encoding='utf-8'))
        self.assertNotIn(str(old), (self.home / '.gitconfig').read_text(encoding='utf-8'))
        self.assertIn('export KEEP_ME=yes', (self.home / '.bashrc').read_text(encoding='utf-8'))
        self.assertFalse((self.home / '.config/starship.toml').is_symlink())
        self.assertFalse((self.home / '.gitignore_global').is_symlink())

    def test_restore_original_bytes_and_remove_new_files(self):
        original = b'[user]\r\n name = Original\r\n'
        path = self.home / '.gitconfig'
        path.write_bytes(original)
        self.run_install()
        backup = self.backups()[0].parent
        self.run_install('--restore', str(backup), '--dry-run')
        self.assertNotEqual(path.read_bytes(), original)
        self.run_install('--restore', str(backup))
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse((self.home / '.config/starship.toml').exists())

    def test_restore_refuses_later_edits_without_partial_restore(self):
        self.run_install()
        backup = self.backups()[0].parent
        path = self.home / '.gitconfig'
        path.write_text(path.read_text(encoding='utf-8') + '# Later edit\n', encoding='utf-8')
        self.run_install('--restore', str(backup), ok=False)
        self.assertTrue((self.home / '.config/starship.toml').exists())
        self.assertIn('Later edit', path.read_text(encoding='utf-8'))

    def test_utf16_powershell_profile_is_preserved(self):
        self.profile.parent.mkdir(parents=True)
        self.profile.write_bytes('# Local preference\r\n'.encode('utf-16'))
        self.run_install('--components', 'shell', '--adopt-shell')
        data = self.profile.read_bytes()
        self.assertTrue(data.startswith(b'\xff\xfe'))
        self.assertIn('# Local preference\r\n', data.decode('utf-16'))
        self.run_install('--components', 'shell')
        self.assertEqual(data, self.profile.read_bytes())

    @unittest.skipIf(os.name == 'nt', 'Unix login files')
    def test_macos_uses_existing_login_file(self):
        self.write('.profile', 'export KEEP_LOGIN=yes\n')
        args = mock.Mock(home=str(self.home), config_home=None, codex_home=None,
                         claude_home=None, zsh_dir=None, powershell_profile=None, components=['shell'],
                         manual=False, adopt_shell=True, replace_prompt=False)
        with mock.patch('install.platform.system', return_value='Darwin'):
            plan, _ = install.make_plan(args)
        self.assertIn(self.home / '.profile', plan)
        self.assertNotIn(self.home / '.bash_profile', plan)
        self.assertIn(b'KEEP_LOGIN=yes', plan[self.home / '.profile'])

    @unittest.skipIf(os.name == 'nt', 'Unix permissions')
    def test_backups_are_private(self):
        self.write('.gitconfig', '[user]\n name = Private\n')
        self.run_install('--components', 'git')
        backup = self.backups()[0].parent
        self.assertEqual(backup.stat().st_mode & 0o777, 0o700)
        for path in backup.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    @unittest.skipIf(os.name == 'nt', 'Unix shell behavior')
    def test_shells_without_optional_tools_or_with_old_fzf(self):
        self.run_install('--components', 'shell')
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        fake_fzf = bin_dir / 'fzf'
        fake_fzf.write_text('#!/bin/sh\necho unsupported >&2\nexit 2\n', encoding='utf-8')
        fake_fzf.chmod(0o755)
        fake_starship = bin_dir / 'starship'
        fake_starship.write_text('#!/bin/sh\necho prompt-on-dumb-terminal >&2\nexit 1\n', encoding='utf-8')
        fake_starship.chmod(0o755)
        # compinit uses the system mv when persisting its completion cache.
        (bin_dir / 'mv').symlink_to(shutil.which('mv'))
        (bin_dir / 'uname').symlink_to(shutil.which('uname'))
        env = {**os.environ, 'HOME': str(self.home), 'ZDOTDIR': str(self.home), 'PATH': str(bin_dir), 'TERM': 'dumb'}
        for shell, relative in [('bash', 'bash/.bashrc'), ('zsh', 'zsh/.zshrc')]:
            executable = shutil.which(shell)
            if not executable:
                continue
            flags = ['--noprofile', '--norc', '-ic'] if shell == 'bash' else ['-df', '-ic']
            # Pass paths as positional parameters to cover spaces, quotes and Unicode.
            sourced_ok = 'sourcing must return 0: a failing status breaks callers that chain `reload && ...` or run under set -e'
            script = ('. "$1" || echo "NONZERO"; . "$1" || echo "NONZERO"; for name in ' + ' '.join(SHELL_ALIASES) + '; do alias "$name" >/dev/null 2>&1 || echo "MISSING alias $name"; done; '
                      'for name in ' + ' '.join(SHELL_FUNCTIONS) + '; do typeset -f "$name" >/dev/null || echo "MISSING function $name"; done; printf "READY\\n"')
            loader = self.home / ('.bashrc' if shell == 'bash' else '.zshrc')
            result = subprocess.run([executable, *flags, script, 'test', str(loader)], env=env, capture_output=True, text=True)
            self.assertNotIn('MISSING', result.stdout, f'{shell}: {SHORTHANDS_KEPT}')
            self.assertNotIn('NONZERO', result.stdout, f'{shell} interactive: {sourced_ok}')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, 'READY\n')
            self.assertNotIn('unsupported', result.stderr)
            self.assertNotIn('prompt-on-dumb-terminal', result.stderr)
            self.assertNotIn('command not found', result.stderr)
            script = '. "$1" || exit 7; test -z "${PSYCHE_BASH_LOADED:-}${PSYCHE_ZSH_LOADED:-}"'
            result = subprocess.run([executable, '-c', script, 'test', str(ROOT / relative)], env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 7, f'{shell} non-interactive: {sourced_ok}')
            self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which('pwsh') or shutil.which('powershell'), 'PowerShell unavailable')
    def test_powershell_entry_and_profile(self):
        executable = shutil.which('pwsh') or shutil.which('powershell')
        result = subprocess.run([executable, '-NoProfile', '-File', str(ROOT / 'scripts/install.ps1'),
                                 '--home', str(self.home), '--powershell-profile', str(self.profile), '--components', 'shell'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        escaped = str(self.profile).replace("'", "''")
        command = f"$ErrorActionPreference = 'Stop'; . '{escaped}'; . '{escaped}'; Write-Output READY"
        # Optional executables should be absent, leaving native PowerShell usable.
        result = subprocess.run([executable, '-NoProfile', '-Command', command],
                                env={**os.environ, 'PATH': '', 'HOME': str(self.home)}, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'READY')


class PackageTests(unittest.TestCase):
    def test_ghostty_platform_packages(self):
        with mock.patch('tools.platform.system', return_value='Darwin'):
            self.assertEqual(tools.package_command('brew', 'ghostty'), ['brew', 'install', '--cask', 'ghostty'])
            with self.assertRaises(ValueError):
                tools.package_command('nix', 'ghostty')
        with mock.patch('tools.platform.system', return_value='Linux'):
            self.assertIn(f'path:{ROOT}#ghostty', tools.package_command('nix', 'ghostty'))
        with self.assertRaises(ValueError):
            tools.package_command('winget', 'ghostty')

    def test_default_core_request(self):
        manager = 'winget' if os.name == 'nt' else 'brew'
        with mock.patch.object(sys, 'argv', ['tools.py', '--manager', manager, '--dry-run']), \
             mock.patch('tools.shutil.which', return_value=None), \
             mock.patch('tools.subprocess.run') as run, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(tools.main(), 0)
            self.assertEqual(output.getvalue().count('Run:'), 3)
            run.assert_not_called()

    def test_windows_ids_and_nix_pins(self):
        self.assertIn('BurntSushi.ripgrep.MSVC', tools.package_command('winget', 'ripgrep'))
        self.assertIn(f'path:{ROOT}#starship', tools.package_command('nix', 'starship'))
        with self.assertRaises(ValueError):
            tools.package_command('winget', 'tmux')

    def test_package_failure_is_nonzero_and_stops(self):
        manager = 'winget' if os.name == 'nt' else 'brew'
        def which(name):
            return '/mock/' + name if name == manager else None
        with mock.patch.object(sys, 'argv', ['tools.py', '--manager', manager, 'git', 'ripgrep']), \
             mock.patch('tools.shutil.which', side_effect=which), \
             mock.patch('tools.subprocess.run', side_effect=subprocess.CalledProcessError(1, manager)) as run, \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(tools.main(), 1)
            self.assertEqual(run.call_count, 1)

    def test_dry_run_and_installed_command_detection(self):
        manager = 'winget' if os.name == 'nt' else 'apt'
        with mock.patch.object(sys, 'argv', ['tools.py', '--manager', manager, '--dry-run', 'ripgrep']), \
             mock.patch('tools.shutil.which', return_value=None), \
             mock.patch('tools.subprocess.run') as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(tools.main(), 0)
            run.assert_not_called()
        with mock.patch.object(sys, 'argv', ['tools.py', '--manager', manager, 'ripgrep']), \
             mock.patch('tools.shutil.which', side_effect=lambda name: '/bin/rg' if name == 'rg' else None), \
             mock.patch('tools.subprocess.run') as run, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(tools.main(), 0)
            run.assert_not_called()



class CompactHookTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='psyche compact ')
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.env = dict(os.environ, CLAUDE_CONFIG_DIR=str(self.dir / 'claude'))
        entries = [
            {'type': 'user', 'message': {'role': 'user', 'content': 'Fix the parser. Never touch vendor/.'}},
            {'type': 'user', 'isMeta': True, 'message': {'content': 'Caveat: harness text'}},
            {'type': 'assistant', 'message': {'content': [
                {'type': 'text', 'text': 'Loading the voice skill.'},
                {'type': 'tool_use', 'name': 'Skill', 'input': {'skill': 'psyche:verify'}},
                {'type': 'tool_use', 'name': 'Edit', 'input': {'file_path': '/repo/parse.py'}}]}},
            {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'content': 'tool-output-xyz'}]}},
            {'type': 'user', 'message': {'content': '<system-reminder>noise</system-reminder>'}},
            {'type': 'user', 'message': {'content': [{'type': 'text', 'text': 'Also keep the tests quiet.'}]}},
            {'type': 'assistant', 'isSidechain': True, 'message': {'content': [{'type': 'text', 'text': 'subagent'}]}},
            {'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': 'Parser fixed; running tests next.'}]}},
        ]
        self.transcript = self.dir / 'session.jsonl'
        self.transcript.write_text('\n'.join(map(json.dumps, entries)) + '\nnot json\n', encoding='utf-8')

    def hook(self, event):
        result = subprocess.run([sys.executable, str(ROOT / 'ai/hooks/compact.py')], input=json.dumps(event),
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_state_survives_compaction_once(self):
        instructions = self.hook({'hook_event_name': 'PreCompact', 'session_id': 's1', 'trigger': 'auto',
                                  'transcript_path': str(self.transcript), 'cwd': str(self.dir)})
        self.assertIn('user request, correction and stated preference', instructions)
        self.assertLess(len(instructions), 10000, 'Claude Code caps PreCompact instructions at 10,000 characters')
        start = {'hook_event_name': 'SessionStart', 'session_id': 's1', 'source': 'compact', 'cwd': str(self.dir)}
        context = json.loads(self.hook(start))['hookSpecificOutput']['additionalContext']
        for kept in ['Fix the parser. Never touch vendor/.', 'Also keep the tests quiet.',
                     'Parser fixed; running tests next.', '`psyche:verify`', '/repo/parse.py']:
            self.assertIn(kept, context)
        for dropped in ['Caveat', 'noise', 'subagent', 'tool-output-xyz']:
            self.assertNotIn(dropped, context)
        self.assertEqual(self.hook(start), '', 'a second registration of the hook must not inject twice')

    def test_injected_context_fits_hook_limit_and_keeps_rules(self):
        entries = [{'type': 'user', 'message': {'content': f'request {i} ' + 'x' * 3000}} for i in range(8)]
        entries.append({'type': 'assistant', 'message': {'content': [
            {'type': 'tool_use', 'name': 'Skill', 'input': {'skill': 'voice'}}] + [
            {'type': 'tool_use', 'name': 'Write', 'input': {'file_path': f'/repo/{i:02}/' + 'p' * 90}}
            for i in range(40)]}})
        self.transcript.write_text('\n'.join(map(json.dumps, entries)), encoding='utf-8')
        self.hook({'hook_event_name': 'PreCompact', 'session_id': 's3', 'transcript_path': str(self.transcript)})
        start = {'hook_event_name': 'SessionStart', 'session_id': 's3', 'source': 'compact', 'cwd': str(self.dir)}
        context = json.loads(self.hook(start))['hookSpecificOutput']['additionalContext']
        self.assertLessEqual(len(context), 10000, 'Claude Code swaps larger additionalContext for a file path')
        for kept in ['CLAUDE.md', '`voice`', 'request 0 ', 'request 7 ']:
            self.assertIn(kept, context)

    def test_git_state_comes_from_the_session_directory(self):
        if not shutil.which('git'):
            self.skipTest('git not installed')
        repo = self.dir / 'repo'
        subprocess.run(['git', 'init', '-q', '-b', 'session-branch', str(repo)], check=True)
        self.env.update(GIT_DIR=str(self.dir / 'elsewhere.git'), GIT_WORK_TREE=str(self.dir))
        self.hook({'hook_event_name': 'PreCompact', 'session_id': 's4', 'transcript_path': str(self.transcript)})
        start = {'hook_event_name': 'SessionStart', 'session_id': 's4', 'source': 'compact', 'cwd': str(repo)}
        self.assertIn('Branch `session-branch`', json.loads(self.hook(start))['hookSpecificOutput']['additionalContext'])

    def test_other_sources_and_missing_transcripts_are_silent(self):
        self.assertEqual(self.hook({'hook_event_name': 'SessionStart', 'session_id': 's2', 'source': 'startup'}), '')
        self.assertEqual(self.hook({'hook_event_name': 'PreCompact', 'session_id': 's2',
                                    'transcript_path': str(self.dir / 'missing.jsonl')}), '')
        self.assertEqual(self.hook({'hook_event_name': 'SessionStart', 'session_id': 's2', 'source': 'compact'}), '')

if __name__ == '__main__':
    unittest.main(verbosity=2)
