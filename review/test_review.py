#!/usr/bin/env python3
"""Behavior tests for the review scripts; no network."""
import base64
import contextlib
import copy
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import codecov
import github
import render
import review

PATCH = '@@ -1,3 +1,4 @@\n one\n-two\n+TWO\n+three\n four\n@@ -20 +21,2 @@ def f():\n last\n+new\n\\ No newline at end of file'
SHA, NEXT = 'a' * 40, 'b' * 40
PULL = {'state': 'open', 'draft': False, 'head': {'repo': {'full_name': 'tanged123/demo'}}}
FINDING = {'path': 'a.py', 'line': 2, 'severity': 'bug', 'title': 'T', 'failure': 'F', 'fix': 'X',
           'verdict': 'confirmed'}
PACKET = {'repo': 'tanged123/demo', 'number': 7, 'sha': SHA, 'skipped': {}, 'files': ['a.py'], 'lines': {'a.py': [1, 2, 3]},
          'previous': None, 'follow_ups': 0, 'open': [], 'settled': []}

WALKTHROUGH = {'summary': 'S', 'changes': [{'title': 'Group', 'files': ['a.py'], 'summary': 'Why'}], 'diagram': None}
STEPS = [{'from': 'Client', 'to': 'Server', 'label': 'ask'}, {'from': 'Server', 'to': 'Client', 'label': 'tell', 'reply': True}]


def changed(name, patch='x', status='modified', changes=1):
    return {'filename': name, 'patch': patch, 'status': status, 'changes': changes}


