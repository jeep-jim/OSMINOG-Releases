import base64
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

SPEC = importlib.util.spec_from_file_location('home54_publisher', Path(__file__).with_name('mouse654-android-publish.py'))
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


def record(data):
    return {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def pin_value():
    artifact = lambda job, ident, files: {'job': job, 'id': ident, 'size': 100, 'sha256': 'a' * 64, 'files': {n: record(b'fixture') for n in files}}
    return {'schema': 'mouse-home-android-pin/v1', 'template': False, 'version': '6.0.54', 'source': 'b' * 40,
            'run': 123, 'attempt': 2, 'workflowSha256': 'c' * 64, 'debugApkSha256': 'd' * 64,
            'artifacts': {'unsigned': artifact(234, 345, M.UNSIGNED_FILES),
                          'native': artifact(235, 346, {'receipt.json', 'instrumentation.txt', 'flash-instrumentation.txt', 'credential-instrumentation.txt', 'web-file-instrumentation.txt', 'screens/home.png', 'desktop-flash/evidence/flash.png'} | M.CREDENTIAL_FILES | M.WEB_FILE_FILES)},
            'physicalPhoneVerified': False, 'fullAcceptance': False, 'changes': ['Reviewed fixture change']}


class PublicationRefusals(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='mouse54-publish-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def configure(self, value):
        p = self.root / 'pin.json'; p.write_text(json.dumps(value)); return M.configure(p)

    def test_template_missing_pins_wrong_package_and_boolean_ids_refused(self):
        valid = pin_value(); self.assertEqual(self.configure(valid), valid)
        for change in (lambda p: p.update(template=True), lambda p: p.update(version='6.0.53'),
                       lambda p: p.update(source='main'), lambda p: p.update(run=True), lambda p: p.update(attempt=0),
                       lambda p: p.update(physicalPhoneVerified=True), lambda p: p.update(fullAcceptance=True),
                       lambda p: p.update(latest=True), lambda p: p['artifacts']['native'].update(id=345),
                       lambda p: p['artifacts']['unsigned']['files'].pop('build.json'),
                       lambda p: p['artifacts']['native']['files'].pop('credential-instrumentation.txt'),
                       lambda p: p['artifacts']['native']['files'].pop('screens/home54-evidence/credentials-save-fill.json'),
                       lambda p: p['artifacts']['native']['files'].pop('screens/home54-evidence/credentials-cross-origin-frame.png'),
                       lambda p: p['artifacts']['native']['files'].pop('web-file-instrumentation.txt'),
                       lambda p: p['artifacts']['native']['files'].pop('screens/home54-evidence/web-file-input-saf-upload.json'),
                       lambda p: p['artifacts']['native']['files'].pop('screens/home54-evidence/web-cookie-download-saf.xml'),
                       lambda p: p['artifacts']['native']['files'].update({'../../escape': record(b'x')}),
                       lambda p: p['artifacts']['native']['files'].update({'signing.jks': record(b'x')})):
            value = copy.deepcopy(valid); change(value)
            with self.assertRaises((ValueError, TypeError)):
                self.configure(value)

    def archive(self, entries):
        p = self.root / 'artifact.zip'
        with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, data in entries:
                archive.writestr(name, data)
        return p

    def test_safe_exact_archive_and_tamper_refusal(self):
        archive = self.archive([('receipt.json', b'fixture')])
        item = {**record(archive.read_bytes()), 'files': {'receipt.json': record(b'fixture')}}
        M.extract_artifact(archive, item, self.root / 'safe')
        self.assertEqual((self.root / 'safe/receipt.json').read_bytes(), b'fixture')
        bad = copy.deepcopy(item); bad['sha256'] = '0' * 64
        with self.assertRaises(ValueError): M.extract_artifact(archive, bad, self.root / 'bad1')
        bad = copy.deepcopy(item); bad['files']['receipt.json']['sha256'] = '0' * 64
        with self.assertRaises(ValueError): M.extract_artifact(archive, bad, self.root / 'bad2')
        (self.root / 'safe/receipt.json').write_bytes(b'changed')
        with self.assertRaises(ValueError): M.verify_members(self.root / 'safe', item['files'])

    def test_public_evidence_pin_cannot_mutate_between_preparation_and_signing(self):
        pin = pin_value()
        M.write_json(self.root / 'prepared.json', {'pinSHA256': hashlib.sha256(json.dumps(pin, sort_keys=True).encode()).hexdigest()})
        changed = copy.deepcopy(pin); changed['source'] = 'e' * 40
        M.write_json(self.root / 'reviewed-pin.json', changed)
        with self.assertRaisesRegex(ValueError, 'Public evidence pin changed'):
            M.stage(pin, self.root)

    def test_traversal_duplicate_symlink_and_oversize_archives_refused(self):
        for number, name in enumerate(('../escape', '/absolute', 'nested/../escape', 'a\\b', 'C:escape')):
            archive = self.archive([(name, b'x')]); item = {**record(archive.read_bytes()), 'files': {name: record(b'x')}}
            with self.assertRaises(ValueError): M.extract_artifact(archive, item, self.root / ('bad' + str(number)))
        info = zipfile.ZipInfo('link'); info.create_system = 3; info.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive = self.archive([(info, b'target')]); item = {**record(archive.read_bytes()), 'files': {'link': record(b'target')}}
        with self.assertRaises(ValueError): M.extract_artifact(archive, item, self.root / 'bad-link')
        archive = self.archive([('a', b'xx')]); item = {**record(archive.read_bytes()), 'files': {'a': record(b'x')}}
        with self.assertRaises(ValueError): M.extract_artifact(archive, item, self.root / 'bad-size')

    def test_package_downgrade_companion_id_and_debuggable_refused(self):
        report = "package: name='black.mouse.home' versionCode='654' versionName='6.0.54'\nsdkVersion:'26'\ntargetSdkVersion:'35'\nlaunchable-activity: name='black.mouse.home.MainActivity'\n"
        M.badging(report)
        for changed in (report.replace('654', '653'), report.replace('black.mouse.home', 'black.mouse.port'),
                        report.replace("sdkVersion:'26'", "sdkVersion:'27'"), report + 'application-debuggable\n'):
            with self.assertRaises(ValueError): M.badging(changed)

    def test_badging_accepts_each_aosp_minimum_label_without_weakening_identity(self):
        for minimum in ("sdkVersion:'26'", "minSdkVersion:'26'", "minSdkVersion : '26'"):
            report = "package: name='black.mouse.home' versionCode='654' versionName='6.0.54' platformBuildVersionName='16'\n" + minimum + "\ntargetSdkVersion:'35'\nlaunchable-activity: name='black.mouse.home.MainActivity' label='Mouse Home' icon=''\n"
            M.badging(report)
            for changed in (report.replace("'26'", "'25'"), report.replace("'35'", "'34'"),
                            report.replace("versionName='6.0.54'", "versionName='6.0.55'"),
                            report.replace('MainActivity', 'FlashActivity'), report + 'application-debuggable\n'):
                with self.assertRaises(ValueError): M.badging(changed)

    def test_badging_rejects_duplicate_conflicting_missing_or_lookalike_manifest_records(self):
        package = "package: name='black.mouse.home' versionCode='654' versionName='6.0.54'\n"
        report = package + "minSdkVersion:'26'\ntargetSdkVersion:'35'\nlaunchable-activity: name='black.mouse.home.MainActivity'\n"
        for changed in (report + "sdkVersion:'26'\n", report + "sdkVersion:'27'\n", report + "minSdkVersion:'26'\n",
                        report + "targetSdkVersion:'35'\n", report + "targetSdkVersion:'36'\n", report + package,
                        report + "package: name='black.mouse.port' versionCode='653' versionName='6.0.53'\n",
                        report.replace("versionName='6.0.54'", "versionName='6.0.54' versionCode='653'"),
                        report.replace("versionName='6.0.54'", "versionName='6.0.54' versionName='6.0.54'"),
                        report.replace("versionName='6.0.54'", "versionName='6.0.54' name='other.app'"),
                        report + "launchable-activity: name='black.mouse.home.MainActivity'\n",
                        report.replace("MainActivity'", "MainActivity' name='other.Activity'"),
                        report.replace("minSdkVersion:'26'\n", ''), report.replace("targetSdkVersion:'35'\n", ''),
                        report.replace("launchable-activity: name='black.mouse.home.MainActivity'\n", ''),
                        report.replace("minSdkVersion:'26'", "application-label:'sdkVersion:26'"),
                        report.replace("minSdkVersion:'26'", "minSdkVersion:'260'"),
                        report.replace("targetSdkVersion:'35'", "targetSdkVersion:'35' trailing-data")):
            with self.assertRaises(ValueError): M.badging(changed)

    def native(self):
        p = pin_value(); folder = self.root / 'native'; folder.mkdir(exist_ok=True)
        r = {'schema': 'mouse-home-android-native/v1', 'source': p['source'], 'run': str(p['run']), 'attempt': str(p['attempt']),
             'apkSha256': p['debugApkSha256'], 'passed': True, 'physicalPhoneVerified': False, 'instrumentedTests': 6,
             'flashNativeTests': 3, 'directFlashVerified': True, 'normalWorkspaceSurvivesProcessDeath': True,
             'credentialTests': 3, 'credentialSaveFillVerified': True, 'webFileTests': 2, 'webFileInteractionsVerified': True,
             'themeSurvivesProcessDeath': True, 'processRestartVisible': True}
        (folder / 'receipt.json').write_text(json.dumps(r)); (folder / 'instrumentation.txt').write_text('OK (6 tests)\n'); (folder / 'flash-instrumentation.txt').write_text('OK (3 tests)\n')
        (folder / 'credential-instrumentation.txt').write_text('OK (3 tests)\n')
        (folder / 'web-file-instrumentation.txt').write_text('OK (2 tests)\n')
        for name, checks in M.CREDENTIAL_EVIDENCE.items():
            M.write_json(folder / f'screens/home54-evidence/{name}.json', {
                'schema': 'mouse-gecko-credentials/v1', 'passed': True, 'actualGecko': True, 'actualHttps': True,
                'certificateExceptionUsed': False, 'actualNativePromptDelegate': True,
                'actualNativeDialogs': name != 'credentials-cross-origin-frame', 'syntheticAccountPasswordFixture': True,
                'biometricAuthenticationVerified': False, 'physicalPhoneVerified': False, 'checks': {k: True for k in checks},
            })
        for name, expected in M.WEB_FILE_EVIDENCE.items():
            M.write_json(folder / f'screens/home54-evidence/{name}.json', expected)
        return p, folder, r

    def test_native_flags_need_raw_passed_instrumentation_and_exact_apk(self):
        pin, folder, value = self.native(); self.assertEqual(M.validate_native(pin, folder), value)
        for change in (lambda r: r.update(passed=False), lambda r: r.update(apkSha256='a' * 64), lambda r: r.update(attempt='1'),
                       lambda r: r.update(physicalPhoneVerified=True), lambda r: r.update(instrumentedTests=5),
                       lambda r: r.update(flashNativeTests=2), lambda r: r.update(directFlashVerified=False),
                       lambda r: r.update(credentialTests=2), lambda r: r.update(credentialTests=True),
                       lambda r: r.update(credentialSaveFillVerified=False),
                       lambda r: r.update(webFileTests=1), lambda r: r.update(webFileTests=True),
                       lambda r: r.update(webFileInteractionsVerified=False),
                       lambda r: r.update(normalWorkspaceSurvivesProcessDeath=False)):
            changed = copy.deepcopy(value); change(changed); (folder / 'receipt.json').write_text(json.dumps(changed))
            with self.assertRaises(ValueError): M.validate_native(pin, folder)
        (folder / 'receipt.json').write_text(json.dumps(value)); (folder / 'flash-instrumentation.txt').write_text('FAILURES!!!\nOK (3 tests)\n')
        with self.assertRaises(ValueError): M.validate_native(pin, folder)

    def test_credential_gate_requires_raw_log_without_failure_or_duplicate_summary(self):
        pin, folder, _ = self.native()
        for raw in ('', 'OK (2 tests)\n', 'FAILURES!!!\nOK (3 tests)\n', 'OK (3 tests)\nINSTRUMENTATION_FAILED\n',
                    'OK (3 tests)\nOK (3 tests)\n', 'OK (3 tests)\nProcess crashed\n'):
            (folder / 'credential-instrumentation.txt').write_text(raw)
            with self.assertRaises(ValueError): M.validate_native(pin, folder)

    def test_credential_receipts_reject_tls_exception_false_check_and_unproven_claims(self):
        pin, folder, _ = self.native()
        path = folder / 'screens/home54-evidence/credentials-save-fill.json'
        original = json.loads(path.read_text())
        for change in (lambda r: r.update(certificateExceptionUsed=True), lambda r: r.update(actualHttps=False),
                       lambda r: r.update(actualGecko=False), lambda r: r.update(passed=False),
                       lambda r: r.update(physicalPhoneVerified=True), lambda r: r.update(biometricAuthenticationVerified=True),
                       lambda r: r.update(syntheticAccountPasswordFixture=False), lambda r: r.update(actualNativePromptDelegate=False),
                       lambda r: r['checks'].update(actualFilledFormSubmitted=False),
                       lambda r: r['checks'].pop('metadataHasNoSecret'),
                       lambda r: r['checks'].update(actualBiometrics=True)):
            value = copy.deepcopy(original); change(value); path.write_text(json.dumps(value))
            with self.assertRaises(ValueError): M.validate_native(pin, folder)
        path.write_text(json.dumps(original))
        frame_path = folder / 'screens/home54-evidence/credentials-cross-origin-frame.json'
        frame = json.loads(frame_path.read_text()); frame['checks']['noSecretFill'] = False; frame_path.write_text(json.dumps(frame))
        with self.assertRaises(ValueError): M.validate_native(pin, folder)

    def test_web_file_gate_requires_exactly_two_raw_passes_without_failures(self):
        pin, folder, _ = self.native()
        for raw in ('', 'OK (1 test)\n', 'OK (3 tests)\n', 'FAILURES!!!\nOK (2 tests)\n',
                    'OK (2 tests)\nINSTRUMENTATION_ABORTED\n', 'OK (2 tests)\nOK (2 tests)\n'):
            (folder / 'web-file-instrumentation.txt').write_text(raw)
            with self.assertRaises(ValueError): M.validate_native(pin, folder)

    def test_web_file_receipts_reject_wrong_bytes_hash_extra_requests_or_unauthenticated_download(self):
        pin, folder, _ = self.native()
        for name, expected in M.WEB_FILE_EVIDENCE.items():
            path = folder / f'screens/home54-evidence/{name}.json'
            changes = [lambda r: r.update(bytes=r['bytes'] - 1), lambda r: r.update(bytes=str(r['bytes'])),
                       lambda r: r.update(sha256='0' * 64), lambda r: r.update(requests=2), lambda r: r.update(requests=True),
                       lambda r: r.update(selection='automatically selected'), lambda r: r.update(physicalPhoneVerified=True)]
            if name == 'web-file-input-saf-upload':
                changes += [lambda r: r.update(serverSha256='0' * 64), lambda r: r.update(sha256='0' * 64, serverSha256='0' * 64)]
            else:
                changes += [lambda r: r.update(authenticatedRequests=0), lambda r: r.update(authenticatedRequests=2),
                            lambda r: r.update(authenticatedRequests=True), lambda r: r.update(expectedSha256='0' * 64),
                            lambda r: r.update(sha256='0' * 64, expectedSha256='0' * 64)]
            for change in changes:
                value = copy.deepcopy(expected); change(value); path.write_text(json.dumps(value))
                with self.assertRaises(ValueError): M.validate_native(pin, folder)
            path.write_text(json.dumps(expected))

    def test_old_or_new_existing_feed_can_never_be_overwritten(self):
        M.require_new_feed({'channels/mouse/macos-arm64.json': object()})
        for version in ('6.0.53', '6.0.54', '6.0.55'):
            with self.assertRaises(ValueError): M.require_new_feed({M.FEED: {'version': version}})

    def feed_api(self, changed_other=False, concurrent=False):
        old = [{'path': 'channels/mouse/macos-arm64.json', 'type': 'blob', 'mode': '100644', 'sha': 'old-mac'},
               {'path': 'registry.json', 'type': 'blob', 'mode': '100644', 'sha': 'old-registry'}]
        captured = {'patches': [], 'refs': 0}
        def fake(endpoint, method='GET', payload=None, **kwargs):
            if endpoint.endswith('/git/ref/heads/main'):
                captured['refs'] += 1; return {'object': {'sha': 'other-main' if concurrent and captured['refs'] == 2 else 'fresh-main'}}
            if endpoint.endswith('/git/commits/fresh-main'): return {'tree': {'sha': 'old-tree'}}
            if endpoint.endswith('/git/trees/old-tree?recursive=1'): return {'truncated': False, 'tree': copy.deepcopy(old)}
            if endpoint.endswith('/git/blobs'):
                captured['raw'] = base64.b64decode(payload['content']); return {'sha': 'new-feed-blob'}
            if endpoint.endswith('/git/trees'):
                self.assertEqual(payload['base_tree'], 'old-tree'); self.assertEqual(len(payload['tree']), 1); self.assertEqual(payload['tree'][0]['path'], M.FEED); return {'sha': 'new-tree'}
            if endpoint.endswith('/git/trees/new-tree?recursive=1'):
                rows = copy.deepcopy(old)
                if changed_other: rows[0]['sha'] = 'changed-mac'
                return {'truncated': False, 'tree': rows + [{'path': M.FEED, 'type': 'blob', 'mode': '100644', 'sha': 'new-feed-blob'}]}
            if endpoint.endswith('/git/commits'):
                self.assertEqual(payload['parents'], ['fresh-main']); return {'sha': 'new-commit', 'parents': [{'sha': 'fresh-main'}]}
            if endpoint.endswith('/git/refs/heads/main'):
                self.assertEqual(payload, {'sha': 'new-commit', 'force': False}); captured['patches'].append(payload); return {}
            if '/contents/' + M.FEED + '?' in endpoint: return {'sha': 'new-feed-blob', 'content': base64.b64encode(captured['raw']).decode()}
            raise AssertionError('Unexpected network operation: ' + endpoint)
        return fake, captured

    def activate(self, fake, captured):
        release = {'published_at': '2026-12-01T12:00:00Z', 'assets': [{'name': M.APK, 'browser_download_url': 'https://github.com/' + M.RELEASE_REPO + '/releases/download/' + M.TAG + '/' + M.APK}]}
        with patch.object(M, 'api', side_effect=fake), patch.object(M, 'public_get', side_effect=lambda *_: ({**record(captured['raw']), 'anonymousFullGet': True}, captured['raw'])):
            return M.activate_feed(pin_value(), release, {M.APK: record(b'signed APK')}, self.root)

    def test_feed_creation_preserves_other_feeds_and_uses_fresh_parent_without_force(self):
        fake, captured = self.feed_api(); result = self.activate(fake, captured)
        self.assertTrue(result['allOtherLeavesPreserved']); self.assertEqual(len(captured['patches']), 1)
        feed = json.loads(captured['raw']); self.assertEqual(feed['schema'], 1); self.assertEqual(feed['versionCode'], 654)
        self.assertEqual(feed['platform'], 'android'); self.assertEqual(feed['arch'], 'universal'); self.assertIn('digest', feed); self.assertNotIn('apkUrl', feed)

    def test_concurrent_main_and_unrelated_mutation_refuse_ref_update(self):
        for kwargs in ({'concurrent': True}, {'changed_other': True}):
            fake, captured = self.feed_api(**kwargs)
            with self.assertRaises(ValueError): self.activate(fake, captured)
            self.assertEqual(captured['patches'], [])


if __name__ == '__main__':
    unittest.main()
