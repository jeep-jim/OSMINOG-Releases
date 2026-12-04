#!/usr/bin/env python3
"""Independent Home59 Flash, sharing and native installer readers; no product execution."""
import hashlib
import json
from pathlib import Path
import struct
import re
import urllib.parse
import xml.etree.ElementTree as ET


DEBUG_PACKAGE = 'black.mouse.home.debug'
INSTALLERS = {'com.android.packageinstaller', 'com.google.android.packageinstaller',
              'com.android.permissioncontroller', 'com.google.android.permissioncontroller'}
HOME_RTC_FLAGS = {'fixture', 'nativeAndroidGecko', 'nativeDesktopWebContents', 'authenticatedDirectRtc',
                 'independentAcceptance', 'independentCaptureOptIn', 'verifiedBidirectionalPixels',
                 'independentOwnerStop', 'privateBoundaryClosedSession', 'privatePixelsExcluded', 'oldConsentNotRevived',
                 'dedicatedPortSurface', 'nativeFullscreenAndBack', 'viewerSwitchDoesNotGrantCapture'}
HOME_PERFORMANCE = {'v': 1, 'mode': 'latest-frame', 'maxBytes': 786432, 'maxWidth': 1920,
                    'maxHeight': 1920, 'maxImages': 12, 'fps': 10}
# Exact standard source bytes from home54-flash-desktop-fixture.cjs; independent of a pass flag.
FLASH_DOWNLOAD_FILES = {
    'Desktop/desktop.bin': (5243053, '1c7614dacab0fb8d9fc0c755e86164b9616b13f2cd59b7fd1b2e6215017f8098'),
    'Desktop/empty.dat': (0, 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
    'Desktop/notes.txt': (71, '5fa15ab4edd3137d649825107c4ffc6ec1c7a6dfb051c1cbc64ef0a62838c149'),
}
UPDATE_FLAGS = {'prepUsesNoRestart', 'rawPrepPassed', 'actualSettingsCheck', 'actualSettingsDownload', 'verifiedReady',
                'unknownSourcesGrantedThroughUI', 'actualInstallButton', 'actualSystemConfirmation',
                'packageReplacedBySystemInstaller', 'uidPreserved', 'updatePreservesHome', 'actualSettingsUpdateVerified',
                'profilePreserved', 'windowsPreserved', 'bookmarksPreserved', 'themePreserved', 'languagePreserved',
                'welcomePreserved', 'sentinelPreserved', 'passed'}
PRESERVED_FLAGS = {'profilePreserved', 'windowsPreserved', 'bookmarksPreserved', 'themePreserved',
                   'languagePreserved', 'welcomePreserved', 'sentinelPreserved'}
POLICY_STREAM_SHA = '205da1f1f726ddc1613b7e4bc0f16ff01c05431174fc759c297d844304bc587d'
# home54-flash-desktop-fixture.cjs: 32 MiB, every byte is 0x56.
FLASH_BACKGROUND_BYTES = 32 * 1048576
FLASH_BACKGROUND_SHA = '235340a0fd496c802dcab30e9f9962d377c913285b5c53ac90653f0f628ff2ea'
FLASH_TIMING_BYTES = 3340000


def need(condition, message):
    if not condition:
        raise ValueError(message)


def positive(value):
    return type(value) is int and value > 0


def sha(value):
    return isinstance(value, str) and re.fullmatch(r'[a-f0-9]{64}', value) is not None


def all_true(value, keys):
    return type(value) is dict and all(value.get(key) is True for key in keys)


def xml(path):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= 8 * 1024 * 1024, 'Missing or oversized raw native XML: ' + path.name)
    try:
        return ET.fromstring(path.read_bytes())
    except ET.ParseError as error:
        raise ValueError('Malformed raw native XML: ' + path.name) from error


def visible(node):
    bounds = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', node.get('bounds', ''))
    if node.get('enabled') != 'true' or bounds is None:
        return False
    left, top, right, bottom = map(int, bounds.groups())
    return right > left and bottom > top


def home_control(tree, tag):
    matches = [node for node in tree.iter('node') if node.get('package') == DEBUG_PACKAGE
               and node.get('resource-id') == tag and visible(node)]
    need(len(matches) == 1, 'One exact visible native Home control required: ' + tag)


