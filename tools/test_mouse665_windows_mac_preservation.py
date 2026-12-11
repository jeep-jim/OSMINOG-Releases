"""Synthetic Mac preservation regressions; these fixtures do not prove native acceptance."""
import base64
import binascii
import copy
from contextlib import ExitStack
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


B = load('mac_preservation_fixture_helpers', 'test_mouse665_windows_publish.py')
P = B.P
S = load('mac_preservation_site_tests', 'mouse665-windows-site.py')
R = load('mac_preservation_source_review_tests', 'mouse665-windows-source-review.py')


def encoded_blob(value):
    raw = json.dumps(value, sort_keys=True, indent=2).encode() + b'\n'
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    return {'sha': blob, 'encoding': 'base64', 'size': len(raw), 'content': base64.b64encode(raw).decode()}


class Response(io.BytesIO):
    def __init__(self, url, body=b'', status=200, headers=None):
        super().__init__(body)
        self.url, self.status = url, status
        self.headers = {'Content-Length': str(len(body)), **(headers or {})}

    def geturl(self):
        return self.url


class CurrentMacFixture:
    """Mock transport only: all feed, release, website and byte readers run unchanged."""
    def __init__(self):
        self.package = b'Synthetic current Mac66 package bytes.\n' * 100
        digest = hashlib.sha256(self.package).hexdigest()
        self.feed = {'schema': 1, 'version': '6.0.66', 'platform': 'darwin', 'arch': 'arm64',
                     'source': '6' * 40, 'sourceRun': 66, 'sourceAttempt': 1, 'publisher': '7' * 40,
                     'size': len(self.package), 'digest': 'sha256:' + digest, 'prerelease': True,
                     'freshPublisherInstallVerified': True, 'physicalPhoneVerified': False,
                     'fullAcceptance': False, 'publishedAt': '2026-12-11T01:00:00Z',
                     'url': f'https://github.com/{P.RELEASE_REPO}/releases/download/quadro-macos-v6.0.66-arm64/Mouse-Browser-6.0.66-mac-arm64.dmg'}
        self.feeds = {'macos': self.feed}
        for kind, version, name in [('windows', '6.0.56', 'Mouse-Browser-6.0.56-Windows-x64.exe'),
                                    ('linux', '6.0.42', 'Mouse-Browser-6.0.42-Linux-x64.AppImage'),
                                    ('android', '6.0.67', 'Mouse-Browser-6.0.67-Android.apk')]:
            self.feeds[kind] = {'version': version, 'url': 'https://example.invalid/' + name,
                                'size': 4096, 'digest': 'sha256:' + 'a' * 64}
        self.feeds['androidTv'] = {'version': P.TV_DOWNLOAD['version'], 'url': 'https://example.invalid/' + P.TV_DOWNLOAD['filename'],
                                   'size': P.TV_DOWNLOAD['size'], 'digest': 'sha256:' + P.TV_DOWNLOAD['sha256']}
        self.records = {P.FEEDS[kind]: encoded_blob(feed) for kind, feed in self.feeds.items()}
        self.records['registry.json'] = encoded_blob({'synthetic': True})
        self.state = {'commit': '8' * 40, 'tree': '9' * 40,
                      'blobs': {path: row['sha'] for path, row in self.records.items()},
                      'leaves': {path: ['100644', 'blob', row['sha']] for path, row in self.records.items()}}
        self.expected = {kind: {'platform': kind, 'version': feed['version'], 'filename': feed['url'].rsplit('/', 1)[-1],
                                'url': '/downloads/' + feed['url'].rsplit('/', 1)[-1], 'size': feed['size'],
                                'sha256': feed['digest'][7:]} for kind, feed in self.feeds.items() if kind != 'androidTv'}
        self.catalog = {'schema': 1, 'version': '6.0.66', 'files': [self.expected[k] for k in ('macos', 'windows', 'linux')],
                        'android': self.expected['android'], 'androidTv': copy.deepcopy(P.TV_DOWNLOAD)}
        self.tag = 'quadro-macos-v6.0.66-arm64'
        self.release = {'id': 166, 'tag_name': self.tag, 'target_commitish': self.feed['publisher'],
                        'name': 'Synthetic Mac66 fixture', 'body': 'Synthetic fixture only.', 'draft': False,
                        'prerelease': True, 'published_at': self.feed['publishedAt'],
                        'assets': [{'id': 266, 'name': self.expected['macos']['filename'], 'size': len(self.package),
                                    'digest': self.feed['digest'], 'state': 'uploaded', 'browser_download_url': self.feed['url'],
                                    'created_at': self.feed['publishedAt'], 'updated_at': self.feed['publishedAt']}]}
        self.tag_ref = {'ref': 'refs/tags/' + self.tag, 'object': {'type': 'commit', 'sha': self.feed['publisher']}}
        self.api_overrides, self.requests = {}, []
        self.github_body, self.website_body = self.package, self.package
        self.catalog_after, self.final_state = None, self.state
        self.site_headers = {'Cache-Control': 'no-cache', 'Content-Disposition': 'attachment'}
        self.catalog_reads = 0

    def api(self, endpoint, **kwargs):
        if endpoint in self.api_overrides:
            return copy.deepcopy(self.api_overrides[endpoint])
        base = f'repos/{P.RELEASE_REPO}'
        if endpoint == f'{base}/releases/tags/{self.tag}':
            return copy.deepcopy(self.release)
        if endpoint == f'{base}/git/ref/tags/{self.tag}':
            return copy.deepcopy(self.tag_ref)
        for path, row in self.records.items():
            if endpoint == f'{base}/contents/{path}?ref={self.state["commit"]}':
                return {'type': 'file', **copy.deepcopy(row)}
            if endpoint == f'{base}/git/blobs/{row["sha"]}':
                return copy.deepcopy(row)
        if endpoint == f'{base}/git/ref/heads/main':
            return {'ref': 'refs/heads/main', 'object': {'type': 'commit', 'sha': self.final_state['commit']}}
        if endpoint == f'{base}/git/commits/{self.final_state["commit"]}':
            return {'sha': self.final_state['commit'], 'tree': {'sha': self.final_state['tree']}}
        if endpoint == f'{base}/git/trees/{self.final_state["tree"]}?recursive=1':
            return {'sha': self.final_state['tree'], 'truncated': False,
                    'tree': [{'path': path, 'mode': item[0], 'type': item[1], 'sha': item[2]}
                             for path, item in self.final_state['leaves'].items()]}
        raise AssertionError('Unexpected API call: ' + endpoint)

    def page(self, path):
        lang = 'en' if path == '/en/' else 'ru'
        return ('<html lang="' + lang + '">' + ''.join(
            '<a class="download" data-platform="' + kind + '" href="' + row['url'] + '" download="' + row['filename'] + '"></a>'
            '<span data-download-version="' + kind + '">v' + row['version'] + '</span>'
            for kind, row in self.expected.items() if kind != 'android') + '</html>').encode()

    def http(self, request, **kwargs):
        url, method = request.full_url, request.get_method()
        byte_range = request.get_header('Range')
        self.requests.append((method, url, byte_range))
        if url == self.feed['url']:
            return Response(url, self.github_body)
        package_url = S.ORIGIN + self.expected['macos']['url']
        if url == package_url:
            headers = {**self.site_headers, 'Content-Length': str(len(self.package))}
            if method == 'HEAD':
                return Response(url, headers=headers)
            if byte_range:
                return Response(url, self.package[:1024], status=206,
                                headers={**headers, 'Content-Range': f'bytes 0-1023/{len(self.package)}'})
            return Response(url, self.website_body, headers=headers)
        if url == S.ORIGIN + '/downloads.json':
            self.catalog_reads += 1
            body = self.catalog_after if self.catalog_reads > 1 and self.catalog_after is not None else self.catalog
            return Response(url, json.dumps(body).encode(), headers=self.site_headers)
        if url == S.ORIGIN + '/downloads-current.js':
            return Response(url, b'window.MOUSE_DOWNLOADS_CURRENT = ' + json.dumps(self.catalog).encode() + b';')
        if url in [S.ORIGIN + path for path in ('/', '/ru/', '/en/')]:
            return Response(url, self.page(url[len(S.ORIGIN):]))
        raise AssertionError('Unexpected HTTP request: ' + method + ' ' + url)

    def transport(self):
        stack = ExitStack()
        stack.enter_context(patch.object(P, 'api', side_effect=self.api))
        stack.enter_context(patch('urllib.request.urlopen', side_effect=self.http))
        opener = stack.enter_context(patch('urllib.request.build_opener'))
        opener.return_value.open.side_effect = self.http
        return stack


