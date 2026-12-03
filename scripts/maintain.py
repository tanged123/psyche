#!/usr/bin/env python3
"""Weekly machine maintenance: health report, Nix GC, stale Git worktree pruning.

Writes a Markdown report to the Obsidian vault (Areas/Machines/<host>/) and to
~/.local/state/psyche/reports. Standard library only; runs on macOS, Linux and
Windows. Optional tools (nix, git, smartctl, diskutil) are used when present.
"""
import argparse
import datetime
import glob
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
LOW_DISK_FRACTION = 0.15
LABEL = 'com.psyche.maintain'


def run(command, timeout=600):
    """Run a command; return (exit code, combined output). Missing tools give 127."""
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return 127, ''
    except subprocess.TimeoutExpired:
        return 124, f'timed out after {timeout}s'
    return result.returncode, (result.stdout + result.stderr).strip()


def gib(value):
    return f'{value / 2**30:.1f} GiB'


def find_vault(explicit):
    if explicit:
        return Path(explicit).expanduser()
    if os.environ.get('PSYCHE_BRAIN'):
        return Path(os.environ['PSYCHE_BRAIN']).expanduser()
    candidates = glob.glob(str(Path.home() / 'Library/CloudStorage/GoogleDrive-*/My Drive/obsidian'))
    if os.name == 'nt':
        candidates += [f'{d}:\\My Drive\\obsidian' for d in 'GHIJ']
    return next((Path(c) for c in candidates if Path(c).is_dir()), None)


def disks():
    """Free space per mount; one warning per mount below LOW_DISK_FRACTION."""
    mounts = [Path.home().anchor or '/', str(Path.home())]
    if platform.system() == 'Darwin':
        mounts.append('/System/Volumes/Data')
    if Path('/nix').is_dir():
        mounts.append('/nix')
    rows, warnings, seen = [], [], set()
    for mount in mounts:
        try:
            usage = shutil.disk_usage(mount)
        except OSError:
            continue
        key = (usage.total, usage.free)
        if key in seen:
            continue
        seen.add(key)
        fraction = usage.free / usage.total
        rows.append(f'| `{mount}` | {gib(usage.total)} | {gib(usage.free)} | {fraction:.0%} |')
        if fraction < LOW_DISK_FRACTION:
            warnings.append(f'Low disk: {mount} has {fraction:.0%} free.')
    table = ['| Mount | Size | Free | Free % |', '| --- | --- | --- | --- |'] + rows
    return table, warnings


def disk_health():
    """SMART or OS-reported health for physical disks."""
    system, lines, warnings = platform.system(), [], []
    if system == 'Darwin':
        code, out = run(['diskutil', 'info', '-all'])
        for name, status in re.findall(r'Device Node:\s+(\S+).*?SMART Status:\s+(.+?)\n', out + '\n', re.S):
            if not re.fullmatch(r'/dev/disk\d+', name) or status.strip() == 'Not Supported':
                continue  # Partitions repeat their disk; virtual disks have no SMART.
            lines.append(f'- `{name}`: SMART {status.strip()}')
            if status.strip() not in ('Verified', 'Not Supported'):
                warnings.append(f'Disk {name} SMART status: {status.strip()}.')
    elif system == 'Linux':
        code, out = run(['smartctl', '--scan'])
        devices = [line.split()[0] for line in out.splitlines() if line.startswith('/dev/')] if code == 0 else []
        for device in devices:
            code, out = run(['smartctl', '-H', device])
            match = re.search(r'(?:overall-health.*?|SMART Health Status):\s*(\S+)', out)
            status = match.group(1) if match else 'unknown (smartctl may need root)'
            lines.append(f'- `{device}`: {status}')
            if match and status not in ('PASSED', 'OK'):
                warnings.append(f'Disk {device} health: {status}.')
        if not devices:
            lines.append('- smartctl unavailable or no devices visible; install smartmontools for SMART data.')
    elif system == 'Windows':
        code, out = run(['powershell', '-NoProfile', '-Command',
                         'Get-PhysicalDisk | ForEach-Object { "$($_.FriendlyName)|$($_.HealthStatus)" }'])
        for line in out.splitlines():
            name, _, status = line.partition('|')
            lines.append(f'- {name.strip()}: {status.strip()}')
            if status.strip() and status.strip() != 'Healthy':
                warnings.append(f'Disk {name.strip()} health: {status.strip()}.')
    return lines or ['- No disk health source available.'], warnings


