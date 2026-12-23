#!/usr/bin/env python3
"""Register the MCP servers in ai/mcp.json with Claude Code, Codex and Gemini CLI.

Idempotent: each server is removed and re-added at user scope. Tokens are never
written to config: a launcher reads them from a credential store at start (GitHub
via gh), servers read them from environment variables, or they use OAuth. Registration runs with every token
variable unset, so a CLI that expands variables when saving settings cannot
persist a token value.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def servers():
    """Yield (name, config) with config {'url', 'token_env'} or {'command', 'args'}."""
    for name, spec in json.loads((ROOT / 'ai/mcp.json').read_text(encoding='utf-8')).items():
        if 'command' in spec:
            # GUI agents don't inherit the shell PATH, so register an absolute path.
            command = shutil.which(os.path.expanduser(spec['command']))
            if not command:
                print(f'Skip {name}: {spec["note"]}')
                continue
            yield name, {'command': command, 'args': spec.get('args', [])}
            continue
        url = spec.get('url')
        if 'url_env' in spec:
            base = os.environ.get(spec['url_env'], '').rstrip('/')
            if not base:
                print(f'Skip {name}: {spec["note"]}')
                continue
            url = base + spec['path']
        yield name, {'url': url, 'token_env': spec.get('token_env')}


def commands(name, config):
    command, url, token_env = config.get('command'), config.get('url'), config.get('token_env')
    args = config.get('args', [])
    if shutil.which('claude'):
        if command:
            spec = {'type': 'stdio', 'command': command, 'args': args}
        else:
            spec = {'type': 'http', 'url': url}
            if token_env:
                spec['headers'] = {'Authorization': f'Bearer ${{{token_env}}}'}
        yield ['claude', 'mcp', 'remove', '-s', 'user', name], False
        yield ['claude', 'mcp', 'add-json', '-s', 'user', name, json.dumps(spec)], True
    if shutil.which('codex'):
        yield ['codex', 'mcp', 'remove', name], False
        if command:
            yield ['codex', 'mcp', 'add', name, '--', command, *args], True
        else:
            yield ['codex', 'mcp', 'add', name, '--url', url] + (['--bearer-token-env-var', token_env] if token_env else []), True
    if shutil.which('gemini'):
        yield ['gemini', 'mcp', 'remove', '--scope', 'user', name], False
        if command:
            yield ['gemini', 'mcp', 'add', '--scope', 'user', name, command, *args], True
        else:
            header = ['-H', f'Authorization: Bearer ${token_env}'] if token_env else []
            yield ['gemini', 'mcp', 'add', '--scope', 'user', '--transport', 'http', *header, name, url], True


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    failed = False
    specs = list(servers())
    env = {k: v for k, v in os.environ.items() if k not in {c['token_env'] for _, c in specs if c.get('token_env')}}
    for name, config in specs:
        for command, required in commands(name, config):
            if args.dry_run:
                print('Would run: ' + ' '.join(command))
                continue
            result = subprocess.run(command, capture_output=True, text=True, env=env)
            if required and result.returncode != 0:
                failed = True
                print(f'Failed: {" ".join(command[:4])} ...\n{result.stderr.strip()}', file=sys.stderr)
            elif required:
                print(f'Registered {name} with {command[0]}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
