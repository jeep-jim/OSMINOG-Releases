#!/usr/bin/env python3
"""Independent readers for the Mac52 source CI evidence; never run product code."""
import base64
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
DIRECT_CHECKS = {
    'primary-direct-USB-approval-screen-off-default-and-localized-layout',
    'USB-to-WiFi-verified-device-selected-and-mounted-after-real-decode',
    'direct-Unicode-typing-special-keys-and-native-scroll',
    'physical-display-toggle-is-not-security-lock-key',
    'bounded-direct-input-coalesces-moves-and-revocation-drops-pending-work',
    'saved-phone-reconnect-and-forget-are-explicit-actions',
    'late-wireless-setup-cannot-open-phone-after-dialog-close',
}
EASE_CHECKS = {
    'approved-phone-explicit-open-and-compact-settings-both-themes',
    'dialog-waits-for-painted-frame-before-grid-activation',
    'terminal-push-survives-successful-connect-reply-and-retry',
    'native-error-survives-cleanup-and-retry',
    'cancel-waiting-phone-discards-late-picture',
    'bounded-first-picture-wait-restores-retry',
    'no-cable-button-opens-guided-debugging-QR-without-companion',
}
ROUTE_CHECKS = {
    'locked-companion-route-offers-direct-control-in-RU-EN',
    'companion-prerequisites-use-specific-help-and-retain-secure-gates',
    'explicit-companion-to-direct-painted-frame-and-stale-pixel-cleanup',
    'direct-route-trusted-pointer-Unicode-and-display-power',
    'direct-wizard-remains-accessible-with-stale-saved-phone',
}
STABILITY_CHECKS = {
    'empty-periodic-device-refresh-keeps-dialog-and-controls-stable',
    'expanded-setup-keeps-focus-scroll-and-options-through-refresh',
    'unchanged-device-refresh-preserves-row-focus-and-list-scroll',
    'changed-device-refresh-updates-availability-without-stale-actions',
}
ORACLE_SOURCES = {
    'tools/mouse649-android-fixture/settings.gradle',
    'tools/mouse649-android-fixture/build.gradle',
    'tools/mouse649-android-fixture/readback/build.gradle',
    'tools/mouse649-android-fixture/readback/src/main/AndroidManifest.xml',
    'tools/mouse649-android-fixture/readback/src/main/java/black/mouse/port/readback/Readback.java',
}
COMPANION_CHECKS = {
    'apk51To52SameSignerAndPackageIdentity', 'controlInitiallyOff',
    'actualDispatchGestureChangedNativeView', 'actualHeldDownAndDragBeforeUp',
    'actualNativeUnicodeAndBackspace', 'secureFieldRefused',
    'revokedNativeGrantRejectsWithoutEffect', 'lockedNativeDeviceRejectsInput',
    'unlockResumeThenNativeTap', 'independentReadbackOracleInstalled',
}
COMPANION_SOURCES = {
    'tools/mouse652-android-native.py', 'tools/mouse649-android-peer.cjs',
    'desktop/mouse-port-companion.cjs', 'desktop/mouse-port-input.cjs',
    'desktop/mouse-port-lan.cjs',
    'desktop/port-companion/android/app/src/main/res/values/strings.xml',
    'desktop/port-companion/android/app/src/main/res/values-ru/strings.xml',
} | ORACLE_SOURCES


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


