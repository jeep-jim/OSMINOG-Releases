"""Publisher unit fixtures only: these tests do not establish device/CI acceptance."""
import base64
import copy
import importlib.util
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


E = load('mouse652-evidence')
P = load('mouse652-owner-update')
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


class ProofFixture:
    def __init__(self):
        self.sources = {name: ('unit-source:' + name).encode() for name in E.SCRCPY_SOURCES | E.RTC_SOURCES | E.COMPANION_SOURCES | {'desktop/mouse/port-ui.js', 'desktop/mouse/port.css'}}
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
        self.companion = {'apk': {'sha256': 'c' * 64, 'bytes': 1234}, 'source': {'commit': SOURCE}}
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
                    'mouse52-port-rtc/summary.json': encoded({'pass': True, 'actualRTCPeerConnections': True, 'sandbox': True, 'physicalAndroid': False, 'androidWebView': False, 'SAF': False, 'realOSPermissions': False})}
        for mode in ('direct', 'repair', 'control', 'ease', 'route', 'stability'):
            self.mac['mouse52-port-ui/summary-' + mode + '.json'] = encoded({'pass': True, 'mode': mode, 'sandbox': True, 'physicalPhoneVerified': False, 'nativeUSBVerified': False, 'macOSTCCVerified': False, 'pageErrors': [],
                'hashes': {name: E.sha(self.sources['desktop/mouse/' + name]) for name in ('port-ui.js', 'port-android.js', 'port.css')},
                'reports': [{'name': name, 'pass': True} for name in sorted({'direct': E.DIRECT_CHECKS, 'ease': E.EASE_CHECKS, 'route': E.ROUTE_CHECKS, 'stability': E.STABILITY_CHECKS}.get(mode, {'retained'}))]})
        self.candidate = {'name': 'Mouse-Browser-6.0.52-mac-arm64.dmg', 'size': 12345, 'sha256': 'e' * 64}
        for name in ('mouse-637-update-button', 'mouse-637-upgrade'):
            upgrade = {'ok': True, 'fromVersion': '6.0.51', 'toVersion': '6.0.52', 'physicalUserDeviceVerified': False, 'package': self.candidate,
                'ownedDefaultProfileRemovedAfterVerification': True, 'closedProfileUnchanged': True,
                'keychainScope': {'enabled': True, 'boundary': 'oldWrite -> native51 -> native52 -> newRead', 'oldWriteInsideScope': True, 'newReadBeforeRestore': True},
                'keychainNativeExit': dict.fromkeys(('rawLifecycleVerified', 'profileNativeExitsVerified', 'fourDistinctNativeProcessesVerified', 'ownedBundleEmpty', 'confirmedBeforeRestore'), True),
                'keychain': {'ok': True, 'ownedProcessesExitedBeforeRestore': True}}
            for phase in ('oldWrite', 'newRead'):
                result = {'ok': True, 'nativeExit': {'code': 0, 'signal': None}, 'profile': dict.fromkeys(('cookiePreserved', 'localStoragePreserved', 'bookmarkPreserved', 'tabPreserved', 'preferencesPreserved'), True)}
                report, log = name + '-' + phase + '.json', name + '-' + phase + '.log'
                self.mac[report] = encoded(result); self.mac[log] = b''
                upgrade[phase] = {'report': report, 'log': log, 'reportSha256': E.sha(self.mac[report]), 'logSha256': E.sha(self.mac[log]), 'result': result}
            self.mac[name + '.json'] = encoded(upgrade)

    def synchronize(self):
        self.android['native-peer-states.json'] = encoded({key: self.native[key] for key in
                                                         ('finalPeerState', 'finalPeerStateRead', 'peerStateHistory')})
        self.native['evidence'] = [{'file': name, **E.identity(data)} for name, data in self.android.items() if '/' not in name and name != 'summary.json']
        self.scrcpy['evidence'] = {name[len('scrcpy/'):]: E.identity(data) for name, data in self.android.items() if name.startswith('scrcpy/') and name != 'scrcpy/mouse649-scrcpy-native.json'}
        self.android['summary.json'] = encoded(self.native)
        self.android['scrcpy/mouse649-scrcpy-native.json'] = encoded(self.scrcpy)
        self.mac.update({'mouse52-native-android/' + name: data for name, data in self.android.items()})
        self.mac['mouse52-scrcpy-rtc/summary.json'] = encoded(self.rtc)
        return {'companion': self.companion, 'nativeUpdate': {'candidate': self.candidate}, 'easeUIVerified': True, 'routeUIVerified': True, 'stabilityUIVerified': True,
            'nativeAndroidInput': {'checks': self.native['checks'], 'summarySHA256': E.sha(self.android['summary.json'])},
            'nativeScrcpyInput': {**{key: self.scrcpy[key] for key in ('actualAndroidEmulator', 'physicalPhoneVerified', 'source', 'runId', 'runAttempt', 'server', 'checks')}, 'summarySHA256': E.sha(self.android['scrcpy/mouse649-scrcpy-native.json'])},
            'scrcpyWebRTC': {**{key: self.rtc[key] for key in ('mainProcessPeer', 'actualRTCPeerConnections', 'sandbox', 'H264Reencoded', 'videoViaLegacyIPC', 'actualAndroidEmulator', 'physicalPhoneVerified', 'source', 'runId', 'runAttempt')}, 'summarySHA256': E.sha(self.mac['mouse52-scrcpy-rtc/summary.json'])},
            'reports': [{'file': name, **E.identity(data)} for name, data in sorted(self.mac.items())]}

    def verify(self):
        return E.verify(self.synchronize(), MemoryEvidence(self.android), MemoryEvidence(self.mac), SOURCE, RUN, ATTEMPT, self.sources.__getitem__)


