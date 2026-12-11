#!/usr/bin/env python3
"""Verify the selected desktop66 publication and preserve every other platform."""
import argparse
import hashlib
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import re
import time
import urllib.request


spec = importlib.util.spec_from_file_location('desktop66', Path(__file__).with_name('mouse666-macos-publish.py'))
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)
require, read, write = publisher.require, publisher.read, publisher.write
ORIGIN = 'https://mouse.black'
RAW = 'https://raw.githubusercontent.com/' + publisher.RELEASE_REPO + '/main/'
PRESERVED = {'windows': 'platforms/windows/mouse-x64/latest.json',
             'linux': 'platforms/linux/mouse-x64/latest.json',
             'android': 'channels/mouse/home-android.json', 'androidTv': publisher.TV_FEED}


class OptionalCatalogError(ValueError):
    pass


def optional_require(condition, message):
    if not condition:
        raise OptionalCatalogError(message)


def optional_downloads(catalog):
    optional_require(isinstance(catalog, dict) and {'schema', 'version', 'files'} <= set(catalog)
            <= {'schema', 'version', 'files', 'android', 'androidTv'}, 'Unknown public catalog fields')
    if 'androidTv' not in catalog:
        return {}
    item = catalog['androidTv']
    optional_require(isinstance(item, dict) and set(item) == {'platform', 'version', 'filename', 'url', 'size', 'sha256'},
            'Closed optional Android TV record required')
    version = item['version']
    optional_require(isinstance(version, str) and len(version) <= 64
            and re.fullmatch(r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)', version)
            and all(int(part) <= 9007199254740991 for part in version.split('.')), 'Invalid optional Android TV version')
    filename = 'Mouse-TV-' + version + '-Android.apk'
    optional_require(item['platform'] == 'androidTv' and item['filename'] == filename and item['url'] == '/downloads/' + filename
            and type(item['size']) is int and 0 < item['size'] <= 512 * 1024 * 1024
            and isinstance(item['sha256'], str) and re.fullmatch('[0-9a-f]{64}', item['sha256']),
            'Invalid optional Android TV download identity')
    return {'androidTv': item}


def preserve_optional(before, after):
    optional_require(all(after.get(key) == value for key, value in before.items()),
            'Previously observed optional download disappeared or changed')
    return after


def validate_television_catalog(catalog, feed):
    """Mouse66 does not publish TV: both its unchanged feed and visible record stay exact."""
    optional_require(isinstance(feed, dict) and feed.get('version') == publisher.TV_DOWNLOAD['version']
            and feed.get('url', '').rsplit('/', 1)[-1] == publisher.TV_DOWNLOAD['filename']
            and feed.get('size') == publisher.TV_DOWNLOAD['size']
            and feed.get('digest') == 'sha256:' + publisher.TV_DOWNLOAD['sha256'],
            'Preserved Mouse TV 1.0.1 feed differs')
    optional_require(optional_downloads(catalog) == {'androidTv': publisher.TV_DOWNLOAD},
            'Published Mouse TV 1.0.1 download must remain visible and unchanged')


def compare_catalog(before, after):
    previous, current = optional_downloads(before), optional_downloads(after)
    require({key: value for key, value in before.items() if key != 'androidTv'} ==
            {key: value for key, value in after.items() if key != 'androidTv'}, 'Mandatory public catalog changed')
    preserve_optional(previous, current)
    return after


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('Same-origin public delivery must not redirect')


