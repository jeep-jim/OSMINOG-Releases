#!/usr/bin/env python3
"""Independently verify Mac52 delivery after the publisher step in this job.

Public site, raw source/feed and installer GET/HEAD requests stay anonymous.
An optional token is confined to two exact GitHub metadata GET endpoints; every
redirect is rejected. Only the new mouse.black DMG is streamed, in bounded memory;
installers are never saved.
The upstream full DMG GET is explicitly reused from this job's publisher receipt.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import http.client
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

ORIGIN = 'https://mouse.black'
SOURCE_REPO = 'jeep-jim/OSMINOG'
REPOSITORY = 'jeep-jim/OSMINOG-Releases'
VERSION = '6.0.52'
TAG = f'quadro-macos-v{VERSION}-arm64'
DMG = f'Mouse-Browser-{VERSION}-mac-arm64.dmg'
ZIP = f'Mouse-Browser-{VERSION}-mac-arm64.zip'
ALIAS = f'Quadro-Browser-{VERSION}-mac-arm64.dmg'
ASSETS = {DMG, ZIP, ALIAS, 'SHA256SUMS.txt', 'mouse-build.json'}
UPSTREAM = f'https://github.com/{REPOSITORY}/releases/download/{TAG}/'
API = f'https://api.github.com/repos/{REPOSITORY}'
METADATA_URLS = frozenset((API + '/releases/tags/' + TAG, API + '/git/trees/main?recursive=1'))
RAW = f'https://raw.githubusercontent.com/{REPOSITORY}/main/'
CHANNEL = 'channels/mouse/macos-arm64.json'
BASELINE_PATH = 'docs/desktop/evidence/mouse651-public-downloads.json'
WORKFLOW = '.github/workflows/publish-mouse652-owner-update.yml'
PIN_PATH = 'tools/mouse652-owner-update-pin.json'
SUFFIXES = {'macos': 'mac-arm64.dmg', 'windows': 'Windows-x64.exe', 'linux': 'Linux-x64.AppImage'}
OTHER_FEEDS = {
    'windows': ('platforms/windows/mouse-x64/latest.json', 'win32', 'mouse-windows-v'),
    'linux': ('platforms/linux/mouse-x64/latest.json', 'linux', 'mouse-linux-v'),
}
REGISTRY_PATHS = {'platforms', 'platforms/windows', 'platforms/linux',
                  'platforms/windows/mouse-x64/latest.json',
                  'platforms/linux/mouse-x64/latest.json', 'registry.json'}
MAX_INSTALLER = 512 * 1024 * 1024
HASH_RE = r'[0-9a-f]{64}'
SHA_RE = r'[0-9a-f]{40}'
VERSION_RE = r'(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})'
HEADERS = {'User-Agent': 'Mouse652-Publication-ReadOnly-Check/1.0',
           'Accept-Encoding': 'identity', 'Cache-Control': 'no-cache', 'Pragma': 'no-cache'}


class CheckFailed(Exception):
    pass


class Unavailable(Exception):
    pass


def need(value, message):
    if not value:
        raise CheckFailed(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def timestamp():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def public_url(url):
    parsed = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, '', ''))


def unique_object(items):
    result = {}
    for key, value in items:
        need(key not in result, 'Duplicate JSON key: ' + key)
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def local_json(path, limit=8 * 1024 * 1024):
    raw = path.read_bytes()
    need(0 < len(raw) <= limit, 'Local metadata exceeds its size limit')
    return decode(raw), {'path': str(path.resolve()), 'bytes': len(raw), 'sha256': sha(raw)}


def version_key(version):
    need(isinstance(version, str) and re.fullmatch(VERSION_RE, version), 'Invalid canonical version')
    return tuple(map(int, version.split('.')))


def package_fields(item):
    need(isinstance(item, dict) and set(item) == {'size', 'sha256'}, 'Invalid package fields')
    need(type(item['size']) is int and 16 <= item['size'] <= MAX_INSTALLER, 'Invalid package size')
    need(isinstance(item['sha256'], str) and re.fullmatch(HASH_RE, item['sha256']), 'Invalid package SHA-256')


def catalog_files(data):
    need(isinstance(data, dict) and set(data) == {'schema', 'version', 'files'}, 'Invalid catalog fields')
    need(type(data['schema']) is int and data['schema'] == 1, 'Invalid catalog schema')
    need(isinstance(data['files'], list) and len(data['files']) == 3, 'Exactly three platform records required')
    found = {}
    for item in data['files']:
        need(isinstance(item, dict) and set(item) == {'platform', 'version', 'filename', 'url', 'size', 'sha256'},
             'Invalid platform record')
        platform = item['platform']
        need(platform in SUFFIXES and platform not in found, 'Unknown or duplicate platform')
        version_key(item['version'])
        need(item['filename'] == 'Mouse-Browser-' + item['version'] + '-' + SUFFIXES[platform],
             'Filename/version mismatch')
        need(item['url'] == '/downloads/' + item['filename'], 'Installer must have the exact own-domain path')
        package_fields({key: item[key] for key in ('size', 'sha256')})
        found[platform] = item
    need(version_key(data['version']) == max(version_key(item['version']) for item in found.values()),
         'Catalog maximum version differs')
    return found


def check_context(env):
    need(env.get('GITHUB_REPOSITORY') == REPOSITORY and env.get('GITHUB_REF') == 'refs/heads/main',
         'Verification must follow the publisher on its main branch')
    need(env.get('GITHUB_WORKFLOW_REF') == REPOSITORY + '/' + WORKFLOW + '@refs/heads/main',
         'Wrong publisher workflow')
    need(env.get('PUBLISHER_STEP_OUTCOME') == 'success', 'Publisher step did not succeed')
    commit = env.get('GITHUB_SHA', '')
    need(re.fullmatch(SHA_RE, commit) is not None, 'Exact current publisher commit required')
    numbers = [env.get(key, '') for key in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT')]
    need(all(re.fullmatch(r'[1-9][0-9]*', number) for number in numbers), 'Current run/attempt required')
    return {'repository': REPOSITORY, 'workflow': WORKFLOW, 'commit': commit,
            'run': int(numbers[0]), 'attempt': int(numbers[1]), 'publisherStepOutcome': 'success',
            'binding': 'same_job_successful_previous_step_and_local_receipt'}


def check_pin(pin):
    need(pin.get('schema') == 1 and pin.get('version') == VERSION and pin.get('template') is not True,
         'Final Mac52 pin required')
    need(isinstance(pin.get('source'), str) and re.fullmatch(SHA_RE, pin['source']), 'Exact source required')
    need(pin.get('workflow') == '.github/workflows/mouse-macos-port52.yml' and pin.get('runner') == 'macos-26',
         'Unapproved source workflow/runner')
    need(all(type(pin.get(key)) is int and pin[key] > 0 for key in ('run', 'attempt', 'job', 'artifact', 'archiveSize')),
         'Exact source run/job/artifact pin required')
    need(isinstance(pin.get('archiveSHA256'), str) and re.fullmatch(HASH_RE, pin['archiveSHA256']),
         'Exact candidate archive hash required')
    need(pin.get('fullAcceptance') is False and pin.get('physicalPhoneVerified') is False,
         'Preview limitations must remain explicit')
    need(all(pin.get(key) is True for key in ('nativeAndroidEmulatorVerified', 'nativeScrcpyEmulatorVerified',
                                             'mainProcessWebRTCVerified', 'directUIVerified', 'easeUIVerified', 'routeUIVerified', 'stabilityUIVerified')),
         'Final successful evidence pin required')
    need(isinstance(pin.get('files'), dict) and set(pin['files']) == {DMG, ZIP, 'SHA256SUMS.txt', 'mouse-build.json'},
         'Exact four source members required')
    for item in pin['files'].values():
        package_fields(item)


def pinned_payload(pin):
    files = pin['files']
    source_sums = ''.join(f'{files[name]["sha256"]}  {name}\n' for name in (DMG, ZIP)).encode()
    need({'size': len(source_sums), 'sha256': sha(source_sums)} == files['SHA256SUMS.txt'],
         'Source checksum pin differs from pinned packages')
    published_sums = source_sums + f'{files[DMG]["sha256"]}  {ALIAS}\n'.encode()
    payload = {name: {'size': item['size'], 'digest': 'sha256:' + item['sha256']}
               for name, item in files.items()}
    payload[ALIAS] = dict(payload[DMG])
    payload['SHA256SUMS.txt'] = {'size': len(published_sums), 'digest': 'sha256:' + sha(published_sums)}
    return payload


def check_release(release, payload, publisher):
    need(type(release.get('id')) is int and release['id'] > 0 and release.get('tag_name') == TAG
         and release.get('target_commitish') == publisher, 'Release identity differs from this publisher')
    need(release.get('draft') is False and release.get('prerelease') is True, 'Expected published Mac52 preview')
    published = release.get('published_at')
    need(isinstance(published, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', published),
         'Invalid release publication timestamp')
    datetime.fromisoformat(published.replace('Z', '+00:00'))
    entries = release.get('assets')
    need(isinstance(entries, list) and all(isinstance(item, dict) for item in entries), 'Missing release assets')
    assets = {item.get('name'): item for item in entries}
    need(len(assets) == len(entries) and set(assets) == ASSETS, 'Unexpected/duplicate release assets')
    for name, item in assets.items():
        need(item.get('state') == 'uploaded' and item.get('browser_download_url') == UPSTREAM + name
             and item.get('size') == payload[name]['size'] and item.get('digest') == payload[name]['digest'],
             'Published asset differs from exact pin: ' + name)
    return {'id': release['id'], 'tag': TAG, 'publisher': publisher, 'publishedAt': published,
            'assets': {name: {key: item[key] for key in ('size', 'digest', 'browser_download_url')}
                       for name, item in sorted(assets.items())}}


def check_publisher(pin, pin_hash, receipt, context):
    need(receipt.get('version') == VERSION and receipt.get('source') == pin['source']
         and receipt.get('publisher') == context['commit'] and receipt.get('tag') == TAG,
         'Publisher receipt/source/current commit mismatch')
    need(receipt.get('scope') == 'owner-requested-online-macos-preview' and 'error' not in receipt,
         'Failed or unexpected publisher receipt')
    need(receipt.get('channelActivated') is True and receipt.get('otherPlatformsAndMac51And50And49Preserved') is True,
         'Publisher did not finish channel activation and preservation')
    need(all(receipt.get(key) is False for key in ('fullAcceptance', 'physicalPhoneVerified', 'websiteVerified')),
         'Publisher receipt has unexpected acceptance claims')
    proof = receipt.get('pin', {})
    need(proof.get('sha256') == pin_hash and proof.get('data') == pin, 'Publisher used a different immutable pin')
    payload = pinned_payload(pin)
    need(receipt.get('releasePayload') == payload, 'Publisher payload differs from exact source pins')
    published = check_release(receipt.get('publishedRelease', {}), payload, context['commit'])
    need(receipt.get('publicDmg') == {'url': UPSTREAM + DMG, 'bytes': pin['files'][DMG]['size'],
                                     'sha256': pin['files'][DMG]['sha256'], 'anonymousFullGet': True},
         'Exact upstream anonymous full-DMG proof missing')
    before, after = receipt.get('preservedBefore'), receipt.get('preservedAfter')
    need(isinstance(before, dict) and before == after, 'Publisher preservation leases differ')
    need(set(before) == {'registryBlobs', 'mac51Release', 'mac51TagObject', 'mac50Release', 'mac50TagObject', 'mac49Release', 'mac49TagObject'},
         'Published Mac51, Mac50 and Mac49 preservation snapshots required')
    for number in ('51', '50', '49'):
        preserved = before['mac' + number + 'Release']
        tag = before['mac' + number + 'TagObject']
        need(isinstance(preserved, dict) and isinstance(tag, dict)
             and preserved.get('tag_name') == 'quadro-macos-v6.0.' + number + '-arm64'
             and preserved.get('draft') is False and preserved.get('prerelease') is True
             and type(preserved.get('id')) is int and preserved['id'] > 0
             and isinstance(preserved.get('assets'), list) and preserved['assets']
             and tag.get('type') == 'commit' and isinstance(tag.get('sha'), str)
             and re.fullmatch(SHA_RE, tag['sha']) and tag['sha'] == preserved.get('target_commitish'),
             'Incomplete preserved Mac' + number + ' release/tag identity')
    registry = before.get('registryBlobs', {})
    need(isinstance(registry, dict) and REGISTRY_PATHS <= set(registry) and CHANNEL not in registry,
         'Missing other-platform registry leases')
    need(all(isinstance(value, str) and re.fullmatch(SHA_RE, value) for value in registry.values()),
         'Invalid preserved Git blob identity')
    channel = receipt.get('channel', {})
    need(channel.get('path') == CHANNEL and channel.get('url') == RAW + CHANNEL
         and channel.get('fullAcceptance') is False and re.fullmatch(SHA_RE, str(channel.get('commit', ''))),
         'Missing exact activated channel receipt')
    need(channel.get('previous') == receipt.get('previousChannel')
         and isinstance(channel.get('previous'), dict), 'Previous Mac channel lease differs')
    for name in ('previous', 'current'):
        entry = channel.get(name, {})
        need(re.fullmatch(SHA_RE, str(entry.get('blob', ''))) and re.fullmatch(HASH_RE, str(entry.get('sha256', '')))
             and isinstance(entry.get('data'), dict), 'Incomplete channel lease: ' + name)
    expected_feed = {'schema': 1, 'platform': 'darwin', 'arch': 'arm64', 'version': VERSION,
                     'url': UPSTREAM + DMG, 'size': pin['files'][DMG]['size'],
                     'digest': 'sha256:' + pin['files'][DMG]['sha256'], 'publishedAt': published['publishedAt'],
                     'prerelease': True, 'fullAcceptance': False, 'source': pin['source'], 'sourceRun': pin['run']}
    need(channel['current']['data'] == expected_feed, 'Activated channel differs from exact source/pin')
    return payload


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        raise CheckFailed('Redirect forbidden: ' + public_url(request.full_url) + ' HTTP ' + str(code))


class Reader:
    def __init__(self, timeout, download_deadline, github_metadata_token=None):
        need(github_metadata_token is None or isinstance(github_metadata_token, str)
             and 0 < len(github_metadata_token) <= 1024
             and all(33 <= ord(char) <= 126 for char in github_metadata_token),
             'Invalid GitHub metadata token format')
        self.timeout, self.download_deadline = timeout, download_deadline
        self._github_metadata_token = github_metadata_token
        self.direct = urllib.request.build_opener(NoRedirect())

    def network_policy(self):
        return {'githubMetadataAuthentication': 'bearer-token-on-exact-metadata-GETs' if self._github_metadata_token else 'anonymous',
                'allowedGitHubMetadataGETs': sorted(METADATA_URLS),
                'publicWebsiteAndInstallerRequestsAnonymous': True,
                'rawSourceAndFeedRequestsAnonymous': True, 'redirectsFollowed': False}

    def open(self, url, *, method='GET', headers=None, deadline=None):
        need(method in ('GET', 'HEAD'), 'Only read-only HTTP methods allowed')
        parsed = urllib.parse.urlsplit(url)
        need(parsed.scheme == 'https' and parsed.hostname in ('mouse.black', 'raw.githubusercontent.com', 'api.github.com')
             and parsed.port in (None, 443) and parsed.username is None and parsed.password is None and not parsed.fragment,
             'Unexpected public endpoint')
        need(not any(key.lower() in {'authorization', 'proxy-authorization', 'cookie', 'cookie2', 'host'} for key in (headers or {})),
             'Caller-supplied credentials and Host overrides are forbidden')
        request_headers = {**HEADERS, **(headers or {})}
        if parsed.hostname == 'api.github.com':
            need(method == 'GET' and url in METADATA_URLS, 'GitHub API is restricted to exact metadata GETs')
            request_headers['X-GitHub-Api-Version'] = '2022-11-28'
            if self._github_metadata_token:
                request_headers['Authorization'] = 'Bearer ' + self._github_metadata_token
        request = urllib.request.Request(url, method=method, headers=request_headers)
        timeout = self.timeout if deadline is None else min(self.timeout, max(.1, deadline - time.monotonic()))
        try:
            response = self.direct.open(request, timeout=timeout)
        except urllib.error.HTTPError as error:
            if error.code in {403, 408, 429, 500, 502, 503, 504}:
                raise Unavailable('HTTP ' + str(error.code) + ' at ' + public_url(url)) from error
            raise CheckFailed('Unexpected HTTP ' + str(error.code) + ' at ' + public_url(url)) from error
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as error:
            raise Unavailable(type(error).__name__ + ' at ' + public_url(url)) from error
        try:
            need(response.geturl() == url and response.headers.get('Location') is None, 'Direct request redirected')
        except Exception:
            response.close()
            raise
        return response

    def blocks(self, response, limit, deadline):
        received = 0
        while True:
            need(time.monotonic() <= deadline, 'Response exceeded total time budget')
            try:
                block = response.read1(min(1024 * 1024, limit - received + 1))
            except (socket.timeout, TimeoutError, ConnectionError, http.client.HTTPException) as error:
                raise Unavailable(type(error).__name__ + ' while receiving bytes') from error
            need(time.monotonic() <= deadline, 'Response exceeded total time budget')
            if not block:
                break
            received += len(block)
            need(received <= limit, 'Response exceeds expected byte limit')
            yield block

    def small(self, url, *, limit=1024 * 1024, headers=None, expected_status=200, deadline=None):
        deadline = min(time.monotonic() + 60, deadline) if deadline is not None else time.monotonic() + 60
        with self.open(url, headers=headers, deadline=deadline) as response:
            need(response.status == expected_status, 'Wrong HTTP status at ' + public_url(url))
            need(response.headers.get('Content-Encoding', 'identity').lower() in ('', 'identity'),
                 'Encoded response cannot be compared directly')
            raw = b''.join(self.blocks(response, limit, deadline))
            receipt = {'url': public_url(url), 'finalUrl': public_url(response.geturl()), 'status': response.status,
                       'headers': {key.lower(): value for key, value in response.headers.items()},
                       'bytes': len(raw), 'sha256': sha(raw), 'gitBlob': blob(raw)}
        return raw, receipt

    def json(self, url, limit=1024 * 1024, *, fresh=False, deadline=None):
        if fresh:
            url += ('&' if '?' in url else '?') + 'mouse652-verification=' + str(time.time_ns())
        raw, receipt = self.small(url, limit=limit, headers={'Accept': 'application/json'}, deadline=deadline)
        return decode(raw), receipt

    def stream(self, url, item):
        started = last_progress = time.monotonic()
        digest, received, prefix = hashlib.sha256(), 0, b''
        with self.open(url, deadline=started + self.download_deadline) as response:
            need(response.status == 200, 'Full installer GET must return 200')
            check_length(response.headers, item['size'])
            own_download_headers(response.headers)
            for block in self.blocks(response, item['size'], started + self.download_deadline):
                if len(prefix) < 16:
                    prefix += block[:16 - len(prefix)]
                received += len(block)
                digest.update(block)
                if time.monotonic() - last_progress >= 15:
                    print(json.dumps({'progress': 'hashing', 'filename': DMG, 'bytes': received,
                                      'expectedBytes': item['size']}), flush=True)
                    last_progress = time.monotonic()
            headers = {key.lower(): value for key, value in response.headers.items()}
        need(received == item['size'], 'Truncated installer GET')
        need(digest.hexdigest() == item['sha256'], 'Installer SHA-256 differs from immutable pin')
        return {'url': url, 'status': 200, 'bytes': received, 'sha256': digest.hexdigest(), 'headers': headers,
                'elapsedSeconds': round(time.monotonic() - started, 3), 'savedInstaller': False}, prefix


def check_length(headers, size):
    values = {key.lower(): value for key, value in headers.items()}
    need(values.get('content-length') == str(size), 'Content-Length differs from exact expected size')
    need(values.get('content-encoding', 'identity').lower() in ('', 'identity'), 'Installer must use identity encoding')


def own_download_headers(headers):
    values = {key.lower(): value for key, value in headers.items()}
    need(values.get('location') is None, 'Mouse download contains a redirect Location')
    text = '\n'.join(key + ': ' + value for key, value in values.items()).lower()
    need(not re.search(r'(?:https?:)?//[^\s]*(?:github\.com|githubusercontent\.com)', text),
         'Mouse download exposes upstream URL in headers')
    need(values.get('content-disposition', '').split(';', 1)[0].strip().lower() == 'attachment',
         'Mouse download is not an attachment')


class DownloadHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.anchors, self.labels, self.html = {}, {}, {}
        self.label = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == 'html':
            self.html = attrs
        if tag == 'a' and 'data-platform' in attrs and 'download' in attrs.get('class', '').split():
            self.anchors.setdefault(attrs['data-platform'], []).append(attrs)
        if tag == 'span' and 'data-download-version' in attrs:
            self.label = {'platform': attrs['data-download-version'], 'text': ''}
            self.labels.setdefault(self.label['platform'], []).append(self.label)

    def handle_data(self, data):
        if self.label is not None:
            self.label['text'] += data

    def handle_endtag(self, tag):
        if tag == 'span':
            self.label = None


def check_page(raw, files, path):
    need(not re.search(rb'github(?:usercontent)?\.com', raw, re.I), 'Public HTML exposes an upstream host')
    page = DownloadHTML()
    page.feed(raw.decode('utf-8'))
    need(set(page.anchors) == set(SUFFIXES) and set(page.labels) == set(SUFFIXES), 'Missing platform links/labels')
    for platform, item in files.items():
        need(len(page.anchors[platform]) == 1 and len(page.labels[platform]) == 1, 'Ambiguous platform link/label')
        anchor = page.anchors[platform][0]
        need(anchor.get('href') == item['url'] and anchor.get('download') == item['filename'],
             'Stale download link: ' + path + ' ' + platform)
        need(page.labels[platform][0]['text'].strip() == 'v' + item['version'], 'Stale visible version: ' + path)
    if path in ('/ru/', '/en/'):
        need(page.html.get('lang') == path.strip('/'), 'Localized page language differs')


def check_feed_record(feed, item, platform):
    path, native_platform, tag_prefix = OTHER_FEEDS[platform]
    expected = {'schema': 1, 'platform': native_platform, 'arch': 'x64', 'version': item['version'],
                'url': f'https://github.com/{REPOSITORY}/releases/download/{tag_prefix}{item["version"]}-x64/{item["filename"]}',
                'size': item['size'], 'digest': 'sha256:' + item['sha256']}
    need(type(feed.get('schema')) is int and all(feed.get(key) == value for key, value in expected.items()),
         platform + ' authoritative feed differs from retained catalog')
    if platform == 'linux' and 'packages' in feed:
        appimage = feed.get('packages', {}).get('appimage', {})
        need(all(appimage.get(key) == feed[key] for key in ('url', 'size', 'digest')),
             'Linux appimage package differs from retained feed')
    return path


def live_metadata(reader, pin, receipt, baseline, context, payload):
    channel, channel_meta = reader.json(RAW + CHANNEL, 65536, fresh=True)
    expected = receipt['channel']['current']
    need(channel == expected['data'] and channel_meta['gitBlob'] == expected['blob']
         and channel_meta['sha256'] == expected['sha256'], 'Live Mac channel differs from activated lease')
    release, release_meta = reader.json(API + '/releases/tags/' + TAG)
    public_release = check_release(release, payload, context['commit'])
    local_release = check_release(receipt['publishedRelease'], payload, context['commit'])
    need(public_release == local_release, 'Public release differs from publisher receipt')
    tree, tree_meta = reader.json(API + '/git/trees/main?recursive=1', 8 * 1024 * 1024)
    need(tree.get('truncated') is False and isinstance(tree.get('tree'), list), 'Complete registry tree required')
    entries = {item['path']: item for item in tree['tree']}
    need(len(entries) == len(tree['tree']) and REGISTRY_PATHS <= set(entries), 'Registry targets missing/duplicated')
    selected = {name: entries[name]['sha'] for name in REGISTRY_PATHS}
    selected.update({name: item['sha'] for name, item in entries.items()
                     if name.startswith('channels/') and name != CHANNEL and item['type'] == 'blob'})
    need(selected == receipt['preservedBefore']['registryBlobs'], 'Other platform registries/feeds changed')
    need(entries.get(CHANNEL, {}).get('sha') == expected['blob'], 'Registry Mac channel differs from lease')
    others = {}
    for platform, (path, _, _) in OTHER_FEEDS.items():
        feed, meta = reader.json(RAW + path, 65536, fresh=True)
        check_feed_record(feed, baseline[platform], platform)
        need(meta['gitBlob'] == selected[path], platform + ' live feed differs from preserved Git blob')
        others[platform] = {**meta, 'data': feed}
    return {'macFeed': {**channel_meta, 'data': channel}, 'release': {**release_meta, **public_release},
            'registry': {**tree_meta, 'preservedBlobs': selected}, 'otherFeeds': others}


def read_baseline(reader, pin, receipt, report):
    url = f'https://raw.githubusercontent.com/{SOURCE_REPO}/{pin["source"]}/{BASELINE_PATH}'
    previous, meta = reader.json(url, 2 * 1024 * 1024)
    need(previous.get('ok') is True and previous.get('siteVerified') is True and previous.get('version') == '6.0.51',
         'Expected successful immutable Mac51 site baseline')
    catalog = previous.get('catalogAfter', {}).get('data')
    files = catalog_files(catalog)
    need(catalog['version'] == '6.0.51' and files['macos']['version'] == '6.0.51', 'Wrong site baseline version')
    old = receipt['previousChannel']['data']
    mac = files['macos']
    need(old.get('version') == '6.0.51' and old.get('size') == mac['size']
         and old.get('digest') == 'sha256:' + mac['sha256']
         and old.get('url') == f'https://github.com/{REPOSITORY}/releases/download/quadro-macos-v6.0.51-arm64/{mac["filename"]}',
         'Baseline Mac51 differs from actual previous channel')
    report['baseline'] = {**meta, 'source': pin['source'], 'data': catalog}
    return catalog, files


def wait_catalog(reader, pin, baseline, report, wait_seconds, poll_seconds, *, clock=time.monotonic, sleep=time.sleep):
    deadline = clock() + wait_seconds
    previous = catalog_files(baseline)
    observations = report['catalogPolls'] = []
    while True:
        need(clock() < deadline, 'Mac52 did not become public before the metadata deadline')
        try:
            data, meta = reader.json(ORIGIN + '/downloads.json', 65536, deadline=deadline)
            need(meta['headers'].get('content-type', '').split(';')[0].strip() == 'application/json',
                 'Catalog is not served as JSON')
            files = catalog_files(data)
            for platform in OTHER_FEEDS:
                need(files[platform] == previous[platform], platform + ' changed during Mac-only publication')
            observations.append({'at': timestamp(), 'version': files['macos']['version'], 'sha256': meta['sha256']})
            if files['macos']['version'] == VERSION:
                need(data['version'] == VERSION and files['macos']['filename'] == DMG
                     and {key: files['macos'][key] for key in ('size', 'sha256')} == pin['files'][DMG],
                     'Published Mac52 catalog differs from immutable pin')
                return data, files, meta
            need(files['macos'] == previous['macos'], 'Unexpected Mac catalog while waiting for52')
        except Unavailable as error:
            observations.append({'at': timestamp(), 'unavailable': str(error)})
        remaining = deadline - clock()
        need(remaining > 0, 'Mac52 did not become public before the metadata deadline')
        print(json.dumps({'progress': 'waiting_for_site_sync', 'remainingSeconds': round(remaining),
                          'installerBytesRequested': False}), flush=True)
        sleep(min(poll_seconds, remaining))


def verify_public(reader, pin, receipt, context, payload, args, report):
    report['networkPolicy'] = reader.network_policy()
    baseline, old_files = read_baseline(reader, pin, receipt, report)
    current, files, meta = wait_catalog(reader, pin, baseline, report, args.wait_seconds, args.poll_seconds)
    report['catalogBefore'] = {**meta, 'data': current}
    # The installed synchronizer must observe the new feed first. Waiting for its
    # catalog avoids treating immediate raw-CDN propagation as a permanent error.
    report['metadataBefore'] = live_metadata(reader, pin, receipt, old_files, context, payload)
    report['retainedPlatforms'] = {platform: files[platform] for platform in OTHER_FEEDS}
    report['pages'] = []
    for path in ('/', '/ru/', '/en/'):
        raw, page_meta = reader.small(ORIGIN + path, limit=2 * 1024 * 1024)
        need(page_meta['headers'].get('content-type', '').split(';')[0].strip() == 'text/html',
             'Page is not served as HTML')
        check_page(raw, files, path)
        report['pages'].append({**page_meta, 'downloadLinksVerified': True})
    raw, script_meta = reader.small(ORIGIN + '/downloads-current.js', limit=65536)
    match = re.fullmatch(rb'\s*window\.MOUSE_DOWNLOADS_CURRENT\s*=\s*(\{.*\})\s*;\s*', raw, re.S)
    need(match is not None and decode(match.group(1)) == current, 'downloads-current.js differs from catalog')
    report['currentScript'] = script_meta
    # No installer request is reachable until exact52 catalog, feeds and pages match.
    url = ORIGIN + '/downloads/' + DMG
    mac = pin['files'][DMG]
    with reader.open(url, method='HEAD') as response:
        need(response.status == 200, 'Mac52 HEAD must return200')
        check_length(response.headers, mac['size'])
        own_download_headers(response.headers)
        report['dmgHead'] = {'url': url, 'status': 200,
                             'headers': {key.lower(): value for key, value in response.headers.items()}}
    prefix, range_meta = reader.small(url, limit=16, headers={'Range': 'bytes=0-15'}, expected_status=206)
    need(range_meta['headers'].get('content-range') == 'bytes 0-15/' + str(mac['size']) and len(prefix) == 16,
         'Range does not contain exact first16 bytes')
    check_length(range_meta['headers'], 16)
    own_download_headers(range_meta['headers'])
    report['dmgRange'] = range_meta
    full, full_prefix = reader.stream(url, mac)
    need(prefix == full_prefix, 'Range bytes differ from full verified DMG')
    report['dmgFull'] = full
    after, after_meta = reader.json(ORIGIN + '/downloads.json', 65536)
    catalog_files(after)
    need(after == current, 'Catalog changed while exact DMG bytes were being verified')
    report['catalogAfter'] = {**after_meta, 'data': after}
    report['metadataAfter'] = live_metadata(reader, pin, receipt, old_files, context, payload)
    report.update({'ok': True, 'status': 'verified', 'siteVerified': True, 'websiteVerified': True,
                   'windowsLinuxRecordsAndFeedsPreserved': True, 'downloadedInstallerNames': [DMG],
                   'upstreamDmg': {'status': 'verified_by_this_job_publisher_full_get',
                                   'proof': receipt['publicDmg'], 'repeatedDownload': False}})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pin', type=Path, required=True)
    parser.add_argument('--publisher-receipt', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--wait-seconds', type=float, default=900)
    parser.add_argument('--poll-seconds', type=float, default=30)
    parser.add_argument('--timeout', type=float, default=30)
    parser.add_argument('--download-deadline', type=float, default=600)
    args = parser.parse_args(argv)
    report = {'schema': 1, 'version': VERSION, 'startedAt': timestamp(), 'ok': False, 'status': 'in_progress',
              'scope': 'Independent Mac52 public delivery after this job publisher',
              'fullAcceptance': False, 'physicalPhoneVerified': False, 'freshPublisherInstallVerified': False,
              'siteVerified': False, 'websiteVerified': False, 'installerBytesSaved': False,
              'windowsLinuxInstallerBytesRequested': False, 'upstreamInstallerBytesRequested': False}
    # Preserve an explicitly incomplete receipt even if the runner terminates
    # this step. Ordinary failures below replace it with the detailed report.
    need(args.output.resolve() not in {args.pin.resolve(), args.publisher_receipt.resolve()},
         'Output must not overwrite either input')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    try:
        need(0 < args.wait_seconds <= 900 and 1 <= args.poll_seconds <= 30
             and 0 < args.timeout <= 60 and 0 < args.download_deadline <= 900, 'Invalid bounded time budgets')
        context = report['publisherContext'] = check_context(os.environ)
        pin, pin_meta = local_json(args.pin)
        check_pin(pin)
        root = Path(__file__).resolve().parents[1]
        need(args.pin.resolve() == root / PIN_PATH, 'Pin must be the committed publisher pin')
        committed = subprocess.run(['git', '-C', str(root), 'show', context['commit'] + ':' + PIN_PATH],
                                   check=True, capture_output=True, timeout=30).stdout
        need(sha(committed) == pin_meta['sha256'], 'Pin differs from current immutable publisher commit')
        receipt, receipt_meta = local_json(args.publisher_receipt)
        payload = check_publisher(pin, pin_meta['sha256'], receipt, context)
        report.update({'pin': {**pin_meta, 'source': pin['source'], 'sourceRun': pin['run'],
                               'sourceAttempt': pin['attempt'], 'files': pin['files']},
                       'publisherReceipt': receipt_meta})
        reader = Reader(args.timeout, args.download_deadline, os.environ.get('MOUSE_PUBLIC_GITHUB_TOKEN') or None)
        verify_public(reader, pin, receipt, context, payload, args, report)
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = {'type': type(error).__name__, 'message': str(error)[:1000]}
    report['finishedAt'] = timestamp()
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'ok': report['ok'], 'status': report['status'], 'output': str(args.output),
                      'error': report.get('error')}, ensure_ascii=False), flush=True)
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