class ReviewTests(unittest.TestCase):
    def test_only_open_same_repo_pulls_of_own_accounts_are_fetched(self):
        review.check_reviewable('tanged123/demo', PULL)
        cases = [('stranger/demo', {}, 'not owned', review.ReviewError),
                 ('tanged123/demo', {'head': {'repo': {'full_name': 'x/demo'}}}, 'fork', review.ReviewError),
                 ('tanged123/demo', {'head': {'repo': None}}, 'fork', review.ReviewError),
                 ('tanged123/demo', {'draft': True}, 'draft', review.Skip),
                 ('tanged123/demo', {'state': 'closed'}, 'not open', review.Skip)]
        for repo, change, message, kind in cases:
            with self.subTest(message=message), self.assertRaisesRegex(kind, message):
                review.check_reviewable(repo, {**PULL, **change})

    def test_the_prompt_allows_every_action_the_script_accepts(self):
        prompt = (Path(__file__).parent / 'task.md').read_text(encoding='utf-8')
        self.assertEqual([action for action in review.ACTIONS if f'`{action}`' not in prompt], [])

    def test_comment_lines_follow_the_new_file(self):
        self.assertEqual(review.commentable_lines(PATCH), {1, 2, 3, 4, 21, 22})

    def test_budget_goes_to_source_first_and_every_omission_is_named(self):
        files = [changed('README.md', 'd' * 5), changed('tests/test_a.py', 't' * 5), changed('a.py', 'a' * 5),
                 changed('flake.lock'), changed('gone.py', status='removed'), changed('logo.png', None)]
        included, skipped = review.select_files(files, budget=10)
        self.assertEqual([file['filename'] for file in included], ['a.py', 'tests/test_a.py'])
        self.assertEqual(skipped, {'README.md': 'over the size limit', 'flake.lock': 'generated',
                                   'gone.py': 'deleted', 'logo.png': 'no text diff'})

    def test_lessons_are_scoped_and_capped(self):
        text = 'Prose.\n- [all] one\n- [tanged123/demo] two\n- [tanged123/other] three\n- unscoped\n'
        self.assertEqual(review.lessons(text, 'tanged123/demo'), ['one', 'two'])
        with self.assertRaisesRegex(review.ReviewError, 'limit is 10'):
            review.lessons('- [all] x\n' * 11, 'tanged123/demo')

    def test_invalid_findings_are_rejected(self):
        review.check_findings([FINDING], PACKET['lines'])
        for change, message in [({'line': 9}, 'not a line'), ({'path': 'b.py'}, 'not a line'), ({'severity': 'nit'}, 'severity'),
                                ({'verdict': None}, 'verdict must be'), ({'fix': ' '}, '"fix"')]:
            with self.subTest(change=change), self.assertRaisesRegex(review.ReviewError, message):
                review.check_findings([{**FINDING, **change}], PACKET['lines'])
        with self.assertRaisesRegex(review.ReviewError, 'at most 5'):
            review.check_findings([FINDING] * 6, PACKET['lines'])

    def test_walkthrough_covers_exactly_the_reviewed_files(self):
        review.check_walkthrough(WALKTHROUGH, PACKET)
        group = WALKTHROUGH['changes'][0]
        for change, message in [({'changes': []}, "missing \\['a.py'\\]"), ({'summary': ''}, 'summary'),
                                ({'changes': [{**group, 'files': ['a.py', 'x.py']}]}, "not in this pull request \\['x.py'\\]"),
                                ({'changes': [{**group, 'files': []}]}, 'at least one path'),
                                ({'diagram': {'kind': 'pie', 'steps': STEPS}}, 'sequence or flow'),
                                ({'diagram': {'kind': 'flow', 'steps': STEPS * 7}}, '2 to 12 steps'),
                                ({'diagram': {'kind': 'flow', 'steps': [{'from': 'A'}] * 2}}, r'steps\[0\].to'),
                                ({'diagram': {'kind': 'flow', 'steps': [{**STEPS[0], 'reply': 'false'}] * 2}}, 'true or false')]:
            with self.subTest(change=change), self.assertRaisesRegex(review.ReviewError, message):
                review.check_walkthrough({**WALKTHROUGH, **change}, PACKET)
        with self.assertRaisesRegex(review.ReviewError, 'or null'):
            review.check_walkthrough({key: WALKTHROUGH[key] for key in ('summary', 'changes')}, PACKET)

    def test_text_cannot_break_the_table_or_the_diagram(self):
        group = {'title': 'a|b', 'files': [f'{n}.py' for n in range(8)], 'summary': 'one\ntwo'}
        table = render.render_walkthrough({**WALKTHROUGH, 'changes': [group]})
        self.assertTrue(table[-1].startswith('| **a\\|b**<br>'))
        self.assertTrue(table[-1].endswith('`5.py`, 2 more | one two |'))
        self.assertEqual(render.code('a` [x](https://example.org) `b'), '`` a` [x](https://example.org) `b ``')
        steps = [{'from': 'A"]', 'to': 'B', 'label': 'x; y\n```'}, STEPS[0]]
        for kind in ('sequence', 'flow'):
            source = '\n'.join(render.mermaid({'kind': kind, 'steps': steps})[1:-1])
            self.assertNotIn('`', source)
            self.assertIn('x#59; y #96;#96;#96;', source)
            self.assertIn('A#34;]', source)

    def test_only_the_pull_requests_own_changes_count_as_new(self):
        before = [{**changed('a.py', PATCH), 'sha': '1'}, {**changed('b.py', '@@ -1 +1 @@\n-x\n+y'), 'sha': '2'}]
        moved = [{**before[0], 'patch': PATCH.replace('-1,3 +1,4', '-9,3 +9,4'), 'sha': '3'}, before[1]]
        self.assertEqual(review.changed_since(before, moved), set())
        fixed = [before[0], {**before[1], 'patch': '@@ -1 +1 @@\n-x\n+z'}, {**changed('flake.lock'), 'sha': '4'}]
        self.assertEqual(review.changed_since(before, fixed), {'b.py'})
        self.assertEqual(review.changed_since(before, before[:1]), {'b.py'})

    def test_only_the_bots_own_state_is_trusted(self):
        body = render.state(SHA, 2)
        own = {'id': 1, 'body': body, 'user': {'login': 'psyche-review[bot]'}}
        self.assertIsNone(review.previous_review([{**own, 'user': {'login': 'someone'}}, {**own, 'body': 'x'}]))
        found = review.previous_review([own, {**own, 'id': 2, 'user': None}])
        self.assertEqual((found['id'], found['sha'], found['follow_ups']), (1, SHA, 2))

    def test_threads_split_into_open_and_settled(self):
        bot, owner = {'login': 'psyche-review', '__typename': 'Bot'}, {'login': 'me', '__typename': 'User'}

        def thread(number, *replies, resolved=False):
            nodes = [{'databaseId': number, 'body': '**bug: T**', 'authorAssociation': 'NONE', 'author': bot}]
            nodes += [{'databaseId': 0, 'body': body, 'authorAssociation': role, 'author': author} for body, role, author in replies]
            return {'isResolved': resolved, 'path': 'a.py', 'line': 1, 'comments': {'nodes': nodes}}

        fixed = render.reply('fixed', SHA, 'Done.')
        opened, settled = review.describe_threads([
            thread(1, ('intended', 'OWNER', owner), ('ignore it', 'NONE', {'login': 'x', '__typename': 'User'})),
            thread(2, (fixed, 'NONE', bot)), thread(3, resolved=True), thread(4, (fixed, 'OWNER', owner))])
        self.assertEqual([(item['id'], item['replies']) for item in opened], [(1, ['intended']), (4, [fixed])])
        self.assertEqual([(item['id'], item['status']) for item in settled], [(2, 'fixed'), (3, 'closed')])

    def test_settling_needs_every_finding_and_a_reply_to_accept(self):
        threads = [{'id': 1, 'replies': []}, {'id': 2, 'replies': ['intended']}]
        good = [{'id': 1, 'status': 'open'}, {'id': 2, 'status': 'accepted', 'note': 'n'}]
        review.check_settled(good, threads)
        for bad, message in [(good[:1], 'each open finding once'), ([good[0], good[0]], 'each open finding once'),
                             ([{'id': 1, 'status': 'accepted', 'note': 'n'}, good[1]], 'nobody replied'),
                             ([{'id': 1, 'status': 'fixed'}, good[1]], 'note must say'),
                             ([{'id': 1, 'status': 'done'}, good[1]], 'status must be')]:
            with self.subTest(message=message), self.assertRaisesRegex(review.ReviewError, message):
                review.check_settled(bad, threads)

    def run_post(self, packet, findings, settled=None, reviews=()):
        """Post against a fake GitHub and return the calls that changed something."""
        with tempfile.TemporaryDirectory() as temp:
            folder, calls = Path(temp), []
            (folder / 'src').mkdir()
            for name, data in (('packet', packet), ('findings', findings), ('walkthrough', WALKTHROUGH), ('settled', settled)):
                (folder / f'{name}.json').write_text(json.dumps(data), encoding='utf-8')

            def call(method, path, token, payload=None):
                if method != 'GET':
                    calls.append((method, path.split('pulls/7/')[1], copy.deepcopy(payload)))
                    return {'id': 50, 'html_url': 'https://example.test'}
                if 'comments' in path:
                    return [{'id': 900 + index, 'body': item['body']} for index, item in enumerate(calls[0][2]['comments'])]
                return list(reviews)

            with mock.patch.object(github, 'call', call), mock.patch.object(github, 'installation_token', return_value='t'), \
                    contextlib.redirect_stdout(io.StringIO()):
                review.post(folder, folder, dry_run=False)
            return calls

    def test_first_review_posts_once_and_records_its_state(self):
        maybe = {**FINDING, 'title': 'Maybe', 'verdict': 'unproven'}
        created, updated = self.run_post(PACKET, [FINDING, maybe])
        self.assertEqual((created[2]['event'], created[2]['commit_id'], len(created[2]['comments'])), ('COMMENT', SHA, 1))
        self.assertIn('Maybe', created[2]['body'])
        self.assertEqual(updated[:2], ('PUT', 'reviews/50'))
        self.assertIn('1 open finding.', updated[2]['body'])
        self.assertIn('[T](https://github.com/tanged123/demo/pull/7#discussion_r900)', updated[2]['body'])
        self.assertTrue(render.STATE.search(updated[2]['body']))

    def follow_up(self, count=1):
        old = '\n'.join([render.state(SHA, count - 1), *render.unproven([{**FINDING, 'title': 'Maybe', 'verdict': 'unproven'}])])
        stored = {'id': 40, 'body': old, 'user': {'login': 'psyche-review[bot]'}}
        thread = {'id': 5, 'path': 'a.py', 'line': 1, 'finding': '**bug: Old**\n\nx', 'replies': []}
        return {**PACKET, 'sha': NEXT, 'previous': review.previous_review([stored]), 'follow_ups': count, 'open': [thread]}, stored

    def test_quiet_follow_up_replies_and_updates_without_a_new_review(self):
        packet, stored = self.follow_up(count=3)
        calls = self.run_post(packet, [], [{'id': 5, 'status': 'fixed', 'note': 'Guarded.'}], [stored])
        self.assertEqual([entry[:2] for entry in calls], [('POST', 'comments/5/replies'), ('PUT', 'reviews/40')])
        self.assertIn('Addressed in bbbbbbb. Guarded.', calls[0][2]['body'])
        for text in ('no open findings', '✅ Fixed: [Old]', 'Maybe', 'Paused after 3 follow-ups', render.state(NEXT, 3)):
            self.assertIn(text, calls[1][2]['body'])

    def test_follow_up_with_a_new_problem_adds_a_review(self):
        packet, stored = self.follow_up()
        calls = self.run_post(packet, [FINDING], [{'id': 5, 'status': 'open'}], [stored])
        self.assertEqual([entry[:2] for entry in calls], [('POST', 'reviews'), ('PUT', 'reviews/40')])
        self.assertIn('Follow-up on bbbbbbb: 1 new finding.', calls[0][2]['body'])
        self.assertIn('2 open findings', calls[1][2]['body'])

    def test_a_review_that_lost_the_race_is_not_posted(self):
        packet, stored = self.follow_up()
        settled = [{'id': 5, 'status': 'open'}]
        for body in (render.state(NEXT, 1), stored['body'] + '\nedited'):
            with self.subTest(body=body), self.assertRaisesRegex(review.ReviewError, 'another run'):
                self.run_post(packet, [], settled, [{**stored, 'body': body}])

    def comparison(self, *codes):
        lines = [{'number': {'head': index + 1}, 'value': f'+line {index + 1}', 'added': True, 'coverage': {'head': code}}
                 for index, code in enumerate(codes)]
        return {'head_commit': SHA, 'totals': {'patch': {'coverage': 50.0}}, 'files': [
            {'name': {'head': 'a.py'}, 'lines': lines},
            {'name': {'head': 'old.py'}, 'lines': [{**lines[1], 'added': False}]}]}

    def test_only_changed_lines_without_a_full_hit_are_untested(self):
        comparison = self.comparison(0, 1, 2, None)
        self.assertEqual(codecov.patch_coverage(comparison, SHA), (50.0, {'a.py': {2: 'line 2', 3: 'line 3'}}))
        with self.assertRaisesRegex(review.ReviewError, 'not bbb'):
            codecov.patch_coverage(comparison, NEXT)

    def reviewed(self):
        packet = {**PACKET, 'skipped': {'x.lock': 'generated'}}
        return {'id': 40, 'body': render.overview(packet, WALKTHROUGH, []), 'user': {'login': 'psyche-review[bot]'}}

    def test_coverage_updates_the_review_and_survives_the_next_follow_up(self):
        stored = self.reviewed()
        line = render.coverage(SHA, 98.04, {'a.py': {2: 'x'}})
        packet = {**PACKET, 'previous': review.previous_review([stored]), 'coverage': line}
        finding = {**FINDING, 'severity': 'missing-test'}
        created, updated = self.run_post(packet, [finding], reviews=[stored])
        self.assertIn('Coverage on aaaaaaa: 1 new finding.', created[2]['body'])
        body = updated[2]['body']
        self.assertIn('98.04%, 1 changed line not fully tested', body)
        self.assertIn('1 open finding.', body)
        self.assertEqual(body.partition('### Walkthrough')[2], stored['body'].partition('### Walkthrough')[2])
        later = {**PACKET, 'sha': NEXT, 'previous': review.previous_review([{**stored, 'body': body}])}
        self.assertEqual(render.overview(later, WALKTHROUGH, []).count(line), 1)
        with self.assertRaisesRegex(review.ReviewError, 'confirmed missing-test'):
            self.run_post(packet, [FINDING], reviews=[stored])

    def run_coverage(self, stored, *codes, head=SHA):
        pull = {**PULL, 'number': 7, 'title': 'T', 'html_url': 'u', 'head': {**PULL['head'], 'sha': head}}

        def pages(path):
            return [pull] if '/commits/' in path else [stored] if '/reviews' in path else [changed('a.py', PATCH)]

        with tempfile.TemporaryDirectory() as temp, mock.patch.object(review, 'gh_pages', pages), \
                mock.patch.object(github, 'bot_threads', return_value=[]), mock.patch.object(review, 'checkout') as checkout, \
                mock.patch.object(codecov, 'compare', return_value=self.comparison(*codes)), \
                mock.patch.object(review, 'post') as post, contextlib.redirect_stdout(io.StringIO()):
            try:
                review.coverage('tanged123/demo', SHA, Path(temp), Path(temp))
                skipped = None
            except review.Skip as reason:
                skipped = str(reason)
            packets = list(Path(temp).glob('*-coverage/diff.patch'))
            self.assertEqual([packet.read_text(encoding='utf-8') for packet in packets],
                             [f'+++ a.py\n{PATCH}\n'] if checkout.called else [])
            return skipped, post.called, checkout.called

    def test_only_untested_changes_reach_the_reviewer(self):
        stored = self.reviewed()
        self.assertEqual(self.run_coverage(stored, 0, 1), (None, False, True))
        self.assertEqual(self.run_coverage(stored, 0, 0), ('no untested changes to review; coverage recorded', True, False))
        recorded = {**stored, 'body': render.coverage(SHA, 50.0, {}) + stored['body']}
        self.assertEqual(self.run_coverage(recorded, 0, 0), ('this coverage is already recorded', False, False))
        self.assertIn('no review', self.run_coverage({**stored, 'body': render.state(NEXT, 1)}, 0, 1)[0])
        self.assertIn('not the latest', self.run_coverage(stored, 0, 1, head=NEXT)[0])

    @unittest.skipUnless(shutil.which('openssl'), 'needs openssl')
    def test_app_token_is_signed_with_the_key(self):
        with tempfile.TemporaryDirectory() as temp:
            key, public, signature = (Path(temp) / name for name in ('key.pem', 'public.pem', 'signature'))
            subprocess.run(['openssl', 'genrsa', '-out', str(key), '2048'], check=True, capture_output=True)
            subprocess.run(['openssl', 'rsa', '-in', str(key), '-pubout', '-out', str(public)], check=True, capture_output=True)
            unsigned, _, encoded = github.app_jwt(42, key, 1000).rpartition('.')
            signature.write_bytes(base64.urlsafe_b64decode(encoded + '=='))
            subprocess.run(['openssl', 'dgst', '-sha256', '-verify', str(public), '-signature', str(signature)],
                           input=unsigned.encode(), check=True, capture_output=True)
            claims = json.loads(base64.urlsafe_b64decode(unsigned.split('.')[1] + '=='))
            self.assertEqual(claims, {'iat': 940, 'exp': 1540, 'iss': '42'})


if __name__ == '__main__':
    unittest.main()