def request(url, *, headers=None, method='GET'):
    require(url.startswith((ORIGIN + '/', RAW)), 'Unexpected independent verification endpoint')
    return urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(url, method=method, headers={
        'User-Agent': 'Mouse66-independent-public-verifier', 'Cache-Control': 'no-cache', **(headers or {})}), timeout=40)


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
            and receipt.get('ownerContinuityVerified') is True and receipt.get('actual65UpgradeVerified') is True
            and receipt.get('actualSignedIn65UpgradeVerified') is True and receipt.get('macosOnlyPublication') is True
            and receipt.get('mouseTvPreserved') is True
            and receipt.get('physicalPhoneVerified') is False and receipt.get('fullAcceptance') is False,
            'Successful native and channel publication required')
    kinds = publisher.scoped_kinds(receipt.get('pin', {}))
    require(receipt.get('scope') == receipt['pin']['scope']
            and set(receipt.get('releases', {})) == set(kinds)
            and set(receipt.get('feedIntent', {}).get('feeds', {})) == set(kinds), 'Selected release and feed required')
    publisher.check_registry_change(receipt['registryBefore'], receipt['registryAfter'],
                                    receipt['feedIntent']['blobs'], receipt['scope'])
    protected = receipt['pin'].get('protectedFeeds')
    require(isinstance(protected, dict) and set(protected) == set(PRESERVED.values()) | {'registry.json'}
            and all(isinstance(blob, str) and re.fullmatch('[0-9a-f]{40}', blob)
                    and blob == receipt['registryBefore']['blobs'].get(path) == receipt['registryAfter']['blobs'].get(path)
                    for path, blob in protected.items()), 'Protected platform or registry blob changed')
    require(protected[publisher.TV_FEED] == publisher.TV_FEED_BLOB, 'Mouse TV feed identity differs')


def check_windows(feed, pin):
    expected_publisher = pin.get('windowsPublisher')
    require(isinstance(expected_publisher, str) and re.fullmatch('[0-9a-f]{40}', expected_publisher)
            and feed.get('publisher') == expected_publisher and feed.get('version') == '6.0.65'
            and feed.get('platform') == 'win32' and feed.get('arch') == 'x64'
            and feed.get('freshPublisherInstallVerified') is True
            and feed.get('url') == 'https://github.com/' + publisher.RELEASE_REPO +
                '/releases/download/mouse-windows-v6.0.65-x64/Mouse-Browser-6.0.65-Windows-x64.exe',
            'Published Windows 6.0.65 installation or publisher differs')


def expected_catalog(receipt, unchanged):
    expected = {}
    for kind, definition in publisher.scoped_kinds(receipt['pin']).items():
        feed = receipt['feedIntent']['feeds'][kind]
        package = receipt['pin']['files'][kind][definition['package']]
        require(feed['version'] == publisher.VERSION and feed['size'] == package['size']
                and feed['digest'] == 'sha256:' + package['sha256'], 'Activated feed differs from reviewed package')
        expected[kind] = {'platform': kind, 'version': publisher.VERSION, 'filename': definition['package'],
                          'url': '/downloads/' + definition['package'], **package}
    for kind, feed in unchanged.items():
        if kind == 'androidTv':
            continue
        name = feed['url'].rsplit('/', 1)[-1]
        expected[kind] = {'platform': kind, 'version': feed['version'], 'filename': name,
                          'url': '/downloads/' + name, 'size': feed['size'], 'sha256': feed['digest'].removeprefix('sha256:')}
    return expected


def validate_catalog(data, expected):
    optional_downloads(data)
    require({'schema', 'version', 'files', 'android'} <= set(data)
            and data['schema'] == 1 and data['version'] == publisher.VERSION, 'Public catalog schema/version differs')
    require(isinstance(data['files'], list) and len(data['files']) == 3, 'Three desktop records required')
    items = data['files'] + [data['android']]
    require(all(isinstance(item, dict) for item in items), 'Public installer record malformed')
    mapped = {item.get('platform'): item for item in items}
    require(len(mapped) == 4 and mapped == expected, 'Public catalog did not activate exact Mac66 or changed another platform')


class Anchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = {}
        self.labels = {}
        self.html = {}
        self.label = None

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'html':
            self.html = values
        if tag == 'a' and 'data-platform' in values and 'download' in values.get('class', '').split():
            key = values['data-platform']
            require(key not in self.links, 'Duplicate desktop download anchor')
            self.links[key] = values
        if tag == 'span' and 'data-download-version' in values:
            key = values['data-download-version']
            require(key not in self.labels, 'Duplicate public version label')
            self.labels[key] = ''
            self.label = key

    def handle_data(self, data):
        if self.label is not None:
            self.labels[self.label] += data

    def handle_endtag(self, tag):
        if tag == 'span':
            self.label = None


