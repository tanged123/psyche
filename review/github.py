"""GitHub access: gh reads as the logged-in user, the App token writes as the bot."""
import base64
import json
import subprocess
import time
import urllib.error
import urllib.request

BOT = 'psyche-review'
THREADS = """query($owner: String!, $name: String!, $number: Int!, $endCursor: String) {
  repository(owner: $owner, name: $name) { pullRequest(number: $number) {
    reviewThreads(first: 50, after: $endCursor) {
      pageInfo { hasNextPage endCursor }
      nodes { isResolved path line comments(first: 100) { nodes {
        databaseId body authorAssociation author { login __typename } } } } } } } }"""


class ReviewError(Exception):
    pass


def gh(*args):
    result = subprocess.run(['gh', *args], capture_output=True, text=True, encoding='utf-8')
    if result.returncode:
        raise ReviewError(f'gh {" ".join(args)} failed: {result.stderr.strip()}')
    return result.stdout


def gh_pages(path):
    return [item for page in json.loads(gh('api', '--paginate', '--slurp', path)) for item in page]


def bot_threads(repo, number):
    """Review threads the bot started."""
    owner, name = repo.split('/')
    pages = json.loads(gh('api', 'graphql', '--paginate', '--slurp', '-f', f'query={THREADS}',
                          '-f', f'owner={owner}', '-f', f'name={name}', '-F', f'number={number}'))
    threads = [thread for page in pages
               for thread in page['data']['repository']['pullRequest']['reviewThreads']['nodes']]
    return [thread for thread in threads if is_bot(thread['comments']['nodes'][0])]


def is_bot(comment):
    author = comment['author'] or {}
    return author.get('__typename') == 'Bot' and author.get('login') == BOT


def app_jwt(app_id, key, now):
    def encode(raw):
        return base64.urlsafe_b64encode(raw).rstrip(b'=')

    claims = {'iat': now - 60, 'exp': now + 540, 'iss': str(app_id)}
    unsigned = b'.'.join(encode(json.dumps(part).encode()) for part in ({'alg': 'RS256', 'typ': 'JWT'}, claims))
    signed = subprocess.run(['openssl', 'dgst', '-sha256', '-sign', str(key)], input=unsigned, capture_output=True)
    if signed.returncode:
        raise ReviewError(f'openssl could not sign with {key}: {signed.stderr.decode().strip()}')
    return (unsigned + b'.' + encode(signed.stdout)).decode()


def call(method, path, token, payload=None):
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
    installation = call('GET', f'repos/{repo}/installation', jwt)['id']
    return call('POST', f'app/installations/{installation}/access_tokens', jwt,
                  {'repositories': [repo.split('/')[1]], 'permissions': {'pull_requests': 'write'}})['token']


def pages(path, token):
    items, page = [], 1
    while True:
        batch = call('GET', f'{path}?per_page=100&page={page}', token)
        items += batch
        if len(batch) < 100:
            return items
        page += 1
