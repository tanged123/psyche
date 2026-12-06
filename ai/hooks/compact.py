#!/usr/bin/env python3
"""Claude Code hook that carries working state across context compaction.

PreCompact tells the summarizer what to keep and saves the user's requests, the agent's
latest status, invoked skills and edited files from the transcript. SessionStart with
source "compact" injects that snapshot plus the live Git state, so the agent resumes the
same task under the same rules. Standard library only; never blocks compaction.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

LIMIT = 1500
RECENT_REQUESTS = 4
EDITED_FILES = 25
EDIT_TOOLS = {'Edit', 'Write', 'MultiEdit', 'NotebookEdit'}
# Claude Code replaces additionalContext over 10,000 characters with a file path and a preview.
CONTEXT_LIMIT = 9500
GIT_LOCATION = {'GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_COMMON_DIR', 'GIT_OBJECT_DIRECTORY',
                'GIT_ALTERNATE_OBJECT_DIRECTORIES', 'GIT_NAMESPACE', 'GIT_CEILING_DIRECTORIES'}
SUMMARY_INSTRUCTIONS = """Keep these in the summary, in this order:
1. Every user request, correction and stated preference, close to verbatim. Instructions given only in chat are lost otherwise.
2. The current task: the step in progress, the steps left, and what "done" means.
3. Decisions made and why, including approaches tried and rejected.
4. What was verified and how (commands, results), and what is still unverified.
5. Questions waiting on the user, and actions the user has not authorized.
6. Exact names: branch, file paths, commands, skills in use.
Drop tool output that has already been acted on."""


def state_dir():
    base = os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude'
    return Path(base) / 'psyche' / 'compact'


def clip(text, limit=LIMIT):
    text = text.strip()
    return text if len(text) <= limit else text[:limit] + ' [...]'


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return '\n'.join(b.get('text', '') for b in content if isinstance(b, dict) and b.get('type') == 'text')
    return ''


def human_request(entry):
    if entry.get('type') != 'user' or entry.get('isMeta') or entry.get('isCompactSummary'):
        return None
    content = entry.get('message', {}).get('content')
    if isinstance(content, list) and any(isinstance(b, dict) and b.get('type') == 'tool_result' for b in content):
        return None
    text = text_of(content).strip()
    # Harness-generated turns (reminders, command output) are not the user's words.
    if not text or text.startswith(('<system-reminder>', '<local-command-stdout>', '<task-notification>')):
        return None
    return text


def snapshot(transcript):
    requests, skills, edited, status = [], [], [], ''
    with open(transcript, encoding='utf-8') as stream:
        for line in stream:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if not isinstance(entry, dict) or entry.get('isSidechain'):
                continue
            request = human_request(entry)
            if request:
                requests.append(request)
            if entry.get('type') != 'assistant':
                continue
            content = entry.get('message', {}).get('content')
            if not isinstance(content, list):
                continue
            said = text_of(content).strip()
            if said:
                status = said
            for block in content:
                if not isinstance(block, dict) or block.get('type') != 'tool_use':
                    continue
                args = block.get('input') or {}
                if block.get('name') == 'Skill' and args.get('skill') and args['skill'] not in skills:
                    skills.append(args['skill'])
                path = args.get('file_path') or args.get('notebook_path')
                if block.get('name') in EDIT_TOOLS and path:
                    if path in edited:
                        edited.remove(path)
                    edited.append(path)
    return {
        'first_request': clip(requests[0]) if requests else '',
        'recent_requests': [clip(r) for r in requests[1:][-RECENT_REQUESTS:]],
        'last_status': clip(status),
        'skills': skills,
        'edited_files': edited[-EDITED_FILES:],
    }


def git(cwd, *args):
    env = {k: v for k, v in os.environ.items() if k not in GIT_LOCATION}
    try:
        result = subprocess.run(['git', *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return ''
    return result.stdout.strip() if result.returncode == 0 else ''


def render(saved, cwd):
    """Most important sections first; the whole note is cut to CONTEXT_LIMIT."""
    rules = ['Your instruction files (CLAUDE.md, the repository AGENTS.md) still apply in full; '
             'reread any you no longer have in context before the next change.']
    if saved.get('skills'):
        rules.append('Skills in use before compaction: ' + ', '.join(f'`{s}`' for s in saved['skills'])
                     + '. Claude Code re-attaches only the first 5,000 tokens of each; invoke one again '
                     'if its detail is missing.')
    rules.append('If you were tracking tasks, list them again before continuing. Verify before claiming done.')
    parts = ['# Resuming after context compaction',
             'Context was just compacted. This note was saved from the transcript before compaction; '
             'the summary above may have dropped detail. Continue the same task.',
             '## Rules\n' + '\n'.join('- ' + r for r in rules)]
    if saved.get('first_request'):
        parts.append('## Original request\n' + saved['first_request'])
    if saved.get('recent_requests'):
        newest = reversed(saved['recent_requests'])
        parts.append('## Later user messages (newest first)\n' + '\n\n'.join('- ' + r for r in newest))
    if saved.get('last_status'):
        parts.append('## Your last message before compaction\n' + saved['last_status'])
    if saved.get('edited_files'):
        parts.append('## Files you edited\n' + '\n'.join('- ' + p for p in saved['edited_files']))
    branch = git(cwd, 'branch', '--show-current')
    if branch:
        changes = git(cwd, 'status', '--short')
        lines = changes.splitlines()
        shown = '\n'.join(lines[:40]) + (f'\n... {len(lines) - 40} more' if len(lines) > 40 else '')
        parts.append(f'## Git in {cwd}\nBranch `{branch}`. Uncommitted changes:\n' + (shown or '(none)'))
    note = '\n\n'.join(parts) + '\n'
    if len(note) > CONTEXT_LIMIT:
        cut = ' [... cut to fit the hook output limit]\n'
        note = note[:CONTEXT_LIMIT - len(cut)] + cut
    return note


def main():
    event = json.load(sys.stdin)
    name = event.get('hook_event_name')
    session = ''.join(c for c in str(event.get('session_id', '')) if c.isalnum() or c in '-_') or 'unknown'
    path = state_dir() / f'{session}.json'
    if name == 'PreCompact':
        transcript = event.get('transcript_path')
        if not transcript or not os.path.isfile(transcript):
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(snapshot(transcript), indent=2), encoding='utf-8')
        print(SUMMARY_INSTRUCTIONS)
    elif name == 'SessionStart' and event.get('source') == 'compact':
        # Both the plugin and the installed settings may register this hook: the first to claim the snapshot answers.
        claimed = path.with_suffix(f'.{os.getpid()}.claimed')
        try:
            os.replace(path, claimed)
        except FileNotFoundError:
            return
        saved = json.loads(claimed.read_text(encoding='utf-8'))
        claimed.unlink()
        context = render(saved, event.get('cwd') or os.getcwd())
        print(json.dumps({'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': context}}))


if __name__ == '__main__':
    main()