def battery():
    system = platform.system()
    if system == 'Darwin':
        _, out = run(['system_profiler', 'SPPowerDataType'])
        fields = {k: v.strip() for k, v in re.findall(r'(Cycle Count|Condition|Maximum Capacity):\s*(.+)', out)}
        if fields:
            warn = [f'Battery condition: {fields["Condition"]}.'] if fields.get('Condition', 'Normal') != 'Normal' else []
            return [f'- {k}: {v}' for k, v in fields.items()], warn
    elif system == 'Linux':
        for supply in glob.glob('/sys/class/power_supply/BAT*'):
            def read(name):
                path = Path(supply) / name
                return path.read_text().strip() if path.exists() else None
            full, design = read('energy_full') or read('charge_full'), read('energy_full_design') or read('charge_full_design')
            lines = [f'- Cycle count: {read("cycle_count")}'] if read('cycle_count') else []
            if full and design:
                lines.append(f'- Capacity vs design: {int(full) / int(design):.0%}')
            return lines, []
    return [], []


def nix_gc(older_than, dry_run):
    if not shutil.which('nix-collect-garbage'):
        return ['- Nix not installed; skipped.'], []
    if dry_run:
        return [f'- Would run `nix-collect-garbage --delete-older-than {older_than}`.'], []
    code, out = run(['nix-collect-garbage', '--delete-older-than', older_than], timeout=3600)
    summary = re.findall(r'\d+ store paths deleted, .+ freed', out)
    if code != 0:
        return [f'- GC failed (exit {code}): `{out.splitlines()[-1] if out else ""}`'], ['Nix GC failed.']
    return [f'- {summary[-1] if summary else "Completed; nothing reported freed."} (generations older than {older_than})'], []


def git_worktrees(roots, dry_run):
    """Prune worktree metadata whose directories are gone. Never deletes a worktree directory."""
    if not shutil.which('git'):
        return ['- Git not installed; skipped.'], []
    repos = []
    for root in roots:
        root = Path(root).expanduser()
        if root.is_dir():
            repos += sorted({p.parent for p in root.glob('*/.git')} | {p.parent for p in root.glob('*/*/.git')})
    lines = []
    for repo in repos:
        command = ['git', '-C', str(repo), 'worktree', 'prune', '--verbose'] + (['--dry-run'] if dry_run else [])
        code, out = run(command)
        pruned = [line for line in out.splitlines() if line.strip()]
        _, listing = run(['git', '-C', str(repo), 'worktree', 'list', '--porcelain'])
        extra = max(listing.count('worktree ') - 1, 0)
        if pruned or extra:
            verb = 'would prune' if dry_run else 'pruned'
            lines.append(f'- `{repo.name}`: {verb} {len(pruned)}, {extra} linked worktree(s) remain')
    return [f'- Scanned {len(repos)} repo(s) under {", ".join(map(str, roots))}.'] + lines, []


def report(args):
    now = datetime.datetime.now().astimezone()
    host = socket.gethostname().split('.')[0]
    sections, warnings = [], []
    # Clean up first so storage reflects the state after maintenance.
    gc = nix_gc(args.nix_older_than, args.dry_run)
    worktrees = git_worktrees(args.repos, args.dry_run)
    for title, (lines, warn) in [
        ('Storage', disks()),
        ('Disk health', disk_health()),
        ('Battery', battery()),
        ('Nix garbage collection', gc),
        ('Git worktrees', worktrees),
    ]:
        if lines:
            sections.append(f'## {title}\n\n' + '\n'.join(lines))
        warnings += warn
    status = 'warn' if warnings else 'ok'
    body = '\n'.join([
        '---', 'type: machine-report', f'host: {host}', f'date: {now:%Y-%m-%d}', f'status: {status}',
        f'os: {platform.system()} {platform.release()}', 'tags: [machine, maintenance]', '---', '',
        f'# {host} maintenance {now:%Y-%m-%d}', '',
        ('**Attention:** ' + ' '.join(warnings)) if warnings else 'No problems found.', '',
        '\n\n'.join(sections), '',
        f'Generated by `psyche/scripts/maintain.py` at {now:%Y-%m-%d %H:%M %Z}' + (' (dry run).' if args.dry_run else '.'), ''])
    return host, now, body, warnings


