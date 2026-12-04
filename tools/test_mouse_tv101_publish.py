import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import zipfile

spec = importlib.util.spec_from_file_location('publisher', Path(__file__).with_name('mouse-tv101-publish.py'))
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)


class ArtifactRefusalTests(unittest.TestCase):
    def test_rejects_traversal_absolute_and_ambiguous_names(self):
        for value in ('../escape', '/absolute', 'a/../b', 'a//b', 'a\\b', 'a\0b', './a'):
            self.assertFalse(publisher.safe_name(value), value)
        self.assertTrue(publisher.safe_name('screenshots/dark.png'))

    def test_rejects_inactive_pin(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'pin.json'
            path.write_text(json.dumps({'schema': 'mouse-tv-pin/v2', 'template': True, 'source': None, 'run': None, 'attempt': None, 'workflowSha256': None, 'artifacts': {}}))
            with self.assertRaises(ValueError):
                publisher.configure(path)

    def archive(self, folder, content=b'exact source bytes', filename='app.apk'):
        path = folder / 'artifact.zip'
        with zipfile.ZipFile(path, 'w') as bundle:
            bundle.writestr(filename, content)
        pin = {'size': path.stat().st_size, 'sha256': publisher.digest(path), 'files': {filename: {'size': len(content), 'sha256': hashlib.sha256(content).hexdigest()}}}
        return path, pin

    def test_extracts_only_exact_pinned_member(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path, pin = self.archive(root)
            publisher.extract(path, pin, root / 'out')
            self.assertEqual((root / 'out/app.apk').read_bytes(), b'exact source bytes')

    def test_rejects_changed_zip_digest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path, pin = self.archive(root)
            pin['sha256'] = '0' * 64
            with self.assertRaises(ValueError):
                publisher.extract(path, pin, root / 'out')

    def test_rejects_changed_member_digest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path, pin = self.archive(root)
            pin['files']['app.apk']['sha256'] = '0' * 64
            with self.assertRaises(ValueError):
                publisher.extract(path, pin, root / 'out')

    def test_rejects_extra_members_even_with_new_archive_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path, pin = self.archive(root)
            with zipfile.ZipFile(path, 'a') as bundle:
                bundle.writestr('extra', b'x')
            pin.update(size=path.stat().st_size, sha256=publisher.digest(path))
            with self.assertRaises(ValueError):
                publisher.extract(path, pin, root / 'out')

    def test_rejects_traversal_even_if_pinned(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path, pin = self.archive(root, filename='../escape')
            with self.assertRaises(ValueError):
                publisher.extract(path, pin, root / 'out')
            self.assertFalse((root / 'escape').exists())

    def test_public_downloads_reject_unrelated_origins(self):
        with self.assertRaises(ValueError):
            publisher.public_bytes('https://example.com/foreign.apk', 1000)


class CrossKeyguardEvidenceTests(unittest.TestCase):
    """Parser refusal fixtures only; these do not claim an installed phone test."""
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.folder = self.root / 'input/cross'
        self.folder.mkdir(parents=True)
        self.pin = {'source': 'a' * 40, 'cross': {'run': 123, 'attempt': 1},
                    'artifacts': {'candidate': {'files': {'app-debug.apk': {'sha256': 'b' * 64},
                                                         'app-debug-androidTest.apk': {'sha256': 'c' * 64}}}}}
        self.proof = {'schema': 'mouse659-tv101-cross/v1', 'source': 'a' * 40, 'harnessSource': 'a' * 40,
                      'run': 123, 'attempt': 1, 'passed': True, 'twoInstalledApps': True,
                      'phoneDisplayOffVerified': True, 'phoneKeyguardLockedVerified': True,
                      'physicalPhoneVerified': False, 'physicalTvVerified': False,
                      'tv': {'appSha256': 'b' * 64, 'testSha256': 'c' * 64},
                      'phone': {'appSha256': 'd' * 64},
                      'tvPlaybackWhilePhoneOff': {'continuedAfterPhoneScreenOff': True,
                                                 'actualVideoRequests': 2, 'beforeSeconds': 3., 'afterSeconds': 4.5},
                      'phoneAfterWake': {key: True for key in ('phoneDisplayOff', 'phoneKeyguardLocked',
                          'phoneSecureKeyguardConfigured', 'phoneKeyguardUnlockedAfterWake',
                          'reconnectedAfterWake', 'actualTvPauseObserved', 'actualTvPlayObserved')},
                      'tests': list(publisher.CROSS_TESTS)}
        for name, selector in zip(('phone-instrumentation.txt', 'tv-instrumentation.txt'), publisher.CROSS_TESTS):
            cls, method = selector.split('#')
            (self.folder / name).write_text('INSTRUMENTATION_STATUS: class=' + cls +
                '\nINSTRUMENTATION_STATUS: test=' + method + '\nINSTRUMENTATION_STATUS_CODE: 0\nOK (1 test)\n')
        original_read = publisher.read
        patch = mock.patch.object(publisher, 'read', side_effect=lambda path:
            {'source': 'a' * 40, 'debugApkSha256': 'd' * 64} if Path(path).name == 'mouse659-android-pin.json' else original_read(path))
        patch.start()
        self.addCleanup(patch.stop)

    def verify(self):
        publisher.write(self.folder / 'cross.json', self.proof)
        return publisher.verify_cross_receipt(self.pin, self.root)

    def test_complete_synthetic_locked_playback_receipt_is_readable(self):
        self.assertTrue(self.verify()['passed'])

    def test_display_sleep_without_actual_secure_keyguard_is_refused(self):
        targets = [(self.proof, 'phoneKeyguardLockedVerified')] + [
            (self.proof['phoneAfterWake'], key) for key in
            ('phoneKeyguardLocked', 'phoneSecureKeyguardConfigured', 'phoneKeyguardUnlockedAfterWake')]
        for value, key in targets:
            for invalid in (False, None, 1, 'true'):
                value[key] = invalid
                with self.subTest(key=key, invalid=invalid), self.assertRaises(ValueError):
                    self.verify()
            del value[key]
            with self.subTest(key=key, missing=True), self.assertRaises(ValueError):
                self.verify()
            value[key] = True
        self.verify()

    def test_lock_flags_do_not_replace_actual_decoding_or_real_test_completion(self):
        self.proof['tvPlaybackWhilePhoneOff']['afterSeconds'] = 3.1
        with self.assertRaises(ValueError): self.verify()
        self.proof['tvPlaybackWhilePhoneOff']['afterSeconds'] = 4.5
        path = self.folder / 'phone-instrumentation.txt'
        path.write_text(path.read_text().replace('STATUS_CODE: 0', 'STATUS_CODE: -3'))
        with self.assertRaises(ValueError): self.verify()


class UpgradeEvidenceTests(unittest.TestCase):
    """Synthetic parser fixtures, never evidence of a device or an APK update."""
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.folder = self.root / 'signed/upgrade1'
        self.folder.mkdir(parents=True)
        self.pin = {'source': 'a' * 40}
        self.signed = {'apk': {'size': 12345, 'sha256': 'b' * 64}, 'testApkSha256': 'c' * 64}
        base = {'schema': 'mouse-tv-one-to-two-state/v1', 'fixture': 'mouse-tv-published-one-upgrade-fixture',
                'applicationId': publisher.PACKAGE, 'uid': 12345, 'firstInstallTime': 1234567,
                'lightTheme': True, 'russianKeyboard': True, 'filterDisabled': True, 'siteExceptionPreserved': True,
                'webViewCookiePreserved': True, 'passed': True, 'physicalTvVerified': False, 'nativeFileBytes': 4099,
                'nativeFileSha256': hashlib.sha256(bytes((i * 29 + 17) % 251 for i in range(4099))).hexdigest()}
        for phase, version, code, method in (
                ('before', '1.0.0', 1, 'seedPublishedOneState'),
                ('after', '1.0.1', 2, 'verifyPublishedOneStateAfterUpgrade')):
            publisher.write(self.folder / (phase + '.json'), {**base, 'phase': phase, 'version': version, 'versionCode': code})
            (self.folder / (phase + '-instrumentation.txt')).write_text(self.log(method))
            (self.folder / (phase + '-install.txt')).write_text('Success\n')
        (self.folder / 'baseline-signature.txt').write_text('Synthetic signature fixture\n')
        (self.folder / 'baseline-badging.txt').write_text('Synthetic baseline fixture\n')
        self.proof = {'schema': 'mouse-tv-one-to-two-upgrade/v1', 'source': self.pin['source'],
                      'baseline': publisher.BASELINE, 'candidate': self.signed['apk'], 'testApkSha256': self.signed['testApkSha256'],
                      'passed': True, 'physicalTvVerified': False,
                      'installed': {'before': {k: publisher.BASELINE[k] for k in ('size', 'sha256')}, 'after': self.signed['apk']}}
        self.seal()

    @staticmethod
    def log(method):
        return ('INSTRUMENTATION_STATUS: class=black.mouse.tv.TvUpgradeTest\nINSTRUMENTATION_STATUS: test=' + method
                + '\nINSTRUMENTATION_STATUS_CODE: 0\nOK (1 test)\n')

    def seal(self):
        self.proof['raw'] = {p.name: {'size': p.stat().st_size, 'sha256': publisher.digest(p)}
                             for p in self.folder.iterdir() if p.name != 'receipt.json'}
        publisher.write(self.folder / 'receipt.json', self.proof)

    def verify(self):
        return publisher.verify_upgrade(self.pin, self.root, self.signed)

    def test_state_reader_accepts_complete_synthetic_evidence(self):
        self.assertTrue(self.verify()['passed'])

    def test_reinstall_lost_cookie_theme_or_file_refused_even_after_rehash(self):
        original = publisher.read(self.folder / 'after.json')
        for key, value in (('uid', 22222), ('firstInstallTime', 1234568), ('webViewCookiePreserved', False),
                           ('lightTheme', False), ('nativeFileSha256', 'f' * 64), ('versionCode', 1)):
            publisher.write(self.folder / 'after.json', {**original, key: value})
            self.seal()
            with self.subTest(key=key), self.assertRaises(ValueError): self.verify()
        publisher.write(self.folder / 'after.json', original)
        self.seal()
        self.verify()

    def test_skipped_or_substituted_upgrade_method_refused(self):
        path = self.folder / 'after-instrumentation.txt'
        raw = path.read_text()
        for altered in (raw.replace('STATUS_CODE: 0', 'STATUS_CODE: -3'), raw.replace('verifyPublishedOneStateAfterUpgrade', 'unrelatedTest')):
            path.write_text(altered)
            self.seal()
            with self.assertRaises(ValueError): self.verify()

    def test_wrong_installed_signed_bytes_or_missing_raw_evidence_refused(self):
        self.proof['installed']['after'] = {'size': 12345, 'sha256': 'f' * 64}
        self.seal()
        with self.assertRaises(ValueError): self.verify()
        self.proof['installed']['after'] = self.signed['apk']
        self.seal()
        self.proof['raw'].pop('baseline-signature.txt')
        publisher.write(self.folder / 'receipt.json', self.proof)
        with self.assertRaises(ValueError): self.verify()


if __name__ == '__main__':
    unittest.main()
