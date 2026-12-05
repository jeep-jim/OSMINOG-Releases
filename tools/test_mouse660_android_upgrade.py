"""Refusals and real loopback fixture checks; synthetic receipts never publish."""
import copy
import hashlib
from http.cookiejar import CookieJar
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


U = load('production_upgrade_test', 'mouse660-android-upgrade.py')
P = load('production_publisher_test', 'mouse660-android-publish.py')
T = load('production_pin_test', 'test_mouse660_android_publish.py')


def node(**fields):
    defaults = {'package': U.PACKAGE, 'enabled': 'true', 'bounds': '[20,20][360,96]'}
    defaults.update(fields)
    return ET.Element('node', defaults)


def tree(*nodes):
    root = ET.Element('hierarchy')
    root.extend(nodes)
    return root


def failed_upgrade_avatar_xml():
    folder = Path(__file__).with_name('testfixtures') / 'mouse660-upgrade59-avatar-offer'
    record = json.loads((folder / 'manifest.json').read_text())
    raw = (folder / record['file']).read_bytes()
    assert record['run'] == 47313059591 and record['wholeRunConclusion'] == 'failure'
    assert len(raw) == record['bytes'] == 36089
    assert hashlib.sha256(raw).hexdigest() == record['sha256'] == '7c32c94076ef2413d847afa6bff561b3e1f7fb5894994d64784fc2b091e3f7cd'
    return raw


