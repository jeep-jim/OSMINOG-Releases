#!/usr/bin/env python3
"""Independently observe desktop56 feeds and complete same-origin website packages."""
import argparse
import hashlib
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import time
import urllib.request


spec = importlib.util.spec_from_file_location('desktop56', Path(__file__).with_name('mouse656-desktop-publish.py'))
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)
require, read, write = publisher.require, publisher.read, publisher.write
ORIGIN = 'https://mouse.black'
RAW = 'https://raw.githubusercontent.com/' + publisher.RELEASE_REPO + '/main/'


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('Same-origin public delivery must not redirect')


def request(url, *, headers=None, method='GET'):
    require(url.startswith((ORIGIN + '/', RAW)), 'Unexpected independent verification endpoint')
    return urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(url, method=method, headers={
        'User-Agent': 'Mouse56-independent-public-verifier', 'Cache-Control': 'no-cache', **(headers or {})}), timeout=40)


def get_small(url, limit=65536, cache_control=False):
    with request(url) as response:
        require(response.status == 200 and response.geturl() == url, 'Public metadata request failed')
        if cache_control:
            require('no-cache' in response.headers.get('Cache-Control', ''), 'Public catalog cache policy changed')
        data = response.read(limit + 1)
        require(len(data) <= limit, 'Public metadata is oversized')
        return data


def validate_receipt(receipt, source, run, attempt):
    require(receipt.get('schema') == 1 and receipt.get('version') == publisher.VERSION and receipt.get('pass') is True
            and receipt.get('publisher') == source and receipt.get('publisherRun') == run
            and receipt.get('publisherAttempt') == attempt, 'Publication receipt identity differs')
    require(receipt.get('channelsActivated') is True and receipt.get('freshPublisherInstallVerified') is True
            and receipt.get('protectedFeedsAndPredecessorsPreserved') is True
            and receipt.get('physicalPhoneVerified') is False and receipt.get('fullAcceptance') is False,
            'Successful native and channel publication required')
    require(set(receipt.get('releases', {})) == {'macos', 'windows'}
            and set(receipt.get('feedIntent', {}).get('feeds', {})) == {'macos', 'windows'}, 'Both releases and feeds required')


def expected_catalog(receipt, unchanged):
    expected = {}
    for kind, definition in publisher.KINDS.items():
        feed = receipt['feedIntent']['feeds'][kind]
        package = receipt['pin']['files'][kind][definition['package']]
        require(feed['version'] == publisher.VERSION and feed['size'] == package['size']
                and feed['digest'] == 'sha256:' + package['sha256'], 'Activated feed differs from reviewed package')
        expected[kind] = {'platform': kind, 'version': publisher.VERSION, 'filename': definition['package'],
                          'url': '/downloads/' + definition['package'], **package}
    for kind, feed in unchanged.items():
        name = feed['url'].rsplit('/', 1)[-1]
        expected[kind] = {'platform': kind, 'version': feed['version'], 'filename': name,
                          'url': '/downloads/' + name, 'size': feed['size'], 'sha256': feed['digest'].removeprefix('sha256:')}
    return expected


def validate_catalog(data, expected):
    require(isinstance(data, dict) and set(data) == {'schema', 'version', 'files', 'android'}
            and data['schema'] == 1 and data['version'] == publisher.VERSION, 'Public catalog schema/version differs')
    require(isinstance(data['files'], list) and len(data['files']) == 3, 'Three desktop records required')
    items = data['files'] + [data['android']]
    require(all(isinstance(item, dict) for item in items), 'Public installer record malformed')
    mapped = {item.get('platform'): item for item in items}
    require(len(mapped) == 4 and mapped == expected, 'Public catalog did not activate exact56 or changed Android/Linux')


class Anchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = {}

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'a' and values.get('data-platform') in ('macos', 'windows'):
            key = values['data-platform']
            require(key not in self.links, 'Duplicate desktop download anchor')
            self.links[key] = values.get('href')