def validate_page(raw, expected, path):
    require(not re.search(rb'github(?:usercontent)?\.com', raw, re.I), 'Public page exposes an upstream host')
    anchors = Anchors()
    anchors.feed(raw.decode('utf-8'))
    # The current localized HTML has three desktop cards. Android is delivered
    # by the separately preserved catalog record and its own existing UI.
    expected = {kind: item for kind, item in expected.items() if kind != 'android'}
    require(set(anchors.links) == set(expected) == set(anchors.labels), 'Public download links/versions are incomplete')
    for kind, item in expected.items():
        require(anchors.links[kind].get('href') == item['url']
                and anchors.links[kind].get('download') == item['filename']
                and anchors.labels[kind].strip() == 'v' + item['version'], 'Visible website download differs: ' + path + ' ' + kind)
    if path in ('/ru/', '/en/'):
        require(anchors.html.get('lang') == path.strip('/'), 'Localized page language differs')


def validate_script(raw, catalog):
    match = re.fullmatch(rb'\s*window\.MOUSE_DOWNLOADS_CURRENT\s*=\s*(\{.*\})\s*;\s*', raw, re.S)
    require(match is not None, 'Download script differs from public catalog')
    return compare_catalog(catalog, json.loads(match.group(1)))


def read_script_catalog(raw, catalog):
    observed = validate_script(raw, catalog)
    if observed != catalog:
        # A separately published optional channel may appear between metadata reads.
        # Confirm it in the catalog before accepting the new script snapshot.
        require(json.loads(get_small(ORIGIN + '/downloads.json', cache_control=True)) == observed,
                'Optional download script addition is not confirmed by the catalog')
    return observed


def verify_feeds(receipt, publisher_sha, output, suffix):
    observed = {}
    paths = {kind: definition['feed'] for kind, definition in publisher.KINDS.items()}
    paths.update(PRESERVED)
    selected = publisher.scoped_kinds(receipt['pin'])
    for kind, path in paths.items():
        raw = get_small(RAW + path + '?mouse66=' + publisher_sha)
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        require(blob == receipt['registryAfter']['blobs'][path], 'Current public feed differs from activated registry: ' + kind)
        observed[kind] = json.loads(raw)
        if kind in selected:
            require(observed[kind] == receipt['feedIntent']['feeds'][kind], 'Current public desktop feed differs: ' + kind)
        else:
            require(blob == receipt['registryBefore']['blobs'][path], 'Preserved public feed differs: ' + kind)
        (output / (kind + '-feed-' + suffix + '.json')).write_bytes(raw)
    return observed


