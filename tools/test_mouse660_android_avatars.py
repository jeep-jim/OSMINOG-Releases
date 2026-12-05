"""Owned parser/ADB boundary fixtures only; no emulator, signing or public requests."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile
import zlib


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


V = load('mouse660-avatar-evidence')
M = load('mouse660-android-publish')


def png():
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 480, 800, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress((b'\0' + b'\x80\x80\x80' * 480) * 800)) + chunk(b'IEND', b''))


def hierarchy(tags, package='black.mouse.home.debug', disabled=(), checked=(), texts=()):
    root = ET.Element('hierarchy')
    for index, tag in enumerate(tags):
        ET.SubElement(root, 'node', {'package': package, 'resource-id': tag, 'class': 'android.view.View',
            'enabled': str(tag not in disabled).lower(), 'checkable': str(tag.startswith('avatar_mouse-')).lower(),
            'checked': str(tag in checked).lower(), 'selected': 'false',
            'bounds': f'[10,{100 + index * 30}][470,{(325 if tag == "avatar_grid" else 125) + index * 30}]'})
    for text in texts:
        ET.SubElement(root, 'node', {'package': package, 'text': text})
    return ET.tostring(root)


def native_fixture(directory):
    directory = Path(directory)
    evidence = directory / 'screens/home54-evidence'
    evidence.mkdir(parents=True, exist_ok=True)
    rows = [{'presetId': item['presetId'], 'sha256': item['sha256'], 'bytes': 12345} for item in V.catalog()[1]['items']]
    (evidence / 'avatar-catalog.json').write_text(json.dumps(dict(collection=V.COLLECTION, verifiedCount=30,
        images=rows, transparentCorners=True, profileIsolation=True, guestRareRefused=True)))
    (evidence / 'avatar-native-choice.json').write_text(json.dumps(dict.fromkeys(
        ('nativeSelection', 'nativeSkip', 'restartPreserved', 'separateGuestProfile', 'rareGuestDisabled', 'incognitoAccountHidden', 'lightAndDark'), True)))
    raw = ''.join('INSTRUMENTATION_STATUS: class=black.mouse.home.HomeAvatarNativeTest\nINSTRUMENTATION_STATUS: test=' + name + '\n'
                  for name in sorted(V.TESTS)) + 'OK (2 tests)\n'
    (directory / 'avatar-instrumentation.txt').write_text(raw)
    for name in V.CAPTURES:
        locked = name.endswith('dark')
        tags = ['avatar_picker', 'avatar_choose'] + (['avatar_' + V.RARE] if locked else [])
        (evidence / (name + '.xml')).write_bytes(hierarchy(tags, disabled=['avatar_choose'],
            checked=['avatar_' + V.RARE] if locked else [], texts=['Sign in to one Mouse ID on two devices'] if locked else []))
        (evidence / (name + '.png')).write_bytes(png())


class AvatarEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def test_real_apk_zip_reader_refuses_missing_altered_or_extra_avatar_bytes(self):
        # Replace only the reviewed asset-byte oracle; exercise real ZIP reading/hashing.
        image = bytearray(png()); image[16:24] = struct.pack('>II', 256, 256)
        image = bytes(image)
        manifest = copy.deepcopy(V.catalog()[1])
        for item in manifest['items']:
            item['sha256'] = hashlib.sha256(image).hexdigest()
        raw = json.dumps(manifest).encode()
        def archive(change=None):
            entries = {'assets/mouse-avatars/manifest.json': raw, **{'assets/mouse-avatars/' + item['path']: image for item in manifest['items']}}
            if change:
                change(entries)
            path = self.root / 'test.apk'
            with zipfile.ZipFile(path, 'w') as bundle:
                for name, data in entries.items():
                    bundle.writestr(name, data)
            return path
        with patch.object(V, 'catalog', return_value=(raw, manifest)):
            self.assertEqual(V.verify_apk(archive())['verifiedCount'], 30)
            target = 'assets/mouse-avatars/' + manifest['items'][0]['path']
            for change in (lambda entries: entries.pop(target), lambda entries: entries.update({target: image + b'changed'}),
                           lambda entries: entries.update({'assets/mouse-avatars/owner.png': image}),
                           lambda entries: entries.update({'assets/mouse-avatars/manifest.json': raw + b' '})):
                with self.assertRaises(ValueError):
                    V.verify_apk(archive(change))

    def test_native_avatar_receipt_needs_exact_tests_catalog_and_actual_locked_ui(self):
        native_fixture(self.root)
        V.verify_native(self.root, M.read_json)
        evidence = self.root / 'screens/home54-evidence'
        locked = evidence / 'avatars-rare-locked-dark.xml'
        original_locked = locked.read_bytes()
        for attributes in ({'checked': 'false', 'selected': 'true'}, {'checkable': 'false'},
                           {'checked': None}, {'checkable': None}):
            tree = ET.fromstring(original_locked)
            radio = next(node for node in tree.iter('node') if node.get('resource-id') == 'avatar_' + V.RARE)
            for key, value in attributes.items():
                if value is None:
                    radio.attrib.pop(key)
                else:
                    radio.set(key, value)
            locked.write_bytes(ET.tostring(tree))
            with self.assertRaisesRegex(ValueError, 'Avatar (checked|checkable) state differs'):
                V.verify_native(self.root, M.read_json)
        locked.write_bytes(original_locked)
        for name, mutation in (
            ('avatar-catalog.json', lambda value: value['images'][0].update(sha256='0' * 64)),
            ('avatar-catalog.json', lambda value: value['images'].pop()),
            ('avatar-native-choice.json', lambda value: value.update(restartPreserved=False))):
            original = (evidence / name).read_bytes()
            value = json.loads(original); mutation(value)
            (evidence / name).write_text(json.dumps(value))
            with self.assertRaises(ValueError):
                V.verify_native(self.root, M.read_json)
            (evidence / name).write_bytes(original)
        log = self.root / 'avatar-instrumentation.txt'
        log.write_text('OK (2 tests)\n')
        with self.assertRaisesRegex(ValueError, 'Exact installed'):
            V.verify_native(self.root, M.read_json)
        native_fixture(self.root)
        xml = evidence / 'avatars-rare-locked-dark.xml'
        xml.write_bytes(xml.read_bytes().replace(b'enabled="false"', b'enabled="true"'))
        with self.assertRaisesRegex(ValueError, 'enabled state'):
            V.verify_native(self.root, M.read_json)

    def test_signed_smoke_uses_real_picker_direct_tv_and_restored_profile(self):
        from test_mouse660_android_platform import make_platform_fixture, make_software_keyboard_fixture
        device = FakeDevice()
        meta = dict(sha256='a' * 64, size=1234, signerSha256=M.SIGNER)
        (self.root / 'signed').mkdir()
        preparation = []
        platform = M.platform_helper()
        def capture_platform(output, avd):
            self.assertEqual(preparation, ['responsive-boot'])
            self.assertEqual(output, self.root / 'signed')
            self.assertEqual(avd, 'mouse-home60-signed')
            # This fake adb boundary supplies a synthetic runtime record. The real
            # independent platform validator still checks its official metadata.
            make_platform_fixture(output, avd)
            value = platform.validate_platform(output, avd)
            preparation.append('platform-identity')
            return value
        def prepare_software_keyboard(output, avd):
            self.assertEqual(preparation, ['responsive-boot', 'platform-identity'])
            self.assertEqual(output, self.root / 'signed')
            self.assertEqual(avd, 'mouse-home60-signed')
            make_software_keyboard_fixture(output, avd)
            value = platform.validate_software_keyboard(output, avd)
            preparation.append('software-keyboard')
            return value
        def device_command(arguments, **kwargs):
            if arguments[:2] == ['adb', 'install']:
                self.assertEqual(preparation, ['responsive-boot', 'platform-identity', 'software-keyboard'])
                preparation.append('install')
            return device.run(arguments, **kwargs)
        with patch.object(M, 'verify_signed', return_value=meta), \
             patch.object(M, 'prepare_signed_emulator', side_effect=lambda output: preparation.append('responsive-boot')), \
             patch.object(M, 'platform_helper', return_value=SimpleNamespace(
                 capture_platform=capture_platform, prepare_software_keyboard=prepare_software_keyboard)), \
             patch.object(M, 'run', side_effect=device_command), patch.object(M, 'layout_helper', return_value=SimpleNamespace(reference_snapshot=lambda *args: None)), \
             patch.object(M.time, 'sleep'):
            M.signed_smoke({}, self.root, self.root)
        self.assertEqual(preparation, ['responsive-boot', 'platform-identity', 'software-keyboard', 'install'])
        receipt = M.read_json(self.root / 'signed/receipt.json')
        self.assertTrue(receipt['passed'])
        self.assertEqual(receipt['emulatorApi'], 36)
        V.verify_signed(self.root / 'signed', receipt)
        self.assertNotEqual(receipt['processIdBefore'], receipt['processIdAfter'])
        self.assertLess(device.clicks.index('avatar_choose'), device.clicks.index('home_quick_tv'))
        self.assertNotIn('port_television', device.clicks)
        self.assertIn('avatar_mouse-m10-lev', device.clicks)
        self.assertEqual(device.saved, V.COMMON)
        # A changed post-restart selection or an unlocked rare cannot be sealed.
        target = self.root / 'signed/04a-signed-avatar-restored.xml'
        original = target.read_bytes()
        for attributes in ({'checked': 'false', 'selected': 'true'}, {'checkable': 'false'}):
            tree = ET.fromstring(original)
            radio = next(node for node in tree.iter('node') if node.get('resource-id') == 'avatar_' + V.COMMON)
            self.assertEqual({key: radio.get(key) for key in ('checkable', 'checked', 'selected')},
                             {'checkable': 'true', 'checked': 'true', 'selected': 'false'})
            radio.attrib.update(attributes)
            target.write_bytes(ET.tostring(tree))
            with self.assertRaisesRegex(ValueError, 'Avatar (checked|checkable) state differs'):
                V.verify_signed(self.root / 'signed', receipt)
        target.write_bytes(original)
        receipt['avatarPreservedAfterProcessDeath'] = False
        with self.assertRaises(ValueError):
            V.verify_signed(self.root / 'signed', receipt)


class FakeDevice:
    """A deterministic adb boundary: app state changes only through tapped controls."""
    def __init__(self):
        self.state, self.saved, self.choice = 'welcome', None, None
        self.pid, self.stopped, self.scroll = 1001, False, False
        self.clicks = []
        self.mapping = {}

    def xml(self):
        options = {
            'welcome': ['welcome_screen', 'welcome_continue', 'welcome_language_en'],
            'home': ['home_address', 'home_burrow', 'home_grid', 'home_rooms_strip', 'home_private_toggle', 'home_quick_tv', 'home_menu'],
            'tv': ['tv_port', 'tv_scan'],
            'menu': ['home_rooms', 'home_windows', 'home_account'], 'rooms': ['room_fixture'],
            'windows': ['new_window'], 'account': ['profile_choose_mouse'],
        }
        tags = options.get(self.state)
        if self.state == 'picker':
            tags = ['avatar_picker', 'avatar_grid', 'avatar_choose', 'avatar_skip', 'avatar_' + V.COMMON]
            if self.scroll:
                tags.append('avatar_' + V.RARE)
        self.mapping = {112 + index * 30: tag for index, tag in enumerate(tags)}
        return hierarchy(tags, 'black.mouse.home', disabled=['avatar_choose'] if self.choice in (None, V.RARE) else [],
                         checked=['avatar_' + self.choice] if self.choice else [],
                         texts=['Sign in to one Mouse ID on two devices'] if self.choice == V.RARE else []).decode()

    def click(self, tag):
        self.clicks.append(tag)
        transitions = {'welcome_continue': 'picker', 'home_quick_tv': 'tv',
                       'home_menu': 'menu', 'home_rooms': 'rooms', 'home_windows': 'windows', 'new_window': 'home',
                       'home_account': 'account', 'profile_choose_mouse': 'picker', 'avatar_skip': 'home'}
        if tag == 'avatar_choose':
            assert self.choice == V.COMMON
            self.saved, self.state = self.choice, 'home'
        elif tag.startswith('avatar_mouse-'):
            self.choice = tag.removeprefix('avatar_')
        elif tag in transitions:
            self.state = transitions[tag]
            if self.state == 'picker':
                self.choice, self.scroll = self.saved, False

    def run(self, args, **kwargs):
        args = list(map(str, args))
        output, code = '', 0
        if args[:3] == ['adb', 'exec-out', 'screencap']:
            return SimpleNamespace(stdout=png(), returncode=0)
        if args[:3] == ['adb', 'shell', 'cat']:
            output = self.xml()
        elif args[:3] == ['adb', 'shell', 'dumpsys']:
            output = 'versionCode=660 versionName=6.0.60 flags=[ HAS_CODE ]'
        elif args[:4] == ['adb', 'shell', 'am', 'start']:
            self.stopped = False
            if self.saved:
                self.state = 'home'
            output = 'Status: ok'
        elif args[:4] == ['adb', 'shell', 'am', 'force-stop']:
            self.stopped = True; self.pid += 1
        elif args[:3] == ['adb', 'shell', 'pidof']:
            output, code = ('', 1) if self.stopped else (str(self.pid), 0)
        elif args[:4] == ['adb', 'shell', 'input', 'tap']:
            self.click(self.mapping[int(args[5])])
        elif args[:4] == ['adb', 'shell', 'input', 'swipe']:
            self.scroll = True
        elif args[:4] == ['adb', 'shell', 'input', 'keyevent']:
            self.state = 'home'
        return SimpleNamespace(stdout=output.encode(), returncode=code)


if __name__ == '__main__':
    unittest.main()
