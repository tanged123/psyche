#!/usr/bin/env python3
"""Weekly machine maintenance: health report, Nix GC, stale Git worktree pruning.

Writes a Markdown report to the Obsidian vault (Areas/Machines/<host>/) and to
~/.local/state/psyche/reports. Standard library only; runs on macOS, Linux and
Windows. Optional tools (nix, git, smartctl, diskutil) are used when present.
"""
import argparse
import datetime
import glob
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
LOW_DISK_FRACTION = 0.15
LABEL = 'com.psyche.maintain'
# Scheduled jobs don't inherit the login shell's PATH; Nix profiles first.
NIX_PATH = ['~/.nix-profile/bin', '~/.local/state/nix/profiles/profile/bin',
            '/nix/var/nix/profiles/default/bin', '/run/current-system/sw/bin']
SYSTEM_PATH = ['/usr/local/bin', '/usr/bin', '/bin', '/usr/sbin', '/sbin']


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
    if platform.system() == 'Linux':
        candidates.append(str(Path.home() / 'Documents/obsidian'))  # scripts/brain-sync.sh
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


def udisks_health():
    """(drive, problem or None) for each drive UDisks2 monitors. Unlike smartctl, needs no root."""
    def busctl(*command):
        code, out = run(['busctl', '--json=short', *command])
        return json.loads(out) if code == 0 else None

    service, results = 'org.freedesktop.UDisks2', []
    _, tree = run(['busctl', 'tree', '--list', service])
    for path in re.findall(r'^/org/freedesktop/UDisks2/drives/\S+$', tree, re.M):
        nvme = busctl('get-property', service, path, f'{service}.NVMe.Controller', 'SmartCriticalWarning')
        ata = busctl('get-property', service, path, f'{service}.Drive.Ata', 'SmartFailing')
        if nvme:
            results.append((Path(path).name, ', '.join(nvme['data']) or None))
        elif ata:
            results.append((Path(path).name, 'SMART failing' if ata['data'] else None))
    return results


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
    elif system == 'Linux' and (drives := udisks_health()):
        for name, problem in drives:
            lines.append(f'- `{name}`: {problem or "OK"}')
            if problem:
                warnings.append(f'Disk {name} health: {problem}.')
    elif system == 'Linux':
        code, out = run(['smartctl', '--scan'])
        # Records look like `/dev/sda -d scsi # comment`; keep the device type.
        devices = [line.split('#')[0].split() for line in out.splitlines() if line.startswith('/dev/')] if code == 0 else []
        for device, *selector in devices:
            code, out = run(['smartctl', '-H', *selector, device])
            match = re.search(r'(?:overall-health.*?|SMART Health Status):\s*(\S+)', out)
            if not match:
                reason = out.splitlines()[-1] if out else f'exit {code}'
                lines.append(f'- `{device}`: probe failed ({reason}; smartctl may need root)')
                warnings.append(f'Disk {device} health could not be read.')
                continue
            lines.append(f'- `{device}`: {match.group(1)}')
            if match.group(1) not in ('PASSED', 'OK'):
                warnings.append(f'Disk {device} health: {match.group(1)}.')
        if not devices:
            lines.append('- smartctl unavailable or no devices visible; install smartmontools for SMART data.')
    elif system == 'Windows':
        code, out = run(['powershell', '-NoProfile', '-Command',
                         'Get-PhysicalDisk | ForEach-Object { "$($_.FriendlyName)|$($_.HealthStatus)" }'])
        if code != 0:
            lines.append(f'- Get-PhysicalDisk failed (exit {code}).')
            warnings.append('Disk health could not be read.')
        for name, _, status in (line.partition('|') for line in out.splitlines() if code == 0):
            name, status = name.strip(), status.strip()
            if not (name and status):
                continue
            lines.append(f'- {name}: {status}')
            if status != 'Healthy':
                warnings.append(f'Disk {name} health: {status}.')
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
                try:
                    return (Path(supply) / name).read_text().strip()
                except OSError:
                    return None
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
    # Linked worktrees sit beside their main checkout; key each repo by its common Git dir.
    repos = {}
    for root in roots:
        root = Path(root).expanduser()
        if root.is_dir():
            for checkout in sorted({p.parent for p in root.glob('*/.git')} | {p.parent for p in root.glob('*/*/.git')}):
                code, common = run(['git', '-C', str(checkout), 'rev-parse', '--path-format=absolute', '--git-common-dir'])
                if code == 0:
                    repos.setdefault(common, checkout)
    lines, warnings = [], []
    for common, checkout in sorted(repos.items()):
        name = Path(common).parent.name if Path(common).name == '.git' else checkout.name
        code, out = run(['git', '-C', str(checkout), 'worktree', 'prune', '--verbose'] + (['--dry-run'] if dry_run else []))
        if code != 0:
            lines.append(f'- `{name}`: prune failed (exit {code}): {out.splitlines()[-1] if out else ""}')
            warnings.append(f'Worktree prune failed in {name}.')
            continue
        pruned = [line for line in out.splitlines() if line.strip()]
        code, listing = run(['git', '-C', str(checkout), 'worktree', 'list', '--porcelain'])
        linked = max(sum(line.startswith('worktree ') for line in listing.splitlines()) - 1, 0) if code == 0 else None
        if pruned or linked != 0:
            verb = 'would prune' if dry_run else 'pruned'
            remain = 'unknown (list failed)' if linked is None else linked
            lines.append(f'- `{name}`: {verb} {len(pruned)}, {remain} linked worktree(s) remain')
    return [f'- Scanned {len(repos)} repo(s) under {", ".join(map(str, roots))}.'] + lines, warnings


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


