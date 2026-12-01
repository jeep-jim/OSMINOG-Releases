#!/usr/bin/env python3
"""Independent readers for the Mac53 Home source CI evidence; never run product code."""
import base64
import datetime
import hashlib
import json
from pathlib import PurePosixPath
import re
import stat
import xml.etree.ElementTree as ET
import zipfile

SCRCPY_PIN = {'sha256': '764eb6f79811d5211fe9df341120882ba9994c7a61b897d7bf3fb662e53bc536', 'bytes': 733930}
SCRCPY_CHECKS = {
    'pinnedServerVerified', 'actualApi35Emulator', 'exactNativeFixtureInstalled',
    'realH264SessionConfigAndKeyframe', 'defaultConnectionTurnsPhysicalDisplayOff',
    'nativeTapWhilePhysicalDisplayOff', 'nativeLiveDragBeforeUpWhileDisplayOff',
    'nativeCyrillicAndEmojiWhileDisplayOff', 'nativeBackspaceWhileDisplayOff',
    'videoContinuesDuringDisplayOffInput', 'staleCaptureAndSequenceRejectedWithoutEffect',
    'productionDisplayToggleVerified', 'physicalDisplayRestoredAfterProductionStop',
    'stoppedCaptureRejectsInput', 'productCleanupPreservedOtherForwards',
    'harnessCleanupPreservedOriginalForwards',
}
SCRCPY_SOURCES = {
    'desktop/mouse-port-android.cjs', 'desktop/mouse-port-scrcpy.cjs',
    'desktop/mouse-port-wireless.cjs', 'desktop/port-vendor/toolchain.json',
    'tools/mouse649-scrcpy-native.cjs', 'tools/mouse649-scrcpy-native.test.cjs',
    'tools/mouse649-android-fixture/app/src/main/java/black/mouse/port/testfixture/MainActivity.java',
    'tools/mouse649-android-fixture/app/src/main/AndroidManifest.xml',
    'tools/mouse649-android-fixture/app/build.gradle',
}
RTC_SOURCES = {
    'desktop/mouse-main.cjs', 'desktop/mouse-port.cjs', 'desktop/mouse-port-webrtc.cjs',
    'desktop/mouse/port-webrtc.js', 'desktop/mouse/port-rtc-wire.js',
    'desktop/mouse/port-android.js', 'desktop/package-lock.json',
    'tools/mouse-port-ui-check.cjs', 'tools/mouse649-scrcpy-rtc-check.cjs',
}
RTC_CHECKS = {
    'actual-main-to-Chromium-WebRTC-H264-decoded',
    'real-RTC-reverse-control-dispatch-and-display-request',
    'RTC-input-revocation-preserves-controller-consent',
    'private-boundary-closes-peer-clears-pixels-and-rejects-input',
}
COMPANION_RTC_SOURCES = {
    'desktop/port-companion/android/app/src/main/assets/peer.js',
    'desktop/mouse/flash/transfer.js',
    'desktop/mouse/port-data.js',
}
COMPANION_RTC_CHECKS = {
    'real-direct-RTC-control-and-matched-transport-RTT',
    'clipboard-consent-fence-through-actual-DataChannel',
    'Mac-to-phone-reviewed-Flash-wire-multiple-blocks-SHA-and-receipt',
    'phone-to-Mac-reviewed-Flash-wire-SHA-and-receipt',
    'native-disconnect-closes-real-RTC-and-file-capabilities',
}
HOME_CHECKS = {
    'home-one-app-one-action-no-developer-or-window-chooser',
    'home-layout-both-themes-RU-EN-and-narrow-viewport',
    'home-idle-ticks-preserve-position-height-and-focus',
    'home-camera-QR-and-two-device-code-require-explicit-approval',
    'home-live-video-is-not-misreported-as-working-control',
    'home-permission-steps-and-explicit-local-control-consent',
    'home-lock-clears-frames-and-resume-asks-phone-without-new-QR',
    'home-private-boundary-closes-dialog-and-retains-no-live-decoder',
    'home-expired-and-cancelled-invites-clear-QR-and-retry',
}
CONTROL_CHECKS = {
    'ordinary-QR-image-and-real-progress-both-themes',
    'trusted-live-DOWN-MOVE-before-UP-coalesced-move-cancel-wheel-letterbox',
    'trusted-Unicode-typing-special-keys-and-phone-navigation',
    'consent-and-capability-revocation-lock-blanking-and-resume-without-QR',
    'bounded-ack-queue-revocation-actual-result-and-UTF8-size',
    'legacy-direct-ADB-input-keeps-separate-adapter',
    'ended-paused-transport-reconnect-and-obsolete-start-cannot-stop-new-capture',
}
ORACLE_SOURCES = {
    'tools/mouse649-android-fixture/settings.gradle',
    'tools/mouse649-android-fixture/build.gradle',
    'tools/mouse649-android-fixture/readback/build.gradle',
    'tools/mouse649-android-fixture/readback/src/main/AndroidManifest.xml',
    'tools/mouse649-android-fixture/readback/src/main/java/black/mouse/port/readback/Readback.java',
}
COMPANION_CHECKS = {
    'apk52To53SameSignerAndPackageIdentity', 'controlInitiallyOff',
    'actualDispatchGestureChangedNativeView', 'actualHeldDownAndDragBeforeUp',
    'actualNativeUnicodeAndBackspace', 'secureFieldRefused',
    'revokedNativeGrantRejectsWithoutEffect', 'lockedNativeDeviceRejectsInput',
    'unlockResumeThenNativeTap', 'independentReadbackOracleInstalled',
    'homeFirstLaunchAndCameraDenialRecovery', 'homePrimaryOpensActualAccessibilityGrant',
    'homeExplicitConsentThenSystemProjection', 'homePrimaryAndEncryptedHomeOpenLauncher',
}
COMPANION_SOURCES = {
    'tools/mouse653-android-native.py', 'tools/mouse649-android-peer.cjs',
    'desktop/mouse-port-companion.cjs', 'desktop/mouse-port-input.cjs',
    'desktop/mouse-port-lan.cjs',
    'desktop/port-companion/android/app/src/main/res/values/strings.xml',
    'desktop/port-companion/android/app/src/main/res/values-ru/strings.xml',
} | ORACLE_SOURCES
BASELINE_APK_SHA256 = '93d7d2a82e2e21d2617bcb2b4de0fbb2cbc23e431c62a3aeffed06c506ae0013'
PACKAGE = 'black.mouse.port'
PROTECTED_INPUT_CASES = (
    ('native-protected-gesture-denial', 'protected-gesture', 'gesture',
     'native-before-protected-input', 'native-after-protected-gesture-denial', None),
    ('native-password-transition-text-denial', 'immediate-password-focus-transition', 'text',
     'native-after-protected-gesture-denial', 'native-after-password-transition-denial', 'owned-secret-must-not-enter'),
    ('native-password-settled-text-denial', 'settled-password-focus', 'text',
     'native-password-focus-before-denial', 'native-after-password-settled-denial', 'owned-settled-secret-must-not-enter'),
)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe_name(name):
    need(isinstance(name, str) and name and '\\' not in name
         and not any(ord(char) < 32 for char in name), 'Unsafe evidence path')
    parts = PurePosixPath(name)
    need(not parts.is_absolute() and '..' not in parts.parts
         and str(parts) == name and name != '.', 'Noncanonical evidence path')
    return name


