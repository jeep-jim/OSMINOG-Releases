#!/usr/bin/env python3
"""Observe fixed public Mouse resources. No publication or acceptance decision."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPOSITORY = 'jeep-jim/OSMINOG-Releases'
BRANCH = 'mouse/read-only-public65-preflight'
WORKFLOW = '.github/workflows/mouse-public65-readonly.yml'
ORIGIN = 'https://mouse.black'
RAW = 'https://raw.githubusercontent.com/' + REPOSITORY + '/main/'
FEEDS = {
    'macos': 'channels/mouse/macos-arm64.json',
    'windows': 'platforms/windows/mouse-x64/latest.json',
    'linux': 'platforms/linux/mouse-x64/latest.json',
    'android': 'channels/mouse/home-android.json',
    'androidTv': 'platforms/android/mouse-tv/latest.json',
}
MAX_API = 8 * 1024**2


def need(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def identity(path):
    raw = path.read_bytes()
    return {'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False) + '\n', encoding='ascii')


def strict_json(raw):
    def pairs(items):
        value = dict(items)
        need(len(value) == len(items), 'Duplicate JSON key')
        return value
    def constant(value):
        raise ValueError('Nonfinite JSON value: ' + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def parse_http(raw):
    match = re.match(rb'HTTP/\S+\s+(\d{3})(?:[^\r\n]*)\r?\n', raw)
    need(match is not None, 'Original gh response lacks an HTTP status line')
    split = re.search(rb'\r?\n\r?\n', raw)
    need(split is not None, 'Original gh response lacks a header boundary')
    head, body = raw[:split.start()], raw[split.end():]
    headers = []
    for line in head.splitlines()[1:]:
        key, separator, value = line.partition(b':')
        need(separator, 'Malformed original gh response header')
        headers.append([key.decode('latin-1'), value.lstrip().decode('latin-1')])
    return int(match.group(1)), headers, body


def child_file_bound():
    # gh writes into ordinary temporary evidence files; bound both streams.
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_API, MAX_API))


def api(output, name, endpoint, records):
    prefix = 'repos/' + REPOSITORY + '/'
    allowed = {prefix + 'git/ref/heads/main'}
    allowed.update(prefix + 'contents/' + path + '?ref=' + endpoint.rsplit('=', 1)[-1]
                   for path in [*FEEDS.values(), 'registry.json'])
    need(endpoint == prefix + 'git/ref/heads/main'
         or re.fullmatch(re.escape(prefix) + r'git/commits/[a-f0-9]{40}', endpoint)
         or re.fullmatch(re.escape(prefix) + r'git/trees/[a-f0-9]{40}\?recursive=1', endpoint)
         or endpoint in allowed and re.fullmatch('[a-f0-9]{40}', endpoint.rsplit('=', 1)[-1]),
         'Unexpected API endpoint')
    record = {'kind': 'github-api', 'method': 'GET', 'endpoint': endpoint,
              'startedAtUTC': now(), 'status': None, 'complete': False}
    records.append(record)
    stdout, stderr = output / (name + '.http'), output / (name + '.stderr')
    try:
        with stdout.open('xb') as out, stderr.open('xb') as err:
            result = subprocess.run(['gh', 'api', '--method', 'GET', '--include',
                '-H', 'Accept: application/vnd.github+json', '-H', 'X-GitHub-Api-Version: 2022-11-28',
                endpoint], stdout=out, stderr=err, check=False, timeout=45, preexec_fn=child_file_bound)
        record['returncode'] = result.returncode
        raw = stdout.read_bytes()
        need(len(raw) < MAX_API, 'API response reached byte bound')
        status, headers, body = parse_http(raw)
        record.update(status=status, headers=headers)
        (output / (name + '.json')).write_bytes(body)
        need(result.returncode == 0 and status == 200, 'API GET did not return HTTP 200')
        value = strict_json(body)
        record['complete'] = True
        return value
    except Exception as error:
        record['error'] = type(error).__name__ + ': ' + str(error)[:600]
        raise
    finally:
        record['completedAtUTC'] = now()
        for key, path in [('rawResponse', stdout), ('stderr', stderr)]:
            if path.is_file():
                record[key] = {'file': path.name, **identity(path)}
        write(output / 'request-records.json', records)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def public(output, name, url, maximum, records):
    allowed = {ORIGIN + path for path in ('/', '/ru/', '/en/', '/downloads.json', '/downloads-current.js')}
    allowed.update(RAW + path for path in FEEDS.values())
    need(url in allowed, 'Unexpected public endpoint')
    sent = {'User-Agent': 'Mouse-readonly-public-observation/1.0',
            'Cache-Control': 'no-cache', 'Pragma': 'no-cache', 'Accept-Encoding': 'identity'}
    record = {'kind': 'anonymous-public', 'method': 'GET', 'url': url,
              'requestHeaders': sent, 'authorizationHeaderSent': False,
              'startedAtUTC': now(), 'status': None, 'complete': False}
    records.append(record)
    path, response = output / name, None
    started = time.monotonic()
    try:
        try:
            response = urllib.request.build_opener(NoRedirect()).open(
                urllib.request.Request(url, headers=sent), timeout=20)
        except urllib.error.HTTPError as error:
            response = error  # Preserve an actual non-200/redirect body without following it.
        record.update(status=response.status, responseUrl=response.geturl(),
                      headers=list(response.headers.raw_items()))
        received = 0
        with path.open('xb') as destination:
            while True:
                need(time.monotonic() - started < 45, 'Public response exceeded time bound')
                block = response.read1(min(65536, maximum - received + 1))
                if not block:
                    break
                destination.write(block)
                received += len(block)
                need(received <= maximum, 'Public response exceeded byte bound')
        need(response.status == 200 and response.geturl() == url, 'Public GET was not same-URL HTTP 200')
        record['complete'] = True
    except Exception as error:
        record['error'] = type(error).__name__ + ': ' + str(error)[:600]
    finally:
        if response is not None:
            response.close()
        record['completedAtUTC'] = now()
        record['elapsedMs'] = round((time.monotonic() - started) * 1000, 3)
        if path.is_file():
            record['body'] = {'file': path.name, **identity(path)}
        write(output / 'request-records.json', records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    need(os.environ.get('GITHUB_REPOSITORY') == REPOSITORY
         and os.environ.get('GITHUB_REF') == 'refs/heads/' + BRANCH
         and os.environ.get('GITHUB_WORKFLOW_REF') == REPOSITORY + '/' + WORKFLOW + '@refs/heads/' + BRANCH
         and os.environ.get('GITHUB_EVENT_NAME') == 'push'
         and re.fullmatch('[a-f0-9]{40}', os.environ.get('GITHUB_SHA', '')), 'Exact isolated observation workflow required')
    args.output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[1]
    result = {'schema': 1, 'purpose': 'read-only-current-public-evidence',
              'acceptanceVerified': False, 'publicationTriggered': False, 'collectionComplete': False,
              'startedAtUTC': now(), 'records': [], 'errors': [],
              'execution': {key: os.environ.get(key) for key in (
                  'GITHUB_REPOSITORY', 'GITHUB_REF', 'GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_WORKFLOW_REF')},
              'sourceFiles': {name: identity(root / name) for name in (WORKFLOW, 'tools/mouse-public65-readonly.py')}}
    try:
        prefix = 'repos/' + REPOSITORY + '/'
        try:
            first = api(args.output, 'main-ref-before', prefix + 'git/ref/heads/main', result['records'])
            commit = first.get('object', {}).get('sha')
            need(first.get('ref') == 'refs/heads/main' and first.get('object', {}).get('type') == 'commit'
                 and isinstance(commit, str) and re.fullmatch('[a-f0-9]{40}', commit), 'Malformed main identity')
            data = api(args.output, 'main-commit', prefix + 'git/commits/' + commit, result['records'])
            tree = data.get('tree', {}).get('sha')
            need(data.get('sha') == commit and isinstance(tree, str) and re.fullmatch('[a-f0-9]{40}', tree), 'Malformed tree identity')
            data = api(args.output, 'main-tree', prefix + 'git/trees/' + tree + '?recursive=1', result['records'])
            need(data.get('sha') == tree and data.get('truncated') is False, 'Complete main tree required')
            result['registryCommit'] = commit
            for kind, path in [*FEEDS.items(), ('registry', 'registry.json')]:
                try:
                    value = api(args.output, 'contents-' + kind, prefix + 'contents/' + path + '?ref=' + commit, result['records'])
                    need(value.get('type') == 'file' and value.get('path') == path and value.get('encoding') == 'base64', 'Original Contents wrapper required')
                except Exception as error:
                    result['errors'].append(str(error)[:600])
        except Exception as error:
            result['errors'].append(str(error)[:600])
        public(args.output, 'downloads-before.json', ORIGIN + '/downloads.json', 65536, result['records'])
        public(args.output, 'downloads-current.js', ORIGIN + '/downloads-current.js', 65536, result['records'])
        for name, path in (('root.html', '/'), ('ru.html', '/ru/'), ('en.html', '/en/')):
            public(args.output, name, ORIGIN + path, 2 * 1024**2, result['records'])
        for kind, path in FEEDS.items():
            public(args.output, 'public-feed-' + kind + '.json', RAW + path, 65536, result['records'])
        public(args.output, 'downloads-after.json', ORIGIN + '/downloads.json', 65536, result['records'])
        public(args.output, 'downloads-current-after.js', ORIGIN + '/downloads-current.js', 65536, result['records'])
        try:
            last = api(args.output, 'main-ref-after', prefix + 'git/ref/heads/main', result['records'])
            result['registryUnchangedDuringObservation'] = isinstance(result.get('registryCommit'), str) and last.get('object', {}).get('sha') == result['registryCommit']
        except Exception as error:
            result['errors'].append(str(error)[:600])
        result['collectionComplete'] = not result['errors'] and all(row['complete'] for row in result['records'])
    finally:
        result['completedAtUTC'] = now()
        result['files'] = {path.name: identity(path) for path in sorted(args.output.iterdir()) if path.is_file()}
        write(args.output / 'observation.json', result)
        print(json.dumps({'collectionComplete': result['collectionComplete'], 'acceptanceVerified': False,
                          'records': len(result['records']), 'output': str(args.output / 'observation.json')}))
    return 0 if result['collectionComplete'] else 1


if __name__ == '__main__':
    sys.exit(main())
