#!/usr/bin/env python3
"""Prepare a pull request for review, and post the findings of the review.

fetch reads GitHub as the logged-in gh user. post writes as the GitHub App in
~/.config/psyche-review (app.json with app_id, and key.pem).
"""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

OWNERS = ('tanged123', 'pantheon-rs')
MAX_FINDINGS = 5
MAX_DIFF_CHARS = 60_000
MAX_LESSONS = 10
MAX_STEPS = 12
MAX_FILES_SHOWN = 6
SEVERITIES = ('bug', 'security', 'antipattern', 'missing-test')
VERDICTS = ('confirmed', 'unproven')
GENERATED = re.compile(r'(^|/)(vendor|third_party|node_modules|dist)/|\.lock$|(^|/)(package-lock\.json|pnpm-lock\.yaml)$'
                       r'|\.min\.(js|css)$|\.(svg|snap|csv)$')
TEST = re.compile(r'(^|/)(tests?|benches)/|[._]test\.|(^|/)test_|Tests?\.\w+$')
DOC = re.compile(r'\.(md|txt|rst)$')
HUNK = re.compile(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@')
LESSON = re.compile(r'^- \[([^\]]+)\] (.+)$')


class ReviewError(Exception):
    pass


def gh(*args):
    result = subprocess.run(['gh', *args], capture_output=True, text=True, encoding='utf-8')
    if result.returncode:
        raise ReviewError(f'gh {" ".join(args)} failed: {result.stderr.strip()}')
    return result.stdout


def gh_pages(path):
    return [item for page in json.loads(gh('api', '--paginate', '--slurp', path)) for item in page]


def check_reviewable(repo, pull):
    if repo.split('/')[0] not in OWNERS:
        raise ReviewError(f'{repo} is not owned by {" or ".join(OWNERS)}; the bot only reviews those accounts')
    head = (pull['head']['repo'] or {}).get('full_name')
    if head != repo:
        raise ReviewError(f'the branch comes from {head or "a deleted fork"}; fork code never reaches this machine')
    if pull['state'] != 'open':
        raise ReviewError('the pull request is not open')
    if pull['draft']:
        raise ReviewError('the pull request is a draft')


def select_files(files, budget=MAX_DIFF_CHARS):
    """Return (included files, {skipped path: reason}): source first, then tests, then docs."""
    def rank(file):
        name = file['filename']
        return (bool(DOC.search(name)), bool(TEST.search(name)), -file['changes'], name)

    included, skipped = [], {}
    for file in sorted(files, key=rank):
        name, patch = file['filename'], file.get('patch')
        if GENERATED.search(name):
            skipped[name] = 'generated'
        elif file['status'] == 'removed':
            skipped[name] = 'deleted'
        elif not patch:
            skipped[name] = 'no text diff'
        elif len(patch) > budget:
            skipped[name] = 'over the size limit'
        else:
            budget -= len(patch)
            included.append(file)
    return included, skipped


def commentable_lines(patch):
    """Line numbers in the new file that GitHub accepts an inline comment on."""
    lines, current = set(), 0
    for text in patch.split('\n'):
        hunk = HUNK.match(text)
        if hunk:
            current = int(hunk.group(1))
        elif text[:1] in ('+', ' '):
            lines.add(current)
            current += 1
    return lines


def lessons(text, repo):
    """Lessons for this repo. The cap keeps old noise from steering every review."""
    entries = [match.groups() for match in map(LESSON.match, text.splitlines()) if match]
    if len(entries) > MAX_LESSONS:
        raise ReviewError(f'pr-review-lessons.md has {len(entries)} lessons and the limit is {MAX_LESSONS}: '
                          'turn one into a lint or test, or delete one')
    return [lesson for scope, lesson in entries if scope in ('all', repo)]


def check_findings(findings, files):
    if not isinstance(findings, list) or len(findings) > MAX_FINDINGS:
        raise ReviewError(f'findings.json must be a list of at most {MAX_FINDINGS} findings')
    for index, finding in enumerate(findings):
        where = f'finding {index + 1}'
        if not isinstance(finding, dict):
            raise ReviewError(f'{where}: must be an object')
        for field in ('path', 'title', 'failure', 'fix'):
            if not isinstance(finding.get(field), str) or not finding[field].strip():
                raise ReviewError(f'{where}: "{field}" must be non-empty text')
        if finding.get('severity') not in SEVERITIES:
            raise ReviewError(f'{where}: severity must be one of {", ".join(SEVERITIES)}')
        if finding.get('verdict') not in VERDICTS:
            raise ReviewError(f'{where}: verdict must be one of {", ".join(VERDICTS)}')
        if finding.get('line') not in files.get(finding['path'], ()):
            raise ReviewError(f'{where}: {finding["path"]}:{finding.get("line")} is not a line in the reviewed diff')


def check_text(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ReviewError(f'walkthrough.json: {where} must be non-empty text')


def check_walkthrough(walkthrough, packet):
    if not isinstance(walkthrough, dict):
        raise ReviewError('walkthrough.json must be an object with summary, changes and diagram')
    check_text(walkthrough.get('summary'), 'summary')
    changes = walkthrough.get('changes')
    if not isinstance(changes, list) or not all(isinstance(change, dict) for change in changes):
        raise ReviewError('walkthrough.json: changes must be a list of objects')
    named = set()
    for index, change in enumerate(changes):
        for field in ('title', 'summary'):
            check_text(change.get(field), f'changes[{index}].{field}')
        files = change.get('files')
        if not isinstance(files, list) or not files or not all(isinstance(name, str) for name in files):
            raise ReviewError(f'walkthrough.json: changes[{index}].files must list at least one path')
        named.update(files)
    unknown = named - set(packet['lines']) - set(packet['skipped'])
    missing = set(packet['lines']) - named
    if unknown or missing:
        raise ReviewError('walkthrough.json: changes must cover the reviewed files; '
                          f'missing {sorted(missing)}, not in this pull request {sorted(unknown)}')
    if 'diagram' not in walkthrough:
        raise ReviewError('walkthrough.json: diagram must be an object, or null when no flow changes')
    diagram = walkthrough['diagram']
    if diagram is None:
        return
    if not isinstance(diagram, dict) or diagram.get('kind') not in ('sequence', 'flow'):
        raise ReviewError('walkthrough.json: diagram.kind must be sequence or flow')
    steps = diagram.get('steps')
    if not isinstance(steps, list) or not 2 <= len(steps) <= MAX_STEPS:
        raise ReviewError(f'walkthrough.json: diagram.steps must have 2 to {MAX_STEPS} steps')
    for index, step in enumerate(steps):
        for field in ('from', 'to', 'label'):
            check_text(step.get(field) if isinstance(step, dict) else None, f'diagram.steps[{index}].{field}')
        if not isinstance(step.get('reply', False), bool):
            raise ReviewError(f'walkthrough.json: diagram.steps[{index}].reply must be true or false')


def code(name):
    """A code span that a file name can't close."""
    fence = '`' * (max(map(len, re.findall('`+', name)), default=0) + 1)
    return f'{fence} {name} {fence}' if '`' in name else f'`{name}`'


def mermaid(diagram):
    """Write the Mermaid source from plain steps, so a label can't break the syntax."""
    def escape(text):
        codes = {'#': '#35;', ';': '#59;', '"': '#34;', '<': '#lt;', '>': '#gt;', '`': '#96;'}
        return ''.join(codes.get(char, char) for char in ' '.join(text.split()))

    names = list(dict.fromkeys(name for step in diagram['steps'] for name in (step['from'], step['to'])))
    ids = {name: f'n{index}' for index, name in enumerate(names)}
    if diagram['kind'] == 'sequence':
        lines = ['sequenceDiagram', *(f'  participant {ids[name]} as {escape(name)}' for name in names)]
        lines += [f'  {ids[step["from"]]}{"-->>" if step.get("reply") else "->>"}{ids[step["to"]]}: {escape(step["label"])}'
                  for step in diagram['steps']]
    else:
        lines = ['flowchart TD', *(f'  {ids[name]}["{escape(name)}"]' for name in names)]
        lines += [f'  {ids[step["from"]]} -->|"{escape(step["label"])}"| {ids[step["to"]]}' for step in diagram['steps']]
    return ['```mermaid', *lines, '```']


def render_walkthrough(walkthrough):
    def cell(text):
        return ' '.join(text.split()).replace('|', '\\|')

    rows = []
    for change in walkthrough['changes']:
        files = [code(cell(name)) for name in change['files'][:MAX_FILES_SHOWN]]
        hidden = len(change['files']) - len(files)
        if hidden:
            files.append(f'{hidden} more')
        rows.append(f'| **{cell(change["title"])}**<br>{", ".join(files)} | {cell(change["summary"])} |')
    body = ['### Walkthrough', '', walkthrough['summary'], '', '| Change | What and why |', '| :--- | :--- |', *rows]
    if walkthrough['diagram']:
        body += ['', *mermaid(walkthrough['diagram'])]
    return body


def marker(sha):
    return f'<!-- psyche-review:{sha} -->'


def build_review(packet, findings, walkthrough):
    kept = [finding for finding in findings if finding['verdict'] == 'confirmed']
    body = [f'{len(kept)} confirmed finding{"s" if len(kept) != 1 else ""} from a quick first pass.' if kept
            else 'Quick first pass: no confirmed problems.', '', *render_walkthrough(walkthrough)]
    unproven = [f'- {code(f["path"])} line {f["line"]}: {f["title"]}. {f["failure"]}' for f in findings if f['verdict'] == 'unproven']
    if unproven:
        body += ['', f'<details><summary>{len(unproven)} unproven, worth a look</summary>', '', *unproven, '', '</details>']
    if packet['skipped']:
        names = [f'- {code(name)}: {reason}' for name, reason in sorted(packet['skipped'].items())]
        body += ['', f'<details><summary>{len(names)} files not reviewed</summary>', '', *names, '', '</details>']
    body += ['', marker(packet['sha'])]
    return {
        'commit_id': packet['sha'],
        'event': 'COMMENT',
        'body': '\n'.join(body),
        'comments': [{'path': f['path'], 'line': f['line'], 'side': 'RIGHT',
                      'body': f'**{f["severity"]}: {f["title"]}**\n\n{f["failure"]}\n\n**Fix:** {f["fix"]}'}
                     for f in kept],
    }


def app_jwt(app_id, key, now):
    def encode(raw):
        return base64.urlsafe_b64encode(raw).rstrip(b'=')

    claims = {'iat': now - 60, 'exp': now + 540, 'iss': str(app_id)}
    unsigned = b'.'.join(encode(json.dumps(part).encode()) for part in ({'alg': 'RS256', 'typ': 'JWT'}, claims))
    signed = subprocess.run(['openssl', 'dgst', '-sha256', '-sign', str(key)], input=unsigned, capture_output=True)
    if signed.returncode:
        raise ReviewError(f'openssl could not sign with {key}: {signed.stderr.decode().strip()}')
    return (unsigned + b'.' + encode(signed.stdout)).decode()


def github(method, path, token, payload=None):
    request = urllib.request.Request(
        f'https://api.github.com/{path}', method=method,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json',
                 'User-Agent': 'psyche-review'})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise ReviewError(f'{method} {path} returned {error.code}: {error.read().decode(errors="replace")}') from error


def installation_token(repo, config):
    app_id = json.loads((config / 'app.json').read_text(encoding='utf-8'))['app_id']
    jwt = app_jwt(app_id, config / 'key.pem', int(time.time()))
    installation = github('GET', f'repos/{repo}/installation', jwt)['id']
    return github('POST', f'app/installations/{installation}/access_tokens', jwt,
                  {'repositories': [repo.split('/')[1]], 'permissions': {'pull_requests': 'write'}})['token']


def already_reviewed(repo, number, sha, token):
    page = 1
    while True:
        reviews = github('GET', f'repos/{repo}/pulls/{number}/reviews?per_page=100&page={page}', token)
        if any(marker(sha) in (review['body'] or '') for review in reviews):
            return True
        if len(reviews) < 100:
            return False
        page += 1


def fetch(repo, number, state, vault):
    pull = json.loads(gh('api', f'repos/{repo}/pulls/{number}'))
    check_reviewable(repo, pull)
    sha = pull['head']['sha']
    files, skipped = select_files(gh_pages(f'repos/{repo}/pulls/{number}/files?per_page=100'))
    note = vault / 'Agents/Memory/pr-review-lessons.md'
    learned = lessons(note.read_text(encoding='utf-8'), repo) if note.exists() else []

    packet = state / f'{repo.replace("/", "-")}-{number}-{sha[:8]}'
    if packet.exists():
        shutil.rmtree(packet)
    packet.mkdir(parents=True)
    source = packet / 'src'
    gh('repo', 'clone', repo, str(source), '--', '--quiet', '--depth=1', '--no-checkout')
    for command in (['fetch', '--quiet', '--depth=1', 'origin', sha], ['checkout', '--quiet', '--detach', sha]):
        subprocess.run(['git', '-C', str(source), *command], check=True)

    (packet / 'packet.json').write_text(json.dumps({
        'repo': repo, 'number': number, 'sha': sha, 'skipped': skipped,
        'lines': {file['filename']: sorted(commentable_lines(file['patch'])) for file in files},
    }, indent=1), encoding='utf-8')
    (packet / 'diff.patch').write_text(
        ''.join(f'+++ {file["filename"]}\n{file["patch"]}\n' for file in files), encoding='utf-8')
    (packet / 'context.md').write_text('\n'.join([
        f'# {pull["title"]}', '', pull['body'] or 'No description.', '', '# Lessons from past reviews', '',
        *([f'- {lesson}' for lesson in learned] or ['None.']), '']), encoding='utf-8')
    print(json.dumps({'packet': str(packet), 'files': len(files), 'skipped': len(skipped)}))


def post(packet_dir, config, dry_run):
    packet = json.loads((packet_dir / 'packet.json').read_text(encoding='utf-8'))
    findings = json.loads((packet_dir / 'findings.json').read_text(encoding='utf-8'))
    walkthrough = json.loads((packet_dir / 'walkthrough.json').read_text(encoding='utf-8'))
    check_findings(findings, packet['lines'])
    check_walkthrough(walkthrough, packet)
    review = build_review(packet, findings, walkthrough)
    if dry_run:
        print(json.dumps(review, indent=1))
        return
    repo, number = packet['repo'], packet['number']
    token = installation_token(repo, config)
    if already_reviewed(repo, number, packet['sha'], token):
        raise ReviewError(f'{repo}#{number} already has a review of {packet["sha"][:8]}')
    print(github('POST', f'repos/{repo}/pulls/{number}/reviews', token, review)['html_url'])
    shutil.rmtree(packet_dir / 'src')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    fetching = commands.add_parser('fetch', help='write a review packet and print its path')
    fetching.add_argument('repo', help='owner/name')
    fetching.add_argument('number', type=int)
    posting = commands.add_parser('post', help='post findings.json and walkthrough.json from the packet as one review')
    posting.add_argument('packet', type=Path)
    posting.add_argument('--dry-run', action='store_true', help='print the review instead of posting it')
    args = parser.parse_args()
    try:
        if args.command == 'fetch':
            fetch(args.repo, args.number, Path.home() / '.local/state/psyche/reviews',
                  Path(os.environ.get('PSYCHE_BRAIN', Path.home() / 'Documents/obsidian')))
        else:
            post(args.packet, Path.home() / '.config/psyche-review', args.dry_run)
    except ReviewError as error:
        sys.exit(f'review: {error}')


if __name__ == '__main__':
    main()