def full_package(item):
    url = ORIGIN + item['url']
    with request(url, method='HEAD') as response:
        require(response.status == 200 and int(response.headers.get('Content-Length', -1)) == item['size'], 'Installer HEAD differs')
        require(response.headers.get('Content-Disposition', '').split(';')[0].strip().lower() == 'attachment', 'Installer is not served as a download')
    digest, size, first = hashlib.sha256(), 0, b''
    started = time.monotonic()
    with request(url) as response:
        require(response.status == 200 and int(response.headers.get('Content-Length', -1)) == item['size'], 'Installer GET length differs')
        require(response.headers.get('Content-Disposition', '').split(';')[0].strip().lower() == 'attachment', 'Installer GET is not an attachment')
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
    selected = publisher.scoped_kinds(receipt['pin'])
    result = {'schema': 1, 'version': publisher.VERSION, 'scope': receipt['scope'],
              'publishedPlatforms': list(selected), 'publisher': args.publisher,
              'publisherRun': args.run, 'publisherAttempt': args.attempt,
              'receiptSHA256': publisher.sha(args.receipt), 'pass': False, 'attempts': []}
    record = lambda: write(args.output / 'public-downloads.json', result)
    record()
    try:
        unchanged = {}
        preserved = {kind: definition['feed'] for kind, definition in publisher.KINDS.items() if kind not in selected}
        preserved.update(PRESERVED)
        for kind, path in preserved.items():
            raw = get_small(RAW + path + '?mouse66=' + args.publisher)
            blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            require(blob == receipt['registryBefore']['blobs'][path] == receipt['registryAfter']['blobs'][path], 'Preserved public feed differs')
            unchanged[kind] = json.loads(raw)
        check_windows(unchanged['windows'], receipt['pin'])
        expected = expected_catalog(receipt, unchanged)
        initial_catalog = json.loads(get_small(ORIGIN + '/downloads.json', cache_control=True))
        validate_television_catalog(initial_catalog, unchanged['androidTv'])
        optional_seen = optional_downloads(initial_catalog)
        result['optionalDownloadsBefore'] = optional_seen
        deadline = time.monotonic() + 900
        while True:
            try:
                for kind, definition in selected.items():
                    raw = get_small(RAW + definition['feed'] + '?mouse66=' + args.publisher)
                    require(json.loads(raw) == receipt['feedIntent']['feeds'][kind], 'Public desktop feed has not activated 6.0.66 yet')
                    (args.output / (kind + '-feed.json')).write_bytes(raw)
                raw = get_small(ORIGIN + '/downloads.json', cache_control=True)
                current_catalog = json.loads(raw)
                validate_television_catalog(current_catalog, unchanged['androidTv'])
                optional_seen = preserve_optional(optional_seen, optional_downloads(current_catalog))
                validate_catalog(current_catalog, expected)
                (args.output / 'downloads.json').write_bytes(raw)
                break
            except (OSError, ValueError) as error:
                if isinstance(error, OptionalCatalogError):
                    raise
                result['attempts'].append({'error': str(error)})
                record()
                require(time.monotonic() < deadline, 'Official website did not activate exact desktop66 before deadline')
                time.sleep(30)
        catalog = json.loads(raw)
        before_feeds = verify_feeds(receipt, args.publisher, args.output, 'before')
        result['pages'] = []
        for path in ('/', '/ru/', '/en/'):
            html = get_small(ORIGIN + path, limit=2 * 1024**2)
            validate_page(html, expected, path)
            name = (path.strip('/') or 'root') + '.html'
            (args.output / name).write_bytes(html)
            result['pages'].append({'url': ORIGIN + path, 'sha256': hashlib.sha256(html).hexdigest(), 'visibleDownloadsVerified': True})
        script = get_small(ORIGIN + '/downloads-current.js')
        catalog = read_script_catalog(script, catalog)
        validate_television_catalog(catalog, unchanged['androidTv'])
        (args.output / 'downloads-current.js').write_bytes(script)
        result['websiteInstallers'] = {}
        for kind in selected:
            result['websiteInstallers'][kind] = full_package(expected[kind])
            record()
        after_catalog = get_small(ORIGIN + '/downloads.json', cache_control=True)
        validate_catalog(json.loads(after_catalog), expected)
        validate_television_catalog(json.loads(after_catalog), unchanged['androidTv'])
        catalog = compare_catalog(catalog, json.loads(after_catalog))
        (args.output / 'downloads-after.json').write_bytes(after_catalog)
        require(verify_feeds(receipt, args.publisher, args.output, 'after') == before_feeds, 'Public feeds changed during installer downloads')
        after_script = get_small(ORIGIN + '/downloads-current.js')
        catalog = read_script_catalog(after_script, catalog)
        validate_television_catalog(catalog, unchanged['androidTv'])
        (args.output / 'downloads-current-after.js').write_bytes(after_script)
        result['optionalDownloadsAfter'] = optional_downloads(catalog)
        result['optionalMetadataPreserved'] = True
        result['optionalInstallerRequests'] = 0
        result.update({'pass': True, 'publicFeedsVerified': True, 'catalogVerified': True,
                       'visibleLinksVerified': True, 'downloadScriptVerified': True,
                       'selectedInstallersVerified': True, 'metadataRecheckedAfterFullDownloads': True,
                       'otherPlatformsPreserved': True, 'androidTvPreserved': True,
                       'preservedAndroidTvFeedBlob': publisher.TV_FEED_BLOB})
        record()
        print(json.dumps({'pass': True, 'version': publisher.VERSION, 'publishedPlatforms': list(selected),
                          'androidTvPreserved': True, 'receipt': str(args.output / 'public-downloads.json')}))
    except BaseException as error:
        result['error'] = str(error)
        record()
        raise


if __name__ == '__main__':
    main()