def unit_avatar_action(folder):
    bounds = list(U.rect(U.avatar_offer_skip_control(ET.fromstring((folder / 'old-avatar-offer.xml').read_bytes()))))
    left, top, right, bottom = bounds
    return {'schema': 'mouse-home59-baseline-avatar-skip/v1', 'package': U.PACKAGE, 'control': 'avatar_skip',
            'bounds': bounds, 'command': ['shell', 'input', 'tap', str((left + right) // 2), str((top + bottom) // 2)],
            'beforeXmlSha256': U.sha(folder / 'old-avatar-offer.xml'), 'beforePngSha256': U.sha(folder / 'old-avatar-offer.png'),
            'budgetSeconds': 60, 'tapStartedSeconds': 2, 'tapCompletedSeconds': 3, 'homeVisibleSeconds': 5, 'returnCode': 0}


def actual_http_fixture(folder):
    """Exercise the real host fixture with synthetic clients, not an Android claim."""
    fixture = U.BrowserFixture(folder)
    fixture.start()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    try:
        for phase in ('seed', 'restored'):
            for page in ('a', 'b'):
                with opener.open(fixture.urls[page], timeout=5) as response:
                    html = response.read().decode()
                challenge = re.search(r'challenge:("[a-f0-9]{32}")', html)
                assert challenge
                body = {'page': page, 'phase': phase, 'challenge': json.loads(challenge[1]), 'stored': fixture.token, 'dark': True}
                request = urllib.request.Request(fixture.origin + '/report', json.dumps(body).encode(),
                                                 {'Content-Type': 'application/json', 'Origin': fixture.origin})
                with opener.open(request, timeout=5) as response:
                    assert response.read() == b'OK'
            if phase == 'seed':
                fixture.seal()
        return fixture.evidence()
    finally:
        fixture.close()


class ProductionUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def fixture(self):
        """Build explicit unit-only readback records in an automatically removed folder."""
        from test_mouse660_android_platform import make_platform_fixture, make_software_keyboard_fixture
        make_platform_fixture(self.folder, 'mouse-home60-upgrade')
        make_software_keyboard_fixture(self.folder, 'mouse-home60-upgrade')
        pin = T.pin_value()
        meta = {'filename': P.APK, 'size': 270000001, 'sha256': 'a' * 64, 'signerSha256': P.SIGNER,
                'unsignedSha256': 'b' * 64, 'payloadUnchangedAfterSigning': True}
        http = actual_http_fixture(self.folder)
        write = lambda name, value: P.write_json(self.folder / name, value)
        proof = {'schema': 'mouse-home59-to60-production-upgrade/v1', 'source': pin['source'], 'applicationId': U.PACKAGE,
                 'baseline': U.BASELINE, 'candidate': meta, 'fromCode': 659, 'toCode': 660, 'physicalPhoneVerified': False, 'physicalTvVerified': False,
                 'inAppUpdaterUsed': False, 'method': 'adb install -r exact signed APK on isolated owned AVD',
                 **dict.fromkeys(U.FLAGS, True), 'processBefore': 1234, 'processAfter': 5678, 'uid': 10251, 'emulatorApi': 36}
        write('receipt.json', proof)
        write('http.json', http)
        write('baseline-public.json', {**U.BASELINE, 'anonymousFullGet': True})
        (self.folder / 'baseline-badging.txt').write_text("package: name='black.mouse.home' versionCode='659' versionName='6.0.59'\nlaunchable-activity: name='black.mouse.home.MainActivity'\n")
        (self.folder / 'baseline-signature.txt').write_text('Verified using v2 scheme (APK Signature Scheme v2): true\nSigner #1 certificate SHA-256 digest: ' + U.SIGNER + '\n')
        (self.folder / 'initial-packages.txt').write_text('')
        for name in ('install59.txt', 'install60-over59.txt'):
            (self.folder / name).write_text('Performing Streamed Install\nSuccess\n')
        for name, code in (('before-package.txt', 659), ('after-package.txt', 660)):
            (self.folder / name).write_text(f'Package [black.mouse.home] (hash):\n  appId=10251\n  versionCode={code} minSdk=26 targetSdk=35\n  versionName=6.0.{code - 600}\n  flags=[ HAS_CODE ]\n')
        for name, expected in (('installed59-apk', U.BASELINE), ('installed60-apk', meta)):
            write(name + '.json', {key: expected[key] for key in ('size', 'sha256')})
        write('process-stop.json', {'processBefore': 1234, 'pidofExitCode': 1, 'pidofOutput': '', 'forceStopSucceeded': True})
        windows = {page: {'tag': 'window_fixture-' + page, 'title': http['titles'][page]} for page in ('a', 'b')}
        expectation = {'windows': windows, 'urls': http['urls'], 'titles': http['titles'], 'theme': 'dark', 'language': 'en',
                       'bookmarkTitle': http['titles']['a'], 'bookmarkUrl': http['urls']['a'], 'activePage': 'b', 'processBefore': 1234, 'uid': 10251}
        write('expectation.json', expectation)
        for name in U.CAPTURES:
            # Deliberately structural fixture only. Actual native captures are produced on the publisher's isolated AVD.
            (self.folder / (name + '.png')).write_bytes(b'\x89PNG\r\n\x1a\n' + bytes(1001))
        for name in ('old-appearance', 'new-appearance'):
            language = node(selected='true')
            language.append(node(text='English', bounds='[30,30][200,70]'))
            self.xml(name, tree(node(**{'resource-id': 'theme_dark', 'selected': 'true'}), language))
        for name in ('old-windows', 'new-windows'):
            nodes = [node(**{'resource-id': 'normal_windows', 'selected': 'true'})]
            for page in ('a', 'b'):
                row = node(**{'resource-id': windows[page]['tag']})
                row.append(node(text=http['titles'][page]))
                nodes.append(row)
            self.xml(name, tree(*nodes))
        for name in ('old-bookmarks', 'new-bookmarks'):
            self.xml(name, tree(node(text='Bookmarks'), node(text=http['titles']['a'])))
        for name, page in (('seed-a', 'a'), ('seed-b', 'b'), ('new-home', 'b'), ('restored-a', 'a'), ('restored-b', 'b'), ('bookmark-opened', 'a')):
            self.xml(name, tree(node(**{'resource-id': 'home_address', 'text': http['urls'][page]})))
        for name in ('old-welcome', 'old-welcome-choice'):
            self.xml(name, tree(node(**{'resource-id': 'welcome_screen'}), node(**{'resource-id': 'welcome_continue'}),
                                node(**{'resource-id': 'welcome_language_en', 'selected': 'true'})))
        self.xml('new-restored-home', tree(node(**{'resource-id': 'home_address', 'text': http['urls']['b']})))
        self.xml('old-onboarded-home', tree(node(**{'resource-id': 'home_address'})))
        (self.folder / 'old-avatar-offer.xml').write_bytes(failed_upgrade_avatar_xml())
        write('baseline-avatar-skip.json', unit_avatar_action(self.folder))
        (self.folder / 'runtime-errors.txt').write_text('')
        U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
        return pin, meta, proof

    def xml(self, name, value):
        (self.folder / (name + '.xml')).write_bytes(ET.tostring(value, encoding='utf-8'))

    def test_real_loopback_fixture_seals_seed_and_cookies_irreversibly(self):
        value = actual_http_fixture(self.folder)
        U.verify_http(self.folder, value)
        for event in value['events']:
            if event['event'] == 'page':
                body = (self.folder / event['file']).read_text()
                self.assertEqual('localStorage.setItem(' in body, event['phase'] == 'seed')
                self.assertEqual(event['setCookie'], event['phase'] == 'seed')
        bad = copy.deepcopy(value)
        bad['events'][6]['rawCookie'] = ''
        with self.assertRaises(ValueError): U.verify_http(self.folder, bad)
        bad = copy.deepcopy(value)
        bad['events'][6]['body']['stored'] = None
        with self.assertRaises(ValueError): U.verify_http(self.folder, bad)

    def test_fixture_rejects_unowned_origin_missing_cookie_and_reset_boundary(self):
        fixture = U.BrowserFixture(self.folder)
        fixture.start()
        self.addCleanup(fixture.close)
        with urllib.request.urlopen(fixture.urls['a'], timeout=5) as response:
            html = response.read().decode()
        challenge = json.loads(re.search(r'challenge:("[a-f0-9]{32}")', html)[1])
        body = {'page': 'a', 'phase': 'seed', 'challenge': challenge, 'stored': fixture.token, 'dark': True}
        for origin, cookie in (('https://foreign.invalid', 'mouse55_session=' + fixture.token), (fixture.origin, '')):
            request = urllib.request.Request(fixture.origin + '/report', json.dumps(body).encode(),
                                             {'Origin': origin, 'Cookie': cookie, 'Content-Type': 'application/json'})
            with self.assertRaises(urllib.error.HTTPError): urllib.request.urlopen(request, timeout=5)
        self.assertFalse(fixture.has_report('a', 'seed'))
        with self.assertRaises(ValueError): fixture.seal()

    def test_signed_upgrade_requires_real_baseline_exact_installed_bytes_and_distinct_process(self):
        pin, meta, proof = self.fixture()
        for change in ({'inAppUpdaterUsed': True}, {'physicalPhoneVerified': True}, {'physicalTvVerified': True}, {'processAfter': 1234}, {'fromCode': 653},
                       {'uidPreserved': False}, {'cookiePreserved': False}, {'explicitBaselineWelcomeChoice': False},
                       {'baselineAvatarOfferVisible': False}, {'baselineAvatarSkipped': False},
                       {'completedAvatarIntroductionPreserved': False}, {'actualSigned59To60UpgradeVerified': False},
                       {'emulatorApi': 35}, {'emulatorApi': '36'}, {'emulatorApi': True}):
            P.write_json(self.folder / 'receipt.json', {**proof, **change})
            with self.subTest(change=change), self.assertRaises(ValueError): U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
        P.write_json(self.folder / 'receipt.json', proof)
        path = self.folder / 'installed60-apk.json'
        original = P.read_json(path)
        P.write_json(path, {**original, 'sha256': '0' * 64})
        with self.assertRaises(ValueError): U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
        P.write_json(path, original)
        path = self.folder / 'after-package.txt'
        original = path.read_text()
        for changed in (original.replace('10251', '10252'), original + '  userId=10251\n', original.replace('660', '659'), original.replace('HAS_CODE', 'DEBUGGABLE')):
            path.write_text(changed)
            with self.assertRaises(ValueError): U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
        path.write_text(original.replace('appId=', 'userId='))
        U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)

    def test_production_upgrade_requires_the_software_keyboard_precondition(self):
        pin, meta, _ = self.fixture()
        U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
        for missing in P.KEYBOARD_FILES:
            path = self.folder / missing; original = path.read_bytes(); path.unlink()
            with self.subTest(missing=missing), self.assertRaises((ValueError, FileNotFoundError)):
                U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
            path.write_bytes(original)
        path = self.folder / 'keyboard/avd-name.txt'; original = path.read_bytes()
        self.assertIn(b'mouse-home60-upgrade', original)
        path.write_bytes(original.replace(b'mouse-home60-upgrade', b'mouse-home60-signed'))
        with self.assertRaises(ValueError):
            U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)

    def test_production_upgrade_requires_exact_raw_image_and_its_own_avd(self):
        from test_mouse660_android_platform import make_platform_fixture
        pin, meta, _ = self.fixture()
        U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
        path = self.folder / 'platform/runtime-properties.txt'; original = path.read_text()
        for changed in (original.replace('ro.build.version.sdk=36', 'ro.build.version.sdk=35'),
                        original.replace('/13818094:', '/12368160:')):
            path.write_text(changed)
            with self.assertRaisesRegex(ValueError, 'Booted emulator'):
                U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
        path.write_text(original)
        make_platform_fixture(self.folder, 'mouse-home60-signed')
        with self.assertRaisesRegex(ValueError, 'AVD name'):
            U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)

    def test_receipt_flags_cannot_replace_real_windows_bookmark_url_theme_or_welcome(self):
        pin, meta, _ = self.fixture()
        changes = {
            'new-windows.xml': lambda raw: raw.replace('window_fixture-a', 'window_new-a'),
            'new-bookmarks.xml': lambda raw: raw.replace('Upgrade55-A-', 'Removed55-A-'),
            'bookmark-opened.xml': lambda raw: raw.replace('/a/', '/b/'),
            'restored-b.xml': lambda raw: raw.replace('black.mouse.home', 'other.application'),
            'new-appearance.xml': lambda raw: raw.replace('selected="true"', 'selected="false"'),
            'old-welcome-choice.xml': lambda raw: raw.replace('welcome_language_en', 'welcome_language_ru'),
            'new-restored-home.xml': lambda raw: raw.replace('home_address', 'welcome_screen'),
        }
        for name, mutate in changes.items():
            path = self.folder / name
            original = path.read_text()
            path.write_text(mutate(original))
            with self.subTest(name=name), self.assertRaises(ValueError): U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
            path.write_text(original)
        path = self.folder / 'old-windows.png'
        path.unlink()
        with self.assertRaises(ValueError): U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)

    def test_baseline_avatar_flags_cannot_replace_raw_offer_native_skip_and_home(self):
        pin, meta, _ = self.fixture()
        path = self.folder / 'baseline-avatar-skip.json'
        original = P.read_json(path)
        changes = ({'returnCode': 1}, {'returnCode': False}, {'package': 'foreign.application'},
                   {'command': ['shell', 'input', 'tap', '1', '1']}, {'bounds': [1, 1, 2, 2]},
                   {'beforeXmlSha256': '0' * 64}, {'beforePngSha256': '0' * 64},
                   {'budgetSeconds': 61}, {'tapStartedSeconds': -1}, {'tapCompletedSeconds': 1},
                   {'homeVisibleSeconds': 60}, {'budgetSeconds': float('inf')}, {'homeVisibleSeconds': float('nan')})
        for change in changes:
            P.write_json(path, {**original, **change})
            with self.subTest(change=change), self.assertRaises(ValueError):
                U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
        P.write_json(path, original)
        self.xml('old-onboarded-home', tree(node(**{'resource-id': 'home_address'}),
                                          node(**{'resource-id': 'avatar_picker', 'enabled': 'false'})))
        with self.assertRaises(ValueError): U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
        self.xml('old-onboarded-home', tree(node(**{'resource-id': 'home_address'})))
        path.unlink()
        with self.assertRaisesRegex(ValueError, 'Missing or oversized private stage record'):
            U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)

    def test_completed_baseline_avatar_cannot_repeat_anywhere_after_upgrade(self):
        pin, meta, _ = self.fixture()
        for name in ('new-restored-home', 'new-home', 'new-windows', 'restored-a', 'restored-b',
                     'new-appearance', 'new-bookmarks', 'bookmark-opened'):
            path = self.folder / (name + '.xml')
            original = path.read_bytes()
            for tag in ('avatar_picker', 'welcome_screen'):
                snapshot = ET.fromstring(original)
                # Even a disabled visible overlay is evidence of repeated onboarding.
                snapshot.append(node(**{'resource-id': tag, 'enabled': 'false'}))
                self.xml(name, snapshot)
                with self.subTest(name=name, tag=tag), self.assertRaises(ValueError):
                    U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
            path.write_bytes(original)
        U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)

    def test_raw_server_evidence_rejects_reseeding_replayed_challenge_or_cookie_loss(self):
        pin, meta, _ = self.fixture()
        path = self.folder / 'http.json'
        original = P.read_json(path)
        changes = (
            lambda r: r['events'][5].update(setCookie=True),
            lambda r: r['events'][6]['body'].update(challenge=r['events'][0]['challenge']),
            lambda r: r['events'][6]['body'].update(stored='new-profile'),
            lambda r: r['events'][6].update(rawCookie=''),
            lambda r: r['events'][6]['body'].update(dark=False),
            lambda r: r['events'][6].update(phase='seed'),
            lambda r: r.update(origin='http://external.invalid:1234'),
        )
        for mutate in changes:
            changed = copy.deepcopy(original)
            mutate(changed)
            P.write_json(path, changed)
            with self.assertRaises(ValueError): U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)
        P.write_json(path, original)
        row = original['events'][5]
        served = self.folder / row['file']
        served.write_text(served.read_text().replace('localStorage.getItem(', 'localStorage.setItem('))
        row.update(size=served.stat().st_size, sha256=U.sha(served))
        P.write_json(path, original)
        with self.assertRaises(ValueError): U.verify_upgrade_evidence(pin, self.folder, meta, P.read_json)

    def test_publisher_refuses_before_any_external_action_when_upgrade_is_unproven(self):
        from test_mouse660_android_platform import make_platform_fixture, make_software_keyboard_fixture
        make_platform_fixture(self.folder / 'signed', 'mouse-home60-signed')
        make_software_keyboard_fixture(self.folder / 'signed', 'mouse-home60-signed')
        pin = T.pin_value()
        meta = {'sha256': 'a' * 64, 'size': 42, 'signerSha256': P.SIGNER}
        fresh = {**meta, 'passed': True, 'physicalPhoneVerified': False, 'physicalTvVerified': False, 'processIdBefore': 10, 'processIdAfter': 20, 'emulatorApi': 36,
                 **dict.fromkeys(('actualSignedApkInstalled', 'firstLaunchWelcomeVisible', 'explicitLanguageChoice',
                                 'welcomeNotRepeatedAfterRestart', 'nativeHomeVisible', 'topHomeVisible',
                                 'newWindowVisible', 'processRestartVisible', 'nativeTvPortVisible', 'retiredPhoneControlAbsent'), True)}
        with patch.object(P, 'verify_signed', return_value=meta), patch.object(P, 'read_json', return_value=fresh), \
                patch.object(P, 'upgrade_helper') as helper, patch.object(P, 'api') as api, patch.object(P, 'provenance') as provenance, \
                patch.object(P, 'run') as command:
            helper.return_value.verify_upgrade_evidence.side_effect = ValueError('Unproven actual upgrade')
            with self.assertRaisesRegex(ValueError, 'Unproven actual upgrade'): P.publish(pin, self.folder, self.folder)
            api.assert_not_called(); provenance.assert_not_called(); command.assert_not_called()

    def test_exact_public59_baseline_is_required_in_reviewed_pin(self):
        path = self.folder / 'unit-pin.json'
        original = T.pin_value()
        P.write_json(path, original)
        P.configure(path)
        for key, value in (('sha256', '0' * 64), ('size', U.BASELINE['size'] - 1), ('versionCode', 653),
                           ('url', U.BASELINE['url'].replace('6.0.59', '6.0.53')), ('signerSha256', 'f' * 64)):
            pin = copy.deepcopy(original)
            pin['upgradeBaseline'][key] = value
            P.write_json(path, pin)
            with self.assertRaises(ValueError): P.configure(path)


class ProductionHierarchyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.valid = ET.tostring(tree(node(**{'resource-id': 'home_address'})), encoding='utf-8')

    @staticmethod
    def generated(args):
        return 0, 'UI hierchary dumped to: ' + args[-1] + '\n'

    @staticmethod
    def missing(args):
        return 1, 'cat: ' + args[-1] + ': No such file or directory\n'

    def observe(self, responses, deadline=60, sequence=1, delay=.01, remove=(0, b'')):
        replies = iter(responses)
        self.calls = []
        self.now = [0.0]

        def command(*args, timeout, allow_failure):
            self.assertTrue(allow_failure)
            self.assertGreater(timeout, 0)
            self.assertLessEqual(timeout, deadline - self.now[0])
            self.assertEqual(args[0], 'shell')
            self.assertIn(args[1], ('rm', 'uiautomator', 'cat'))
            self.calls.append((args, timeout))
            self.now[0] += min(delay, timeout)
            reply = remove if args[1] == 'rm' else next(replies)
            if callable(reply): reply = reply(args)
            if isinstance(reply, Exception): raise reply
            code, output = reply
            return subprocess.CompletedProcess(args, code, output.encode() if isinstance(output, str) else output)

        with patch.object(U.time, 'monotonic', side_effect=lambda: self.now[0]), \
                patch.object(U.time, 'sleep', side_effect=lambda seconds: self.now.__setitem__(0, self.now[0] + seconds)):
            return U.fresh_hierarchy(command, self.folder, sequence, deadline)

    def test_missing_fresh_file_retries_only_reads_with_unique_paths_and_raw_diagnostics(self):
        # Synthetic observations exercise the missing-file case; publisher1 did
        # not retain its failed command output and cannot establish that cause.
        raw, result = self.observe([self.generated, self.missing, self.generated, (0, self.valid)])
        self.assertEqual(raw.encode(), self.valid)
        self.assertIsNotNone(U.control(result, 'home_address'))
        self.assertEqual([args[1] for args, _ in self.calls], ['rm', 'uiautomator', 'cat'] * 2)
        paths = [args[-1] for args, _ in self.calls]
        self.assertEqual(len(set(paths)), 2)
        self.assertNotEqual(paths[0], paths[3])
        records = P.read_json(self.folder / 'ui-hierarchy-1.json')
        self.assertEqual([row['retried'] for row in records], [True, False])
        self.assertEqual(records[0]['commands'][2]['returnCode'], 1)
        self.assertIn(paths[0], records[0]['commands'][2]['combinedOutput'])
        self.assertTrue(all(command['stderrMergedIntoStdout'] for row in records for command in row['commands']))
        self.assertTrue(records[1]['accepted'])
        self.observe([self.generated, (0, self.valid)], sequence=2)
        self.assertNotIn(self.calls[0][0][-1], paths)

    def test_recognized_root_or_idle_unavailability_requires_missing_fresh_xml(self):
        for message in ('ERROR: null root node returned by UiTestAutomationBridge.\n',
                        'ERROR: could not get idle state.\n', 'ERROR: no active window\n'):
            with self.subTest(message=message):
                self.observe([(0, message), self.missing, self.generated, (0, self.valid)])
                self.assertEqual(len(self.calls), 6)
                with self.assertRaisesRegex(ValueError, 'Fresh production UI hierarchy unavailable'):
                    self.observe([(0, message), (0, self.valid)])
                self.assertEqual(len(self.calls), 3)

    def test_unknown_device_permission_package_and_wrong_path_errors_fail_without_retry(self):
        cases = [([(1, 'adb: device offline')], 2), ([(1, 'adb: device unauthorized')], 2),
                 ([(0, 'ERROR: unknown package')], 2), ([(0, 'ERROR: null root node\nadb: device offline')], 2),
                 ([self.generated, (1, 'cat: denied: Permission denied')], 3),
                 ([self.generated, (1, 'cat: /sdcard/other.xml: No such file or directory')], 3)]
        for replies, count in cases:
            with self.subTest(replies=replies), self.assertRaises(ValueError):
                self.observe(replies)
            self.assertEqual(len(self.calls), count)
        with self.assertRaisesRegex(ValueError, 'file removal failed'):
            self.observe([], remove=(1, b'rm: Permission denied'))
        self.assertEqual(len(self.calls), 1)

    def test_malformed_empty_wrong_root_or_oversized_xml_never_retries(self):
        for xml in (b'<broken', b'<unexpected/>', b'<hierarchy/>', b' ' * (8 * 1024 * 1024 + 1)):
            with self.subTest(size=len(xml)), self.assertRaises((ValueError, ET.ParseError)):
                self.observe([self.generated, (0, xml)])
            self.assertEqual(len(self.calls), 3)

    def test_timeouts_retain_partial_output_and_never_replay_actions_or_reads(self):
        for partial in (b'partial merged adb output', 'partial merged adb output'):
            failure = subprocess.TimeoutExpired(['adb', 'shell', 'uiautomator'], 35, output=partial)
            with self.subTest(partial=type(partial).__name__), self.assertRaises(subprocess.TimeoutExpired) as caught:
                self.observe([failure])
            self.assertIs(caught.exception, failure)
            self.assertEqual(len(self.calls), 2)
            record = P.read_json(self.folder / 'ui-hierarchy-1.json')[0]['commands'][-1]
            self.assertTrue(record['timedOut'])
            self.assertIsNone(record['returnCode'])
            self.assertEqual(record['combinedOutput'], 'partial merged adb output')

    def test_three_attempts_and_one_absolute_deadline_cannot_expand(self):
        with self.assertRaisesRegex(ValueError, 'Fresh production UI hierarchy unavailable'):
            self.observe([self.generated, self.missing] * 3)
        self.assertEqual(len(self.calls), 9)
        self.assertEqual(len({args[-1] for args, _ in self.calls}), 3)
        with self.assertRaisesRegex(ValueError, 'deadline exceeded'):
            self.observe([self.generated, (0, self.valid)], deadline=.25, delay=.1)
        self.assertEqual(len(self.calls), 3)
        self.assertAlmostEqual(self.calls[-1][1], .05)
        with self.assertRaisesRegex(ValueError, 'deadline exceeded'):
            self.observe([], deadline=0)
        self.assertEqual(self.calls, [])

    def test_control_wait_forwards_one_caller_deadline_and_rejects_late_success(self):
        now = [0.0]
        ends = []
        snapshots = iter([tree(node(package='another.app', **{'resource-id': 'home_address'})), ET.fromstring(self.valid)])
        def hierarchy(name, end):
            self.assertEqual(name, 'current-window')
            ends.append(end)
            return next(snapshots)
        with patch.object(U.time, 'monotonic', side_effect=lambda: now[0]), \
                patch.object(U.time, 'sleep', side_effect=lambda seconds: now.__setitem__(0, now[0] + seconds)):
            self.assertIsNotNone(U.wait_control(hierarchy, 'home_address', 60))
            self.assertEqual(ends, [60, 60])
            def late(name, end):
                now[0] = end
                return ET.fromstring(self.valid)
            with self.assertRaisesRegex(ValueError, 'control deadline exceeded'):
                U.wait_control(late, 'home_address', 60)

    def test_failure_diagnostics_are_bounded_and_cannot_replace_the_primary_error(self):
        original = ValueError('primary UI read failure')
        with patch.object(U.time, 'monotonic', return_value=100), \
                patch.object(U, 'write', wraps=U.write):
            command = unittest.mock.Mock(side_effect=subprocess.TimeoutExpired(['adb'], 5))
            hierarchy = unittest.mock.Mock(side_effect=ValueError('diagnostic hierarchy unavailable'))
            with self.assertRaises(ValueError) as caught:
                try:
                    raise original
                except Exception as error:
                    U.failure_diagnostics(command, hierarchy, self.folder, 108, error)
                    raise
            self.assertIs(caught.exception, original)
            command.assert_called_once_with('exec-out', 'screencap', '-p', timeout=5, allow_failure=True)
            hierarchy.assert_called_once_with('failure-window', end=108, attempts=1)
            record = P.read_json(self.folder / 'failure.json')
            self.assertEqual(record['message'], str(original))
            self.assertEqual(len(record['diagnosticErrors']), 2)
            command.reset_mock(); hierarchy.reset_mock()
            U.failure_diagnostics(command, hierarchy, self.folder, 100, original)
            command.assert_not_called(); hierarchy.assert_not_called()


