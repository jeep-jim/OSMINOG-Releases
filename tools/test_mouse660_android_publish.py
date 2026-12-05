import base64
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import struct
import zlib
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET
import zipfile

SPEC = importlib.util.spec_from_file_location('home60_publisher', Path(__file__).with_name('mouse660-android-publish.py'))
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)
LAYOUT_SPEC = importlib.util.spec_from_file_location('home60_layout_fixtures', Path(__file__).with_name('test_mouse660_android_layout.py'))
L = importlib.util.module_from_spec(LAYOUT_SPEC)
LAYOUT_SPEC.loader.exec_module(L)
EVIDENCE_SPEC = importlib.util.spec_from_file_location('home60_evidence', Path(__file__).with_name('mouse660-android-evidence.py'))
E = importlib.util.module_from_spec(EVIDENCE_SPEC)
EVIDENCE_SPEC.loader.exec_module(E)


def record(data):
    return {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def previous_feed_bytes():
    return (json.dumps({'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': M.PACKAGE,
                        'version': '6.0.59', 'versionCode': 659, 'signerSha256': M.SIGNER}, indent=2) + '\n').encode()


def previous_feed_pin(raw=None):
    raw = previous_feed_bytes() if raw is None else raw
    return {'path': M.FEED, 'gitBlobSha': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest(),
            **record(raw), 'version': '6.0.59', 'versionCode': 659, 'signerSha256': M.SIGNER}


def mac_anchor():
    # Synthetic contract fixture only; never a checked-in release pin.
    return {'publisher':'1'*40,'source':'b'*40,'sourceRun':10,'sourceAttempt':1,'releaseId':20,'feedBlob':'3'*40,
            'package':{'size':100,'sha256':'4'*64},'releaseSnapshotSHA256':'5'*64,'publicationReceiptSHA256':'6'*64,
            'website':{'run':30,'attempt':1,'job':40,'artifact':{'id':50,'name':'mouse60-website-1','size':100,'sha256':'7'*64}}}


def preflight_anchor():
    # Synthetic contract values; not a pin for any actual job or APK.
    helper = M.preflight_helper()
    names = helper.ROOT_FILES | {'signed-preflight.json', 'signed/apk.json', 'signed/receipt.json',
                                'signed/upgrade59/receipt.json', 'release/' + M.APK}
    return {'schema': helper.ANCHOR_SCHEMA, 'publisher': '8' * 40, 'workflowSha256': '9' * 64, 'run': 60, 'attempt': 1, 'job': 70,
            'artifact': {'id': 80, 'name': 'mouse-home60-signed-preflight-1', 'size': 100, 'sha256': 'a' * 64,
                         'files': {name: record(b'fixture') for name in names}}}

def synthetic_tv_port(directory):
    """Synthetic contract fixture only, never source/run or physical-device evidence."""
    values = {
        'home60-tv-retired-screen': dict(oldPhoneServicesAbsent=True, oldPhonePermissionsAbsent=True, tvEntryVisible=True,
                                       portComponentsAbsent=True, directHomeTvEntry=True),
        'home59-tv-phone-control': dict(realEncryptedSocket=True, localReceiverFixture=True, explicitUrlCommands=1,
            dpadOkReceived=True, phoneScreenOffDisconnect=True, wakeReconnectedWithoutNewApproval=True, automaticPlaybackStopSent=False,
            pointerShownOnConnection=True, touchpadSignedMotion=True, pointerClickReceived=True, pointerScrollReceived=True),
        'home59-tv-one-click': dict(rememberedPairUsed=True, requestedUrlCount=1, oldPhoneQrRejected=True, disconnectStoppedOnlyControl=True),
        'home60-tv-home-return': dict(backReturnsToHome=True, homeReturnsToExistingOwner=True, roomAndWindowSelectionPreserved=True),
    }
    def chunk(name, body):
        return struct.pack('>I', len(body)) + name + body + struct.pack('>I', zlib.crc32(name + body))
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 480, 800, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress((b'\x00' + b'\x80\x80\x80' * 480) * 800)) + chunk(b'IEND', b'')
    for name, flags in values.items():
        value = dict(fixture=True, physicalPhoneVerified=False, physicalTvVerified=False, **flags)
        (directory / (name + '.json')).write_text(json.dumps(value))
        root = ET.Element('hierarchy')
        ET.SubElement(root, 'node', {'package': E.DEBUG_PACKAGE, 'resource-id': 'tv_port',
                                    'bounds': '[0,0][480,800]', 'enabled': 'true'})
        if name == 'home60-tv-home-return':
            root = ET.Element('hierarchy')
            ET.SubElement(root, 'node', {'package': E.DEBUG_PACKAGE, 'resource-id': 'home_address',
                                       'bounds': '[10,700][470,780]', 'enabled': 'true'})
        (directory / (name + '.xml')).write_bytes(ET.tostring(root))
        (directory / (name + '.png')).write_bytes(png)


def pin_value():
    artifact = lambda job, ident, files: {'job': job, 'id': ident, 'size': 100, 'sha256': 'a' * 64, 'files': {n: record(b'fixture') for n in files}}
    return {'schema': 'mouse-home-android-pin/v1', 'template': False, 'enabled': True, 'readiness': True, 'version': '6.0.60', 'source': 'b' * 40,
            'run': 123, 'attempt': 2, 'workflowSha256': 'c' * 64, 'debugApkSha256': 'd' * 64,
            'artifacts': {'unsigned': artifact(234, 345, M.UNSIGNED_FILES),
                          'native': artifact(235, 346, (M.NATIVE_REQUIRED_FILES | M.layout_helper().REQUIRED) | {'screens/home.png', 'desktop-flash/evidence/flash.png'})},
            'existingFeed': previous_feed_pin(),
            'upgradeBaseline': copy.deepcopy(M.upgrade_helper().BASELINE), 'macosPublished': mac_anchor(),
            'signedPreflight': preflight_anchor(),
            'physicalPhoneVerified': False, 'fullAcceptance': False, 'changes': ['Reviewed fixture change']}