def write_reports(host, now, body, vault, dry_run):
    """Write the report locally and to the vault; False if a requested vault is missing."""
    # Previews get their own name so they never replace a real run's record.
    suffix = '-dry-run' if dry_run else ''
    paths = [Path.home() / '.local/state/psyche/reports' / f'{now:%Y-%m-%d}-{host}{suffix}.md']
    if vault and vault.is_dir():
        paths.append(vault / 'Areas/Machines' / host / f'{now:%Y-%m-%d}{suffix}.md')
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding='utf-8')
        print(f'Report: {path}')
    if vault and not vault.is_dir():
        print(f'Vault {vault} is not a directory; report written locally only.', file=sys.stderr)
        return False
    if not vault:
        print('Vault not found; set PSYCHE_BRAIN or pass --vault to also write there.', file=sys.stderr)
    return True


def systemd_quote(value):
    """One ExecStart/Environment word, passed through systemd's quoting and % and $ expansion unchanged."""
    escaped = value.replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%').replace('$', '$$')
    return f'"{escaped}"'


def schedule(args):
    """Register a weekly run with the OS scheduler, Sunday 10:00 local.

    launchd and systemd catch up after sleep; schtasks /Create cannot enable
    StartWhenAvailable, so a missed Windows run waits for the next week.
    """
    python, script = sys.executable, str(Path(__file__).resolve())
    extra = ['--repos', *(str(r.expanduser().resolve()) for r in args.repos), '--nix-older-than', args.nix_older_than]
    if args.vault:
        extra += ['--vault', str(args.vault.expanduser().resolve())]
    system = platform.system()
    homebrew = ['/opt/homebrew/bin'] if system == 'Darwin' else []
    path_env = ':'.join([str(Path(p).expanduser()) for p in NIX_PATH] + homebrew + SYSTEM_PATH)
    log = str(Path.home() / '.local/state/psyche/maintain.log')
    if system == 'Darwin':
        plist = plistlib.dumps({
            'Label': LABEL,
            'ProgramArguments': [python, script, *extra],
            'EnvironmentVariables': {'PATH': path_env},
            'StartCalendarInterval': {'Weekday': 0, 'Hour': 10, 'Minute': 0},
            'StandardOutPath': log,
            'StandardErrorPath': log,
        }).decode('utf-8')
        target = Path.home() / f'Library/LaunchAgents/{LABEL}.plist'
        commands = [['launchctl', 'bootout', f'gui/{os.getuid()}', str(target)],
                    ['launchctl', 'bootstrap', f'gui/{os.getuid()}', str(target)]]
        files = {target: plist}
    elif system == 'Linux':
        unit = Path.home() / '.config/systemd/user'
        exec_line = ' '.join(systemd_quote(a) for a in [python, script, *extra])
        files = {
            unit / 'psyche-maintain.service': ('[Unit]\nDescription=Psyche weekly maintenance\n\n[Service]\nType=oneshot\n'
                                               f'Environment={systemd_quote("PATH=" + path_env)}\nExecStart={exec_line}\n'),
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
    written = write_reports(host, now, body, find_vault(args.vault), args.dry_run)
    return 1 if warnings or not written else 0


if __name__ == '__main__':
    sys.exit(main())