def public_evidence(archive):
    """Refuse known private peer/key artifacts before publishing an intact ZIP."""
    identities = {}
    forbidden_parts = {'private-peer', 'private-signing-identity', 'rendezvous', '.ssh', '.aws', '.env'}
    forbidden_suffixes = {'.key', '.pem', '.p12', '.pfx', '.jks', '.keystore'}
    for name in sorted(archive.files()):
        path = PurePosixPath(safe_name(name))
        need(not forbidden_parts.intersection(part.lower() for part in path.parts)
             and path.suffix.lower() not in forbidden_suffixes,
             'Private signing or pairing artifact cannot be public: ' + name)
        # Read all members, including screenshots, to check their CRCs. Source
        # paths mentioned in harmless diagnostics are not filesystem entries.
        data = archive.read(name, 128 * 1024**2)
        need(not re.search(br'-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----', data),
             'Private key material cannot be public: ' + name)
        identities[name] = identity(data)
    return {'knownPrivatePeerAndKeyArtifactsAbsent': True, 'allMembersCRCAndSHA256Verified': True,
            'files': identities}


def identity(data):
    return {'bytes': len(data), 'sha256': sha(data)}


def exact_identity(actual, expected, message):
    need(isinstance(expected, dict) and type(expected.get('bytes')) is int
         and expected['bytes'] >= 0 and re.fullmatch(r'[a-f0-9]{64}', expected.get('sha256', ''))
         and actual == {'bytes': expected['bytes'], 'sha256': expected['sha256']}, message)


class EvidenceArchive:
    """Read immutable reviewed ZIPs without extracting executable/path content."""
    def __init__(self, path, pin):
        need(path.is_file() and not path.is_symlink() and path.stat().st_size == pin['archiveSize'], 'Evidence archive size mismatch')
        with path.open('rb') as stream:
            need(hashlib.file_digest(stream, 'sha256').hexdigest() == pin['archiveSHA256'], 'Evidence archive SHA mismatch')
        self.bundle = zipfile.ZipFile(path)
        self.members = {}
        total = 0
        entries = self.bundle.infolist()
        need(0 < len(entries) <= 4096, 'Unbounded evidence archive member count')
        for entry in entries:
            name = entry.filename.rstrip('/') if entry.is_dir() else entry.filename
            safe_name(name)
            mode = entry.external_attr >> 16
            need(not entry.flag_bits & 1 and not stat.S_ISLNK(mode)
                 and stat.S_IFMT(mode) in (0, stat.S_IFREG, stat.S_IFDIR), 'Unsafe evidence ZIP member')
            need(name not in self.members, 'Duplicate evidence ZIP member')
            if entry.is_dir():
                need(entry.file_size == 0, 'Directory ZIP member contains data')
            else:
                need(entry.file_size <= 128 * 1024**2, 'Individual evidence file exceeds bound')
                total += entry.file_size
            self.members[name] = entry
        need(total <= 1024**3, 'Evidence archive uncompressed bound exceeded')

    def files(self, prefix=''):
        return {name for name, entry in self.members.items() if not entry.is_dir() and name.startswith(prefix)}

    def read(self, name, maximum=16 * 1024**2):
        safe_name(name)
        entry = self.members.get(name)
        need(entry is not None and not entry.is_dir() and entry.file_size <= maximum, 'Missing/oversized evidence member: ' + name)
        data = self.bundle.read(entry)
        need(len(data) == entry.file_size, 'Evidence member length differs')
        return data

    def json(self, name):
        return json.loads(self.read(name))

    def fingerprint(self, name):
        return identity(self.read(name, 128 * 1024**2))

    def close(self):
        self.bundle.close()


def report_names(proof, required, message):
    rows = proof.get('reports', [])
    need(isinstance(rows, list) and len(rows) == len(required)
         and {row.get('name') for row in rows} == required
         and all(row.get('pass') is True for row in rows), message)


def source_binding(proof, source, run, attempt):
    need(proof.get('source') == source and proof.get('runId') == str(run)
         and proof.get('runAttempt') == str(attempt), 'Evidence source/run/attempt differs')


def source_fingerprints(fingerprints, expected, read_source):
    need(isinstance(fingerprints, dict) and set(fingerprints) == expected, 'Exact evidence source set differs')
    for name, claimed in fingerprints.items():
        safe_name(name)
        data = read_source(name)
        if isinstance(claimed, dict):
            exact_identity(identity(data), claimed, 'Source identity differs: ' + name)
        else:
            need(isinstance(claimed, str) and sha(data) == claimed, 'Source hash differs: ' + name)


def physical_display(data):
    """Re-read compositor state, excluding virtual displays and wakefulness."""
    lines = data.decode('utf-8').splitlines()
    headers = [index for index, line in enumerate(lines) if re.fullmatch(r'Display [0-9]+\s*', line)]
    need(len(headers) == 1, 'Exactly one physical SurfaceFlinger display required')
    index = headers[0]
    display_id = lines[index].split()[1]
    properties = []
    for line in lines[index + 1:]:
        if line and not line[0].isspace():
            break
        properties.append(line)
    values = [match[1] for line in properties if (match := re.fullmatch(r'\s+powerMode=(Off|On|Doze|DozeSuspend|OnSuspend)\s*', line))]
    need(len(values) == 1 and sum('powerMode=' in line for line in properties) == 1, 'Explicit single compositor powerMode required')
    return {'id': display_id, 'token': values[0], 'mode': {'Off': 0, 'On': 2, 'Doze': 1, 'DozeSuspend': 3, 'OnSuspend': 4}[values[0]]}


