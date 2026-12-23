"""Markdown for the bot's reviews."""
import re

MAX_FILES_SHOWN = 6
MAX_FOLLOW_UPS = 3
WALKTHROUGH = '### Walkthrough'
COVERAGE = re.compile(r'^Patch coverage at .* <!-- psyche-review:coverage ([0-9a-f]{40}) -->$', re.M)
STATE = re.compile(r'<!-- psyche-review:v2 ([0-9a-f]{40}) follow-ups:(\d+) -->')
ICONS = {'open': '🔴 Open', 'fixed': '✅ Fixed', 'accepted': '💬 Accepted', 'closed': '☑️ Closed'}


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
    body = [WALKTHROUGH, '', walkthrough['summary'], '', '| Change | What and why |', '| :--- | :--- |', *rows]
    if walkthrough['diagram']:
        body += ['', *mermaid(walkthrough['diagram'])]
    return body


def state(sha, follow_ups):
    return f'<!-- psyche-review:v2 {sha} follow-ups:{follow_ups} -->'


def settled(status):
    """Hidden mark in the bot's reply that records how a finding ended."""
    return f'<!-- psyche-review:{status} -->'


def reply(status, sha, note):
    lead = f'Addressed in {sha[:7]}.' if status == 'fixed' else 'Understood, I won\'t raise this again.'
    return f'{lead} {note}\n\n{settled(status)}'


def comment(finding):
    return (f'**{finding["severity"]}: {finding["title"]}**\n\n{finding["failure"]}\n\n'
            f'**Fix:** {finding["fix"]}')


def folded(title, items):
    return ['', f'<details><summary>{title}</summary>', '', *items, '', '</details>'] if items else []


def unproven(findings):
    items = [f'- {code(f["path"])} line {f["line"]}: {f["title"]}. {f["failure"]}'
             for f in findings if f['verdict'] == 'unproven']
    return folded(f'{len(items)} unproven, worth a look', items)


def unproven_block(body):
    return re.findall(r'\n<details><summary>\d+ unproven, .*?</details>', body, re.S)


def coverage(sha, percent, missed):
    count = sum(map(len, missed.values()))
    result = 'no changed lines to measure' if percent is None else f'{percent:g}%'
    if count:
        result += f', {count} changed line{"s" if count != 1 else ""} not fully tested'
    return f'Patch coverage at {sha[:7]}: {result}. <!-- psyche-review:coverage {sha} -->'


def header(packet, statuses, coverage_line):
    remaining = sum(status == 'open' for _, _, status in statuses)
    body = [f'Quick review of {packet["sha"][:7]}: '
            + (f'{remaining} open finding{"s" if remaining != 1 else ""}.' if remaining else 'no open findings.')]
    if statuses:
        link = f'https://github.com/{packet["repo"]}/pull/{packet["number"]}#discussion_r'
        body += ['', *(f'- {ICONS[status]}: ' + (f'[{plain(title)}]({link}{comment_id})' if comment_id else plain(title))
                       for comment_id, title, status in statuses)]
    if packet['follow_ups'] >= MAX_FOLLOW_UPS:
        body += ['', f'Paused after {MAX_FOLLOW_UPS} follow-ups. Switch the pull request to draft and back to ready to resume.']
    if coverage_line:
        body += ['', coverage_line]
    return body


def update_header(packet, statuses, coverage_line):
    """The first review's body with new findings and coverage, and the walkthrough as it was."""
    _, found, rest = packet['previous']['body'].partition(f'\n{WALKTHROUGH}\n')
    return '\n'.join([*header(packet, statuses, coverage_line), found + rest])


def overview(packet, walkthrough, statuses):
    """The first review's body: rewritten after each follow-up, so it always shows the current state."""
    measured = COVERAGE.search(packet['previous']['body']) if packet['previous'] else None
    body = [*header(packet, statuses, measured and measured.group()), '', *render_walkthrough(walkthrough)]
    skipped = [f'- {code(name)}: {reason}' for name, reason in sorted(packet['skipped'].items())]
    body += folded(f'{len(skipped)} files not reviewed', skipped)
    return '\n'.join([*body, '', state(packet['sha'], packet['follow_ups'])])


def plain(text):
    return re.sub(r'([\[\]\\])', r'\\\1', ' '.join(text.split()))
