"""Optional public metadata compatibility; no TV payload, build or publication."""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M = load('mac94_optional_site', 'mouse694-macos-site.py')


def catalog():
    result = {'schema': 1, 'version': '6.0.94', 'files': []}
    for platform, version, suffix in [('macos', '6.0.94', 'mac-arm64.dmg'),
                                      ('windows', '6.0.90', 'Windows-x64.exe'),
                                      ('linux', '6.0.42', 'Linux-x64.AppImage')]:
        name = 'Mouse-Browser-' + version + '-' + suffix
        result['files'].append({'platform': platform, 'version': version, 'filename': name,
                                'url': '/downloads/' + name, 'size': 123456, 'sha256': '1' * 64})
    result['android'] = {'platform': 'android', 'version': '6.0.68', 'filename': 'Mouse-Home-6.0.68-Android.apk',
                         'url': '/downloads/Mouse-Home-6.0.68-Android.apk', 'size': 234567, 'sha256': '2' * 64}
    return result


def television():
    return {'platform': 'androidTv', 'version': '1.0.0', 'filename': 'Mouse-TV-1.0.0-Android.apk',
            'url': '/downloads/Mouse-TV-1.0.0-Android.apk', 'size': 345678, 'sha256': '3' * 64}


def script(value):
    return ('window.MOUSE_DOWNLOADS_CURRENT = ' + json.dumps(value) + ';\n').encode()