def write_reports(host, now, body, vault):
    paths = [Path.home() / '.local/state/psyche/reports' / f'{now:%Y-%m-%d}-{host}.md']
    if vault and vault.is_dir():
        paths.append(vault / 'Areas/Machines' / host / f'{now:%Y-%m-%d}.md')
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding='utf-8')
        print(f'Report: {path}')
    if len(paths) == 1:
        print('Vault not found; set PSYCHE_BRAIN or pass --vault to also write there.', file=sys.stderr)


def schedule(args):
    """Register a weekly run with the OS scheduler (Sunday 10:00 local; catches up after sleep)."""
    python, script = sys.executable, str(Path(__file__).resolve())
    extra = ['--repos', *map(str, args.repos)] + (['--vault', str(args.vault)] if args.vault else [])
    system = platform.system()
    if system == 'Darwin':
        path_env = ':'.join([str(Path.home() / '.nix-profile/bin'), '/nix/var/nix/profiles/default/bin',
                             '/opt/homebrew/bin', '/usr/local/bin', '/usr/bin', '/bin', '/usr/sbin', '/sbin'])
        argv = ''.join(f'<string>{a}</string>' for a in [python, script, *extra])
        plist = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>{LABEL}</string>
<key>ProgramArguments</key><array>{argv}</array>
<key>EnvironmentVariables</key><dict><key>PATH</key><string>{path_env}</string></dict>
<key>StartCalendarInterval</key><dict><key>Weekday</key><integer>0</integer><key>Hour</key><integer>10</integer><key>Minute</key><integer>0</integer></dict>
<key>StandardOutPath</key><string>{Path.home()}/.local/state/psyche/maintain.log</string>
<key>StandardErrorPath</key><string>{Path.home()}/.local/state/psyche/maintain.log</string>
</dict></plist>
'''
        target = Path.home() / f'Library/LaunchAgents/{LABEL}.plist'
        commands = [['launchctl', 'bootout', f'gui/{os.getuid()}', str(target)],
                    ['launchctl', 'bootstrap', f'gui/{os.getuid()}', str(target)]]
        files = {target: plist}
    elif system == 'Linux':
        unit = Path.home() / '.config/systemd/user'
        exec_line = ' '.join(f'"{a}"' for a in [python, script, *extra])
        files = {
            unit / 'psyche-maintain.service': f'[Unit]\nDescription=Psyche weekly maintenance\n\n[Service]\nType=oneshot\nExecStart={exec_line}\n',
            unit / 'psyche-maintain.timer': '[Unit]\nDescription=Weekly Psyche maintenance\n\n[Timer]\nOnCalendar=Sun 10:00\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n',
        }
        commands = [['systemctl', '--user', 'daemon-reload'],
                    ['systemctl', '--user', 'enable', '--now', 'psyche-maintain.timer']]
    elif system == 'Windows':
        task = subprocess.list2cmdline([python, script, *extra])
        files = {}
        commands = [['schtasks', '/Create', '/F', '/SC', 'WEEKLY', '/D', 'SUN', '/ST', '10:00',
                     '/TN', 'PsycheMaintain', '/TR', task]]
    else:
        raise SystemExit(f'Unsupported OS: {system}')
    for path, text in files.items():
        print(f'{"Would write" if args.dry_run else "Write"} {path}')
        if not args.dry_run:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
    (Path.home() / '.local/state/psyche').mkdir(parents=True, exist_ok=True)
    for command in commands:
        print(('Would run: ' if args.dry_run else 'Run: ') + ' '.join(command))
        if not args.dry_run:
            code, out = run(command)
            if code != 0 and 'bootout' not in command:
                raise SystemExit(f'{command[0]} failed: {out}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--dry-run', action='store_true', help='report only; no GC or pruning, or preview --schedule')
    parser.add_argument('--vault', type=Path, help='Obsidian vault (default: $PSYCHE_BRAIN or Google Drive)')
    parser.add_argument('--repos', nargs='+', type=Path, default=[Path.home() / 'sources'],
                        help='directories whose child repos get worktree pruning (default ~/sources)')
    parser.add_argument('--nix-older-than', default='30d', help='delete Nix profile generations older than this')
    parser.add_argument('--schedule', action='store_true', help='register the weekly run with this OS scheduler')
    args = parser.parse_args()
    if args.schedule:
        schedule(args)
        return 0
    host, now, body, warnings = report(args)
    write_reports(host, now, body, find_vault(args.vault))
    return 1 if warnings else 0


if __name__ == '__main__':
    sys.exit(main())
