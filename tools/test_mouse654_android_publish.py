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
                          'native': artifact(235, 346, {'receipt.json', 'instrumentation.txt', 'flash-instrumentation.txt', 'screens/home.png', 'desktop-flash/evidence/flash.png'})},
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

    def native(self):
        p = pin_value(); folder = self.root / 'native'; folder.mkdir(exist_ok=True)
        r = {'schema': 'mouse-home-android-native/v1', 'source': p['source'], 'run': str(p['run']), 'attempt': str(p['attempt']),
             'apkSha256': p['debugApkSha256'], 'passed': True, 'physicalPhoneVerified': False, 'instrumentedTests': 6,
             'flashNativeTests': 3, 'directFlashVerified': True, 'normalWorkspaceSurvivesProcessDeath': True,
             'themeSurvivesProcessDeath': True, 'processRestartVisible': True}
        (folder / 'receipt.json').write_text(json.dumps(r)); (folder / 'instrumentation.txt').write_text('OK (6 tests)\n'); (folder / 'flash-instrumentation.txt').write_text('OK (3 tests)\n')
        return p, folder, r

    def test_native_flags_need_raw_passed_instrumentation_and_exact_apk(self):
        pin, folder, value = self.native(); self.assertEqual(M.validate_native(pin, folder), value)
        for change in (lambda r: r.update(passed=False), lambda r: r.update(apkSha256='a' * 64), lambda r: r.update(attempt='1'),
                       lambda r: r.update(physicalPhoneVerified=True), lambda r: r.update(instrumentedTests=5),
                       lambda r: r.update(flashNativeTests=2), lambda r: r.update(directFlashVerified=False),
                       lambda r: r.update(normalWorkspaceSurvivesProcessDeath=False)):
            changed = copy.deepcopy(value); change(changed); (folder / 'receipt.json').write_text(json.dumps(changed))
            with self.assertRaises(ValueError): M.validate_native(pin, folder)
        (folder / 'receipt.json').write_text(json.dumps(value)); (folder / 'flash-instrumentation.txt').write_text('FAILURES!!!\nOK (3 tests)\n')
        with self.assertRaises(ValueError): M.validate_native(pin, folder)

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
