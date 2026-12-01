"""Publisher unit fixtures only: these tests do not establish device/CI acceptance."""
import base64
import copy
import importlib.util
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import warnings
import xml.etree.ElementTree as ET
import zipfile


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


E = load('mouse655-macos-evidence')
P = load('mouse655-macos-preview')
SOURCE = 'a' * 40
RUN, ATTEMPT = 123, 2


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True) + '\n').encode()


class MemoryEvidence:
    def __init__(self, files):
        self.data = files

    def files(self, prefix=''):
        return {name for name in self.data if name.startswith(prefix)}

    def read(self, name, maximum=16 * 1024**2):
        E.need(name in self.data and len(self.data[name]) <= maximum, 'Missing unit fixture member')
        return self.data[name]

    def json(self, name):
        return json.loads(self.read(name))

    def fingerprint(self, name):
        return E.identity(self.read(name))


def hierarchy(text='Mouse49 Привет 🐭🙂', pressed=0, moves=2, x=100, y=80):
    root = ET.Element('hierarchy', rotation='0')
    for description, value in (
        ('native-tap-count', 'TAPS=1'), ('native-text-target', text),
        ('native-touch-state', f'PRESSED={pressed} MOVES={moves} X={x} Y={y}'),
    ):
        ET.SubElement(root, 'node', {'package': 'black.mouse.port.testfixture', 'content-desc': description, 'text': value})
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def add_home_native_fixture(fixture):
    """Synthetic raw files for refusal tests; never used as CI acceptance."""
    labels = {'app_name': 'Mouse Home', 'scan_qr': 'Scan QR in Mouse', 'paste_connection_link': 'Connect with a link',
              'camera_permission_title': 'Camera access for the QR', 'cancel': 'Cancel',
              'configure_control': 'Set up control', 'open_settings': 'Open settings',
              'control_confirm_title': 'Allow control of this phone?', 'allow_this_connection': 'Allow for this connection'}
    resources = ET.Element('resources')
    for key, value in labels.items(): ET.SubElement(resources, 'string', name=key).text = value
    for locale in ('values', 'values-ru'):
        fixture.sources['desktop/port-companion/android/app/src/main/res/' + locale + '/strings.xml'] = ET.tostring(resources)
    fixture.native['sourceFiles'] = {name: E.sha(fixture.sources[name]) for name in E.COMPANION_SOURCES}
    def package_dump(version):
        return (f'Packages:\n  Package [black.mouse.port] (abc123):\n    appId=10123\n    versionCode={version} minSdk=26\n'
                '    User 0: installed=true hidden=false\n      firstInstallTime=2026-12-01 10:11:12\n').encode()
    fixture.android.update({'baseline-installed-package.txt': package_dump(652), 'baseline-package.txt': package_dump(652),
                            'upgraded-package.txt': package_dump(653), 'emulator.log': b'unit-final-emulator-log'})
    fixture.native['baselinePackage'] = E.installed_identity(package_dump(652), 652)
    fixture.native['upgradedPackage'] = E.installed_identity(package_dump(653), 653)
    fixture.native['signing'] = {
        name: {'unsignedBytes': 1234, 'signedBytes': 2345, 'unsignedSHA256': unsigned, 'signedSHA256': 'd' * 64,
               'certificateSHA256': 'e' * 64, 'identityCreated': name == 'baseline', 'path': '/owned/private-peer/' + name + '.apk'}
        for name, unsigned in (('baseline', E.BASELINE_APK_SHA256), ('candidate', fixture.companion['apk']['sha256']))}
    for name in ('baseline', 'candidate'):
        fixture.android[name + '-apksigner.log'] = ('Verified using v2 scheme (APK Signature Scheme v2): true\n'
                                                 'Signer #1 certificate SHA-256 digest: ' + 'e' * 64 + '\n').encode()
    png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=')
    def node(root, package=E.PACKAGE, text='', resource='', **extra):
        return ET.SubElement(root, 'node', {'package': package, 'text': text, 'resource-id': resource,
                                          'enabled': 'true', 'clickable': 'true', 'visible-to-user': 'true',
                                          'class': 'android.widget.Button', **extra})
    def dialog(root, title, action, button='android:id/button1'):
        node(root, text=labels[title], resource='android:id/alertTitle')
        node(root, text=labels[action].upper(), resource=button)
    snapshot_labels = ('home-first-launch', 'home-camera-permission', 'home-camera-denied-fallback',
                       'home-camera-denied-return', 'app-open_settings-disclosure', 'accessibility-allow-disclosure',
                       'app-allow_this_connection-disclosure', 'real-mediaprojection-prompt', 'home-primary-opened-android-home',
                       'native-after-real-input', 'native-before-protected-input', 'native-after-protected-gesture-denial',
                       'native-after-password-transition-denial', 'native-password-focus-before-denial',
                       'native-after-password-settled-denial', 'native-ordinary-focus-after-password',
                       'native-secure-denial-after-restored-focus', 'native-after-lock-resume')
    snapshot_names = {}
    for index, label in enumerate(snapshot_labels, 1):
        root = ET.Element('hierarchy', rotation='0')
        if label in ('home-first-launch', 'home-camera-denied-return'):
            for key in ('scan_qr', 'paste_connection_link'): node(root, text=labels[key])
        elif label == 'home-camera-permission':
            package = 'com.android.permissioncontroller'
            node(root, package, 'Allow Mouse Home to use the camera?', package + ':id/permission_message')
            node(root, package, 'Deny', package + ':id/permission_deny_button')
        elif label == 'home-camera-denied-fallback': dialog(root, 'camera_permission_title', 'cancel', 'android:id/button2')
        elif label == 'app-open_settings-disclosure': dialog(root, 'configure_control', 'open_settings')
        elif label == 'accessibility-allow-disclosure':
            node(root, 'com.android.settings', 'Allow', 'android:id/accessibility_permission_enable_allow_button')
        elif label == 'app-allow_this_connection-disclosure': dialog(root, 'control_confirm_title', 'allow_this_connection')
        elif label == 'real-mediaprojection-prompt':
            package = 'com.android.systemui'
            for resource in ('screen_share_dialog_title', 'text_warning'): node(root, package, 'Allow Mouse Home to share?', package + ':id/' + resource)
            spinner = node(root, package, resource=package + ':id/screen_share_mode_spinner', **{'class': 'android.widget.Spinner'})
            node(spinner, package, 'Entire screen', **{'class': 'android.widget.TextView'})
            node(root, package, 'START', 'android:id/button1')
        elif label == 'home-primary-opened-android-home': node(root, 'com.android.launcher3', 'Home')
        else:
            node(root, 'black.mouse.port.testfixture', 'TAPS=2' if 'lock-resume' in label else 'TAPS=1',
                 **{'content-desc': 'native-tap-count'})
            password_focused = label in {'native-after-password-transition-denial', 'native-password-focus-before-denial',
                                         'native-after-password-settled-denial'}
            for description, text, password, hint, focused in (
                ('native-text-target', 'Дом Мауса53 Привет ', False, False, not password_focused),
                ('native-password-target', 'Owned password fixture', True, True, password_focused)):
                node(root, 'black.mouse.port.testfixture', text,
                     **{'content-desc': description, 'class': 'android.widget.EditText', 'editable': 'true',
                        'password': str(password).lower(), 'showing-hint-text': str(hint).lower(),
                        'focused': str(focused).lower()})
        name = f'{index:02d}-{label}'
        fixture.android[name + '.xml'] = ET.tostring(root)
        fixture.android[name + '.png'] = png
        snapshot_names[label] = name + '.xml'
    fixture.native['secureFieldReadback'] = {
        'expected': {'ordinary': 'Дом Мауса53 Привет ', 'password': ''},
        'baseline': snapshot_names['native-before-protected-input'],
        'restoredFocus': snapshot_names['native-ordinary-focus-after-password'],
        'stableAfterRestore': snapshot_names['native-secure-denial-after-restored-focus'],
        'afterLockResume': snapshot_names['native-after-lock-resume'], 'stableDelayMs': 500}
    denied = []
    for index, (step, path, kind, before, after, text) in enumerate(E.PROTECTED_INPUT_CASES, 1):
        command = {'kind': kind}
        if text is not None: command['textUtf8Bytes'] = len(text.encode('utf-8'))
        denied.append({'step': step, 'path': path, 'command': command,
                       'reply': {'type': 'input-result', 'id': f'{index:032x}', 'ok': False, 'reason': 'secure-field'},
                       'before': snapshot_names[before], 'after': snapshot_names[after]})
    fixture.native['deniedInputResults'] = denied
    fixture.android['denied-input-results.json'] = encoded(denied)
    launcher = {'resolvedComponent': 'com.android.launcher3/.Launcher',
                'resumed': [{'state': 'topResumedActivity', 'component': 'com.android.launcher3/com.android.launcher3.Launcher'}]}
    fixture.native.update(homePrimaryLauncher=copy.deepcopy(launcher), encryptedHomeLauncher=copy.deepcopy(launcher),
                         touchReadback={'down': {'PRESSED': 1, 'MOVES': 0, 'X': 20, 'Y': 80},
                                        'movedBeforeUp': {'PRESSED': 1, 'MOVES': 3, 'X': 80, 'Y': 80}, 'released': True})
    names = ('native-home-from-companion', 'native-tap', 'native-held-down', 'native-move-before-up', 'native-release',
             'native-focus-text', 'native-unicode', 'native-backspace', 'native-dismiss-text-keyboard',
             'native-dismiss-password-keyboard', 'native-tap-after-unlock')
    fixture.native['inputResults'] = [{'step': name, 'command': {'kind': 'key', 'key': 'home'} if name == names[0] else {'kind': 'gesture'},
                                      'reply': {'ok': True, 'reason': 'ok'}} for name in names]
    fixture.android['native-input-results.json'] = encoded(fixture.native['inputResults'])
    fixture.mac['port-vendor/runtime/companion-build.json'] = encoded(fixture.companion)