class ProductionMenuNavigationTests(unittest.TestCase):
    def test_native_header_or_page_counter_is_selected_from_the_actual_hierarchy(self):
        # The baseline header remains directly actionable. A60 page must reveal
        # its room drawer before the menu; the address-bar cross is never Reload.
        self.assertEqual(U.menu_entry(tree(node(**{'resource-id': 'home_menu'}))), 'home_menu')
        page = tree(node(**{'resource-id': 'home_address'}), node(**{'resource-id': 'home_windows'}),
                    node(**{'resource-id': 'home_reload', 'content-desc': 'Close window'}))
        self.assertEqual(U.menu_entry(page), 'home_windows')
        drawer = tree(node(**{'resource-id': 'black.mouse.home:id/home_menu'}),
                      node(**{'resource-id': 'normal_windows', 'selected': 'true'}))
        self.assertEqual(U.menu_entry(drawer), 'home_menu')

    def test_missing_foreign_disabled_ambiguous_or_onboarding_routes_fail_before_tapping(self):
        variants = [tree(node(**{'resource-id': 'home_reload'})),
                    tree(node(**{'resource-id': 'home_address'})),
                    tree(node(**{'resource-id': 'home_address'}), node(package='foreign.application', **{'resource-id': 'home_windows'})),
                    tree(node(**{'resource-id': 'home_address'}), node(**{'resource-id': 'home_windows', 'enabled': 'false'})),
                    tree(node(**{'resource-id': 'home_menu'}), node(**{'resource-id': 'home_menu'}))]
        for tag in ('welcome_screen', 'avatar_picker'):
            variants.append(tree(node(**{'resource-id': 'home_menu'}), node(**{'resource-id': tag, 'enabled': 'false'})))
        for snapshot in variants:
            with self.subTest(xml=ET.tostring(snapshot)), self.assertRaises(ValueError):
                U.menu_entry(snapshot)


class BaselineAvatarTransitionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.offer = ET.fromstring(failed_upgrade_avatar_xml())
        self.home = tree(node(**{'resource-id': 'home_address'}))

    def exercise(self, steps, *, global_deadline=100, command_delay=1, return_code=0):
        """Actual failed XML plus synthetic clock/command results; no Android pass claim."""
        steps = iter(steps)
        self.now, self.actions, self.reads = [0.0], [], []
        end = min(60, global_deadline)

        def hierarchy(name, image=False, *, end):
            expected_name, value, observed_at = next(steps)
            self.assertEqual(name, expected_name)
            self.assertEqual(end, min(60, global_deadline))
            self.reads.append((name, image, end))
            self.now[0] = max(self.now[0], observed_at)
            (self.folder / (name + '.xml')).write_bytes(ET.tostring(value))
            if image:
                # Structural unit fixture only; the real runner takes an unmodified screencap.
                (self.folder / (name + '.png')).write_bytes(b'\x89PNG\r\n\x1a\n' + bytes(1001))
            return copy.deepcopy(value)

        def command(*args, timeout, allow_failure):
            self.assertTrue(allow_failure)
            self.assertEqual(args, ('shell', 'input', 'tap', '249', '2158'))
            self.assertGreater(timeout, 0)
            self.assertLessEqual(timeout, end - self.now[0])
            self.actions.append((args, timeout))
            self.now[0] += command_delay
            return subprocess.CompletedProcess(args, return_code, b'')

        with patch.object(U.time, 'monotonic', side_effect=lambda: self.now[0]), \
                patch.object(U.time, 'sleep', side_effect=lambda seconds: self.now.__setitem__(0, self.now[0] + seconds)):
            return U.skip_baseline_avatar_offer(hierarchy, command, self.folder, global_deadline)

    def test_historical_offer_parser_requires_one_native_skip_before_baseline_home(self):
        self.assertEqual(U.rect(U.avatar_offer_skip_control(self.offer)), (42, 2095, 457, 2221))
        restored = self.exercise([('current-window', self.home, 1), ('current-window', self.offer, 2),
                                 ('old-avatar-offer', self.offer, 3), ('current-window', self.offer, 5),
                                 ('current-window', self.home, 6), ('old-onboarded-home', self.home, 7)], global_deadline=8)
        self.assertTrue(U.upgrade_home_visible(restored))
        self.assertEqual(len(self.actions), 1)
        self.assertEqual(self.actions[0][1], 5)
        self.assertEqual([name for name, image, end in self.reads if image], ['old-avatar-offer', 'old-onboarded-home'])
        proof = U.verify_baseline_avatar_transition(self.folder, P.read_json)
        self.assertEqual(proof['budgetSeconds'], 8)
        self.assertEqual(proof['homeVisibleSeconds'], 7)

    def test_locked_foreign_missing_duplicate_or_disabled_offer_never_taps(self):
        def find(value, tag):
            return next(n for n in value.iter('node') if U.tag_name(n) == tag)
        changes = (
            lambda v: find(v, 'avatar_skip').set('enabled', 'false'),
            lambda v: find(v, 'avatar_skip').set('package', 'foreign.application'),
            lambda v: find(v, 'avatar_skip').set('resource-id', 'missing_skip'),
            lambda v: find(v, 'avatar_skip').set('bounds', '[0,0][0,0]'),
            lambda v: find(v, 'avatar_picker').set('package', 'foreign.application'),
            lambda v: find(v, 'avatar_choose').set('enabled', 'true'),
            lambda v: find(v, 'avatar_mouse-m10-lev').set('checked', 'true'),
            lambda v: v.append(copy.deepcopy(find(v, 'avatar_skip'))),
        )
        for change in changes:
            offered = copy.deepcopy(self.offer)
            change(offered)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.exercise([('current-window', self.offer, 1), ('old-avatar-offer', offered, 2)])
            self.assertEqual(self.actions, [])

    def test_early_home_without_actual_offer_cannot_satisfy_baseline(self):
        with self.assertRaisesRegex(ValueError, 'control deadline exceeded'):
            self.exercise([('current-window', self.home, 60)])
        self.assertEqual(self.actions, [])

    def test_offer_action_home_and_capture_cannot_extend_original_deadline(self):
        cases = [
            ([('current-window', self.offer, 1), ('old-avatar-offer', self.offer, 60)], 1, 0),
            ([('current-window', self.offer, 1), ('old-avatar-offer', self.offer, 10)], 50, 1),
            ([('current-window', self.offer, 1), ('old-avatar-offer', self.offer, 2), ('current-window', self.home, 60)], 1, 1),
            ([('current-window', self.offer, 1), ('old-avatar-offer', self.offer, 2),
              ('current-window', self.home, 4), ('old-onboarded-home', self.home, 60)], 1, 1),
        ]
        for steps, delay, actions in cases:
            with self.subTest(steps=steps), self.assertRaisesRegex(ValueError, 'deadline exceeded'):
                self.exercise(steps, command_delay=delay)
            self.assertEqual(len(self.actions), actions)
            if actions:
                self.assertNotIn('homeVisibleSeconds', P.read_json(self.folder / 'baseline-avatar-skip.json'))

    def test_failed_skip_or_remaining_overlay_cannot_be_accepted(self):
        with self.assertRaisesRegex(ValueError, 'Skip action failed'):
            self.exercise([('current-window', self.offer, 1), ('old-avatar-offer', self.offer, 2)], return_code=1)
        self.assertEqual(len(self.actions), 1)
        overlay = copy.deepcopy(self.home)
        overlay.append(node(**{'resource-id': 'avatar_picker', 'enabled': 'false'}))
        with self.assertRaisesRegex(ValueError, 'deadline exceeded'):
            self.exercise([('current-window', self.offer, 1), ('old-avatar-offer', self.offer, 2),
                           ('current-window', overlay, 59), ('current-window', overlay, 60)])
        self.assertEqual(len(self.actions), 1)


if __name__ == '__main__':
    unittest.main()
