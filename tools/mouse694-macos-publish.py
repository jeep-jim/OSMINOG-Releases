#!/usr/bin/env python3
# Preserve immutable Mac93 assets; require the reviewed source94 and fresh native proof.
# Unknown pins remain null in the NOT_READY template until a successful run is reviewed.
"""Publish the exact verified Mac94 candidate; Windows/Linux/Android remain unchanged."""
import argparse
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tempfile
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

SOURCE_REPO = 'jeep-jim/OSMINOG'
RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
VERSION = '6.0.94'
BRANCH = 'mouse/publish94-macos-regression'
WORKFLOW = '.github/workflows/publish-mouse694-macos.yml'
SOURCE_WORKFLOW = '.github/workflows/mouse-macos-ui94.yml'
SOURCE_BRANCH = 'mouse/regression94-tests'
PIN_PATH = 'tools/mouse694-macos-pin.json'
SOURCE = '9692fdcf08d1cf0d37d12f27b306713a404b4fc2'
SOURCE_EXECUTION = ('9692fdcf08d1cf0d37d12f27b306713a404b4fc2', 49475422956, 1)
SOURCE_WORKFLOW_SHA256 = '060928bbeabbb3215f67c80efa81a394d31519e75924b3e07fb3ebdb4aae3f3b'
KINDS = {
    'macos': {'platform': 'darwin', 'arch': 'arm64', 'runner': 'macos-26',
              'package': 'Mouse-Browser-6.0.94-mac-arm64.dmg',
              'manifest': 'mouse-build.json', 'candidate': 'mouse94-macos-arm64-candidate-' + str(SOURCE_EXECUTION[2]),
              'tag': 'quadro-macos-v6.0.94-arm64', 'feed': 'channels/mouse/macos-arm64.json',
              'previousVersion': '6.0.93', 'previousBlob': '112b81e23b32f4ad1efa42b172e4574dcf7802cc'},
}
COMMON_JOBS = {'public-readiness', 'identity-contracts'}
PLATFORM_JOBS = {'macos': {'mac-candidate'}}
PLATFORM_PROOFS = {'macos': ('macos', 'editor', 'public-readiness')}
JOB_NAMES = {'public-readiness': 'public-readiness', 'identity-contracts': 'identity-contracts', 'mac-candidate': 'mac-candidate'}
JOB_IDS = {'identity-contracts': 152305734533, 'mac-candidate': 152306167383, 'public-readiness': 152305734216}
PROOF_NAMES = {'macos': 'mouse94-macos-arm64-verification-',
               'editor': 'mouse94-editor-', 'public-readiness': 'mouse94-public-readiness-'}
ARTIFACT_JOBS = {'macos': 'mac-candidate', 'editor': 'mac-candidate', 'public-readiness': 'public-readiness'}
ARCHIVES = {'editor': (16850169508, 197604, 'c1df214c2dbf4a1fc24ca5223702972c10cf03b75d974d058804225d721ca6a0'),
 'macos': (16850174310, 4448469, 'd1e026897701e1c674abd04845107d1a5afa31c71b6ce7c3bf6aedb6791d62e8'),
 'macos-candidate': (16851690261,
                     370352616,
                     '659d7dc01b7063d273e5727e166648e1c9d32c4c0d40e836b9e4aa0e98e92516'),
 'public-readiness': (16850035011, 688, 'ecda41d0a4be584378550b3f6cf56c4d12b72ac688e19a2215de4e09af1e6648')}
CANDIDATE_FILES = {'Mouse-Browser-6.0.94-mac-arm64.dmg': {'sha256': '19ef33b071db4ed619b7cdfb45ad9eb752a8504ff16e7ca1abaf4502f8826a2e',
                                        'size': 185135427},
 'Mouse-Browser-6.0.94-mac-arm64.zip': {'sha256': 'dec1994b3c585b3a0be83237339053a39f19d6e7b61d37cbd9beaab70dc0fd3f',
                                        'size': 185213871},
 'SHA256SUMS': {'sha256': '3ad10ae48acace3168102523215631bb7dac1a6146627ae1d974d7756a245658', 'size': 202},
 'mouse-build.json': {'sha256': '6890820304420fa289354126f42012b0dff8af525a7c0ef1cd0e8698d83def28',
                      'size': 2538}}
REQUIRED_PROOF_MEMBERS = {
    'macos': {'room-swipe.json', 'website-compatibility.json', 'early-page-translation.json', 'upgrades/mac92/upgrade-acceptance.json', 'upgrades/mac92/mouse-637-update-button.json',
              'upgrades/mac92/mouse-637-upgrade.json', 'upgrades/account92/account694-upgrade.json',
              'upgrades/account92/account-upgrade92.json', 'upgrades/account92/account-upgrade94.json',
              'control/control-native.json', 'control/control-keychain.json',
              'room-capture/room-capture-native.json', 'room-capture/room-capture-install.json',
              'room-capture/room-capture-keychain.json', 'room-capture/room-capture-preview.png',
              'room-capture/room-capture-local.png', 'room-capture/relay-image-contract.json',
              'editor-transfer/editor-transfer-native.json', 'editor-transfer/editor-transfer-install.json',
              'editor-transfer/editor-transfer-before.png', 'editor-transfer/editor-transfer-preview.png',
              'editor-transfer/editor-transfer-pasted.png',
              'upgrades/mac93/upgrade-acceptance.json', 'upgrades/mac93/mouse-637-update-button.json',
              'upgrades/mac93/mouse-637-upgrade.json',
              'upgrades/mac91/upgrade-acceptance.json', 'upgrades/mac91/mouse-637-update-button.json',
              'upgrades/mac91/mouse-637-upgrade.json',
              'upgrades/mac90/upgrade-acceptance.json', 'upgrades/mac90/mouse-637-update-button.json',
              'upgrades/mac90/mouse-637-upgrade.json'},
    'editor': {'summary.json', 'capture64-dark-inline.png', 'capture64-dark-eyedropper.png',
               'capture64-dark-fragment.png', 'capture64-dark-copy.png', 'capture64-copied.png',
               'capture64-light-palette.png'},
    'public-readiness': {'mouse94-public-readiness.json'},
}
TV_FEED = 'platforms/android/mouse-tv/latest.json'
TV_FEED_BLOB = 'c3c8e6fd5a6e8ecd82cb2c8f09c83b0d35b977ea'
TV_DOWNLOAD = {'platform': 'androidTv', 'version': '1.0.1', 'filename': 'Mouse-TV-1.0.1-Android.apk',
               'url': '/downloads/Mouse-TV-1.0.1-Android.apk', 'size': 1471713,
               'sha256': '66e2fd71ff35bb66b7326b554471146fbcaaca8c6d9b3038cff43347f3277407'}
PROTECTED_FEEDS = ('channels/mouse/home-android.json', 'platforms/windows/mouse-x64/latest.json',
                   'platforms/linux/mouse-x64/latest.json', TV_FEED, 'registry.json')
WINDOWS_VERSION = '6.0.90'
WINDOWS_TAG = 'mouse-windows-v6.0.90-x64'
WINDOWS_FEED = 'platforms/windows/mouse-x64/latest.json'
WINDOWS_FEED_BLOB = '81469c1dea1d5362927ed3d0e71326ad1cc15dd9'
WINDOWS_PUBLISHER = 'd28af2844692957ba26c381554a3aac01a864563'
WINDOWS_PACKAGE = {'name': 'Mouse-Browser-6.0.90-Windows-x64.exe', 'size': 168417900, 'sha256': '3cd4d36e31e8eb30216460fca3d3603489251e8acf683ccdd9cbbccc29aca0ed'}
PROTECTED_BASELINE = {
    'channels/mouse/home-android.json': '5c32be7398e8d8d6dd360633aac2574a97bab6be',
    'platforms/linux/mouse-x64/latest.json': 'a2785eb072ab4e564d063e5618c2f5fb8c516da6',
    TV_FEED: TV_FEED_BLOB,
    'registry.json': '559af7cf5589dbbd7ef5d700341a93ac7e7caea8',
}