def verify(build, android, mac, source, run, attempt, read_source):
    records = build.get('reports', [])
    need(isinstance(records, list) and len(records) >= 20, 'Source binder raw report set absent')
    bindings = {}
    for row in records:
        name = safe_name(row.get('file'))
        need(name not in bindings, 'Duplicate source binder report')
        exact_identity(mac.fingerprint(name), row, 'Mac raw receipt differs from packaged binder: ' + name)
        bindings[name] = {'bytes': row['bytes'], 'sha256': row['sha256']}
        prefix = 'mouse52-native-android/'
        if name.startswith(prefix):
            exact_identity(android.fingerprint(name[len(prefix):]), row, 'Android/Mac cross-job raw evidence differs: ' + name)
    def bound_json(name):
        need(name in bindings, 'Required raw receipt is not package-bound: ' + name)
        return mac.json(name)

    native = bound_json('mouse52-native-android/summary.json')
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
    states = bound_json('mouse52-native-android/native-peer-states.json')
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
    need(native_metadata.get('summarySHA256') == bindings['mouse52-native-android/summary.json']['sha256']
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
        need('/' not in name and 'mouse52-native-android/' + name in bindings, 'Native raw receipt is not bound')
        exact_identity(android.fingerprint(name), row, 'Native raw manifest differs')

    name = 'mouse52-native-android/scrcpy/mouse649-scrcpy-native.json'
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
        need('mouse52-native-android/scrcpy/' + item in bindings, 'Native scrcpy raw file is not package-bound')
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

    rtc_name = 'mouse52-scrcpy-rtc/summary.json'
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

    need(build.get('easeUIVerified') is True, 'Packaged simple connection UI binding missing')
    need(build.get('routeUIVerified') is True, 'Packaged companion-to-direct route UI binding missing')
    need(build.get('stabilityUIVerified') is True, 'Packaged periodic refresh stability UI binding missing')
    for mode in ('direct', 'repair', 'control', 'ease', 'route', 'stability'):
        ui = bound_json('mouse52-port-ui/summary-' + mode + '.json')
        need(ui.get('pass') is True and ui.get('mode') == mode and ui.get('sandbox') is True
             and ui.get('physicalPhoneVerified') is False and ui.get('pageErrors') == [], 'Shipped Port UI gate failed: ' + mode)
        source_fingerprints({'desktop/mouse/' + key: value for key, value in ui.get('hashes', {}).items()},
                            {'desktop/mouse/' + key for key in ('port-ui.js', 'port-android.js', 'port.css')}, read_source)
        if mode == 'direct':
            report_names(ui, DIRECT_CHECKS, 'Exact direct UI gates missing')
        elif mode == 'ease':
            report_names(ui, EASE_CHECKS, 'Exact simple connection UI gates missing')
        elif mode == 'route':
            need(ui.get('nativeUSBVerified') is False, 'Owned route UI gate must not claim physical USB verification')
            report_names(ui, ROUTE_CHECKS, 'Exact companion-to-direct route UI gates missing')
        elif mode == 'stability':
            need(ui.get('nativeUSBVerified') is False and ui.get('macOSTCCVerified') is False,
                 'Owned stability UI gate must not claim physical USB or macOS permission verification')
            report_names(ui, STABILITY_CHECKS, 'Exact periodic refresh stability UI gates missing')
        else:
            need(ui.get('reports') and all(row.get('pass') is True for row in ui['reports']), 'Retained UI reports failed')
    retained_rtc = bound_json('mouse52-port-rtc/summary.json')
    need(retained_rtc.get('pass') is True and retained_rtc.get('actualRTCPeerConnections') is True
         and retained_rtc.get('sandbox') is True and all(retained_rtc.get(key) is False for key in ('physicalAndroid', 'androidWebView', 'SAF', 'realOSPermissions')), 'Retained companion RTC gate failed')
    profile_fields = ('cookiePreserved', 'localStoragePreserved', 'bookmarkPreserved', 'tabPreserved', 'preferencesPreserved')
    for name in ('mouse-637-update-button.json', 'mouse-637-upgrade.json'):
        upgrade = bound_json(name)
        need(upgrade.get('ok') is True and upgrade.get('fromVersion') == '6.0.51'
             and upgrade.get('toVersion') == '6.0.52' and upgrade.get('physicalUserDeviceVerified') is False
             and upgrade.get('package') == build.get('nativeUpdate', {}).get('candidate'), 'Retained actual Mac51-to52 raw receipt differs')
        if name == 'mouse-637-update-button.json':
            need(upgrade.get('ownedDefaultProfileRemovedAfterVerification') is True
                 and upgrade.get('keychainScope', {}).get('boundary') == 'oldWrite -> native51 -> native52 -> newRead'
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
    return {'rawBoundReports': len(bindings), 'crossJobNativeEvidenceVerified': True,
            'nativeScrcpyRawPowerTouchUnicodeVerified': True, 'mainProcessWebRTCVerified': True,
            'directUIVerified': True, 'easeUIVerified': True, 'routeUIVerified': True, 'stabilityUIVerified': True, 'independentReadbackOracleVerified': True,
            'retainedMac51To52NativeUpdateAndProfileVerified': True,
            'actualAndroidEmulator': True, 'physicalPhoneVerified': False,
            'fullAcceptance': False, 'reports': bindings}