def installation_source_control(tree, application_label, checked):
    """Read the real API35 Settings Compose row without executing source helpers."""
    need(isinstance(application_label, str) and 0 < len(application_label) <= 100
         and checked in ('false', 'true'), 'Exact application label and grant state required')
    nodes = [node for node in tree.iter('node') if node.get('package') == 'com.android.settings' and visible(node)]
    texts = [node.get('text') for node in nodes]
    need(texts.count('Install unknown apps') == 1 and texts.count(application_label) == 1,
         'Raw Settings permission page must identify the owned application')
    need(texts.count('Allow from this source') == 1, 'One exact installation source disclosure required')
    rows = [node for node in nodes if node.get('checkable') == 'true' and node.get('clickable') == 'true'
            and node.get('class') in ('android.view.View', 'android.widget.Switch',
                                      'android.widget.CompoundButton', 'android.widget.CheckBox')]
    need(len(rows) == 1 and rows[0].get('checked') == checked,
         'Raw Android Settings must show the actual unambiguous source grant transition')
    row = rows[0]
    disclosure = [node for node in row.iter('node') if node.get('package') == 'com.android.settings'
                  and visible(node) and node.get('text') == 'Allow from this source']
    need(len(disclosure) == 1, 'Source disclosure must belong to the actual checkable Settings row')
    left, top, right, bottom = map(int, re.findall(r'\d+', row.get('bounds')))
    x1, y1, x2, y2 = map(int, re.findall(r'\d+', disclosure[0].get('bounds')))
    need(left <= x1 < x2 <= right and top <= y1 < y2 <= bottom,
         'Source permission label lies outside the observed toggle')


