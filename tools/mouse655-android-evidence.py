#!/usr/bin/env python3
"""Independent Home55 sharing and native installer evidence readers; no product execution."""
import re
import urllib.parse
import xml.etree.ElementTree as ET


DEBUG_PACKAGE = 'black.mouse.home.debug'
INSTALLERS = {'com.android.packageinstaller', 'com.google.android.packageinstaller',
              'com.android.permissioncontroller', 'com.google.android.permissioncontroller'}
HOME_RTC_FLAGS = {'fixture', 'nativeAndroidGecko', 'nativeDesktopWebContents', 'authenticatedDirectRtc',
                 'independentAcceptance', 'independentCaptureOptIn', 'verifiedBidirectionalPixels',
                 'independentOwnerStop', 'privateBoundaryClosedSession', 'privatePixelsExcluded', 'oldConsentNotRevived'}
UPDATE_FLAGS = {'prepUsesNoRestart', 'rawPrepPassed', 'actualSettingsCheck', 'actualSettingsDownload', 'verifiedReady',
                'unknownSourcesGrantedThroughUI', 'actualInstallButton', 'actualSystemConfirmation',
                'packageReplacedBySystemInstaller', 'uidPreserved', 'updatePreservesHome', 'actualSettingsUpdateVerified',
                'profilePreserved', 'windowsPreserved', 'bookmarksPreserved', 'themePreserved', 'languagePreserved',
                'welcomePreserved', 'sentinelPreserved', 'passed'}
PRESERVED_FLAGS = {'profilePreserved', 'windowsPreserved', 'bookmarksPreserved', 'themePreserved',
                   'languagePreserved', 'welcomePreserved', 'sentinelPreserved'}