PREDECESSOR_TAG_COMMITS = {
    'quadro-macos-v6.0.52-arm64': '0b5b79a2ed3b13f65436ff9e4cf237cc9c8f86a9',
    'quadro-macos-v6.0.55-arm64': '7476ddc7c9acf39578350b5d309b11db2e7226bc',
    'mouse-windows-v6.0.46-x64': 'cf3af76e9a28964c4bcb31108c9b2dcd5ba405e1',
    'mouse-home-android-v6.0.55': '598e2d891e911ea960d1b4f8150f48eb10ef3dd6',
    'mouse-linux-v6.0.42-x64': '229f9e8b7900791c467345658169a31af697304b',
}
PREDECESSOR_TAG_COMMITS.update({
    'quadro-macos-v6.0.56-arm64': '142f7818529d37ce06d75cb6d41cf2ffbee9ea82',
    'mouse-windows-v6.0.56-x64': '4a2124bff14e0545bd1dd94a50027cc014919a80',
    'mouse-windows-v6.0.65-x64': 'ee09405e61a0d76772f59bffea05a055461134e0',
    'mouse-home-android-v6.0.57': '6b0fd3f8c773a4bd39579fd2de7438795cd55125',
})
PREDECESSOR_TAG_COMMITS.update({
    'quadro-macos-v6.0.58-arm64': 'c8c6f95c0f964ce9c238dc66b2b847318149fc72',
    'mouse-home-android-v6.0.58': '864fe5e7f3697d5b63f86b1e90f245e42e8aa77e',
})
PREDECESSOR_TAG_COMMITS.update({
    'quadro-macos-v6.0.59-arm64': '6418a5a1e74bcb2ffeb783bc2b72529911a193bb',
    'mouse-home-android-v6.0.59': '7c61d2a68a54ab7c30ea4f6c7db1bee206085533',
    'mouse-tv-android-v1.0.1': '03358fe88687aba09c3c391a99594c291b3969b5',
})
PREDECESSOR_TAG_COMMITS.update({
    'quadro-macos-v6.0.60-arm64': 'db5dc49ae4cc7cca84c8109702fac2ac6ef564e8',
    'mouse-home-android-v6.0.60': '3af094d1eb6e6a0fa9ac95f3a0e77f05c0da7f31',
    'mouse-home-android-v6.0.61': 'ff5f30195d96ef5d008f54cc8d6de92d7786f109',
})
PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.61-arm64'] = '4fbdea9fdb61c9da09893c5d7f7400a73f34f728'
PREDECESSOR_TAG_COMMITS['mouse-home-android-v6.0.62'] = 'e1f3613c64133f9075d34e835885e8cbea4e4a8b'
PREDECESSOR_TAG_COMMITS['mouse-home-android-v6.0.63'] = 'd0b10948253ce52c9c28c84bbf7078ddcd906bd0'
PREDECESSOR_TAG_COMMITS['mouse-home-android-v6.0.64'] = '5aa8212f94a3ddc18042784ea47257b403e663d1'
PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.62-arm64'] = 'dafae798d9ad8b4021e37cc05deda6b909a0dcad'
PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.63-arm64'] = '0fecb8bee2aaa06a6715673b5f5d9e71efa898c1'
PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.64-arm64'] = 'e7189de4f62763215ad0aa8458922505db39636a'
PREDECESSOR_TAG_COMMITS.update({
    'quadro-macos-v6.0.84-arm64': '19e0a865491c1713a72884c2ca110ca80c733fc2',
    'quadro-macos-v6.0.83-arm64': '596a0002061892abc99cdef2765f6737a0b3bdc3',
    'quadro-macos-v6.0.82-arm64': '440edc235eb1212993404d841ee7f801dcb28e6b',
    'quadro-macos-v6.0.81-arm64': '0c090d45a1f8464c347842a3a001c4fa74eaebf5',
    'quadro-macos-v6.0.80-arm64': 'fa202c4131d2048a6a3d24cf69c93a9e79d7255c',
    'quadro-macos-v6.0.79-arm64': '130561a4dc0070fad8d1101cda5d24ce339a8f07',
    'quadro-macos-v6.0.78-arm64': '8529a413cca11434cfa7d9eafcf3b931100ae7ea',
    'quadro-macos-v6.0.77-arm64': 'c568c8184a9be4860f45ea6ddea6251801d3c65a',
    'quadro-macos-v6.0.76-arm64': '4354953258399bd10894ef0425d5b5554e8c3ee1',
    'quadro-macos-v6.0.75-arm64': 'b93b5669367eea8fdc759e017d8f296b1953b3c2',
    'quadro-macos-v6.0.74-arm64': '16128fceee325a4f68521cc23d553523e3e4dc07',
    'quadro-macos-v6.0.73-arm64': '17a688348319f852fc7b0da82a53042fe2780bea',
    'quadro-macos-v6.0.72-arm64': '29740cdb3871b29c57fed97f90d6349bc2f2ca17',
    'quadro-macos-v6.0.71-arm64': '14847495e6dff34c2610783a25316c2fa7d1044a',
    'quadro-macos-v6.0.70-arm64': '04256aec0a9a3a8e91b6f7ae9256211f1906f38c',
    'quadro-macos-v6.0.69-arm64': 'b18bebda573e353deee5f42e6e207b0f63279813',
    'quadro-macos-v6.0.68-arm64': '09e8ae8a71cc547a9399f7cc1db3abe0d8449b85',
    'quadro-macos-v6.0.66-arm64': 'f5edde8b36b68a4cb113546eb11abb393c62ea19',
    'quadro-macos-v6.0.65-arm64': 'dffd837fe40929a03cee00facf19df9620278395',
    'mouse-home-android-v6.0.65': 'd75978250047c9a231f6f536c9f986d677e3df4c',
    'mouse-home-android-v6.0.66': '619166adfa7d0f8693d2e9fe54553d01d33d127b',
    'mouse-home-android-v6.0.67': 'd1c4ddf1a7ffe8d4fd50840c235f577fa5f21211',
    'mouse-home-android-v6.0.68': 'aa4db75cb1fea1c3fec2df40aea86d22f07448dd',
})


PREDECESSOR_TAG_COMMITS.update({
    'quadro-macos-v6.0.85-arm64': 'ba2b7851f470cc27ad062679a6bc044e993e1af3',
    'mouse-windows-v6.0.85-x64': 'f560ba529ac4e86242f1c2ad5f42734fe50256ea',
})


PREDECESSOR_TAG_COMMITS.update({
    'quadro-macos-v6.0.86-arm64': '92bbb9b9e80de8e959bfbd961d82ded90c176d7b',
    'mouse-windows-v6.0.86-x64': '22bbdadd398ae01e8010205cb5e485e33938db90',
})

PREDECESSOR_TAG_COMMITS.update({
    'quadro-macos-v6.0.87-arm64': '363d882e42477512e7314e0e4086099f58920780',
    'mouse-windows-v6.0.87-x64': '8425739940bf158715a8a1ee2aae586545ccbe22',
})

PREDECESSOR_TAG_COMMITS.update({
    'quadro-macos-v6.0.88-arm64': '5062c9281f7b46747026df21727ea4fe4113e518',
    'mouse-windows-v6.0.88-x64': '2ad5a4f863a9bbfad0b38971d0692181afbd5566',
})

PREDECESSOR_TAG_COMMITS.update({
    'quadro-macos-v6.0.89-arm64': 'fa877096fe2fae9da220429c34a1a8fdc52229c5',
    'mouse-windows-v6.0.89-x64': '1260d6926b09e9781c02072f4e0da7eec94063f1',
})


PREDECESSOR_TAG_COMMITS.update({
    'quadro-macos-v6.0.90-arm64': '3bcf6c1531eda1b5e603a48f63400d51d26e369a',
    'mouse-windows-v6.0.90-x64': 'd28af2844692957ba26c381554a3aac01a864563',
})


PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.91-arm64'] = '850aaeb0d1f3df9b4c75df92f2e9c7a453072b19'
PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.92-arm64'] = 'ae4ee86f80585cfcaa4fbb35cec4c36c99325b09'
PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.93-arm64'] = '99d4ef4ec50646962a35dd089d53adace3eb8f08'


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Expected ordinary file: ' + str(path))
    return {'size': path.stat().st_size, 'sha256': sha(path)}


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def read(path):
    def unique(pairs):
        record = dict(pairs)
        require(len(record) == len(pairs), 'Duplicate JSON field')
        return record
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique)


def exact_sha(value, length=64):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{' + str(length) + '}', value) is not None


def safe_name(name):
    require(isinstance(name, str) and name and '\\' not in name and '\x00' not in name,
            'Unsafe archive member')
    parts = name.split('/')
    require(not name.startswith('/') and all(part not in ('', '.', '..') and ':' not in part for part in parts),
            'Unsafe archive member: ' + name)
    return PurePosixPath(name)


def validate_file_pin(item):
    require(isinstance(item, dict) and set(item) == {'size', 'sha256'}
            and type(item['size']) is int and 0 < item['size'] <= 2 * 1024**3
            and exact_sha(item['sha256']), 'Exact bounded file identity required')


def validate_member_map(members):
    require(isinstance(members, dict) and 0 < len(members) <= 10000,
            'Complete bounded artifact member map required')
    require(len({name.casefold() for name in members if isinstance(name, str)}) == len(members),
            'Duplicate or invalid pinned archive member')
    total = 0
    for name, item in members.items():
        safe_name(name)
        require(isinstance(item, dict) and set(item) == {'size', 'sha256'}
                and type(item['size']) is int and 0 <= item['size'] <= 1024**3
                and exact_sha(item['sha256']), 'Exact bounded member identity required: ' + name)
        total += item['size']
    require(total <= 3 * 1024**3, 'Pinned expanded archive is oversized')


def verify_member_tree(directory, members):
    validate_member_map(members)
    directory = Path(directory)
    require(directory.is_dir() and not directory.is_symlink(), 'Ordinary extracted artifact directory required')
    observed = {}
    for path in directory.rglob('*'):
        require(not path.is_symlink(), 'Extracted artifact contains a symbolic link')
        if path.is_dir():
            continue
        name = path.relative_to(directory).as_posix()
        safe_name(name)
        observed[name] = identity(path)
    require(observed == members, 'Extracted artifact members or exact bytes differ')


def original_members(output, key, item):
    # Preserve the three small original archives for independent re-verification
    # in every downstream job. The four candidate files are pinned separately.
    archive = Path(output) / (key + '.zip')
    require(identity(archive) == {field: item[field] for field in ('size', 'sha256')},
            'Original source archive changed: ' + key)
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary) / 'original'
        extract(archive, directory)
        members = {path.relative_to(directory).as_posix(): identity(path)
                   for path in directory.rglob('*') if path.is_file()}
    validate_member_map(members)
    require(REQUIRED_PROOF_MEMBERS[key] <= members.keys(), 'Missing raw source data: ' + key)
    return members


