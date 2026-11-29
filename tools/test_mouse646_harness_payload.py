"""Synthetic rejection fixtures; these tests are never native release evidence."""
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import plistlib
import runpy
import stat
import struct
import tempfile
import unittest
import zipfile

P = runpy.run_path(str(Path(__file__).with_name('mouse646-harness-payload.py')))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def descriptor(raw):
    return {'bytes': len(raw), 'sha256': sha(raw)}


def asar(files, *, unpacked=None):
    entries, payload = {}, bytearray()
    for name, raw in files.items():
        entries[name] = {'size': len(raw), 'offset': str(len(payload)), 'integrity': {
            'algorithm': 'SHA256', 'hash': sha(raw), 'blockSize': 4194304,
            'blocks': [sha(raw[i:i + 4194304]) for i in range(0, len(raw), 4194304)] or [sha(b'')]}}
        payload.extend(raw)
    if unpacked is not None:
        entries['native.node'] = unpacked
    header = json.dumps({'files': entries}, separators=(',', ':')).encode()
    inner = struct.pack('<I', len(header)) + header
    inner += bytes((-len(inner)) % 4)
    return struct.pack('<III', 4, len(inner) + 4, len(inner)) + inner + payload, sha(header)


def signed_executable(info, resources, *, entitlements=b'<plist><dict/></plist>', code_byte=0):
    prefix = bytearray(4096)
    struct.pack_into('<8I', prefix, 0, 0xfeedfacf, 0x100000c, 0, 2, 1, 16, 0, 0)
    prefix[200] = code_byte
    identifier = b'synthetic.mouse.only\0'
    requirements = struct.pack('>III', 0xfade0c01, 12, 0)
    xml = struct.pack('>II', 0xfade7171, 8 + len(entitlements)) + entitlements
    der = struct.pack('>II', 0xfade7172, 10) + b'\x30\x00'
    cms = struct.pack('>II', 0xfade0b01, 8)
    hash_at = 96 + len(identifier) + 7 * 32

    def directory(code_hash):
        cd = bytearray(hash_at + 32)
        struct.pack_into('>9I', cd, 0, 0xfade0c02, len(cd), 0x20500, 0x10002,
                         hash_at, 96, 7, 1, 4096)
        cd[36:40] = bytes([32, 2, 0, 12])
        cd[96:96 + len(identifier)] = identifier
        values = {1: info, 2: requirements, 3: resources, 5: xml, 7: der}
        for slot, raw in values.items():
            cd[hash_at - slot * 32:hash_at - (slot - 1) * 32] = hashlib.sha256(raw).digest()
        cd[hash_at:] = code_hash
        return bytes(cd)

    def superblob(cd):
        children = [(0, cd), (2, requirements), (5, xml), (7, der), (0x10000, cms)]
        size = 12 + 8 * len(children)
        table, content = bytearray(), bytearray()
        for kind, raw in children:
            table.extend(struct.pack('>II', kind, size + len(content)))
            content.extend(raw)
        return struct.pack('>III', 0xfade0cc0, size + len(content), 5) + table + content + bytes(16)

    length = len(superblob(directory(bytes(32))))
    struct.pack_into('<4I', prefix, 32, 0x1d, 16, 4096, length)
    return bytes(prefix) + superblob(directory(hashlib.sha256(prefix).digest()))