class HistoricalFeedTests(unittest.TestCase):
    def test_original_blob_bytes_and_declared_identity_are_verified(self):
        feed = {'schema': 1, 'version': '6.0.65'}
        row = encoded_blob(feed)
        # GitHub may wrap the base64 string; the decoded original bytes remain exact.
        row['content'] = '\n'.join(row['content'][i:i+8] for i in range(0, len(row['content']), 8))
        with patch.object(P, 'api', return_value=row) as api:
            self.assertEqual(P.read_historical_feed(row['sha']), feed)
        api.assert_called_once_with(f'repos/{P.RELEASE_REPO}/git/blobs/{row["sha"]}')

    def test_historical_blob_rejects_changed_size_hash_encoding_and_content(self):
        good = encoded_blob({'schema': 1, 'version': '6.0.65'})
        mutations = {
            'wrong identity': lambda r: r.update(sha='f' * 40),
            'wrong encoding': lambda r: r.update(encoding='utf-8'),
            'bool size': lambda r: r.update(size=True),
            'empty': lambda r: r.update(size=0),
            'oversized': lambda r: r.update(size=65537),
            'declared length': lambda r: r.update(size=r['size'] + 1),
            'changed exact bytes': lambda r: r.update(content=base64.b64encode(base64.b64decode(r['content']).replace(b'65', b'64')).decode()),
            'invalid base64': lambda r: r.update(content='!not-base64!'),
        }
        for name, mutate in mutations.items():
            bad = copy.deepcopy(good)
            mutate(bad)
            with self.subTest(name=name), patch.object(P, 'api', return_value=bad), self.assertRaises((ValueError, binascii.Error)):
                P.read_historical_feed(good['sha'])
        with patch.object(P, 'api') as api, self.assertRaises(ValueError):
            P.read_historical_feed('unreviewed')
        api.assert_not_called()