class ProofFixture:
    def __init__(self):
        self.sources = {name: ('unit-source:' + name).encode() for name in E.SCRCPY_SOURCES | E.RTC_SOURCES | E.COMPANION_SOURCES | E.COMPANION_RTC_SOURCES | {'desktop/mouse/port-ui.js', 'desktop/mouse/port.css'}}
        self.h264 = b'\x00\x00\x00\x01\x67a\x00\x00\x01\x68b\x00\x00\x01\x65c'
        self.sources['tools/mouse-port-ui-check.cjs'] = b"const ownedH264 = Uint8Array.from(atob('" + base64.b64encode(self.h264) + b"'), c => c.charCodeAt(0));"
        self.sources['desktop/port-vendor/toolchain.json'] = encoded({'scrcpy': {'version': '5.0.1', 'server': E.SCRCPY_PIN}})
        self.android = {'readback-oracle.apk': b'unit-owned-oracle-apk',
                        'readback-oracle-instrumentation.txt': b'instrumentation:black.mouse.port.readback/.Readback (target=black.mouse.port.readback)\n',
                        'readback-oracle-package.txt': b'unit-owned-package',
                        'emulator-running.log': b'unit-owned-immutable-log-snapshot',
                        'baseline-installed-package.txt': b'unit-owned-initial-package',
                        'baseline-package.txt': b'unit-owned-baseline-package',
                        'upgraded-package.txt': b'unit-owned-upgraded-package'}
        for index in range(7):
            self.android[f'native-{index}.xml'] = hierarchy()
        self.companion = {'schema': 1, 'packageName': 'black.mouse.port', 'versionCode': 653, 'versionName': '6.0.53', 'apk': {'file': 'companion-unsigned.apk', 'sha256': 'c' * 64, 'bytes': 1234}, 'source': {'commit': SOURCE, 'workflowRun': RUN}}
        oracle_identity = E.identity(self.android['readback-oracle.apk'])
        self.native = {'pass': True, 'actualAndroidEmulator': True, 'physicalPhoneVerified': False, 'protocolEchoOnly': False,
                       'source': SOURCE, 'runId': str(RUN), 'runAttempt': str(ATTEMPT),
                       'candidate': self.companion, 'checks': dict.fromkeys(E.COMPANION_CHECKS, True),
                       'sourceFiles': {name: E.sha(self.sources[name]) for name in E.COMPANION_SOURCES},
                       'readbackOracle': {'package': 'black.mouse.port.readback', 'targetPackage': 'black.mouse.port.readback',
                           'file': 'readback-oracle.apk', 'apkSha256': oracle_identity['sha256'], 'apkBytes': oracle_identity['bytes'],
                           'installedApkSha256': oracle_identity['sha256'], 'dontSuppressAccessibilityServices': True,
                           'sourceFiles': {name: E.sha(self.sources[name]) for name in E.ORACLE_SOURCES}}}
        locked = {'control': {'locked': True, 'enabled': False, 'screenReady': False},
                  'screen': {'state': 'locked', 'needsPermission': False}, 'frames': 10}
        resumed = {'control': {'locked': False, 'enabled': True, 'screenReady': True, 'needsScreenPermission': False},
                   'screen': {'state': 'streaming', 'needsPermission': False}, 'frames': 11}
        self.native.update(lockObservation=locked, resumeObservation=resumed, finalPeerStateRead=True,
                           finalPeerState=copy.deepcopy(resumed),
                           peerStateHistory=[{'elapsedMs': 1000, 'state': copy.deepcopy(locked)},
                                             {'elapsedMs': 2000, 'state': copy.deepcopy(resumed)}])
        powers = {'02-before-connect': 'On', '03-connected-display-off': 'Off', '05-after-tap-still-off': 'Off',
                  '08-live-drag-still-off': 'Off', '11-after-unicode-still-off': 'Off', '13-after-key-still-off': 'Off',
                  '15-toggle-display-on': 'On', '16-toggle-display-off': 'Off', '17-after-stop-display-restored': 'On'}
        for label, token in powers.items():
            self.android['scrcpy/' + label + '.SurfaceFlinger.displays.txt'] = ('Display 123\n    name="Internal"\n    powerMode=' + token + '\nVirtual Display 999\n    powerMode=On\n').encode()
        for name in ('04-off-native-tap.xml', '12-off-native-backspace.xml', '14-stale-input-no-native-effect.xml', '18-stopped-input-no-native-effect.xml'):
            self.android['scrcpy/' + name] = hierarchy()
        self.android.update({
            'scrcpy/06-native-held-down.xml': hierarchy(pressed=1, moves=0, x=40),
            'scrcpy/07-native-moved-before-up.xml': hierarchy(pressed=1, moves=2, x=100),
            'scrcpy/09-native-released.xml': hierarchy(pressed=0, moves=2, x=100),
            'scrcpy/10-off-native-unicode.xml': hierarchy(text='Mouse49 Привет 🐭🙂!'),
            'scrcpy/first-config.h264': self.h264, 'scrcpy/first-keyframe.h264': self.h264,
            'scrcpy/adb-commands.json': encoded([{'args': ['-s', 'emulator-5554', 'shell', 'dumpsys', 'SurfaceFlinger', '--displays']}]),
        })
        self.scrcpy = {'pass': True, 'actualAndroidEmulator': True, 'physicalPhoneVerified': False, 'protocolEchoOnly': False,
                       'videoDecoded': False, 'renderedInMouse': False, 'source': SOURCE, 'runId': str(RUN), 'runAttempt': str(ATTEMPT),
                       'checks': dict.fromkeys(E.SCRCPY_CHECKS, True), 'server': E.SCRCPY_PIN,
                       'sourceFiles': {name: E.identity(self.sources[name]) for name in E.SCRCPY_SOURCES},
                       'fixtureApk': {'sha256': 'd' * 64, 'bytes': 222}, 'installedFixtureSha256': 'd' * 64,
                       'video': {'configs': 1, 'frames': 3, 'keyFrames': 1, 'bytes': 60, 'sessions': [{'width': 720, 'height': 1280}]},
                       'initialPower': {'id': '123', 'mode': 2, 'token': 'On'}, 'screenOffBeforeInput': {'id': '123', 'mode': 0, 'token': 'Off'},
                       'restoredPower': {'id': '123', 'mode': 2, 'token': 'On'},
                       'touchReadback': {'down': {'pressed': 1, 'moves': 0, 'x': 40, 'y': 80}, 'movedBeforeUp': {'pressed': 1, 'moves': 2, 'x': 100, 'y': 80}, 'released': {'pressed': 0, 'moves': 2, 'x': 100, 'y': 80}},
                       'textReadback': {'typed': 'Mouse49 Привет 🐭🙂!', 'afterBackspace': 'Mouse49 Привет 🐭🙂'},
                       'forwardsBefore': ['other'], 'forwardsBeforePort': ['other', 'sentinel'],
                       'forwardsAfterPortStop': ['other', 'sentinel'], 'forwardsAfterHarness': ['other'], 'productForwards': ['owned']}
        self.rtc = {'pass': True, 'mainProcessPeer': True, 'actualRTCPeerConnections': True, 'sandbox': True,
                    'H264Reencoded': False, 'videoViaLegacyIPC': 0, 'actualAndroidEmulator': False, 'physicalPhoneVerified': False,
                    'source': SOURCE, 'runId': str(RUN), 'runAttempt': str(ATTEMPT),
                    'hashes': {name: E.sha(self.sources[name]) for name in E.RTC_SOURCES}, 'fixtureSHA256': E.sha(self.h264),
                    'reports': [{'name': name, 'pass': True} for name in sorted(E.RTC_CHECKS)]}
        self.mac = {'port-vendor/runtime/build-receipt.json': encoded({'source': SOURCE, 'scrcpy': E.SCRCPY_PIN}),
                    'mouse55-port-rtc/summary.json': encoded({'pass': True, 'actualRTCPeerConnections': True, 'sandbox': True, 'physicalAndroid': False, 'androidWebView': False, 'SAF': False, 'realOSPermissions': False,
                        'source': [{'file': name, 'sha256': E.sha(self.sources[name])} for name in sorted(E.COMPANION_RTC_SOURCES)],
                        'groups': [{'name': name, 'pass': True} for name in sorted(E.COMPANION_RTC_CHECKS)]})}
        for mode, filename, checks in (('home', 'home-report.json', E.HOME_CHECKS), ('control', 'summary-control.json', E.CONTROL_CHECKS)):
            self.mac['mouse55-port-ui/' + filename] = encoded({'pass': True, 'mode': mode, 'sandbox': True, 'physicalPhoneVerified': False, 'macOSTCCVerified': False, 'pageErrors': [],
                'hashes': {name: E.sha(self.sources['desktop/mouse/' + name]) for name in ('port-ui.js', 'port-android.js', 'port.css')},
                'reports': [{'name': name, 'pass': True} for name in sorted(checks)]})
        self.candidate = {'name': 'Mouse-Browser-6.0.55-mac-arm64.dmg', 'size': 12345, 'sha256': 'e' * 64}
        for name in ('mouse-637-update-button', 'mouse-637-upgrade'):
            upgrade = {'ok': True, 'fromVersion': '6.0.52', 'toVersion': '6.0.55', 'physicalUserDeviceVerified': False, 'package': self.candidate,
                'ownedDefaultProfileRemovedAfterVerification': True, 'closedProfileUnchanged': True,
                'keychainScope': {'enabled': True, 'boundary': 'oldWrite -> native52 -> native55 -> newRead', 'oldWriteInsideScope': True, 'newReadBeforeRestore': True},
                'keychainNativeExit': dict.fromkeys(('rawLifecycleVerified', 'profileNativeExitsVerified', 'fourDistinctNativeProcessesVerified', 'ownedBundleEmpty', 'confirmedBeforeRestore'), True),
                'keychain': {'ok': True, 'ownedProcessesExitedBeforeRestore': True}}
            for phase in ('oldWrite', 'newRead'):
                result = {'ok': True, 'nativeExit': {'code': 0, 'signal': None}, 'profile': dict.fromkeys(('cookiePreserved', 'localStoragePreserved', 'bookmarkPreserved', 'tabPreserved', 'preferencesPreserved'), True)}
                report, log = name + '-' + phase + '.json', name + '-' + phase + '.log'
                self.mac[report] = encoded(result); self.mac[log] = b''
                upgrade[phase] = {'report': report, 'log': log, 'reportSha256': E.sha(self.mac[report]), 'logSha256': E.sha(self.mac[log]), 'result': result}
            self.mac[name + '.json'] = encoded(upgrade)

        add_home_native_fixture(self)

    def synchronize(self):
        self.android['native-peer-states.json'] = encoded({key: self.native[key] for key in
                                                         ('finalPeerState', 'finalPeerStateRead', 'peerStateHistory')})
        self.native['evidence'] = [{'file': name, **E.identity(data)} for name, data in self.android.items() if '/' not in name and name not in ('summary.json', 'emulator.log')]
        self.scrcpy['evidence'] = {name[len('scrcpy/'):]: E.identity(data) for name, data in self.android.items() if name.startswith('scrcpy/') and name != 'scrcpy/mouse649-scrcpy-native.json'}
        self.android['summary.json'] = encoded(self.native)
        self.android['scrcpy/mouse649-scrcpy-native.json'] = encoded(self.scrcpy)
        self.mac.update({'mouse55-native-android/' + name: data for name, data in self.android.items()})
        self.mac['mouse55-scrcpy-rtc/summary.json'] = encoded(self.rtc)
        return {'companion': self.companion, 'nativeUpdate': {'candidate': self.candidate}, 'homeUIVerified': True, 'homeUIChecks': sorted(E.HOME_CHECKS), 'appModeHardwareScreenOffVerified': False,
            'nativeAndroidInput': {'checks': self.native['checks'], 'summarySHA256': E.sha(self.android['summary.json'])},
            'nativeScrcpyInput': {**{key: self.scrcpy[key] for key in ('actualAndroidEmulator', 'physicalPhoneVerified', 'source', 'runId', 'runAttempt', 'server', 'checks')}, 'summarySHA256': E.sha(self.android['scrcpy/mouse649-scrcpy-native.json'])},
            'scrcpyWebRTC': {**{key: self.rtc[key] for key in ('mainProcessPeer', 'actualRTCPeerConnections', 'sandbox', 'H264Reencoded', 'videoViaLegacyIPC', 'actualAndroidEmulator', 'physicalPhoneVerified', 'source', 'runId', 'runAttempt')}, 'summarySHA256': E.sha(self.mac['mouse55-scrcpy-rtc/summary.json'])},
            'reports': [{'file': name, **E.identity(data)} for name, data in sorted(self.mac.items())]}

    def verify(self):
        return E.verify(self.synchronize(), MemoryEvidence(self.android), MemoryEvidence(self.mac), SOURCE, RUN, ATTEMPT, self.sources.__getitem__)


