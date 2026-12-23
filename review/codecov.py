"""Changed lines that no test runs, from Codecov's public API."""
import json
import urllib.error
import urllib.request

from github import ReviewError

MISSED = (1, 2)


def compare(repo, number):
    owner, name = repo.split('/')
    request = urllib.request.Request(
        f'https://api.codecov.io/api/v2/github/{owner}/repos/{name}/compare/?pullid={number}',
        headers={'Accept': 'application/json', 'User-Agent': 'psyche-review'})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except urllib.error.URLError as error:
        raise ReviewError(f'Codecov has no readable report for {repo}#{number}: {error}') from error


def patch_coverage(comparison, sha):
    """Return (percent of changed lines run by tests or None, {path: {line: text}} of the ones that aren't)."""
    if comparison['head_commit'] != sha:
        raise ReviewError(f'Codecov reports on {comparison["head_commit"]}, not {sha}')
    missed = {}
    for file in comparison['files']:
        lines = {line['number']['head']: line['value'][1:] for line in file['lines']
                 if line['added'] and line['coverage']['head'] in MISSED}
        if lines:
            missed[file['name']['head']] = lines
    return (comparison['totals']['patch'] or {}).get('coverage'), missed