class OptionalWebsiteMetadata(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='mouse94-optional-site-')
        self.addCleanup(self.temporary.cleanup)
        self.output = Path(self.temporary.name)
        self.base = catalog()
        self.present = {**copy.deepcopy(self.base), 'androidTv': television()}
        self.expected = {item['platform']: item for item in self.base['files'] + [self.base['android']]}

    def test_public_site_requires_both_fresh_owner_and_actual_signed_in92_migration(self):
        protected = {path: 'a' * 40 for path in (*M.PRESERVED.values(), 'registry.json')}
        protected[M.publisher.TV_FEED] = M.publisher.TV_FEED_BLOB
        row = {'schema': 1, 'version': '6.0.94', 'pass': True, 'publisher': 'a' * 40, 'publisherRun': 123, 'publisherAttempt': 1,
               'channelsActivated': True, 'freshPublisherInstallVerified': True, 'protectedFeedsAndPredecessorsPreserved': True,
               'ownerContinuityVerified': True, 'actual92UpgradeVerified': True, 'actual91UpgradeVerified': True, 'actual90UpgradeVerified': True, 'actual93UpgradeVerified': True, 'actualSignedIn92UpgradeVerified': True,
               'roomCaptureVerified': True, 'relayImageContractVerified': True,
               'nativeRegionPixelsVerified': True, 'nativeComposerFixtureVerified': True,
               'shellFunctionsVerified': True, 'contextContinuityVerified': True, 'permissionsEditFixtureVerified': True,
               'macosOnlyPublication': True, 'mouseTvPreserved': True, 'physicalPhoneVerified': False, 'fullAcceptance': False,
               'scope': 'macos', 'pin': {'scope': 'macos', 'protectedFeeds': protected}, 'releases': {'macos': {}},
               'feedIntent': {'feeds': {'macos': {}}, 'blobs': {}},
               'registryBefore': {'blobs': protected.copy()}, 'registryAfter': {'blobs': protected.copy()}}
        with patch.object(M.publisher, 'check_registry_change'):
            M.validate_receipt(row, 'a' * 40, 123, 1)
            for field in ('ownerContinuityVerified', 'actual92UpgradeVerified', 'actual91UpgradeVerified', 'actual90UpgradeVerified', 'actual93UpgradeVerified', 'actualSignedIn92UpgradeVerified', 'roomCaptureVerified', 'relayImageContractVerified',
                          'nativeRegionPixelsVerified', 'nativeComposerFixtureVerified', 'shellFunctionsVerified', 'contextContinuityVerified', 'permissionsEditFixtureVerified'):
                for value in (None, False, 1):
                    with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                        M.validate_receipt({**row, field: value}, 'a' * 40, 123, 1)
            for path in protected:
                for stage in ['registryBefore', 'registryAfter']:
                    altered = copy.deepcopy(row)
                    altered[stage]['blobs'][path] = 'e' * 40
                    with self.subTest(path=path, stage=stage), self.assertRaises(ValueError):
                        M.validate_receipt(altered, 'a' * 40, 123, 1)

    def test_windows_90_publisher_and_package_are_preserved(self):
        pin = {'windowsPublisher': M.publisher.WINDOWS_PUBLISHER}
        feed = {'version': '6.0.90', 'publisher': pin['windowsPublisher'], 'platform': 'win32', 'arch': 'x64',
                'size': M.publisher.WINDOWS_PACKAGE['size'], 'digest': 'sha256:' + M.publisher.WINDOWS_PACKAGE['sha256'],
                'freshPublisherInstallVerified': True, 'url': 'https://github.com/jeep-jim/OSMINOG-Releases/'
                'releases/download/mouse-windows-v6.0.90-x64/Mouse-Browser-6.0.90-Windows-x64.exe'}
        M.check_windows(feed, pin)
        for field, value in [('publisher', 'a' * 40), ('version', '6.0.56'), ('platform', 'windows'),
                             ('arch', 'arm64'), ('freshPublisherInstallVerified', 1), ('url', 'https://example.test'),
                             ('size', feed['size'] + 1), ('digest', 'sha256:' + '0' * 64)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                M.check_windows({**feed, field: value}, pin)
        with self.assertRaises(ValueError):
            M.check_windows(feed, {})

    def test_desktop_cards_match_on_localized_pages(self):
        links = ''.join(f'<a class="download" data-platform="{item["platform"]}" href="{item["url"]}" '
                        f'download="{item["filename"]}"></a><span data-download-version="{item["platform"]}">'
                        f'v{item["version"]}</span>' for item in self.base['files'])
        mobile = '<a class="download" data-home-download="android"></a><a class="download" data-tv-download="androidTv"></a>'
        for path, lang in [('/', 'ru'), ('/ru/', 'ru'), ('/en/', 'en')]:
            page = f'<html lang="{lang}">{links}{mobile}</html>'.encode()
            M.validate_page(page, self.expected, path)
            for changed in (page.replace(b'6.0.94', b'6.0.56'), page.replace(b'v6.0.90', b'v6.0.56'),
                            page.replace(b'/downloads/', b'https://github.com/'), page + links.encode()):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    M.validate_page(changed, self.expected, path)

    def test_full_package_checks_head_body_and_range(self):
        payload = bytes(range(256)) * 20
        def reply(content, status=200):
            response = io.BytesIO(content)
            response.status = status
            response.headers = {'Content-Length': str(len(payload)), 'Content-Disposition': 'attachment; filename=download.dmg',
                                'Content-Range': f'bytes 0-1023/{len(payload)}'}
            return response
        item = {**self.expected['macos'], 'size': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
        with patch.object(M, 'request', side_effect=[reply(b''), reply(payload), reply(payload[:1024], 206)]) as request:
            result = M.full_package(item)
            self.assertEqual(result['sha256'], item['sha256'])
            self.assertEqual(request.call_args_list[0].kwargs, {'method': 'HEAD'})
            self.assertEqual(request.call_args_list[-1].kwargs, {'headers': {'Range': 'bytes=0-1023'}})
        for body, part in [(payload[:-1], payload[:1024]), (bytes(len(payload)), payload[:1024]),
                           (payload, bytes(1024)), (payload, payload[:1023])]:
            with patch.object(M, 'request', side_effect=[reply(b''), reply(body), reply(part, 206)]), self.assertRaises(ValueError):
                M.full_package(item)

    def test_valid_optional_record_keeps_exact_four_mandatory_channels(self):
        for value in (self.base, self.present):
            M.validate_catalog(value, self.expected)
        self.assertEqual(M.optional_downloads(self.present), {'androidTv': television()})

    def test_unknown_keys_and_malformed_optional_records_fail_closed(self):
        cases = [{**self.base, 'extra': {}}, {**self.base, 'androidTv': None},
                 {**self.base, 'androidTv': {**television(), 'foreign': True}}]
        mutations = {'platform': 'android', 'version': '01.0.0', 'filename': 'Mouse-Home-6.0.66-Android.apk',
                     'url': 'https://example.test/Mouse-TV-1.0.0-Android.apk', 'size': True, 'sha256': 'A' * 64}
        for key, value in mutations.items():
            cases.append({**self.base, 'androidTv': {**television(), key: value}})
        for size in (0, -1, 512 * 1024 * 1024 + 1):
            cases.append({**self.base, 'androidTv': {**television(), 'size': size}})
        for module in (M,):
            for value in cases:
                with self.subTest(module=module.__name__, value=value.get('androidTv')), self.assertRaises(ValueError):
                    module.optional_downloads(value)

    def test_optional_presence_does_not_relax_mandatory_channel_bytes(self):
        for key in ('macos', 'windows', 'linux', 'android'):
            value = copy.deepcopy(self.present)
            item = value['android'] if key == 'android' else next(item for item in value['files'] if item['platform'] == key)
            item['sha256'] = '9' * 64
            with self.subTest(platform=key), self.assertRaises(ValueError): M.validate_catalog(value, self.expected)
            for module in (M,):
                with self.assertRaisesRegex(ValueError, 'Mandatory public catalog changed'):
                    module.compare_catalog(self.present, value)

    def test_only_first_optional_addition_is_allowed_existing_record_cannot_change_or_disappear(self):
        for module in (M,):
            self.assertEqual(module.compare_catalog(self.base, self.present), self.present)
            self.assertEqual(module.compare_catalog(self.present, self.present), self.present)
            for value in (self.base, {**self.present, 'androidTv': {**television(), 'size': 345679}},
                          {**self.present, 'androidTv': {**television(), 'sha256': '4' * 64}}):
                with self.assertRaisesRegex(ValueError, 'disappeared or changed'):
                    module.compare_catalog(self.present, value)
        with self.assertRaises(M.OptionalCatalogError):
            M.preserve_optional(M.optional_downloads(self.present), {})

    def test_script_addition_requires_one_matching_catalog_confirmation(self):
        with patch.object(M, 'get_small', return_value=json.dumps(self.present).encode()) as get:
            self.assertEqual(M.read_script_catalog(script(self.present), self.base), self.present)
            self.assertEqual(get.call_count, 1)
            self.assertEqual(get.call_args.args[0], M.ORIGIN + '/downloads.json')
    def test_script_cannot_hide_mandatory_mutation_or_unconfirmed_optional_addition(self):
        changed = copy.deepcopy(self.present); changed['android']['sha256'] = '5' * 64
        with patch.object(M, 'get_small') as get:
            with self.assertRaisesRegex(ValueError, 'Mandatory'): M.read_script_catalog(script(changed), self.base)
            get.assert_not_called()
        with patch.object(M, 'get_small', return_value=json.dumps(self.base).encode()):
            with self.assertRaisesRegex(ValueError, 'not confirmed'): M.read_script_catalog(script(self.present), self.base)
    def test_unchanged_script_needs_no_extra_observation(self):
        with patch.object(M, 'get_small') as get:
            self.assertEqual(M.read_script_catalog(script(self.present), self.present), self.present)
            get.assert_not_called()
    def test_mac94_preserves_published_tv101_feed_and_catalog_before_and_after_delivery(self):
        item = M.publisher.TV_DOWNLOAD
        catalog = {**self.base, 'androidTv': copy.deepcopy(item)}
        feed = {'version': item['version'], 'size': item['size'], 'digest': 'sha256:' + item['sha256'],
                'url': 'https://github.com/jeep-jim/OSMINOG-Releases/releases/download/mouse-tv-android-v1.0.1/' + item['filename']}
        M.validate_television_catalog(catalog, feed)
        for changed in (self.base, {**catalog, 'androidTv': {**item, 'size': item['size'] + 1}},
                        {**catalog, 'androidTv': {**item, 'sha256': '0' * 64}},
                        {**catalog, 'androidTv': television()}):
            with self.assertRaises(M.OptionalCatalogError):
                M.validate_television_catalog(changed, feed)
        for key, value in [('version', '1.0.2'), ('size', item['size'] + 1), ('digest', 'sha256:' + '0' * 64),
                           ('url', 'https://github.com/example/other.apk')]:
            with self.assertRaises(M.OptionalCatalogError):
                M.validate_television_catalog(catalog, {**feed, key: value})

    def test_mac_expected_catalog_keeps_published_android68_and_refuses_android66_rollback(self):
        package = M.publisher.KINDS['macos']['package']
        receipt = {'pin': {'scope': 'macos', 'files': {'macos': {package: {'size': 10, 'sha256': 'a' * 64}}}},
                   'feedIntent': {'feeds': {'macos': {'version': '6.0.94', 'size': 10, 'digest': 'sha256:' + 'a' * 64}}}}
        unchanged = {kind: {'url': 'https://example.test/' + name, 'version': version, 'size': size, 'digest': 'sha256:' + digest}
                     for kind, name, version, size, digest in [
                         ('windows', 'Mouse-Browser-6.0.90-Windows-x64.exe', '6.0.90', 20, 'b' * 64),
                         ('linux', 'Mouse-Browser-6.0.42-Linux-x64.AppImage', '6.0.42', 30, 'c' * 64),
                         ('android', 'Mouse-Home-6.0.68-Android.apk', '6.0.68', 261250226,
                          '09e35cbf6bd66bcf7d5d49fd0e99bd0bd3eaefd4045f486b93e685517ec6dddd'),
                         ('androidTv', M.publisher.TV_DOWNLOAD['filename'], '1.0.1', M.publisher.TV_DOWNLOAD['size'], M.publisher.TV_DOWNLOAD['sha256'])]}
        expected = M.expected_catalog(receipt, unchanged)
        self.assertEqual(set(expected), {'macos', 'windows', 'linux', 'android'})
        self.assertEqual(expected['android']['version'], '6.0.68')
        self.assertEqual(expected['android']['size'], 261250226)
        self.assertEqual(expected['android']['sha256'], '09e35cbf6bd66bcf7d5d49fd0e99bd0bd3eaefd4045f486b93e685517ec6dddd')
        self.assertEqual(list(M.publisher.scoped_kinds(receipt['pin'])), ['macos'])
        current = {'schema': 1, 'version': '6.0.94', 'files': [expected[key] for key in ('macos', 'windows', 'linux')],
                   'android': expected['android'], 'androidTv': M.publisher.TV_DOWNLOAD}
        M.validate_catalog(current, expected)
        M.validate_television_catalog(current, unchanged['androidTv'])
        for field, value in [('version', '6.0.66'), ('filename', 'Mouse-Home-6.0.66-Android.apk'),
                             ('url', '/downloads/Mouse-Home-6.0.66-Android.apk'), ('size', 261245890),
                             ('sha256', '0' * 64)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                M.validate_catalog({**current, 'android': {**expected['android'], field: value}}, expected)


if __name__ == '__main__':
    unittest.main()
