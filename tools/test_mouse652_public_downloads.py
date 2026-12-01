"""Synthetic HTTP fixtures test verifier refusal paths, not public availability."""
import contextlib
import copy
from email.message import Message
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import urllib.error
import urllib.parse
import urllib.request


spec = importlib.util.spec_from_file_location('mouse652_public_downloads', Path(__file__).with_name('mouse652-public-downloads.py'))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)


def encoded(data):
    return (json.dumps(data, sort_keys=True) + '\n').encode()


def identity(raw):
    return {'size': len(raw), 'sha256': P.sha(raw)}


class Response(io.BytesIO):
    def __init__(self, url, raw, status=200, headers=None):
        super().__init__(raw)
        self.url, self.status = url, status
        self.headers = Message()
        for key, value in (headers or {}).items():
            self.headers[key] = str(value)

    def geturl(self):
        return self.url


class Fixture:
    def __init__(self):
        self.dmg = b'Unit fixture only, not a real installer: ' + bytes(range(128))
        zip_bytes = b'Unit ZIP fixture only, not a real package.'
        build = encoded({'source': 'a' * 40, 'version': P.VERSION})
        source_sums = f'{P.sha(self.dmg)}  {P.DMG}\n{P.sha(zip_bytes)}  {P.ZIP}\n'.encode()
        self.pin = {'schema': 1, 'version': P.VERSION, 'source': 'a' * 40,
                    'workflow': '.github/workflows/mouse-macos-port52.yml', 'runner': 'macos-26',
                    'run': 123, 'attempt': 2, 'job': 321, 'artifact': 444, 'archiveSize': 1000,
                    'archiveSHA256': 'e' * 64, 'fullAcceptance': False, 'physicalPhoneVerified': False,
                    'nativeAndroidEmulatorVerified': True, 'nativeScrcpyEmulatorVerified': True,
                    'mainProcessWebRTCVerified': True, 'directUIVerified': True, 'easeUIVerified': True, 'routeUIVerified': True, 'stabilityUIVerified': True,
                    'files': {P.DMG: identity(self.dmg), P.ZIP: identity(zip_bytes),
                              'mouse-build.json': identity(build), 'SHA256SUMS.txt': identity(source_sums)}}
        self.context = {'commit': 'b' * 40, 'run': 456, 'attempt': 1}
        self.payload = {name: {'size': item['size'], 'digest': 'sha256:' + item['sha256']}
                        for name, item in self.pin['files'].items()}
        self.payload[P.ALIAS] = dict(self.payload[P.DMG])
        sums = source_sums + f'{P.sha(self.dmg)}  {P.ALIAS}\n'.encode()
        self.payload['SHA256SUMS.txt'] = {'size': len(sums), 'digest': 'sha256:' + P.sha(sums)}
        self.baseline = {'schema': 1, 'version': '6.0.51', 'files': []}
        for platform, version in (('macos', '6.0.51'), ('windows', '6.0.46'), ('linux', '6.0.42')):
            name = f'Mouse-Browser-{version}-' + P.SUFFIXES[platform]
            self.baseline['files'].append({'platform': platform, 'version': version, 'filename': name,
                                           'url': '/downloads/' + name, 'size': 48,
                                           'sha256': P.sha((platform * 20).encode())})
        self.current = copy.deepcopy(self.baseline)
        self.current['version'] = P.VERSION
        self.current['files'][0].update({'version': P.VERSION, 'filename': P.DMG,
                                         'url': '/downloads/' + P.DMG, **self.pin['files'][P.DMG]})
        previous_mac = self.baseline['files'][0]
        self.old_feed = {'schema': 1, 'platform': 'darwin', 'arch': 'arm64', 'version': '6.0.51',
                         'url': f'https://github.com/{P.REPOSITORY}/releases/download/quadro-macos-v6.0.51-arm64/{previous_mac["filename"]}',
                         'size': previous_mac['size'], 'digest': 'sha256:' + previous_mac['sha256']}
        self.feed = {'schema': 1, 'platform': 'darwin', 'arch': 'arm64', 'version': P.VERSION,
                     'url': P.UPSTREAM + P.DMG, 'size': len(self.dmg), 'digest': 'sha256:' + P.sha(self.dmg),
                     'publishedAt': '2026-11-30T20:00:00Z', 'prerelease': True, 'fullAcceptance': False,
                     'source': self.pin['source'], 'sourceRun': self.pin['run']}
        self.other_feeds = {}
        blobs = {path: 'c' * 40 for path in P.REGISTRY_PATHS}
        for item in self.baseline['files'][1:]:
            path, platform, prefix = P.OTHER_FEEDS[item['platform']]
            feed = {'schema': 1, 'platform': platform, 'arch': 'x64', 'version': item['version'],
                    'url': f'https://github.com/{P.REPOSITORY}/releases/download/{prefix}{item["version"]}-x64/{item["filename"]}',
                    'size': item['size'], 'digest': 'sha256:' + item['sha256']}
            self.other_feeds[path] = feed
            blobs[path] = P.blob(encoded(feed))
        self.tree = {'truncated': False, 'tree': [{'path': path, 'sha': digest,
                                                   'type': 'tree' if path in {'platforms', 'platforms/windows', 'platforms/linux'} else 'blob'}
                                                  for path, digest in blobs.items()]}
        self.tree['tree'].append({'path': P.CHANNEL, 'sha': P.blob(encoded(self.feed)), 'type': 'blob'})
        self.release = {'id': 777, 'tag_name': P.TAG, 'target_commitish': self.context['commit'],
                        'published_at': self.feed['publishedAt'], 'draft': False, 'prerelease': True,
                        'assets': [{'name': name, 'state': 'uploaded', 'browser_download_url': P.UPSTREAM + name, **value}
                                   for name, value in self.payload.items()]}
        previous = {'blob': P.blob(encoded(self.old_feed)), 'sha256': P.sha(encoded(self.old_feed)), 'data': self.old_feed}
        current = {'blob': P.blob(encoded(self.feed)), 'sha256': P.sha(encoded(self.feed)), 'data': self.feed}
        preserved = {'registryBlobs': dict(blobs)}
        for number in ('51', '50', '49'):
            preserved['mac' + number + 'Release'] = {'id': int(number), 'tag_name': 'quadro-macos-v6.0.' + number + '-arm64',
                'draft': False, 'prerelease': True, 'target_commitish': 'f' * 40,
                'assets': [{'name': 'Unit preserved asset fixture only'}]}
            preserved['mac' + number + 'TagObject'] = {'type': 'commit', 'sha': 'f' * 40}
        self.pin_hash = P.sha(encoded(self.pin))
        self.receipt = {'scope': 'owner-requested-online-macos-preview', 'version': P.VERSION,
                        'source': self.pin['source'], 'publisher': self.context['commit'], 'tag': P.TAG,
                        'channelActivated': True, 'otherPlatformsAndMac51And50And49Preserved': True,
                        'fullAcceptance': False, 'physicalPhoneVerified': False, 'websiteVerified': False,
                        'pin': {'sha256': self.pin_hash, 'data': copy.deepcopy(self.pin)}, 'releasePayload': self.payload,
                        'publishedRelease': self.release, 'previousChannel': previous,
                        'preservedBefore': copy.deepcopy(preserved), 'preservedAfter': copy.deepcopy(preserved),
                        'publicDmg': {'url': P.UPSTREAM + P.DMG, 'bytes': len(self.dmg),
                                      'sha256': P.sha(self.dmg), 'anonymousFullGet': True},
                        'channel': {'path': P.CHANNEL, 'url': P.RAW + P.CHANNEL, 'fullAcceptance': False,
                                    'commit': 'd' * 40, 'previous': previous, 'current': current}}
        self.requests, self.changes, self.catalog_reads = [], {}, 0

    def transport(self, request, timeout=None):
        url = P.public_url(request.full_url)
        method = request.get_method()
        self.requests.append({'url': url, 'fullUrl': request.full_url, 'method': method, 'headers': dict(request.header_items())})
        raw, status, headers = b'', 200, {'Content-Type': 'application/json'}
        baseline_url = f'https://raw.githubusercontent.com/{P.SOURCE_REPO}/{self.pin["source"]}/{P.BASELINE_PATH}'
        if url == baseline_url:
            raw = encoded({'ok': True, 'siteVerified': True, 'version': '6.0.51', 'catalogAfter': {'data': self.baseline}})
        elif url == P.RAW + P.CHANNEL:
            raw = encoded(self.feed)
        elif url == P.API + '/releases/tags/' + P.TAG:
            raw = encoded(self.release)
        elif url == P.API + '/git/trees/main':
            raw = encoded(self.tree)
        elif url.startswith(P.RAW) and url[len(P.RAW):] in self.other_feeds:
            raw = encoded(self.other_feeds[url[len(P.RAW):]])
        elif url == P.ORIGIN + '/downloads.json':
            self.catalog_reads += 1
            value = self.changes.get('catalog', self.current)
            if self.catalog_reads > 1:
                value = self.changes.get('catalog_after', value)
            raw = encoded(value)
        elif url in (P.ORIGIN + '/', P.ORIGIN + '/ru/', P.ORIGIN + '/en/'):
            path = urllib.parse.urlsplit(url).path
            fields = copy.deepcopy(self.current['files'])
            if self.changes.get('stale_page') and path == '/en/':
                fields[0] = self.baseline['files'][0]
            raw = ('<html lang="' + ('en' if path == '/en/' else 'ru') + '">' + ''.join(
                f'<a class="download" data-platform="{item["platform"]}" href="{item["url"]}" download="{item["filename"]}">Download</a>'
                f'<span data-download-version="{item["platform"]}">v{item["version"]}</span>' for item in fields) + '</html>').encode()
            headers['Content-Type'] = 'text/html; charset=utf-8'
        elif url == P.ORIGIN + '/downloads-current.js':
            raw = b'window.MOUSE_DOWNLOADS_CURRENT = ' + encoded(self.changes.get('script', self.current)).strip() + b';\n'
        elif url == P.ORIGIN + '/downloads/' + P.DMG:
            headers = {'Content-Type': 'application/octet-stream', 'Content-Disposition': 'attachment',
                       'Content-Length': str(len(self.dmg))}
            if method == 'HEAD':
                if self.changes.get('redirect'):
                    headers['Location'] = P.UPSTREAM + P.DMG
            elif request.get_header('Range') == 'bytes=0-15':
                raw, status = self.dmg[:16], 206
                headers.update({'Content-Range': f'bytes 0-15/{len(self.dmg)}', 'Content-Length': '16'})
                if self.changes.get('range_wrong'):
                    headers['Content-Range'] = f'bytes 1-16/{len(self.dmg)}'
                if self.changes.get('range_corrupt'):
                    raw = b'x' + raw[1:]
            else:
                raw = self.dmg
                if self.changes.get('corrupt'):
                    raw = b'x' + raw[1:]
                if self.changes.get('truncate'):
                    raw = raw[:-1]
                if self.changes.get('excess'):
                    raw += b'x'
        else:
            raise AssertionError('Unexpected request: ' + method + ' ' + url)
        headers.setdefault('Content-Length', str(len(raw)))
        return Response(request.full_url, raw, status, headers)

    def run(self, github_metadata_token=None):
        P.check_pin(self.pin)
        payload = P.check_publisher(self.pin, self.pin_hash, self.receipt, self.context)
        reader = P.Reader(1, 10, github_metadata_token)
        reader.direct.open = self.transport
        report = {'ok': False, 'siteVerified': False}
        args = SimpleNamespace(wait_seconds=1, poll_seconds=1)
        P.verify_public(reader, self.pin, self.receipt, self.context, payload, args, report)
        return report

    def installer_requests(self):
        return [item for item in self.requests if '/downloads/' in urllib.parse.urlsplit(item['url']).path]