class HistoricalMacFixture(CurrentMacFixture):
    """The old receipts travel through real ZIP identity/extraction and receipt checks."""
    def __init__(self, directory):
        super().__init__()
        self.pin = B.ready_pin()
        self.pin['protectedFeeds'] = {path: self.state['blobs'][path] for path in P.PROTECTED_FEEDS}
        self.old_package = b'Synthetic historical Mac65 package bytes.\n' * 100
        self.pin['macosPublished']['package'] = {'size': len(self.old_package),
                                               'sha256': hashlib.sha256(self.old_package).hexdigest()}
        self.directory = Path(directory)
        (self.anchor, self.old_feed, _, self.receipt, self.website,
         self.save_receipts) = B.mac_fixture(self.directory, self.pin)
        self.old_blob = encoded_blob(self.old_feed)
        self.anchor['feedBlob'] = self.old_blob['sha']
        self.receipt['registryAfter']['blobs'][P.MAC['feed']] = self.anchor['feedBlob']
        self.old_tag_ref = {'ref': 'refs/tags/' + P.MAC['tag'],
                            'object': {'type': 'commit', 'sha': self.anchor['publisher']}}
        self.old_release = {'id': self.anchor['releaseId'], 'tag_name': P.MAC['tag'],
                            'target_commitish': self.anchor['publisher'], 'name': 'Synthetic historical Mac65',
                            'body': 'Synthetic fixture only.', 'draft': False, 'prerelease': True,
                            'published_at': self.old_feed['publishedAt'],
                            'assets': [{'id': 265, 'name': P.MAC['package'], 'size': len(self.old_package),
                                        'digest': self.old_feed['digest'], 'state': 'uploaded',
                                        'browser_download_url': self.old_feed['url'],
                                        'created_at': self.old_feed['publishedAt'], 'updated_at': self.old_feed['publishedAt']}]}
        base = f'repos/{P.RELEASE_REPO}'
        self.api_overrides[f'{base}/git/blobs/{self.old_blob["sha"]}'] = self.old_blob
        self.api_overrides[f'{base}/releases/tags/{P.MAC["tag"]}'] = self.old_release
        self.api_overrides[f'{base}/git/ref/tags/{P.MAC["tag"]}'] = self.old_tag_ref
        with patch.object(P, 'api', side_effect=self.api):
            self.old_snapshot = P.release_snapshot(P.MAC['tag'], self.anchor['publisher'])
        self.anchor['releaseSnapshotSHA256'] = P.json_sha(self.old_snapshot)
        self.source_endpoint = f'repos/{P.SOURCE_REPO}/actions/runs/42/attempts/1'
        self.publisher_endpoint = f'{base}/actions/runs/51/attempts/1'
        self.api_overrides[self.source_endpoint] = B.run_record(P.SOURCE_REPO, self.anchor['source'], 42, 1,
                                                                P.MAC['sourceBranch'], P.MAC['sourceWorkflow'])
        self.api_overrides[self.publisher_endpoint] = B.run_record(P.RELEASE_REPO, self.anchor['publisher'], 51, 1,
                                                                   P.MAC['branch'], P.MAC['workflow'])
        for key, row in self.anchor['publication']['jobs'].items():
            self.api_overrides[f'{base}/actions/jobs/{row["id"]}'] = {
                'id': row['id'], 'name': key, 'labels': [row['runner']], 'run_id': 51, 'run_attempt': 1,
                'head_sha': self.anchor['publisher'], 'status': 'completed', 'conclusion': 'success',
                'started_at': '2026-12-07T08:00:00Z' if key != 'website' else '2026-12-07T08:10:00Z',
                'completed_at': '2026-12-07T08:09:00Z' if key != 'website' else '2026-12-07T08:20:00Z'}
        for tag in P.PREDECESSOR_TAGS:
            self.api_overrides[f'{base}/releases/tags/{tag}'] = {
                **self.old_release, 'tag_name': tag, 'assets': [], 'target_commitish': P.PREDECESSOR_TAG_COMMITS[tag]}
            self.api_overrides[f'{base}/git/ref/tags/{tag}'] = {
                'ref': 'refs/tags/' + tag, 'object': {'type': 'commit', 'sha': P.PREDECESSOR_TAG_COMMITS[tag]}}
        self.archives = {}
        self.refresh_archives()

    def refresh_archives(self):
        self.save_receipts()
        for purpose, item in self.anchor['publication']['artifacts'].items():
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as bundle:
                for name in item['members']:
                    bundle.writestr(name, (self.directory / purpose / name).read_bytes())
            raw = buffer.getvalue()
            item.update(size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            self.archives[item['id']] = raw
            created = '2026-12-07T08:03:00Z' if purpose == 'publication' else '2026-12-07T08:12:00Z'
            self.api_overrides[f'repos/{P.RELEASE_REPO}/actions/artifacts/{item["id"]}'] = {
                'id': item['id'], 'name': item['name'], 'expired': False,
                'size_in_bytes': item['size'], 'digest': 'sha256:' + item['sha256'],
                'workflow_run': {'id': 51, 'head_sha': self.anchor['publisher'], 'repository_id': 1, 'head_repository_id': 1},
                'created_at': created, 'updated_at': created}

    def http(self, request, **kwargs):
        if request.full_url == self.old_feed['url']:
            self.requests.append((request.get_method(), request.full_url, request.get_header('Range')))
            return Response(request.full_url, self.old_package)
        return super().http(request, **kwargs)

    def download(self, command, **kwargs):
        if command[:2] != ['gh', 'api'] or len(command) != 3 or not command[2].endswith('/zip'):
            raise AssertionError('Unexpected subprocess command: ' + str(command))
        artifact_id = int(command[2].split('/')[-2])
        kwargs['stdout'].write(self.archives[artifact_id])

    def transport(self):
        stack = super().transport()
        stack.enter_context(patch.object(P, 'verify_checkout'))  # Local Git checkout boundary only.
        stack.enter_context(patch.object(P.subprocess, 'run', side_effect=self.download))
        return stack


class HistoricalMacRequiredTests(unittest.TestCase):
    def test_current66_preserves_complete_historical65_source_jobs_zip_receipts_and_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture = HistoricalMacFixture(root / 'fixtures')
            with fixture.transport():
                result = P.verify_published_macos(fixture.pin, fixture.state, root / 'proof', root)
            self.assertEqual(result['feed']['version'], '6.0.65')
            self.assertEqual(result['preservedMacos']['feed']['version'], '6.0.66')
            self.assertEqual(set(result['jobs']), set(P.MAC_JOB_RUNNERS))
            self.assertEqual(result['anchor'], fixture.anchor)
            self.assertEqual(P.read(root / 'proof/publication/receipt.json'), fixture.receipt)
            self.assertEqual(P.read(root / 'proof/website/public-downloads.json'), fixture.website)
            for feed in (fixture.old_feed, fixture.feed):
                self.assertIn(('GET', feed['url'], None), fixture.requests)

    def test_historical_receipt_failures_remain_fatal_after_exact_rehash_and_repack(self):
        mutations = {
            'missing owner continuity': lambda f: f.receipt.pop('ownerContinuityVerified'),
            'missing signed-in upgrade': lambda f: f.receipt.pop('actualSignedIn64UpgradeVerified'),
            'failed fresh installation': lambda f: f.receipt.update(freshPublisherInstallVerified=False),
            'wrong old source': lambda f: f.receipt.update(source='a' * 40),
            'current feed cannot replace historical receipt feed': lambda f: f.receipt['feedIntent']['feeds'].update(macos=f.feed),
            'failed website full GET': lambda f: f.website['websiteInstallers']['macos'].update(anonymousFullGet=False),
            'wrong old website package': lambda f: f.website['websiteInstallers']['macos'].update(sha256='a' * 64),
            'missing website metadata recheck': lambda f: f.website.pop('metadataRecheckedAfterFullDownloads'),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                fixture = HistoricalMacFixture(root / 'fixtures')
                mutate(fixture)
                fixture.refresh_archives()
                with fixture.transport(), self.assertRaises(ValueError):
                    P.verify_published_macos(fixture.pin, fixture.state, root / 'proof', root)
                self.assertNotIn(('GET', fixture.feed['url'], None), fixture.requests)

    def test_failed_historical_source_publication_or_fresh_job_cannot_be_replaced_by_current66(self):
        mutations = {
            'source failed': lambda f: f.api_overrides[f.source_endpoint].update(conclusion='failure'),
            'publisher failed': lambda f: f.api_overrides[f.publisher_endpoint].update(conclusion='failure'),
            'fresh job failed': lambda f: f.api_overrides[
                f'repos/{P.RELEASE_REPO}/actions/jobs/{f.anchor["publication"]["jobs"]["fresh-macos"]["id"]}'].update(conclusion='failure'),
            'website job failed': lambda f: f.api_overrides[
                f'repos/{P.RELEASE_REPO}/actions/jobs/{f.anchor["publication"]["jobs"]["website"]["id"]}'].update(conclusion='failure'),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                fixture = HistoricalMacFixture(root / 'fixtures')
                mutate(fixture)
                with fixture.transport(), self.assertRaises(ValueError):
                    P.verify_published_macos(fixture.pin, fixture.state, root / 'proof', root)
                self.assertFalse((root / 'proof').exists())

    def test_repeated_preservation_snapshots_cover_both_mac65_and_current66(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = HistoricalMacFixture(Path(temp))
            with fixture.transport():
                before = P.predecessor_state(fixture.pin)
                self.assertEqual(set(before), set(P.PREDECESSOR_TAGS) | {P.MAC['tag'], fixture.tag})
                fixture.release['assets'][0]['digest'] = 'sha256:' + 'a' * 64
                self.assertNotEqual(P.predecessor_state(fixture.pin), before)
                fixture.tag_ref['object']['sha'] = 'a' * 40
                with self.assertRaises(ValueError):
                    P.predecessor_state(fixture.pin)


class CurrentMacPreservationTests(unittest.TestCase):
    def test_current_mac66_checks_release_tag_asset_full_downloads_and_live_catalog(self):
        fixture = CurrentMacFixture()
        with fixture.transport():
            result = P.verify_current_macos_website(fixture.state, B.ready_pin()['macosPublished'])
        self.assertEqual(result['feed'], fixture.feed)
        self.assertEqual(result['feedBlob'], fixture.state['blobs'][P.MAC['feed']])
        self.assertEqual(result['releaseSnapshot']['tagObject']['sha'], fixture.feed['publisher'])
        self.assertTrue(result['githubInstaller']['anonymousFullGet'])
        self.assertTrue(result['websiteInstaller']['anonymousFullGet'])
        self.assertTrue(result['websiteInstaller']['headVerified'])
        self.assertTrue(result['websiteInstaller']['rangeVerified'])
        site_url = S.ORIGIN + fixture.expected['macos']['url']
        self.assertIn(('GET', fixture.feed['url'], None), fixture.requests)
        for method, byte_range in [('HEAD', None), ('GET', None), ('GET', 'bytes=0-1023')]:
            self.assertIn((method, site_url, byte_range), fixture.requests)
        self.assertEqual(fixture.catalog_reads, 2)

    def test_malformed_or_rollback_current_feed_is_rejected(self):
        base = CurrentMacFixture().feed
        mutations = {
            **{'version ' + str(value): lambda f, value=value: f.update(version=value)
               for value in ('6.0.64', '5.99.99', '6.0.066', '6.0.66-rc.1', '6.0', '6.0.66.0', None, 66)},
            'boolean schema': lambda f: f.update(schema=True),
            'float schema': lambda f: f.update(schema=1.0),
            'foreign URL': lambda f: f.update(url=f['url'].replace('github.com', 'example.invalid')),
            'wrong filename': lambda f: f.update(url=f['url'].replace('6.0.66-mac', '6.0.65-mac')),
            'wrong platform': lambda f: f.update(platform='win32'),
            'wrong arch': lambda f: f.update(arch='x64'),
            'unverified fresh install': lambda f: f.update(freshPublisherInstallVerified=False),
            'numeric acceptance': lambda f: f.update(fullAcceptance=0),
            'boolean run': lambda f: f.update(sourceRun=True),
            'missing source': lambda f: f.pop('source'),
            'wrong publisher': lambda f: f.update(publisher='not-a-sha'),
            'boolean size': lambda f: f.update(size=True),
            'zero size': lambda f: f.update(size=0),
            'missing digest prefix': lambda f: f.update(digest='a' * 64),
            'uppercase digest': lambda f: f.update(digest='sha256:' + 'A' * 64),
        }
        for name, mutate in mutations.items():
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.subTest(name=name), self.assertRaises((ValueError, TypeError, KeyError)):
                P.preserved_macos_identity(bad)

    def test_release_and_package_mismatches_fail_real_readers(self):
        mutations = {
            'tag moved': lambda f: f.tag_ref['object'].update(sha='a' * 40),
            'draft release': lambda f: f.release.update(draft=True),
            'wrong publication time': lambda f: f.release.update(published_at='2026-12-10T00:00:00Z'),
            'wrong release type': lambda f: f.release.update(prerelease=False),
            'missing asset': lambda f: f.release.update(assets=[]),
            'duplicate asset': lambda f: f.release['assets'].append(copy.deepcopy(f.release['assets'][0])),
            'incomplete upload': lambda f: f.release['assets'][0].update(state='new'),
            'wrong asset size': lambda f: f.release['assets'][0].update(size=1),
            'wrong asset hash': lambda f: f.release['assets'][0].update(digest='sha256:' + 'a' * 64),
            'wrong asset URL': lambda f: f.release['assets'][0].update(browser_download_url='https://example.invalid/file.dmg'),
            'truncated GitHub bytes': lambda f: setattr(f, 'github_body', f.package[:-1]),
            'changed GitHub bytes': lambda f: setattr(f, 'github_body', b'X' + f.package[1:]),
            'truncated website bytes': lambda f: setattr(f, 'website_body', f.package[:-1]),
            'changed website bytes': lambda f: setattr(f, 'website_body', b'X' + f.package[1:]),
            'no attachment': lambda f: f.site_headers.update({'Content-Disposition': 'inline'}),
            'no cache policy': lambda f: f.site_headers.update({'Cache-Control': 'public'}),
            'wrong catalog Mac': lambda f: f.catalog['files'][0].update(version='6.0.65'),
            'Android incorrectly controls catalog version': lambda f: f.catalog.update(version='6.0.67'),
            'TV removed': lambda f: f.catalog.pop('androidTv'),
            'catalog changes during full download': lambda f: setattr(f, 'catalog_after', {**f.catalog, 'version': '6.0.67'}),
            'registry changes during full download': lambda f: setattr(f, 'final_state', {**f.state, 'commit': 'a' * 40}),
        }
        for name, mutate in mutations.items():
            fixture = CurrentMacFixture()
            mutate(fixture)
            with self.subTest(name=name), fixture.transport(), self.assertRaises(ValueError):
                P.verify_current_macos_website(fixture.state, B.ready_pin()['macosPublished'])

    def test_wrong_current_protected_blob_stops_before_network(self):
        pin = B.ready_pin()
        pin['protectedFeeds'][P.MAC['feed']] = '6' * 40
        state = {'blobs': {P.MAC['feed']: '7' * 40}}
        with tempfile.TemporaryDirectory() as temp, patch.object(P, 'verify_checkout'), patch.object(P, 'api') as api:
            with self.assertRaisesRegex(ValueError, 'Current protected Mac channel changed'):
                P.verify_published_macos(pin, state, Path(temp) / 'proof', Path(temp))
            api.assert_not_called()

    def test_new_current_blob_is_pinned_independently_of_historical_anchor(self):
        pin = B.ready_pin()
        pin['protectedFeeds'][P.MAC['feed']] = '6' * 40
        self.assertEqual(B.configure(pin), pin)
        state = {'blobs': {**pin['protectedFeeds'], P.KINDS['windows']['feed']: P.KINDS['windows']['previousBlob']}}
        P.validate_previous_registry(state, pin)
        state['blobs'][P.MAC['feed']] = pin['macosPublished']['feedBlob']
        with self.assertRaisesRegex(ValueError, 'protected current channel changed'):
            P.validate_previous_registry(state, pin)
        prerequisite = {key: copy.deepcopy(pin[key]) for key in ('schema', 'version', 'readiness', 'macosPublished', 'protectedFeeds')}
        for row in prerequisite['macosPublished']['publication']['artifacts'].values():
            row.pop('members')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'prerequisite.json'
            P.write(path, prerequisite)
            self.assertEqual(R.check_prerequisite(path), prerequisite)
            for mutate in (lambda value: value['macosPublished']['publication']['jobs'].pop('fresh-macos'),
                           lambda value: value['macosPublished']['publication']['artifacts'].pop('website'),
                           lambda value: value['protectedFeeds'].pop(P.MAC['feed'])):
                bad = copy.deepcopy(prerequisite)
                mutate(bad)
                P.write(path, bad)
                with self.assertRaises(ValueError):
                    R.check_prerequisite(path)


class CatalogVersionTests(unittest.TestCase):
    def test_version_is_numeric_maximum_of_desktops_with_android_excluded(self):
        cases = [('6.0.66', '6.0.65', '6.0.42', '6.0.67', '6.0.66'),
                 ('6.0.9', '6.0.65', '6.0.42', '999.0.0', '6.0.65'),
                 ('6.0.66', '6.0.65', '6.1.0', '999.0.0', '6.1.0')]
        for mac, windows, linux, android, maximum in cases:
            fixture = CurrentMacFixture()
            for key, version in zip(('macos', 'windows', 'linux', 'android'), (mac, windows, linux, android)):
                fixture.expected[key]['version'] = version
            fixture.catalog['version'] = maximum
            with self.subTest(versions=(mac, windows, linux, android)):
                S.validate_catalog(fixture.catalog, fixture.expected)
                fixture.catalog['version'] = android
                with self.assertRaisesRegex(ValueError, 'schema/version'):
                    S.validate_catalog(fixture.catalog, fixture.expected)

    def test_invalid_desktop_version_and_record_replacement_still_fail(self):
        for bad in ('6.0.066', '6.0.66-rc.1', None, True, 66):
            fixture = CurrentMacFixture()
            fixture.expected['macos']['version'] = bad
            with self.subTest(version=bad), self.assertRaisesRegex(ValueError, 'desktop version'):
                S.validate_catalog(fixture.catalog, fixture.expected)
        fixture = CurrentMacFixture()
        fixture.catalog = copy.deepcopy(fixture.catalog)
        fixture.catalog['files'][0]['sha256'] = 'f' * 64
        with self.assertRaisesRegex(ValueError, 'exact Windows65'):
            S.validate_catalog(fixture.catalog, fixture.expected)


if __name__ == '__main__':
    unittest.main()
