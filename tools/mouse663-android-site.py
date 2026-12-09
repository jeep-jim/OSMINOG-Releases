#!/usr/bin/env python3
"""Independently verify Mouse Home website delivery after successful publication.

Read-only and anonymous: bounded metadata polling, then one APK GET from Mouse.
The successful signed-release job's immutable artifact supplies the original
publisher attempt, exact pin, and verification.json; rerunning this job never
signs, uploads, changes feeds, or downloads a desktop installer.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SPEC = importlib.util.spec_from_file_location('mouse60_publisher_for_site', Path(__file__).with_name('mouse663-android-publish.py'))
PUBLISHER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PUBLISHER)
ORIGIN = 'https://mouse.black'
VERSION, APK, TAG, SIGNER = PUBLISHER.VERSION, PUBLISHER.APK, PUBLISHER.TAG, PUBLISHER.SIGNER
REPO, FEED = PUBLISHER.RELEASE_REPO, PUBLISHER.FEED
PUBLIC_PATH = '/downloads/' + APK
PUBLIC_URL = ORIGIN + PUBLIC_PATH
UPSTREAM = f'https://github.com/{REPO}/releases/download/{TAG}/'
FEED_URL = f'https://raw.githubusercontent.com/{REPO}/main/{FEED}'
RELEASE_URL = f'https://api.github.com/repos/{REPO}/releases/tags/{TAG}'
TAG_URL = f'https://api.github.com/repos/{REPO}/git/ref/tags/{TAG}'
VERSION_RE = r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)'
SUFFIXES = {'macos': 'mac-arm64.dmg', 'windows': 'Windows-x64.exe', 'linux': 'Linux-x64.AppImage'}
DESKTOP_FEEDS = {
    'macos': ('channels/mouse/macos-arm64.json', 'darwin', 'arm64', 'quadro-macos-v{}-arm64'),
    'windows': ('platforms/windows/mouse-x64/latest.json', 'win32', 'x64', 'mouse-windows-v{}-x64'),
    'linux': ('platforms/linux/mouse-x64/latest.json', 'linux', 'x64', 'mouse-linux-v{}-x64'),
}
HEADER_NAMES = ('Content-Type', 'Content-Length', 'Content-Disposition', 'Content-Range',
                'Accept-Ranges', 'Cache-Control', 'ETag', 'Last-Modified', 'Content-Encoding')
MAX_APK = 512 * 1024 * 1024


def need(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def unique(items):
    result = {}
    for key, value in items:
        need(key not in result, 'Duplicate JSON key: ' + key)
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def byte_record(data):
    return {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def exact_fields(actual, expected, message):
    need(isinstance(actual, dict) and all(type(actual.get(k)) is type(v) and actual.get(k) == v
                                        for k, v in expected.items()), message)


def small_file(path, limit=8 * 1024 * 1024):
    need(not path.is_symlink() and path.is_file() and path.stat().st_size <= limit, 'Missing or oversized evidence file: ' + path.name)
    return path.read_bytes()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        raise ValueError('Public verification refuses redirect from ' + request.full_url)


class Reader:
    def __init__(self):
        self.opener = urllib.request.build_opener(NoRedirect())
        self.requests = []
        self.desktop_metadata = set()

    def desktop_feed_urls(self, parent):
        need(isinstance(parent, str) and re.fullmatch('[0-9a-f]{40}', parent), 'Immutable desktop feed parent required')
        urls = {platform: f'https://raw.githubusercontent.com/{REPO}/{parent}/{item[0]}'
                for platform, item in DESKTOP_FEEDS.items()}
        self.desktop_metadata.update(urls.values())
        return urls

    def open(self, url, method='GET', extra=None, deadline=None):
        parsed = urllib.parse.urlsplit(url)
        allowed = {PUBLIC_URL, ORIGIN + '/downloads.json', ORIGIN + '/downloads-current.js',
                   ORIGIN + '/ru/', ORIGIN + '/en/', FEED_URL, RELEASE_URL, TAG_URL} | self.desktop_metadata
        bare = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, '', ''))
        need(bare in allowed and not parsed.fragment and parsed.username is None and parsed.password is None,
             'Request is outside the Android-only public check')
        need(not parsed.query or (bare in {ORIGIN + '/downloads.json', FEED_URL}
                                 and re.fullmatch(r'mouse61=[0-9]+', parsed.query)), 'Unexpected public query')
        need(method in {'GET', 'HEAD'} and (method == 'GET' or url == PUBLIC_URL), 'Unexpected public method')
        need(not extra or (url == PUBLIC_URL and set(extra) == {'Range'}
                           and extra['Range'] in {'bytes=0-15', 'bytes=-16'}), 'Unexpected request headers')
        headers = {'User-Agent': 'Mouse-Home63-Website-Byte-Verification/1.0',
                   'Accept-Encoding': 'identity', 'Cache-Control': 'no-cache', 'Pragma': 'no-cache', **(extra or {})}
        item = {'method': method, 'url': url, 'startedAt': now(), 'anonymous': True}
        if extra:
            item['requestedRange'] = extra['Range']
        self.requests.append(item)
        timeout = min(20, max(0.1, deadline - time.monotonic())) if deadline is not None else 20
        try:
            response = self.opener.open(urllib.request.Request(url, method=method, headers=headers), timeout=timeout)
        except Exception as error:
            item['error'] = type(error).__name__ + ': ' + str(error)
            if isinstance(error, urllib.error.HTTPError):
                item['status'] = error.code
            raise
        item.update(status=response.status, finalUrl=response.url,
                    headers={name: response.headers.get(name) for name in HEADER_NAMES
                             if response.headers.get(name) is not None})
        if response.url != url or response.headers.get('Location') is not None:
            response.close()
            raise ValueError('Public response URL changed or advertised a redirect')
        return response

    def small(self, url, limit=65536, deadline=None):
        deadline = min(deadline, time.monotonic() + 30) if deadline is not None else time.monotonic() + 30
        blocks, size = [], 0
        with self.open(url, deadline=deadline) as response:
            need(response.status == 200, 'Metadata must return 200')
            while True:
                need(time.monotonic() <= deadline, 'Metadata read exceeded deadline')
                block = response.read1(min(65536, limit - size + 1))
                if not block:
                    break
                size += len(block)
                need(size <= limit, 'Metadata exceeds size limit')
                blocks.append(block)
        raw = b''.join(blocks)
        self.requests[-1].update(byte_record(raw))
        return raw


def version(value):
    need(isinstance(value, str) and re.fullmatch(VERSION_RE, value), 'Invalid catalog version')
    return tuple(map(int, value.split('.')))


def desktop_records(catalog):
    optional_downloads(catalog)
    need(isinstance(catalog, dict)
         and type(catalog.get('schema')) is int and catalog['schema'] == 1, 'Invalid public catalog schema')
    files = catalog['files']
    need(isinstance(files, list) and len(files) == 3, 'Exactly three desktop catalog records required')
    result = {}
    for item in files:
        need(isinstance(item, dict) and set(item) == {'platform', 'version', 'filename', 'url', 'size', 'sha256'}, 'Invalid desktop record')
        platform = item['platform']
        need(platform in SUFFIXES and platform not in result, 'Duplicate or foreign desktop platform')
        version(item['version'])
        name = 'Mouse-Browser-' + item['version'] + '-' + SUFFIXES[platform]
        need(item['filename'] == name and item['url'] == '/downloads/' + name
             and type(item['size']) is int and 0 < item['size'] <= MAX_APK
             and PUBLISHER.sha(item['sha256']), 'Invalid desktop catalog identity')
        result[platform] = item
    need(version(catalog['version']) == max(version(item['version']) for item in files), 'Catalog summary must remain the newest desktop version')
    return result


def optional_downloads(catalog):
    need(isinstance(catalog, dict) and {'schema', 'version', 'files'} <= set(catalog)
         <= {'schema', 'version', 'files', 'android', 'androidTv'}, 'Unknown public catalog fields')
    if 'androidTv' not in catalog:
        return {}
    item = catalog['androidTv']
    need(isinstance(item, dict) and set(item) == {'platform', 'version', 'filename', 'url', 'size', 'sha256'},
         'Closed optional Android TV record required')
    value = item['version']
    need(isinstance(value, str) and len(value) <= 64 and re.fullmatch(VERSION_RE, value)
         and all(int(part) <= 9007199254740991 for part in value.split('.')), 'Invalid optional Android TV version')
    filename = 'Mouse-TV-' + value + '-Android.apk'
    need(item['platform'] == 'androidTv' and item['filename'] == filename and item['url'] == '/downloads/' + filename
         and type(item['size']) is int and 0 < item['size'] <= MAX_APK
         and isinstance(item['sha256'], str) and re.fullmatch('[0-9a-f]{64}', item['sha256']),
         'Invalid optional Android TV download identity')
    return {'androidTv': item}


def preserve_optional(before, after):
    need(all(after.get(key) == value for key, value in before.items()),
         'Previously observed optional download disappeared or changed')
    return after


def compare_catalog(before, after):
    previous, current = optional_downloads(before), optional_downloads(after)
    need({key: value for key, value in before.items() if key != 'androidTv'} ==
         {key: value for key, value in after.items() if key != 'androidTv'}, 'Mandatory public catalog changed')
    preserve_optional(previous, current)
    return after


def load_context(args, pin):
    receipt_raw = small_file(args.input / 'receipt.json')
    verification_raw = small_file(args.input / 'release/verification.json')
    pin_raw = small_file(args.input / 'publication-pin.json')
    sums_raw = small_file(args.input / 'release/SHA256SUMS.txt', 16384)
    receipt, verification = decode(receipt_raw), decode(verification_raw)
    need(decode(pin_raw) == pin, 'Publisher evidence pin differs from checkout')
    exact_fields(receipt, {'schema': 'mouse-home63-publication/v1', 'source': pin['source'],
                          'publisher': args.publisher_source, 'published': True, 'feedAdvanced': True},
                 'Successful exact publisher receipt required')
    files = receipt.get('files')
    need(isinstance(files, dict) and set(files) == PUBLISHER.PAYLOAD_FILES, 'Exact immutable release files required')
    for record in files.values():
        need(isinstance(record, dict) and set(record) == {'size', 'sha256'}
             and type(record['size']) is int and 0 < record['size'] <= PUBLISHER.LIMIT
             and PUBLISHER.sha(record['sha256']), 'Invalid publisher file identity')
    need(files['verification.json'] == byte_record(verification_raw)
         and files['SHA256SUMS.txt'] == byte_record(sums_raw), 'Immutable verification/checksum evidence bytes differ')
    expected_sums = ''.join(files[name]['sha256'] + '  ' + name + '\n'
                            for name in sorted(PUBLISHER.PAYLOAD_FILES - {'SHA256SUMS.txt'})).encode()
    need(sums_raw == expected_sums, 'Immutable checksum manifest differs')
    exact_fields(verification, {'schema': 'mouse-home63-release/v1', 'applicationId': 'black.mouse.home',
                               'version': VERSION, 'versionCode': 663, 'minSdk': 26, 'targetSdk': 35,
                               'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'],
                               'publisher': args.publisher_source, 'publisherRun': str(args.publisher_run),
                               'publisherAttempt': str(args.publisher_attempt), 'filename': APK,
                               'size': files[APK]['size'], 'sha256': files[APK]['sha256'],
                               'signerSha256': SIGNER, 'payloadUnchangedAfterSigning': True,
                               'unsignedSha256': pin['artifacts']['unsigned']['files'][PUBLISHER.UNSIGNED]['sha256'],
                               'actualSignedApkEmulatorVerified': True, 'actualSigned62To63UpgradeVerified': True,
                               'productionUpgradeFromCode': 662, 'productionUpgradeToCode': 663,
                               'upgradePreservesWindowsBookmarksThemeAndSiteData': True,
                               'ownerDesignVerified': True, 'pageSafeAreasVerified': True, 'flashLayoutVerified': True,
                               'viewport63Verified': True, 'previews63Verified': True, 'glassMotion63Verified': True,
                               'pullRefresh63Verified': True, 'sourceNativeStageCount': 25,
                               'tvThemeContrastVerified': True,
                               'searchProviderIconsVerified': True, 'searchSuggestionsFixtureVerified': True,
                               'searchProviderCount': 12, 'searchSuggestionAdapterCount': 11,
                               'searchUnavailableProviders': ['yahoo-jp'], 'searchLiveProviderAvailabilityVerified': False,
                               'screenSharingRemoved': True, 'directHomeTvEntry': True, 'oldPhoneControlRetired': True, 'nativeTvPortVisible': True,
                               'physicalTvVerified': False, 'physicalPhoneVerified': False, 'fullAcceptance': False},
                 'Signed APK/source/publisher identity differs')
    need('isolatedHomePort' not in verification and 'tvPublished' not in verification, 'Removed screen capability or new TV publication claim is invalid')
    need(verification.get('sourceArtifacts') == pin['artifacts'], 'Source artifact identities differ')
    need(verification.get('scope') == 'android-only' and 'macosPublished' not in verification,
         'Android-only publication cannot claim a new Mac release')
    need(verification.get('signedPreflight') == pin['signedPreflight'], 'Exact signed preparation identity differs')
    need(16 <= files[APK]['size'] <= MAX_APK, 'APK exceeds the website installer bounds')
    readback = receipt.get('publicReadback')
    need(isinstance(readback, dict) and set(readback) == PUBLISHER.PAYLOAD_FILES, 'Full publisher public readback missing')
    for name in PUBLISHER.PAYLOAD_FILES:
        exact_fields(readback[name], {**files[name], 'anonymousFullGet': True}, 'Publisher asset readback differs: ' + name)
    channel = receipt.get('channel')
    need(isinstance(channel, dict) and channel.get('onlyChangedPath') == FEED
         and channel.get('allOtherLeavesPreserved') is True
         and channel.get('previousFeedVerified') is True and channel.get('previousFeed') == pin['existingFeed']
         and re.fullmatch('[0-9a-f]{40}', channel.get('commit', ''))
         and re.fullmatch('[0-9a-f]{40}', channel.get('expectedParent', '')), 'Exact isolated feed publication evidence required')
    need(type(receipt.get('releaseId')) is int and receipt['releaseId'] > 0, 'Published release identity missing')
    for name, raw in [('publisher-receipt.json', receipt_raw), ('verification.json', verification_raw),
                      ('publication-pin.json', pin_raw), ('SHA256SUMS.txt', sums_raw)]:
        (args.output / name).write_bytes(raw)
    expected = {'platform': 'android', 'version': VERSION, 'filename': APK, 'url': PUBLIC_PATH,
                'size': files[APK]['size'], 'sha256': files[APK]['sha256']}
    return {'pin': pin, 'receipt': receipt, 'verification': verification, 'expected': expected}


def verify_public_identity(context, feed_raw, release, tag):
    pin, receipt, verification = (context[name] for name in ('pin', 'receipt', 'verification'))
    feed = decode(feed_raw)
    exact_fields(feed, {'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': 'black.mouse.home',
                       'version': VERSION, 'versionCode': 663, 'minSdk': 26, 'targetSdk': 35,
                       'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'],
                       'url': UPSTREAM + APK, 'size': verification['size'], 'digest': 'sha256:' + verification['sha256'],
                       'signerSha256': SIGNER, 'actualSignedApkEmulatorVerified': True,
                       'physicalPhoneVerified': False, 'fullAcceptance': False, 'prerelease': True,
                       'notes': '\n'.join(pin['changes'])}, 'Published feed differs from signed verification and pin')
    need(feed == receipt['channel']['feed'], 'Current feed differs from successful publication receipt')
    exact_fields(receipt['channel']['publicReadback'], {**byte_record(feed_raw), 'anonymousFullGet': True}, 'Public feed bytes differ from publisher readback')
    exact_fields(release, {'id': receipt['releaseId'], 'tag_name': TAG, 'target_commitish': verification['publisher'],
                          'draft': False, 'prerelease': True, 'published_at': feed['publishedAt'], 'name': 'Mouse · Android 6.0.63'},
                 'Immutable release identity/status differs')
    assets = release.get('assets')
    need(isinstance(assets, list) and len(assets) == len(PUBLISHER.PAYLOAD_FILES)
         and {item.get('name') for item in assets} == PUBLISHER.PAYLOAD_FILES, 'Immutable public asset set differs')
    for asset in assets:
        entry = receipt['files'][asset['name']]
        exact_fields(asset, {'state': 'uploaded', 'size': entry['size'], 'digest': 'sha256:' + entry['sha256'],
                             'browser_download_url': UPSTREAM + asset['name']}, 'Immutable asset digest differs')
    exact_fields(tag, {'ref': 'refs/tags/' + TAG}, 'Immutable release tag differs')
    exact_fields(tag.get('object'), {'type': 'commit', 'sha': verification['publisher']}, 'Immutable release tag differs from publisher')
    return feed


def verify_desktop_baseline(reader, output, parent, baseline):
    urls = reader.desktop_feed_urls(parent)
    expected = {}
    for platform, url in urls.items():
        raw = reader.small(url)
        value = decode(raw)
        _, feed_platform, arch, tag_format = DESKTOP_FEEDS[platform]
        exact_fields(value, {'schema': 1, 'platform': feed_platform, 'arch': arch}, 'Immutable desktop feed platform differs')
        version(value.get('version'))
        name = 'Mouse-Browser-' + value['version'] + '-' + SUFFIXES[platform]
        upstream = f'https://github.com/{REPO}/releases/download/' + tag_format.format(value['version']) + '/' + name
        need(value.get('url') == upstream and type(value.get('size')) is int and 0 < value['size'] <= MAX_APK
             and isinstance(value.get('digest'), str) and re.fullmatch('sha256:[0-9a-f]{64}', value['digest']),
             'Immutable desktop feed download identity differs')
        if platform == 'linux' and 'packages' in value:
            packages = value['packages']
            need(isinstance(packages, dict) and isinstance(packages.get('appimage'), dict), 'Linux AppImage feed record missing')
            exact_fields(packages['appimage'], {key: value[key] for key in ('url', 'size', 'digest')}, 'Linux AppImage feed differs')
        expected[platform] = {'platform': platform, 'version': value['version'], 'filename': name,
                              'url': '/downloads/' + name, 'size': value['size'], 'sha256': value['digest'][7:]}
        (output / ('desktop-parent-' + platform + '.json')).write_bytes(raw)
    need(baseline == expected, 'Initial desktop catalog differs from pre-publication immutable feeds')
    return expected


def wait_catalog(reader, output, expected, baseline, report, clock=time.monotonic, sleep=time.sleep, optional=None):
    deadline, attempt = clock() + 600, 0
    optional_seen = dict(optional or {})
    report['catalogPolls'] = []
    while clock() < deadline:
        attempt += 1
        event = {'attempt': attempt, 'startedAt': now()}
        report['catalogPolls'].append(event)
        try:
            raw = reader.small(ORIGIN + '/downloads.json?mouse61=' + str(time.time_ns()), deadline=deadline)
            catalog = decode(raw)
            need(desktop_records(catalog) == baseline, 'A desktop catalog record changed during Android verification')
            optional_seen = preserve_optional(optional_seen, optional_downloads(catalog))
            (output / ('catalog-poll-%02d.json' % attempt)).write_bytes(raw)
            candidate = catalog.get('android')
            if candidate == expected:
                need(clock() <= deadline, 'Website catalog appeared after polling deadline')
                event['state'] = 'exact'
                return catalog
            if candidate is not None:
                need(isinstance(candidate, dict) and set(candidate) == set(expected), 'Invalid Android catalog record')
                need(version(candidate['version']) < version(VERSION), 'Android catalog has conflicting or newer immutable bytes')
            event['state'] = 'waiting-for-android-catalog'
        except urllib.error.HTTPError as error:
            if error.code not in {404, 408, 425, 429, 500, 502, 503, 504}:
                raise
            event.update(state='transient-http', status=error.code)
        except (urllib.error.URLError, TimeoutError) as error:
            event.update(state='transient-network', error=type(error).__name__ + ': ' + str(error))
        print('MOUSE_HOME63_WEBSITE_POLL ' + json.dumps(event, ensure_ascii=False), flush=True)
        remaining = deadline - clock()
        if remaining > 0:
            sleep(min(60, remaining))
    raise TimeoutError('Exact Android website catalog did not appear within 600 seconds')


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links, self.versions = [], []
        self.link, self.in_version = None, False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and attrs.get('data-home-download') == 'android':
            self.link = {'attrs': attrs, 'text': ''}
            self.links.append(self.link)
        if tag == 'span' and 'data-home-version' in attrs:
            self.in_version = True
            self.versions.append('')

    def handle_data(self, data):
        if self.link is not None:
            self.link['text'] += data
        if self.in_version:
            self.versions[-1] += data

    def handle_endtag(self, tag):
        if tag == 'a':
            self.link = None
        if tag == 'span':
            self.in_version = False


def verify_download_script(reader, output, catalog, filename='downloads-current.js'):
    raw = reader.small(ORIGIN + '/downloads-current.js')
    (output / filename).write_bytes(raw)
    match = re.fullmatch(r'\s*window\.MOUSE_DOWNLOADS_CURRENT\s*=\s*(\{.*\})\s*;\s*', raw.decode('utf-8'), re.S)
    need(match is not None, 'Live page refresh data differs from public catalog')
    observed = compare_catalog(catalog, decode(match.group(1)))
    if observed != catalog:
        confirmation = reader.small(ORIGIN + '/downloads.json')
        need(decode(confirmation) == observed, 'Optional download script addition is not confirmed by the catalog')
        (output / 'catalog-optional-addition.json').write_bytes(confirmation)
    return observed


def verify_cards(reader, output, catalog, report):
    catalog = verify_download_script(reader, output, catalog)
    report['cards'] = {}
    for language, label in [('ru', 'Mouse · Android'), ('en', 'Mouse · Android')]:
        raw = reader.small(ORIGIN + '/' + language + '/', 1024 * 1024)
        (output / (language + '.html')).write_bytes(raw)
        need(reader.requests[-1]['headers'].get('Content-Type', '').split(';')[0].strip() == 'text/html', 'Download page must be HTML')
        page = Page()
        page.feed(raw.decode('utf-8'))
        need(len(page.links) == 1 and page.versions == ['v' + VERSION], 'Exactly one versioned Android download card required')
        link = page.links[0]
        need(link['attrs'].get('href') == PUBLIC_PATH and link['attrs'].get('download') == APK
             and VERSION in link['attrs'].get('aria-label', '') and label in link['text'],
             'Android card must name and download the exact same-domain APK')
        need(not re.search(r'Дом\s+Мауса|Mouse\s+Home', link['text'] + ' ' + link['attrs'].get('aria-label', ''), re.I),
             'Every visible Android app label must use the Mouse brand')
        report['cards'][language] = {'href': PUBLIC_PATH, 'download': APK, 'version': VERSION, **byte_record(raw)}
    return catalog


def verify_apk_headers(response, size, status):
    need(response.status == status and response.url == PUBLIC_URL and response.headers.get('Location') is None,
         'APK status/URL differs or redirects')
    need(response.headers.get_all('Content-Length', []) == [str(size)], 'APK Content-Length differs')
    need(response.headers.get('Content-Encoding', 'identity').lower() == 'identity', 'APK must be untransformed')
    need(response.headers.get_content_type() in {'application/octet-stream', 'application/vnd.android.package-archive'}, 'APK MIME type differs')
    disposition = response.headers.get('Content-Disposition')
    need(disposition is None or re.match(r'^attachment(?:\s*;|\s*$)', disposition, re.I), 'Unexpected Android download disposition')
    need('no-cache' in response.headers.get('Cache-Control', '').lower(), 'Android generic static route must revalidate')
    if status == 200:
        need(response.headers.get('Accept-Ranges', '').lower() == 'bytes', 'APK must advertise byte ranges')
    headers = '\n'.join(name + ': ' + value for name, value in response.headers.items()).lower()
    need(not re.search(r'(?:https?:)?//[^\s]*(?:github\.com|githubusercontent\.com)', headers), 'APK headers expose upstream URL')


def verify_apk(reader, expected, report):
    need(not any(item['url'] == PUBLIC_URL and item['method'] == 'GET' and 'requestedRange' not in item
                 for item in reader.requests), 'Only one full APK GET is permitted per verification')
    with reader.open(PUBLIC_URL, method='HEAD') as response:
        verify_apk_headers(response, expected['size'], 200)
    received, prefix, suffix = 0, b'', b''
    digest = hashlib.sha256()
    started = time.monotonic()
    deadline = started + 600
    with reader.open(PUBLIC_URL, deadline=deadline) as response:
        verify_apk_headers(response, expected['size'], 200)
        while True:
            need(time.monotonic() <= deadline, 'APK stream exceeded 600-second deadline')
            block = response.read1(min(1024 * 1024, expected['size'] - received + 1))
            if not block:
                break
            if len(prefix) < 16:
                prefix = (prefix + block)[:16]
            suffix = (suffix + block)[-16:]
            prior = received
            received += len(block)
            need(received <= expected['size'], 'Public APK exceeds expected size')
            digest.update(block)
            if received // (32 * 1024 * 1024) != prior // (32 * 1024 * 1024):
                print('MOUSE_HOME63_WEBSITE_APK_BYTES ' + str(received), flush=True)
    actual = {'size': received, 'sha256': digest.hexdigest()}
    report['apk'] = {**actual, 'seconds': round(time.monotonic() - started, 3), 'fullGets': 1}
    reader.requests[-1].update(actual)
    need(actual == {'size': expected['size'], 'sha256': expected['sha256']}, 'Public APK SHA256 or full byte count differs')
    need(prefix.startswith(b'PK\x03\x04'), 'Verified APK has no ZIP local-file signature')
    for header, start, end, data in [('bytes=0-15', 0, 15, prefix),
                                     ('bytes=-16', expected['size'] - 16, expected['size'] - 1, suffix)]:
        with reader.open(PUBLIC_URL, extra={'Range': header}) as response:
            verify_apk_headers(response, 16, 206)
            need(response.headers.get('Content-Range') == f'bytes {start}-{end}/{expected["size"]}', 'APK Content-Range differs')
            need(response.read(17) == data, 'Range bytes differ from full verified APK')
            reader.requests[-1].update(byte_record(data))
    report['apk'].update(headVerified=True, prefixAndSuffixRangesVerified=True, sameDomainNoRedirect=True)


def run(args, reader, report):
    pin = PUBLISHER.configure(args.pin)
    need(decode(small_file(args.pin)) == pin, 'Ambiguous reviewed pin')
    need(re.fullmatch('[0-9a-f]{40}', args.publisher_source) and args.publisher_run > 0
         and args.publisher_attempt > 0 and args.publisher_artifact > 0, 'Original publisher identity is required')
    report['stage'] = 'initial desktop catalog'
    raw = reader.small(ORIGIN + '/downloads.json')
    baseline_catalog = decode(raw)
    baseline = desktop_records(baseline_catalog)
    report['optionalDownloadsBefore'] = optional_downloads(baseline_catalog)
    (args.output / 'catalog-before.json').write_bytes(raw)
    report['desktopBefore'] = baseline
    report['stage'] = 'successful publisher evidence'
    context = load_context(args, pin)
    report.update(expected=context['expected'], source={'sha': pin['source'], 'run': pin['run'], 'attempt': pin['attempt']},
                  publisher={'sha': args.publisher_source, 'run': args.publisher_run, 'attempt': args.publisher_attempt,
                             'artifact': args.publisher_artifact},
                  signerSha256FromImmutableVerification=SIGNER)
    report['stage'] = 'immutable pre-publication desktop feeds'
    parent = context['receipt']['channel']['expectedParent']
    verify_desktop_baseline(reader, args.output, parent, baseline)
    report['desktopBaselineFeedCommit'] = parent
    report['stage'] = 'immutable release and published feed'
    feed_raw = reader.small(FEED_URL + '?mouse61=' + str(time.time_ns()))
    release_raw = reader.small(RELEASE_URL, 2 * 1024 * 1024)
    tag_raw = reader.small(TAG_URL)
    release, tag = decode(release_raw), decode(tag_raw)
    feed = verify_public_identity(context, feed_raw, release, tag)
    for name, raw in [('feed.json', feed_raw), ('release.json', release_raw), ('tag.json', tag_raw)]:
        (args.output / name).write_bytes(raw)
    report['release'] = {'id': release['id'], 'tag': TAG, 'publishedAt': feed['publishedAt'],
                         'verificationAssetDigestBound': True, 'feedCommit': context['receipt']['channel']['commit']}
    report['stage'] = 'waiting for website catalog'
    catalog = wait_catalog(reader, args.output, context['expected'], baseline, report,
                           optional=report['optionalDownloadsBefore'])
    write_json(args.output / 'catalog-matched.json', catalog)
    report['stage'] = 'visible download cards'
    catalog = verify_cards(reader, args.output, catalog, report)
    report['stage'] = 'full anonymous APK download'
    verify_apk(reader, context['expected'], report)
    report['stage'] = 'final metadata consistency'
    after_raw = reader.small(ORIGIN + '/downloads.json')
    after = decode(after_raw)
    compare_catalog(catalog, after)
    need(desktop_records(after) == baseline, 'Website catalog changed during APK verification')
    need(reader.small(FEED_URL + '?mouse61=' + str(time.time_ns())) == feed_raw, 'Published feed changed during APK verification')
    (args.output / 'catalog-after.json').write_bytes(after_raw)
    after = verify_download_script(reader, args.output, after, 'downloads-current-after.js')
    report['optionalDownloadsAfter'] = optional_downloads(after)
    report['optionalMetadataPreserved'] = True
    report['optionalInstallerRequests'] = 0
    report.update(passed=True, stage='complete', desktopAfter=desktop_records(after), desktopInstallerRequests=0,
                  publicationOperations=0, actualSignedApkEmulatorVerified=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pin', type=Path, default=Path(__file__).with_name('mouse663-android-pin.json'))
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--publisher-source', required=True)
    parser.add_argument('--publisher-run', type=int, required=True)
    parser.add_argument('--publisher-attempt', type=int, required=True)
    parser.add_argument('--publisher-artifact', type=int, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    reader = Reader()
    report = {'schema': 'mouse-home63-website/v1', 'startedAt': now(), 'passed': False,
              'stage': 'reviewed pin', 'physicalPhoneVerified': False, 'fullAcceptance': False,
              'requests': reader.requests}
    try:
        run(args, reader, report)
    except Exception as error:
        report['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedAt'] = now()
        report['evidence'] = {path.name: byte_record(path.read_bytes())
                              for path in sorted(args.output.iterdir()) if path.is_file() and path.name != 'receipt.json'}
        write_json(args.output / 'receipt.json', report)
        print('MOUSE_HOME63_WEBSITE_RECEIPT_BEGIN', flush=True)
        print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
        print('MOUSE_HOME63_WEBSITE_RECEIPT_END', flush=True)


if __name__ == '__main__':
    main()
