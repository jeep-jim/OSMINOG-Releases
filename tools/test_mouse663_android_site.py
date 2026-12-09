"""Concrete refusal and transfer-boundary tests for the read-only website job."""
import argparse
import copy
from email.message import Message
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
import urllib.request

from test_mouse663_android_contract import pin_value, anchor_value

SPEC = importlib.util.spec_from_file_location('mouse61_site_test', Path(__file__).with_name('mouse663-android-site.py'))
S = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(S)
APK_BYTES = b'PK\x03\x04' + bytes(range(251)) * 1000


def expected_apk():
    return {'platform': 'android', 'version': S.VERSION, 'filename': S.APK, 'url': S.PUBLIC_PATH,
            **S.byte_record(APK_BYTES)}


def desktop_catalog():
    files = []
    for platform, release in [('macos', '6.0.64'), ('windows', '6.0.56'), ('linux', '6.0.42')]:
        name = 'Mouse-Browser-' + release + '-' + S.SUFFIXES[platform]
        files.append({'platform': platform, 'version': release, 'filename': name, 'url': '/downloads/' + name,
                      'size': 123456, 'sha256': hashlib.sha256(platform.encode()).hexdigest()})
    return {'schema': 1, 'version': '6.0.64', 'files': files}


class Response(io.BytesIO):
    def __init__(self, data=b'', status=200, url=S.PUBLIC_URL, total=None, content_range=None, short_chunks=False):
        super().__init__(data)
        self.status, self.url = status, url
        self.headers = Message()
        for key, value in {'Content-Type': 'application/vnd.android.package-archive',
                           'Content-Length': str(len(data) if total is None else total), 'Cache-Control': 'no-cache',
                           'Accept-Ranges': 'bytes'}.items():
            self.headers[key] = value
        if content_range:
            self.headers['Content-Range'] = content_range
        self.chunks = [1, 2, 3, 4] if short_chunks else []

    def read1(self, count=-1):
        if self.chunks:
            count = min(count, self.chunks.pop(0))
        return self.read(count)


class APKOpener:
    def __init__(self, content=APK_BYTES, wrong_range=False):
        self.content, self.wrong_range = content, wrong_range
        self.calls = []

    def open(self, request, timeout):
        self.calls.append(request)
        if request.get_method() == 'HEAD':
            return Response(total=len(self.content))
        header = request.get_header('Range')
        if header:
            start, end = (0, 15) if header == 'bytes=0-15' else (len(self.content) - 16, len(self.content) - 1)
            data = self.content[start:end + 1]
            if self.wrong_range:
                data = b'!' * 16
            return Response(data, 206, content_range=f'bytes {start}-{end}/{len(self.content)}')
        return Response(self.content, short_chunks=True)


class Clock:
    def __init__(self):
        self.value, self.sleeps = 0, []

    def __call__(self):
        return self.value

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.value += seconds


class MetadataReader(S.Reader):
    def __init__(self, values):
        super().__init__()
        self.values, self.calls = list(values), []

    def small(self, url, limit=65536, deadline=None):
        self.calls.append(url)
        value = self.values.pop(0) if len(self.values) > 1 else self.values[0]
        return json.dumps(value).encode()


