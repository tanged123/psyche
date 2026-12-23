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

import review

PATCH = '@@ -1,3 +1,4 @@\n one\n-two\n+TWO\n+three\n four\n@@ -20 +21,2 @@ def f():\n last\n+new\n\\ No newline at end of file'
PULL = {'state': 'open', 'draft': False, 'head': {'repo': {'full_name': 'tanged123/demo'}}}
FINDING = {'path': 'a.py', 'line': 2, 'severity': 'bug', 'title': 'T', 'failure': 'F', 'fix': 'X',
           'verdict': 'confirmed'}
PACKET = {'repo': 'tanged123/demo', 'number': 7, 'sha': 'abc', 'skipped': {}, 'lines': {'a.py': [1, 2, 3]}}

WALKTHROUGH = {'summary': 'S', 'changes': [{'title': 'Group', 'files': ['a.py'], 'summary': 'Why'}], 'diagram': None}
STEPS = [{'from': 'Client', 'to': 'Server', 'label': 'ask'}, {'from': 'Server', 'to': 'Client', 'label': 'tell', 'reply': True}]


def changed(name, patch='x', status='modified', changes=1):
    return {'filename': name, 'patch': patch, 'status': status, 'changes': changes}


class ReviewTests(unittest.TestCase):
    def test_only_open_same_repo_pulls_of_own_accounts_are_fetched(self):
        review.check_reviewable('tanged123/demo', PULL)
        cases = [('stranger/demo', {}, 'not owned'), ('tanged123/demo', {'head': {'repo': {'full_name': 'x/demo'}}}, 'fork'),
                 ('tanged123/demo', {'head': {'repo': None}}, 'fork'), ('tanged123/demo', {'draft': True}, 'draft'),
                 ('tanged123/demo', {'state': 'closed'}, 'not open')]
        for repo, change, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(review.ReviewError, message):
                review.check_reviewable(repo, {**PULL, **change})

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

    def test_confirmed_goes_inline_and_unproven_is_folded(self):
        body = review.build_review(PACKET, [FINDING, {**FINDING, 'title': 'Maybe', 'verdict': 'unproven'}], WALKTHROUGH)
        self.assertEqual([comment['line'] for comment in body['comments']], [2])
        self.assertIn('Maybe', body['body'])
        self.assertEqual((body['event'], body['commit_id']), ('COMMENT', 'abc'))
        self.assertIn('no confirmed problems', review.build_review(PACKET, [], WALKTHROUGH)['body'])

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
        table = review.render_walkthrough({**WALKTHROUGH, 'changes': [group]})
        self.assertTrue(table[-1].startswith('| **a\\|b**<br>'))
        self.assertTrue(table[-1].endswith('`5.py`, 2 more | one two |'))
        self.assertEqual(review.code('a` [x](https://example.org) `b'), '`` a` [x](https://example.org) `b ``')
        steps = [{'from': 'A"]', 'to': 'B', 'label': 'x; y\n```'}, STEPS[0]]
        for kind in ('sequence', 'flow'):
            source = '\n'.join(review.mermaid({'kind': kind, 'steps': steps})[1:-1])
            self.assertNotIn('`', source)
            self.assertIn('x#59; y #96;#96;#96;', source)
            self.assertIn('A#34;]', source)

    def test_a_commit_is_reviewed_once(self):
        with tempfile.TemporaryDirectory() as temp:
            packet = Path(temp)
            (packet / 'src').mkdir()
            (packet / 'packet.json').write_text(json.dumps(PACKET), encoding='utf-8')
            (packet / 'findings.json').write_text(json.dumps([FINDING]), encoding='utf-8')
            (packet / 'walkthrough.json').write_text(json.dumps(WALKTHROUGH), encoding='utf-8')
            reviews, posted = [], []

            def github(method, path, token, payload=None):
                if method == 'GET':
                    return copy.deepcopy(reviews)
                posted.append(path)
                reviews.append({'body': payload['body']})
                return {'html_url': 'https://example.test'}

            with mock.patch.object(review, 'github', github), mock.patch.object(review, 'installation_token', return_value='t'):
                with contextlib.redirect_stdout(io.StringIO()):
                    review.post(packet, packet, dry_run=False)
                self.assertFalse((packet / 'src').exists())
                with self.assertRaisesRegex(review.ReviewError, 'already has a review'):
                    review.post(packet, packet, dry_run=False)
            self.assertEqual(posted, ['repos/tanged123/demo/pulls/7/reviews'])

    @unittest.skipUnless(shutil.which('openssl'), 'needs openssl')
    def test_app_token_is_signed_with_the_key(self):
        with tempfile.TemporaryDirectory() as temp:
            key, public, signature = (Path(temp) / name for name in ('key.pem', 'public.pem', 'signature'))
            subprocess.run(['openssl', 'genrsa', '-out', str(key), '2048'], check=True, capture_output=True)
            subprocess.run(['openssl', 'rsa', '-in', str(key), '-pubout', '-out', str(public)], check=True, capture_output=True)
            unsigned, _, encoded = review.app_jwt(42, key, 1000).rpartition('.')
            signature.write_bytes(base64.urlsafe_b64decode(encoded + '=='))
            subprocess.run(['openssl', 'dgst', '-sha256', '-verify', str(public), '-signature', str(signature)],
                           input=unsigned.encode(), check=True, capture_output=True)
            claims = json.loads(base64.urlsafe_b64decode(unsigned.split('.')[1] + '=='))
            self.assertEqual(claims, {'iat': 940, 'exp': 1540, 'iss': '42'})


if __name__ == '__main__':
    unittest.main()