def extended_native_fixture(folder, pin):
    """Synthetic reader fixture only; these values are never a publication pin."""
    evidence = folder / 'screens/home54-evidence'
    write = lambda name, value: M.write_json(folder / name, value)
    flash_completion_fixture(folder)
    write('screens/home54-evidence/home60-surface-files.json', {
        **dict.fromkeys(('fixture','actualNativeBridge','oneFacade','screenCapabilityAbsent','retiredActionsRejected'),True), 'surface':'files'})
    write('screens/home54-evidence/flash-desktop-to-android.json', {'receivedDownloadCount': 3, 'receivedFolderActionVerified': True,
        'verifiedFiles': [{'path': name, 'size': size, 'sha256': digest} for name, (size, digest) in E.FLASH_DOWNLOAD_FILES.items()]})
    write('screens/home54-evidence/flash-unified-downloads.json', {'fixture': True, 'source': 'Flash', 'receivedDownloadCount': 3,
        'nativeFileActionVerified': True, 'nativeFolderActionVerified': True,
        'verifiedFiles': [{'name': name, 'size': size, 'sha256': digest,
                           'uri': 'content://black.mouse.home.test.flash.files/tree/receive/document/receive%2F' + name.replace('/', '%2F')}
                          for name, (size, digest) in E.FLASH_DOWNLOAD_FILES.items()]})
    baseline = {'versionCode': 660, 'version': '6.0.60', 'size': 268900001, 'sha256': pin['debugApkSha256'], 'signerSha256': 'f' * 64}
    candidate = {'versionCode': 661, 'version': '6.0.61', 'size': 269000001, 'sha256': 'e' * 64, 'signerSha256': 'f' * 64}
    write('update-fixture.json', {'schema': 'mouse-home-update-fixture/v1', 'fixture': True, 'publicRelease': False,
          'applicationId': E.DEBUG_PACKAGE, 'source': pin['source'], 'baseline': baseline, 'candidate': candidate})
    profile = 'guest-12345678-1234-1234-1234-123456789abc'
    windows = [{'id': 'one', 'roomId': 'room', 'url': 'mouse://home', 'desktopMode': False},
               {'id': 'two', 'roomId': 'room', 'url': 'https://example.invalid/', 'desktopMode': True}]
    sentinel = b'owned update sentinel'
    expected = {'schema': 'mouse-home-update-expectation/v1', 'fixture': True, 'publicRelease': False,
                'applicationId': E.DEBUG_PACKAGE, 'applicationLabel': 'Mouse', 'processBefore': 1234, 'fromCode': 660, 'toCode': 661,
                'profile': profile, 'baseline': {key: baseline[key] for key in ('sha256', 'size', 'signerSha256')}, 'candidate': candidate,
                'windows': windows, 'rooms': [{'id': 'room', 'name': 'Existing room'}],
                'bookmarks': [{'id': 'bookmark', 'url': 'https://update-fixture.invalid/bookmark/fixture', 'title': 'Retained bookmark', 'at': 123}],
                'activeRoom': 'room', 'activeWindow': 'one', 'theme': 'dark', 'language': 'en', 'welcomeComplete': True,
                'sentinel': {'path': 'files/updater58-preservation/sentinel.txt', **record(sentinel), 'preference': 'fixture'},
                'actualSettingsCheck': True, 'actualSettingsDownload': True, 'verifiedReady': True, 'installPermissionInitiallyGranted': False}
    write('screens/home54-evidence/update-expectation.json', expected)
    write('update-native-install.json', {**dict.fromkeys(E.UPDATE_FLAGS, True),
          'schema': 'mouse-home-system-update/v1', 'fixture': True, 'publicRelease': False, 'physicalPhoneVerified': False,
          'applicationId': E.DEBUG_PACKAGE, 'source': pin['source'], 'baseline': baseline, 'candidate': candidate,
          'fromCode': 660, 'toCode': 661, 'fromVersion': '6.0.60', 'toVersion': '6.0.61',
          'processBefore': 1234, 'processAfter': 2345, 'installPermissionInitiallyGranted': False,
          'unknownSourcesSettingsPackage': 'com.android.settings', 'installerPackage': 'com.android.packageinstaller',
          'installedApkSHA256': candidate['sha256'], 'installedApkSize': candidate['size']})
    write('update-replaced-process.json', {'processBefore': 1234, 'pidofExitCode': 1, 'pidofOutput': '', 'oldProcessGone': True})
    for name, code in (('before', 660), ('after', 661)):
        (folder / f'update-{name}-package.txt').write_text(f'Packages:\n  Package [{E.DEBUG_PACKAGE}]\n    userId=10251\n    versionCode={code} minSdk=26 targetSdk=35\n    versionName=6.0.{code - 600}\n')
    preserved = {**dict.fromkeys(E.PRESERVED_FLAGS, True), **{key: copy.deepcopy(expected[key]) for key in
        ('profile', 'windows', 'rooms', 'bookmarks', 'activeRoom', 'activeWindow', 'theme', 'language', 'welcomeComplete')},
        'sentinel': record(sentinel)}
    write('update-preserved-home.json', preserved)
    write('update-restored-workspace.json', {key: copy.deepcopy(expected[key]) for key in
        ('windows', 'rooms', 'bookmarks', 'activeRoom', 'activeWindow', 'theme', 'language')})
    (folder / 'update-restored-preferences.xml').write_text(f'<map><string name="profile">{profile}</string><string name="theme">dark</string><string name="language">en</string><boolean name="welcomeComplete" value="true"/><string name="updateFixtureSentinel">fixture</string></map>')
    write('update-feed.json', {'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': E.DEBUG_PACKAGE,
          'versionCode': 661, 'version': '6.0.61', 'size': candidate['size'], 'digest': 'sha256:' + candidate['sha256'],
          'signerSha256': candidate['signerSha256'], 'minSdk': 26, 'targetSdk': 35, 'url': 'http://127.0.0.1:18281/app-update-fixture.apk'})
    write('update-http.json', {'loopbackOnly': True, 'requests': [{'path': '/home-android.json', 'bytes': 500, 'complete': True},
          {'path': '/app-update-fixture.apk', 'bytes': candidate['size'], 'complete': True}]})
    write('screens/home54-evidence/home-update-policy-feed.json', {
        **dict.fromkeys(('fixture', 'productionSchemaAccepted', 'wrongSignerRefused', 'downgradeRefused', 'repositoryAndRedirectHostsBound'), True), 'refusedInputs': 24})
    write('screens/home54-evidence/home-update-policy-archive.json', {
        **dict.fromkeys(('fixture', 'actualPackageArchive', 'wrongDigestRefused', 'archiveVersionMismatchRefused', 'archiveSignerMismatchRefused', 'sameVersionInstallRefused', 'hypotheticalPreviousIdentity'), True),
        'actualInstalledPackage': E.DEBUG_PACKAGE, 'actualInstalledCode': 660, 'bytes': baseline['size'], 'sha256': baseline['sha256'],
        'actualSignerSha256': baseline['signerSha256'], 'actualSystemUpdate': False})
    write('screens/home54-evidence/home-update-policy-stream.json', {
        **dict.fromkeys(('fixture', 'oversizedObservedBytesRefused', 'foreignRedirectRefused', 'realSocketCancellation', 'cookiesAndAuthorizationAbsent', 'fileProviderConfined'), True),
        'realHttpRequests': 5, 'verifiedBytes': 262157, 'sha256': E.POLICY_STREAM_SHA})
    def xml_capture(path, *rows):
        root = ET.Element('hierarchy')
        for row in rows:
            ET.SubElement(root, 'node', {'package': E.DEBUG_PACKAGE, 'enabled': 'true', 'bounds': '[10,10][120,70]', **row})
        path.write_bytes(ET.tostring(root))
    for name, tag in (('update-install-ready', 'update_install'), ('update-install-return-ready', 'update_install'),
                      ('update-restored-home', 'home_address'), ('update-restored-settings', 'update_check')):
        xml_capture(folder / (name + '.xml'), {'resource-id': tag}, {'text': 'Installed 6.0.61'})
    for name, tag in (('update-available', 'update_download'), ('update-ready', 'update_install')):
        xml_capture(evidence / (name + '.xml'), {'resource-id': tag})
    for name, checked in (('before', 'false'), ('after', 'true')):
        # Actual source5 API35 layout; only the after-state below is synthetic.
        # Synthetic label/version adaptation of the retained API35 Settings structure.
        raw = Path(__file__).with_name('mouse660-android-unknown-sources-api35.xml').read_text()
        tree = ET.fromstring(raw.replace('Mouse Home', 'Mouse').replace('6.0.59', '6.0.60'))
        toggles = [node for node in tree.iter('node') if node.get('checkable') == 'true']
        assert len(toggles) == 1
        toggles[0].set('checked', checked)
        (folder / f'update-unknown-sources-{name}.xml').write_bytes(ET.tostring(tree))
    xml_capture(folder / 'update-system-confirmation.xml',
                {'package': 'com.android.packageinstaller', 'text': 'Mouse'},
                {'package': 'com.android.packageinstaller', 'text': 'Do you want to update this app?'},
                {'package': 'com.android.packageinstaller', 'class': 'android.widget.Button', 'resource-id': 'android:id/button1', 'text': 'Update'})


def flash_completion_fixture(folder):
    """Synthetic format tests, never measured performance or native acceptance."""
    evidence = folder / 'screens/home54-evidence'
    def peer(direction, count, complete=True, native_bytes=None):
        value = {'complete': complete, 'running': not complete, 'error': '', 'sent': 0, 'received': 0,
                 'maxFrame': 16384, 'openChannels': 0 if complete else 1, 'stunOnly': True,
                 'relayRejected': 'RELAY_FORBIDDEN', 'direct': [{'local': 'host', 'remote': 'srflx'}]}
        value[direction] = count
        if native_bytes is not None:
            value['native'] = {'readBytes': native_bytes}
        return value
    before = peer('received', 1049616, complete=False)
    desktop = peer('sent', 33587712, native_bytes=33554432)
    M.write_json(evidence / 'flash-background-observation.json', {
        'activityClosed': True, 'screenOff': True, 'desktopComplete': True, 'desktop': desktop,
        'foregroundNotification': True, 'publishedFile': True, 'publishedBytes': 33554432,
        'expectedBytes': 33554432, 'publishedSha256': E.FLASH_BACKGROUND_SHA, 'beforeActivityClose': before})
    M.write_json(evidence / 'flash-background-screen-off.json', {
        'activityClosed': True, 'screenOff': True, 'physicalPhone': False, 'verifiedBytes': 33554432,
        'sha256': E.FLASH_BACKGROUND_SHA, 'foregroundNotificationBeforeActivityClose': True,
        'serviceBeforeActivityClose': {'running': True, 'foreground': True, 'processIds': [1234]},
        'foregroundNotificationAfterCleanup': False, 'serviceAfterCleanup': {'running': False, 'foreground': False, 'processIds': []},
        'cleanupWaitMs': 100, 'beforeActivityClose': before, 'desktop': desktop})
    files = []
    for index in range(17):
        size = 196480 if index == 16 else 196470
        files.append({'path': f'Photos/image-{index + 1:02d}.webp', 'size': size,
                      'sha256': hashlib.sha256(bytes([index + 1]) * size).hexdigest()})
    M.write_json(evidence / 'flash-seventeen-file-timing.json', {
        'nativeAndroidWebView': True, 'physicalPhone': False, 'fileCount': 17, 'verifiedBytes': 3340000,
        'verifiedFiles': files, 'connectionSetupMs': 2000, 'acceptToProtocolCompleteMs': 3000,
        'acceptToVerifiedMs': 3000, 'verifiedBytesPerSecond': 1113333,
        'timing': {'clock': 'android.os.SystemClock.elapsedRealtime', 'connectionStartedMs': 1000,
                   'authenticatedObservedMs': 3000, 'acceptClickStartedMs': 4000, 'protocolCompleteObservedMs': 7000,
                   'independentAuditStartedMs': 7001, 'independentAuditFinishedMs': 7030},
        'android': peer('received', 3343536), 'desktop': peer('sent', 3343536, native_bytes=3340000)})


