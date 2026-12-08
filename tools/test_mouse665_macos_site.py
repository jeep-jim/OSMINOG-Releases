"""Optional public metadata compatibility; no TV payload, build or publication."""
import copy
import importlib.util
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


M = load('mac58_optional_site', 'mouse665-macos-site.py')


def catalog():
    result = {'schema': 1, 'version': '6.0.65', 'files': []}
    for platform, version, suffix in [('macos', '6.0.65', 'mac-arm64.dmg'),
                                      ('windows', '6.0.56', 'Windows-x64.exe'),
                                      ('linux', '6.0.42', 'Linux-x64.AppImage')]:
        name = 'Mouse-Browser-' + version + '-' + suffix
        result['files'].append({'platform': platform, 'version': version, 'filename': name,
                                'url': '/downloads/' + name, 'size': 123456, 'sha256': '1' * 64})
    result['android'] = {'platform': 'android', 'version': '6.0.62', 'filename': 'Mouse-Home-6.0.62-Android.apk',
                         'url': '/downloads/Mouse-Home-6.0.62-Android.apk', 'size': 234567, 'sha256': '2' * 64}
    return result


def television():
    return {'platform': 'androidTv', 'version': '1.0.0', 'filename': 'Mouse-TV-1.0.0-Android.apk',
            'url': '/downloads/Mouse-TV-1.0.0-Android.apk', 'size': 345678, 'sha256': '3' * 64}


def script(value):
    return ('window.MOUSE_DOWNLOADS_CURRENT = ' + json.dumps(value) + ';\n').encode()


class ScriptReader:
    def __init__(self, values):
        self.values, self.calls = list(values), []

    def small(self, url, *args, **kwargs):
        self.calls.append(url)
        return self.values.pop(0)


class OptionalWebsiteMetadata(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='mouse65-optional-site-')
        self.addCleanup(self.temporary.cleanup)
        self.output = Path(self.temporary.name)
        self.base = catalog()
        self.present = {**copy.deepcopy(self.base), 'androidTv': television()}
        self.expected = {item['platform']: item for item in self.base['files'] + [self.base['android']]}

    def test_public_site_requires_both_fresh_owner_and_actual_signed_in64_migration(self):
        row = {'schema': 1, 'version': '6.0.65', 'pass': True, 'publisher': 'a' * 40, 'publisherRun': '123', 'publisherAttempt': '1',
               'channelsActivated': True, 'freshPublisherInstallVerified': True, 'protectedFeedsAndPredecessorsPreserved': True,
               'ownerContinuityVerified': True, 'actual64UpgradeVerified': True, 'actualSignedIn64UpgradeVerified': True,
               'macosOnlyPublication': True, 'mouseTvPreserved': True, 'physicalPhoneVerified': False, 'fullAcceptance': False,
               'scope': 'macos', 'pin': {'scope': 'macos'}, 'releases': {'macos': {}}, 'feedIntent': {'feeds': {'macos': {}}, 'blobs': {}},
               'registryBefore': {}, 'registryAfter': {}}
        with patch.object(M.publisher, 'check_registry_change'):
            M.validate_receipt(row, 'a' * 40, '123', '1')
            for field in ('ownerContinuityVerified', 'actual64UpgradeVerified', 'actualSignedIn64UpgradeVerified'):
                for value in (None, False, 1):
                    with self.subTest(field=field, value=value), self.assertRaises(ValueError): M.validate_receipt({**row, field: value}, 'a' * 40, '123', '1')

    def test_valid_optional_record_keeps_exact_four_mandatory_channels(self):
        for value in (self.base, self.present):
            M.validate_catalog(value, self.expected)
        self.assertEqual(M.optional_downloads(self.present), {'androidTv': television()})

    def test_unknown_keys_and_malformed_optional_records_fail_closed(self):
        cases = [{**self.base, 'extra': {}}, {**self.base, 'androidTv': None},
                 {**self.base, 'androidTv': {**television(), 'foreign': True}}]
        mutations = {'platform': 'android', 'version': '01.0.0', 'filename': 'Mouse-Home-6.0.65-Android.apk',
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
    def test_mac64_preserves_published_tv101_feed_and_catalog_before_and_after_delivery(self):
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

    def test_mac_expected_catalog_keeps_published_android62_and_refuses_android61_rollback(self):
        package = M.publisher.KINDS['macos']['package']
        receipt = {'pin': {'scope': 'macos', 'files': {'macos': {package: {'size': 10, 'sha256': 'a' * 64}}}},
                   'feedIntent': {'feeds': {'macos': {'version': '6.0.65', 'size': 10, 'digest': 'sha256:' + 'a' * 64}}}}
        unchanged = {kind: {'url': 'https://example.test/' + name, 'version': version, 'size': size, 'digest': 'sha256:' + digest}
                     for kind, name, version, size, digest in [
                         ('windows', 'Mouse-Browser-6.0.56-Windows-x64.exe', '6.0.56', 20, 'b' * 64),
                         ('linux', 'Mouse-Browser-6.0.42-Linux-x64.AppImage', '6.0.42', 30, 'c' * 64),
                         ('android', 'Mouse-Home-6.0.62-Android.apk', '6.0.62', 272947606,
                          '2e068bbe0835602e5c795eab071195880c708a0c46932edd374cba1f52b8669c'),
                         ('androidTv', M.publisher.TV_DOWNLOAD['filename'], '1.0.1', M.publisher.TV_DOWNLOAD['size'], M.publisher.TV_DOWNLOAD['sha256'])]}
        expected = M.expected_catalog(receipt, unchanged)
        self.assertEqual(set(expected), {'macos', 'windows', 'linux', 'android'})
        self.assertEqual(expected['android']['version'], '6.0.62')
        self.assertEqual(expected['android']['size'], 272947606)
        self.assertEqual(expected['android']['sha256'], '2e068bbe0835602e5c795eab071195880c708a0c46932edd374cba1f52b8669c')
        self.assertEqual(list(M.publisher.scoped_kinds(receipt['pin'])), ['macos'])
        current = {'schema': 1, 'version': '6.0.65', 'files': [expected[key] for key in ('macos', 'windows', 'linux')],
                   'android': expected['android'], 'androidTv': M.publisher.TV_DOWNLOAD}
        M.validate_catalog(current, expected)
        M.validate_television_catalog(current, unchanged['androidTv'])
        for field, value in [('version', '6.0.61'), ('filename', 'Mouse-Home-6.0.61-Android.apk'),
                             ('url', '/downloads/Mouse-Home-6.0.61-Android.apk'), ('size', 272947605),
                             ('sha256', '0' * 64)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                M.validate_catalog({**current, 'android': {**expected['android'], field: value}}, expected)


if __name__ == '__main__':
    unittest.main()
