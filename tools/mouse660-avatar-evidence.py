#!/usr/bin/env python3
"""Read frozen avatar assets and actual Android UI receipts; never grant an entitlement."""
import hashlib
import json
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET
import zipfile

CATALOG_SHA256 = 'b9fbbf01d335213f2f4300936f292318fbc4bfe472ca527a695788e675f312fd'
COLLECTION = 'mouse-home-avatars-v1'
COMMON = 'mouse-m01-erik'
RARE = 'mouse-m10-lev'
TESTS = {'packagedCollectionIsTransparentVerifiedAndCannotGrantGuestRares',
         'nativeFirstChoiceSelectionSkipAndRestartPreserveSeparateHomes'}
CAPTURES = ('avatars-first-choice-light', 'avatars-rare-locked-dark')
NATIVE_FILES = {'avatar-instrumentation.txt', 'screens/home54-evidence/avatar-catalog.json',
                'screens/home54-evidence/avatar-native-choice.json'} | {
                    'screens/home54-evidence/' + name + '.' + ext for name in CAPTURES for ext in ('png', 'xml')}
SIGNED_CAPTURES = ('00c-signed-avatar-first', '00d-signed-avatar-selected',
                   '04a-signed-avatar-restored', '04b-signed-avatar-rare-locked', '04c-signed-avatar-unchanged')


def need(condition, message):
    if not condition:
        raise ValueError(message)


def catalog():
    raw = Path(__file__).with_name('mouse660-avatar-catalog.json').read_bytes()
    need(hashlib.sha256(raw).hexdigest() == CATALOG_SHA256, 'Reviewed canonical avatar catalog changed')
    return raw, json.loads(raw)


def verify_apk(apk):
    raw, manifest = catalog()
    root = 'assets/mouse-avatars/'
    expected = {root + 'manifest.json'} | {root + item['path'] for item in manifest['items']}
    with zipfile.ZipFile(apk) as bundle:
        entries = bundle.infolist()
        names = [item.filename for item in entries]
        need(len(names) == len(set(names)), 'Duplicate APK entries cannot identify canonical avatars')
        observed = {name for name in names if name.startswith(root) and not name.endswith('/')}
        need(observed == expected, 'Exactly the thirty reviewed avatar images and manifest are required in the APK')
        need(bundle.getinfo(root + 'manifest.json').file_size == len(raw)
             and bundle.read(root + 'manifest.json') == raw, 'Production APK avatar catalog differs from reviewed bytes')
        rows = []
        for item in manifest['items']:
            entry = bundle.getinfo(root + item['path'])
            need(0 < entry.file_size <= 512 * 1024 and not entry.flag_bits & 1, 'Unsafe canonical avatar APK member')
            image = bundle.read(entry)
            need(hashlib.sha256(image).hexdigest() == item['sha256'], 'Production APK canonical avatar image differs: ' + item['presetId'])
            need(image[:8] == b'\x89PNG\r\n\x1a\n' and image[12:16] == b'IHDR'
                 and struct.unpack('>II', image[16:24]) == (256, 256), 'Canonical avatar PNG dimensions differ')
            rows.append({'presetId': item['presetId'], 'sha256': item['sha256'], 'bytes': len(image)})
    return {'collection': COLLECTION, 'verifiedCount': 30, 'images': rows}


def capture(directory, name):
    image, tree = Path(directory) / (name + '.png'), Path(directory) / (name + '.xml')
    need(image.is_file() and not image.is_symlink() and 1000 < image.stat().st_size <= 20 * 1024 * 1024,
         'Actual avatar screenshot missing or oversized: ' + name)
    raw = image.read_bytes()
    need(raw[:8] == b'\x89PNG\r\n\x1a\n' and raw[12:16] == b'IHDR'
         and raw[-12:] == b'\x00\x00\x00\x00IEND\xaeB`\x82', 'Avatar PNG capture is incomplete: ' + name)
    width, height = struct.unpack('>II', raw[16:24])
    need(240 <= width <= 4096 and 400 <= height <= 8192, 'Avatar capture viewport differs')
    need(tree.is_file() and not tree.is_symlink() and 0 < tree.stat().st_size <= 8 * 1024 * 1024,
         'Actual avatar UI hierarchy missing: ' + name)
    return ET.fromstring(tree.read_bytes()), (width, height)