class PublicationRefusals(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='mouse60-publish-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def configure(self, value):
        p = self.root / 'pin.json'; p.write_text(json.dumps(value)); return M.configure(p)

    def test_public_readiness_requires_exact_reviewed_probe_and_connection_requests(self):
        # Mock only the downloaded probe boundary; no public request or fixture
        # program is executed by this refusal test.
        data = b'# Synthetic readiness probe fixture only.\n'.ljust(5780, b' ')
        verified = record(data)
        receipt = dict(ready=True, connectionRequestsRequired=True, avatarPresetsRequired=True,
                       identity={'connectionRequestsReady': True, 'avatarPresetsReady': True, 'pinnedIssuerMatches': True},
                       accountsCreated=0, transferRoomsCreated=0, filesUploaded=0)
        def execute(arguments, timeout):
            self.assertIn('--require-ready', arguments)
            self.assertIn('--require-connections', arguments)
            self.assertIn('--require-avatars', arguments)
            self.assertEqual(timeout, 75)
            Path(arguments[arguments.index('--output') + 1]).write_text(json.dumps(receipt))
        with patch.object(M, 'PUBLIC_PROBE_SHA', verified['sha256']), \
                patch.object(M, 'public_get', return_value=(verified, data)) as download, \
                patch.object(M, 'run', side_effect=execute) as launch:
            self.assertEqual(M.public_services({'source': 'b' * 40}, self.root), receipt)
            self.assertIn('/' + 'b' * 40 + '/infra/mouse-services/public-probe.py', download.call_args.args[0])
            for changed in ({**verified, 'size': 4707}, {**verified, 'sha256': '0' * 64}):
                download.return_value = (changed, data)
                launch.reset_mock()
                with self.assertRaisesRegex(ValueError, 'Public probe differs'):
                    M.public_services({'source': 'b' * 40}, self.root)
                launch.assert_not_called()
            download.return_value = (verified, data)
            original = copy.deepcopy(receipt)
            for mutate in (lambda value: value.update(avatarPresetsRequired=False),
                           lambda value: value['identity'].update(avatarPresetsReady=False),
                           lambda value: value['identity'].update(pinnedIssuerMatches=False)):
                receipt.clear(); receipt.update(copy.deepcopy(original)); mutate(receipt)
                with self.assertRaisesRegex(ValueError, 'read-only readiness'):
                    M.public_services({'source': 'b' * 40}, self.root)

    def test_template_missing_pins_wrong_package_and_boolean_ids_refused(self):
        valid = pin_value(); self.assertEqual(self.configure(valid), valid)
        for change in (lambda p: p.update(template=True), lambda p: p.update(enabled=False), lambda p: p.update(readiness=False),
                       lambda p: p.update(enabled=1), lambda p: p.update(readiness='true'), lambda p: p.update(version='6.0.53'),
                       lambda p: p.update(source='main'), lambda p: p.update(run=True), lambda p: p.update(attempt=0),
                       lambda p: p.update(physicalPhoneVerified=True), lambda p: p.update(fullAcceptance=True),
                       lambda p: p.update(latest=True), lambda p: p['artifacts']['native'].update(id=345),
                       lambda p: p.pop('existingFeed'), lambda p: p['existingFeed'].update(version='6.0.60'),
                       lambda p: p['existingFeed'].update(versionCode=660), lambda p: p['existingFeed'].update(signerSha256='0' * 64),
                       lambda p: p['existingFeed'].update(gitBlobSha='main'), lambda p: p['existingFeed'].update(size=True),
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
        with self.assertRaisesRegex(ValueError, 'Reviewed pin changed'):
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
        report = "package: name='black.mouse.home' versionCode='660' versionName='6.0.60'\nsdkVersion:'26'\ntargetSdkVersion:'35'\napplication-label:'Mouse'\nlaunchable-activity: name='black.mouse.home.MainActivity'\n"
        M.badging(report)
        for changed in (report.replace('660', '653'), report.replace('black.mouse.home', 'black.mouse.port'),
                        report.replace("sdkVersion:'26'", "sdkVersion:'27'"), report + 'application-debuggable\n'):
            with self.assertRaises(ValueError): M.badging(changed)

    def test_badging_accepts_each_aosp_minimum_label_without_weakening_identity(self):
        for minimum in ("sdkVersion:'26'", "minSdkVersion:'26'", "minSdkVersion : '26'"):
            report = "package: name='black.mouse.home' versionCode='660' versionName='6.0.60' platformBuildVersionName='16'\n" + minimum + "\ntargetSdkVersion:'35'\napplication-label:'Mouse'\nlaunchable-activity: name='black.mouse.home.MainActivity' label='Mouse' icon=''\n"
            M.badging(report)
            for changed in (report.replace("'26'", "'25'"), report.replace("'35'", "'34'"),
                            report.replace("versionName='6.0.60'", "versionName='6.0.61'"),
                            report.replace('MainActivity', 'FlashActivity'), report + 'application-debuggable\n'):
                with self.assertRaises(ValueError): M.badging(changed)

    def test_badging_rejects_duplicate_conflicting_missing_or_lookalike_manifest_records(self):
        package = "package: name='black.mouse.home' versionCode='660' versionName='6.0.60'\n"
        report = package + "minSdkVersion:'26'\ntargetSdkVersion:'35'\napplication-label:'Mouse'\nlaunchable-activity: name='black.mouse.home.MainActivity'\n"
        for changed in (report + "sdkVersion:'26'\n", report + "sdkVersion:'27'\n", report + "minSdkVersion:'26'\n",
                        report + "targetSdkVersion:'35'\n", report + "targetSdkVersion:'36'\n", report + package,
                        report + "package: name='black.mouse.port' versionCode='653' versionName='6.0.53'\n",
                        report.replace("versionName='6.0.60'", "versionName='6.0.60' versionCode='653'"),
                        report.replace("versionName='6.0.60'", "versionName='6.0.60' versionName='6.0.60'"),
                        report.replace("versionName='6.0.60'", "versionName='6.0.60' name='other.app'"),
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
        from test_mouse660_android_platform import make_platform_fixture, make_software_keyboard_fixture
        make_platform_fixture(folder, 'mouse-home60-source')
        make_software_keyboard_fixture(folder, 'mouse-home60-source')
        r = {'schema': 'mouse-home-android-native/v1', 'source': p['source'], 'run': str(p['run']), 'attempt': str(p['attempt']),
             'apkSha256': p['debugApkSha256'], 'passed': True, 'physicalPhoneVerified': False, 'instrumentedTests': 6,
             'avatarTests': 2, 'avatarChoiceVerified': True, 'flashNativeTests': 6, 'directFlashVerified': True, 'normalWorkspaceSurvivesProcessDeath': True,
             'credentialTests': 3, 'credentialSaveFillVerified': True, 'webFileTests': 2, 'webFileInteractionsVerified': True,
             'themeSurvivesProcessDeath': True, 'processRestartVisible': True, 'welcomeTests': 3, 'tvPortTests': 3,
             'flashDurabilityTests': 3, 'iconDecodeTests': 3, 'failedStages': [], 'flashProcessRestartTests': 2,
             'flashCheckpointSurvivesProcessDeath': True, 'flashResumeRequiresNewConsent': True,
             'glassTests': 1, 'glassPageNativeVerified': True, 'screenSharingRemoved': True, 'searchAndPasswordEyeVerified': True, 'updatePolicyTests': 3, 'updateButtonTests': 1,
             'retiredScreenBridgeRefused': True, 'receivedFlashDownloadsVerified': True,
             'receivedFlashDownloadsSurviveProcessDeath': True,
             'actualSettingsUpdateVerified': True, 'updatePreservesHome': True, 'updateFixtureOnly': True,
             'updateFromCode': 660, 'updateToCode': 661, 'updateCandidateSha256': 'e' * 64, 'layoutTests': 3, 'referenceLayoutVerified': True}
        (folder / 'receipt.json').write_text(json.dumps(r))
        for key, (filename, _, _) in M.NATIVE_GROUPS.items():
            (folder / filename).write_text(f'OK ({r[key]} tests)\n')
        tv_methods = ('phoneControlServicesAndPermissionsAreRemoved', 'realPhoneUiPairsSendsLinkAndDpadThenReconnectsAfterScreenOff', 'savedPairOpensRequestedLinkOnceAndInvalidQrNeverConnects')
        (folder / 'tv-port-instrumentation.txt').write_text(''.join('INSTRUMENTATION_STATUS: test=' + method + '\n' for method in tv_methods) + 'OK (3 tests)\n')
        for filename in ('flash-process-prepare-instrumentation.txt', 'flash-process-restore-instrumentation.txt'):
            (folder / filename).write_text('OK (1 test)\n')
        for name, checks in M.CREDENTIAL_EVIDENCE.items():
            M.write_json(folder / f'screens/home54-evidence/{name}.json', {
                'schema': 'mouse-gecko-credentials/v1', 'passed': True, 'actualGecko': True, 'actualHttps': True,
                'certificateExceptionUsed': False, 'actualNativePromptDelegate': True,
                'actualNativeDialogs': name != 'credentials-cross-origin-frame', 'syntheticAccountPasswordFixture': True,
                'biometricAuthenticationVerified': False, 'physicalPhoneVerified': False, 'checks': {k: True for k in checks},
            })
        for name, expected in M.WEB_FILE_EVIDENCE.items():
            M.write_json(folder / f'screens/home54-evidence/{name}.json', expected)
        M.write_json(folder / 'screens/home54-evidence/welcome-preservation.json', {
            'language': 'ru', 'explicitNativeChoice': True, 'welcomePersisted': True, 'normalWindowsPreserved': 2,
            'activityRestartVerified': True, 'languageCatalogCount': 72})
        M.write_json(folder / 'screens/home54-evidence/compact-geometry.json', {
            'schema': 'mouse-home57-reference-geometry/v1', 'density': 2.0, 'toolbarPx': 144, 'toolbarDp': 72.0,
            'toolbarTop': 50, 'toolbarLeft': 0, 'toolbarRight': 800,
            'safeInsets': {'top': 50, 'left': 0, 'right': 0, 'bottom': 46}, 'displayCutoutRects': [],
            'contentTop': 310, 'contentBottom': 1600, 'roomsTop': 194, 'roomsBottom': 290, 'addressTop': 1610, 'addressBottom': 1754,
            'burrowInsideHeader': True, 'sheetLeft': 0, 'sheetRight': 800, 'screenWidth': 800, 'screenHeight': 1800, 'sheetBottom': 1800})
        M.write_json(folder / 'screens/home54-evidence/flash-process-prepare.json', {
            'fixture': True, 'pid': 1234, 'checkpointBytes': M.FLASH_RESTART_OFFSET, 'totalBytes': M.FLASH_RESTART_BYTES, 'sha256': M.FLASH_RESTART_SHA,
            'completedDownloadCount': 1})
        M.write_json(folder / 'flash-process-stop.json', {'processBefore': 1234, 'pidofExitCode': 1, 'pidofOutput': '', 'forceStopSucceeded': True})
        M.write_json(folder / 'screens/home54-evidence/flash-process-restart.json', {
            'fixture': True, 'processBefore': 1234, 'processAfter': 2345, 'resumedOffset': M.FLASH_RESTART_OFFSET,
            'verifiedBytes': M.FLASH_RESTART_BYTES, 'sha256': M.FLASH_RESTART_SHA, 'freshSourceCapability': True,
            'freshReceiveCapability': True, 'newPeerApprovalRequired': True, 'automaticReconnect': False,
            'receivedDownloadsSurviveProcessDeath': True, 'receivedDownloadUrisVerified': True, 'receivedDownloadCount': 2})
        extended_native_fixture(folder, p)
        from test_mouse660_android_glass import glass_fixture
        glass_fixture(folder, r)
        layout_folder = L.write_layout_fixture(folder)
        root = ET.parse(layout_folder / 'home57-reference-light.xml').getroot()
        ET.SubElement(root, 'node', {'package': E.DEBUG_PACKAGE, 'enabled': 'true', 'resource-id': 'home_content', 'bounds': '[20,310][780,1600]'})
        (layout_folder / 'compact-home-light.xml').write_bytes(ET.tostring(root))
        (layout_folder / 'compact-home-light.png').write_bytes((layout_folder / 'home57-reference-light.png').read_bytes())
        synthetic_tv_port(folder / 'screens/home54-evidence')
        from test_mouse660_android_avatars import native_fixture
        native_fixture(folder)
        r.update(E.verify_tv_port(folder / 'screens/home54-evidence', E.DEBUG_PACKAGE))
        M.write_json(folder / 'receipt.json', r)
        return p, folder, r

    def test_native_flags_need_raw_passed_instrumentation_and_exact_apk(self):
        pin, folder, value = self.native(); self.assertEqual(M.validate_native(pin, folder), value)
        for change in (lambda r: r.update(passed=False), lambda r: r.update(apkSha256='a' * 64), lambda r: r.update(attempt='1'),
                       lambda r: r.update(source='a' * 40), lambda r: r.update(run='124'),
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

    def test_source_keyboard_precondition_needs_its_own_complete_raw_observations(self):
        for missing in M.KEYBOARD_FILES:
            pin = pin_value(); pin['artifacts']['native']['files'].pop(missing)
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                self.configure(pin)
        pin, folder, value = self.native()
        self.assertEqual(M.validate_native(pin, folder), value)
        for missing in M.KEYBOARD_FILES:
            path = folder / missing; original = path.read_bytes(); path.unlink()
            with self.subTest(missing=missing), self.assertRaises((ValueError, FileNotFoundError)):
                M.validate_native(pin, folder)
            path.write_bytes(original)
        path = folder / 'keyboard/keyboard-precondition.json'; original = path.read_bytes()
        proof = json.loads(original); proof['keyboardBehaviorVerified'] = True
        path.write_text(json.dumps(proof))
        with self.assertRaises(ValueError):
            M.validate_native(pin, folder)
        path.write_bytes(original)
        path = folder / 'keyboard/avd-name.txt'; original = path.read_bytes()
        self.assertIn(b'mouse-home60-source', original)
        path.write_bytes(original.replace(b'mouse-home60-source', b'mouse-home60-signed'))
        with self.assertRaises(ValueError):
            M.validate_native(pin, folder)

    def test_source_image_proof_cannot_use_an_old_sdk_or_another_avd_stage(self):
        from test_mouse660_android_platform import make_platform_fixture
        for missing in M.PLATFORM_FILES:
            pin = pin_value(); pin['artifacts']['native']['files'].pop(missing)
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                self.configure(pin)
        pin, folder, value = self.native()
        self.assertEqual(M.validate_native(pin, folder), value)
        path = folder / 'platform/runtime-properties.txt'; original = path.read_text()
        for changed in (original.replace('ro.build.version.sdk=36', 'ro.build.version.sdk=35'),
                        original.replace('/13818094:', '/12368160:')):
            path.write_text(changed)
            with self.assertRaisesRegex(ValueError, 'Booted emulator'):
                M.validate_native(pin, folder)
        path.write_text(original)
        path.unlink()
        with self.assertRaises((ValueError, FileNotFoundError)):
            M.validate_native(pin, folder)
        make_platform_fixture(folder, 'mouse-home60-signed')
        with self.assertRaisesRegex(ValueError, 'AVD name'):
            M.validate_native(pin, folder)

    def test_signed_boot_guard_rejects_sdk35_before_any_install_or_ui_action(self):
        class DisplayProbeReached(Exception):
            pass
        for sdk in ('35', '36'):
            calls = []
            def observe(arguments, **kwargs):
                calls.append(arguments)
                self.assertGreater(kwargs['timeout'], 0)
                if arguments == ['adb', 'wait-for-device']:
                    return SimpleNamespace(returncode=0, stdout=b'')
                if arguments[:3] == ['adb', 'shell', 'getprop']:
                    value = {'ro.kernel.qemu': '1', 'ro.build.version.sdk': sdk, 'sys.boot_completed': '1'}[arguments[3]]
                    return SimpleNamespace(returncode=0, stdout=(value + '\n').encode())
                self.assertEqual(arguments, ['adb', 'shell', 'wm', 'size'])
                raise DisplayProbeReached()
            with self.subTest(sdk=sdk), patch.object(M, 'run', side_effect=observe):
                if sdk == '35':
                    with self.assertRaisesRegex(ValueError, 'Android36 emulator required'):
                        M.prepare_signed_emulator(self.root)
                    self.assertNotIn(['adb', 'shell', 'wm', 'size'], calls)
                else:
                    with self.assertRaises(DisplayProbeReached):
                        M.prepare_signed_emulator(self.root)
            self.assertTrue(all(call[1] in ('wait-for-device', 'shell') for call in calls))
            self.assertFalse(any('install' in call or 'input' in call for call in calls))

    def test_signed_observation_requires_raw_image_and_exact_declared_sdk36(self):
        from test_mouse660_android_platform import make_platform_fixture, make_software_keyboard_fixture
        pin = pin_value()
        out = self.root / 'signed-observations'; signed = out / 'signed'
        make_platform_fixture(signed, 'mouse-home60-signed')
        make_software_keyboard_fixture(signed, 'mouse-home60-signed')
        meta = {'sha256': 'a' * 64, 'size': 270000001, 'signerSha256': M.SIGNER}
        native = {**meta, 'passed': True, 'physicalPhoneVerified': False, 'physicalTvVerified': False,
                  'processIdBefore': 1234, 'processIdAfter': 5678, 'emulatorApi': 36}
        native.update(dict.fromkeys(('actualSignedApkInstalled', 'firstLaunchWelcomeVisible', 'explicitLanguageChoice',
            'welcomeNotRepeatedAfterRestart', 'nativeHomeVisible', 'topHomeVisible', 'newWindowVisible',
            'processRestartVisible', 'nativeTvPortVisible', 'retiredPhoneControlAbsent'), True))
        # The existing independent upgrade/avatar readers have their own raw suites.
        # This boundary exercises the actual platform reader before delegating to them.
        upgrade, avatars = Mock(), Mock()
        with patch.object(M, 'upgrade_helper', return_value=SimpleNamespace(verify_upgrade_evidence=upgrade)), \
                patch.object(M, 'avatar_helper', return_value=SimpleNamespace(verify_signed=avatars)):
            M.write_json(signed / 'receipt.json', native)
            self.assertEqual(M.verify_signed_observations(pin, out, meta), meta)
            upgrade.assert_called_once(); avatars.assert_called_once()
            for invalid in (35, '36', True, None):
                M.write_json(signed / 'receipt.json', {**native, 'emulatorApi': invalid})
                upgrade.reset_mock(); avatars.reset_mock()
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    M.verify_signed_observations(pin, out, meta)
                upgrade.assert_not_called(); avatars.assert_not_called()
            M.write_json(signed / 'receipt.json', native)
            keyboard = signed / 'keyboard/keyboard-precondition.json'
            original_keyboard = keyboard.read_bytes(); keyboard.unlink()
            with self.assertRaises((ValueError, FileNotFoundError)):
                M.verify_signed_observations(pin, out, meta)
            upgrade.assert_not_called(); avatars.assert_not_called()
            keyboard.write_bytes(original_keyboard)
            (signed / 'platform/image-provenance.json').unlink()
            with self.assertRaises((ValueError, FileNotFoundError)):
                M.verify_signed_observations(pin, out, meta)
            upgrade.assert_not_called(); avatars.assert_not_called()

    def test_new_native_gate_cannot_omit_source_evidence_or_replace_execution_with_a_flag(self):
        required = ['welcome-instrumentation.txt', 'tv-port-instrumentation.txt', 'flash-durability-instrumentation.txt',
                    'icon-instrumentation.txt', 'flash-process-prepare-instrumentation.txt', 'flash-process-restore-instrumentation.txt',
                    'flash-process-stop.json', 'screens/home54-evidence/flash-process-prepare.json',
                    'screens/home54-evidence/flash-process-restart.json', 'screens/home54-evidence/compact-geometry.json',
                    'screens/home54-evidence/home60-tv-retired-screen.png', 'screens/home54-evidence/welcome-preservation.json']
        for missing in required:
            pin = pin_value(); pin['artifacts']['native']['files'].pop(missing)
            with self.subTest(missing=missing), self.assertRaises(ValueError): self.configure(pin)
        pin, folder, original = self.native()
        for key in ('welcomeTests', 'tvPortTests', 'flashDurabilityTests', 'iconDecodeTests', 'glassTests', 'updatePolicyTests'):
            for count in (0, 2, True, '3', None):
                changed = {**original, key: count}
                M.write_json(folder / 'receipt.json', changed)
                with self.subTest(key=key, count=count), self.assertRaises(ValueError): M.validate_native(pin, folder)
        for changed in ({**original, 'failedStages': ['port']}, {**original, 'flashNativeTests': 4},
                        {**original, 'flashCheckpointSurvivesProcessDeath': False}, {**original, 'flashResumeRequiresNewConsent': False},
                        {**original, 'flashProcessRestartTests': True}, {**original, 'flashProcessRestartTests': 1}):
            M.write_json(folder / 'receipt.json', changed)
            with self.assertRaises(ValueError): M.validate_native(pin, folder)
        M.write_json(folder / 'receipt.json', original)
        for filename, count in [('welcome-instrumentation.txt', 3), ('tv-port-instrumentation.txt', 3),
                                ('flash-durability-instrumentation.txt', 3), ('icon-instrumentation.txt', 3),
                                ('flash-process-prepare-instrumentation.txt', 1), ('flash-process-restore-instrumentation.txt', 1),
                                ('flash-instrumentation.txt', 6), ('glass-instrumentation.txt', 1),
                                ('update-policy-instrumentation.txt', 3), ('update-instrumentation.txt', 1)]:
            target = folder / filename; good = target.read_text()
            for raw in ('', f'OK ({count - 1} tests)\n', f'FAILURES!!!\nOK ({count} tests)\n',
                        f'OK ({count} tests)\nOK ({count} tests)\n', f'OK ({count} tests)\nProcess crashed\n'):
                target.write_text(raw)
                with self.subTest(log=filename, raw=raw), self.assertRaises(ValueError): M.validate_native(pin, folder)
            target.write_text(good)

    def test_flash_restart_needs_actual_stop_new_process_exact_acknowledged_bytes_and_new_consent(self):
        pin, folder, _ = self.native()
        cases = {
            'screens/home54-evidence/flash-process-prepare.json': [
                {'fixture': False}, {'pid': True}, {'checkpointBytes': 1}, {'totalBytes': M.FLASH_RESTART_BYTES + 1}, {'sha256': '0' * 64}],
            'flash-process-stop.json': [
                {'processBefore': 2345}, {'pidofExitCode': 2}, {'pidofExitCode': True}, {'pidofOutput': '1234'}, {'forceStopSucceeded': False}],
            'screens/home54-evidence/flash-process-restart.json': [
                {'fixture': False}, {'processBefore': 2345}, {'processAfter': 1234}, {'processAfter': True},
                {'resumedOffset': 0}, {'resumedOffset': M.FLASH_RESTART_OFFSET - 1}, {'verifiedBytes': M.FLASH_RESTART_BYTES - 1},
                {'sha256': '0' * 64}, {'freshSourceCapability': False}, {'freshReceiveCapability': False},
                {'newPeerApprovalRequired': False}, {'automaticReconnect': True}],
        }
        for filename, mutations in cases.items():
            path = folder / filename; original = json.loads(path.read_text())
            for update in mutations:
                M.write_json(path, {**original, **update})
                with self.subTest(file=filename, mutation=update), self.assertRaises(ValueError): M.validate_native(pin, folder)
            M.write_json(path, original)

    def test_glass_and_system_update_require_every_raw_evidence_member(self):
        for missing in sorted(M.GLASS_FILES | M.UPDATE_FILES | {'glass-instrumentation.txt',
                              'update-policy-instrumentation.txt', 'update-instrumentation.txt'}):
            pin = pin_value(); pin['artifacts']['native']['files'].pop(missing)
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                self.configure(pin)

    def test_flash_background_and_timing_need_all_exact_pinned_members(self):
        for missing in sorted(M.FLASH_COMPLETION_FILES):
            pin = pin_value(); pin['artifacts']['native']['files'].pop(missing)
            with self.subTest(missing=missing), self.assertRaises(ValueError): self.configure(pin)
        pin, folder, _ = self.native()
        for name in M.FLASH_COMPLETION_FILES:
            path = folder / name; original = path.read_bytes(); path.unlink()
            with self.subTest(missing=name), self.assertRaises(ValueError): M.validate_native(pin, folder)
            path.write_bytes(original)

    def test_background_requires_full_hash_both_terminal_states_and_actual_service_cleanup(self):
        pin, folder, _ = self.native()
        changes = {
            'flash-background-screen-off.json': [
                lambda v: v.update(activityClosed=False), lambda v: v.update(screenOff=False),
                lambda v: v.update(physicalPhone=True), lambda v: v.update(verifiedBytes=33554431),
                lambda v: v.update(verifiedBytes=True), lambda v: v.update(sha256='0' * 64),
                lambda v: v.update(foregroundNotificationBeforeActivityClose=False),
                lambda v: v.update(foregroundNotificationAfterCleanup=True),
                lambda v: v['serviceBeforeActivityClose'].update(running=False),
                lambda v: v['serviceBeforeActivityClose'].update(foreground=False),
                lambda v: v['serviceBeforeActivityClose'].update(processIds=[]),
                lambda v: v['serviceBeforeActivityClose'].update(processIds=[True]),
                lambda v: v['serviceAfterCleanup'].update(running=True),
                lambda v: v['serviceAfterCleanup'].update(foreground=True),
                lambda v: v['serviceAfterCleanup'].update(processIds=[1234]),
                lambda v: v.update(cleanupWaitMs=True), lambda v: v.update(cleanupWaitMs=-1),
                lambda v: v['beforeActivityClose'].update(complete=True),
                lambda v: v['beforeActivityClose'].update(received=0),
                lambda v: v['beforeActivityClose'].update(received=33554432),
                lambda v: v['beforeActivityClose'].update(openChannels=0),
                lambda v: v['desktop'].update(complete=False), lambda v: v['desktop'].update(sent=33587711),
                lambda v: v['desktop'].update(error='closed before ACK'),
                lambda v: v['desktop']['native'].update(readBytes=33554431),
                lambda v: v['desktop']['direct'][0].update(remote='relay')],
            'flash-background-observation.json': [
                lambda v: v.update(activityClosed=False), lambda v: v.update(screenOff=False),
                lambda v: v.update(desktopComplete=False), lambda v: v['desktop'].update(complete=False),
                lambda v: v.update(publishedFile=False), lambda v: v.update(publishedBytes=1048576),
                lambda v: v.update(expectedBytes=1048576), lambda v: v.update(publishedSha256='0' * 64),
                lambda v: v['beforeActivityClose'].update(received=2097152),
                lambda v: v.update(foregroundNotification=None)]}
        for filename, mutations in changes.items():
            path = folder / 'screens/home54-evidence' / filename; original = json.loads(path.read_text())
            for mutate in mutations:
                value = copy.deepcopy(original); mutate(value); M.write_json(path, value)
                with self.subTest(file=filename, change=mutate), self.assertRaises(ValueError): M.validate_native(pin, folder)
            M.write_json(path, original)
        # The first observation may precede removal; it must not be mistaken
        # for the final post-cleanup state (which must remain false).
        path = folder / 'screens/home54-evidence/flash-background-observation.json'
        value = json.loads(path.read_text())
        for notification in (True, False):
            value['foregroundNotification'] = notification; M.write_json(path, value)
            M.validate_native(pin, folder)

    def test_flash_timing_requires_17_actual_hashes_correct_interval_math_and_direct_protocol_completion(self):
        pin, folder, _ = self.native()
        path = folder / 'screens/home54-evidence/flash-seventeen-file-timing.json'; original = json.loads(path.read_text())
        mutations = [lambda v: v.update(nativeAndroidWebView=False), lambda v: v.update(physicalPhone=True),
                     lambda v: v.update(fileCount=16), lambda v: v.update(verifiedBytes=3339999),
                     lambda v: v['verifiedFiles'].pop(), lambda v: v['verifiedFiles'].reverse(),
                     lambda v: v['verifiedFiles'][0].update(sha256='0' * 64),
                     lambda v: v['verifiedFiles'][0].update(size=196471),
                     lambda v: v['verifiedFiles'][0].update(path='Photos/another.webp'),
                     lambda v: v.update(connectionSetupMs=2001), lambda v: v.update(acceptToProtocolCompleteMs=3001),
                     lambda v: v.update(acceptToVerifiedMs=3030), lambda v: v.update(verifiedBytesPerSecond=1113334),
                     lambda v: v['timing'].update(clock='wall-clock'),
                     lambda v: v['timing'].update(connectionStartedMs=True),
                     lambda v: v['timing'].update(authenticatedObservedMs=4001),
                     lambda v: v['timing'].update(protocolCompleteObservedMs=4000),
                     lambda v: v['timing'].update(independentAuditStartedMs=6999),
                     lambda v: v['timing'].update(independentAuditFinishedMs=7000),
                     lambda v: v['android'].update(complete=False), lambda v: v['desktop'].update(complete=False),
                     lambda v: v['android'].update(received=3340000), lambda v: v['desktop'].update(sent=3340000),
                     lambda v: v['desktop']['native'].update(readBytes=3339999),
                     lambda v: v['desktop'].update(maxFrame=16385), lambda v: v['android'].update(stunOnly=False),
                     lambda v: v['android']['direct'][0].update(local='relay')]
        for mutate in mutations:
            value = copy.deepcopy(original); mutate(value); M.write_json(path, value)
            with self.subTest(change=mutate), self.assertRaises(ValueError): M.validate_native(pin, folder)
        # There is deliberately no benchmark speed threshold. Only measured
        # timestamps, real bytes/hashes and rate arithmetic gate publication.
        slower = copy.deepcopy(original)
        slower['timing'].update(protocolCompleteObservedMs=64000, independentAuditStartedMs=64001, independentAuditFinishedMs=64030)
        slower.update(acceptToProtocolCompleteMs=60000, acceptToVerifiedMs=60000, verifiedBytesPerSecond=55666)
        M.write_json(path, slower); M.validate_native(pin, folder)

    def test_glass_cannot_use_a_pass_flag_instead_of_real_pixels(self):
        pin, folder, _ = self.native()
        path = folder / 'home60-glass.json'
        value = M.read_json(path);value['themes'][0]['sourceRoughness'] = 0
        M.write_json(path, value)
        with self.assertRaises(ValueError):M.validate_native(pin, folder)


    def test_removed_screen_actions_and_native_facade_are_refused(self):
        pin, folder, _ = self.native()
        path = folder / 'screens/home54-evidence/home60-surface-files.json';original=M.read_json(path)
        for change in ({'surface':'port'},{'screenCapabilityAbsent':False},{'retiredActionsRejected':False},{'oneFacade':False}):
            M.write_json(path,{**original,**change})
            with self.subTest(change=change),self.assertRaises(ValueError):M.validate_native(pin,folder)
        M.write_json(path,original)


    def test_downloads_need_real_completed_hashes_bound_saf_uris_and_native_actions(self):
        pin, folder, _ = self.native()
        path = folder / 'screens/home54-evidence/flash-unified-downloads.json'; original = json.loads(path.read_text())
        changes = [lambda value: value.update(source='browser'), lambda value: value.update(nativeFileActionVerified=False),
                   lambda value: value.update(nativeFolderActionVerified=False), lambda value: value.update(receivedDownloadCount=True),
                   lambda value: value['verifiedFiles'].pop(), lambda value: value['verifiedFiles'][0].update(size=1),
                   lambda value: value['verifiedFiles'][0].update(sha256='0' * 64),
                   lambda value: value['verifiedFiles'][0].update(uri='file:///untrusted/path'),
                   lambda value: value['verifiedFiles'][0].update(uri=value['verifiedFiles'][1]['uri']),
                   lambda value: value['verifiedFiles'][0].update(uri=value['verifiedFiles'][0]['uri'] + '?path=other')]
        for change in changes:
            value = copy.deepcopy(original); change(value); M.write_json(path, value)
            with self.subTest(change=change), self.assertRaises(ValueError): M.validate_native(pin, folder)
        M.write_json(path, original)
        path = folder / 'screens/home54-evidence/flash-desktop-to-android.json'; original = json.loads(path.read_text())
        for change in ({'receivedFolderActionVerified': False}, {'receivedDownloadCount': 2}, {'verifiedFiles': []}):
            M.write_json(path, {**original, **change})
            with self.subTest(change=change), self.assertRaises(ValueError): M.validate_native(pin, folder)
        M.write_json(path, original)

    def test_glass_files_download_and_restart_gates_are_mandatory(self):
        members = ['screens/home54-evidence/home60-surface-files.json','home60-glass.json',
                   'screens/home54-evidence/flash-unified-downloads.json','home60-page-light.png']
        for name in members:
            pin=pin_value();pin['artifacts']['native']['files'].pop(name)
            with self.subTest(name=name),self.assertRaises(ValueError):self.configure(pin)
        pin,folder,original=self.native()
        for flag in ('retiredScreenBridgeRefused','receivedFlashDownloadsVerified','glassPageNativeVerified',
                     'screenSharingRemoved','searchAndPasswordEyeVerified','receivedFlashDownloadsSurviveProcessDeath'):
            M.write_json(folder/'receipt.json',{**original,flag:False})
            with self.subTest(flag=flag),self.assertRaises(ValueError):M.validate_native(pin,folder)


    def test_updater_requires_exact_baseline_higher_fixture_real_replacement_and_complete_download(self):
        pin, folder, original_receipt = self.native()
        for change in ({'actualSettingsUpdateVerified': False}, {'updatePreservesHome': False}, {'updateFixtureOnly': False},
                       {'glassPageNativeVerified': False}, {'updateButtonTests': 0}, {'updateButtonTests': 2}, {'updateButtonTests': True},
                       {'updateFromCode': 659}, {'updateToCode': 660}, {'updateCandidateSha256': '0' * 64}):
            M.write_json(folder / 'receipt.json', {**original_receipt, **change})
            with self.subTest(change=change), self.assertRaises(ValueError): M.validate_native(pin, folder)
        M.write_json(folder / 'receipt.json', original_receipt)
        cases = {
            'update-native-install.json': [{key: False} for key in E.UPDATE_FLAGS] + [
                {'publicRelease': True}, {'physicalPhoneVerified': True}, {'applicationId': M.PACKAGE},
                {'fromCode': 659}, {'toCode': 660}, {'toVersion': '6.0.60'}, {'processAfter': 1234}, {'processAfter': True},
                {'installedApkSHA256': '0' * 64}, {'installedApkSize': 269000000}, {'installPermissionInitiallyGranted': True},
                {'unknownSourcesSettingsPackage': E.DEBUG_PACKAGE}, {'installerPackage': E.DEBUG_PACKAGE}],
            'update-replaced-process.json': [{'processBefore': 9999}, {'pidofOutput': '1234'}, {'oldProcessGone': False}, {'pidofExitCode': True}],
            'update-fixture.json': [{'source': '0' * 40}, {'fixture': False}, {'publicRelease': True}],
            'update-feed.json': [{'versionCode': 660}, {'digest': 'sha256:' + '0' * 64}, {'size': 269000000},
                {'signerSha256': '0' * 64}, {'url': 'https://example.com/app.apk'}, {'url': 'http://127.0.0.1:18281/app-update-fixture.apk?redirect=bad'}],
            'update-http.json': [{'loopbackOnly': False}, {'requests': []}],
        }
        for filename, changes in cases.items():
            path = folder / filename; original = json.loads(path.read_text())
            for change in changes:
                M.write_json(path, {**original, **change})
                with self.subTest(file=filename, change=change), self.assertRaises(ValueError): M.validate_native(pin, folder)
            M.write_json(path, original)
        path = folder / 'screens/home54-evidence/update-expectation.json'; original = json.loads(path.read_text())
        for change in ({'processBefore': 9999}, {'actualSettingsCheck': False}, {'actualSettingsDownload': False},
                       {'verifiedReady': False}, {'installPermissionInitiallyGranted': True}):
            M.write_json(path, {**original, **change})
            with self.assertRaises(ValueError): M.validate_native(pin, folder)
        M.write_json(path, original)

    def test_updater_booleans_cannot_replace_raw_system_settings_confirmation_or_package_identity(self):
        pin, folder, _ = self.native()
        package_path = folder / 'update-after-package.txt'
        package_raw = package_path.read_text()
        package_path.write_text(package_raw.replace('userId=', 'appId='))
        M.validate_native(pin, folder)
        for addition in ('  userId=10251\n', '  appId=10251\n'):
            package_path.write_text(package_raw + addition)
            with self.assertRaises(ValueError): M.validate_native(pin, folder)
        package_path.write_text(package_raw)
        changes = {
            'update-unknown-sources-before.xml': lambda text: text.replace('checked="false"', 'checked="true"'),
            'update-unknown-sources-after.xml': lambda text: text.replace('checked="true"', 'checked="false"'),
            'update-system-confirmation.xml': lambda text: text.replace('com.android.packageinstaller', E.DEBUG_PACKAGE),
            'update-install-ready.xml': lambda text: text.replace('update_install', 'update_check'),
            'update-after-package.txt': lambda text: text.replace('versionCode=661', 'versionCode=660'),
            'update-before-package.txt': lambda text: text.replace('userId=10251', 'userId=9999'),
            'update-restored-settings.xml': lambda text: text.replace('6.0.61', '6.0.60'),
        }
        for name, change in changes.items():
            path = folder / name; original = path.read_text(); path.write_text(change(original))
            with self.subTest(name=name), self.assertRaises(ValueError): M.validate_native(pin, folder)
            path.write_text(original)

    def test_updater_permission_reader_binds_real_api35_compose_row_to_owned_app_and_disclosure(self):
        # Independent raw snapshot: source5 run46703805385, job142849136094.
        raw = Path(__file__).with_name('mouse660-android-unknown-sources-api35.xml').read_text().replace('Mouse Home', 'Mouse').replace('6.0.59', '6.0.60')
        E.installation_source_control(ET.fromstring(raw), 'Mouse', 'false')
        for old, new in (('Mouse', 'Another app'), ('Install unknown apps', 'App permissions'),
                         ('Allow from this source', 'Allow unrelated action'), ('com.android.settings', E.DEBUG_PACKAGE),
                         ('checkable="true"', 'checkable="false"'),
                         ('checked="false" clickable="true"', 'checked="false" clickable="false"'),
                         ('checked="false" clickable="true"', 'checked="true" clickable="true"'),
                         ('bounds="[0,968][1080,1124]"', 'bounds="[0,0][0,0]"'),
                         ('bounds="[63,1015][610,1077]"', 'bounds="[63,1200][610,1250]"')):
            with self.subTest(old=old), self.assertRaises(ValueError):
                E.installation_source_control(ET.fromstring(raw.replace(old, new)), 'Mouse', 'false')
        for mutation in ('duplicate-row', 'outside-row-label', 'duplicate-app-label'):
            root = ET.fromstring(raw)
            row = next(node for node in root.iter('node') if node.get('checkable') == 'true')
            if mutation == 'duplicate-row':
                root.append(copy.deepcopy(row))
            elif mutation == 'outside-row-label':
                label = next(node for node in row if node.get('text') == 'Allow from this source')
                row.remove(label)
                root.append(label)
            else:
                root.append(copy.deepcopy(next(node for node in root.iter('node') if node.get('text') == 'Mouse')))
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                E.installation_source_control(root, 'Mouse', 'false')

    def test_updater_compares_raw_profile_windows_bookmarks_preferences_and_sentinel_after_install(self):
        pin, folder, _ = self.native()
        path = folder / 'update-restored-workspace.json'; original = json.loads(path.read_text())
        for change in (lambda r: r.update(theme='light'), lambda r: r.update(language='ru'),
                       lambda r: r.update(activeWindow='two'), lambda r: r['windows'].pop(),
                       lambda r: r['windows'][0].update(url='https://changed.invalid/'),
                       lambda r: r['bookmarks'][0].update(title='Lost bookmark title'), lambda r: r['rooms'].clear()):
            value = copy.deepcopy(original); change(value); M.write_json(path, value)
            with self.assertRaises(ValueError): M.validate_native(pin, folder)
        M.write_json(path, original)
        path = folder / 'update-restored-preferences.xml'; original = path.read_text()
        for changed in (original.replace('guest-', 'other-'), original.replace('value="true"', 'value="false"'),
                        original.replace('>fixture<', '>changed<'), original.replace('>dark<', '>light<')):
            path.write_text(changed)
            with self.assertRaises(ValueError): M.validate_native(pin, folder)
        path.write_text(original)
        path = folder / 'update-preserved-home.json'; original = json.loads(path.read_text())
        changed = copy.deepcopy(original); changed['sentinel']['sha256'] = '0' * 64; M.write_json(path, changed)
        with self.assertRaises(ValueError): M.validate_native(pin, folder)
        M.write_json(path, original)

    def test_updater_policy_requires_actual_archive_stream_refusals_and_honest_scope(self):
        pin, folder, _ = self.native()
        cases = {
            'feed': [{'refusedInputs': 23}, {'wrongSignerRefused': False}, {'downgradeRefused': False}, {'repositoryAndRedirectHostsBound': False}],
            'archive': [{'actualInstalledCode': 661}, {'actualSystemUpdate': True}, {'hypotheticalPreviousIdentity': False},
                        {'sha256': '0' * 64}, {'actualSignerSha256': '0' * 64}, {'archiveSignerMismatchRefused': False}],
            'stream': [{'realHttpRequests': 1}, {'verifiedBytes': 262156}, {'sha256': '0' * 64}, {'realSocketCancellation': False},
                       {'cookiesAndAuthorizationAbsent': False}, {'fileProviderConfined': False}],
        }
        for name, changes in cases.items():
            path = folder / f'screens/home54-evidence/home-update-policy-{name}.json'; original = json.loads(path.read_text())
            for change in changes:
                M.write_json(path, {**original, **change})
                with self.subTest(name=name, change=change), self.assertRaises(ValueError): M.validate_native(pin, folder)
            M.write_json(path, original)

    def test_welcome_and_geometry_require_real_locale_preservation_and_compact_edge_to_edge_measurements(self):
        pin, folder, _ = self.native()
        cases = {
            'welcome-preservation.json': [{'languageCatalogCount': 71}, {'normalWindowsPreserved': 0},
                                          {'explicitNativeChoice': False}, {'welcomePersisted': False}, {'activityRestartVerified': False}],
            'compact-geometry.json': [{'toolbarPx': 200, 'toolbarDp': 100.0}, {'toolbarPx': 120}, {'density': 0}, {'density': float('nan')},
                                      {'sheetLeft': 24}, {'sheetRight': 776}, {'sheetBottom': 1500}, {'burrowInsideHeader': False}, {'schema': 'mouse-home57-geometry/v1'}, {'addressTop': 1400}, {'safeInsets': {'top': 0, 'bottom': 46, 'left': 0, 'right': 0}}],
        }
        for filename, mutations in cases.items():
            path = folder / 'screens/home54-evidence' / filename; original = json.loads(path.read_text())
            for update in mutations:
                M.write_json(path, {**original, **update})
                with self.subTest(file=filename, mutation=update), self.assertRaises(ValueError): M.validate_native(pin, folder)
            M.write_json(path, original)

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

    def test_missing_replaced_newer_or_different_signer_feed_refuses_all_mutations(self):
        pin = pin_value()
        for entries in ({}, {M.FEED: ('100644', 'blob', '0' * 40)}, {M.FEED: ('120000', 'blob', pin['existingFeed']['gitBlobSha'])}):
            with patch.object(M, 'api') as network, self.assertRaises(ValueError):
                M.require_existing_feed(pin, 'parent', entries)
            network.assert_not_called()
        original = json.loads(previous_feed_bytes())
        for changed in ({**original, 'version': '6.0.60', 'versionCode': 660}, {**original, 'signerSha256': '0' * 64},
                        {**original, 'applicationId': 'black.mouse.port'}, {**original, 'versionCode': True}):
            raw = json.dumps(changed).encode()
            value = pin_value(); value['existingFeed'] = previous_feed_pin(raw)
            blob = value['existingFeed']['gitBlobSha']
            response = {'type': 'file', 'path': M.FEED, 'sha': blob, 'size': len(raw), 'encoding': 'base64', 'content': base64.b64encode(raw).decode()}
            with patch.object(M, 'api', return_value=response), self.assertRaises(ValueError):
                M.require_existing_feed(value, 'parent', {M.FEED: ('100644', 'blob', blob)})

    def feed_api(self, changed_other=False, concurrent=False, changed_previous=False):
        previous = previous_feed_pin()
        old = [{'path': 'channels/mouse/macos-arm64.json', 'type': 'blob', 'mode': '100644', 'sha': 'old-mac'},
               {'path': 'registry.json', 'type': 'blob', 'mode': '100644', 'sha': 'old-registry'},
               {'path': M.FEED, 'type': 'blob', 'mode': '100644', 'sha': previous['gitBlobSha']}]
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
                rows = [copy.deepcopy(row) for row in old if row['path'] != M.FEED]
                if changed_other: rows[0]['sha'] = 'changed-mac'
                return {'truncated': False, 'tree': rows + [{'path': M.FEED, 'type': 'blob', 'mode': '100644', 'sha': 'new-feed-blob'}]}
            if endpoint.endswith('/git/commits'):
                self.assertEqual(payload['parents'], ['fresh-main']); return {'sha': 'new-commit', 'parents': [{'sha': 'fresh-main'}]}
            if endpoint.endswith('/git/refs/heads/main'):
                self.assertEqual(payload, {'sha': 'new-commit', 'force': False}); captured['patches'].append(payload); return {}
            if '/contents/' + M.FEED + '?ref=fresh-main' in endpoint:
                raw = previous_feed_bytes() + (b' ' if changed_previous else b'')
                return {'type': 'file', 'path': M.FEED, 'sha': previous['gitBlobSha'], 'size': previous['size'],
                        'encoding': 'base64', 'content': base64.b64encode(raw).decode()}
            if '/contents/' + M.FEED + '?ref=new-commit' in endpoint: return {'sha': 'new-feed-blob', 'content': base64.b64encode(captured['raw']).decode()}
            raise AssertionError('Unexpected network operation: ' + endpoint)
        return fake, captured

    def activate(self, fake, captured):
        release = {'published_at': '2026-12-01T12:00:00Z', 'assets': [{'name': M.APK, 'browser_download_url': 'https://github.com/' + M.RELEASE_REPO + '/releases/download/' + M.TAG + '/' + M.APK}]}
        with patch.object(M, 'api', side_effect=fake), patch.object(M, 'public_get', side_effect=lambda *_: ({**record(captured['raw']), 'anonymousFullGet': True}, captured['raw'])):
            return M.activate_feed(pin_value(), release, {M.APK: record(b'signed APK')}, self.root)

    def test_feed_advance_preserves_other_feeds_and_uses_exact_previous_bytes_and_fresh_parent_without_force(self):
        fake, captured = self.feed_api(); result = self.activate(fake, captured)
        self.assertTrue(result['allOtherLeavesPreserved']); self.assertEqual(len(captured['patches']), 1)
        feed = json.loads(captured['raw']); self.assertEqual(feed['schema'], 1); self.assertEqual(feed['versionCode'], 660)
        self.assertEqual(feed['platform'], 'android'); self.assertEqual(feed['arch'], 'universal'); self.assertIn('digest', feed); self.assertNotIn('apkUrl', feed)
        self.assertEqual(result['previousFeed'], pin_value()['existingFeed']); self.assertTrue(result['previousFeedVerified'])
        self.assertEqual(json.loads((self.root / 'feed-intent.json').read_text())['previousFeed'], pin_value()['existingFeed'])

    def test_concurrent_main_and_unrelated_mutation_refuse_ref_update(self):
        for kwargs in ({'concurrent': True}, {'changed_other': True}, {'changed_previous': True}):
            fake, captured = self.feed_api(**kwargs)
            with self.assertRaises(ValueError): self.activate(fake, captured)
            self.assertEqual(captured['patches'], [])


class SignedEmulatorReadiness(unittest.TestCase):
    SETUP = 'priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true\ncom.android.sdksetup/.DefaultActivity\n'
    LAUNCHER = 'priority=0 preferredOrder=0 match=0x108000 specificIndex=-1 isDefault=true\ncom.android.launcher3/com.android.launcher3.uioverrides.QuickstepLauncher\n'
    RESOLVE = ('shell', 'cmd', 'package', 'resolve-activity', '--brief',
               '-a', 'android.intent.action.MAIN', '-c', 'android.intent.category.HOME')
    PROPERTIES = {
        ('shell', 'getprop', 'sys.boot_completed'),
        ('shell', 'settings', 'get', 'global', 'device_provisioned'),
        ('shell', 'settings', 'get', 'secure', 'user_setup_complete'),
    }

    def observe(self, folder, homes, deadline=120, read_delay=0):
        now = [0.0]
        calls = []
        responses = iter(homes)
        last = ['']
        sleeps = []

        def read(*arguments, timeout):
            self.assertGreater(timeout, 0)
            self.assertLessEqual(timeout, deadline - now[0])
            calls.append(arguments)
            now[0] += min(read_delay, timeout)
            if arguments == self.RESOLVE:
                last[0] = next(responses, last[0])
                return last[0]
            self.assertIn(arguments, self.PROPERTIES, 'Readiness waiting must not change provisioning or operate UI')
            return '1\n' if last[0] == self.LAUNCHER or arguments[-1] == 'sys.boot_completed' else '0\n'

        def sleep(seconds):
            self.assertGreater(seconds, 0)
            self.assertLessEqual(seconds, deadline - now[0])
            sleeps.append(seconds)
            now[0] += seconds

        with patch.object(M.time, 'monotonic', side_effect=lambda: now[0]), \
                patch.object(M.time, 'sleep', side_effect=sleep):
            try:
                result = M.wait_for_launcher_home(Path(folder), deadline, read)
            finally:
                self.calls = calls
                self.elapsed = now[0]
                self.sleeps = sleeps
        return result

    def test_automatic_setup_handoff_preserves_raw_outputs_without_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(self.observe(folder, [self.SETUP, self.SETUP, self.LAUNCHER]), self.LAUNCHER.splitlines()[-1])
            attempts = json.loads((Path(folder) / 'boot-home-readiness.json').read_text())
            self.assertEqual([item['resolveHome'] for item in attempts], [self.SETUP, self.SETUP, self.LAUNCHER])
            self.assertEqual([item['state'] for item in attempts], ['sdk_setup', 'sdk_setup', 'launcher'])
            self.assertEqual(attempts[0]['provisioning']['device_provisioned'], '0\n')
            self.assertEqual(attempts[-1]['provisioning']['user_setup_complete'], '1\n')
            self.assertEqual(self.calls.count(self.RESOLVE), 3)
            self.assertEqual(self.sleeps, [1, 1])

    def test_already_ready_launcher_does_not_wait(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(self.observe(folder, [self.LAUNCHER]), self.LAUNCHER.splitlines()[-1])
            self.assertEqual(self.sleeps, [])

    def test_unexpected_or_ambiguous_home_fails_before_retry(self):
        for home in ('No activity found\n', 'other.launcher/.Main\n',
                     'com.android.sdksetup/.DifferentActivity\n',
                     'com.android.sdksetup/com.android.sdksetup.DefaultActivity\n',
                     self.LAUNCHER + 'other.launcher/.Main\n', self.SETUP + self.LAUNCHER):
            with self.subTest(home=home), tempfile.TemporaryDirectory() as folder:
                with self.assertRaisesRegex(ValueError, 'Unexpected resolved HOME'):
                    self.observe(folder, [home, self.LAUNCHER])
                attempts = json.loads((Path(folder) / 'boot-home-readiness.json').read_text())
                self.assertEqual(len(attempts), 1)
                self.assertEqual(attempts[0]['state'], 'unexpected')
                self.assertEqual(attempts[0]['resolveHome'], home)
                self.assertEqual(self.calls.count(self.RESOLVE), 1)
                self.assertEqual(self.sleeps, [])

    def test_stuck_setup_cannot_extend_existing_deadline(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, 'readiness deadline exceeded'):
                self.observe(folder, [self.SETUP], deadline=2.5, read_delay=.1)
            attempts = json.loads((Path(folder) / 'boot-home-readiness.json').read_text())
            self.assertTrue(attempts)
            self.assertTrue(all(item['state'] == 'sdk_setup' for item in attempts))
            self.assertLessEqual(self.elapsed, 2.5)

    def test_launcher_at_deadline_is_not_accepted_without_readiness_properties(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, 'readiness deadline exceeded'):
                self.observe(folder, [self.LAUNCHER], deadline=.2, read_delay=.2)
            attempts = json.loads((Path(folder) / 'boot-home-readiness.json').read_text())
            self.assertEqual(attempts[0]['resolveHome'], self.LAUNCHER)
            self.assertEqual(attempts[0]['provisioning'], {})
            self.assertEqual(self.elapsed, .2)


if __name__ == '__main__':
    unittest.main()