class PublisherEvidenceTests(unittest.TestCase):
    def test_protected_denial_requires_three_real_ack_paths_and_eight_no_effect_snapshots(self):
        result = ProofFixture().verify()
        self.assertTrue(result['nativeProtectedInputNoEffectVerified'])
        self.assertEqual(result['nativeProtectedInputDenialCount'], 3)
        self.assertEqual(result['nativeProtectedInputSnapshotCount'], 8)

    def test_rejected_input_cannot_change_either_native_field_at_any_checkpoint(self):
        labels = ('native-before-protected-input', 'native-after-protected-gesture-denial',
                  'native-after-password-transition-denial', 'native-password-focus-before-denial',
                  'native-after-password-settled-denial', 'native-ordinary-focus-after-password',
                  'native-secure-denial-after-restored-focus', 'native-after-lock-resume')
        for label in labels:
            for description in ('native-text-target', 'native-password-target'):
                with self.subTest(label=label, target=description):
                    fixture = ProofFixture()
                    name = next(name for name in fixture.android if name.endswith('-' + label + '.xml'))
                    root = ET.fromstring(fixture.android[name])
                    node = next(node for node in root if node.get('content-desc') == description)
                    node.set('showing-hint-text', 'false')
                    node.set('text', node.get('text') + 'owned-secret-must-not-enter')
                    fixture.android[name] = ET.tostring(root)
                    with self.assertRaises(ValueError): fixture.verify()

    def test_protected_denial_ack_history_cannot_be_missing_forged_or_rebound(self):
        mutations = ('missing-file', 'summary-differs', 'missing-row', 'duplicate-step', 'wrong-path',
                     'wrong-command', 'wrong-text-bytes', 'success-ack', 'wrong-reason', 'wrong-type',
                     'invalid-id', 'duplicate-id', 'wrong-before', 'wrong-after', 'extra-field')
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                fixture = ProofFixture(); rows = fixture.native['deniedInputResults']
                if mutation == 'missing-row': rows.pop()
                elif mutation == 'duplicate-step': rows[1]['step'] = rows[0]['step']
                elif mutation == 'wrong-path': rows[1]['path'] = 'settled-password-focus'
                elif mutation == 'wrong-command': rows[0]['command'] = {'kind': 'text'}
                elif mutation == 'wrong-text-bytes': rows[1]['command']['textUtf8Bytes'] -= 1
                elif mutation == 'success-ack': rows[1]['reply']['ok'] = True
                elif mutation == 'wrong-reason': rows[1]['reply']['reason'] = 'unsupported'
                elif mutation == 'wrong-type': rows[1]['reply']['type'] = 'echo'
                elif mutation == 'invalid-id': rows[1]['reply']['id'] = 'not-an-input-correlation'
                elif mutation == 'duplicate-id': rows[1]['reply']['id'] = rows[0]['reply']['id']
                elif mutation == 'wrong-before': rows[1]['before'] = rows[0]['before']
                elif mutation == 'wrong-after': rows[1]['after'] = rows[2]['after']
                elif mutation == 'extra-field': rows[1]['ignored'] = True
                if mutation == 'missing-file': fixture.android.pop('denied-input-results.json')
                elif mutation == 'summary-differs': rows[1]['reply']['id'] = 'a' * 32
                else: fixture.android['denied-input-results.json'] = encoded(rows)
                with self.assertRaises(ValueError): fixture.verify()

    def test_protected_input_needs_real_field_identity_settled_focus_and_delayed_boundary(self):
        mutations = ('password-not-focused', 'ordinary-also-focused', 'settled-focus-lost', 'restored-not-focused',
                     'stable-password-focused', 'missing-hint-flag', 'wrong-owner', 'duplicate-field',
                     'wrong-class', 'not-editable', 'disabled', 'hidden', 'wrong-password-flag',
                     'duplicate-snapshot', 'wrong-delay', 'changed-expected-value', 'rebound-stable-snapshot')
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                fixture = ProofFixture()
                labels = {'settled-focus-lost': 'native-after-password-settled-denial',
                          'restored-not-focused': 'native-ordinary-focus-after-password',
                          'stable-password-focused': 'native-secure-denial-after-restored-focus'}
                label = labels.get(mutation, 'native-password-focus-before-denial')
                name = next(name for name in fixture.android if name.endswith('-' + label + '.xml'))
                root = ET.fromstring(fixture.android[name])
                ordinary = next(node for node in root if node.get('content-desc') == 'native-text-target')
                password = next(node for node in root if node.get('content-desc') == 'native-password-target')
                if mutation in ('password-not-focused', 'settled-focus-lost'): password.set('focused', 'false')
                elif mutation == 'ordinary-also-focused': ordinary.set('focused', 'true')
                elif mutation == 'restored-not-focused': ordinary.set('focused', 'false')
                elif mutation == 'stable-password-focused': password.set('focused', 'true')
                elif mutation == 'missing-hint-flag': password.attrib.pop('showing-hint-text')
                elif mutation == 'wrong-owner': ordinary.set('package', E.PACKAGE)
                elif mutation == 'duplicate-field': root.append(copy.deepcopy(ordinary))
                elif mutation == 'wrong-class': ordinary.set('class', 'android.widget.TextView')
                elif mutation == 'not-editable': ordinary.set('editable', 'false')
                elif mutation == 'disabled': ordinary.set('enabled', 'false')
                elif mutation == 'hidden': ordinary.set('visible-to-user', 'false')
                elif mutation == 'wrong-password-flag': password.set('password', 'false')
                elif mutation == 'duplicate-snapshot':
                    fixture.android['99-' + label + '.xml'] = fixture.android[name]
                    fixture.android['99-' + label + '.png'] = fixture.android[name[:-4] + '.png']
                elif mutation == 'wrong-delay': fixture.native['secureFieldReadback']['stableDelayMs'] = 499
                elif mutation == 'changed-expected-value': fixture.native['secureFieldReadback']['expected']['ordinary'] += 'owned-secret-must-not-enter'
                elif mutation == 'rebound-stable-snapshot': fixture.native['secureFieldReadback']['stableAfterRestore'] = fixture.native['secureFieldReadback']['restoredFocus']
                fixture.android[name] = ET.tostring(root)
                with self.assertRaises(ValueError): fixture.verify()

    def test_google_camera_controller_can_retain_actual_aosp_resource_namespace(self):
        fixture = ProofFixture()
        name = '02-home-camera-permission.xml'
        root = ET.fromstring(fixture.android[name])
        for node in root.iter('node'):
            node.set('package', 'com.google.android.permissioncontroller')
            if node.get('resource-id').endswith(':id/permission_message'):
                node.set('text', 'Allow Mouse Home to take pictures and record video?')
            else:
                node.set('text', 'Don’t allow')
        fixture.android[name] = ET.tostring(root)
        self.assertTrue(fixture.verify()['nativeHomePermissionSnapshotsVerified'])

    def test_camera_controller_owner_namespace_and_active_deny_remain_bound(self):
        for mutation in ('foreign-owner', 'foreign-namespace', 'unknown-owner-namespace-pair',
                         'deny-other-owner', 'deny-other-namespace', 'duplicate-message',
                         'deny-disabled', 'deny-not-clickable', 'deny-absent'):
            with self.subTest(mutation=mutation):
                fixture = ProofFixture()
                name = '02-home-camera-permission.xml'
                root = ET.fromstring(fixture.android[name])
                message, deny = list(root)
                for node in (message, deny): node.set('package', 'com.google.android.permissioncontroller')
                if mutation == 'foreign-owner':
                    for node in (message, deny): node.set('package', E.PACKAGE)
                elif mutation == 'foreign-namespace':
                    for node in (message, deny):
                        node.set('resource-id', node.get('resource-id').replace('com.android.permissioncontroller', E.PACKAGE))
                elif mutation == 'unknown-owner-namespace-pair':
                    for node in (message, deny):
                        node.set('package', 'com.android.permissioncontroller')
                        node.set('resource-id', node.get('resource-id').replace('com.android.permissioncontroller', 'com.google.android.permissioncontroller'))
                elif mutation == 'deny-other-owner': deny.set('package', 'com.android.permissioncontroller')
                elif mutation == 'deny-other-namespace':
                    deny.set('resource-id', 'com.google.android.permissioncontroller:id/permission_deny_button')
                elif mutation == 'duplicate-message': root.append(copy.deepcopy(message))
                elif mutation == 'deny-disabled': deny.set('enabled', 'false')
                elif mutation == 'deny-not-clickable': deny.set('clickable', 'false')
                elif mutation == 'deny-absent': root.remove(deny)
                fixture.android[name] = ET.tostring(root)
                with self.assertRaisesRegex(ValueError, 'Actual Android camera disclosure and Deny action absent'):
                    fixture.verify()

    def test_companion_rtc_requires_exact_current_source_and_all_five_groups(self):
        name = 'mouse55-port-rtc/summary.json'
        for mutation in ('source-absent', 'source-short', 'source-duplicate', 'source-path', 'source-hash',
                         'source-extra-field', 'groups-absent', 'groups-short', 'groups-duplicate', 'group-renamed', 'group-failed'):
            with self.subTest(mutation=mutation):
                fixture = ProofFixture(); value = json.loads(fixture.mac[name])
                if mutation == 'source-absent': value.pop('source')
                elif mutation == 'source-short': value['source'].pop()
                elif mutation == 'source-duplicate': value['source'][1] = copy.deepcopy(value['source'][0])
                elif mutation == 'source-path': value['source'][0]['file'] = 'desktop/another-peer.js'
                elif mutation == 'source-hash': value['source'][0]['sha256'] = '0' * 64
                elif mutation == 'source-extra-field': value['source'][0]['ignored'] = True
                elif mutation == 'groups-absent': value.pop('groups')
                elif mutation == 'groups-short': value['groups'].pop()
                elif mutation == 'groups-duplicate': value['groups'][1] = copy.deepcopy(value['groups'][0])
                elif mutation == 'group-renamed': value['groups'][0]['name'] = 'uncorroborated-RTC'
                elif mutation == 'group-failed': value['groups'][0]['pass'] = False
                fixture.mac[name] = encoded(value)
                with self.assertRaises(ValueError): fixture.verify()

    def test_native_home_raw_snapshots_signatures_and_package_identity_are_required(self):
        def rewrite_xml(fixture, name, old, new):
            root = ET.fromstring(fixture.android[name])
            changed = False
            for node in root.iter():
                for key, value in list(node.attrib.items()):
                    if old in value:
                        node.set(key, value.replace(old, new)); changed = True
            self.assertTrue(changed, 'Unit mutation must actually change the raw snapshot')
            fixture.android[name] = ET.tostring(root, encoding='utf-8')
        mutations = {
            'different local signer': lambda f: f.native['signing']['candidate'].update(certificateSHA256='0' * 64),
            'new identity instead of retained signer': lambda f: f.native['signing']['candidate'].update(identityCreated=True),
            'different baseline APK': lambda f: f.native['signing']['baseline'].update(unsignedSHA256='0' * 64),
            'different candidate APK': lambda f: f.native['signing']['candidate'].update(unsignedSHA256='0' * 64),
            'v2 oracle failed': lambda f: f.android.update({'candidate-apksigner.log': b'Verification failed'}),
            'new Android uid': lambda f: f.android.update({'upgraded-package.txt': f.android['upgraded-package.txt'].replace(b'appId=10123', b'appId=10124')}),
            'camera recovery missing': lambda f: f.android.pop('04-home-camera-denied-return.xml'),
            'wrong camera owner': lambda f: rewrite_xml(f, '02-home-camera-permission.xml', 'Mouse Home', 'Another app'),
            'unrelated settings disclosure': lambda f: rewrite_xml(f, '06-accessibility-allow-disclosure.xml', 'com.android.settings', 'black.mouse.port'),
            'local session consent absent': lambda f: rewrite_xml(f, '07-app-allow_this_connection-disclosure.xml', 'ALLOW FOR THIS CONNECTION', 'DENY'),
            'single-app projection': lambda f: rewrite_xml(f, '08-real-mediaprojection-prompt.xml', 'Entire screen', 'A single app'),
            'no system projection button': lambda f: rewrite_xml(f, '08-real-mediaprojection-prompt.xml', 'android:id/button1', 'android:id/button2'),
            'companion presented as Android launcher': lambda f: f.native['encryptedHomeLauncher'].update(resolvedComponent='black.mouse.port/.MainActivity'),
            'encrypted Home ACK missing': lambda f: f.android.update({'native-input-results.json': b'[]'}),
            'real native text not entered': lambda f: rewrite_xml(f, '10-native-after-real-input.xml', 'Дом Мауса53 Привет ', 'not entered'),
            'native tap after unlock did not act': lambda f: rewrite_xml(f, '18-native-after-lock-resume.xml', 'TAPS=2', 'TAPS=1'),
            'held pointer released before move': lambda f: f.native['touchReadback']['movedBeforeUp'].update(PRESSED=0),
            'Home gate omitted': lambda f: f.native['checks'].pop('homeFirstLaunchAndCameraDenialRecovery'),
        }
        for label, mutate in mutations.items():
            with self.subTest(label=label):
                fixture = ProofFixture(); mutate(fixture)
                with self.assertRaises(ValueError): fixture.verify()

    def test_public_evidence_rejects_private_peer_key_files_and_pem_material(self):
        for name, data in (('private-peer/signing.json', b'owned'), ('nested/private-signing-identity/key.json', b'owned'),
                           ('rendezvous/token.json', b'owned'), ('owner.keystore', b'owned'), ('certificate.pem', b'owned'),
                           ('innocent.log', b'-----BEGIN PRIVATE KEY-----\nOWNED UNIT FIXTURE\n')):
            with self.subTest(name=name), self.assertRaises(ValueError):
                E.public_evidence(MemoryEvidence({name: data}))
        result = E.public_evidence(MemoryEvidence({'summary.json': b'{"path":"/owned/private-peer/candidate.apk"}', 'snapshot.png': b'owned-unit-image'}))
        self.assertTrue(result['knownPrivatePeerAndKeyArtifactsAbsent'])
        self.assertEqual(len(result['files']), 2)

    def test_api_cannot_write_any_feed_tag_main_or_existing_release(self):
        with patch.object(P.subprocess, 'run') as execute, patch.object(P, 'CREATED_RELEASE_ID', None):
            for endpoint, method, payload in (
                ('repos/' + P.RELEASE_REPO + '/contents/' + P.CHANNEL_PATH, 'PUT', {}),
                ('repos/' + P.RELEASE_REPO + '/git/refs/heads/main', 'PATCH', {}),
                ('repos/' + P.RELEASE_REPO + '/git/refs/tags/' + P.TAG, 'POST', {}),
                ('repos/' + P.RELEASE_REPO + '/releases/464266736', 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'}),
                ('repos/' + P.RELEASE_REPO + '/releases/464266736', 'DELETE', None),
            ):
                with self.subTest(endpoint=endpoint), self.assertRaises(ValueError): P.gh_api(endpoint, method, payload)
            execute.assert_not_called()

    def test_main_branch_cannot_publish_even_with_a_configured_pin(self):
        with patch.object(P, 'configure', return_value={}), patch('sys.argv', ['mouse655-macos-preview.py']), \
                patch.dict(P.os.environ, {'GITHUB_REPOSITORY': P.RELEASE_REPO, 'GITHUB_REF': 'refs/heads/main',
                                          'GITHUB_EVENT_NAME': 'push'}, clear=True), patch.object(P.subprocess, 'run') as execute:
            with self.assertRaisesRegex(ValueError, 'exact reviewed owner-preview branch'): P.main()
            execute.assert_not_called()

    def test_release_payload_keeps_source_bytes_and_attaches_exact_checked_evidence(self):
        with tempfile.TemporaryDirectory(prefix='mouse55-payload-unit-') as directory:
            base = Path(directory); out = base / 'out'; out.mkdir()
            for name, data in ((P.DMG, b'owned-unit-dmg'), (P.ZIP, b'owned-unit-zip'), ('mouse-build.json', b'{}\n')):
                (out / name).write_bytes(data)
            sums = ''.join(P.digest(out / name) + '  ' + name + '\n' for name in (P.DMG, P.ZIP)).encode()
            (out / 'SHA256SUMS.txt').write_bytes(sums)
            files = {name: ((out / name).stat().st_size, P.digest(out / name)) for name in (P.DMG, P.ZIP, 'mouse-build.json', 'SHA256SUMS.txt')}
            paths, pins = {}, {}
            for kind in ('android', 'mac'):
                path = base / (kind + '.zip'); path.write_bytes(('owned-unit-' + kind + '-archive').encode())
                paths[kind] = path; pins[kind] = {'archiveSize': path.stat().st_size, 'archiveSHA256': P.digest(path)}
            verification = {'fullAcceptance': False, 'publicEvidence': {'android': {}, 'mac': {}}}
            with patch.dict(P.__dict__, {'FILES': files, 'EVIDENCE_PINS': pins, 'NOTES': 'Owned unit instructions'}):
                payload = P.prepare_payload(out, paths, verification)
            self.assertEqual(set(payload), set(P.PAYLOAD))
            self.assertEqual((out / 'source-SHA256SUMS.txt').read_bytes(), sums)
            self.assertEqual((out / P.ALIAS).read_bytes(), (out / P.DMG).read_bytes())
            for kind, name in P.EVIDENCE_NAMES.items(): self.assertEqual((out / name).read_bytes(), paths[kind].read_bytes())
            for name in (P.DMG, P.ZIP, 'mouse-build.json'): self.assertEqual(P.digest(out / name), files[name][1])
            for line in (out / 'SHA256SUMS.txt').read_text().splitlines():
                expected, name = line.split('  ', 1); self.assertEqual(expected, P.digest(out / name))

    def test_anonymous_readback_reads_all_evidence_bytes_without_authentication(self):
        class Response(io.BytesIO):
            status = 200
            url = 'https://release-assets.githubusercontent.com/owned-unit-fixture'
        data = b'owned-public-evidence-fixture'
        expected = {'size': len(data), 'digest': 'sha256:' + E.sha(data)}
        with patch.object(P.urllib.request, 'urlopen', return_value=Response(data)) as opener:
            result = P.anonymous_asset(P.EVIDENCE_NAMES['android'], expected)
            self.assertTrue(result['anonymousFullGet'])
            request = opener.call_args.args[0]
            self.assertIsNone(request.get_header('Authorization'))
            self.assertIsNone(request.get_header('Cookie'))
        for wrong in (data[:-1], data + b'extra', b'x' * len(data)):
            with self.subTest(wrong=wrong), patch.object(P.urllib.request, 'urlopen', return_value=Response(wrong)), self.assertRaises(ValueError):
                P.anonymous_asset(P.EVIDENCE_NAMES['android'], expected)

    def test_full_unit_fixture_accepts_and_explicitly_does_not_claim_physical_device(self):
        proof = ProofFixture().verify()
        self.assertTrue(proof['nativeScrcpyRawPowerTouchUnicodeVerified'])
        self.assertTrue(proof['companionWebRTCSourceAndGroupsVerified'])
        self.assertTrue(proof['retainedMac52To55NativeUpdateAndProfileVerified'])
        self.assertTrue(proof['homeUIVerified'])
        self.assertEqual(proof['homeUICheckCount'], 9)
        self.assertEqual(proof['controlUICheckCount'], 7)
        self.assertEqual(proof['nativeCompanionCheckCount'], 14)
        self.assertTrue(proof['nativeAPK52To53SameSignerVerified'])
        self.assertIs(proof['physicalPhoneVerified'], False)
        self.assertIs(proof['fullAcceptance'], False)

    def test_home9_ui_is_required_even_with_self_consistent_package_hashes(self):
        name = 'mouse55-port-ui/home-report.json'
        for mutation in ('missing', 'failed', 'empty', 'renamed-check', 'page-error', 'different-source'):
            with self.subTest(mutation=mutation):
                fixture = ProofFixture()
                if mutation == 'missing':
                    fixture.mac.pop(name)
                else:
                    value = json.loads(fixture.mac[name])
                    if mutation == 'failed':
                        value['reports'][0]['pass'] = False
                    elif mutation == 'empty':
                        value['reports'] = []
                    elif mutation == 'renamed-check':
                        value['reports'][0]['name'] = 'uncorroborated-check'
                    elif mutation == 'page-error':
                        value['pageErrors'] = ['Owned synthetic connection error']
                    else:
                        value['hashes']['port-ui.js'] = '0' * 64
                    fixture.mac[name] = encoded(value)
                with self.assertRaises(ValueError):
                    fixture.verify()

    def test_control7_requires_exact_current_source_sandbox_and_scope(self):
        name = 'mouse55-port-ui/summary-control.json'
        for mutation in ('missing', 'failed', 'empty', 'renamed-check', 'page-error', 'different-source', 'sandbox-off', 'mac-tcc-claim'):
            with self.subTest(mutation=mutation):
                fixture = ProofFixture()
                if mutation == 'missing': fixture.mac.pop(name)
                else:
                    value = json.loads(fixture.mac[name])
                    if mutation == 'failed': value['reports'][0]['pass'] = False
                    elif mutation == 'empty': value['reports'] = []
                    elif mutation == 'renamed-check': value['reports'][0]['name'] = 'uncorroborated-control'
                    elif mutation == 'page-error': value['pageErrors'] = ['Owned synthetic error']
                    elif mutation == 'sandbox-off': value['sandbox'] = False
                    elif mutation == 'mac-tcc-claim': value['macOSTCCVerified'] = True
                    else: value['hashes']['port-ui.js'] = '0' * 64
                    fixture.mac[name] = encoded(value)
                with self.assertRaises(ValueError): fixture.verify()

    def test_retained_scrcpy_proof_never_accepts_app_mode_screen_off_claim(self):
        fixture = ProofFixture(); build = fixture.synchronize()
        build['appModeHardwareScreenOffVerified'] = True
        with self.assertRaisesRegex(ValueError, 'app-mode display-off'):
            E.verify(build, MemoryEvidence(fixture.android), MemoryEvidence(fixture.mac), SOURCE, RUN, ATTEMPT, fixture.sources.__getitem__)

    def test_old_keychain_boundary_or_out_of_scope_profile_processes_are_refused(self):
        name = 'mouse-637-update-button.json'
        for key, value in [('boundary', 'oldWrite -> native49 -> native50 -> newRead'),
                           ('enabled', False), ('oldWriteInsideScope', False), ('newReadBeforeRestore', False)]:
            with self.subTest(key=key):
                fixture = ProofFixture()
                upgrade = json.loads(fixture.mac[name])
                upgrade['keychainScope'][key] = value
                fixture.mac[name] = encoded(upgrade)
                with self.assertRaisesRegex(ValueError, 'lifecycle/keychain proof'):
                    fixture.verify()

    def test_self_consistent_receipt_mutations_are_rejected_by_independent_raw_reader(self):
        def change_power(f):
            f.android['scrcpy/11-after-unicode-still-off.SurfaceFlinger.displays.txt'] = b'Display 123\n    powerMode=On\n'
        def change_unicode(f):
            f.android['scrcpy/10-off-native-unicode.xml'] = hierarchy(text='Mouse49 ASCII only!')
        def adb_input(f):
            f.android['scrcpy/adb-commands.json'] = encoded([{'args': ['-s', 'emulator-5554', 'shell', 'input', 'tap', '1', '1']}])
        def wrong_oracle(f):
            f.native['readbackOracle']['installedApkSha256'] = '0' * 64
        mutations = {
            'power was on': change_power, 'wrong native Unicode': change_unicode, 'ADB input substitute': adb_input,
            'wrong installed oracle': wrong_oracle,
            'run mismatch': lambda f: f.scrcpy.update(runId='124'),
            'native gate missing': lambda f: f.scrcpy['checks'].pop('nativeBackspaceWhileDisplayOff'),
            'no held pointer': lambda f: f.android.update({'scrcpy/07-native-moved-before-up.xml': hierarchy(pressed=0)}),
            'raw video not H264': lambda f: f.android.update({'scrcpy/first-keyframe.h264': b'not encoded video'}),
            'other forwards deleted': lambda f: f.scrcpy.update(forwardsAfterPortStop=[]),
            'wrong source blob': lambda f: f.rtc['hashes'].update({'desktop/mouse-main.cjs': '0' * 64}),
            'renderer peer substitute': lambda f: f.rtc.update(mainProcessPeer=False),
            'IPC video substitute': lambda f: f.rtc.update(videoViaLegacyIPC=1),
            'IPC bool substitute': lambda f: f.rtc.update(videoViaLegacyIPC=False),
            'physical claim': lambda f: f.rtc.update(physicalPhoneVerified=True),
            'failed RTC report': lambda f: f.rtc['reports'][0].update({'pass': False}),
            'wrong RTC encoded fixture': lambda f: f.rtc.update(fixtureSHA256='0' * 64),
            'suppressed accessibility': lambda f: f.native['readbackOracle'].update(dontSuppressAccessibilityServices=False),
            'missing immutable emulator snapshot': lambda f: f.android.pop('emulator-running.log'),
            'unmanifested private peer': lambda f: f.android.update({'private-peer/key.json': b'unit-owned-private-fixture'}),
            'missing baseline package dump': lambda f: f.android.pop('baseline-package.txt'),
            'no observed media pause': lambda f: f.native['lockObservation']['screen'].update(state='streaming'),
            'old frame count after resume': lambda f: f.native['resumeObservation'].update(frames=10),
            'boolean frame count': lambda f: f.native['resumeObservation'].update(frames=True),
            'resume still requires screen permission': lambda f: f.native['resumeObservation']['control'].update(needsScreenPermission=True),
            'pause observed after resume': lambda f: f.native['peerStateHistory'].reverse(),
            'pause missing from raw peer history': lambda f: f.native['peerStateHistory'].pop(0),
            'terminal peer state unavailable': lambda f: f.native.update(finalPeerStateRead=False),
        }
        for label, mutate in mutations.items():
            with self.subTest(label=label):
                fixture = ProofFixture(); mutate(fixture)
                with self.assertRaises(ValueError):
                    fixture.verify()

    def test_cross_job_evidence_cannot_be_changed_even_when_one_archive_matches(self):
        fixture = ProofFixture(); build = fixture.synchronize()
        fixture.android['scrcpy/first-config.h264'] += b'tampered'
        with self.assertRaises(ValueError):
            E.verify(build, MemoryEvidence(fixture.android), MemoryEvidence(fixture.mac), SOURCE, RUN, ATTEMPT, fixture.sources.__getitem__)

    def test_raw_profile_preservation_failure_is_not_replaced_by_packaged_boolean(self):
        fixture = ProofFixture()
        name = 'mouse-637-upgrade.json'
        upgrade = json.loads(fixture.mac[name]); upgrade['closedProfileUnchanged'] = False
        fixture.mac[name] = encoded(upgrade)
        with self.assertRaises(ValueError):
            fixture.verify()

    def test_surfaceflinger_rejects_virtual_wakefulness_or_ambiguous_displays(self):
        for data in (b'mWakefulness=Asleep\npowerMode=Off\n', b'Virtual Display 3\n    powerMode=Off\n',
                     b'Display 1\n    powerMode=Off\nDisplay 2\n    powerMode=On\n',
                     b'Display 1\n    powerMode=Off\n    powerMode=On\n'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                E.physical_display(data)

    def test_archive_rejects_path_traversal_links_duplicates_and_hash_mismatch(self):
        with tempfile.TemporaryDirectory(prefix='mouse55-publisher-zip-unit-') as temp:
            target = Path(temp) / 'fixture.zip'
            for kind in ('traversal', 'link', 'duplicate', 'hash'):
                with self.subTest(kind=kind):
                    with warnings.catch_warnings():
                        warnings.simplefilter('ignore', UserWarning)
                        with zipfile.ZipFile(target, 'w') as bundle:
                            if kind == 'link':
                                entry = zipfile.ZipInfo('linked'); entry.create_system = 3; entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                                bundle.writestr(entry, 'target')
                            else:
                                bundle.writestr('../escape' if kind == 'traversal' else 'safe', 'unit')
                                if kind == 'duplicate': bundle.writestr('safe', 'other')
                    pin = {'archiveSize': target.stat().st_size, 'archiveSHA256': E.sha(target.read_bytes())}
                    if kind == 'hash': pin['archiveSHA256'] = '0' * 64
                    with self.assertRaises(ValueError):
                        E.EvidenceArchive(target, pin)

    def test_template_and_absent_new_evidence_pins_cannot_publish(self):
        template = Path(__file__).with_name('mouse655-macos-preview-pin.template.json')
        with self.assertRaises(ValueError):
            P.configure(template)
        pin = json.loads(template.read_text())
        pin.update(template=False, source=SOURCE, run=RUN, attempt=ATTEMPT, job=21, artifact=31,
                   archiveSize=100, archiveSHA256='b' * 64, nativeAndroidEmulatorVerified=True,
                   nativeScrcpyEmulatorVerified=True, mainProcessWebRTCVerified=True, homeUIVerified=True, controlUIVerified=True,
                   changes=['unit fixture; not a release pin'])
        pin['files'] = {name: {'size': 1, 'sha256': 'c' * 64} for name in pin['files']}
        with tempfile.TemporaryDirectory(prefix='mouse55-publisher-pin-unit-') as temp:
            path = Path(temp) / 'fixture-pin.json'; path.write_bytes(encoded(pin))
            with self.assertRaises(ValueError):
                P.configure(path)
            pin['evidenceArtifacts'] = {'android': {'job': 22, 'artifact': 32, 'archiveSize': 200, 'archiveSHA256': 'd' * 64},
                                        'mac': {'job': 21, 'artifact': 33, 'archiveSize': 300, 'archiveSHA256': 'e' * 64}}
            path.write_bytes(encoded(pin))
            self.assertEqual(P.configure(path)['data']['evidenceArtifacts'], pin['evidenceArtifacts'])
            for key, invalid in (('template', None), ('template', 0), ('template', 'false'),
                                 ('version', '6.0.53'), ('workflow', '.github/workflows/mouse-macos-home53.yml'),
                                 ('workflow', '.github/workflows/mouse-android-home55.yml'),
                                 ('runner', 'macos-15')):
                wrong = copy.deepcopy(pin); wrong[key] = invalid; path.write_bytes(encoded(wrong))
                with self.subTest(key=key, invalid=invalid), self.assertRaises(ValueError):
                    P.configure(path)
            wrong = copy.deepcopy(pin); del wrong['template']; path.write_bytes(encoded(wrong))
            with self.assertRaises(ValueError):
                P.configure(path)
            for key in ('homeUIVerified', 'controlUIVerified'):
                pin[key] = False; path.write_bytes(encoded(pin))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    P.configure(path)
                pin[key] = True
            pin['evidenceArtifacts']['android']['artifact'] = 31; path.write_bytes(encoded(pin))
            with self.assertRaises(ValueError):
                P.configure(path)

    def test_protection_binds_all_main_feeds_and53_to49_bytes_tags_without_download_noise(self):
        paths = ('platforms', 'platforms/windows', 'platforms/linux', 'platforms/windows/mouse-x64/latest.json',
                 'platforms/linux/mouse-x64/latest.json', 'registry.json', 'channels/dev/windows.json', P.CHANNEL_PATH)
        tree = {'sha': '9' * 40, 'truncated': False, 'tree': [{'path': name, 'type': 'blob' if name.endswith('.json') else 'tree', 'sha': 'a' * 40} for name in paths]}
        releases, tags = {}, {}
        for number, expected in P.PRESERVED_MACS.items():
            name = f'quadro-macos-v{expected["version"]}-arm64'
            releases[name] = {'id': expected['releaseId'] or 465000001, 'tag_name': name, 'draft': False, 'prerelease': True,
                'target_commitish': expected['publisher'] or 'f' * 40, 'published_at': expected['publishedAt'],
                'assets': [{'id': int(number), 'name': f'Mouse-Browser-{expected["version"]}-mac-arm64.dmg',
                           'state': 'uploaded', 'size': expected['size'], 'digest': expected['digest'],
                           'browser_download_url': expected['url'], 'download_count': 100}]}
            tags[name] = {'ref': 'refs/tags/' + name, 'object': {'type': 'commit', 'sha': expected['publisher'] or 'f' * 40}}
        def api(endpoint):
            if endpoint.endswith('/git/ref/heads/main'): return {'ref': 'refs/heads/main', 'object': {'type': 'commit', 'sha': 'a' * 40}}
            if '/git/trees/' in endpoint: return copy.deepcopy(tree)
            if '/releases/tags/' in endpoint: return copy.deepcopy(releases[endpoint.rsplit('/', 1)[-1]])
            if '/git/ref/tags/' in endpoint: return copy.deepcopy(tags[endpoint.rsplit('/', 1)[-1]])
            raise AssertionError('Unexpected API: ' + endpoint)
        with patch.object(P, 'gh_api', api):
            baseline = P.preserved_state()
            self.assertEqual(set(baseline), {'mainCommit', 'mainTree', 'registryBlobs', 'mac53Release', 'mac53TagObject', 'mac52Release', 'mac52TagObject', 'mac51Release', 'mac51TagObject', 'mac50Release', 'mac50TagObject', 'mac49Release', 'mac49TagObject'})
            for release in releases.values(): release['assets'][0]['download_count'] += 1
            self.assertEqual(P.preserved_state(), baseline)
            tree['tree'][3]['sha'] = 'c' * 40
            self.assertNotEqual(P.preserved_state(), baseline)
            tree['tree'][3]['sha'] = 'a' * 40
            for name, release in releases.items():
                with self.subTest(release=name):
                    release['assets'][0]['size'] += 1
                    with self.assertRaises(ValueError): P.preserved_state()
                    release['assets'][0]['size'] -= 1
                    release['assets'].append({'name': 'changed-old-asset.zip', 'digest': 'sha256:' + 'a' * 64})
                    self.assertNotEqual(P.preserved_state(), baseline)
                    release['assets'].pop()
                    old = tags[name]['object']['sha']
                    tags[name]['object']['sha'] = 'b' * 40
                    with self.assertRaises(ValueError): P.preserved_state()
                    tags[name]['object']['sha'] = old
            self.assertEqual(P.preserved_state(), baseline)

    def test_evidence_provenance_rejects_other_attempt_or_artifact_after_job(self):
        run = {'repository': {'id': 10}, 'head_repository': {'id': 10}}
        pin = {'job': 21, 'artifact': 31, 'archiveSize': 100, 'archiveSHA256': 'a' * 64}
        job = {'id': 21, 'run_id': RUN, 'run_attempt': ATTEMPT, 'head_sha': SOURCE,
               'name': P.NATIVE_JOB, 'labels': [P.NATIVE_RUNNER], 'status': 'completed', 'conclusion': 'success',
               'started_at': '2026-11-30T10:00:00Z', 'completed_at': '2026-11-30T10:10:00Z'}
        artifact = {'id': 31, 'name': 'mouse55-native-android-2', 'expired': False, 'size_in_bytes': 100,
                    'digest': 'sha256:' + 'a' * 64, 'created_at': '2026-11-30T10:08:00Z', 'updated_at': '2026-11-30T10:09:00Z',
                    'workflow_run': {'id': RUN, 'head_sha': SOURCE, 'repository_id': 10, 'head_repository_id': 10}}
        def api(endpoint):
            return copy.deepcopy(job if '/jobs/' in endpoint else artifact)
        with patch.dict(P.__dict__, {'RUN': RUN, 'ATTEMPT': ATTEMPT, 'SOURCE': SOURCE}), patch.object(P, 'gh_api', api):
            self.assertEqual(P.evidence_provenance(run, pin, artifact['name'], P.NATIVE_JOB, P.NATIVE_RUNNER)['job']['id'], 21)
            job['run_attempt'] = 1
            with self.assertRaises(ValueError):
                P.evidence_provenance(run, pin, artifact['name'], P.NATIVE_JOB, P.NATIVE_RUNNER)
            job['run_attempt'] = ATTEMPT
            artifact['created_at'] = artifact['updated_at'] = '2026-11-30T10:11:00Z'
            with self.assertRaises(ValueError):
                P.evidence_provenance(run, pin, artifact['name'], P.NATIVE_JOB, P.NATIVE_RUNNER)


if __name__ == '__main__':
    unittest.main()