class WebsiteVerification(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='mouse61-site-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def test_short_first_chunks_still_verify_exact_prefix_suffix_and_only_one_full_get(self):
        reader = S.Reader()
        opener = APKOpener()
        reader.opener = opener
        report = {}
        S.verify_apk(reader, expected_apk(), report)
        self.assertTrue(report['apk']['prefixAndSuffixRangesVerified'])
        self.assertEqual(report['apk']['sha256'], hashlib.sha256(APK_BYTES).hexdigest())
        self.assertEqual([request.get_method() for request in opener.calls], ['HEAD', 'GET', 'GET', 'GET'])
        self.assertEqual(sum(request.get_method() == 'GET' and request.get_header('Range') is None
                             for request in opener.calls), 1)
        self.assertTrue(all(request.full_url == S.PUBLIC_URL and request.get_header('Authorization') is None
                            and request.get_header('Cookie') is None for request in opener.calls))
        with self.assertRaisesRegex(ValueError, 'Only one full APK GET'):
            S.verify_apk(reader, expected_apk(), {})
        self.assertEqual(len(opener.calls), 4)

    def test_wrong_full_sha_stops_before_ranges_without_retry(self):
        reader = S.Reader()
        opener = APKOpener(APK_BYTES[:-1] + b'!')
        reader.opener = opener
        with self.assertRaisesRegex(ValueError, 'SHA256 or full byte count'):
            S.verify_apk(reader, expected_apk(), {})
        self.assertEqual(len(opener.calls), 2)

    def test_wrong_range_bytes_are_rejected_without_another_full_get(self):
        reader = S.Reader()
        opener = APKOpener(wrong_range=True)
        reader.opener = opener
        with self.assertRaisesRegex(ValueError, 'Range bytes differ'):
            S.verify_apk(reader, expected_apk(), {})
        self.assertEqual(len(opener.calls), 3)

    def test_redirect_and_desktop_installer_urls_cannot_be_followed(self):
        request = urllib.request.Request(S.PUBLIC_URL)
        with self.assertRaisesRegex(ValueError, 'refuses redirect'):
            S.NoRedirect().redirect_request(request, None, 302, '', Message(), 'https://example.test/app.apk')
        reader = S.Reader()
        class ChangedURL:
            def open(self, request, timeout):
                return Response(url='https://example.test/app.apk')
        reader.opener = ChangedURL()
        with self.assertRaisesRegex(ValueError, 'URL changed'):
            reader.open(S.PUBLIC_URL)
        before = len(reader.requests)
        for url in ['https://example.test/app.apk', S.ORIGIN + '/downloads/Mouse-Browser-6.0.52-mac-arm64.dmg']:
            with self.assertRaisesRegex(ValueError, 'outside the Android-only'):
                reader.open(url)
        self.assertEqual(len(reader.requests), before)

    def test_catalog_wait_is_metadata_only_then_accepts_exact_record(self):
        before = desktop_catalog()
        ready = {**before, 'android': expected_apk()}
        reader, clock, report = MetadataReader([before, ready]), Clock(), {}
        result = S.wait_catalog(reader, self.root, expected_apk(), S.desktop_records(before), report, clock, clock.sleep)
        self.assertEqual(result, ready)
        self.assertEqual(clock.sleeps, [60])
        self.assertEqual(len(reader.calls), 2)
        self.assertTrue(all(url.startswith(S.ORIGIN + '/downloads.json?') for url in reader.calls))

    def test_catalog_conflicting_hash_desktop_change_and_timeout_are_refused(self):
        before = desktop_catalog()
        wrong_apk = {**before, 'android': {**expected_apk(), 'sha256': '0' * 64}}
        wrong_desktop = copy.deepcopy(before)
        wrong_desktop['files'][0]['size'] += 1
        for value, reason in [(wrong_apk, 'conflicting'), (wrong_desktop, 'desktop catalog record changed')]:
            clock = Clock()
            reader = MetadataReader([value])
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                S.wait_catalog(reader, self.root, expected_apk(), S.desktop_records(before), {}, clock, clock.sleep)
            self.assertEqual(clock.sleeps, [])
            self.assertEqual(len(reader.calls), 1)
        clock = Clock()
        reader = MetadataReader([before])
        with self.assertRaisesRegex(TimeoutError, '600 seconds'):
            S.wait_catalog(reader, self.root, expected_apk(), S.desktop_records(before), {}, clock, clock.sleep)
        self.assertEqual(clock.value, 600)
        self.assertEqual(clock.sleeps, [60] * 10)
        self.assertEqual(len(reader.calls), 10)

    def test_initial_desktop_records_are_bound_to_immutable_publication_parent(self):
        catalog = desktop_catalog()
        feeds = []
        for item in catalog['files']:
            _, platform, arch, tag = S.DESKTOP_FEEDS[item['platform']]
            feeds.append({'schema': 1, 'platform': platform, 'arch': arch, 'version': item['version'],
                          'size': item['size'], 'digest': 'sha256:' + item['sha256'],
                          'url': f'https://github.com/{S.REPO}/releases/download/' + tag.format(item['version']) + '/' + item['filename']})
        reader = MetadataReader(feeds)
        parent = 'c' * 40
        S.verify_desktop_baseline(reader, self.root, parent, S.desktop_records(catalog))
        self.assertEqual(len(reader.calls), 3)
        self.assertTrue(all('/' + parent + '/' in url and 'raw.githubusercontent.com' in url for url in reader.calls))
        changed = copy.deepcopy(catalog)
        changed['files'][1]['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'pre-publication immutable feeds'):
            S.verify_desktop_baseline(MetadataReader(feeds), self.root, parent, S.desktop_records(changed))

    def publication(self):
        pin = pin_value()
        pin['signedPreflight'] = anchor_value(pin)
        publisher = 'e' * 40
        args = argparse.Namespace(input=self.root / 'input', output=self.root / 'output',
                                  publisher_source=publisher, publisher_run=987, publisher_attempt=1, publisher_artifact=321)
        args.output.mkdir()
        (args.input / 'release').mkdir(parents=True)
        verification = {'schema': 'mouse-home63-release/v1', 'applicationId': 'black.mouse.home', 'version': S.VERSION,
                        'versionCode': 663, 'minSdk': 26, 'targetSdk': 35, 'source': pin['source'], 'sourceRun': pin['run'],
                        'sourceAttempt': pin['attempt'], 'sourceArtifacts': pin['artifacts'], 'publisher': publisher,
                        'publisherRun': '987', 'publisherAttempt': '1', 'filename': S.APK, **S.byte_record(APK_BYTES),
                        'signerSha256': S.SIGNER, 'payloadUnchangedAfterSigning': True,
                        'unsignedSha256': pin['artifacts']['unsigned']['files'][S.PUBLISHER.UNSIGNED]['sha256'],
                        'actualSignedApkEmulatorVerified': True, 'actualSigned62To63UpgradeVerified': True,
                        'productionUpgradeFromCode': 662, 'productionUpgradeToCode': 663,
                        'upgradePreservesWindowsBookmarksThemeAndSiteData': True, 'scope': 'android-only',
                        'ownerDesignVerified': True, 'pageSafeAreasVerified': True, 'flashLayoutVerified': True,
                        'viewport63Verified': True, 'previews63Verified': True, 'glassMotion63Verified': True,
                        'pullRefresh63Verified': True, 'sourceNativeStageCount': 25,
                        'tvThemeContrastVerified': True,
                        'searchProviderIconsVerified': True, 'searchSuggestionsFixtureVerified': True,
                        'searchProviderCount': 12, 'searchSuggestionAdapterCount': 11,
                        'searchUnavailableProviders': ['yahoo-jp'], 'searchLiveProviderAvailabilityVerified': False,
                        'signedPreflight': pin['signedPreflight'],
                        'screenSharingRemoved': True, 'directHomeTvEntry': True, 'oldPhoneControlRetired': True, 'nativeTvPortVisible': True,
                        'physicalTvVerified': False, 'physicalPhoneVerified': False, 'fullAcceptance': False}
        verification_raw = json.dumps(verification).encode()
        files = {S.APK: S.byte_record(APK_BYTES), 'verification.json': S.byte_record(verification_raw),
                 'mouse-home63-evidence.zip': S.byte_record(b'isolated evidence fixture')}
        sums = ''.join(files[name]['sha256'] + '  ' + name + '\n' for name in sorted(files)).encode()
        files['SHA256SUMS.txt'] = S.byte_record(sums)
        feed = {'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': 'black.mouse.home',
                'version': S.VERSION, 'versionCode': 663, 'minSdk': 26, 'targetSdk': 35, 'source': pin['source'],
                'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'], 'url': S.UPSTREAM + S.APK,
                'size': len(APK_BYTES), 'digest': 'sha256:' + files[S.APK]['sha256'], 'signerSha256': S.SIGNER,
                'actualSignedApkEmulatorVerified': True, 'physicalPhoneVerified': False, 'fullAcceptance': False,
                'prerelease': True, 'publishedAt': '2026-12-01T14:00:00Z', 'notes': '\n'.join(pin['changes'])}
        feed_raw = json.dumps(feed).encode()
        receipt = {'schema': 'mouse-home63-publication/v1', 'source': pin['source'], 'publisher': publisher,
                   'published': True, 'feedAdvanced': True, 'releaseId': 543, 'files': files,
                   'publicReadback': {name: {**item, 'anonymousFullGet': True} for name, item in files.items()},
                   'channel': {'onlyChangedPath': S.FEED, 'allOtherLeavesPreserved': True, 'commit': 'd' * 40,
                               'expectedParent': 'c' * 40, 'previousFeedVerified': True, 'previousFeed': pin['existingFeed'], 'feed': feed,
                               'publicReadback': {**S.byte_record(feed_raw), 'anonymousFullGet': True}}}
        (args.input / 'receipt.json').write_text(json.dumps(receipt))
        (args.input / 'publication-pin.json').write_text(json.dumps(pin))
        (args.input / 'release/verification.json').write_bytes(verification_raw)
        (args.input / 'release/SHA256SUMS.txt').write_bytes(sums)
        release = {'id': 543, 'tag_name': S.TAG, 'target_commitish': publisher, 'draft': False, 'prerelease': True, 'name': 'Mouse · Android 6.0.63',
                   'published_at': feed['publishedAt'], 'assets': [{'name': name, 'state': 'uploaded', 'size': record['size'],
                    'digest': 'sha256:' + record['sha256'], 'browser_download_url': S.UPSTREAM + name} for name, record in files.items()]}
        tag = {'ref': 'refs/tags/' + S.TAG, 'object': {'sha': publisher, 'type': 'commit'}}
        return args, pin, feed_raw, release, tag

    def test_feed_source_signer_and_published_verification_digest_must_match(self):
        args, pin, feed_raw, release, tag = self.publication()
        context = S.load_context(args, pin)
        S.verify_public_identity(context, feed_raw, release, tag)
        for key, value in [('source', '0' * 40), ('sourceRun', 1), ('sourceAttempt', 1),
                           ('signerSha256', '0' * 64), ('applicationId', 'black.mouse.port')]:
            changed = json.loads(feed_raw)
            changed[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'signed verification and pin'):
                S.verify_public_identity(context, json.dumps(changed).encode(), release, tag)
        changed = copy.deepcopy(release)
        next(item for item in changed['assets'] if item['name'] == 'verification.json')['digest'] = 'sha256:' + '0' * 64
        with self.assertRaisesRegex(ValueError, 'asset digest differs'):
            S.verify_public_identity(context, feed_raw, changed, tag)

    def test_site_rerun_cannot_substitute_its_new_attempt_or_changed_verification_bytes(self):
        args, pin, _, _, _ = self.publication()
        S.load_context(args, pin)
        args.publisher_attempt = 2
        with self.assertRaisesRegex(ValueError, 'Signed APK/source/publisher identity'):
            S.load_context(args, pin)
        args.publisher_attempt = 1
        with (args.input / 'release/verification.json').open('ab') as stream:
            stream.write(b'\n')
        with self.assertRaisesRegex(ValueError, 'verification/checksum evidence bytes differ'):
            S.load_context(args, pin)

    def test_website_requires_pull_refresh_and_all25_stages_even_with_rebound_file_digests(self):
        args, pin, _, _, _ = self.publication()
        verification_path = args.input / 'release/verification.json'
        receipt_path = args.input / 'receipt.json'
        original_verification = json.loads(verification_path.read_bytes())
        original_receipt = json.loads(receipt_path.read_bytes())
        for key, value in (('sourceNativeStageCount', 24), ('pullRefresh63Verified', None),
                           ('pullRefresh63Verified', False), ('pullRefresh63Verified', 1)):
            verification = copy.deepcopy(original_verification)
            if value is None:
                verification.pop(key)
            else:
                verification[key] = value
            raw = json.dumps(verification).encode()
            receipt = copy.deepcopy(original_receipt)
            receipt['files']['verification.json'] = S.byte_record(raw)
            sums = ''.join(receipt['files'][name]['sha256'] + '  ' + name + '\n'
                           for name in sorted(S.PUBLISHER.PAYLOAD_FILES - {'SHA256SUMS.txt'})).encode()
            receipt['files']['SHA256SUMS.txt'] = S.byte_record(sums)
            receipt['publicReadback'] = {name: {**item, 'anonymousFullGet': True}
                                         for name, item in receipt['files'].items()}
            verification_path.write_bytes(raw)
            (args.input / 'release/SHA256SUMS.txt').write_bytes(sums)
            receipt_path.write_text(json.dumps(receipt))
            with self.subTest(key=key, value=value), self.assertRaisesRegex(
                    ValueError, 'Signed APK/source/publisher identity differs'):
                S.load_context(args, pin)


if __name__ == '__main__':
    unittest.main(verbosity=2)