def node(tree, tag, package, *, enabled=None, checked=None):
    matches = [item for item in tree.iter('node') if item.get('package') == package
               and item.get('resource-id', '').split('/')[-1] == tag]
    need(len(matches) == 1, 'One exact avatar UI control required: ' + tag)
    item = matches[0]
    bounds = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', item.get('bounds', ''))
    need(bounds is not None, 'Avatar control bounds missing: ' + tag)
    x1, y1, x2, y2 = map(int, bounds.groups())
    need(x2 > x1 and y2 > y1, 'Avatar control is not visible: ' + tag)
    if enabled is not None:
        need(item.get('enabled') == str(enabled).lower(), 'Avatar enabled state differs: ' + tag)
    if checked is not None:
        # Compose RadioButton semantics export checkable/checked on android.view.View;
        # the actual selected card still has selected="false" in native UI XML.
        need(item.get('checkable') == 'true', 'Avatar checkable state differs: ' + tag)
        need(item.get('checked') == str(checked).lower(), 'Avatar checked state differs: ' + tag)
    return item


def verify_native(directory, read):
    directory = Path(directory)
    raw = (directory / 'avatar-instrumentation.txt').read_text()
    need(set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', raw)) == TESTS
         and set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: class=(\S+)\s*$', raw)) == {'black.mouse.home.HomeAvatarNativeTest'},
         'Exact installed Android avatar tests are required')
    evidence = directory / 'screens/home54-evidence'
    value = read(evidence / 'avatar-catalog.json')
    _, manifest = catalog()
    expected = {item['presetId']: item['sha256'] for item in manifest['items']}
    rows = value.get('images', [])
    need(value.get('collection') == COLLECTION and type(value.get('verifiedCount')) is int and value['verifiedCount'] == 30
         and type(rows) is list and len(rows) == 30 and len({row.get('presetId') for row in rows}) == 30
         and {row.get('presetId'): row.get('sha256') for row in rows} == expected
         and all(type(row.get('bytes')) is int and 0 < row['bytes'] <= 512 * 1024 for row in rows)
         and all(value.get(key) is True for key in ('transparentCorners', 'profileIsolation', 'guestRareRefused')),
         'Actual Android canonical catalog, guest rare refusal or isolation differs')
    choice = read(evidence / 'avatar-native-choice.json')
    keys = {'nativeSelection', 'nativeSkip', 'restartPreserved', 'separateGuestProfile',
            'rareGuestDisabled', 'incognitoAccountHidden', 'lightAndDark'}
    need(type(choice) is dict and set(choice) == keys and all(value is True for value in choice.values()),
         'Actual native avatar choice, skip, privacy and restart assertions required')
    first, _ = capture(evidence, CAPTURES[0])
    locked, _ = capture(evidence, CAPTURES[1])
    for tree in (first, locked):
        node(tree, 'avatar_picker', 'black.mouse.home.debug')
        node(tree, 'avatar_choose', 'black.mouse.home.debug', enabled=False)
    node(locked, 'avatar_' + RARE, 'black.mouse.home.debug', checked=True)
    need(any(item.get('text') == 'Sign in to one Mouse ID on two devices' for item in locked.iter('node')),
         'Native rare achievement explanation missing')
    return value


def verify_signed(directory, receipt):
    expected = {'avatarCollection': COLLECTION, 'avatarPresetId': COMMON,
                'avatarSha256': next(item['sha256'] for item in catalog()[1]['items'] if item['presetId'] == COMMON)}
    need(all(receipt.get(key) == value for key, value in expected.items())
         and all(receipt.get(key) is True for key in ('firstLaunchAvatarVisible', 'nativeAvatarSelected',
                    'avatarPreservedAfterProcessDeath', 'avatarRareDisabled', 'avatarCancelPreservesChoice', 'nativeDirectTvEntryVisible')),
         'Signed production avatar selection, process death, rare refusal and direct TV entry required')
    captures = {name: capture(directory, name)[0] for name in SIGNED_CAPTURES}
    package = 'black.mouse.home'
    first = captures['00c-signed-avatar-first']
    node(first, 'avatar_picker', package)
    node(first, 'avatar_choose', package, enabled=False)
    for name in ('00d-signed-avatar-selected', '04a-signed-avatar-restored', '04c-signed-avatar-unchanged'):
        node(captures[name], 'avatar_' + COMMON, package, checked=True)
        node(captures[name], 'avatar_choose', package, enabled=True)
    locked = captures['04b-signed-avatar-rare-locked']
    node(locked, 'avatar_' + RARE, package, checked=True)
    node(locked, 'avatar_choose', package, enabled=False)
    need(any(item.get('text') == 'Sign in to one Mouse ID on two devices' for item in locked.iter('node')),
         'Signed rare achievement explanation missing')
    entry, _ = capture(directory, '01a-signed-tv-entry')
    node(entry, 'tv_port', package, enabled=True)
    node(entry, 'tv_scan', package, enabled=True)
    need(not any(item.get('resource-id', '').split('/')[-1] in ('port_television', 'port_home_share') for item in entry.iter('node')), 'Removed Port choices must not be visible')
    return expected