def verify_source_archives(output, pin):
    output = Path(output)
    members = {}
    for key, item in pin['artifacts'].items():
        if key == 'macos-candidate':
            directory = output / 'candidates/macos'
            members[key] = pin['files']['macos']
        else:
            directory = output / 'proofs' / key
            members[key] = original_members(output, key, item)
        verify_member_tree(directory, members[key])
        if key == 'macos':
            verify_early_page_translation(directory / 'early-page-translation.json')
            verify_website_compatibility(directory / 'website-compatibility.json')
    return members


def verify_early_page_translation(proof):
    record = identity(proof)
    require(0 < record['size'] <= 16384, 'Bounded early page translation proof required')
    evidence = read(proof)
    # This is the owned held-resource fixture on the reviewed Electron runtime,
    # not a claim about a live translation provider or a physical user device.
    expected = {'schema': 1, 'passed': True, 'fixtureOnly': True,
                'electron': '44.5.0', 'chromium': '152.0.7977.130',
                'platform': 'darwin', 'arch': 'arm64', 'preloadErrors': [],
                'physicalUserDeviceVerified': False, 'automaticOffer': 'ko',
                'offerWhileLoading': True, 'noTranslationBeforeConsent': True,
                'nativeContextBeforeLoad': True, 'translatedWhileLoading': True,
                'isolatedWorld': 1492, 'preservedDrafts': True, 'restoredWhileLoading': True,
                'fullLoadEvents': 0, 'wrapperCalls': 0}
    require(isinstance(evidence, dict) and set(evidence) == set(expected) | {'documentReady', 'requestCount'}
            and all(type(evidence.get(key)) is type(value) and evidence[key] == value
                    for key, value in expected.items())
            and evidence['documentReady'] in ('loading', 'interactive')
            and type(evidence['requestCount']) is int and evidence['requestCount'] >= 2,
            'Early page translation proof lacks the reviewed runtime or before-load, consent and isolation facts')
    return record


def verify_website_compatibility(proof):
    record = identity(proof)
    require(0 < record['size'] <= 65536, 'Bounded website compatibility proof required')
    evidence = read(proof)
    expected = {'schema': 1, 'passed': True, 'fixtureOnly': False,
                'electron': '44.5.0', 'chromium': '152.0.7977.130',
                'platform': 'darwin', 'arch': 'arm64', 'physicalUserDeviceVerified': False}
    require(isinstance(evidence, dict) and set(evidence) == set(expected) | {'cases', 'whatsapp'}
            and all(type(evidence.get(key)) is type(value) and evidence[key] == value
                    for key, value in expected.items()), 'Reviewed native website compatibility runtime required')
    cases = evidence['cases']
    require(isinstance(cases, list) and len(cases) == 2 and all(isinstance(row, dict) for row in cases)
            and all(row.get('mode') in ('normal', 'private') for row in cases)
            and sorted(row.get('mode', '') for row in cases) == ['normal', 'private'],
            'Both normal and private native user agent cases required')
    agents = []
    for row in cases:
        facts = {'privateMode': row['mode'] == 'private', 'persistentSession': False, 'passed': True,
                 'navigationRetained': True, 'generatedPreload': True, 'preloadErrors': 0, 'preloadProgressBridge': True}
        require(all(type(row.get(key)) is type(value) and row[key] == value for key, value in facts.items()),
                'Native user agent or production preload checks are incomplete')
        ua, original = row.get('userAgent'), row.get('originalUserAgent')
        platform = re.match(r'^Mozilla/5\.0 (\([^)]*\))', ua) if isinstance(ua, str) else None
        old_platform = re.match(r'^Mozilla/5\.0 (\([^)]*\))', original) if isinstance(original, str) else None
        require(isinstance(ua, str) and 0 < len(ua) <= 2048 and 'Chrome/152.0.7977.130 ' in ua
                and not re.search(r'\b(?:Electron|Mouse(?:[- ]?Browser)?|osminog-desktop|OSMINOG-Preview|trader-os-desktop|Trader[ -]?OS)/', ua, re.I)
                and platform is not None and old_platform is not None and platform[1] == old_platform[1]
                and row.get('subrequestUserAgent') == ua, 'Native website user agent changed engine, platform or subrequest identity')
        agents.append(ua)
    require(agents[0] == agents[1], 'Normal and private native user agents differ')
    whatsapp = evidence['whatsapp']
    expected = {'attempted': True, 'authenticated': False, 'messagesSent': 0,
                'origin': 'https://web.whatsapp.com', 'browserBlocked': False}
    require(isinstance(whatsapp, dict)
            and all(type(whatsapp.get(key)) is type(value) and whatsapp[key] == value
                    for key, value in expected.items())
            and whatsapp.get('status') in ('login-screen', 'login-qr')
            and type(whatsapp.get('qrVisible')) is bool and type(whatsapp.get('phoneLoginVisible')) is bool
            and (whatsapp['qrVisible'] if whatsapp['status'] == 'login-qr' else whatsapp['phoneLoginVisible'])
            and whatsapp.get('userAgent') == agents[0] and 'error' not in whatsapp,
            'Fresh public WhatsApp login screen without a browser block is required; authenticated use is not claimed')
    return record


def verify_room_swipe(proof, pin):
    evidence = read(proof)
    expected = {'schema': 1, 'version': VERSION, 'source': pin['source'], 'runId': str(pin['run']),
                'attempt': str(pin['attempt']), 'marker': 'MOUSE_668_GESTURES_OK', 'panelMarker': 'MOUSE_694_PANEL_OK',
                'audioMarker': 'MOUSE_694_AUDIO_PERMISSION_OK', 'dialogueMarker': 'MOUSE_694_LOCAL_DIALOGUE_OK',
                'privateMarker': 'MOUSE_694_PRIVATE_OK', 'gridMarker': 'MOUSE_694_GRID_OK',
                'homeSwitchMarker': 'MOUSE_694_HOME_SWITCH_OK',
                'sessionConsentMarker': 'MOUSE_694_SESSION_CONSENT_OK',
                'chatGPTOnlyMarker': 'MOUSE_694_CHATGPT_ONLY_OK',
                'permissionsMarker': 'MOUSE_694_PERMISSIONS_OK',
                'shellFunctionsMarker': 'MOUSE_694_SHELL_FUNCTIONS_OK',
                'editorTransferMarker': 'MOUSE_694_EDITOR_TRANSFER_OK',
                'contextContinuityMarker': 'MOUSE_694_CONTEXT_CONTINUITY_OK',
                'permissionEditFixtureMarker': 'MOUSE_694_PERMISSION_EDIT_FIXTURE_OK',
                'permissionDialogResponses': 'fixture-supplied, cancel then apply; physical consent click not verified',
                'mascotMarker': 'MOUSE_694_MASCOT_OK',
                'packageSha256': pin['files']['macos'][KINDS['macos']['package']]['sha256'],
                'passed': True, 'physicalUserDeviceVerified': False}
    require(isinstance(evidence, dict) and all(type(evidence.get(key)) is type(value)
            and evidence[key] == value for key, value in expected.items()),
            'Missing native room swipe proof or different source, run or DMG')
    return identity(proof)