class PublicDownloadTests(unittest.TestCase):
    def test_full_stream_and_exact_range_with_only_new_own_domain_installer(self):
        fixture = Fixture()
        report = fixture.run()
        self.assertTrue(report['ok'])
        self.assertTrue(report['siteVerified'])
        self.assertEqual(report['dmgFull']['sha256'], P.sha(fixture.dmg))
        self.assertFalse(report['dmgFull']['savedInstaller'])
        self.assertFalse(report['upstreamDmg']['repeatedDownload'])
        traffic = fixture.installer_requests()
        self.assertEqual([item['method'] for item in traffic], ['HEAD', 'GET', 'GET'])
        self.assertEqual({item['url'] for item in traffic}, {P.ORIGIN + '/downloads/' + P.DMG})
        self.assertFalse(any(key.lower() in {'authorization', 'cookie'} for row in fixture.requests for key in row['headers']))

    def test_metadata_token_is_confined_to_two_exact_gets_and_public_bytes_stay_anonymous(self):
        fixture = Fixture()
        token = 'unit-fixture-metadata-token'
        report = fixture.run(github_metadata_token=token)
        self.assertTrue(report['ok'])
        authenticated = []
        for row in fixture.requests:
            headers = {key.lower(): value for key, value in row['headers'].items()}
            if row['fullUrl'] in P.METADATA_URLS:
                authenticated.append(row)
                self.assertEqual(row['method'], 'GET')
                self.assertEqual(headers.get('authorization'), 'Bearer ' + token)
            else:
                self.assertNotIn('authorization', headers)
            self.assertNotIn('cookie', headers)
        self.assertEqual(len(authenticated), 4)  # before and after, release and tree
        self.assertEqual({row['fullUrl'] for row in authenticated}, P.METADATA_URLS)
        self.assertTrue(report['networkPolicy']['publicWebsiteAndInstallerRequestsAnonymous'])
        self.assertTrue(report['networkPolicy']['rawSourceAndFeedRequestsAnonymous'])
        self.assertFalse(report['networkPolicy']['redirectsFollowed'])
        self.assertNotIn(token, json.dumps(report))
        self.assertEqual([row['method'] for row in fixture.installer_requests()], ['HEAD', 'GET', 'GET'])

    def test_metadata_reader_rejects_extra_api_paths_methods_and_caller_credentials_before_network(self):
        reader = P.Reader(1, 10, 'unit-fixture-token')
        exact = P.API + '/releases/tags/' + P.TAG
        rejected = [(P.API + '/releases', 'GET', {}), (exact + '?extra=1', 'GET', {}),
                    (exact, 'HEAD', {}), (exact, 'POST', {}),
                    ('https://api.github.com.example.invalid/anything', 'GET', {})]
        rejected.extend((P.ORIGIN + '/downloads.json', 'GET', {name: 'unit-fixture'})
                        for name in ('Authorization', 'Cookie', 'Proxy-Authorization', 'Host', 'Cookie2'))
        with patch.object(reader.direct, 'open') as network:
            for url, method, headers in rejected:
                with self.subTest(url=url, method=method, headers=list(headers)), self.assertRaises(P.CheckFailed):
                    reader.open(url, method=method, headers=headers)
            network.assert_not_called()
        for token in ('', 'line\nbreak', 'line\rbreak', 'has space', 123):
            with self.subTest(token_type=type(token).__name__), self.assertRaises(P.CheckFailed):
                P.Reader(1, 10, token)

    def test_authenticated_metadata_failure_has_no_anonymous_or_redirect_fallback(self):
        reader = P.Reader(1, 10, 'unit-fixture-token')
        url = P.API + '/releases/tags/' + P.TAG
        failure = urllib.error.HTTPError(url, 403, 'Owned refusal fixture', {}, None)
        with patch.object(reader.direct, 'open', side_effect=failure) as network:
            with self.assertRaises(P.Unavailable): reader.json(url)
            network.assert_called_once()
            self.assertEqual(network.call_args.args[0].get_header('Authorization'), 'Bearer unit-fixture-token')
        request = urllib.request.Request(url, headers={'Authorization': 'Bearer unit-fixture-token'})
        for target in (P.ORIGIN + '/downloads/' + P.DMG, 'https://api.github.com/other'):
            with self.subTest(target=target), self.assertRaises(P.CheckFailed):
                P.NoRedirect().redirect_request(request, None, 302, '', {}, target)

    def test_all_three_previous_release_snapshots_are_required_even_if_before_equals_after(self):
        for key in ('mac51Release', 'mac51TagObject', 'mac50Release', 'mac50TagObject', 'mac49Release', 'mac49TagObject'):
            fixture = Fixture()
            fixture.receipt['preservedBefore'].pop(key)
            fixture.receipt['preservedAfter'].pop(key)
            with self.subTest(key=key), self.assertRaises(P.CheckFailed): fixture.run()
            self.assertEqual(fixture.requests, [])

    def test_receipt_binding_refuses_modified_pin_commit_bytes_and_leases(self):
        mutations = [
            lambda f: f.receipt.update(channelActivated=False),
            lambda f: f.receipt.update(error='publisher failed'),
            lambda f: f.receipt.update(publisher='f' * 40),
            lambda f: f.receipt.update(source='f' * 40),
            lambda f: f.receipt['pin'].update(sha256='f' * 64),
            lambda f: f.receipt['publicDmg'].update(sha256='f' * 64),
            lambda f: f.receipt['publicDmg'].update(anonymousFullGet=False),
            lambda f: f.receipt['preservedAfter']['registryBlobs'].update(registry='f' * 40),
            lambda f: f.receipt['channel']['current']['data'].update(sourceRun=999),
            lambda f: f.receipt['channel'].update(previous={}),
            lambda f: f.receipt.update(websiteVerified=True),
            lambda f: f.receipt['publishedRelease'].update(draft=True),
            lambda f: f.receipt['publishedRelease']['assets'].pop(),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                fixture = Fixture()
                mutate(fixture)
                with self.assertRaises(P.CheckFailed):
                    fixture.run()
                self.assertFalse(fixture.requests)

    def test_uncommitted_template_pin_and_changed_source_checksum_are_refused(self):
        fixture = Fixture()
        fixture.pin['template'] = True
        with self.assertRaises(P.CheckFailed):
            P.check_pin(fixture.pin)
        fixture = Fixture()
        fixture.pin['files']['SHA256SUMS.txt']['sha256'] = 'f' * 64
        with self.assertRaises(P.CheckFailed):
            P.pinned_payload(fixture.pin)

    def test_site_or_live_authority_mismatch_prevents_installer_requests(self):
        for mutation in ('catalog_digest', 'retained_windows', 'stale_page', 'script', 'live_linux', 'registry'):
            with self.subTest(mutation=mutation):
                fixture = Fixture()
                if mutation == 'catalog_digest':
                    data = copy.deepcopy(fixture.current)
                    data['files'][0]['sha256'] = 'f' * 64
                    fixture.changes['catalog'] = data
                elif mutation == 'retained_windows':
                    data = copy.deepcopy(fixture.current)
                    data['files'][1]['size'] += 1
                    fixture.changes['catalog'] = data
                elif mutation == 'script':
                    fixture.changes['script'] = fixture.baseline
                elif mutation == 'live_linux':
                    fixture.other_feeds[P.OTHER_FEEDS['linux'][0]]['size'] += 1
                elif mutation == 'registry':
                    fixture.tree['tree'][0]['sha'] = 'f' * 40
                else:
                    fixture.changes[mutation] = True
                with self.assertRaises(P.CheckFailed):
                    fixture.run()
                self.assertFalse(fixture.installer_requests())

    def test_corrupt_truncated_excess_redirected_and_wrong_range_bytes_fail(self):
        for mutation in ('corrupt', 'truncate', 'excess', 'redirect', 'range_wrong', 'range_corrupt'):
            with self.subTest(mutation=mutation):
                fixture = Fixture()
                fixture.changes[mutation] = True
                with self.assertRaises(P.CheckFailed):
                    fixture.run()

    def test_catalog_change_during_full_download_is_not_success(self):
        fixture = Fixture()
        fixture.changes['catalog_after'] = fixture.baseline
        with self.assertRaisesRegex(P.CheckFailed, 'Catalog changed'):
            fixture.run()
        self.assertEqual(len(fixture.installer_requests()), 3)

    def test_waiting_for_sync_is_metadata_only_and_has_a_real_deadline(self):
        fixture = Fixture()
        clock = [0]
        calls = []

        class Pending:
            def json(self, url, limit, **kwargs):
                calls.append(url)
                value = fixture.baseline if clock[0] < 1 else fixture.current
                return value, {'headers': {'content-type': 'application/json'}, 'sha256': P.sha(encoded(value))}

        def advance(seconds):
            clock[0] += seconds

        with contextlib.redirect_stdout(io.StringIO()):
            data, _, _ = P.wait_catalog(Pending(), fixture.pin, fixture.baseline, {}, 3, 1,
                                        clock=lambda: clock[0], sleep=advance)
        self.assertEqual(data, fixture.current)
        self.assertEqual(calls, [P.ORIGIN + '/downloads.json'] * 2)
        clock[0] = 0

        class Offline:
            def json(self, url, limit, **kwargs):
                self.url = url
                raise P.Unavailable('unit offline')

        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(P.CheckFailed):
            P.wait_catalog(Offline(), fixture.pin, fixture.baseline, {}, 3, 1,
                           clock=lambda: clock[0], sleep=advance)
        self.assertEqual(clock[0], 3)

    def test_redirect_handler_rejects_even_same_host_redirect(self):
        request = urllib.request.Request(P.ORIGIN + '/downloads.json')
        with self.assertRaises(P.CheckFailed):
            P.NoRedirect().redirect_request(request, None, 302, '', {}, P.ORIGIN + '/other')

    def test_duplicate_json_cannot_hide_conflicting_version(self):
        with self.assertRaises(P.CheckFailed):
            P.decode(b'{"version":"6.0.51","version":"6.0.52"}')

    def test_current_job_context_requires_successful_preceding_publisher(self):
        env = {'GITHUB_REPOSITORY': P.REPOSITORY, 'GITHUB_REF': 'refs/heads/main',
               'GITHUB_WORKFLOW_REF': P.REPOSITORY + '/' + P.WORKFLOW + '@refs/heads/main',
               'GITHUB_SHA': 'b' * 40, 'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '2',
               'PUBLISHER_STEP_OUTCOME': 'success'}
        self.assertEqual(P.check_context(env)['attempt'], 2)
        for key, value in (('PUBLISHER_STEP_OUTCOME', 'failure'), ('GITHUB_SHA', 'main'),
                           ('GITHUB_RUN_ID', '0'), ('GITHUB_WORKFLOW_REF', 'another workflow')):
            with self.subTest(key=key), self.assertRaises(P.CheckFailed):
                P.check_context({**env, key: value})

    def test_failure_always_writes_receipt_without_a_network_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'nested' / 'public.json'
            with patch.dict(P.os.environ, {}, clear=True), contextlib.redirect_stdout(io.StringIO()):
                status = P.main(['--pin', directory + '/pin.json', '--publisher-receipt', directory + '/receipt.json',
                                 '--output', str(output)])
            report = json.loads(output.read_text())
            self.assertEqual(status, 1)
            self.assertFalse(report['ok'])
            self.assertFalse(report['siteVerified'])
            self.assertFalse(report['windowsLinuxInstallerBytesRequested'])
            self.assertIn('publisher', report['error']['message'])

    def test_interrupted_step_leaves_explicitly_incomplete_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'public.json'
            with patch.object(P, 'check_context', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                P.main(['--pin', directory + '/pin.json', '--publisher-receipt', directory + '/receipt.json',
                        '--output', str(output)])
            report = json.loads(output.read_text())
            self.assertEqual(report['status'], 'in_progress')
            self.assertFalse(report['ok'])
            self.assertFalse(report['siteVerified'])
            self.assertNotIn('finishedAt', report)


if __name__ == '__main__':
    unittest.main()
