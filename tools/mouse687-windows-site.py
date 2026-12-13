#!/usr/bin/env python3
"""Check the public Mouse Windows 6.0.87 update and website without publication credentials."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
import sys
import time
import urllib.request

SITE = 'https://mouse.black'
REPO = 'jeep-jim/OSMINOG-Releases'
RAW = f'https://raw.githubusercontent.com/{REPO}/main/'
WINDOWS_FEED = 'platforms/windows/mouse-x64/latest.json'
WINDOWS_VERSION = '6.0.87'
# SHA-256 of the complete public feeds from the pre-Windows87 main tree,
# c2b882d8122963c016300df28bf69d83c6b0033a. Do not derive these from the new catalog.
PRESERVED = {
    'macos': ('channels/mouse/macos-arm64.json',
              '634bbf7ea9796acd4a2fb1fe41f2eea639793b1b0f6ac1571ab64bc9c774b895'),
    'linux': ('platforms/linux/mouse-x64/latest.json',
              '9050339d31fcfee0a4af3a40c08e75ce73932603e3c003ba13f0d273ee292306'),
    'android': ('channels/mouse/home-android.json',
                '1af866f684c8e93b40a9f84541696bb8488b175700f89b47ddaf3ab5e6444e73'),
    'androidTv': ('platforms/android/mouse-tv/latest.json',
                  '7befb4b117c4e869ca74de15a50adf42b5ec0228bb1a79d7533d838a59c23999'),
}
PAGES = ('/', '/ru/', '/en/')
DESKTOP = ('macos', 'windows', 'linux')


def require(ok, message):
    if not ok:
        raise ValueError(message)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, *args, **kwargs):
        raise ValueError('Redirect on ' + req.full_url)


def request(url, method='GET', **headers):
    require(url.startswith((SITE + '/', RAW)), 'Unexpected verification endpoint')
    req = urllib.request.Request(url, method=method, headers={
        'User-Agent': 'Mouse-Windows87-public-check', 'Cache-Control': 'no-cache',
        'Accept-Encoding': 'identity', **headers})
    return urllib.request.build_opener(NoRedirect()).open(req, timeout=60)


def metadata(url):
    limit = 2 * 1024**2 if url in [SITE + path for path in PAGES] else 65536
    with request(url) as response:
        require(response.status == 200 and response.geturl() == url, 'Invalid response on ' + url)
        if url.startswith(SITE + '/'):
            require('no-cache' in response.headers.get('Cache-Control', '').lower(), 'Cache policy on ' + url)
        data = response.read(limit + 1)
        require(0 < len(data) <= limit, 'Invalid metadata length on ' + url)
        return data


def download_record(kind, feed):
    name = feed['url'].rsplit('/', 1)[-1]
    return {'platform': kind, 'version': feed['version'], 'filename': name,
            'url': '/downloads/' + name, 'size': feed['size'],
            'sha256': feed['digest'].removeprefix('sha256:')}


class Buttons(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.labels = {}, {}
        self.key = self.lang = None
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'html':
            self.lang = values.get('lang')
        if tag == 'script':
            self.scripts.append(values.get('src'))
        if tag == 'a' and 'download' in values.get('class', '').split() and 'data-platform' in values:
            kind = values['data-platform']
            require(kind not in self.links and 'hidden' not in values, 'Duplicate or hidden download link')
            self.links[kind] = values
        if tag == 'span' and 'data-download-version' in values:
            self.key = values['data-download-version']
            require(self.key not in self.labels and 'hidden' not in values, 'Duplicate or hidden version')
            self.labels[self.key] = ''

    def handle_data(self, text):
        if self.key is not None:
            self.labels[self.key] += text

    def handle_endtag(self, tag):
        if tag == 'span':
            self.key = None


def check_page(path, raw, expected):
    page = Buttons()
    page.feed(raw.decode('utf-8'))
    page.close()
    require(page.lang == ('en' if path == '/en/' else 'ru'), 'Wrong language on ' + path)
    require(page.scripts.count('/downloads-current.js') == 1, 'Missing catalog script on ' + path)
    require(set(page.links) == set(page.labels) == set(DESKTOP), 'Incomplete download buttons on ' + path)
    for kind in DESKTOP:
        link, item = page.links[kind], expected[kind]
        require(link.get('href') == item['url'] and link.get('download') == item['filename']
                and item['version'] in link.get('aria-label', '')
                and page.labels[kind].strip() == 'v' + item['version'], f'Stale {kind} button on {path}')


def snapshot(sha256, size):
    # Read the same canonical paths as existing clients and the public website.
    windows = metadata(RAW + WINDOWS_FEED)
    feed = json.loads(windows)
    name = f'Mouse-Browser-{WINDOWS_VERSION}-Windows-x64.exe'
    url = f'https://github.com/{REPO}/releases/download/mouse-windows-v{WINDOWS_VERSION}-x64/{name}'
    require(isinstance(feed, dict) and feed.get('schema') == 1 and feed.get('version') == WINDOWS_VERSION
            and feed.get('platform') == 'win32' and feed.get('arch') == 'x64' and feed.get('url') == url
            and type(feed.get('size')) is int and feed['size'] == size and feed.get('digest') == 'sha256:' + sha256,
            'Windows feed does not identify the new installer')
    expected = {'windows': download_record('windows', feed)}
    paths = [RAW + path for path, digest in PRESERVED.values()]
    paths += [SITE + path for path in ('/downloads.json', '/downloads-current.js', *PAGES)]
    with ThreadPoolExecutor(max_workers=5) as pool:
        observed = dict(zip(paths, pool.map(metadata, paths), strict=True))
    for kind, (path, digest) in PRESERVED.items():
        raw = observed[RAW + path]
        if hashlib.sha256(raw).hexdigest() != digest:
            raise RuntimeError('Preserved feed changed: ' + path)
        expected[kind] = download_record(kind, json.loads(raw))
    catalog = {'schema': 1, 'version': expected['macos']['version'], 'files': [expected[k] for k in DESKTOP],
               'android': expected['android'], 'androidTv': expected['androidTv']}
    require(json.loads(observed[SITE + '/downloads.json']) == catalog, 'Public downloads.json differs')
    script = re.fullmatch(rb'\s*window\.MOUSE_DOWNLOADS_CURRENT\s*=\s*(\{.*\})\s*;\s*',
                          observed[SITE + '/downloads-current.js'], re.S)
    require(script and json.loads(script[1]) == catalog, 'Public downloads-current.js differs')
    for path in PAGES:
        check_page(path, observed[SITE + path], expected)
    return hashlib.sha256(windows).hexdigest(), expected


def installer(item):
    url, size = SITE + item['url'], item['size']
    start = time.monotonic()
    digest, total, prefix = hashlib.sha256(), 0, b''
    for method in ('HEAD', 'GET'):
        with request(url, method=method) as response:
            require(response.geturl() == url and response.status == 200
                    and response.headers.get('Content-Length') == str(size)
                    and response.headers.get_content_disposition() == 'attachment', f'{method} headers differ on {url}')
            if method == 'HEAD':
                continue
            while block := response.read1(1024**2):
                require(time.monotonic() - start < 900, 'Download deadline exceeded on ' + url)
                total += len(block)
                require(total <= size, 'Oversized package on ' + url)
                digest.update(block)
                if len(prefix) < 1024:
                    prefix += block[:1024 - len(prefix)]
    require(total == size and digest.hexdigest() == item['sha256'], 'Full size or SHA-256 differs on ' + url)
    with request(url, Range='bytes=0-1023') as response:
        require(response.status == 206 and response.geturl() == url
                and response.headers.get('Content-Range') == f'bytes 0-1023/{size}'
                and response.read(1025) == prefix, 'Range differs on ' + url)
    return {'url': url, 'size': total, 'sha256': digest.hexdigest(), 'head': True, 'fullGet': True,
            'range': True, 'elapsedSeconds': round(time.monotonic() - start, 2)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sha256', type=str.lower, required=True)
    parser.add_argument('--size', type=int, required=True)
    args = parser.parse_args()
    if not re.fullmatch('[a-f0-9]{64}', args.sha256) or not 1024 <= args.size <= 512 * 1024**2:
        parser.error('Expected the 64-digit EXE SHA-256 and its size in bytes (up to 512 MiB)')
    deadline = time.monotonic() + 900
    while True:
        try:
            before = snapshot(args.sha256, args.size)
            break
        except (ValueError, OSError, HTTPException) as exc:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError('Public feeds and website did not synchronize within 15 minutes') from exc
            print('Waiting for website synchronization:', exc, file=sys.stderr, flush=True)
            time.sleep(min(30, remaining))
    print('Verified public feeds, catalog, script and all three sets of buttons', file=sys.stderr, flush=True)
    feed_digest, expected = before
    kinds = ('windows', 'macos')
    with ThreadPoolExecutor(max_workers=2) as pool:
        files = dict(zip(kinds, pool.map(installer, (expected[kind] for kind in kinds)), strict=True))
    require(snapshot(args.sha256, args.size) == before, 'Public metadata changed during downloads')
    print(json.dumps({'pass': True, 'version': WINDOWS_VERSION, 'windowsFeedSHA256': feed_digest,
                      'pages': PAGES, 'catalogAndScript': True, 'installers': files,
                      'preserved': list(PRESERVED), 'metadataRechecked': True}))


if __name__ == '__main__':
    main()