def native_text(data, description):
    need(len(data) <= 4 * 1024**2 and not re.search(br'<!DOCTYPE|<!ENTITY', data, re.I), 'Unsafe native XML')
    root = ET.fromstring(data)
    need(root.tag == 'hierarchy' and root.get('rotation') == '0', 'Owned portrait native hierarchy required')
    matches = [node for node in root.iter('node') if node.get('package') == 'black.mouse.port.testfixture' and node.get('content-desc') == description]
    need(len(matches) == 1, 'Independent native target missing or ambiguous: ' + description)
    return matches[0].get('text')


def touch_state(data):
    value = native_text(data, 'native-touch-state')
    match = re.fullmatch(r'PRESSED=([01]) MOVES=([0-9]+) X=(-?[0-9]+) Y=(-?[0-9]+)', value or '')
    need(match is not None, 'Native touch state is incomplete')
    return dict(zip(('pressed', 'moves', 'x', 'y'), map(int, match.groups())))


def installed_identity(data, version):
    """Read the actual package and User0 blocks, independent of native booleans."""
    lines = data.decode('utf-8').splitlines()
    def block(values, pattern):
        selected = [i for i, line in enumerate(values) if re.fullmatch(pattern, line.strip())]
        need(len(selected) == 1, 'Native package identity block missing or ambiguous')
        start = selected[0]
        level = len(values[start]) - len(values[start].lstrip())
        end = start + 1
        while end < len(values) and (not values[end].strip() or len(values[end]) - len(values[end].lstrip()) > level):
            end += 1
        return values[start], values[start + 1:end]
    _, packages = block(lines, r'Packages:')
    _, package = block(packages, r'Package \[' + re.escape(PACKAGE) + r'\] \([a-f0-9]+\):')
    uids = [match[1] for row in package if (match := re.fullmatch(r'\s+appId=([1-9][0-9]*)', row))]
    versions = [match[1] for row in package if (match := re.fullmatch(r'\s+versionCode=(\d+)(?:\s+.*)?', row))]
    need(len(uids) == len(versions) == 1 and int(versions[0]) == version,
         'Installed native APK version/appId differs')
    user, details = block(package, r'User 0:.*')
    need(re.findall(r'\binstalled=(\S+)', user) == ['true'], 'APK is not installed for owned User0')
    times = [match[1] for row in details if (match := re.fullmatch(r'\s+firstInstallTime=(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})', row))]
    need(len(times) == 1, 'Native first-install time absent or ambiguous')
    datetime.datetime.strptime(times[0], '%Y-%m-%d %H:%M:%S')
    return {'package': PACKAGE, 'user': 0, 'uid': uids[0], 'versionCode': version, 'firstInstallTime': times[0]}


def verify_protected_input(native, android, snapshot, after_real_input):
    """A rejected command must leave both real native fields unchanged."""
    labels = ('native-before-protected-input', 'native-after-protected-gesture-denial',
              'native-after-password-transition-denial', 'native-password-focus-before-denial',
              'native-after-password-settled-denial', 'native-ordinary-focus-after-password',
              'native-secure-denial-after-restored-focus', 'native-after-lock-resume')
    for label in labels:
        need(sum(re.fullmatch(r'\d{2,}-' + re.escape(label) + r'\.xml', name) is not None
                 for name in android.files()) == 1, 'Protected-input snapshot is missing or ambiguous: ' + label)
    points = {label: snapshot(label) for label in labels}
    order = [after_real_input[0], *[points[label][0] for label in labels]]
    need(order == sorted(set(order)), 'Protected-input raw observations are missing, repeated or out of order')
    expected = {'ordinary': 'Дом Мауса53 Привет ', 'password': ''}

    def fields(point):
        result = {}
        for kind, description, password in (('ordinary', 'native-text-target', 'false'),
                                            ('password', 'native-password-target', 'true')):
            nodes = [node for node in point[1] if node.get('package') == 'black.mouse.port.testfixture'
                     and node.get('content-desc') == description]
            need(len(nodes) == 1, 'Independent protected-input target is missing or ambiguous: ' + kind)
            node = nodes[0]
            need(node.get('class') == 'android.widget.EditText' and node.get('password') == password
                 and all(node.get(key) == 'true' for key in ('editable', 'enabled', 'visible-to-user'))
                 and all(node.get(key) in {'true', 'false'} for key in ('showing-hint-text', 'focused'))
                 and 'text' in node.attrib, 'Protected-input target identity/state differs: ' + kind)
            result[kind] = {'value': '' if node.get('showing-hint-text') == 'true' else node.get('text'),
                            'focused': node.get('focused') == 'true'}
        return result

    states = {label: fields(point) for label, point in points.items()}
    states['native-after-real-input'] = fields(after_real_input)
    for label, values in states.items():
        need({key: value['value'] for key, value in values.items()} == expected,
             'Rejected protected input changed a native field: ' + label)
    for label, focus in (('native-password-focus-before-denial', 'password'),
                         ('native-after-password-settled-denial', 'password'),
                         ('native-ordinary-focus-after-password', 'ordinary'),
                         ('native-secure-denial-after-restored-focus', 'ordinary')):
        need(states[label][focus]['focused'] is True
             and states[label]['ordinary' if focus == 'password' else 'password']['focused'] is False,
             'Independent protected-input settled/restored focus is absent: ' + label)
    expected_readback = {'expected': expected,
                        'baseline': points['native-before-protected-input'][3],
                        'restoredFocus': points['native-ordinary-focus-after-password'][3],
                        'stableAfterRestore': points['native-secure-denial-after-restored-focus'][3],
                        'afterLockResume': points['native-after-lock-resume'][3],
                        'stableDelayMs': 500}
    need(native.get('secureFieldReadback') == expected_readback
         and type(native['secureFieldReadback'].get('stableDelayMs')) is int,
         'Protected-input readback references or delayed no-effect boundary differ')
    results = android.json('denied-input-results.json')
    need(isinstance(results, list) and len(results) == len(PROTECTED_INPUT_CASES)
         and results == native.get('deniedInputResults'), 'Separate protected-input refusal history differs')
    ids = set()
    for row, (step, path, kind, before, after, text) in zip(results, PROTECTED_INPUT_CASES):
        command = {'kind': kind}
        if text is not None:
            command['textUtf8Bytes'] = len(text.encode('utf-8'))
        need(isinstance(row, dict) and set(row) == {'step', 'path', 'command', 'reply', 'before', 'after'}
             and row.get('step') == step and row.get('path') == path and row.get('command') == command
             and row.get('before') == points[before][3] and row.get('after') == points[after][3],
             'Exact immediate/settled protected-input command and raw boundaries are required')
        need(text is None or type(row['command']['textUtf8Bytes']) is int,
             'Protected-input text byte length must be an exact integer')
        reply = row.get('reply')
        need(isinstance(reply, dict) and set(reply) == {'type', 'id', 'ok', 'reason'}
             and reply.get('type') == 'input-result' and reply.get('ok') is False
             and reply.get('reason') == 'secure-field'
             and isinstance(reply.get('id'), str)
             and re.fullmatch(r'[a-f0-9]{32}', reply.get('id', ''))
             and reply['id'] not in ids, 'Actual unique protected-input denial ACK is required')
        ids.add(reply['id'])
    return {'nativeProtectedInputNoEffectVerified': True,
            'nativeProtectedInputDenialCount': len(results), 'nativeProtectedInputSnapshotCount': len(points)}