def app_package(*, changed=False, production=b'const PRODUCT = 1;', native=b'signed native bytes',
                code_byte=0, entitlements=b'<plist><dict/></plist>', info_extra=None,
                extra_file=False, link=False, unpacked_change=False):
    fixtures = {name: (b'// synthetic reviewed CI correction ' if changed else b'// synthetic base CI ') + name.encode()
                for name in P['FIXTURES']}
    unpacked = {'size': 15, 'unpacked': True, 'integrity': {'algorithm': 'SHA256',
        'hash': sha(b'pre-sign bytes!'), 'blockSize': 4194304, 'blocks': [sha(b'pre-sign bytes!')]}}
    if unpacked_change:
        unpacked['size'] += 1
    raw_asar, header_hash = asar({**fixtures, 'production.cjs': production}, unpacked=unpacked)
    info_value = {'CFBundleIdentifier': 'synthetic.mouse.only',
                  'ElectronAsarIntegrity': {'Resources/app.asar': {'algorithm': 'SHA256', 'hash': header_hash}}}
    if info_extra:
        info_value.update(info_extra)
    info = plistlib.dumps(info_value)
    seal = plistlib.dumps({'files': {'Resources/app.asar': hashlib.sha1(raw_asar).digest()},
        'files2': {'Resources/app.asar': {'hash2': hashlib.sha256(raw_asar).digest()}},
        'rules': {'^version.plist$': True}, 'rules2': {'^Info.plist$': {'omit': True}}})
    entries = {P['ASAR']: raw_asar, P['INFO']: info, P['SEAL']: seal,
               P['EXECUTABLE']: signed_executable(info, seal, code_byte=code_byte, entitlements=entitlements),
               P['APP'] + 'Contents/Resources/app.asar.unpacked/native.node': native,
               P['APP'] + 'Contents/Resources/icon.icns': b'unchanged icon'}
    if extra_file:
        entries[P['APP'] + 'Contents/Resources/injected.cjs'] = b'not permitted'
    result = io.BytesIO()
    with zipfile.ZipFile(result, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        directories = set()
        for name in entries:
            parts = name.split('/')
            directories.update('/'.join(parts[:i]) + '/' for i in range(1, len(parts)))
        for name in sorted(directories):
            item = zipfile.ZipInfo(name); item.create_system = 3
            item.external_attr = (stat.S_IFDIR | 0o755) << 16
            z.writestr(item, b'')
        for name, raw in entries.items():
            item = zipfile.ZipInfo(name)
            item.create_system = 3
            item.external_attr = ((stat.S_IFLNK | 0o777) if link and name.endswith('icon.icns')
                                  else (stat.S_IFREG | (0o755 if name == P['EXECUTABLE'] else 0o644))) << 16
            z.writestr(item, b'../app.asar' if link and name.endswith('icon.icns') else raw)
    return result.getvalue(), fixtures


class CompletePayloadComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, old = app_package()
        cls.current, new = app_package(changed=True)
        cls.changes = {'desktop/' + name: {'before': descriptor(old[name]), 'after': descriptor(new[name])}
                       for name in P['FIXTURES']}

    def verify(self, package):
        return P['verify'](self.base, package, self.changes)

    def test_only_exact_two_fixtures_and_recomputed_seals_pass(self):
        result = self.verify(self.current)
        self.assertTrue(result['productionPayloadByteIdentical'])
        self.assertFalse(result['freshNativeAcceptance'])
        self.assertEqual(result['changedASAR'], sorted(P['FIXTURES']))
        self.assertEqual(result['rootExecutable']['changedSpecialSlotsAllowed'], [1, 3])

    def test_native_signed_bytes_remain_exact_even_when_pre_sign_asar_record_differs(self):
        self.verify(self.current)
        with self.assertRaisesRegex(ValueError, 'production resource'):
            self.verify(app_package(changed=True, native=b'rebuilt native code')[0])
        with self.assertRaisesRegex(ValueError, 'ASAR changes'):
            self.verify(app_package(changed=True, unpacked_change=True)[0])

    def test_product_source_added_resource_or_symlink_change_rejected(self):
        for kwargs in [{'production': b'const PRODUCT = 2;'}, {'extra_file': True}, {'link': True}]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.verify(app_package(changed=True, **kwargs)[0])

    def test_even_validly_rehashed_code_or_entitlement_change_rejected(self):
        for kwargs in [{'code_byte': 1}, {'entitlements': b'<plist><array/></plist>'}]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.verify(app_package(changed=True, **kwargs)[0])

    def test_product_info_plist_change_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Info.plist'):
            self.verify(app_package(changed=True, info_extra={'NSAppTransportSecurity': {'NSAllowsArbitraryLoads': True}})[0])

    def test_fixture_must_be_exact_reviewed_source_and_both_changes_present(self):
        changes = copy.deepcopy(self.changes)
        changes['desktop/' + P['FIXTURES'][0]]['after']['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'reviewed source'):
            P['verify'](self.base, self.current, changes)
        with self.assertRaisesRegex(ValueError, 'two exact CI'):
            self.verify(self.base)

    def test_asar_integrity_and_unbound_bytes_rejected(self):
        _, special = P['package_inventory'](self.base)
        raw = special[P['ASAR']]
        for changed in [raw + b'foreign', raw[:-1] + bytes([raw[-1] ^ 1])]:
            with self.assertRaises(ValueError):
                P['asar_inventory'](changed)

    def test_signature_hashes_and_padding_are_verified_not_ignored(self):
        _, special = P['package_inventory'](self.base)
        raw = special[P['EXECUTABLE']]
        for pos in (200, len(raw) - 1):
            changed = bytearray(raw); changed[pos] ^= 1
            with self.assertRaises(ValueError):
                P['signature'](bytes(changed), special[P['INFO']], special[P['SEAL']])

    def test_zip_duplicate_paths_and_escape_are_rejected(self):
        for name in [P['INFO'], '../escape']:
            output = io.BytesIO(self.base)
            with zipfile.ZipFile(output, 'a') as z:
                item = zipfile.ZipInfo(name); item.create_system = 3
                item.external_attr = (stat.S_IFREG | 0o644) << 16
                z.writestr(item, b'foreign')
            with self.assertRaises(ValueError):
                P['package_inventory'](output.getvalue())

    def test_complete_copied_dmg_inventory_requires_every_file_mode_and_link(self):
        for mutation in ('none', 'native', 'mode', 'symlink', 'extra'):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with zipfile.ZipFile(io.BytesIO(self.current)) as z:
                    for item in z.infolist():
                        path = root / item.filename
                        if item.is_dir():
                            path.mkdir(parents=True, exist_ok=True)
                        else:
                            path.write_bytes(z.read(item))
                        os.chmod(path, stat.S_IMODE(item.external_attr >> 16))
                app = root / P['APP']
                icon = app / 'Contents/Resources/icon.icns'
                if mutation == 'native':
                    (app / 'Contents/Resources/app.asar.unpacked/native.node').write_bytes(b'changed')
                elif mutation == 'mode':
                    icon.chmod(0o755)
                elif mutation == 'symlink':
                    icon.unlink(); icon.symlink_to('app.asar')
                elif mutation == 'extra':
                    (app / 'Contents/Resources/extra').write_text('foreign')
                if mutation == 'none':
                    result = P['verify_installed'](app, self.current)
                    self.assertFalse(result['freshNativeAcceptance'])
                    self.assertEqual(result['packageSHA256'], sha(self.current))
                else:
                    with self.assertRaises(ValueError):
                        P['verify_installed'](app, self.current)


if __name__ == '__main__':
    unittest.main()