def verify_auxiliary_proofs(proofs, source_tree, pin):
    proofs, source_tree = Path(proofs), Path(source_tree)
    ui = proofs / 'editor'
    report = read(ui / 'summary.json')
    require(report.get('schema') == 'mouse64-capture-renderer/v1' and report.get('passed') is True
            and report.get('actualInstalledMac') is False and report.get('chromiumSandbox') is True
            and report.get('errors') == [] and report.get('source') == {
                'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])},
            'Screenshot editor evidence is incomplete or from another run')
    sources = ('desktop/mouse/capture.js', 'desktop/mouse/capture-core.js', 'desktop/mouse/capture-editor.css',
               'desktop/mouse/activity-feedback.js', 'tools/mouse664-capture-ui-check.cjs')
    require(report['sourceFiles'] == {key: sha(source_tree / key) for key in sources},
            'Editor source hashes differ')
    images = report['screenshots'] + report['files']
    expected = REQUIRED_PROOF_MEMBERS['editor'] - {'summary.json'}
    require(len(images) == len(expected) and {row['name'] for row in images} == expected,
            'Incomplete editor images')
    for row in images:
        require(identity(ui / row['name']) == {key: row[key] for key in ('size', 'sha256')},
                'Editor image bytes differ')
    tests = {row['name']: row for row in report['reports']}
    pixel = tests['original-pixel-eyedropper-and-favorites']['lens']
    require(pixel.get('smoothing') is False and pixel.get('hidden') is False and pixel['color'] == '#f4ca61'
            and tests['whole-copy-without-crop-excludes-overlays']['pngSha256'] == sha(ui / 'capture64-copied.png'),
            'Eyedropper or original pixel copy differs')
    public = proofs / 'public-readiness/mouse94-public-readiness.json'
    readiness = read(public)
    require(readiness.get('ready') is True and readiness.get('connectionRequestsRequired') is True
            and readiness.get('avatarPresetsRequired') is True and readiness.get('persistentDeviceSessionsRequired') is True
            and readiness.get('identity', {}).get('persistentDeviceSessionsReady') is True
            and type(readiness['identity'].get('persistentDeviceSessionsVersion')) is int
            and readiness['identity']['persistentDeviceSessionsVersion'] == 1, 'Complete live readiness proof required')
    return {'editor': identity(ui / 'summary.json'), 'publicReadiness': identity(public),
            'roomSwipe': verify_room_swipe(proofs / 'macos/room-swipe.json', pin)}


def scoped_kinds(pin):
    require(isinstance(pin.get('scope'), str) and pin['scope'] in KINDS,
            'Publication scope must be exactly macos')
    return {pin['scope']: KINDS[pin['scope']]}


def required_jobs(pin):
    scoped_kinds(pin)
    return COMMON_JOBS | PLATFORM_JOBS[pin['scope']]


def require_ready(pin):
    require(isinstance(pin, dict) and pin.get('template') is False and pin.get('readiness') == 'READY',
            'NOT_READY desktop94 template cannot prepare or publish')


def configure(path):
    pin = read(path)
    require_ready(pin)
    require(set(pin) == {'schema', 'version', 'scope', 'template', 'readiness', 'publicationMode', 'physicalPhoneVerified',
                        'fullAcceptance', 'source', 'workflow', 'workflowSha256', 'branch', 'run', 'attempt',
                        'jobs', 'artifacts', 'files', 'changes', 'protectedFeeds', 'windowsPublisher'},
            'Closed reviewed Mac94 pin required')
    require((pin['source'], pin['run'], pin['attempt']) == SOURCE_EXECUTION
            and pin['workflowSha256'] == SOURCE_WORKFLOW_SHA256, 'Only the reviewed successful Mac94 source is authorized')
    require(pin['windowsPublisher'] == WINDOWS_PUBLISHER and set(pin['protectedFeeds']) == set(PROTECTED_FEEDS)
            and all(exact_sha(v, 40) for v in pin['protectedFeeds'].values())
            and all(pin['protectedFeeds'][path] == blob for path, blob in PROTECTED_BASELINE.items())
            and pin['protectedFeeds'][WINDOWS_FEED] == WINDOWS_FEED_BLOB,
            'Exact protected feeds and published Windows90 identity required')
    require(pin.get('schema') == 1 and pin.get('version') == VERSION and pin.get('template') is False,
            'Unreviewed desktop94 template cannot publish')
    require(pin.get('publicationMode') == 'desktop-channels-and-website'
            and pin.get('physicalPhoneVerified') is False and pin.get('fullAcceptance') is False,
            'Publication scope must remain explicit and truthful')
    require(exact_sha(pin.get('source'), 40) and pin.get('workflow') == SOURCE_WORKFLOW
            and pin.get('branch') == SOURCE_BRANCH, 'Exact reviewed desktop source required')
    require(exact_sha(pin.get('workflowSha256')), 'Exact source workflow bytes required')
    require(all(type(pin.get(key)) is int and pin[key] > 0 for key in ('run', 'attempt')),
            'Exact source run and attempt required')
    kinds = scoped_kinds(pin)
    jobs = pin.get('jobs', {})
    require(isinstance(jobs, dict) and set(jobs) == required_jobs(pin), 'Every scoped desktop and retained native job is required')
    ids = []
    for key, job in jobs.items():
        expected_runner = 'macos-26' if key == 'mac-candidate' else 'ubuntu-24.04'
        require(set(job) == {'id', 'name', 'runner'} and type(job['id']) is int and job['id'] == JOB_IDS[key]
                and job['name'] == JOB_NAMES[key]
                and job['runner'] == expected_runner, 'Malformed native job pin: ' + key)
        ids.append(job['id'])
    require(len(set(ids)) == len(ids), 'Native jobs cannot reuse an identity')
    artifacts = pin.get('artifacts', {})
    expected = {pin['scope'] + '-candidate', *PLATFORM_PROOFS[pin['scope']]}
    require(isinstance(artifacts, dict) and set(artifacts) == expected, 'Exact candidate and all source evidence archives required')
    artifact_ids = []
    for key, item in artifacts.items():
        require(set(item) == {'id', 'name', 'job', 'size', 'sha256'} and type(item['id']) is int and item['id'] > 0,
                'Exact artifact ID required')
        validate_file_pin({k: item[k] for k in ('size', 'sha256')})
        kind = key.removesuffix('-candidate')
        expected_name = KINDS[kind]['candidate'] if key.endswith('-candidate') else PROOF_NAMES[key] + str(pin['attempt'])
        require(item['name'] == expected_name and item['job'] == ARTIFACT_JOBS[kind], 'Artifact purpose/job mismatch')
        require((item['id'], item['size'], item['sha256']) == ARCHIVES[key], 'Unreviewed archive: ' + key)
        artifact_ids.append(item['id'])
    require(len(set(artifact_ids)) == len(artifact_ids), 'Artifacts must be distinct')
    require(isinstance(pin.get('files'), dict) and set(pin['files']) == set(kinds), 'Scoped platform requires exact files')
    for kind, definition in kinds.items():
        names = {definition['package'], definition['manifest'], 'SHA256SUMS'}
        if kind == 'macos':
            names.add('Mouse-Browser-6.0.94-mac-arm64.zip')
        require(set(pin['files'][kind]) == names, 'Candidate member set differs: ' + kind)
        for item in pin['files'][kind].values():
            validate_file_pin(item)
        require(pin['files'][kind] == CANDIDATE_FILES,
                'Candidate ZIP member map differs from the reviewed package files')
    require(isinstance(pin.get('changes'), list) and 1 <= len(pin['changes']) <= 12
            and all(isinstance(value, str) and 0 < len(value) <= 600 for value in pin['changes']),
            'Reviewed release changes required')
    return pin


def api(endpoint, method='GET', data=None, missing=False):
    require(method in ('GET', 'POST', 'PATCH'), 'Historical release/asset deletion is forbidden')
    command = ['gh', 'api', endpoint, '--method', method]
    if data is not None:
        command += ['--input', '-']
    attempts = 3 if method == 'GET' else 1
    for attempt in range(attempts):
        result = subprocess.run(command, input=json.dumps(data) if data is not None else None,
                                text=True, capture_output=True, timeout=90)
        transient = result.returncode != 0 and re.search(r'\bHTTP (502|503|504)\b', result.stderr)
        if not transient or attempt == attempts - 1:
            break
        time.sleep(attempt + 1)
    if missing and result.returncode and 'HTTP 404' in result.stderr:
        return None
    require(result.returncode == 0, 'GitHub API request failed: ' + endpoint + ': ' + result.stderr[-1200:])
    return json.loads(result.stdout)


REQUIRED_NATIVE_STEPS = (
    'Native F12, inspect element and real website user agent',
    'Window 13 Home header and retained permissions',
    'Installed Control owner, fullscreen, live graphs and revocable viewer access',
    'Installed room capture, native layout and encrypted MCP image',
    'Verify additional published 93 to 94 profile replacement and Settings update',
    'Bind exact package bytes to all independently checked installed proofs',
)


def verify_handoff(job):
    for name in REQUIRED_NATIVE_STEPS:
        steps = [step for step in job.get('steps', []) if step.get('name') == name]
        require(len(steps) == 1 and steps[0].get('status') == 'completed'
                and steps[0].get('conclusion') == 'success',
                name + ' was missing, skipped, incomplete or failed')


def verify_source_tip(pin):
    require(pin.get('branch') == SOURCE_BRANCH and pin.get('source') == SOURCE,
            'Current source tip requires the reviewed branch and source pin')
    ref = api(f'repos/{SOURCE_REPO}/git/ref/heads/{SOURCE_BRANCH}')
    require(isinstance(ref, dict) and ref.get('ref') == 'refs/heads/' + SOURCE_BRANCH
            and isinstance(ref.get('object'), dict) and ref['object'].get('type') == 'commit'
            and ref['object'].get('sha') == pin['source'],
            'Source branch advanced or changed; review a successful run of the current tip before publication')
    return ref


def source_bound_write(pin, operation, *args, **kwargs):
    # Do not reuse a check from preparation or a previous asset upload. A second
    # chat may advance the source during this run; each remote write reads it again.
    verify_source_tip(pin)
    return operation(*args, **kwargs)


def source_provenance(pin):
    tip = verify_source_tip(pin)
    base = f'repos/{SOURCE_REPO}/actions'
    run = api(f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}')
    require(run['id'] == pin['run'] and run['run_attempt'] == pin['attempt'] and run['head_sha'] == pin['source']
            and run['head_branch'] == pin['branch'] and run['path'] == SOURCE_WORKFLOW
            and run['event'] == 'push'
            and run['repository']['full_name'] == SOURCE_REPO and run['head_repository']['full_name'] == SOURCE_REPO
            and run['status'] == 'completed' and run['conclusion'] == 'success',
            'Source run identity or lifecycle differs from the reviewed source')
    workflow = api(f'repos/{SOURCE_REPO}/contents/{SOURCE_WORKFLOW}?ref={pin["source"]}')
    require(workflow.get('type') == 'file' and workflow.get('encoding') == 'base64'
            and hashlib.sha256(base64.b64decode(''.join(workflow['content'].split()), validate=True)).hexdigest() == pin['workflowSha256'],
            'Source workflow bytes differ from the reviewed run')
    require(set(pin['jobs']) == required_jobs(pin), 'Scoped source gates are incomplete')
    result = {'scope': pin['scope'], 'sourceTip': tip, 'run': run, 'jobs': {}, 'artifacts': {}}
    for key, expected in pin['jobs'].items():
        job = api(f'{base}/jobs/{expected["id"]}')
        require(job['id'] == expected['id'] and job['name'] == expected['name'] and job['labels'] == [expected['runner']]
                and job['run_id'] == pin['run'] and job['run_attempt'] == pin['attempt'] and job['head_sha'] == pin['source']
                and job['status'] == 'completed' and job['conclusion'] == 'success', 'Native source job mismatch: ' + key)
        if key == 'mac-candidate':
            verify_handoff(job)
        result['jobs'][key] = job
    for key, expected in pin['artifacts'].items():
        item = api(f'{base}/artifacts/{expected["id"]}')
        verify_artifact_record(item, expected, run, result['jobs'][expected['job']])
        result['artifacts'][key] = item
    return result


def verify_artifact_record(item, expected, run, job):
    require(item['id'] == expected['id'] and item['name'] == expected['name'] and item['expired'] is False
            and item['size_in_bytes'] == expected['size'] and item['digest'] == 'sha256:' + expected['sha256'],
            'Artifact REST identity differs')
    binding = item['workflow_run']
    require(binding['id'] == run['id'] and binding['head_sha'] == run['head_sha']
            and binding['repository_id'] == run['repository']['id']
            and binding['head_repository_id'] == run['head_repository']['id'], 'Artifact source/repository differs')
    require(job['started_at'] <= item['created_at'] <= item['updated_at'] <= job['completed_at'],
            'Artifact was not created in its exact successful job')


def download_artifact(repo, item, output):
    output = Path(output)
    require(not output.exists(), 'Download destination already exists')
    with output.open('xb') as stream:
        subprocess.run(['gh', 'api', f'repos/{repo}/actions/artifacts/{item["id"]}/zip'],
                       stdout=stream, check=True, timeout=1200)
    require(identity(output) == {key: item[key] for key in ('size', 'sha256')}, 'Downloaded archive bytes differ')


def extract(archive, output, files=None):
    output = Path(output)
    require(not output.exists(), 'Extraction destination already exists')
    with zipfile.ZipFile(archive) as bundle:
        members = bundle.infolist()
        require(0 < len(members) <= 10000, 'Unexpected archive member count')
        names = [member.filename for member in members]
        require(len(set(names)) == len(names) and len({name.casefold() for name in names}) == len(names),
                'Duplicate archive member')
        total = 0
        for member in members:
            safe_name(member.filename.rstrip('/') if member.is_dir() else member.filename)
            require(not member.flag_bits & 1 and not stat.S_ISLNK(member.external_attr >> 16), 'Encrypted or linked archive member')
            require(stat.S_IFMT(member.external_attr >> 16) in (0, stat.S_IFREG, stat.S_IFDIR), 'Special archive member')
            require(member.file_size <= 1024**3, 'Oversized archive member')
            total += member.file_size
        require(total <= 3 * 1024**3, 'Oversized expanded archive')
        ordinary = [member for member in members if not member.is_dir()]
        if files is not None:
            require({member.filename for member in ordinary} == set(files), 'Candidate archive members differ')
        output.mkdir(parents=True)
        for member in ordinary:
            target = output.joinpath(*safe_name(member.filename).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(member) as source, target.open('xb') as destination:
                shutil.copyfileobj(source, destination, length=1024 * 1024)
            require(target.stat().st_size == member.file_size, 'Expanded size differs')
            if files is not None:
                require(identity(target) == files[member.filename], 'Candidate member hash differs: ' + member.filename)


def verify_checkout(source_tree, pin):
    source_tree = Path(source_tree).resolve()
    commit = subprocess.check_output(['git', '-C', str(source_tree), 'rev-parse', 'HEAD'], text=True).strip()
    require(commit == pin['source'], 'Verifier checkout is not exact pinned source')
    result = subprocess.run(['git', '-C', str(source_tree), 'diff', '--quiet', 'HEAD', '--',
                             'tools', 'desktop', 'shared/mouse-avatars', 'infra/mouse-services',
                             'services/mouse-identity', SOURCE_WORKFLOW], check=False)
    require(result.returncode == 0, 'Verifier source files have changed')
    return source_tree


def verify_candidate(kind, directory, pin):
    definition = KINDS[kind]
    directory = Path(directory)
    for name, expected in pin['files'][kind].items():
        require(identity(directory / name) == expected, 'Staged candidate changed: ' + name)
    metadata = read(directory / definition['manifest'])
    require(metadata.get('version') == VERSION and metadata.get('source') == pin['source']
            and str(metadata.get('runId')) == str(pin['run']) and str(metadata.get('runAttempt')) == str(pin['attempt'])
            and metadata.get('platform') == definition['platform'] and metadata.get('arch') == definition['arch'],
            'Candidate manifest source/version/platform differs')
    expected = {name: value['sha256'] for name, value in pin['files'][kind].items() if name.endswith(('.dmg', '.zip', '.exe'))}
    lines = (directory / 'SHA256SUMS').read_text(encoding='utf-8').splitlines()
    require(all(re.fullmatch(r'[0-9a-f]{64}  [^/\\]+', line) for line in lines), 'Checksum file format differs')
    actual = {line[66:]: line[:64] for line in lines}
    require(len(actual) == len(lines) and actual == expected, 'Source checksums differ from reviewed packages')
    return metadata


def reader_environment():
    return {name: value for name, value in os.environ.items()
            if not name.endswith(('_TOKEN', '_SECRET', '_PASSWORD'))}


def registration_diagnostics(proof):
    # The independent install reader already checks the actual running process,
    # workspace icons and helper hashes. Capture which application Launch
    # Services selected without claiming observation of the battery menu.
    observed = {}
    for mode in ('upgrade', 'update-button'):
        report = read(Path(proof) / 'upgrades/mac92' / ('mouse-637-' + mode + '.json'))
        registration = report['newRead']['result']['systemIcon']['registration']
        count = registration.get('helperRegistrations')
        before, after = registration.get('bundleSelectionBefore'), registration.get('bundleSelection')
        allowed = ('current', 'different', 'unresolved')
        require(type(count) is int and 0 <= count <= 4 and before in allowed and after in allowed
                and registration.get('iconFile') == 'MouseSystem-v88.icns',
                'Invalid Launch Services diagnostic for ' + mode)
        observed[mode] = {'helperRegistrations': count, 'bundleSelectionBefore': before, 'bundleSelection': after}
        print('MOUSE_694_ICON_REGISTRATION', mode, 'helpers', count, 'before', before, 'after', after)
        if count < 4 or after != 'current':
            print('::warning::Inspect the Launch Services selection and helper registrations for ' + mode)
    return observed


def native_stop_verify(source_tree, proof):
    # The full installed reader below already binds these raw facts to the
    # package, source and execution. Reuse its exact cancellation reader before
    # emitting an explicit guarantee; a stored summary boolean is not evidence.
    path = Path(source_tree) / 'tools/mouse694-room-capture-evidence.py'
    require(path.is_file() and not path.is_symlink(), 'Exact source native Stop reader required')
    spec = importlib.util.spec_from_file_location('mouse694_native_stop_evidence', path)
    require(spec is not None and spec.loader is not None, 'Source native Stop reader cannot be loaded')
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    checker = getattr(reader, 'verify_native_cancellation', None)
    require(callable(checker), 'Source native Stop cancellation reader required')
    raw = read(Path(proof) / 'room-capture/room-capture-native.json')
    native = raw.get('nativeInput') if isinstance(raw, dict) else None
    require(isinstance(native, dict), 'Raw native input proof required for Stop cancellation')
    checker(native.get('cancellation'))
    return True


def native_editor_verify(source_tree, proof, pin, execution=None):
    # Reuse the exact source's independent PNG reader. It verifies the freshly
    # edited pixels and exact paste/send bytes, not a stored success boolean.
    path = Path(source_tree) / 'tools/mouse694-room-capture-evidence.py'
    require(path.is_file() and not path.is_symlink(), 'Exact source native editor reader required')
    spec = importlib.util.spec_from_file_location('mouse694_native_editor_evidence', path)
    require(spec is not None and spec.loader is not None, 'Source native editor reader cannot be loaded')
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    checker = getattr(reader, 'verify_editor_transfer', None)
    require(callable(checker), 'Source native editor transfer reader required')
    source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
    installed = read(Path(proof) / 'upgrades/account92/account694-upgrade.json').get('installed94')
    require(isinstance(installed, dict), 'Verified installed editor package identity required')
    summary = checker(Path(proof) / 'editor-transfer', installed, source, execution or source)
    require(isinstance(summary, dict) and summary.get('nativeEditorTransferVerified') is True
            and summary.get('fixtureOnly') is True and summary.get('physicalUserDeviceVerified') is False,
            'Independent installed editor transfer verification required')
    return True


def installed_verify(source_tree, proof, package, pin, execution=None):
    source_tree, proof, package = map(lambda p: Path(p).resolve(), (source_tree, proof, package))
    args = [sys.executable, '-B', str(source_tree / 'tools/mouse694-install-acceptance.py'),
            '--verify-only', '--package', str(package), '--proof', str(proof), '--source-tree', str(source_tree),
            '--source', pin['source'], '--run', str(pin['run']), '--attempt', str(pin['attempt'])]
    if execution is not None:
        require(exact_sha(execution['sha'], 40) and execution['sha'] != pin['source'],
                'Fresh publisher identity cannot be the source')
        args += ['--execution-source', execution['sha'], '--execution-run', execution['runId'],
                 '--execution-attempt', execution['attempt']]
    # Use the reviewed source reader to re-check ZIP vs installed DMG, branding,
    # replacement, Settings update, signed-in cold launch and Keychain raw files.
    subprocess.run(args, check=True, timeout=600, env=reader_environment())
    return {'systemIcon': registration_diagnostics(proof),
            'nativeStopCancellationVerified': native_stop_verify(source_tree, proof),
            'nativeEditorTransferVerified': native_editor_verify(source_tree, proof, pin, execution),
            'updater': identity(proof / 'upgrades/mac92/upgrade-acceptance.json'),
            'previous93': identity(proof / 'upgrades/mac93/upgrade-acceptance.json'),
            'previous91': identity(proof / 'upgrades/mac91/upgrade-acceptance.json'),
            'previous90': identity(proof / 'upgrades/mac90/upgrade-acceptance.json'),
            'account': identity(proof / 'upgrades/account92/account694-upgrade.json'),
            'roomCapture': {'native': identity(proof / 'room-capture/room-capture-native.json'),
                            'install': identity(proof / 'room-capture/room-capture-install.json'),
                            'keychain': identity(proof / 'room-capture/room-capture-keychain.json'),
                            'relay': identity(proof / 'room-capture/relay-image-contract.json')},
            'editorTransfer': {name: identity(proof / 'editor-transfer' / ('editor-transfer-' + name + suffix))
                               for name, suffix in (('native', '.json'), ('install', '.json'),
                                                    ('before', '.png'), ('preview', '.png'), ('pasted', '.png'))},
            'control': {'native': identity(proof / 'control/control-native.json'),
                        'keychain': identity(proof / 'control/control-keychain.json')}}


def verify_prepared(output, source_tree, pin):
    require_ready(pin)
    output = Path(output)
    verify_checkout(source_tree, pin)
    require(read(output / 'reviewed-pin.json') == pin, 'Prepared reviewed pin differs')
    members = verify_source_archives(output, pin)
    manifest = verify_candidate('macos', output / 'candidates/macos', pin)
    package = output / 'candidates/macos' / KINDS['macos']['package']
    receipt = installed_verify(source_tree, output / 'proofs/macos', package, pin)
    auxiliary = verify_auxiliary_proofs(output / 'proofs', source_tree, pin)
    require(manifest.get('actualInstalled') is True and manifest.get('actual93Upgrade') is True and manifest.get('actual92Upgrade') is True and manifest.get('actual91Upgrade') is True and manifest.get('actual90Upgrade') is True
            and manifest.get('roomCaptureVerified') is True and manifest.get('relayImageContractVerified') is True
            and manifest.get('actualSignedIn92Upgrade') is True and manifest.get('notarized') is False
            and manifest.get('signing') == 'ad-hoc' and manifest.get('publicChannelDownloadVerified') is False
            and manifest.get('freshPublisherInstallVerified') is False
            and manifest.get('physicalUserDeviceVerified') is False, 'Candidate acceptance scope differs')
    require(verify_source_archives(output, pin) == members, 'Verification changed source proof bytes')
    return {'macos': receipt, 'auxiliary': auxiliary, 'members': members}


def prepare(output, source_tree, pin):
    require_ready(pin)
    output = Path(output)
    require(not output.exists(), 'Preparation output already exists')
    output.mkdir(parents=True)
    write(output / 'reviewed-pin.json', pin)
    verify_checkout(source_tree, pin)
    validate_previous_registry(registry_state(), pin)
    provenance = source_provenance(pin)
    write(output / 'source-provenance.json', provenance)
    for key, expected in pin['artifacts'].items():
        archive = output / (key + '.zip')
        download_artifact(SOURCE_REPO, expected, archive)
        if key.endswith('-candidate'):
            kind = key.removesuffix('-candidate')
            destination, files = output / 'candidates' / kind, pin['files'][kind]
        else:
            destination, files = output / 'proofs' / key, None
        extract(archive, destination, files)
        if key.endswith('-candidate'):
            archive.unlink()
    result = verify_prepared(output, source_tree, pin)
    subprocess.run([sys.executable, '-B', str(Path(source_tree) / 'infra/mouse-services/public-probe.py'),
                    '--output', str(output / 'public-services.json'), '--require-ready', '--require-connections', '--require-avatars', '--require-persistent-device-sessions', '--attempts', '3'], check=True, timeout=300, env=reader_environment())
    write(output / 'prepared.json', {'pass': True, 'scope': pin['scope'], 'source': pin['source'], 'sourceRun': pin['run'],
                                   'sourceAttempt': pin['attempt'], 'nativeSummaries': result})


def publisher_identity():
    publisher = os.environ.get('GITHUB_SHA', '')
    require(os.environ.get('GITHUB_REPOSITORY') == RELEASE_REPO and exact_sha(publisher, 40)
            and os.environ.get('GITHUB_REF') == 'refs/heads/' + BRANCH
            and os.environ.get('GITHUB_WORKFLOW_REF') == RELEASE_REPO + '/' + WORKFLOW + '@refs/heads/' + BRANCH
            and os.environ.get('GITHUB_EVENT_NAME') == 'push', 'Unexpected publisher context')
    return publisher


def release_snapshot(tag, expected_commit=None):
    item = api(f'repos/{RELEASE_REPO}/releases/tags/{tag}')
    require(item.get('draft') is False and item.get('tag_name') == tag, 'Published predecessor missing')
    tag_ref = api(f'repos/{RELEASE_REPO}/git/ref/tags/{tag}')
    # Older Windows46/Linux42 release metadata names main; the immutable tag
    # objects are pinned independently from their historical target label.
    validate_release_tag(tag_ref, tag, expected_commit or PREDECESSOR_TAG_COMMITS[tag])
    fields = ('id', 'tag_name', 'target_commitish', 'name', 'body', 'draft', 'prerelease', 'published_at')
    asset_fields = ('id', 'name', 'size', 'digest', 'state', 'browser_download_url', 'created_at', 'updated_at')
    return {**{key: item.get(key) for key in fields}, 'tagObject': tag_ref['object'],
            'assets': sorted([{key: value.get(key) for key in asset_fields} for value in item['assets']], key=lambda value: value['name'])}


def registry_state():
    base = f'repos/{RELEASE_REPO}'
    ref = api(f'{base}/git/ref/heads/main')
    require(ref['ref'] == 'refs/heads/main' and ref['object']['type'] == 'commit', 'Expected main branch')
    commit = ref['object']['sha']
    record = api(f'{base}/git/commits/{commit}')
    require(record.get('sha') == commit and exact_sha(record.get('tree', {}).get('sha'), 40), 'Exact main commit tree required')
    tree = api(f'{base}/git/trees/{record["tree"]["sha"]}?recursive=1')
    require(tree.get('sha') == record['tree']['sha'] and tree.get('truncated') is False, 'Complete canonical release tree required')
    blobs = {item['path']: item['sha'] for item in tree['tree'] if item['type'] == 'blob'}
    leaves = {item['path']: [item['mode'], item['type'], item['sha']] for item in tree['tree'] if item['type'] != 'tree'}
    require(all(path in blobs for path in PROTECTED_FEEDS), 'Protected feeds missing')
    return {'commit': commit, 'tree': tree['sha'], 'blobs': blobs, 'leaves': leaves}


def validate_previous_registry(state, pin):
    for definition in scoped_kinds(pin).values():
        require(state['blobs'].get(definition['feed']) == definition['previousBlob'],
                'Official predecessor feed changed; review the current channel before publishing')
    require(all(state['blobs'].get(name) == blob for name, blob in pin['protectedFeeds'].items()),
            'Reviewed Windows, Android, Linux, TV or registry baseline changed')
    path = WINDOWS_FEED
    feed = api(f'repos/{RELEASE_REPO}/contents/{path}?ref={state["commit"]}')
    require(feed['sha'] == pin['protectedFeeds'][path] and feed['encoding'] == 'base64',
            'Published Windows90 feed identity changed')
    raw = base64.b64decode(''.join(feed['content'].split()), validate=True)
    require(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == feed['sha'],
            'Preserved Windows90 feed bytes differ')
    win = json.loads(raw)
    require_preserved_windows(win, pin)
    release = release_snapshot(WINDOWS_TAG, pin['windowsPublisher'])
    linked = [a for a in release['assets'] if a['browser_download_url'] == win['url']]
    require(len(linked) == 1 and linked[0]['size'] == win['size'] and linked[0]['digest'] == win['digest']
            and linked[0]['state'] == 'uploaded', 'Windows90 release asset and feed differ')


def require_preserved_windows(feed, pin):
    expected_url = f'https://github.com/{RELEASE_REPO}/releases/download/{WINDOWS_TAG}/{WINDOWS_PACKAGE["name"]}'
    require(pin.get('windowsPublisher') == WINDOWS_PUBLISHER
            and feed.get('publisher') == WINDOWS_PUBLISHER and feed.get('version') == WINDOWS_VERSION
            and feed.get('platform') == 'win32' and feed.get('arch') == 'x64'
            and feed.get('freshPublisherInstallVerified') is True and feed.get('url') == expected_url
            and feed.get('size') == WINDOWS_PACKAGE['size']
            and feed.get('digest') == 'sha256:' + WINDOWS_PACKAGE['sha256'],
            'Published Windows90 feed, release identity or package bytes changed')


def predecessor_state(pin):
    commits = {**PREDECESSOR_TAG_COMMITS, WINDOWS_TAG: pin['windowsPublisher']}
    return {tag: release_snapshot(tag, commit) for tag, commit in commits.items()}


def check_registry_change(before, after, expected, scope):
    require(scope in KINDS and set(expected) == {KINDS[scope]['feed']}, 'Only the selected desktop feed may change')
    require(set(before['blobs']) == set(after['blobs']), 'Unexpected registry files were added or removed')
    changed = {name for name in before['blobs'] if before['blobs'][name] != after['blobs'][name]}
    require(changed == set(expected), 'Registry change is not exactly the selected desktop feed')
    require(all(after['blobs'][name] == blob for name, blob in expected.items()), 'Activated feed blob differs')
    require({k:v for k,v in before['leaves'].items() if k not in expected} ==
            {k:v for k,v in after['leaves'].items() if k not in expected}, 'Another registry leaf or mode changed')
    require(all(after['leaves'].get(name) == ['100644', 'blob', blob] for name, blob in expected.items()), 'Feed type or mode differs')


def anonymous_asset(url, expected):
    # A just-published asset may not yet be visible on all CDN edges. Retry
    # only transient anonymous reads, never writes or integrity failures.
    for attempt in range(4):
        try:
            return fetch_public_asset(url, expected)
        except urllib.error.HTTPError as error:
            if attempt == 3 or error.code not in (404, 502, 503, 504):
                raise
            error.close()
        except (TimeoutError, ConnectionError):
            if attempt == 3:
                raise
        time.sleep(2 ** (attempt + 1))


def fetch_public_asset(url, expected):
    validate_file_pin(expected)
    parsed = urllib.parse.urlsplit(url)
    require(parsed.scheme == 'https' and parsed.hostname == 'github.com' and parsed.path.startswith('/' + RELEASE_REPO + '/releases/download/'), 'Unexpected public asset URL')
    request = urllib.request.Request(url, headers={'User-Agent': 'Mouse94-public-delivery', 'Cache-Control': 'no-cache'})
    digest, size = hashlib.sha256(), 0
    with urllib.request.urlopen(request, timeout=60) as response:
        destination = urllib.parse.urlsplit(response.geturl())
        require(response.status == 200 and destination.scheme == 'https'
                and (destination.hostname in ('github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com')
                     or destination.hostname.endswith('.githubusercontent.com')), 'Unexpected public download destination')
        deadline = time.monotonic() + 900
        while True:
            require(time.monotonic() < deadline, 'Public download exceeded total timeout')
            block = response.read1(1024 * 1024)
            if not block:
                break
            size += len(block)
            require(size <= expected['size'], 'Public asset is oversized')
            digest.update(block)
    require({'size': size, 'sha256': digest.hexdigest()} == expected, 'Anonymous public bytes differ')
    return {'url': url, **expected, 'anonymousFullGet': True}


def upload_asset(release_id, file):
    name = Path(file).name
    endpoint = f'https://uploads.github.com/repos/{RELEASE_REPO}/releases/{release_id}/assets?name=' + urllib.parse.quote(name, safe='')
    subprocess.run(['gh', 'api', '--method', 'POST', endpoint, '-H', 'Content-Type: application/octet-stream',
                    '--input', str(file), '--silent'], check=True, timeout=1200)


def verify_release(release, kind, publisher, payload, draft):
    definition = KINDS[kind]
    require(release['tag_name'] == definition['tag'] and release['target_commitish'] == publisher
            and release['draft'] is draft and release['prerelease'] is True, 'Release identity differs')
    assets = release['assets']
    require(len(assets) == len(payload) and {item['name'] for item in assets} == set(payload), 'Release payload differs')
    for asset in assets:
        expected = payload[asset['name']]
        prefix = f'https://github.com/{RELEASE_REPO}/releases/download/'
        canonical_url = prefix + definition['tag'] + '/' + asset['name']
        draft_url = (draft and isinstance(asset['browser_download_url'], str)
                     and re.fullmatch(re.escape(prefix) + r'untagged-[a-f0-9]{20}/'
                                      + re.escape(asset['name']), asset['browser_download_url']) is not None)
        require(asset['state'] == 'uploaded' and asset['size'] == expected['size']
                and asset['digest'] == 'sha256:' + expected['sha256']
                and (asset['browser_download_url'] == canonical_url or draft_url), 'Release asset hash/URL differs')


def validate_release_tag(ref, tag, publisher):
    require(exact_sha(publisher, 40) and ref.get('ref') == 'refs/tags/' + tag
            and ref.get('object', {}).get('type') == 'commit'
            and ref['object'].get('sha') == publisher, 'Published tag differs from the exact publisher commit')


def json_sha(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()






def archive_proof(directory, destination):
    directory = Path(directory)
    with zipfile.ZipFile(destination, 'x', zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(directory.rglob('*')):
            require(not path.is_symlink(), 'Proof contains a symbolic link')
            if path.is_file():
                bundle.write(path, path.relative_to(directory).as_posix())


def read_publisher_artifact(artifact_id, purpose, output, publisher):
    require(type(artifact_id) is int and artifact_id > 0, 'Exact publisher artifact ID required')
    base = f'repos/{RELEASE_REPO}/actions'
    item = api(f'{base}/artifacts/{artifact_id}')
    attempt, run_id = int(os.environ['GITHUB_RUN_ATTEMPT']), int(os.environ['GITHUB_RUN_ID'])
    run = api(f'{base}/runs/{run_id}/attempts/{attempt}')
    require(run['head_sha'] == publisher and run['path'] == WORKFLOW and run['head_branch'] == BRANCH
            and run['repository']['full_name'] == RELEASE_REPO and run['head_repository']['full_name'] == RELEASE_REPO,
            'Publisher run binding differs')
    expected_name = 'mouse94-publisher-' + purpose + '-' + str(attempt)
    names = {'prepared': ('prepare', 'ubuntu-24.04'), 'macos': ('fresh-macos', 'macos-26'), 'windows': ('fresh-windows', 'windows-latest')}
    expected_job, runner = names[purpose]
    jobs = api(f'{base}/runs/{run_id}/attempts/{attempt}/jobs?per_page=100')['jobs']
    found = [job for job in jobs if job['name'] == expected_job]
    require(len(found) == 1 and found[0]['conclusion'] == 'success' and found[0]['status'] == 'completed'
            and found[0]['head_sha'] == publisher and found[0]['run_attempt'] == attempt and found[0]['labels'] == [runner],
            'Fresh publisher native job has not succeeded: ' + purpose)
    expected = {'id': artifact_id, 'name': expected_name, 'size': item['size_in_bytes'], 'sha256': item['digest'].removeprefix('sha256:')}
    validate_file_pin({key: expected[key] for key in ('size', 'sha256')})
    verify_artifact_record(item, expected, run, found[0])
    archive = Path(output).with_suffix('.zip')
    download_artifact(RELEASE_REPO, expected, archive)
    extract(archive, output)
    archive.unlink()
    return {'job': found[0], 'artifact': item}


def publish(output, source_tree, pin, prepared_artifact, macos_artifact, windows_artifact):
    require_ready(pin)
    publisher = publisher_identity()
    kinds = scoped_kinds(pin)
    artifact_ids = {'macos': macos_artifact, 'windows': windows_artifact}
    require(type(artifact_ids[pin['scope']]) is int and artifact_ids[pin['scope']] > 0
            and all(value is None for key, value in artifact_ids.items() if key != pin['scope']),
            'Exactly the selected fresh native artifact is required')
    output = Path(output)
    require(not output.exists(), 'Publication output already exists')
    output.mkdir(parents=True)
    receipt = {'schema': 1, 'version': VERSION, 'scope': pin['scope'], 'source': pin['source'], 'sourceRun': pin['run'],
               'sourceAttempt': pin['attempt'], 'publisher': publisher, 'publisherRun': int(os.environ['GITHUB_RUN_ID']),
               'publisherAttempt': int(os.environ['GITHUB_RUN_ATTEMPT']), 'pin': pin,
               'physicalPhoneVerified': False, 'fullAcceptance': False, 'pass': False}
    record = lambda: write(output / 'receipt.json', receipt)
    record()
    try:
        prepared = output / 'prepared'
        receipt['preparedProvenance'] = read_publisher_artifact(prepared_artifact, 'prepared', prepared, publisher)
        receipt['sourceVerified'] = verify_prepared(prepared, source_tree, pin)
        receipt['sourceProvenance'] = source_provenance(pin)
        receipt['fresh'] = {}
        for kind in kinds:
            artifact_id = artifact_ids[kind]
            directory = output / ('fresh-' + kind)
            provenance = read_publisher_artifact(artifact_id, kind, directory, publisher)
            summary = installed_verify(source_tree, directory, prepared / 'candidates' / kind / KINDS[kind]['package'], pin,
                                       {'sha': publisher, 'runId': os.environ['GITHUB_RUN_ID'],
                                        'attempt': os.environ['GITHUB_RUN_ATTEMPT']})
            require(all(summary[key] != receipt['sourceVerified']['macos'][key] for key in ('account', 'updater', 'control', 'previous93', 'previous91', 'previous90', 'roomCapture', 'editorTransfer')),
                    'Reused source receipts cannot substitute for fresh publisher installation')
            receipt['fresh'][kind] = {'provenance': provenance, 'summary': summary}
        subprocess.run([sys.executable, '-B', str(Path(source_tree) / 'infra/mouse-services/public-probe.py'),
                        '--output', str(output / 'public-services.json'), '--require-ready', '--require-connections', '--require-avatars', '--require-persistent-device-sessions', '--attempts', '3'], check=True, timeout=300, env=reader_environment())
        before = registry_state()
        validate_previous_registry(before, pin)
        predecessors = predecessor_state(pin)
        receipt['registryBefore'] = before
        receipt['predecessorsBefore'] = predecessors
        receipt['releases'] = {}
        record()
        base = f'repos/{RELEASE_REPO}'
        # The selected release must be absent. The other platform is protected.
        for definition in kinds.values():
            require(api(f'{base}/releases/tags/{definition["tag"]}', missing=True) is None
                    and api(f'{base}/git/ref/tags/{definition["tag"]}', missing=True) is None,
                    'New desktop94 release/tag already exists; inspect before resuming')
        for kind, definition in kinds.items():
            release_dir = output / 'release' / kind
            release_dir.mkdir(parents=True)
            for name in pin['files'][kind]:
                shutil.copyfile(prepared / 'candidates' / kind / name, release_dir / name)
            shutil.copyfile(release_dir / 'SHA256SUMS', release_dir / 'source-SHA256SUMS.txt')
            (release_dir / 'SHA256SUMS').unlink()
            if kind == 'macos':
                shutil.copyfile(release_dir / definition['package'], release_dir / 'Quadro-Browser-6.0.94-mac-arm64.dmg')
            archive_proof(prepared / 'proofs' / kind, release_dir / ('mouse94-' + kind + '-source-evidence.zip'))
            for proof in ('editor', 'public-readiness'):
                archive_proof(prepared / 'proofs' / proof, release_dir / ('mouse94-' + proof + '-source-evidence.zip'))
            archive_proof(output / ('fresh-' + kind), release_dir / ('mouse94-' + kind + '-publisher-evidence.zip'))
            write(release_dir / 'verification-evidence.json', {'source': pin['source'], 'run': pin['run'], 'attempt': pin['attempt'],
                  'publisher': publisher, 'freshNative': receipt['fresh'][kind], 'pin': pin,
                  'physicalPhoneVerified': False, 'fullAcceptance': False})
            text = '\n'.join('- ' + value for value in pin['changes'])
            label = 'macOS Apple Silicon' if kind == 'macos' else 'Windows x64'
            notes = f'Mouse {VERSION} — {label}.\n\n{text}\n\n'
            notes += f'Исходники `{pin["source"]}`, [native CI](https://github.com/{SOURCE_REPO}/actions/runs/{pin["run"]}), attempt{pin["attempt"]}. '
            notes += 'На отдельном Mac в CI проверены замена версий 6.0.90, 6.0.91, 6.0.92 и 6.0.93 и обновление через настройки. Кнопка получала тот же пакет 6.0.94 через изолированный тестовый канал. При переходе с 6.0.92 отдельно проверено сохранение входа, комнат, страниц и зашифрованных паролей.\n\n'
            notes += 'На установленном приложении в CI проверены вход владельца, полноэкранные переходы, графики от отдельного тестового сервиса, гостевой просмотр и отзыв доступа. Проверка не использовала аккаунты и ключи реальных пользователей.\n\n'
            notes += 'Подпись ad hoc. Нет подписи Developer ID и нотариального заверения Apple.\n'
            (release_dir / 'README-Mouse-6.0.94.txt').write_text(notes, encoding='utf-8')
            checksum_files = sorted(file for file in release_dir.iterdir() if file.name != 'SHA256SUMS.txt')
            (release_dir / 'SHA256SUMS.txt').write_text(''.join(sha(file) + '  ' + file.name + '\n' for file in checksum_files))
            payload = {file.name: identity(file) for file in release_dir.iterdir()}
            release = source_bound_write(pin, api, f'{base}/releases', 'POST', {'tag_name': definition['tag'], 'target_commitish': publisher,
                          'name': f'Mouse {VERSION} — ' + ('macOS Apple Silicon' if kind == 'macos' else 'Windows x64'),
                          'body': notes, 'draft': True, 'prerelease': True, 'make_latest': 'false'})
            receipt['releases'][kind] = {'id': release['id'], 'payload': payload, 'published': False}
            record()
            for name in payload:
                source_bound_write(pin, upload_asset, release['id'], release_dir / name)
            release = api(f'{base}/releases/{release["id"]}')
            verify_release(release, kind, publisher, payload, True)
        require(registry_state() == before and predecessor_state(pin) == predecessors,
                'Official registry or predecessor release changed before activation')
        for kind, item in receipt['releases'].items():
            release = source_bound_write(pin, api, f'{base}/releases/{item["id"]}', 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
            verify_release(release, kind, publisher, item['payload'], False)
            tag_ref = api(f'{base}/git/ref/tags/{KINDS[kind]["tag"]}')
            validate_release_tag(tag_ref, KINDS[kind]['tag'], publisher)
            item.update(published=True, release=release, publicAssets={})
            item['tagObject'] = tag_ref['object']
            record()
            for asset in release['assets']:
                item['publicAssets'][asset['name']] = anonymous_asset(asset['browser_download_url'], item['payload'][asset['name']])
                record()
        require(registry_state() == before, 'Main changed during publication; feed lease must be reviewed')
        for definition in kinds.values():
            validate_release_tag(api(f'{base}/git/ref/tags/{definition["tag"]}'), definition['tag'], publisher)
        feeds, entries, expected_blobs = {}, [], {}
        for kind, definition in kinds.items():
            release = receipt['releases'][kind]['release']
            package = pin['files'][kind][definition['package']]
            feed = {'schema': 1, 'version': VERSION, 'platform': definition['platform'], 'arch': definition['arch'],
                    'url': f'https://github.com/{RELEASE_REPO}/releases/download/{definition["tag"]}/{definition["package"]}',
                    'size': package['size'], 'digest': 'sha256:' + package['sha256'], 'publishedAt': release['published_at'],
                    'prerelease': True, 'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'],
                    'publisher': publisher, 'freshPublisherInstallVerified': True, 'physicalPhoneVerified': False,
                    'fullAcceptance': False, 'notes': '\n'.join(pin['changes'])}
            content = json.dumps(feed, ensure_ascii=False, indent=2) + '\n'
            raw = content.encode('utf-8')
            expected_blobs[definition['feed']] = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            entries.append({'path': definition['feed'], 'mode': '100644', 'type': 'blob', 'content': content})
            feeds[kind] = feed
        tree = source_bound_write(pin, api, f'{base}/git/trees', 'POST', {'base_tree': before['tree'], 'tree': entries})
        commit = source_bound_write(pin, api, f'{base}/git/commits', 'POST', {'message': 'Publish verified Mouse94 ' + pin['scope'] + ' update feed',
                                                  'tree': tree['sha'], 'parents': [before['commit']]})
        require(api(f'{base}/git/ref/heads/main')['object']['sha'] == before['commit'], 'Main lease changed before compare-and-swap')
        receipt['feedIntent'] = {'parent': before['commit'], 'commit': commit['sha'], 'blobs': expected_blobs, 'feeds': feeds}
        record()
        source_bound_write(pin, api, f'{base}/git/refs/heads/main', 'PATCH', {'sha': commit['sha'], 'force': False})
        after = registry_state()
        require(after['commit'] == commit['sha'], 'Main readback differs from activated commit')
        check_registry_change(before, after, expected_blobs, pin['scope'])
        require(predecessor_state(pin) == predecessors, 'Historical release mutated')
        receipt.update({'registryAfter': after, 'channelsActivated': True, 'protectedFeedsAndPredecessorsPreserved': True,
                        'freshPublisherInstallVerified': True, 'ownerContinuityVerified': True, 'actual93UpgradeVerified': True, 'actual92UpgradeVerified': True, 'actual91UpgradeVerified': True, 'actual90UpgradeVerified': True, 'actualSignedIn92UpgradeVerified': True,
                        'roomCaptureVerified': True, 'relayImageContractVerified': True,
                        'nativeStopCancellationVerified': True,
                        'nativeEditorTransferVerified': True,
                        'macosOnlyPublication': True, 'mouseTvPreserved': True, 'physicalTVVerified': False, 'pass': True})
        record()
    except BaseException as error:
        receipt['error'] = str(error)
        record()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('check-pin', 'prepare', 'verify-prepared', 'publish'))
    parser.add_argument('--pin', type=Path, default=Path(__file__).resolve().parent.parent / PIN_PATH)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source-tree', type=Path)
    parser.add_argument('--prepared-artifact', type=int)
    parser.add_argument('--macos-artifact', type=int)
    parser.add_argument('--windows-artifact', type=int)
    args = parser.parse_args()
    pin = configure(args.pin)
    if args.phase == 'check-pin':
        print(json.dumps({'source': pin['source'], 'reviewed': True}))
        return
    require(args.output is not None and args.source_tree is not None, 'Output and exact source checkout required')
    if args.phase == 'prepare':
        prepare(args.output, args.source_tree, pin)
    elif args.phase == 'verify-prepared':
        verify_prepared(args.output, args.source_tree, pin)
    else:
        publish(args.output, args.source_tree, pin, args.prepared_artifact, args.macos_artifact, args.windows_artifact)


if __name__ == '__main__':
    main()