def verify_home_native(native, android, companion, read_source):
    need(companion.get('schema') == 1 and companion.get('packageName') == PACKAGE
         and companion.get('versionCode') == 653 and companion.get('versionName') == '6.0.53'
         and companion.get('apk', {}).get('file') == 'companion-unsigned.apk',
         'Packaged Mouse Home APK identity differs')
    signing = native.get('signing', {})
    need(isinstance(signing, dict) and set(signing) == {'baseline', 'candidate'}, 'Native APK signer evidence absent')
    certificates = []
    for name, entry in signing.items():
        need(isinstance(entry, dict) and all(re.fullmatch(r'[a-f0-9]{64}', entry.get(key, ''))
             for key in ('unsignedSHA256', 'signedSHA256', 'certificateSHA256')),
             'Native APK signing hashes invalid')
        need(type(entry.get('unsignedBytes')) is int and type(entry.get('signedBytes')) is int
             and 0 < entry['unsignedBytes'] < entry['signedBytes'] <= 64 * 1024**2,
             'Native signed APK size invalid')
        log = android.read(name + '-apksigner.log').decode('utf-8')
        need('Verified using v2 scheme (APK Signature Scheme v2): true' in log,
             'Independent Android APK signature verifier did not verify v2')
        digests = re.findall(r'^Signer #1 certificate SHA-256 digest: ([a-fA-F0-9]{64})\s*$', log, re.M)
        need(len(digests) == 1 and digests[0].lower() == entry['certificateSHA256'],
             'Independent apksigner certificate differs')
        certificates.append(entry['certificateSHA256'])
    need(signing['baseline'].get('identityCreated') is True and signing['candidate'].get('identityCreated') is False
         and len(set(certificates)) == 1 and signing['baseline']['unsignedSHA256'] == BASELINE_APK_SHA256
         and signing['candidate']['unsignedSHA256'] == companion['apk']['sha256']
         and signing['candidate']['unsignedBytes'] == companion['apk']['bytes'],
         'Native52-to53 APK upgrade did not retain the same local signing identity')
    before = installed_identity(android.read('baseline-package.txt'), 652)
    initially = installed_identity(android.read('baseline-installed-package.txt'), 652)
    after = installed_identity(android.read('upgraded-package.txt'), 653)
    need(initially == before and native.get('baselinePackage') == before and native.get('upgradedPackage') == after
         and all(before[key] == after[key] for key in ('package', 'user', 'uid', 'firstInstallTime')),
         'Native in-place package upgrade differs from independent dumpsys readback')

    resources = []
    for locale in ('values', 'values-ru'):
        data = read_source('desktop/port-companion/android/app/src/main/res/' + locale + '/strings.xml')
        need(not re.search(br'<!DOCTYPE|<!ENTITY', data, re.I), 'Unsafe app resource XML')
        resources.append(ET.fromstring(data))
    def labels(key):
        result = set()
        for resource in resources:
            values = [node for node in resource if node.tag == 'string' and node.get('name') == key]
            need(len(values) == 1, 'Exact app label missing from immutable source: ' + key)
            result.add(''.join(values[0].itertext()))
        return result
    def snapshot(label):
        names = sorted(name for name in android.files() if re.fullmatch(r'\d{2,}-' + re.escape(label) + r'\.xml', name))
        need(names, 'Native Home raw snapshot absent: ' + label)
        name = names[0]
        data = android.read(name)
        need(len(data) <= 4 * 1024**2 and not re.search(br'<!DOCTYPE|<!ENTITY', data, re.I), 'Unsafe Home readback XML')
        root = ET.fromstring(data)
        need(root.tag == 'hierarchy' and root.get('rotation') == '0', 'Owned portrait Home hierarchy required')
        png = android.read(name[:-4] + '.png')
        need(png.startswith(b'\x89PNG\r\n\x1a\n') and len(png) > 32 and png[12:16] == b'IHDR',
             'Native Home screenshot missing or not PNG')
        return int(name.split('-', 1)[0]), list(root.iter('node')), data, name
    def app_label(nodes, key):
        return any(node.get('package') == PACKAGE and node.get('text') in labels(key) for node in nodes)
    def app_dialog(nodes, title_key, button_key, button='android:id/button1'):
        need(app_label(nodes, title_key) and any(node.get('package') == PACKAGE
             and node.get('resource-id') == button and node.get('enabled') == 'true'
             and node.get('clickable') == 'true'
             and node.get('text', '').casefold() in {label.casefold() for label in labels(button_key)}
             for node in nodes), 'Native explicit Home disclosure/action absent: ' + title_key)
    observed = {}
    for label in ('home-first-launch', 'home-camera-permission', 'home-camera-denied-fallback',
                  'home-camera-denied-return', 'app-open_settings-disclosure', 'accessibility-allow-disclosure',
                  'app-allow_this_connection-disclosure', 'real-mediaprojection-prompt', 'home-primary-opened-android-home',
                  'native-after-real-input', 'native-after-lock-resume'):
        observed[label] = snapshot(label)
    order = [observed[label][0] for label in observed]
    need(order == sorted(set(order)), 'Native Home permission/input observations are not ordered')
    for label in ('home-first-launch', 'home-camera-denied-return'):
        need(app_label(observed[label][1], 'scan_qr') and app_label(observed[label][1], 'paste_connection_link'),
             'Native Home first-launch/camera-denial recovery actions absent')
    app_names = labels('app_name')
    nodes = observed['home-camera-permission'][1]
    # Google's PermissionController retains AOSP resource names in the actual
    # API35 system image. Keep the system owner and resource namespace bounded
    # independently, then require the message and Deny action to agree on both.
    controllers = {
        'com.android.permissioncontroller': {'com.android.permissioncontroller'},
        'com.google.android.permissioncontroller': {
            'com.android.permissioncontroller', 'com.google.android.permissioncontroller'},
    }
    messages = [node for node in nodes if node.get('package') in controllers
                and node.get('resource-id') in {namespace + ':id/permission_message'
                    for namespace in controllers[node.get('package')]}
                and any(name in node.get('text', '') for name in app_names)]
    need(len(messages) == 1 and any(node.get('package') == messages[0].get('package')
         and node.get('resource-id') == messages[0].get('resource-id').split(':id/', 1)[0] + ':id/permission_deny_button'
         and node.get('enabled') == node.get('clickable') == 'true' for node in nodes),
         'Actual Android camera disclosure and Deny action absent')
    app_dialog(observed['home-camera-denied-fallback'][1], 'camera_permission_title', 'cancel', 'android:id/button2')
    app_dialog(observed['app-open_settings-disclosure'][1], 'configure_control', 'open_settings')
    need(any(node.get('package') == 'com.android.settings' and node.get('resource-id') in {
         'android:id/accessibility_permission_enable_allow_button', 'com.android.settings:id/permission_enable_allow_button'}
         and node.get('enabled') == 'true' for node in observed['accessibility-allow-disclosure'][1]),
         'Real Accessibility system grant disclosure absent')
    app_dialog(observed['app-allow_this_connection-disclosure'][1], 'control_confirm_title', 'allow_this_connection')
    nodes = observed['real-mediaprojection-prompt'][1]
    system = [node for node in nodes if node.get('package') == 'com.android.systemui']
    for resource in ('screen_share_dialog_title', 'text_warning'):
        need(any(node.get('resource-id') == 'com.android.systemui:id/' + resource
             and any(name in node.get('text', '') for name in app_names) for node in system),
             'Actual MediaProjection disclosure for this app absent')
    need(any(node.get('class') == 'android.widget.Spinner'
         and node.get('resource-id') == 'com.android.systemui:id/screen_share_mode_spinner'
         and any(child.get('text') in {'Entire screen', 'Весь экран'} for child in node.iter('node')) for node in system)
         and any(node.get('resource-id') == 'android:id/button1' and node.get('enabled') == node.get('clickable') == 'true'
         and node.get('text', '').casefold() in {'start', 'начать'} for node in system),
         'Actual whole-screen selection and explicit projection Start action absent')
    launchers = []
    for key in ('homePrimaryLauncher', 'encryptedHomeLauncher'):
        entry = native.get(key, {})
        component = entry.get('resolvedComponent', '')
        need(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.]*/\.?[A-Za-z_][A-Za-z0-9_.$]*', component),
             'Independent native Home component absent')
        package, name = component.split('/', 1)
        need(package not in {PACKAGE, 'black.mouse.port.testfixture', 'black.mouse.port.readback', 'android'},
             'Home must open the independent Android launcher')
        normalized = package + '/' + (package + name if name.startswith('.') else name)
        resumed = entry.get('resumed', [])
        def normalize(value):
            part = value.split('/', 1)
            return part[0] + '/' + (part[0] + part[1] if part[1].startswith('.') else part[1]) if len(part) == 2 else None
        need(isinstance(resumed, list) and any(row.get('state') in {'topResumedActivity', 'mResumedActivity'}
             and normalize(row.get('component', '')) == normalized for row in resumed), 'Home launcher was not resumed')
        launchers.append(package)
    need(len(set(launchers)) == 1 and any(node.get('package') == launchers[0]
         for node in observed['home-primary-opened-android-home'][1]), 'Home button lacks independent launcher readback')
    results = android.json('native-input-results.json')
    need(results == native.get('inputResults') and isinstance(results, list)
         and len({row.get('step') for row in results}) == len(results), 'Raw native input ACK history differs')
    required = {'native-home-from-companion', 'native-tap', 'native-held-down', 'native-move-before-up', 'native-release',
                'native-focus-text', 'native-unicode', 'native-backspace', 'native-dismiss-text-keyboard',
                'native-dismiss-password-keyboard', 'native-tap-after-unlock'}
    need({row.get('step') for row in results} == required and all(row.get('reply', {}).get('ok') is True
         and row['reply'].get('reason') == 'ok' and 'error' not in row for row in results), 'Actual native input acknowledgements missing')
    home = next(row for row in results if row['step'] == 'native-home-from-companion')
    need(home.get('command') == {'kind': 'key', 'key': 'home'}, 'Encrypted Home action is not the navigation key')
    for label, taps in (('native-after-real-input', 'TAPS=1'), ('native-after-lock-resume', 'TAPS=2')):
        data = observed[label][2]
        need(native_text(data, 'native-tap-count') == taps
             and native_text(data, 'native-text-target') == 'Дом Мауса53 Привет ', 'Independent companion tap/Unicode readback differs')
    touch = native.get('touchReadback', {})
    down, moved = touch.get('down', {}), touch.get('movedBeforeUp', {})
    need(all(type(row.get(key)) is int for row in (down, moved) for key in ('PRESSED', 'MOVES', 'X', 'Y'))
         and down['PRESSED'] == moved['PRESSED'] == 1 and moved['MOVES'] > down['MOVES']
         and moved['X'] > down['X'] + 20 and touch.get('released') is True,
         'Native held pointer and move-before-UP readback absent')
    protected = verify_protected_input(native, android, snapshot, observed['native-after-real-input'])
    return {**protected, 'nativeHomePermissionSnapshotsVerified': True, 'nativeAPK52To53SameSignerVerified': True,
            'nativeHomeAndEncryptedHomeLauncherVerified': True, 'nativeCompanionInputReadbackVerified': True,
            'nativeCompanionCheckCount': len(COMPANION_CHECKS), 'nativeHomeSnapshotCount': len(observed),
            'opticalQRScanVerified': False, 'browserSideloadVerified': False,
            'appModeHardwareScreenOffVerified': False, 'physicalPhoneVerified': False}


