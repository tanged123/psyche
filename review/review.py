#!/usr/bin/env python3
"""Prepare a pull request for review, and post the findings of the review.

fetch prepares the code review, coverage the check of untested lines. Both read GitHub
as the logged-in gh user. post writes as the GitHub App in ~/.config/psyche-review
(app.json with app_id, and key.pem).
"""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import codecov
import github
from github import ReviewError, gh, gh_pages
import render

OWNERS = ('tanged123', 'pantheon-rs')
MAX_FINDINGS = 5
MAX_DIFF_CHARS = 60_000
MAX_LESSONS = 10
MAX_STEPS = 12
SEVERITIES = ('bug', 'security', 'antipattern', 'missing-test')
VERDICTS = ('confirmed', 'unproven')
STATUSES = ('open', 'fixed', 'accepted')
ACTIONS = ('opened', 'reopened', 'ready_for_review', 'synchronize')
TRUSTED = ('OWNER', 'MEMBER', 'COLLABORATOR')
GENERATED = re.compile(r'(^|/)(vendor|third_party|node_modules|dist)/|\.lock$|(^|/)(package-lock\.json|pnpm-lock\.yaml)$'
                       r'|\.min\.(js|css)$|\.(svg|snap|csv)$')
TEST = re.compile(r'(^|/)(tests?|benches)/|[._]test\.|(^|/)test_|Tests?\.\w+$')
DOC = re.compile(r'\.(md|txt|rst)$')
HUNK = re.compile(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@')
LESSON = re.compile(r'^- \[([^\]]+)\] (.+)$')


class Skip(Exception):
    """The pull request needs no review now."""


def check_reviewable(repo, pull):
    if repo.split('/')[0] not in OWNERS:
        raise ReviewError(f'{repo} is not owned by {" or ".join(OWNERS)}; the bot only reviews those accounts')
    head = (pull['head']['repo'] or {}).get('full_name')
    if head != repo:
        raise ReviewError(f'the branch comes from {head or "a deleted fork"}; fork code never reaches this machine')
    if pull['state'] != 'open':
        raise Skip('the pull request is not open')
    if pull['draft']:
        raise Skip('the pull request is a draft')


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
    unknown = named - set(packet['files']) - set(packet['skipped'])
    missing = set(packet['files']) - named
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


def previous_review(reviews):
    """The bot's overview review as {id, body, sha, follow_ups}, or None before the first one."""
    for review in reversed(reviews):
        found = render.STATE.search(review['body'] or '')
        if found and review['user'] and review['user']['login'] == f'{github.BOT}[bot]':
            return {'id': review['id'], 'body': review['body'], 'sha': found.group(1), 'follow_ups': int(found.group(2))}
    return None


def changed_since(before, now):
    """Files whose part of the pull request differs, so merging or rebasing onto the base counts for nothing."""
    def content(files):
        return {file['filename']: (file['status'], re.sub(r'^@@ .*$', '@@', file.get('patch') or file['sha'], flags=re.M))
                for file in files}

    before, now = content(before), content(now)
    return {name for name in before.keys() | now.keys()
            if before.get(name) != now.get(name) and not GENERATED.search(name)}


def describe_threads(threads):
    """Split the bot's threads into open findings, with replies the author's side made, and settled ones."""
    open_threads, settled = [], []
    for thread in threads:
        first, *rest = thread['comments']['nodes']
        entry = {'id': first['databaseId'], 'path': thread['path'], 'line': thread['line'], 'finding': first['body'],
                 'replies': [reply['body'] for reply in rest
                             if reply['authorAssociation'] in TRUSTED and not github.is_bot(reply)]}
        status = next((status for reply in rest if github.is_bot(reply)
                       for status in ('fixed', 'accepted') if render.settled(status) in reply['body']), None)
        if status or thread['isResolved']:
            settled.append({**entry, 'status': status or 'closed'})
        else:
            open_threads.append(entry)
    return open_threads, settled


def check_settled(settled, open_threads):
    """Every open finding needs a status, and only a reply from the author's side can make one accepted."""
    threads = {thread['id']: thread for thread in open_threads}
    if not isinstance(settled, list) or not all(isinstance(item, dict) for item in settled):
        raise ReviewError('settled.json must be a list of objects')
    if sorted(str(item.get('id')) for item in settled) != sorted(map(str, threads)):
        raise ReviewError(f'settled.json must have each open finding once; expected ids {sorted(threads)}')
    for item in settled:
        if item.get('status') not in STATUSES:
            raise ReviewError(f'settled.json: {item["id"]}: status must be one of {", ".join(STATUSES)}')
        if item['status'] != 'open' and (not isinstance(item.get('note'), str) or not item['note'].strip()):
            raise ReviewError(f'settled.json: {item["id"]}: note must say why it is {item["status"]}')
        if item['status'] == 'accepted' and not threads[item['id']]['replies']:
            raise ReviewError(f'settled.json: {item["id"]}: nobody replied, so it cannot be accepted; use open or fixed')


def check_coverage_findings(findings):
    for index, finding in enumerate(findings):
        if finding['severity'] != 'missing-test' or finding['verdict'] != 'confirmed':
            raise ReviewError(f'finding {index + 1}: a coverage finding must be a confirmed missing-test')


def title_of(body):
    return re.sub(r'^\*\*[\w-]+: |\*\*$', '', body.split('\n')[0])


def new_packet(state, name):
    packet = state / name
    if packet.exists():
        shutil.rmtree(packet)
    packet.mkdir(parents=True)
    return packet


def checkout(repo, sha, source):
    """Clone one commit into source, and return a function that runs git there."""
    def git(*command):
        result = subprocess.run(['git', '-C', str(source), *command], capture_output=True, text=True, encoding='utf-8')
        if result.returncode:
            raise ReviewError(f'git {command[0]} failed: {result.stderr.strip()}')
        return result.stdout

    gh('repo', 'clone', repo, str(source), '--', '--quiet', '--depth=1', '--no-checkout')
    git('fetch', '--quiet', '--depth=1', 'origin', sha)
    git('checkout', '--quiet', '--detach', sha)
    return git


def fetch(repo, number, action, state, vault):
    pull = json.loads(gh('api', f'repos/{repo}/pulls/{number}'))
    check_reviewable(repo, pull)
    sha = pull['head']['sha']
    pull_files = gh_pages(f'repos/{repo}/pulls/{number}/files?per_page=100')
    previous = previous_review(gh_pages(f'repos/{repo}/pulls/{number}/reviews?per_page=100'))
    changed, follow_ups = None, 0
    if previous:
        if previous['sha'] == sha:
            raise Skip(f'{sha[:8]} is already reviewed')
        if action == 'synchronize':
            if previous['follow_ups'] >= render.MAX_FOLLOW_UPS:
                raise Skip(f'paused after {render.MAX_FOLLOW_UPS} follow-ups')
            follow_ups = previous['follow_ups'] + 1
        comparison = json.loads(gh('api', f'repos/{repo}/compare/{pull["base"]["sha"]}...{previous["sha"]}'))
        changed = changed_since(comparison['files'], pull_files)
        if not changed:
            raise Skip(f'nothing in the pull request changed since {previous["sha"][:8]}')
    open_threads, settled = describe_threads(github.bot_threads(repo, number))

    everything, skipped = select_files(pull_files)
    files = everything if changed is None else select_files([f for f in pull_files if f['filename'] in changed])[0]
    note = vault / 'Agents/Memory/pr-review-lessons.md'
    learned = lessons(note.read_text(encoding='utf-8'), repo) if note.exists() else []

    packet = new_packet(state, f'{repo.replace("/", "-")}-{number}-{sha[:8]}')
    git = checkout(repo, sha, packet / 'src')
    if previous:
        git('fetch', '--quiet', '--depth=1', 'origin', previous['sha'])
        (packet / 'since.patch').write_text(git('diff', previous['sha'], sha, '--', *sorted(changed)), encoding='utf-8')
        (packet / 'previous.md').write_text(previous['body'], encoding='utf-8')

    (packet / 'packet.json').write_text(json.dumps({
        'repo': repo, 'number': number, 'sha': sha, 'skipped': skipped,
        'files': [file['filename'] for file in everything],
        'lines': {file['filename']: sorted(commentable_lines(file['patch'])) for file in files},
        'previous': previous, 'follow_ups': follow_ups,
        'open': open_threads, 'settled': settled,
    }, indent=1), encoding='utf-8')
    (packet / 'diff.patch').write_text(
        ''.join(f'+++ {file["filename"]}\n{file["patch"]}\n' for file in files), encoding='utf-8')
    (packet / 'context.md').write_text('\n'.join([
        f'# {pull["title"]}', '', pull['body'] or 'No description.', '', '# Lessons from past reviews', '',
        *([f'- {lesson}' for lesson in learned] or ['None.']), '']), encoding='utf-8')
    title = f'{repo.split("/")[1]} #{number}: {pull["title"]}' + (f' (follow-up {follow_ups})' if follow_ups else '')
    print(json.dumps({'packet': str(packet), 'thread_title': title, 'url': pull['html_url'],
                      'review': 'follow-up' if previous else 'first', 'open_findings': len(open_threads)}))


def coverage(repo, sha, state, config):
    """Record Codecov's result for a reviewed commit. Only untested changes need the reviewer."""
    if repo.split('/')[0] not in OWNERS:
        raise ReviewError(f'{repo} is not owned by {" or ".join(OWNERS)}; the bot only reviews those accounts')
    pull = next((pull for pull in gh_pages(f'repos/{repo}/commits/{sha}/pulls?per_page=100')
                 if pull['head']['sha'] == sha and pull['state'] == 'open'), None)
    if not pull:
        raise Skip(f'{sha[:8]} is not the latest commit of an open pull request')
    check_reviewable(repo, pull)
    number = pull['number']
    previous = previous_review(gh_pages(f'repos/{repo}/pulls/{number}/reviews?per_page=100'))
    if not previous or previous['sha'] != sha:
        raise Skip(f'{sha[:8]} has no review to add coverage to')
    percent, missed = codecov.patch_coverage(codecov.compare(repo, number), sha)
    line = render.coverage(sha, percent, missed)
    if line in previous['body']:
        raise Skip('this coverage is already recorded')

    patches = {file['filename']: file.get('patch') or '' for file in gh_pages(f'repos/{repo}/pulls/{number}/files?per_page=100')}
    lines = {path: sorted(commentable_lines(patches.get(path, '')) & missed[path].keys()) for path in missed}
    lines = {path: numbers for path, numbers in lines.items() if numbers}
    open_threads, settled = describe_threads(github.bot_threads(repo, number))
    packet = new_packet(state, f'{repo.replace("/", "-")}-{number}-{sha[:8]}-coverage')
    (packet / 'packet.json').write_text(json.dumps({
        'repo': repo, 'number': number, 'sha': sha, 'lines': lines, 'coverage': line, 'previous': previous,
        'follow_ups': previous['follow_ups'], 'open': open_threads, 'settled': settled,
    }, indent=1), encoding='utf-8')
    if not lines:
        (packet / 'findings.json').write_text('[]', encoding='utf-8')
        with posting_lock(state):
            post(packet, config, dry_run=False)
        raise Skip('no untested changes to review; coverage recorded')
    checkout(repo, sha, packet / 'src')
    (packet / 'uncovered.md').write_text('\n'.join(
        text for path in lines for text in (f'# {path}', '', *(f'{n}: {missed[path][n]}' for n in lines[path]), '')), encoding='utf-8')
    (packet / 'diff.patch').write_text(''.join(f'+++ {path}\n{patches[path]}\n' for path in lines), encoding='utf-8')
    print(json.dumps({'packet': str(packet), 'thread_title': f'{repo.split("/")[1]} #{number}: {pull["title"]} (coverage)',
                      'url': pull['html_url'], 'untested_lines': sum(map(len, lines.values()))}))


@contextlib.contextmanager
def posting_lock(folder):
    """One post at a time on this machine; the system releases it if the process dies."""
    with open(folder / 'post.lock', 'w', encoding='utf-8') as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield


def post(packet_dir, config, dry_run):
    def read(name):
        try:
            return json.loads((packet_dir / name).read_text(encoding='utf-8'))
        except (OSError, ValueError) as error:
            raise ReviewError(f'{name} cannot be read: {error}') from error

    packet, findings = read('packet.json'), read('findings.json')
    measured = packet.get('coverage')
    check_findings(findings, packet['lines'])
    if measured:
        check_coverage_findings(findings)
        settled = [{'id': thread['id'], 'status': 'open'} for thread in packet['open']]
    else:
        walkthrough = read('walkthrough.json')
        settled = read('settled.json') if packet['open'] else []
        check_walkthrough(walkthrough, packet)
        check_settled(settled, packet['open'])
    repo, number, sha, previous = packet['repo'], packet['number'], packet['sha'], packet['previous']
    confirmed = [finding for finding in findings if finding['verdict'] == 'confirmed']
    titles = {thread['id']: title_of(thread['finding']) for thread in packet['open']}
    statuses = [(thread['id'], title_of(thread['finding']), thread['status']) for thread in packet['settled']]
    statuses += [(item['id'], titles[item['id']], item['status']) for item in settled]
    replies = [(item['id'], render.reply(item['status'], sha, item['note'])) for item in settled if item['status'] != 'open']
    comments = [{'path': f['path'], 'line': f['line'], 'side': 'RIGHT', 'body': render.comment(f)} for f in confirmed]

    extra = render.unproven(findings)

    def overview(new):
        if measured:
            return render.update_header(packet, statuses + new, measured)
        body = render.overview(packet, walkthrough, statuses + new)
        return '\n'.join([body, *(render.unproven_block(packet['previous']['body']) if previous else extra)])

    unposted = [(None, finding['title'], 'open') for finding in confirmed]
    if dry_run:
        print(json.dumps({'overview': overview(unposted),
                          'replies': replies, 'comments': comments}, indent=1))
        return
    pulls = f'repos/{repo}/pulls/{number}'
    token = github.installation_token(repo, config)
    current = previous_review(github.pages(f'{pulls}/reviews', token))
    if current != previous:
        raise ReviewError('another run reviewed this pull request since fetch; start again from fetch')

    url = f'https://github.com/{repo}/pull/{number}#pullrequestreview-{previous["id"]}' if previous else None
    new = []
    if not previous or comments or extra:
        follow_up = [f'{"Coverage" if measured else "Follow-up"} on {sha[:7]}: {len(comments)} new finding{"s" if len(comments) != 1 else ""}.', *extra]
        posted = github.call('POST', f'{pulls}/reviews', token, {
            'commit_id': sha, 'event': 'COMMENT', 'body': '\n'.join(follow_up) if previous else overview(unposted),
            'comments': comments})
        url = posted['html_url']
        new = [(item['id'], title_of(item['body']), 'open')
               for item in github.pages(f'{pulls}/reviews/{posted["id"]}/comments', token)]
    for comment_id, text in replies:
        github.call('POST', f'{pulls}/comments/{comment_id}/replies', token, {'body': text})
    github.call('PUT', f'{pulls}/reviews/{previous["id"] if previous else posted["id"]}', token,
                {'body': overview(new)})
    print(url)
    if (packet_dir / 'src').exists():
        shutil.rmtree(packet_dir / 'src')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    fetching = commands.add_parser('fetch', help='write a review packet and print its path')
    fetching.add_argument('repo', help='owner/name')
    fetching.add_argument('number', type=int)
    fetching.add_argument('action', choices=ACTIONS, help='what happened to the pull request')
    covering = commands.add_parser('coverage', help='record Codecov results and write a packet if changes are untested')
    covering.add_argument('repo', help='owner/name')
    covering.add_argument('sha', help='full commit id')
    posting = commands.add_parser('post', help='post the JSON files the reviewer wrote in the packet')
    posting.add_argument('packet', type=Path)
    posting.add_argument('--dry-run', action='store_true', help='print the result instead of posting it')
    args = parser.parse_args()
    state, config = Path.home() / '.local/state/psyche/reviews', Path.home() / '.config/psyche-review'
    try:
        if args.command == 'fetch':
            fetch(args.repo, args.number, args.action, state,
                  Path(os.environ.get('PSYCHE_BRAIN', Path.home() / 'Documents/obsidian')))
        elif args.command == 'coverage':
            coverage(args.repo, args.sha, state, config)
        else:
            with posting_lock(args.packet.parent):
                post(args.packet, config, args.dry_run)
    except Skip as reason:
        print(f'skip: {reason}')
    except ReviewError as error:
        sys.exit(f'review: {error}')


if __name__ == '__main__':
    main()