class PublisherEvidenceTests(unittest.TestCase):
    def test_full_unit_fixture_accepts_and_explicitly_does_not_claim_physical_device(self):
        proof = ProofFixture().verify()
        self.assertTrue(proof['nativeScrcpyRawPowerTouchUnicodeVerified'])
        self.assertTrue(proof['retainedMac51To52NativeUpdateAndProfileVerified'])
        self.assertTrue(proof['easeUIVerified'])
        self.assertTrue(proof['routeUIVerified'])
        self.assertTrue(proof['stabilityUIVerified'])
        self.assertIs(proof['physicalPhoneVerified'], False)
        self.assertIs(proof['fullAcceptance'], False)

    def test_simple_connection_ui_is_required_even_with_self_consistent_package_hashes(self):
        name = 'mouse52-port-ui/summary-ease.json'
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

    def test_companion_to_direct_route_requires_exact_current_source_and_no_physical_usb_claim(self):
        name = 'mouse52-port-ui/summary-route.json'
        for mutation in ('missing', 'failed', 'empty', 'renamed-check', 'page-error', 'different-source', 'native-usb-claim'):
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
                        value['reports'][0]['name'] = 'uncorroborated-route'
                    elif mutation == 'page-error':
                        value['pageErrors'] = ['Owned synthetic route error']
                    elif mutation == 'native-usb-claim':
                        value['nativeUSBVerified'] = True
                    else:
                        value['hashes']['port-ui.js'] = '0' * 64
                    fixture.mac[name] = encoded(value)
                with self.assertRaises(ValueError):
                    fixture.verify()
        fixture = ProofFixture()
        build = fixture.synchronize()
        build['routeUIVerified'] = False
        with self.assertRaisesRegex(ValueError, 'route UI binding'):
            E.verify(build, MemoryEvidence(fixture.android), MemoryEvidence(fixture.mac), SOURCE, RUN, ATTEMPT, fixture.sources.__getitem__)

    def test_periodic_refresh_stability_cannot_be_replaced_by_a_packaged_boolean(self):
        name = 'mouse52-port-ui/summary-stability.json'
        for mutation in ('missing', 'failed', 'empty', 'renamed-check', 'page-error', 'different-source', 'native-usb-claim', 'mac-tcc-claim'):
            with self.subTest(mutation=mutation):
                fixture = ProofFixture()
                if mutation == 'missing':
                    fixture.mac.pop(name)
                else:
                    value = json.loads(fixture.mac[name])
                    if mutation == 'failed': value['reports'][0]['pass'] = False
                    elif mutation == 'empty': value['reports'] = []
                    elif mutation == 'renamed-check': value['reports'][0]['name'] = 'uncorroborated-stability'
                    elif mutation == 'page-error': value['pageErrors'] = ['Owned synthetic stability error']
                    elif mutation == 'native-usb-claim': value['nativeUSBVerified'] = True
                    elif mutation == 'mac-tcc-claim': value['macOSTCCVerified'] = True
                    else: value['hashes']['port-ui.js'] = '0' * 64
                    fixture.mac[name] = encoded(value)
                with self.assertRaises(ValueError): fixture.verify()
        fixture = ProofFixture()
        build = fixture.synchronize()
        build['stabilityUIVerified'] = False
        with self.assertRaisesRegex(ValueError, 'stability UI binding'):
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
            'live emulator writer hashed': lambda f: f.android.update({'emulator.log': b'unit-still-live-log'}),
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
        with tempfile.TemporaryDirectory(prefix='mouse52-publisher-zip-unit-') as temp:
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
        template = Path(__file__).with_name('mouse652-owner-update-pin.template.json')
        with self.assertRaises(ValueError):
            P.configure(template)
        pin = json.loads(template.read_text())
        pin.update(template=False, source=SOURCE, run=RUN, attempt=ATTEMPT, job=21, artifact=31,
                   archiveSize=100, archiveSHA256='b' * 64, nativeAndroidEmulatorVerified=True,
                   nativeScrcpyEmulatorVerified=True, mainProcessWebRTCVerified=True, directUIVerified=True, easeUIVerified=True, routeUIVerified=True, stabilityUIVerified=True,
                   changes=['unit fixture; not a release pin'])
        pin['files'] = {name: {'size': 1, 'sha256': 'c' * 64} for name in pin['files']}
        with tempfile.TemporaryDirectory(prefix='mouse52-publisher-pin-unit-') as temp:
            path = Path(temp) / 'fixture-pin.json'; path.write_bytes(encoded(pin))
            with self.assertRaises(ValueError):
                P.configure(path)
            pin['evidenceArtifacts'] = {'android': {'job': 22, 'artifact': 32, 'archiveSize': 200, 'archiveSHA256': 'd' * 64},
                                        'mac': {'job': 21, 'artifact': 33, 'archiveSize': 300, 'archiveSHA256': 'e' * 64}}
            path.write_bytes(encoded(pin))
            self.assertEqual(P.configure(path)['data']['evidenceArtifacts'], pin['evidenceArtifacts'])
            for key in ('routeUIVerified', 'stabilityUIVerified'):
                pin[key] = False; path.write_bytes(encoded(pin))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    P.configure(path)
                pin[key] = True
            pin['evidenceArtifacts']['android']['artifact'] = 31; path.write_bytes(encoded(pin))
            with self.assertRaises(ValueError):
                P.configure(path)

    def test_protection_binds51_and50_and49_bytes_tags_other_feeds_without_download_counter_noise(self):
        paths = ('platforms', 'platforms/windows', 'platforms/linux', 'platforms/windows/mouse-x64/latest.json',
                 'platforms/linux/mouse-x64/latest.json', 'registry.json', 'channels/dev/windows.json', P.CHANNEL_PATH)
        tree = {'truncated': False, 'tree': [{'path': name, 'type': 'blob' if name.endswith('.json') else 'tree', 'sha': 'a' * 40} for name in paths]}
        releases, tags = {}, {}
        for number, expected in P.PRESERVED_MACS.items():
            name = f'quadro-macos-v{expected["version"]}-arm64'
            releases[name] = {'id': expected['releaseId'], 'tag_name': name, 'draft': False, 'prerelease': True,
                'target_commitish': expected['publisher'], 'published_at': expected['publishedAt'],
                'assets': [{'id': int(number), 'name': f'Mouse-Browser-{expected["version"]}-mac-arm64.dmg',
                           'state': 'uploaded', 'size': expected['size'], 'digest': expected['digest'],
                           'browser_download_url': expected['url'], 'download_count': 100}]}
            tags[name] = {'ref': 'refs/tags/' + name, 'object': {'type': 'commit', 'sha': expected['publisher']}}
        def api(endpoint):
            if '/git/trees/' in endpoint: return copy.deepcopy(tree)
            if '/releases/tags/' in endpoint: return copy.deepcopy(releases[endpoint.rsplit('/', 1)[-1]])
            if '/git/ref/tags/' in endpoint: return copy.deepcopy(tags[endpoint.rsplit('/', 1)[-1]])
            raise AssertionError('Unexpected API: ' + endpoint)
        with patch.object(P, 'gh_api', api):
            baseline = P.preserved_state()
            self.assertEqual(set(baseline), {'registryBlobs', 'mac51Release', 'mac51TagObject', 'mac50Release', 'mac50TagObject', 'mac49Release', 'mac49TagObject'})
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
        artifact = {'id': 31, 'name': 'mouse52-native-android-2', 'expired': False, 'size_in_bytes': 100,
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