POLICY_STREAM_SHA = '205da1f1f726ddc1613b7e4bc0f16ff01c05431174fc759c297d844304bc587d'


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
    need(all_true(preview, ('fixture', 'providerOnly', 'actualJpegDecoded', 'lateDecodeRevoked', 'explicitPauseClearsPreview', 'privatePreviewRefused'))
         and type(preview.get('rejectedInputs')) is int and preview['rejectedInputs'] == 9, 'Native peer preview bounds and late decode refusals required')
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
    for name, code in (('baseline', 655), ('candidate', 656)):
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
    need(type(proof.get('fromCode')) is int and proof['fromCode'] == 655 and type(proof.get('toCode')) is int and proof['toCode'] == 656
         and proof.get('fromVersion') == '6.0.55' and proof.get('toVersion') == '6.0.56', 'The isolated system installer must actually update655 to656')
    need(all_true(proof, UPDATE_FLAGS) and proof.get('installPermissionInitiallyGranted') is False
         and proof.get('unknownSourcesSettingsPackage') == 'com.android.settings' and proof.get('installerPackage') in INSTALLERS,
         'Settings download, owner source permission and actual system confirmation must all pass')
    need(positive(proof.get('processBefore')) and positive(proof.get('processAfter')) and proof['processBefore'] != proof['processAfter']
         and proof.get('installedApkSHA256') == candidate['sha256'] and type(proof.get('installedApkSize')) is int
         and proof['installedApkSize'] == candidate['size'], 'Replacement must change the actual process and install the exact verified APK')
    need(expected.get('schema') == 'mouse-home-update-expectation/v1' and expected.get('fixture') is True
         and expected.get('publicRelease') is False and expected.get('applicationId') == DEBUG_PACKAGE
         and type(expected.get('processBefore')) is int and expected['processBefore'] == proof['processBefore']
         and type(expected.get('fromCode')) is int and expected['fromCode'] == 655 and type(expected.get('toCode')) is int and expected['toCode'] == 656
         and expected.get('candidate') == candidate and expected.get('baseline') == {key: baseline[key] for key in ('sha256', 'size', 'signerSha256')},
         'The passed native preparation must bind the same process and exact packages')
    need(all_true(expected, ('actualSettingsCheck', 'actualSettingsDownload', 'verifiedReady', 'welcomeComplete'))
         and expected.get('installPermissionInitiallyGranted') is False, 'Actual initial Settings actions and ungranted install permission required')
    stop = read(directory / 'update-replaced-process.json')
    need(type(stop.get('processBefore')) is int and stop['processBefore'] == proof['processBefore'] and stop.get('oldProcessGone') is True
         and type(stop.get('pidofExitCode')) is int and stop['pidofExitCode'] in (0, 1)
         and isinstance(stop.get('pidofOutput'), str) and re.fullmatch(r'(?:[1-9][0-9]*(?: [1-9][0-9]*)*)?', stop['pidofOutput'])
         and str(proof['processBefore']) not in stop['pidofOutput'].split(), 'The installer must actually remove the old package process')
    need(installed_dump(directory / 'update-before-package.txt', 655) == installed_dump(directory / 'update-after-package.txt', 656),
         'The system update must retain the installed application UID')
    for name, tag in (('update-install-ready', 'update_install'), ('update-install-return-ready', 'update_install'),
                      ('update-restored-home', 'home_address'), ('update-restored-settings', 'update_check')):
        home_control(xml(directory / (name + '.xml')), tag)
    home_control(xml(evidence / 'update-available.xml'), 'update_download')
    home_control(xml(evidence / 'update-ready.xml'), 'update_install')
    for name, checked in (('update-unknown-sources-before', 'false'), ('update-unknown-sources-after', 'true')):
        tree = xml(directory / (name + '.xml'))
        switches = [node for node in tree.iter('node') if node.get('package') == 'com.android.settings' and visible(node)
                    and node.get('checkable') == 'true' and (node.get('class') in ('android.widget.Switch', 'android.widget.CompoundButton', 'android.widget.CheckBox')
                                                           or node.get('resource-id', '').endswith(':id/switch_widget'))]
        need(len(switches) == 1 and switches[0].get('checked') == checked, 'Raw Android Settings must show the actual source grant transition')
        texts = '\n'.join(node.get('text', '') for node in tree.iter('node') if node.get('package') == 'com.android.settings')
        need(re.search(r'Allow from this source|Разрешить.*источник', texts, re.I), 'Wrong system permission page')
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
    need(any('6.0.56' in node.get('text', '') for node in settings.iter('node') if node.get('package') == DEBUG_PACKAGE), 'New version must be visible in actual Settings')
    feed = read(directory / 'update-feed.json')
    need(feed.get('schema') == 1 and type(feed.get('schema')) is int and feed.get('applicationId') == DEBUG_PACKAGE
         and feed.get('platform') == 'android' and feed.get('arch') == 'universal'
         and type(feed.get('minSdk')) is int and feed['minSdk'] == 26 and type(feed.get('targetSdk')) is int and feed['targetSdk'] == 35
         and feed.get('versionCode') == 656 and type(feed.get('versionCode')) is int and feed.get('version') == '6.0.56'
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
    need(sentinel.get('path') == 'files/updater55-preservation/sentinel.txt' and positive(sentinel.get('size')) and sha(sentinel.get('sha256'))
         and prefs.get('updateFixtureSentinel') == sentinel.get('preference')
         and preserved.get('sentinel') == {key: sentinel[key] for key in ('size', 'sha256')}, 'Independent persistent sentinel bytes must survive actual package replacement')


def verify_policy(evidence, baseline, read):
    feed = read(evidence / 'home-update-policy-feed.json')
    need(all_true(feed, ('fixture', 'productionSchemaAccepted', 'wrongSignerRefused', 'downgradeRefused', 'repositoryAndRedirectHostsBound'))
         and positive(feed.get('refusedInputs')) and feed['refusedInputs'] >= 24, 'Updater package/signer/version/host refusals incomplete')
    archive = read(evidence / 'home-update-policy-archive.json')
    need(all_true(archive, ('fixture', 'actualPackageArchive', 'wrongDigestRefused', 'archiveVersionMismatchRefused', 'archiveSignerMismatchRefused',
                            'sameVersionInstallRefused', 'hypotheticalPreviousIdentity')) and archive.get('actualSystemUpdate') is False
         and archive.get('actualInstalledPackage') == DEBUG_PACKAGE and type(archive.get('actualInstalledCode')) is int and archive['actualInstalledCode'] == 655
         and archive.get('bytes') == baseline['size'] and type(archive.get('bytes')) is int and archive.get('sha256') == baseline['sha256']
         and archive.get('actualSignerSha256') == baseline['signerSha256'], 'Actual baseline APK policy checks differ or falsely claim system update')
    stream = read(evidence / 'home-update-policy-stream.json')
    need(all_true(stream, ('fixture', 'oversizedObservedBytesRefused', 'foreignRedirectRefused', 'realSocketCancellation', 'cookiesAndAuthorizationAbsent', 'fileProviderConfined'))
         and positive(stream.get('realHttpRequests')) and stream['realHttpRequests'] >= 5
         and type(stream.get('verifiedBytes')) is int and stream['verifiedBytes'] == 262157 and stream.get('sha256') == POLICY_STREAM_SHA,
         'Actual bounded/cancellable credential-free updater HTTP and confined file sharing required')
