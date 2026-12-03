#!/usr/bin/env python3
"""Register the MCP servers in ai/mcp.json with Claude Code, Codex and Gemini CLI.

Idempotent: each server is removed and re-added at user scope. Tokens are never
written to config: servers read them from environment variables at launch, or
authenticate with OAuth in the browser. Registration runs with every token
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
    for name, spec in json.loads((ROOT / 'ai/mcp.json').read_text(encoding='utf-8')).items():
        url = spec.get('url')
        if 'url_env' in spec:
            base = os.environ.get(spec['url_env'], '').rstrip('/')
            if not base:
                print(f'Skip {name}: {spec["note"]}')
                continue
            url = base + spec['path']
        yield name, url, spec.get('token_env')


def commands(name, url, token_env):
    if shutil.which('claude'):
        config = {'type': 'http', 'url': url}
        if token_env:
            config['headers'] = {'Authorization': f'Bearer ${{{token_env}}}'}
        yield ['claude', 'mcp', 'remove', '-s', 'user', name], False
        yield ['claude', 'mcp', 'add-json', '-s', 'user', name, json.dumps(config)], True
    if shutil.which('codex'):
        yield ['codex', 'mcp', 'remove', name], False
        yield ['codex', 'mcp', 'add', name, '--url', url] + (['--bearer-token-env-var', token_env] if token_env else []), True
    if shutil.which('gemini'):
        yield ['gemini', 'mcp', 'remove', '--scope', 'user', name], False
        header = ['-H', f'Authorization: Bearer ${token_env}'] if token_env else []
        yield ['gemini', 'mcp', 'add', '--scope', 'user', '--transport', 'http', *header, name, url], True


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    failed = False
    specs = list(servers())
    env = {k: v for k, v in os.environ.items() if k not in {token for _, _, token in specs if token}}
    for name, url, token_env in specs:
        for command, required in commands(name, url, token_env):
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
