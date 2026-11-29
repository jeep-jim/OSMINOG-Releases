#!/usr/bin/env python3
"""Compare the complete Mac app; only two CI fixtures and derived seals may differ.

This is an additional rejection gate. It never replaces source/fresh native,
codesign, update, performance, public service or anonymous-download acceptance.
"""
import base64
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import plistlib
import stat
import struct
import zipfile

APP = 'Mouse Browser.app/'
ASAR = APP + 'Contents/Resources/app.asar'
INFO = APP + 'Contents/Info.plist'
SEAL = APP + 'Contents/_CodeSignature/CodeResources'
EXECUTABLE = APP + 'Contents/MacOS/Mouse Browser'
FIXTURES = ('mouse-637-features-smoke.cjs', 'mouse-645-account-smoke.cjs')
DERIVED = {ASAR, INFO, SEAL, EXECUTABLE}
MAX_PACKAGE = 512 * 1024**2


def need(value, message):
    if not value:
        raise ValueError('Mouse646 harness payload: ' + message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def relative(name):
    need(isinstance(name, str) and name and '\\' not in name and '\0' not in name,
         'invalid package path')
    parts = name.rstrip('/').split('/')
    need(all(part not in ('', '.', '..') for part in parts) and not name.startswith('/'),
         'escaping or noncanonical package path')
    return parts


def package_inventory(package):
    need(isinstance(package, bytes) and 0 < len(package) <= MAX_PACKAGE, 'invalid app ZIP size')
    result, special, total = {}, {}, 0
    with zipfile.ZipFile(io.BytesIO(package)) as archive:
        entries = archive.infolist()
        need(0 < len(entries) <= 20000, 'invalid app ZIP entry count')
        for item in entries:
            name = item.filename
            relative(name)
            need(name.startswith(APP) and name not in result and not item.flag_bits & 1,
                 'foreign, duplicate or encrypted ZIP member')
            mode = item.external_attr >> 16
            kind = stat.S_IFMT(mode)
            need(kind in (stat.S_IFDIR, stat.S_IFREG, stat.S_IFLNK), 'special ZIP entry')
            need(item.is_dir() == (kind == stat.S_IFDIR), 'ZIP entry type mismatch')
            need(0 <= item.file_size <= MAX_PACKAGE, 'oversized ZIP member')
            total += item.file_size
            need(total <= 1024**3, 'oversized expanded app')
            digest = hashlib.sha256()
            count = 0
            retained = bytearray() if name in DERIVED or kind == stat.S_IFLNK else None
            with archive.open(item) as stream:
                while block := stream.read(1024**2):
                    count += len(block)
                    need(count <= item.file_size, 'ZIP member grew')
                    digest.update(block)
                    if retained is not None:
                        retained.extend(block)
            need(count == item.file_size, 'truncated ZIP member')
            if kind == stat.S_IFDIR:
                need(count == 0, 'nonempty ZIP directory')
            if kind == stat.S_IFLNK:
                target = retained.decode('utf-8')
                need(target and not target.startswith('/') and '\\' not in target and '\0' not in target,
                     'unsafe app symlink')
                resolved = name.split('/')[:-1]
                for part in target.split('/'):
                    if part == '..':
                        need(len(resolved) > 1, 'app symlink escapes bundle')
                        resolved.pop()
                    elif part not in ('', '.'):
                        resolved.append(part)
                need(resolved[0] == APP[:-1], 'foreign app symlink')
            result[name] = {'kind': kind, 'mode': mode, 'bytes': count, 'sha256': digest.hexdigest()}
            if name in DERIVED:
                need(kind == stat.S_IFREG, 'derived payload is not a regular file')
                special[name] = bytes(retained)
    need(set(special) == DERIVED, 'missing exact app payload/seal files')
    return result, special


def installed_inventory(application):
    """Read the copied DMG app without following a file or directory symlink."""
    path = Path(application).absolute()
    need(path.name == APP[:-1] and stat.S_ISDIR(path.lstat().st_mode)
         and not path.is_symlink(), 'installed app root is not the owned real bundle')
    result, total = {}, 0
    root_fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)

    def directory(fd, prefix):
        nonlocal total
        info = os.fstat(fd)
        result[prefix] = {'kind': stat.S_IFDIR, 'mode': info.st_mode,
                          'bytes': 0, 'sha256': sha(b'')}
        with os.scandir(fd) as listing:
            entries = sorted(list(listing), key=lambda item: item.name)
        for entry in entries:
            need(len(relative(entry.name)) == 1, 'invalid installed app filename')
            name = prefix + entry.name
            info = os.stat(entry.name, dir_fd=fd, follow_symlinks=False)
            kind = stat.S_IFMT(info.st_mode)
            need(kind in (stat.S_IFDIR, stat.S_IFREG, stat.S_IFLNK), 'special installed app entry')
            if kind == stat.S_IFDIR:
                child = os.open(entry.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                try:
                    directory(child, name + '/')
                finally:
                    os.close(child)
                continue
            if kind == stat.S_IFLNK:
                raw = os.readlink(entry.name, dir_fd=fd).encode('utf-8')
                digest, size = sha(raw), len(raw)
            else:
                child = os.open(entry.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
                with os.fdopen(child, 'rb') as stream:
                    opened = os.fstat(stream.fileno())
                    need(stat.S_ISREG(opened.st_mode) and opened.st_mode == info.st_mode
                         and opened.st_ino == info.st_ino and 0 <= opened.st_size <= MAX_PACKAGE,
                         'installed file changed type/identity or is oversized')
                    hashed, size = hashlib.sha256(), 0
                    while block := stream.read(1024**2):
                        size += len(block)
                        need(size <= opened.st_size, 'installed file grew while hashing')
                        hashed.update(block)
                    need(size == opened.st_size, 'installed file changed length')
                    digest = hashed.hexdigest()
            total += size
            need(total <= 1024**3 and len(result) < 20000, 'oversized installed app inventory')
            result[name] = {'kind': kind, 'mode': info.st_mode, 'bytes': size, 'sha256': digest}
    try:
        directory(root_fd, APP)
    finally:
        os.close(root_fd)
    return result


def verify_installed(application, package):
    expected, _ = package_inventory(package)
    actual = installed_inventory(application)
    need(actual.keys() == expected.keys(), 'copied DMG / app ZIP path inventory differs')
    for name in expected:
        need(actual[name] == expected[name], 'copied DMG / app ZIP full bytes/type/mode differ: ' + name)
    return {'schema': 1, 'status': 'PASS', 'scope': 'copied-dmg-versus-complete-pinned-app-zip',
            'application': str(Path(application).absolute()), 'entries': len(actual),
            'packageSHA256': sha(package), 'executableSHA256': actual[EXECUTABLE]['sha256'],
            'inventory': [{'file': name, **actual[name]} for name in sorted(actual)],
            'freshNativeAcceptance': False}


def asar_inventory(raw):
    need(len(raw) >= 16, 'missing ASAR header')
    size_pickle, header_pickle, header_payload, json_size = struct.unpack_from('<IIII', raw)
    need(size_pickle == 4 and header_pickle == header_payload + 4
         and 0 < json_size <= 8 * 1024**2 and json_size + 4 <= header_payload,
         'invalid ASAR pickle')
    data_start = 8 + header_pickle
    need(16 + json_size <= data_start <= len(raw)
         and not any(raw[16 + json_size:data_start]), 'invalid ASAR header padding')
    header_raw = raw[16:16 + json_size]
    header = unique_json(header_raw)
    need(set(header) == {'files'} and isinstance(header['files'], dict), 'invalid ASAR root')
    result, ranges = {}, []

    def walk(files, parent=''):
        need(isinstance(files, dict), 'invalid ASAR directory')
        for leaf, value in files.items():
            need(len(relative(leaf)) == 1 and not leaf.endswith('/') and isinstance(value, dict),
                 'invalid ASAR entry')
            name = parent + leaf
            need(name not in result, 'duplicate ASAR path')
            if 'files' in value:
                need(set(value) == {'files'}, 'ASAR directory metadata changed')
                result[name] = {'kind': 'directory'}
                walk(value['files'], name + '/')
                continue
            need('link' not in value, 'ASAR links are not part of the accepted base')
            unpacked = value.get('unpacked') is True
            expected = {'size', 'integrity', 'unpacked' if unpacked else 'offset'}
            if 'executable' in value:
                need(value['executable'] is True and not unpacked, 'invalid executable attribute')
                expected.add('executable')
            need(set(value) == expected and type(value['size']) is int and value['size'] >= 0,
                 'invalid ASAR file attributes')
            integrity = value['integrity']
            need(isinstance(integrity, dict) and set(integrity) == {'algorithm', 'hash', 'blockSize', 'blocks'}
                 and integrity['algorithm'] == 'SHA256' and integrity['blockSize'] == 4194304,
                 'ASAR integrity model changed')
            if unpacked:
                # electron-builder records these bytes BEFORE signing .node.
                # The accepted base has different post-signing lengths/hashes.
                # Compare this entire record exactly AND the actual external
                # signed file exactly; do not reinterpret or exempt native code.
                result[name] = {'kind': 'unpacked', 'record': copy.deepcopy(value)}
                continue
            offset = value['offset']
            need(isinstance(offset, str) and offset.isdigit() and str(int(offset)) == offset,
                 'invalid ASAR offset')
            start, length = data_start + int(offset), value['size']
            need(data_start <= start <= start + length <= len(raw), 'ASAR file outside payload')
            content = raw[start:start + length]
            blocks = [sha(content[i:i + 4194304]) for i in range(0, length, 4194304)]
            if not blocks:
                blocks = [sha(b'')]
            need(integrity['hash'] == sha(content) and integrity['blocks'] == blocks,
                 'ASAR content/integrity mismatch: ' + name)
            if length:
                ranges.append((start, start + length))
            result[name] = {'kind': 'file', 'bytes': length, 'sha256': sha(content),
                            'executable': value.get('executable', False)}

    walk(header['files'])
    cursor = data_start
    for start, end in sorted(ranges):
        need(start == cursor, 'ASAR has overlapping or unbound payload bytes')
        cursor = end
    need(cursor == len(raw), 'ASAR trailing payload bytes')
    return result, sha(header_raw)


def verify_info(base, current, base_header, current_header):
    old, new = plistlib.loads(base), plistlib.loads(current)
    key = 'ElectronAsarIntegrity'
    for value, digest in [(old, base_header), (new, current_header)]:
        need(value.get(key) == {'Resources/app.asar': {'algorithm': 'SHA256', 'hash': digest}},
             'Info.plist does not bind the actual ASAR header')
    old.pop(key); new.pop(key)
    need(old == new, 'production Info.plist property changed')
    need(base.count(base_header.encode()) == current.count(current_header.encode()) == 1
         and current.replace(current_header.encode(), base_header.encode()) == base,
         'Info.plist changed beyond the exact ASAR integrity hash')


def verify_resource_seal(base, current, base_asar, current_asar):
    old, new = plistlib.loads(base), plistlib.loads(current)
    for value, raw in [(old, base_asar), (new, current_asar)]:
        need(set(value) == {'files', 'files2', 'rules', 'rules2'}, 'resource seal model changed')
        need(value['files'].get('Resources/app.asar') == hashlib.sha1(raw).digest()
             and value['files2'].get('Resources/app.asar') == {'hash2': hashlib.sha256(raw).digest()},
             'resource seal does not bind the actual ASAR bytes')
    old['files'].pop('Resources/app.asar'); new['files'].pop('Resources/app.asar')
    old['files2'].pop('Resources/app.asar'); new['files2'].pop('Resources/app.asar')
    need(old == new, 'resource seal changed beyond the two derived ASAR hashes')
    normalized = current
    for digest in (hashlib.sha1, hashlib.sha256):
        before = base64.b64encode(digest(base_asar).digest())
        after = base64.b64encode(digest(current_asar).digest())
        need(base.count(before) == current.count(after) == 1, 'ambiguous XML resource hash slot')
        normalized = normalized.replace(after, before)
    need(normalized == base, 'resource seal XML changed beyond the exact derived hash values')


def signature(raw, info, seal):
    need(raw[:4] == b'\xcf\xfa\xed\xfe' and len(raw) >= 32, 'expected thin arm64 Mach-O')
    cpu, ncmds, command_bytes = struct.unpack_from('<I8xII', raw, 4)
    need(cpu == 0x100000c and 0 < ncmds <= 128 and command_bytes <= len(raw) - 32,
         'invalid arm64 Mach-O header')
    at, locations = 32, []
    for _ in range(ncmds):
        command, size = struct.unpack_from('<II', raw, at)
        need(size >= 8 and size % 8 == 0 and at + size <= 32 + command_bytes,
             'invalid Mach-O load command')
        if command == 0x1d:
            need(size == 16, 'invalid LC_CODE_SIGNATURE')
            locations.append(struct.unpack_from('<II', raw, at + 8))
        at += size
    need(at == 32 + command_bytes and len(locations) == 1, 'missing/duplicate code signature')
    offset, size = locations[0]
    need(at <= offset and size >= 12 and offset + size == len(raw), 'unbound Mach-O signature extent')
    signed = raw[offset:]
    magic, length, count = struct.unpack_from('>III', signed)
    need(magic == 0xfade0cc0 and count == 5 and 12 + count * 8 <= length <= size
         and not any(signed[length:]), 'signature superblob/padding changed')
    children, ranges = {}, []
    for i in range(count):
        kind, child_at = struct.unpack_from('>II', signed, 12 + i * 8)
        need(kind not in children and 12 + count * 8 <= child_at <= length - 8,
             'duplicate/invalid signing child')
        child_magic, child_size = struct.unpack_from('>II', signed, child_at)
        need(8 <= child_size <= length - child_at, 'invalid signing child extent')
        children[kind] = (child_at, signed[child_at:child_at + child_size])
        ranges.append((child_at, child_at + child_size))
    need(set(children) == {0, 2, 5, 7, 0x10000}, 'signing requirements/entitlement/CMS slots changed')
    cursor = 12 + count * 8
    for begin, end in sorted(ranges):
        need(begin == cursor, 'signature overlap or unbound content')
        cursor = end
    need(cursor == length, 'signature trailing unbound content')
    cd_at, cd = children[0]
    need(len(cd) >= 96, 'truncated CodeDirectory')
    magic, cdlen, version, flags, hash_at, ident_at, specials, slots, code_limit = struct.unpack_from('>9I', cd)
    hash_size, hash_type, platform, page_power = cd[36:40]
    need(magic == 0xfade0c02 and cdlen == len(cd) and version == 0x20500 and flags == 0x10002
         and hash_size == 32 and hash_type == 2 and platform == 0 and page_power == 12
         and specials == 7 and code_limit == offset and slots == (offset + 4095) // 4096
         and 96 <= ident_at < hash_at - specials * 32 and hash_at + slots * 32 == len(cd),
         'CodeDirectory signing model changed')
    need(b'\0' in cd[ident_at:hash_at - specials * 32], 'unterminated signing identifier')
    for i in range(slots):
        need(cd[hash_at + i * 32:hash_at + (i + 1) * 32]
             == hashlib.sha256(raw[i * 4096:min((i + 1) * 4096, offset)]).digest(),
             'Mach-O code page hash mismatch')
    expected = {1: hashlib.sha256(info).digest(), 2: hashlib.sha256(children[2][1]).digest(),
                3: hashlib.sha256(seal).digest(), 4: bytes(32),
                5: hashlib.sha256(children[5][1]).digest(), 6: bytes(32),
                7: hashlib.sha256(children[7][1]).digest()}
    for slot, digest in expected.items():
        need(cd[hash_at - slot * 32:hash_at - (slot - 1) * 32] == digest,
             'invalid signing special slot: ' + str(slot))
    need(children[0x10000][1] == struct.pack('>II', 0xfade0b01, 8), 'nonempty CMS signing model')
    normalized = bytearray(signed)
    for slot in (1, 3):
        start = cd_at + hash_at - slot * 32
        normalized[start:start + 32] = bytes(32)
    return offset, bytes(normalized), {'codeBytes': offset, 'signatureBytes': size,
                                      'codePages': slots, 'changedSpecialSlotsAllowed': [1, 3]}


def verify(base_package, current_package, changed_files):
    old, old_special = package_inventory(base_package)
    new, new_special = package_inventory(current_package)
    need(old.keys() == new.keys(), 'complete app inventory changed')
    for name in old:
        need((old[name]['mode'], old[name]['kind']) == (new[name]['mode'], new[name]['kind']),
             'app entry permissions/type changed: ' + name)
        if name not in DERIVED:
            need(old[name] == new[name], 'production resource/framework/native bytes changed: ' + name)
    old_asar, old_header = asar_inventory(old_special[ASAR])
    new_asar, new_header = asar_inventory(new_special[ASAR])
    need(old_asar.keys() == new_asar.keys(), 'complete ASAR inventory changed')
    changes = {name for name in old_asar if old_asar[name] != new_asar[name]}
    need(changes == set(FIXTURES), 'ASAR changes are not the two exact CI fixtures')
    for name in FIXTURES:
        before, after = old_asar[name], new_asar[name]
        change = changed_files['desktop/' + name]
        need(before['kind'] == after['kind'] == 'file' and not before['executable'] and not after['executable'],
             'CI fixture became executable/unpacked')
        for row, key in [(before, 'before'), (after, 'after')]:
            need(row['sha256'] == change[key]['sha256'] and row['bytes'] == change[key]['bytes'],
                 'packaged CI fixture differs from the exact reviewed source blob: ' + name)
    verify_info(old_special[INFO], new_special[INFO], old_header, new_header)
    verify_resource_seal(old_special[SEAL], new_special[SEAL], old_special[ASAR], new_special[ASAR])
    offset, old_sig, code = signature(old_special[EXECUTABLE], old_special[INFO], old_special[SEAL])
    new_offset, new_sig, new_code = signature(new_special[EXECUTABLE], new_special[INFO], new_special[SEAL])
    need(offset == new_offset and old_special[EXECUTABLE][:offset] == new_special[EXECUTABLE][:offset]
         and old_sig == new_sig and code == new_code, 'executable code/load commands/signing model changed')
    inventory = [{'file': name, 'before': old[name], 'after': new[name]} for name in sorted(old)]
    semantic = [{'file': name, **old_asar[name]} for name in sorted(old_asar) if name not in FIXTURES]
    return {'schema': 1, 'status': 'PASS', 'scope': 'additional-mac-ci-harness-payload-proof',
            'basePackageSHA256': sha(base_package), 'actualPackageSHA256': sha(current_package),
            'completeAppEntries': len(old), 'completeASAREntries': len(old_asar),
            'appInventory': inventory, 'productionASARInventory': semantic,
            'changedASAR': sorted(changes), 'exactChangedSourceFiles': changed_files,
            'derivedMetadataPaths': sorted(DERIVED - {ASAR}), 'rootExecutable': code,
            'nativeModulesAndFrameworksByteIdentical': True,
            'productionPayloadByteIdentical': True, 'freshNativeAcceptance': False}