def flash_wire_bytes(sizes):
    # v1 frames carry 16 header bytes and at most 16368 payload bytes;
    # each native 1 MiB block starts another frame sequence.
    frames = 0
    for size in sizes:
        blocks, remainder = divmod(size, 1048576)
        frames += blocks * ((1048576 + 16367) // 16368) + (remainder + 16367) // 16368
    return sum(sizes) + frames * 16


def flash_peer(value, complete, direction, wire_bytes):
    need(type(value) is dict and value.get('complete') is complete and value.get('running') is (not complete)
         and value.get('error') == '' and type(value.get('maxFrame')) is int and 0 < value['maxFrame'] <= 16384
         and value.get('stunOnly') is True and value.get('relayRejected') == 'RELAY_FORBIDDEN',
         'Actual bounded, error-free direct Flash state required')
    need(type(value.get(direction)) is int and value[direction] == wire_bytes, 'Flash RTC frame bytes differ from the exact fixture payload')
    pairs = value.get('direct')
    need(type(pairs) is list and pairs and all(type(pair) is dict and pair.get('local') in ('host', 'srflx', 'prflx')
                                            and pair.get('remote') in ('host', 'srflx', 'prflx') for pair in pairs),
         'Flash completion must retain evidence of a direct non-relay candidate pair')


def verify_flash_completion(directory, read):
    """All files are already byte-pinned to the approved source/run by the publisher."""
    evidence = directory / 'screens/home54-evidence'
    observation = read(evidence / 'flash-background-observation.json')
    background = read(evidence / 'flash-background-screen-off.json')
    timing = read(evidence / 'flash-seventeen-file-timing.json')
    need(all_true(background, ('activityClosed', 'screenOff', 'foregroundNotificationBeforeActivityClose'))
         and background.get('physicalPhone') is False and background.get('foregroundNotificationAfterCleanup') is False,
         'Actual closed Activity, screen off and removed completion notification required')
    need(type(background.get('verifiedBytes')) is int and background['verifiedBytes'] == FLASH_BACKGROUND_BYTES
         and background.get('sha256') == FLASH_BACKGROUND_SHA, 'Background transfer must publish the exact complete 32 MiB payload')
    before_service = background.get('serviceBeforeActivityClose', {})
    after_service = background.get('serviceAfterCleanup', {})
    need(all_true(before_service, ('running', 'foreground'))
         and type(before_service.get('processIds')) is list and len(before_service['processIds']) == 1
         and positive(before_service['processIds'][0]), 'The OS must report the actual foreground service before Activity closure')
    need(after_service.get('running') is False and after_service.get('foreground') is False and after_service.get('processIds') == []
         and type(background.get('cleanupWaitMs')) is int and background['cleanupWaitMs'] >= 0,
         'The actual unbound Flash service must terminate after verified completion')
    before = background.get('beforeActivityClose', {})
    need(type(before.get('received')) is int and 1048576 <= before['received'] < FLASH_BACKGROUND_BYTES,
         'A real partial payload must still be in flight when the Activity closes')
    flash_peer(before, False, 'received', before['received'])
    need(type(before.get('openChannels')) is int and before['openChannels'] == 1, 'The real RTC channel must still be open before background continuation')
    wire_bytes = flash_wire_bytes([FLASH_BACKGROUND_BYTES])
    for result in (background, observation):
        flash_peer(result.get('desktop'), True, 'sent', wire_bytes)
        native = result['desktop'].get('native', {})
        need(type(native.get('readBytes')) is int and native['readBytes'] == FLASH_BACKGROUND_BYTES,
             'The actual desktop native source must read the whole background payload before receiving finish-ok')
    need(all_true(observation, ('activityClosed', 'screenOff', 'desktopComplete', 'publishedFile'))
         and type(observation.get('expectedBytes')) is int and observation['expectedBytes'] == FLASH_BACKGROUND_BYTES
         and type(observation.get('publishedBytes')) is int and observation['publishedBytes'] == FLASH_BACKGROUND_BYTES
         and observation.get('publishedSha256') == FLASH_BACKGROUND_SHA
         and observation.get('beforeActivityClose') == before, 'Pre-cleanup observations must agree with the completed payload and closing state')
    # This snapshot deliberately precedes the cleanup wait. Either notification
    # state is valid here; only the separately sampled final state must be false.
    need(type(observation.get('foregroundNotification')) is bool, 'Missing observed pre-cleanup notification state')
    need(timing.get('nativeAndroidWebView') is True and timing.get('physicalPhone') is False
         and type(timing.get('fileCount')) is int and timing['fileCount'] == 17
         and type(timing.get('verifiedBytes')) is int and timing['verifiedBytes'] == FLASH_TIMING_BYTES,
         'The timing fixture must independently verify all 17 files and their exact total bytes')
    expected = []
    for index in range(17):
        size = FLASH_TIMING_BYTES // 17 + (FLASH_TIMING_BYTES % 17 if index == 16 else 0)
        expected.append({'path': f'Photos/image-{index + 1:02d}.webp', 'size': size,
                         'sha256': hashlib.sha256(bytes([index + 1]) * size).hexdigest()})
    files = timing.get('verifiedFiles')
    need(type(files) is list and len(files) == 17 and all(type(row) is dict and type(row.get('size')) is int for row in files)
         and files == expected, 'Independent SAF readback must match each deterministic file size and complete SHA256')
    clock = timing.get('timing', {})
    keys = ('connectionStartedMs', 'authenticatedObservedMs', 'acceptClickStartedMs', 'protocolCompleteObservedMs',
            'independentAuditStartedMs', 'independentAuditFinishedMs')
    need(clock.get('clock') == 'android.os.SystemClock.elapsedRealtime' and all(positive(clock.get(key)) for key in keys),
         'Actual monotonic connection, protocol and independent audit timestamps required')
    started, authenticated, accepted, complete, audit_start, audit_end = (clock[key] for key in keys)
    need(started < authenticated <= accepted < complete <= audit_start <= audit_end,
         'Connection and accept-to-protocol timing must exclude the later independent SAF hash audit')
    duration = complete - accepted
    need(type(timing.get('connectionSetupMs')) is int and timing['connectionSetupMs'] == authenticated - started
         and type(timing.get('acceptToProtocolCompleteMs')) is int and timing['acceptToProtocolCompleteMs'] == duration
         and type(timing.get('acceptToVerifiedMs')) is int and timing['acceptToVerifiedMs'] == duration
         and type(timing.get('verifiedBytesPerSecond')) is int and timing['verifiedBytesPerSecond'] == FLASH_TIMING_BYTES * 1000 // duration,
         'Published Flash timing/rate must be calculated from the exact measured protocol interval')
    wire_bytes = flash_wire_bytes([row['size'] for row in expected])
    flash_peer(timing.get('android'), True, 'received', wire_bytes)
    flash_peer(timing.get('desktop'), True, 'sent', wire_bytes)
    native = timing['desktop'].get('native', {})
    need(type(native.get('readBytes')) is int and native['readBytes'] == FLASH_TIMING_BYTES,
         'The timing fixture must actually read and transmit every source byte')


def verify_home_share(directory, read):
    evidence = directory / 'screens/home54-evidence'
    capture = read(evidence / 'home-share-native-capture.json')
    need(all_true(capture, ('fixture', 'providerOnly', 'realGeckoPixels', 'hiddenWindowExcluded', 'peerOverlayExcluded'))
         and capture.get('visibleWindowSequence') == ['red', 'blue', 'red'], 'Actual selected Gecko pixels and excluded hidden/peer surfaces required')
    need(positive(capture.get('width')) and capture['width'] <= 640 and positive(capture.get('height')) and capture['height'] <= 960
         and type(capture.get('maxFrameBytes')) is int and capture['maxFrameBytes'] == 131072, 'Native Home capture bounds differ')
    permission = read(evidence / 'home-share-native-permission.json')
    need(all_true(permission, ('fixture', 'providerOnly', 'nativePanelPaused', 'realWindowFocusPaused', 'privateRevoked',
                               'lateCaptureRevoked', 'oldGrantNotRevived')), 'Home capture privacy/revocation tests incomplete')
    preview = read(evidence / 'home-share-native-preview-bounds.json')
    need(all_true(preview, ('fixture', 'providerOnly', 'actualJpegDecoded', 'lateDecodeRevoked', 'explicitPauseClearsPreview', 'privatePreviewRefused',
                            'negotiatedLargeJpegDecoded', 'legacyLargeJpegRefused', 'negotiatedPixelAreaBound'))
         and type(preview.get('rejectedInputs')) is int and preview['rejectedInputs'] == 10, 'Native peer preview bounds and late decode refusals required')
    rtc = read(evidence / 'flash-home-live.json')
    need(all_true(rtc, HOME_RTC_FLAGS) and rtc.get('physicalPhone') is False, 'Actual authenticated Android/desktop Home RTC evidence required')
    for side, color in (('android', [183, 28, 28]), ('desktop', [23, 71, 168])):
        value = rtc.get(side, {})
        need(positive(value.get('sent')) and positive(value.get('received')) and positive(value.get('maxFrame')) and value['maxFrame'] <= 16384
             and type(value.get('openChannels')) is int and value['openChannels'] == 1, 'Actual single-channel bounded Home frame transport required')
        pairs = value.get('direct', [])
        need(type(pairs) is list and pairs and all(type(pair) is dict and pair.get('local') in ('host', 'srflx', 'prflx')
                                                and pair.get('remote') in ('host', 'srflx', 'prflx') for pair in pairs), 'Home frames must use a direct, non-relay RTC path')
        peer = value.get('home', {}).get('peer', {})
        rgb = peer.get('rgb')
        need(peer.get('present') is True and type(rgb) is list and len(rgb) == 3
             and all(type(actual) is int and 0 <= actual <= 255 and abs(actual - wanted) <= 12 for actual, wanted in zip(rgb, color)),
             'Decoded actual peer pixels differ from the independently colored native pages')
    need(positive(rtc['desktop'].get('native', {}).get('homeFrames')), 'Real Electron WebContents capture count required')
    ended = rtc.get('desktopAfterPrivate', {})
    need(ended.get('running') is False and ended.get('home', {}).get('peer', {}).get('present') is False,
         'A private Android window must close the peer session and erase the remote preview')


def verify_port_and_downloads(directory, read):
    """Require the new isolated native surface, bounded capture and actual persisted SAF receipt actions."""
    evidence = directory / 'screens/home54-evidence'
    def exact_profile(value):
        return type(value) is dict and set(value) == set(HOME_PERFORMANCE) and all(
            value.get(key) == expected and type(value.get(key)) is type(expected) for key, expected in HOME_PERFORMANCE.items())
    for surface in ('files', 'port'):
        boundary = read(evidence / f'home59-surface-{surface}.json')
        need(all_true(boundary, ('fixture', 'actualNativeBridge', 'blocked', 'oneFacade')) and boundary.get('surface') == surface
             and boundary.get('home') is (surface == 'port') and boundary.get('nativePreview') is False,
             'Actual native Files/Port facades and cross-feature refusals required')
        need(exact_profile(boundary.get('performance')) if surface == 'port' else boundary.get('performance') is None,
             'Only Port may advertise the exact negotiated Home profile')
    viewer = read(evidence / 'home59-port-viewer.json')
    need(all_true(viewer, ('fixture', 'nativeFullscreenAndBack', 'viewerSwitchDoesNotGrantCapture', 'realPeerPixels')),
         'The real fullscreen viewer and My/Theirs controls must preserve independent owner capture consent')
    entry = read(evidence / 'home59-port-entry.json')
    need(all_true(entry, ('fixture', 'newIsolatedHomePort', 'tvAndHomeChoicesVisible'))
         and entry.get('physicalPhoneVerified') is False and entry.get('physicalTvVerified') is False,
         'The installed native Port must expose both TV and Home sharing without claiming physical acceptance')
    entry_tree = xml(evidence / 'home59-port-entry.xml')
    for tag in ('port_television', 'port_home_share'):
        controls = [node for node in entry_tree.iter('node') if node.get('package') == DEBUG_PACKAGE
                    and node.get('resource-id') == DEBUG_PACKAGE + ':id/' + tag and visible(node)]
        need(len(controls) == 1, 'Exactly one visible installed Port choice required: ' + tag)
    retired = read(evidence / 'home59-tv-retired-phone.json')
    need(all_true(retired, ('newIsolatedHomePort', 'portComponentsNonExported')),
         'New Home Port components must remain separate non-exported native capabilities')
    fast = read(evidence / 'home-share-native-performance.json')
    need(all_true(fast, ('fixture', 'providerOnly', 'realGeckoPixels', 'legacyBudgetRejected', 'displayOffCapturePaused'))
         and fast.get('physicalPhone') is False and exact_profile(fast.get('profile')),
         'Actual bounded negotiated Gecko capture, legacy refusal and display-off privacy required')
    need(type(fast.get('budgetBytes')) is int and fast['budgetBytes'] == 32768
         and type(fast.get('bytes')) is int and 12 <= fast['bytes'] <= 32768
         and all(positive(fast.get(key)) and fast[key] <= 1920 for key in ('width', 'height'))
         and type(fast.get('captureObservedMs')) is int and fast['captureObservedMs'] >= 0,
         'Measured native frame must fit the requested budget and exact negotiated dimensions; no speed threshold is assumed')
    completed = read(evidence / 'flash-desktop-to-android.json')
    downloads = read(evidence / 'flash-unified-downloads.json')
    need(all_true(downloads, ('fixture', 'nativeFileActionVerified', 'nativeFolderActionVerified')) and downloads.get('source') == 'Flash'
         and type(downloads.get('receivedDownloadCount')) is int and downloads['receivedDownloadCount'] == 3
         and completed.get('receivedFolderActionVerified') is True
         and type(completed.get('receivedDownloadCount')) is int and completed['receivedDownloadCount'] == 3,
         'Completed receive and unified native Downloads must expose the actual file and folder actions')
    files = downloads.get('verifiedFiles'); source = completed.get('verifiedFiles')
    need(type(files) is list and len(files) == 3 and type(source) is list, 'Three exact completed file records required')
    received, original, uris = {}, {}, set()
    for item in files:
        need(type(item) is dict and set(item) == {'name', 'size', 'sha256', 'uri'} and type(item.get('name')) is str
             and item['name'] in FLASH_DOWNLOAD_FILES and item['name'] not in received
             and type(item.get('size')) is int and item['size'] >= 0 and sha(item.get('sha256')) and type(item.get('uri')) is str,
             'A completed Downloads record must identify one exact fixture file')
        address = urllib.parse.urlparse(item['uri'])
        need(address.scheme == 'content' and address.netloc == 'black.mouse.home.test.flash.files'
             and not address.query and not address.fragment and not address.params
             and urllib.parse.unquote(address.path) == '/tree/receive/document/receive/' + item['name']
             and item['uri'] not in uris, 'The native action must resolve the actual approved fixture SAF document URI')
        uris.add(item['uri']); received[item['name']] = (item['size'], item['sha256'])
    for item in source:
        need(type(item) is dict, 'Exact source file inventory required')
        if item.get('directory') is True:
            continue
        need(type(item.get('path')) is str and item['path'] not in original and type(item.get('size')) is int and sha(item.get('sha256')),
             'Source file inventory contains an ambiguous record')
        original[item['path']] = (item['size'], item['sha256'])
    need(received == original == FLASH_DOWNLOAD_FILES, 'Downloads hashes and sizes must match independently known full source bytes')


def installed_dump(path, code):
    need(path.is_file() and path.stat().st_size <= 8 * 1024 * 1024, 'Missing actual package dump')
    text = path.read_text()
    need(re.search(r'Package \[' + re.escape(DEBUG_PACKAGE) + r'\]', text) is not None, 'Package dump does not identify the tested Home')
    versions = re.findall(r'^\s*versionCode=(\d+)(?:\s|$)', text, re.M)
    names = re.findall(r'^\s*versionName=(\S+)\s*$', text, re.M)
    uids = re.findall(r'^\s*(?:userId|appId)=(\d+)\s*$', text, re.M)
    need(versions == [str(code)] and names == [f'6.0.{code - 600}'] and len(uids) == 1 and int(uids[0]) > 0,
         'Actual installed package code/version/UID differs')
    return int(uids[0])


def verify_update(pin, directory, read):
    evidence = directory / 'screens/home54-evidence'
    fixture = read(directory / 'update-fixture.json')
    proof = read(directory / 'update-native-install.json')
    expected = read(evidence / 'update-expectation.json')
    need(fixture.get('schema') == 'mouse-home-update-fixture/v1' and fixture.get('fixture') is True
         and fixture.get('publicRelease') is False and fixture.get('applicationId') == DEBUG_PACKAGE
         and fixture.get('source') == pin['source'], 'Source-bound, debug-only updater fixture required')
    for name, code in (('baseline', 659), ('candidate', 660)):
        item = fixture.get(name, {})
        need(type(item) is dict and set(item) == {'versionCode', 'version', 'size', 'sha256', 'signerSha256'}
             and type(item.get('versionCode')) is int and item['versionCode'] == code and item.get('version') == f'6.0.{code - 600}'
             and positive(item.get('size')) and 1048576 < item['size'] < 536870912 and sha(item.get('sha256')) and sha(item.get('signerSha256')),
             'Exact bounded baseline/candidate APK identity required')
    baseline, candidate = fixture['baseline'], fixture['candidate']
    need(baseline['sha256'] == pin['debugApkSha256'] and candidate['sha256'] != baseline['sha256']
         and candidate['signerSha256'] == baseline['signerSha256'], 'Native updater must retain the actual baseline signing identity')
    need(proof.get('schema') == 'mouse-home-system-update/v1' and proof.get('fixture') is True
         and proof.get('publicRelease') is False and proof.get('physicalPhoneVerified') is False
         and proof.get('applicationId') == DEBUG_PACKAGE and proof.get('source') == pin['source']
         and proof.get('baseline') == baseline and proof.get('candidate') == candidate, 'Actual system-update receipt binding differs')
    need(type(proof.get('fromCode')) is int and proof['fromCode'] == 659 and type(proof.get('toCode')) is int and proof['toCode'] == 660
         and proof.get('fromVersion') == '6.0.59' and proof.get('toVersion') == '6.0.60', 'The isolated system installer must actually update658 to659')
    need(all_true(proof, UPDATE_FLAGS) and proof.get('installPermissionInitiallyGranted') is False
         and proof.get('unknownSourcesSettingsPackage') == 'com.android.settings' and proof.get('installerPackage') in INSTALLERS,
         'Settings download, owner source permission and actual system confirmation must all pass')
    need(positive(proof.get('processBefore')) and positive(proof.get('processAfter')) and proof['processBefore'] != proof['processAfter']
         and proof.get('installedApkSHA256') == candidate['sha256'] and type(proof.get('installedApkSize')) is int
         and proof['installedApkSize'] == candidate['size'], 'Replacement must change the actual process and install the exact verified APK')
    need(expected.get('schema') == 'mouse-home-update-expectation/v1' and expected.get('fixture') is True
         and expected.get('publicRelease') is False and expected.get('applicationId') == DEBUG_PACKAGE
         and type(expected.get('processBefore')) is int and expected['processBefore'] == proof['processBefore']
         and type(expected.get('fromCode')) is int and expected['fromCode'] == 659 and type(expected.get('toCode')) is int and expected['toCode'] == 660
         and expected.get('candidate') == candidate and expected.get('baseline') == {key: baseline[key] for key in ('sha256', 'size', 'signerSha256')},
         'The passed native preparation must bind the same process and exact packages')
    need(all_true(expected, ('actualSettingsCheck', 'actualSettingsDownload', 'verifiedReady', 'welcomeComplete'))
         and expected.get('installPermissionInitiallyGranted') is False, 'Actual initial Settings actions and ungranted install permission required')
    stop = read(directory / 'update-replaced-process.json')
    need(type(stop.get('processBefore')) is int and stop['processBefore'] == proof['processBefore'] and stop.get('oldProcessGone') is True
         and type(stop.get('pidofExitCode')) is int and stop['pidofExitCode'] in (0, 1)
         and isinstance(stop.get('pidofOutput'), str) and re.fullmatch(r'(?:[1-9][0-9]*(?: [1-9][0-9]*)*)?', stop['pidofOutput'])
         and str(proof['processBefore']) not in stop['pidofOutput'].split(), 'The installer must actually remove the old package process')
    need(installed_dump(directory / 'update-before-package.txt', 659) == installed_dump(directory / 'update-after-package.txt', 660),
         'The system update must retain the installed application UID')
    for name, tag in (('update-install-ready', 'update_install'), ('update-install-return-ready', 'update_install'),
                      ('update-restored-home', 'home_address'), ('update-restored-settings', 'update_check')):
        home_control(xml(directory / (name + '.xml')), tag)
    home_control(xml(evidence / 'update-available.xml'), 'update_download')
    home_control(xml(evidence / 'update-ready.xml'), 'update_install')
    for name, checked in (('update-unknown-sources-before', 'false'), ('update-unknown-sources-after', 'true')):
        installation_source_control(xml(directory / (name + '.xml')), expected.get('applicationLabel'), checked)
    tree = xml(directory / 'update-system-confirmation.xml')
    owner = proof['installerPackage']
    buttons = [node for node in tree.iter('node') if node.get('package') == owner and visible(node)
               and node.get('class') == 'android.widget.Button'
               and node.get('resource-id') in ('android:id/button1', 'com.android.packageinstaller:id/ok_button', 'com.google.android.packageinstaller:id/ok_button')
               and re.fullmatch(r'Install|Update|Установить|Обновить', node.get('text', ''), re.I)]
    texts = [node.get('text', '') for node in tree.iter('node') if node.get('package') == owner]
    need(len(buttons) == 1 and expected.get('applicationLabel') in texts and re.search(r'update|обнов', '\n'.join(texts), re.I),
         'Raw system installer must confirm an update to the exact Home application')
    restored = xml(directory / 'update-restored-home.xml')
    need(all(node.get('resource-id') != 'welcome_screen' for node in restored.iter('node')), 'Completed welcome must not return after update')
    settings = xml(directory / 'update-restored-settings.xml')
    need(any('6.0.60' in node.get('text', '') for node in settings.iter('node') if node.get('package') == DEBUG_PACKAGE), 'New version must be visible in actual Settings')
    feed = read(directory / 'update-feed.json')
    need(feed.get('schema') == 1 and type(feed.get('schema')) is int and feed.get('applicationId') == DEBUG_PACKAGE
         and feed.get('platform') == 'android' and feed.get('arch') == 'universal'
         and type(feed.get('minSdk')) is int and feed['minSdk'] == 26 and type(feed.get('targetSdk')) is int and feed['targetSdk'] == 35
         and feed.get('versionCode') == 660 and type(feed.get('versionCode')) is int and feed.get('version') == '6.0.60'
         and feed.get('size') == candidate['size'] and type(feed.get('size')) is int and feed.get('digest') == 'sha256:' + candidate['sha256']
         and feed.get('signerSha256') == candidate['signerSha256'], 'Actual loopback feed must bind the verified candidate')
    address = urllib.parse.urlsplit(feed.get('url', ''))
    need(address.scheme == 'http' and address.hostname == '127.0.0.1' and address.port is not None
         and 1 <= address.port <= 65535 and address.path == '/app-update-fixture.apk' and not address.query
         and not address.fragment and address.username is None, 'Upgrade fixture transport must stay on owned loopback')
    http = read(directory / 'update-http.json')
    need(http.get('loopbackOnly') is True and type(http.get('requests')) is list, 'Real loopback HTTP readback required')
    for path, size in (('/home-android.json', None), ('/app-update-fixture.apk', candidate['size'])):
        need(any(type(row) is dict and row.get('path') == path and row.get('complete') is True and positive(row.get('bytes'))
                 and (size is None or row['bytes'] == size) for row in http['requests']), 'Actual complete update feed/APK download required')
    verify_preserved_home(directory, expected, read)
    verify_policy(evidence, baseline, read)
    return candidate['sha256']


def verify_preserved_home(directory, expected, read):
    preserved = read(directory / 'update-preserved-home.json')
    actual = read(directory / 'update-restored-workspace.json')
    need(isinstance(expected.get('profile'), str) and re.fullmatch(r'(?:account-[0-9]+|guest-[a-f0-9-]{36})', expected['profile'])
         and preserved.get('profile') == expected['profile'] and all_true(preserved, PRESERVED_FLAGS), 'Actual account/guest profile preservation required')
    preferences = xml(directory / 'update-restored-preferences.xml')
    need(preferences.tag == 'map', 'Raw appearance preference map required')
    prefs = {}
    for node in preferences:
        name = node.get('name')
        need(name not in prefs, 'Duplicate raw preference key')
        if node.tag == 'string':
            prefs[name] = node.text or ''
        elif node.tag == 'boolean':
            prefs[name] = node.get('value') == 'true'
        else:
            prefs[name] = None
    need(prefs.get('profile') == expected['profile'] and prefs.get('welcomeComplete') is True, 'Raw preferences must retain profile and completed welcome')
    for key in ('theme', 'language', 'activeRoom', 'activeWindow', 'rooms', 'bookmarks'):
        need(preserved.get(key) == expected.get(key) == actual.get(key), 'Raw workspace lost preserved value: ' + key)
    need(expected.get('theme') == 'dark' and expected.get('language') == 'en' and prefs.get('theme') == 'dark' and prefs.get('language') == 'en'
         and preserved.get('welcomeComplete') is True, 'Visible fixture appearance/locale and welcome must survive')
    windows = actual.get('windows')
    need(type(windows) is list and len(windows) >= 2 and type(expected.get('windows')) is list and type(preserved.get('windows')) is list, 'Retained normal windows required')
    normalized = []
    for row in windows:
        need(type(row) is dict and all(key in row for key in ('id', 'roomId', 'url', 'desktopMode')), 'Malformed restored normal window')
        normalized.append({key: row[key] for key in ('id', 'roomId', 'url', 'desktopMode')})
    need(normalized == expected['windows'] == preserved['windows'], 'Raw restored windows differ from the pre-update workspace')
    need(type(actual.get('bookmarks')) is list and any(type(row) is dict and isinstance(row.get('url'), str)
         and row['url'].startswith('https://update-fixture.invalid/bookmark/') for row in actual['bookmarks']), 'Preserved fixture bookmark required')
    sentinel = expected.get('sentinel', {})
    need(sentinel.get('path') == 'files/updater58-preservation/sentinel.txt' and positive(sentinel.get('size')) and sha(sentinel.get('sha256'))
         and prefs.get('updateFixtureSentinel') == sentinel.get('preference')
         and preserved.get('sentinel') == {key: sentinel[key] for key in ('size', 'sha256')}, 'Independent persistent sentinel bytes must survive actual package replacement')


def verify_policy(evidence, baseline, read):
    feed = read(evidence / 'home-update-policy-feed.json')
    need(all_true(feed, ('fixture', 'productionSchemaAccepted', 'wrongSignerRefused', 'downgradeRefused', 'repositoryAndRedirectHostsBound'))
         and positive(feed.get('refusedInputs')) and feed['refusedInputs'] >= 24, 'Updater package/signer/version/host refusals incomplete')
    archive = read(evidence / 'home-update-policy-archive.json')
    need(all_true(archive, ('fixture', 'actualPackageArchive', 'wrongDigestRefused', 'archiveVersionMismatchRefused', 'archiveSignerMismatchRefused',
                            'sameVersionInstallRefused', 'hypotheticalPreviousIdentity')) and archive.get('actualSystemUpdate') is False
         and archive.get('actualInstalledPackage') == DEBUG_PACKAGE and type(archive.get('actualInstalledCode')) is int and archive['actualInstalledCode'] == 659
         and archive.get('bytes') == baseline['size'] and type(archive.get('bytes')) is int and archive.get('sha256') == baseline['sha256']
         and archive.get('actualSignerSha256') == baseline['signerSha256'], 'Actual baseline APK policy checks differ or falsely claim system update')
    stream = read(evidence / 'home-update-policy-stream.json')
    need(all_true(stream, ('fixture', 'oversizedObservedBytesRefused', 'foreignRedirectRefused', 'realSocketCancellation', 'cookiesAndAuthorizationAbsent', 'fileProviderConfined'))
         and positive(stream.get('realHttpRequests')) and stream['realHttpRequests'] >= 5
         and type(stream.get('verifiedBytes')) is int and stream['verifiedBytes'] == 262157 and stream.get('sha256') == POLICY_STREAM_SHA,
         'Actual bounded/cancellable credential-free updater HTTP and confined file sharing required')



# Independent TV controller reader. Source screenshots/JSON are exact-artifact pinned.
def verify_tv_port(directory, package):
    directory = Path(directory)
    need(package == DEBUG_PACKAGE, 'Exact native TV sender package required')

    def record(name):
        path = directory / (name + '.json')
        need(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= 128 * 1024,
             'Missing bounded native TV evidence: ' + name)
        def unique(items):
            result = {}
            for key, value in items:
                need(key not in result, 'Duplicate native TV evidence field')
                result[key] = value
            return result
        value = json.loads(path.read_text(), object_pairs_hook=unique)
        need(type(value) is dict and value.get('fixture') is True
             and value.get('physicalPhoneVerified') is False and value.get('physicalTvVerified') is False,
             'TV sender evidence must identify its actual fixture and physical limits')
        return value

    expected = {
        'home59-tv-retired-phone': {'oldPhoneServicesAbsent': True, 'oldPhonePermissionsAbsent': True, 'tvEntryVisible': True},
        'home59-tv-phone-control': {'realEncryptedSocket': True, 'localReceiverFixture': True, 'explicitUrlCommands': 1,
            'dpadOkReceived': True, 'phoneScreenOffDisconnect': True, 'wakeReconnectedWithoutNewApproval': True,
            'automaticPlaybackStopSent': False, 'pointerShownOnConnection': True,
            'touchpadSignedMotion': True, 'pointerClickReceived': True, 'pointerScrollReceived': True},
        'home59-tv-one-click': {'rememberedPairUsed': True, 'requestedUrlCount': 1,
            'oldPhoneQrRejected': True, 'disconnectStoppedOnlyControl': True},
    }
    for name, fields in expected.items():
        value = record(name)
        need(all(value.get(key) == wanted and type(value.get(key)) is type(wanted) for key, wanted in fields.items()),
             'Actual TV sender, no-replay or retired-control evidence differs: ' + name)
        tree = xml(directory / (name + '.xml'))
        nodes = list(tree.iter('node'))
        need(tree.tag == 'hierarchy' and any(node.get('package') == package for node in nodes),
             'Actual installed TV controller hierarchy required')
        need(any(node.get('package') == package and node.get('resource-id', '').split('/')[-1] == 'tv_port'
                 for node in nodes), 'Native TV Port screen is missing')
        raw = (directory / (name + '.xml')).read_text()
        need('mouse-tv://pair?' not in raw and 'PortAccessibility' not in raw and 'FOREGROUND_SERVICE_MEDIA_PROJECTION' not in raw,
             'TV evidence exposes pairing material or retired control')
        image = directory / (name + '.png')
        need(image.is_file() and not image.is_symlink() and 1000 < image.stat().st_size <= 16 * 1024 * 1024,
             'Actual bounded native TV screenshot required')
        data = image.read_bytes()
        need(data.startswith(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR')
             and data.endswith(b'\x00\x00\x00\x00IEND\xaeB`\x82'), 'Invalid TV screenshot')
        width, height = struct.unpack('>II', data[16:24])
        need(0 < width <= 16384 and 0 < height <= 16384, 'Invalid TV screenshot dimensions')
    return {'oldPhonePortRetired': True, 'tvSenderNativeFixtureVerified': True, 'physicalTvVerified': False}