def verify(build, android, mac, source, run, attempt, read_source):
    records = build.get('reports', [])
    need(isinstance(records, list) and len(records) >= 20, 'Source binder raw report set absent')
    bindings = {}
    for row in records:
        name = safe_name(row.get('file'))
        need(name not in bindings, 'Duplicate source binder report')
        exact_identity(mac.fingerprint(name), row, 'Mac raw receipt differs from packaged binder: ' + name)
        bindings[name] = {'bytes': row['bytes'], 'sha256': row['sha256']}
        prefix = 'mouse53-native-android/'
        if name.startswith(prefix):
            exact_identity(android.fingerprint(name[len(prefix):]), row, 'Android/Mac cross-job raw evidence differs: ' + name)
    def bound_json(name):
        need(name in bindings, 'Required raw receipt is not package-bound: ' + name)
        return mac.json(name)

    native = bound_json('mouse53-native-android/summary.json')
    source_binding(native, source, run, attempt)
    need(native.get('pass') is True and native.get('actualAndroidEmulator') is True
         and native.get('physicalPhoneVerified') is False and native.get('protocolEchoOnly') is False,
         'Retained actual native companion proof failed')
    need(set(native.get('checks', {})) == COMPANION_CHECKS and all(value is True for value in native['checks'].values()), 'Retained companion behavior gate absent')
    locked, resumed = native.get('lockObservation'), native.get('resumeObservation')
    need(isinstance(locked, dict) and isinstance(resumed, dict), 'Actual processed native pause and resume observations required')
    need(all(isinstance(value.get(key), dict) for value in (locked, resumed) for key in ('control', 'screen')),
         'Native pause/resume observation is incomplete')
    need(locked['control'].get('locked') is True and locked['control'].get('enabled') is False
         and locked['control'].get('screenReady') is False and locked['screen'].get('state') == 'locked',
         'Native input-lock boolean cannot substitute for media pause')
    need(resumed['control'].get('locked') is False and resumed['control'].get('enabled') is True
         and resumed['control'].get('screenReady') is True and resumed['control'].get('needsScreenPermission') is False
         and resumed['screen'].get('state') == 'streaming' and resumed['screen'].get('needsPermission') is False,
         'Native streaming control did not resume')
    need(type(locked.get('frames')) is int and type(resumed.get('frames')) is int
         and 0 <= locked['frames'] < resumed['frames'] <= 2**53 - 1,
         'Pre-pause cumulative frames cannot substitute for fresh resumed video')
    states = bound_json('mouse53-native-android/native-peer-states.json')
    need(states.get('finalPeerStateRead') is True
         and all(states.get(key) == native.get(key) for key in ('finalPeerState', 'finalPeerStateRead', 'peerStateHistory')),
         'Native lifecycle observations differ from the separate raw peer file')
    history = states.get('peerStateHistory')
    need(isinstance(history, list) and len(history) <= 128, 'Bounded native lifecycle history absent')
    pause_indices = [i for i, item in enumerate(history) if isinstance(item, dict) and item.get('state') == locked]
    resume_indices = [i for i, item in enumerate(history) if isinstance(item, dict) and item.get('state') == resumed]
    need(any(before < after for before in pause_indices for after in resume_indices),
         'Ordered pause and new-frame resume are missing from raw peer history')
    source_fingerprints(native.get('sourceFiles'), COMPANION_SOURCES, read_source)
    need(native.get('candidate') == build.get('companion'), 'Native-tested companion differs from packaged companion')
    native_metadata = build.get('nativeAndroidInput', {})
    need(native_metadata.get('summarySHA256') == bindings['mouse53-native-android/summary.json']['sha256']
         and native_metadata.get('checks') == native['checks'], 'Native companion metadata differs from raw proof')
    oracle = native.get('readbackOracle', {})
    need(oracle.get('package') == oracle.get('targetPackage') == 'black.mouse.port.readback'
         and oracle.get('file') == 'readback-oracle.apk'
         and oracle.get('dontSuppressAccessibilityServices') is True
         and re.fullmatch(r'[a-f0-9]{64}', oracle.get('apkSha256', ''))
         and oracle['apkSha256'] == oracle.get('installedApkSha256')
         and type(oracle.get('apkBytes')) is int and oracle['apkBytes'] > 0,
         'Independent self-target readback APK binding required')
    exact_identity(android.fingerprint('readback-oracle.apk'),
                   {'bytes': oracle['apkBytes'], 'sha256': oracle['apkSha256']},
                   'Preserved readback APK differs from installed oracle')
    source_fingerprints(oracle.get('sourceFiles'), ORACLE_SOURCES, read_source)
    instrumentation = android.read('readback-oracle-instrumentation.txt').decode('utf-8')
    need(re.search(r'^instrumentation:black\.mouse\.port\.readback/(?:\.Readback|black\.mouse\.port\.readback\.Readback) \(target=black\.mouse\.port\.readback\)\s*$', instrumentation, re.M), 'Readback must instrument its own package')
    native_rows = native.get('evidence', [])
    need(isinstance(native_rows, list) and len(native_rows) >= 10, 'Retained native raw evidence missing')
    native_names = {row.get('file') for row in native_rows}
    need({'readback-oracle.apk', 'readback-oracle-package.txt', 'readback-oracle-instrumentation.txt',
          'emulator-running.log', 'baseline-installed-package.txt', 'baseline-package.txt', 'upgraded-package.txt',
          'native-peer-states.json'}
         <= native_names and 'emulator.log' not in native_names,
         'Native readback, upgrade identity or immutable emulator evidence missing')
    for row in native_rows:
        name = safe_name(row.get('file'))
        need('/' not in name and 'mouse53-native-android/' + name in bindings, 'Native raw receipt is not bound')
        exact_identity(android.fingerprint(name), row, 'Native raw manifest differs')
    need(len(native_names) == len(native_rows), 'Native raw manifest has duplicate members')
    need(android.files() == native_names | {'summary.json', 'emulator.log'} | android.files('scrcpy/'),
         'Android evidence contains unmanifested top-level or private peer material')
    companion = bound_json('port-vendor/runtime/companion-build.json')
    need(companion == build.get('companion') and companion.get('source') == {'commit': source, 'workflowRun': run},
         'Packaged APK descriptor differs from immutable Android source/run')
    home_native = verify_home_native(native, android, companion, read_source)

    name = 'mouse53-native-android/scrcpy/mouse649-scrcpy-native.json'
    scrcpy = bound_json(name)
    source_binding(scrcpy, source, run, attempt)
    need(scrcpy.get('pass') is True and scrcpy.get('actualAndroidEmulator') is True
         and scrcpy.get('physicalPhoneVerified') is False and scrcpy.get('protocolEchoOnly') is False
         and scrcpy.get('videoDecoded') is False and scrcpy.get('renderedInMouse') is False,
         'Actual native scrcpy scope or outcome differs')
    need(set(scrcpy.get('checks', {})) == SCRCPY_CHECKS and all(value is True for value in scrcpy['checks'].values()), 'All exact native scrcpy behavior gates required')
    source_fingerprints(scrcpy.get('sourceFiles'), SCRCPY_SOURCES, read_source)
    need(scrcpy.get('server') == SCRCPY_PIN, 'Native scrcpy server differs from independent pin')
    fixture_apk = scrcpy.get('fixtureApk', {})
    need(re.fullmatch(r'[a-f0-9]{64}', fixture_apk.get('sha256', ''))
         and scrcpy.get('installedFixtureSha256') == fixture_apk['sha256']
         and type(fixture_apk.get('bytes')) is int and fixture_apk['bytes'] > 0,
         'Installed native target APK identity missing')
    video = scrcpy.get('video', {})
    need(all(type(video.get(key)) is int and video[key] > 0 for key in ('configs', 'frames', 'keyFrames', 'bytes'))
         and video.get('sessions'), 'Actual native H264 session/config/frames missing')
    toolchain = json.loads(read_source('desktop/port-vendor/toolchain.json'))
    server = toolchain['scrcpy']['server']
    need(toolchain['scrcpy']['version'] == '5.0.1'
         and {key: server[key] for key in SCRCPY_PIN} == SCRCPY_PIN, 'Source scrcpy toolchain pin differs')
    prepared = bound_json('port-vendor/runtime/build-receipt.json')
    need(prepared.get('source') == source and prepared.get('scrcpy') == server, 'Packaged tool preparation differs from tested scrcpy server')
    metadata = build.get('nativeScrcpyInput', {})
    source_binding(metadata, source, run, attempt)
    need(metadata.get('actualAndroidEmulator') is True and metadata.get('physicalPhoneVerified') is False
         and metadata.get('server') == SCRCPY_PIN and metadata.get('checks') == scrcpy['checks']
         and metadata.get('summarySHA256') == bindings[name]['sha256'], 'Packaged native scrcpy metadata differs from raw proof')
    raw = scrcpy.get('evidence', {})
    need(isinstance(raw, dict) and len(raw) >= 20, 'Native scrcpy raw manifest missing')
    need(android.files('scrcpy/') == {'scrcpy/' + item for item in raw} | {'scrcpy/mouse649-scrcpy-native.json'}, 'Exact native scrcpy recursive evidence manifest differs')
    for item, expected in raw.items():
        safe_name(item)
        need('mouse53-native-android/scrcpy/' + item in bindings, 'Native scrcpy raw file is not package-bound')
        exact_identity(android.fingerprint('scrcpy/' + item), expected, 'Native scrcpy raw evidence differs: ' + item)
    def raw_read(item):
        need(item in raw, 'Required native scrcpy raw evidence missing: ' + item)
        return android.read('scrcpy/' + item)
    display_id = None
    power_files = {
        '02-before-connect': ('On', 'initialPower'),
        '03-connected-display-off': ('Off', 'screenOffBeforeInput'),
        '05-after-tap-still-off': ('Off', None), '08-live-drag-still-off': ('Off', None),
        '11-after-unicode-still-off': ('Off', None), '13-after-key-still-off': ('Off', None),
        '15-toggle-display-on': ('On', None), '16-toggle-display-off': ('Off', None),
        '17-after-stop-display-restored': ('On', 'restoredPower'),
    }
    for label, (token, field) in power_files.items():
        observed = physical_display(raw_read(label + '.SurfaceFlinger.displays.txt'))
        need(observed['token'] == token and (display_id is None or display_id == observed['id']), 'Native physical-display state/identity changed')
        display_id = observed['id']
        if field:
            need(all(scrcpy.get(field, {}).get(key) == value for key, value in observed.items()), 'Native power summary differs from raw compositor dump')
    need(native_text(raw_read('04-off-native-tap.xml'), 'native-tap-count') == 'TAPS=1', 'Native tap did not change independent target')
    touch = {'down': touch_state(raw_read('06-native-held-down.xml')),
             'movedBeforeUp': touch_state(raw_read('07-native-moved-before-up.xml')),
             'released': touch_state(raw_read('09-native-released.xml'))}
    need(touch == scrcpy.get('touchReadback') and touch['down']['pressed'] == touch['movedBeforeUp']['pressed'] == 1
         and touch['released']['pressed'] == 0 and touch['movedBeforeUp']['moves'] > touch['down']['moves']
         and touch['movedBeforeUp']['x'] > touch['down']['x'] + 20, 'Independent live drag before release not established')
    typed = 'Mouse49 Привет 🐭🙂!'
    need(native_text(raw_read('10-off-native-unicode.xml'), 'native-text-target') == typed
         and native_text(raw_read('12-off-native-backspace.xml'), 'native-text-target') == typed[:-1]
         and scrcpy.get('textReadback') == {'typed': typed, 'afterBackspace': typed[:-1]}, 'Independent native Unicode/backspace readback differs')
    for item in ('14-stale-input-no-native-effect.xml', '18-stopped-input-no-native-effect.xml'):
        data = raw_read(item)
        need(native_text(data, 'native-tap-count') == 'TAPS=1'
             and native_text(data, 'native-text-target') == typed[:-1], 'Stale/stopped input changed native target')
    nals = lambda data: {chunk[0] & 31 for chunk in re.split(b'\x00\x00(?:\x00)?\x01', data)[1:] if chunk}
    need({7, 8} <= nals(raw_read('first-config.h264')) and 5 in nals(raw_read('first-keyframe.h264')), 'Actual H264 SPS/PPS/IDR bytes absent')
    commands = json.loads(raw_read('adb-commands.json'))
    need(isinstance(commands, list) and commands, 'Actual ADB argv evidence missing')
    for command in commands:
        args = command.get('args', [])
        need(isinstance(args, list) and args and all(isinstance(value, str) for value in args), 'ADB argv malformed')
        need(not {'--remove-all', 'kill-server'} & set(args)
             and not re.search(r'\binput\s+(?:tap|swipe|text|keyevent|motionevent)\b', ' '.join(args)), 'Native test used ADB input or broad cleanup')
    need(all(isinstance(scrcpy.get(key), list) for key in ('forwardsAfterPortStop', 'forwardsBeforePort', 'forwardsAfterHarness', 'forwardsBefore', 'productForwards'))
         and scrcpy.get('forwardsAfterPortStop') == scrcpy.get('forwardsBeforePort')
         and scrcpy.get('forwardsAfterHarness') == scrcpy.get('forwardsBefore')
         and len(scrcpy.get('productForwards', [])) == 1, 'Owned-forward cleanup differs')

    rtc_name = 'mouse53-scrcpy-rtc/summary.json'
    rtc = bound_json(rtc_name)
    source_binding(rtc, source, run, attempt)
    need(all(rtc.get(key) is True for key in ('pass', 'mainProcessPeer', 'actualRTCPeerConnections', 'sandbox'))
         and rtc.get('H264Reencoded') is False and type(rtc.get('videoViaLegacyIPC')) is int
         and rtc['videoViaLegacyIPC'] == 0 and rtc.get('actualAndroidEmulator') is False
         and rtc.get('physicalPhoneVerified') is False and rtc.get('physicalAndroid', False) is False,
         'Actual Node-to-Chromium RTC scope/outcome differs')
    source_fingerprints(rtc.get('hashes'), RTC_SOURCES, read_source)
    report_names(rtc, RTC_CHECKS, 'Exact real RTC behavioral gates required')
    fixture = re.search(br"const ownedH264 = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)", read_source('tools/mouse-port-ui-check.cjs'))
    need(fixture is not None and sha(base64.b64decode(fixture[1], validate=True)) == rtc.get('fixtureSHA256'), 'RTC encoded fixture differs from pinned source')
    rtc_metadata = build.get('scrcpyWebRTC', {})
    source_binding(rtc_metadata, source, run, attempt)
    for key in ('mainProcessPeer', 'actualRTCPeerConnections', 'sandbox', 'H264Reencoded', 'videoViaLegacyIPC', 'actualAndroidEmulator', 'physicalPhoneVerified'):
        need(type(rtc_metadata.get(key)) is type(rtc[key]) and rtc_metadata[key] == rtc[key], 'Packaged RTC metadata differs from raw proof: ' + key)
    need(rtc_metadata.get('summarySHA256') == bindings[rtc_name]['sha256'], 'Packaged RTC summary hash differs')

    need(build.get('homeUIVerified') is True, 'Packaged Mouse Home UI binding missing')
    need(build.get('appModeHardwareScreenOffVerified') is False,
         'Retained scrcpy proof cannot imply app-mode display-off acceptance')
    need(isinstance(build.get('homeUIChecks'), list) and len(build['homeUIChecks']) == len(HOME_CHECKS)
         and set(build['homeUIChecks']) == HOME_CHECKS, 'Packaged exact Home UI checks missing')
    for mode, filename, checks in (('home', 'home-report.json', HOME_CHECKS),
                                   ('control', 'summary-control.json', CONTROL_CHECKS)):
        ui = bound_json('mouse53-port-ui/' + filename)
        need(ui.get('pass') is True and ui.get('mode') == mode and ui.get('sandbox') is True
             and ui.get('physicalPhoneVerified') is False and ui.get('macOSTCCVerified') is False
             and ui.get('pageErrors') == [], 'Shipped Port UI gate failed or overstated: ' + mode)
        source_fingerprints({'desktop/mouse/' + key: value for key, value in ui.get('hashes', {}).items()},
                            {'desktop/mouse/' + key for key in ('port-ui.js', 'port-android.js', 'port.css')}, read_source)
        report_names(ui, checks, 'Exact ' + mode + ' UI gates missing')
    retained_rtc = bound_json('mouse53-port-rtc/summary.json')
    need(retained_rtc.get('pass') is True and retained_rtc.get('actualRTCPeerConnections') is True
         and retained_rtc.get('sandbox') is True and all(retained_rtc.get(key) is False for key in ('physicalAndroid', 'androidWebView', 'SAF', 'realOSPermissions')), 'Retained companion RTC gate failed')
    rtc_source = retained_rtc.get('source')
    need(isinstance(rtc_source, list) and len(rtc_source) == len(COMPANION_RTC_SOURCES)
         and all(isinstance(row, dict) and set(row) == {'file', 'sha256'} for row in rtc_source),
         'Retained companion RTC source fingerprints absent or malformed')
    source_fingerprints({row['file']: row['sha256'] for row in rtc_source}, COMPANION_RTC_SOURCES, read_source)
    report_names({'reports': retained_rtc.get('groups')}, COMPANION_RTC_CHECKS,
                 'Exact five retained companion RTC behavioral groups required')
    profile_fields = ('cookiePreserved', 'localStoragePreserved', 'bookmarkPreserved', 'tabPreserved', 'preferencesPreserved')
    for name in ('mouse-637-update-button.json', 'mouse-637-upgrade.json'):
        upgrade = bound_json(name)
        need(upgrade.get('ok') is True and upgrade.get('fromVersion') == '6.0.52'
             and upgrade.get('toVersion') == '6.0.53' and upgrade.get('physicalUserDeviceVerified') is False
             and upgrade.get('package') == build.get('nativeUpdate', {}).get('candidate'), 'Retained actual Mac52-to53 raw receipt differs')
        if name == 'mouse-637-update-button.json':
            need(upgrade.get('ownedDefaultProfileRemovedAfterVerification') is True
                 and upgrade.get('keychainScope', {}).get('boundary') == 'oldWrite -> native52 -> native53 -> newRead'
                 and all(upgrade.get('keychainScope', {}).get(key) is True for key in ('enabled', 'oldWriteInsideScope', 'newReadBeforeRestore'))
                 and all(upgrade.get('keychainNativeExit', {}).get(key) is True for key in ('rawLifecycleVerified', 'profileNativeExitsVerified', 'fourDistinctNativeProcessesVerified', 'ownedBundleEmpty', 'confirmedBeforeRestore'))
                 and upgrade.get('keychain', {}).get('ok') is True
                 and upgrade.get('keychain', {}).get('ownedProcessesExitedBeforeRestore') is True,
                 'Retained Mac updater native lifecycle/keychain proof missing')
        else:
            need(upgrade.get('closedProfileUnchanged') is True, 'Retained native profile replacement changed closed profile')
        for field in ('oldWrite', 'newRead'):
            row = upgrade.get(field, {})
            for file_key, hash_key in (('report', 'reportSha256'), ('log', 'logSha256')):
                raw_name = safe_name(row.get(file_key))
                need('/' not in raw_name and raw_name in bindings and bindings[raw_name]['sha256'] == row.get(hash_key), 'Mac profile raw report/log binding differs')
            actual = bound_json(row['report'])
            need(actual == row.get('result') and actual.get('ok') is True
                 and actual.get('nativeExit') == {'code': 0, 'signal': None}
                 and all(actual.get('profile', {}).get(key) is True for key in profile_fields),
                 'Actual Mac native profile preservation/readback failed')
    return {**home_native, 'rawBoundReports': len(bindings), 'crossJobNativeEvidenceVerified': True,
            'nativeScrcpyRawPowerTouchUnicodeVerified': True, 'mainProcessWebRTCVerified': True,
            'companionWebRTCSourceAndGroupsVerified': True,
            'homeUIVerified': True, 'homeUICheckCount': len(HOME_CHECKS),
            'controlUIVerified': True, 'controlUICheckCount': len(CONTROL_CHECKS),
            'appModeHardwareScreenOffVerified': False, 'independentReadbackOracleVerified': True,
            'retainedMac52To53NativeUpdateAndProfileVerified': True,
            'actualAndroidEmulator': True, 'physicalPhoneVerified': False,
            'fullAcceptance': False, 'reports': bindings}