def full_package(item):
    url = ORIGIN + item['url']
    with request(url, method='HEAD') as response:
        require(response.status == 200 and int(response.headers.get('Content-Length', -1)) == item['size'], 'Installer HEAD differs')
    digest, size, first = hashlib.sha256(), 0, b''
    started = time.monotonic()
    with request(url) as response:
        require(response.status == 200 and int(response.headers.get('Content-Length', -1)) == item['size'], 'Installer GET length differs')
        while True:
            require(time.monotonic() - started < 900, 'Installer stream exceeded deadline')
            block = response.read1(1024 * 1024)
            if not block:
                break
            if len(first) < 1024:
                first += block[:1024 - len(first)]
            size += len(block)
            require(size <= item['size'], 'Installer stream is oversized')
            digest.update(block)
    require(size == item['size'] and digest.hexdigest() == item['sha256'], 'Complete website package hash differs')
    with request(url, headers={'Range': 'bytes=0-1023'}) as response:
        require(response.status == 206 and response.headers.get('Content-Range') == f'bytes 0-1023/{size}'
                and response.read(1025) == first, 'Range response differs from complete package')
    return {'url': url, 'size': size, 'sha256': digest.hexdigest(), 'anonymousFullGet': True,
            'sameOriginNoRedirect': True, 'headVerified': True, 'rangeVerified': True,
            'elapsedSeconds': round(time.monotonic() - started, 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--publisher', required=True)
    parser.add_argument('--run', type=int, required=True)
    parser.add_argument('--attempt', type=int, required=True)
    args = parser.parse_args()
    receipt = read(args.receipt)
    validate_receipt(receipt, args.publisher, args.run, args.attempt)
    args.output.mkdir(parents=True, exist_ok=False)
    result = {'schema': 1, 'version': publisher.VERSION, 'publisher': args.publisher,
              'publisherRun': args.run, 'publisherAttempt': args.attempt,
              'receiptSHA256': publisher.sha(args.receipt), 'pass': False, 'attempts': []}
    record = lambda: write(args.output / 'public-downloads.json', result)
    record()
    try:
        unchanged = {}
        for kind, path in (('linux', 'platforms/linux/mouse-x64/latest.json'), ('android', 'channels/mouse/home-android.json')):
            raw = get_small(RAW + path + '?mouse56=' + args.publisher)
            blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            require(blob == receipt['registryBefore']['blobs'][path] == receipt['registryAfter']['blobs'][path], 'Preserved public feed differs')
            unchanged[kind] = json.loads(raw)
        expected = expected_catalog(receipt, unchanged)
        deadline = time.monotonic() + 900
        while True:
            try:
                for kind, definition in publisher.KINDS.items():
                    raw = get_small(RAW + definition['feed'] + '?mouse56=' + args.publisher)
                    require(json.loads(raw) == receipt['feedIntent']['feeds'][kind], 'Public desktop feed is not56 yet')
                    (args.output / (kind + '-feed.json')).write_bytes(raw)
                raw = get_small(ORIGIN + '/downloads.json', cache_control=True)
                validate_catalog(json.loads(raw), expected)
                (args.output / 'downloads.json').write_bytes(raw)
                break
            except (OSError, ValueError) as error:
                result['attempts'].append({'error': str(error)})
                record()
                require(time.monotonic() < deadline, 'Official website did not activate exact desktop56 before deadline')
                time.sleep(30)
        html = get_small(ORIGIN + '/ru/', limit=2 * 1024**2)
        anchors = Anchors()
        anchors.feed(html.decode('utf-8'))
        require(anchors.links == {key: expected[key]['url'] for key in ('macos', 'windows')}, 'Visible website links do not match catalog')
        (args.output / 'ru.html').write_bytes(html)
        result['websiteInstallers'] = {}
        for kind in ('macos', 'windows'):
            result['websiteInstallers'][kind] = full_package(expected[kind])
            record()
        result.update({'pass': True, 'bothPublicFeedsVerified': True, 'catalogVerified': True,
                       'visibleLinksVerified': True, 'androidAndLinuxPreserved': True})
        record()
        print(json.dumps(result, indent=2))
    except BaseException as error:
        result['error'] = str(error)
        record()
        raise


if __name__ == '__main__':
    main()
