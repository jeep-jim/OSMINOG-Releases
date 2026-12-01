#!/usr/bin/env python3
"""Publish the pinned Mouse Home55 owner prerelease; never write a feed or website."""
import argparse
import base64
import hashlib
import importlib.util
import json
import os
import re
import shutil
from pathlib import Path
import stat
import subprocess
import tempfile
import urllib.parse
import urllib.request
import zipfile

SOURCE_REPO = 'jeep-jim/OSMINOG'
RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
VERSION = '6.0.55'
TAG = f'quadro-macos-v{VERSION}-arm64'
TITLE = f'Mouse {VERSION} для macOS — предварительная версия'
DMG = f'Mouse-Browser-{VERSION}-mac-arm64.dmg'
ZIP = f'Mouse-Browser-{VERSION}-mac-arm64.zip'
ALIAS = f'Quadro-Browser-{VERSION}-mac-arm64.dmg'
EVIDENCE_NAMES = {kind: f'Mouse-Home-{VERSION}-{kind}-evidence.zip' for kind in ('android', 'mac')}
README = f'README-Mouse-Home-{VERSION}.txt'
PAYLOAD = (DMG, ZIP, ALIAS, 'SHA256SUMS.txt', 'source-SHA256SUMS.txt', 'mouse-build.json',
           *EVIDENCE_NAMES.values(), 'verification-evidence.json', README)
PUBLISHER_BRANCH = 'mouse/publish55-macos-preview'
PUBLISHER_WORKFLOW = '.github/workflows/publish-mouse655-macos-preview.yml'
SOURCE_BRANCH = 'mouse/home-android55'
CHANNEL_PATH = 'channels/mouse/macos-arm64.json'
CHANNEL_URL = f'https://raw.githubusercontent.com/{RELEASE_REPO}/main/{CHANNEL_PATH}'
BASE_CHANNEL = {'schema': 1, 'platform': 'darwin', 'arch': 'arm64', 'version': '6.0.52', 'url': 'https://github.com/jeep-jim/OSMINOG-Releases/releases/download/quadro-macos-v6.0.52-arm64/Mouse-Browser-6.0.52-mac-arm64.dmg', 'size': 146938734, 'digest': 'sha256:56892cc67a6469a74a2146286fea9768fc22da4fc58820e2d2fa00ddaa48bca4', 'publishedAt': '2026-12-01T05:00:14Z', 'prerelease': True, 'fullAcceptance': False, 'source': 'ca1a125da020ae92b96c81f790bcb3e7ab68fca2', 'sourceRun': 46578026737}
PRESERVED_MACS = {
    '53': {'version': '6.0.53', 'releaseId': 464377696,
           'publisher': '42157dd68c3179eb3ad75c6eae30691b333b3a9b',
           'size': 147195951,
           'digest': 'sha256:75a7dbd51e45b260df9bcd341db4f5abaa84b0207356cdd297cca3df6f0b7926',
           'url': f'https://github.com/{RELEASE_REPO}/releases/download/quadro-macos-v6.0.53-arm64/Mouse-Browser-6.0.53-mac-arm64.dmg',
           'publishedAt': '2026-12-01T06:44:26Z'},
    '52': {**BASE_CHANNEL, 'releaseId': None, 'publisher': None},
    '51': {'version': '6.0.51', 'size': 146944770,
           'digest': 'sha256:6aecac29c823c25f5f1dea93f24e27c6c0334b96ee85b8e5fe39ae85e5229c52',
           'url': f'https://github.com/{RELEASE_REPO}/releases/download/quadro-macos-v6.0.51-arm64/Mouse-Browser-6.0.51-mac-arm64.dmg',
           'publishedAt': '2026-12-01T04:06:07Z', 'releaseId': 464266736,
           'publisher': 'e0ae38d147b55bbfd0e30201b2cbb82497e4d037'},
    '50': {'version': '6.0.50', 'releaseId': 464151999,
           'publisher': 'e6dd885794b3fdbdc10dd1045b124204eff86302',
           'size': 146946395,
           'digest': 'sha256:cc5469cb07f8e5cc22ab18d7e382c2c5a89803e041ab41d0db1511ff3cc6da43',
           'url': f'https://github.com/{RELEASE_REPO}/releases/download/quadro-macos-v6.0.50-arm64/Mouse-Browser-6.0.50-mac-arm64.dmg',
           'publishedAt': '2026-12-01T01:21:39Z'},
    '49': {'version': '6.0.49', 'releaseId': 463994420,
           'publisher': '025f6597471b72532e0fec4bd09cd6ad373b6903',
           'size': 146941297,
           'digest': 'sha256:d943af5a4d4a9f2cf3c277e81433a42c234bf2d2701bcbac7b93e8b1b1ea544b',
           'url': f'https://github.com/{RELEASE_REPO}/releases/download/quadro-macos-v6.0.49-arm64/Mouse-Browser-6.0.49-mac-arm64.dmg',
           'publishedAt': '2026-11-30T21:55:53Z'},
}
SOURCE = RUN = ATTEMPT = JOB = ARTIFACT = ARCHIVE_SIZE = ARCHIVE_SHA = FILES = NOTES = None
SOURCE_WORKFLOW = SOURCE_RUNNER = None
EVIDENCE_PINS = None
CREATED_RELEASE_ID = None
SOURCE_WORKFLOW_RUNNERS = {
    ('.github/workflows/mouse-macos-home55.yml', 'macos-26'),
}
SOURCE_JOB = 'mouse-arm64'
NATIVE_JOB = 'Real Android53 native input and52 upgrade'
NATIVE_RUNNER = 'ubuntu-24.04'


def evidence_reader():
    spec = importlib.util.spec_from_file_location('mouse655_macos_evidence', Path(__file__).with_name('mouse655-macos-evidence.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def configure(pin_path):
    """Load a separately reviewed immutable pin; there is no latest-run selection."""
    global SOURCE, RUN, ATTEMPT, JOB, ARTIFACT, ARCHIVE_SIZE, ARCHIVE_SHA, FILES, NOTES, SOURCE_WORKFLOW, SOURCE_RUNNER, EVIDENCE_PINS
    pin = json.loads(pin_path.read_text())
    require(pin.get('schema') == 1 and pin.get('version') == VERSION, 'Wrong55 pin schema/version')
    require(pin.get('template') is False, 'Unreviewed template cannot publish')
    require(all(pin.get(key) is True for key in ('nativeAndroidEmulatorVerified', 'nativeScrcpyEmulatorVerified',
                                               'mainProcessWebRTCVerified', 'homeUIVerified', 'controlUIVerified')),
            'Reviewed native14, retained scrcpy/RTC, Home9 and control7 evidence required')
    require(pin.get('publicationMode') == 'owner-prerelease-only'
            and all(pin.get(key) is False for key in ('advanceChannel', 'websiteChanged', 'appModeHardwareScreenOffVerified')),
            'This owner test may not advance feeds, change the website or promise app-mode display-off')
    source = pin.get('source', '')
    require(isinstance(source, str) and len(source) == 40 and all(c in '0123456789abcdef' for c in source), 'Exact source SHA required')
    workflow, runner = pin.get('workflow'), pin.get('runner')
    require(isinstance(workflow, str) and isinstance(runner, str) and (workflow, runner) in SOURCE_WORKFLOW_RUNNERS, 'Exact approved workflow/runner pair required')
    numbers = [pin.get(k) for k in ('run', 'attempt', 'job', 'artifact', 'archiveSize')]
    require(all(type(n) is int and n > 0 for n in numbers) and numbers[-1] <= 1024**3,
            'Exact bounded source run/job/artifact sizes required')
    archive_sha = pin.get('archiveSHA256', '')
    require(isinstance(archive_sha, str) and len(archive_sha) == 64 and all(c in '0123456789abcdef' for c in archive_sha), 'Exact archive SHA required')
    files = pin.get('files', {})
    require(type(files) is dict and set(files) == {DMG, ZIP, 'SHA256SUMS.txt', 'mouse-build.json'}, 'Exact four source members required')
    for name, item in files.items():
        require(type(item) is dict and set(item) == {'size', 'sha256'}, 'Malformed member pin')
        require(type(item['size']) is int and item['size'] > 0, 'Invalid member size')
        require(isinstance(item['sha256'], str) and len(item['sha256']) == 64 and all(c in '0123456789abcdef' for c in item['sha256']), 'Invalid member SHA')
    require(pin.get('fullAcceptance') is False and pin.get('physicalPhoneVerified') is False, 'Owner preview must not imply physical-device or full acceptance')
    evidence = pin.get('evidenceArtifacts', {})
    require(type(evidence) is dict and set(evidence) == {'android', 'mac'}, 'Two exact native and Mac evidence artifact pins required')
    for item in evidence.values():
        require(type(item) is dict and set(item) == {'job', 'artifact', 'archiveSize', 'archiveSHA256'}, 'Malformed evidence artifact pin')
        require(all(type(item.get(key)) is int and item[key] > 0 for key in ('job', 'artifact', 'archiveSize'))
                and item['archiveSize'] <= 1024**3, 'Exact bounded evidence job/artifact/size required')
        require(isinstance(item.get('archiveSHA256'), str) and len(item['archiveSHA256']) == 64
                and all(char in '0123456789abcdef' for char in item['archiveSHA256']), 'Exact evidence archive SHA required')
    require(evidence['mac']['job'] == numbers[2] and evidence['android']['job'] != numbers[2], 'Evidence must bind the exact Mac and separate Android jobs')
    require(len({numbers[3], evidence['mac']['artifact'], evidence['android']['artifact']}) == 3, 'Candidate and evidence artifact IDs must be distinct')
    changes = pin.get('changes')
    require(isinstance(changes, list) and 1 <= len(changes) <= 12 and all(isinstance(x, str) and 0 < len(x) <= 500 for x in changes), 'Reviewed concise changes required')
    SOURCE = source
    SOURCE_WORKFLOW, SOURCE_RUNNER = workflow, runner
    RUN, ATTEMPT, JOB, ARTIFACT, ARCHIVE_SIZE = numbers
    ARCHIVE_SHA = archive_sha
    FILES = {name: (item['size'], item['sha256']) for name, item in files.items()}
    EVIDENCE_PINS = evidence
    NOTES = f"""Mouse {VERSION} для Mac с Apple Silicon: предварительная версия для проверки владельцем.

Изменения:
""" + '\n'.join('- ' + x for x in changes) + f"""

Для подключения телефона откройте «Подключить телефон» в Mouse. Если на Android установлен совместимый Mouse Home55, USB-подключение открывает встроенный Порт Home. При отсутствии Home остаётся прежний companion53; этот выпуск не удаляет приложения, не подменяет их подписи и не переносит данные между разными пакетами. Подтверждайте код соединения и разрешения на телефоне. Для показа экрана и управления телефон должен быть разблокирован, а соединение явно разрешено владельцем. Возможности заблокированного или выключенного экрана зависят от режима и ограничений Android; app-mode display-off здесь не подтверждён.

Встроенный legacy companion53 служит совместимым резервным путём при отсутствии Home. Его APK выдаёт установленный Mouse через QR с постоянной локальной подписью Mac; сохраняйте профиль Mouse. Официальный APK Home55 имеет отдельную идентичность black.mouse.home и распространяется отдельным Android-выпуском. При несовпадении подписей не удаляйте данные ради обхода проверки.

Неизменённые DMG и ZIP: source `{SOURCE}`, [source run {RUN}](https://github.com/{SOURCE_REPO}/actions/runs/{RUN}), attempt {ATTEMPT}, Mac job {JOB}, runner `{SOURCE_RUNNER}`, workflow `{SOURCE_WORKFLOW}`, artifact {ARTIFACT}. Publisher проверяет точные artifacts, все SHA/размеры, 14 прежних нативных проверок companion Android53, 9 проверок интерфейса подключения и 7 проверок управления, Android52→53 с сохранением подписи и пакета, native Mac52→55 и сохранение профиля. Retained scrcpy и Node→Chromium WebRTC проверяются отдельно. Эти retained Android53 проверки сами по себе не подтверждают Android Home55 и его новые функции.

Автоматические проверки не подтверждают подключение физического телефона владельца, оптическое сканирование QR или установку APK через браузер на его устройстве: `fullAcceptance: false`, `physicalPhoneVerified: false`, `appModeHardwareScreenOffVerified: false`.

Mac arm64, ad-hoc подпись, без Developer ID/нотариализации. Только prerelease `{TAG}`. Существующие main, каналы обновления и сайт сохраняются без изменений. Прилагаются Android и Mac evidence ZIP с исходными отчётами и снимками. `mouse-build.json`, DMG и ZIP сохранены побайтно; alias `Quadro-Browser` совпадает с Mouse DMG. Исходные суммы — `source-SHA256SUMS.txt`, опубликованные файлы — `SHA256SUMS.txt`.
"""
    return {'path': str(pin_path), 'sha256': digest(pin_path), 'data': pin}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def gh_api(endpoint, method='GET', payload=None, missing=False):
    global CREATED_RELEASE_ID
    base = f'repos/{RELEASE_REPO}/releases'
    if method != 'GET':
        if method == 'POST':
            require(endpoint == base and CREATED_RELEASE_ID is None and isinstance(payload, dict)
                    and set(payload) == {'tag_name', 'target_commitish', 'name', 'body', 'draft', 'prerelease', 'make_latest'}
                    and payload.get('tag_name') == TAG and payload.get('name') == TITLE and payload.get('body') == NOTES
                    and payload.get('draft') is True and payload.get('prerelease') is True and payload.get('make_latest') == 'false'
                    and re.fullmatch(r'[a-f0-9]{40}', payload.get('target_commitish', '')),
                    'Only one new exact owner-preview draft may be created')
        elif method == 'PATCH':
            require(type(CREATED_RELEASE_ID) is int and CREATED_RELEASE_ID > 0
                    and endpoint == base + '/' + str(CREATED_RELEASE_ID)
                    and payload == {'draft': False, 'prerelease': True, 'make_latest': 'false'},
                    'Only the draft created by this process may become a prerelease')
        else:
            raise ValueError('Feed, website, tag, existing-release and other repository mutations are forbidden')
    command = ['gh', 'api', endpoint, '--method', method]
    if payload is not None:
        command += ['--input', '-']
    result = subprocess.run(command, input=None if payload is None else json.dumps(payload), text=True, capture_output=True, timeout=90)
    if missing and result.returncode and 'HTTP 404' in result.stderr:
        return None
    require(result.returncode == 0, f'GitHub API failed for {endpoint}: {result.stderr}')
    value = json.loads(result.stdout)
    if method == 'POST':
        require(type(value.get('id')) is int and value['id'] > 0 and value.get('tag_name') == TAG,
                'New draft response identity missing')
        CREATED_RELEASE_ID = value['id']
    return value


def source_provenance():
    base = f'repos/{SOURCE_REPO}/actions'
    run = gh_api(f'{base}/runs/{RUN}/attempts/{ATTEMPT}')
    job = gh_api(f'{base}/jobs/{JOB}')
    artifact = gh_api(f'{base}/artifacts/{ARTIFACT}')
    require(run['id'] == RUN and run['run_attempt'] == ATTEMPT and run['head_sha'] == SOURCE, 'Source run identity mismatch')
    require(run['repository']['full_name'] == SOURCE_REPO and run['head_repository']['full_name'] == SOURCE_REPO, 'Source repository mismatch')
    require(run['event'] == 'push' and run['path'] == SOURCE_WORKFLOW and run.get('head_branch') == SOURCE_BRANCH, 'Source workflow mismatch')
    require(run['status'] == 'completed' and run['conclusion'] == 'success', 'Source run is not successful')
    require(job['id'] == JOB and job['run_id'] == RUN and job['run_attempt'] == ATTEMPT and job['head_sha'] == SOURCE, 'Native job identity mismatch')
    require(job['name'] == SOURCE_JOB and job['status'] == 'completed' and job['conclusion'] == 'success' and job['labels'] == [SOURCE_RUNNER], 'Pinned native Mac job/runner is not successful')
    require(artifact['id'] == ARTIFACT and artifact['name'] == 'mouse-arm64-candidate' and not artifact['expired'], 'Candidate artifact identity mismatch')
    require(artifact['size_in_bytes'] == ARCHIVE_SIZE and artifact['digest'] == 'sha256:' + ARCHIVE_SHA, 'Candidate REST size/digest mismatch')
    binding = artifact['workflow_run']
    require(binding['id'] == RUN and binding['head_sha'] == SOURCE and binding['repository_id'] == run['repository']['id'] and binding['head_repository_id'] == run['head_repository']['id'], 'Artifact run/source binding mismatch')
    require(job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'], 'Artifact/native-job time binding mismatch')
    evidence = {
        'android': evidence_provenance(run, EVIDENCE_PINS['android'], f'mouse55-native-android-{ATTEMPT}', NATIVE_JOB, NATIVE_RUNNER),
        'mac': evidence_provenance(run, EVIDENCE_PINS['mac'], f'mouse55-arm64-verification-{ATTEMPT}', SOURCE_JOB, SOURCE_RUNNER),
    }
    return {'run': run, 'job': job, 'artifact': artifact, 'evidence': evidence}


def evidence_provenance(run, pin, name, job_name, runner):
    base = f'repos/{SOURCE_REPO}/actions'
    job = gh_api(f'{base}/jobs/{pin["job"]}')
    artifact = gh_api(f'{base}/artifacts/{pin["artifact"]}')
    require(job['id'] == pin['job'] and job['run_id'] == RUN and job['run_attempt'] == ATTEMPT
            and job['head_sha'] == SOURCE, 'Evidence job source/run/attempt differs')
    require(job['name'] == job_name and job['labels'] == [runner]
            and job['status'] == 'completed' and job['conclusion'] == 'success', 'Evidence job/runner did not succeed')
    require(artifact['id'] == pin['artifact'] and artifact['name'] == name and not artifact['expired'], 'Pinned evidence artifact identity differs')
    require(artifact['size_in_bytes'] == pin['archiveSize']
            and artifact['digest'] == 'sha256:' + pin['archiveSHA256'], 'Evidence REST size/digest differs')
    binding = artifact['workflow_run']
    require(binding['id'] == RUN and binding['head_sha'] == SOURCE
            and binding['repository_id'] == run['repository']['id']
            and binding['head_repository_id'] == run['head_repository']['id'], 'Evidence repository/run/source differs')
    require(job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'], 'Evidence artifact was not created inside its exact successful job')
    return {'job': job, 'artifact': artifact}


def pinned_source_reader(tree=None):
    """Fetch only immutable commit blobs; local dry checks never use the network."""
    cache = {}
    reader = evidence_reader()
    def read_source(name):
        reader.safe_name(name)
        require(name.startswith(('desktop/', 'tools/')), 'Unexpected source fingerprint path')
        if name not in cache:
            if tree is not None:
                result = subprocess.run(['git', '-C', str(tree), 'show', SOURCE + ':' + name], capture_output=True, timeout=30)
                require(result.returncode == 0, 'Exact local source commit/blob missing: ' + name)
                data = result.stdout
            else:
                item = gh_api(f'repos/{SOURCE_REPO}/contents/{urllib.parse.quote(name, safe="/")}?ref={SOURCE}')
                require(item.get('type') == 'file' and item.get('path') == name and item.get('encoding') == 'base64', 'Unexpected pinned source object')
                data = base64.b64decode(item['content'])
                blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
                require(item.get('sha') == blob and item.get('size') == len(data), 'Source Git blob identity differs')
            require(0 < len(data) <= 16 * 1024**2, 'Unexpected source blob size')
            cache[name] = data
        return cache[name]
    return read_source, cache


def verify_evidence(build, android_path, mac_path, source_tree=None):
    reader = evidence_reader()
    android = reader.EvidenceArchive(android_path, EVIDENCE_PINS['android'])
    try:
        mac = reader.EvidenceArchive(mac_path, EVIDENCE_PINS['mac'])
        try:
            read_source, cache = pinned_source_reader(source_tree)
            result = reader.verify(build, android, mac, SOURCE, RUN, ATTEMPT, read_source)
            result['sourceFiles'] = {name: reader.identity(data) for name, data in sorted(cache.items())}
            result['artifacts'] = EVIDENCE_PINS
            result['publicEvidence'] = {'android': reader.public_evidence(android), 'mac': reader.public_evidence(mac)}
            return result
        finally:
            mac.close()
    finally:
        android.close()


def verify_archive(archive, out):
    require(archive.is_file() and not archive.is_symlink()
            and archive.stat().st_size == ARCHIVE_SIZE and digest(archive) == ARCHIVE_SHA, 'Candidate archive bytes mismatch')
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        require(len(entries) == 4 and {x.filename for x in entries} == set(FILES), 'Expected four unique, exact archive members')
        for entry in entries:
            mode = entry.external_attr >> 16
            require(not entry.is_dir() and not entry.flag_bits & 1 and not stat.S_ISLNK(mode) and stat.S_IFMT(mode) in (0, stat.S_IFREG), 'Unsafe archive member')
            require(entry.file_size == FILES[entry.filename][0], 'Archive member size mismatch')
            h = hashlib.sha256()
            with (out / entry.filename).open('xb') as destination, bundle.open(entry) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(chunk)
                    destination.write(chunk)
            require(h.hexdigest() == FILES[entry.filename][1], 'Archive member SHA mismatch')
    build = json.loads((out / 'mouse-build.json').read_text())
    expected = {'version': VERSION, 'source': SOURCE, 'runId': str(RUN), 'runAttempt': str(ATTEMPT), 'arch': 'arm64', 'platform': 'darwin', 'signing': 'ad-hoc', 'notarized': False}
    require(all(build.get(k) == v for k, v in expected.items()), 'Build/source/attempt/platform identity mismatch')
    require(build.get('fullAcceptance') is False and build.get('physicalPhoneVerified') is False, 'Preview scope must be explicit')
    require(build.get('homeUIVerified') is True, 'Packaged Mouse Home UI binding missing')
    require(build.get('appModeHardwareScreenOffVerified') is False
            and build.get('freshPublisherInstallVerified') is False, 'Owner test scope must not be overstated')
    native = build.get('nativeAndroidInput', {})
    require(native.get('actualAndroidEmulator') is True and native.get('physicalPhoneVerified') is False and native.get('protocolEchoOnly') is False and native.get('source') == SOURCE and native.get('runId') == str(RUN), 'Real native Android source proof missing')
    evidence = evidence_reader()
    require(set(native.get('checks', {})) == evidence.COMPANION_CHECKS
            and all(value is True for value in native['checks'].values()), 'Exact native Android14 behavior gates missing')
    require(native.get('unsignedApkSHA256') == build.get('companion', {}).get('apk', {}).get('sha256'), 'Native verified APK differs from packaged companion')
    require(any(row.get('file') == 'mouse55-native-android/summary.json' and row.get('sha256') == native.get('summarySHA256') for row in build.get('reports', [])), 'Native Android summary is not bound')
    scrcpy = build.get('nativeScrcpyInput', {})
    evidence.source_binding(scrcpy, SOURCE, RUN, ATTEMPT)
    require(scrcpy.get('actualAndroidEmulator') is True and scrcpy.get('physicalPhoneVerified') is False
            and scrcpy.get('server') == evidence.SCRCPY_PIN
            and set(scrcpy.get('checks', {})) == evidence.SCRCPY_CHECKS
            and all(value is True for value in scrcpy['checks'].values()), 'Native screen-off scrcpy package proof missing')
    rtc = build.get('scrcpyWebRTC', {})
    evidence.source_binding(rtc, SOURCE, RUN, ATTEMPT)
    require(all(rtc.get(key) is True for key in ('mainProcessPeer', 'actualRTCPeerConnections', 'sandbox'))
            and rtc.get('H264Reencoded') is False and type(rtc.get('videoViaLegacyIPC')) is int
            and rtc['videoViaLegacyIPC'] == 0 and rtc.get('actualAndroidEmulator') is False
            and rtc.get('physicalPhoneVerified') is False, 'Actual Node-to-Chromium WebRTC package proof missing')
    for name, summary in (('mouse55-native-android/scrcpy/mouse649-scrcpy-native.json', scrcpy), ('mouse55-scrcpy-rtc/summary.json', rtc)):
        require(any(row.get('file') == name and row.get('sha256') == summary.get('summarySHA256') for row in build.get('reports', [])), 'New native/RTC summary is not package-bound')
    require(all(any(row.get('file') == 'mouse55-port-ui/' + filename for row in build.get('reports', []))
                for filename in ('home-report.json', 'summary-control.json')), 'Home9 and control7 UI receipts must be package-bound')
    require(isinstance(build.get('homeUIChecks'), list) and len(build['homeUIChecks']) == len(evidence.HOME_CHECKS)
            and set(build['homeUIChecks']) == evidence.HOME_CHECKS, 'Packaged exact Home9 UI gates missing')
    update = build.get('nativeUpdate', {})
    require(update.get('from') == '6.0.52' and update.get('to') == VERSION and update.get('actualNativeButtons') is True
            and update.get('rawProfileReadbackVerified') is True and update.get('publicChannelDownloadVerified') is False,
            'Actual52 to55 native update proof with explicit local fixture scope required')
    require(update.get('candidate') == {'name': DMG, 'size': FILES[DMG][0], 'sha256': FILES[DMG][1]}, 'Native updater tested different DMG bytes')
    sums = (out / 'SHA256SUMS.txt').read_text()
    require(sums == ''.join(f'{FILES[name][1]}  {name}\n' for name in (DMG, ZIP)), 'Source checksum ledger mismatch')
    return {'archiveBytes': ARCHIVE_SIZE, 'archiveSHA256': ARCHIVE_SHA, 'safeMembers': 4, 'allMembersCRCAndSHA256Verified': True,
            'members': {name: {'bytes': size, 'sha256': sha} for name, (size, sha) in FILES.items()},
            'sourceChecksumLedger': {'bytes': FILES['SHA256SUMS.txt'][0], 'sha256': FILES['SHA256SUMS.txt'][1], 'text': sums}}


def prepare_payload(out, evidence_paths, verification):
    original = (out / 'SHA256SUMS.txt').read_bytes()
    require(len(original) == FILES['SHA256SUMS.txt'][0] and hashlib.sha256(original).hexdigest() == FILES['SHA256SUMS.txt'][1], 'Original checksum bytes changed')
    (out / 'source-SHA256SUMS.txt').write_bytes(original)
    os.link(out / DMG, out / ALIAS)
    require((out / ALIAS).stat().st_size == FILES[DMG][0] and digest(out / ALIAS) == FILES[DMG][1], 'Legacy DMG alias differs')
    require(set(evidence_paths) == set(EVIDENCE_NAMES) and verification.get('publicEvidence')
            and verification.get('fullAcceptance') is False, 'Independently checked public evidence is required')
    for kind, name in EVIDENCE_NAMES.items():
        source, target, pin = evidence_paths[kind], out / name, EVIDENCE_PINS[kind]
        require(source.is_file() and not source.is_symlink() and source.stat().st_size == pin['archiveSize']
                and digest(source) == pin['archiveSHA256'], 'Evidence ZIP changed after verification')
        require(not target.exists(), 'Public evidence destination already exists')
        shutil.copyfile(source, target)
        require(target.stat().st_size == pin['archiveSize'] and digest(target) == pin['archiveSHA256'], 'Copied evidence ZIP differs')
    (out / 'verification-evidence.json').write_text(json.dumps(verification, ensure_ascii=False, indent=2) + '\n')
    (out / README).write_text(NOTES + '\n')
    sums = ''.join(digest(out / name) + '  ' + name + '\n' for name in PAYLOAD if name != 'SHA256SUMS.txt')
    (out / 'SHA256SUMS.txt').write_text(sums)
    return {name: {'size': (out / name).stat().st_size, 'digest': 'sha256:' + digest(out / name)} for name in PAYLOAD}


def require_unused_tag(base):
    for page in range(1, 21):
        releases = gh_api(f'{base}/releases?per_page=100&page={page}')
        require(all(item['tag_name'] != TAG for item in releases), 'Canonical55 release/draft already exists; refusing overwrite')
        if len(releases) < 100:
            break
    else:
        raise ValueError('Release collection exceeds the bounded safety check')
    require(gh_api(f'{base}/releases/tags/{TAG}', missing=True) is None, 'Canonical55 release already exists')
    require(gh_api(f'{base}/git/ref/tags/{TAG}', missing=True) is None, 'Canonical55 tag already exists; it will not be moved')


def upload_asset(release_id, path):
    require(type(release_id) is int and release_id == CREATED_RELEASE_ID
            and path.name in PAYLOAD and path.is_file() and not path.is_symlink(),
            'Assets may only be added to this new owner-preview draft')
    url = f'https://uploads.github.com/repos/{RELEASE_REPO}/releases/{release_id}/assets?name=' + urllib.parse.quote(path.name, safe='')
    request = urllib.request.Request(url, data=path.read_bytes(), method='POST', headers={
        'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Content-Type': 'application/octet-stream',
        'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28',
    })
    with urllib.request.urlopen(request, timeout=300) as response:
        asset = json.load(response)
    require(asset['name'] == path.name and asset['state'] == 'uploaded', 'Unexpected uploaded asset identity')


def verify_release(release, publisher, payload, draft):
    require(type(release.get('id')) is int and release['id'] > 0, 'Invalid release ID')
    require(release.get('tag_name') == TAG and release.get('target_commitish') == publisher
            and release.get('name') == TITLE, 'Release identity mismatch')
    require(release.get('draft') is draft and release.get('prerelease') is True and release.get('body') == NOTES, 'Release status/notes mismatch')
    assets = release['assets']
    require(len(assets) == len(PAYLOAD) and {x['name'] for x in assets} == set(PAYLOAD), 'Unexpected release asset set')
    for asset in assets:
        local = payload[asset['name']]
        expected_url = f'https://github.com/{RELEASE_REPO}/releases/download/{TAG}/{asset["name"]}'
        require(asset['state'] == 'uploaded' and asset['size'] == local['size'] and asset.get('digest') == local['digest'] and (draft or asset['browser_download_url'] == expected_url), 'Uploaded asset identity/size/digest mismatch')


def anonymous_asset(name, expected):
    require(name in PAYLOAD, 'Unexpected public asset name')
    url = f'https://github.com/{RELEASE_REPO}/releases/download/{TAG}/{name}'
    request = urllib.request.Request(url, headers={'User-Agent': 'Mouse-Home-owner-preview-byte-verifier',
                                                 'Accept': 'application/octet-stream'})
    h, size = hashlib.sha256(), 0
    # No token/cookies: independently read every delivered byte, including both
    # evidence ZIPs. This operation has no updater/website write path.
    with urllib.request.urlopen(request, timeout=120) as response:
        destination = urllib.parse.urlsplit(response.url)
        require(response.status == 200 and destination.scheme == 'https'
                and (destination.hostname == 'github.com' or destination.hostname.endswith('.githubusercontent.com')),
                'Anonymous asset GET/HTTPS destination differs')
        for chunk in iter(lambda: response.read(1024 * 1024), b''):
            size += len(chunk)
            require(size <= expected['size'], 'Public asset exceeds pinned size')
            h.update(chunk)
    require(size == expected['size'] and 'sha256:' + h.hexdigest() == expected['digest'],
            'Anonymous public asset bytes mismatch: ' + name)
    return {'url': url, 'bytes': size, 'sha256': h.hexdigest(), 'anonymousFullGet': True}


def read_channel():
    item = gh_api(f'repos/{RELEASE_REPO}/contents/{CHANNEL_PATH}?ref=main')
    require(item.get('type') == 'file' and item.get('path') == CHANNEL_PATH and item.get('encoding') == 'base64', 'Unexpected Mac channel object')
    raw = base64.b64decode(item['content'])
    require(len(raw) <= 65536, 'Mac channel exceeds limit')
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    require(item['sha'] == blob, 'Mac channel blob identity mismatch')
    return {'blob': blob, 'sha256': hashlib.sha256(raw).hexdigest(), 'data': json.loads(raw)}


def preserved_state():
    """Snapshot the complete main commit/tree, every feed, and releases53/52/51/50/49."""
    base = f'repos/{RELEASE_REPO}'
    main = gh_api(f'{base}/git/ref/heads/main')
    require(main.get('ref') == 'refs/heads/main' and main.get('object', {}).get('type') == 'commit'
            and re.fullmatch(r'[a-f0-9]{40}', main['object'].get('sha', '')), 'Exact main commit required for preservation')
    tree = gh_api(f'{base}/git/trees/' + main['object']['sha'] + '?recursive=1')
    require(tree.get('truncated') is False, 'Complete release registry tree required for preservation')
    entries = {item['path']: item for item in tree['tree']}
    required = ('platforms', 'platforms/windows', 'platforms/linux',
                'platforms/windows/mouse-x64/latest.json', 'platforms/linux/mouse-x64/latest.json', 'registry.json')
    require(all(name in entries for name in required), 'Existing platform preservation targets missing')
    selected = {name: entries[name]['sha'] for name in required}
    selected.update({name: item['sha'] for name, item in entries.items()
                     if name.startswith('channels/') and item['type'] == 'blob'})
    require(CHANNEL_PATH in selected, 'Existing Mac feed must be protected too')
    protected = {'mainCommit': main['object']['sha'], 'mainTree': tree['sha'], 'registryBlobs': selected}
    release_fields = ('id', 'tag_name', 'target_commitish', 'name', 'body', 'draft', 'prerelease', 'published_at')
    asset_fields = ('id', 'name', 'size', 'digest', 'state', 'browser_download_url', 'created_at', 'updated_at')
    for number, expected in PRESERVED_MACS.items():
        tag_name = f'quadro-macos-v{expected["version"]}-arm64'
        release = gh_api(f'{base}/releases/tags/{tag_name}')
        require(type(release.get('id')) is int and release['id'] > 0
                and (expected['releaseId'] is None or release['id'] == expected['releaseId'])
                and release.get('tag_name') == tag_name
                and re.fullmatch(r'[a-f0-9]{40}', release.get('target_commitish', ''))
                and (expected['publisher'] is None or release['target_commitish'] == expected['publisher'])
                and release.get('published_at') == expected['publishedAt']
                and release.get('draft') is False and release.get('prerelease') is True,
                'Published immutable Mac' + number + ' identity differs')
        assets = release.get('assets', [])
        require(assets and len({asset['name'] for asset in assets}) == len(assets), 'Preserved asset names missing or duplicated')
        dmg = next((asset for asset in assets if asset['name'] == f'Mouse-Browser-{expected["version"]}-mac-arm64.dmg'), None)
        require(dmg and dmg.get('state') == 'uploaded' and dmg['size'] == expected['size']
                and dmg.get('digest') == expected['digest'] and dmg['browser_download_url'] == expected['url'],
                'Preserved Mac' + number + ' package differs from published bytes')
        snapshot = {key: release.get(key) for key in release_fields}
        # Download counters may change; every existing asset identity must remain.
        snapshot['assets'] = sorted([{key: asset.get(key) for key in asset_fields} for asset in assets], key=lambda item: item['name'])
        tag = gh_api(f'{base}/git/ref/tags/{tag_name}')
        require(tag.get('ref') == 'refs/tags/' + tag_name and tag.get('object', {}).get('type') == 'commit'
                and tag['object'].get('sha') == release['target_commitish'], 'Preserved Mac' + number + ' tag identity differs')
        protected['mac' + number + 'Release'] = snapshot
        protected['mac' + number + 'TagObject'] = tag['object']
    return protected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-archive', type=Path, help='Verify candidate and both evidence ZIPs against an immutable local source commit; no network or publication')
    parser.add_argument('--android-evidence', type=Path)
    parser.add_argument('--mac-evidence', type=Path)
    parser.add_argument('--source-tree', type=Path, help='Local source checkout containing the exact pinned commit, only for --check-archive')
    parser.add_argument('--pin', type=Path, default=Path(__file__).with_name('mouse655-macos-preview-pin.json'))
    args = parser.parse_args()
    pin_receipt = configure(args.pin)
    if args.check_archive:
        require(args.android_evidence and args.mac_evidence and args.source_tree,
                'Offline checking requires both reviewed evidence archives and exact local source repository')
        with tempfile.TemporaryDirectory(prefix='mouse655-macos-preview-check-') as temporary:
            out = Path(temporary)
            proof = verify_archive(args.check_archive, out)
            proof['evidence'] = verify_evidence(json.loads((out / 'mouse-build.json').read_text()),
                                               args.android_evidence, args.mac_evidence, args.source_tree)
            proof['releasePayload'] = prepare_payload(out, {'android': args.android_evidence, 'mac': args.mac_evidence}, proof['evidence'])
            print(json.dumps(proof, indent=2))
        return
    require(not any((args.android_evidence, args.mac_evidence, args.source_tree)), 'Publication downloads its pinned CI artifacts itself')
    require(os.environ.get('GITHUB_REPOSITORY') == RELEASE_REPO
            and os.environ.get('GITHUB_REF') == 'refs/heads/' + PUBLISHER_BRANCH
            and os.environ.get('GITHUB_EVENT_NAME') in ('push', 'workflow_dispatch')
            and os.environ.get('GITHUB_WORKFLOW_REF') == RELEASE_REPO + '/' + PUBLISHER_WORKFLOW + '@refs/heads/' + PUBLISHER_BRANCH,
            'Publication is restricted to the exact reviewed owner-preview branch/workflow')
    publisher = os.environ.get('GITHUB_SHA', '')
    require(re.fullmatch(r'[a-f0-9]{40}', publisher), 'Publisher commit is not exact')
    root = Path(__file__).resolve().parent.parent
    require(args.pin.resolve() == root / 'tools/mouse655-macos-preview-pin.json', 'Publication requires the committed pin path')
    committed = subprocess.run(['git', '-C', str(root), 'show', publisher + ':tools/mouse655-macos-preview-pin.json'],
                               check=True, capture_output=True, timeout=30).stdout
    require(hashlib.sha256(committed).hexdigest() == pin_receipt['sha256'], 'Reviewed pin differs from publisher commit')
    out = Path(os.environ['MOUSE_MACOS_PREVIEW_OUT'])
    out.mkdir(parents=True, exist_ok=False)
    receipt = {'scope': 'owner-prerelease-only', 'version': VERSION, 'fullAcceptance': False,
               'freshPublisherInstallVerified': False, 'websiteVerified': False, 'websiteChanged': False,
               'physicalPhoneVerified': False, 'appModeHardwareScreenOffVerified': False,
               'channelActivated': False, 'source': SOURCE, 'publisher': publisher, 'tag': TAG,
               'publisherBranch': PUBLISHER_BRANCH, 'pin': pin_receipt}
    record = lambda: (out / 'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    record()
    try:
        receipt['provenance'] = source_provenance()
        record()
        archive = out / 'candidate.zip'
        with archive.open('xb') as stream:
            subprocess.run(['gh', 'api', f'repos/{SOURCE_REPO}/actions/artifacts/{ARTIFACT}/zip'], stdout=stream, check=True, timeout=900)
        receipt['verification'] = verify_archive(archive, out)
        archive.unlink()
        record()
        evidence_paths = {}
        for kind, pin in EVIDENCE_PINS.items():
            target = out / (kind + '-evidence.zip')
            with target.open('xb') as stream:
                subprocess.run(['gh', 'api', f'repos/{SOURCE_REPO}/actions/artifacts/{pin["artifact"]}/zip'], stdout=stream, check=True, timeout=900)
            evidence_paths[kind] = target
        receipt['evidenceVerification'] = verify_evidence(json.loads((out / 'mouse-build.json').read_text()),
                                                         evidence_paths['android'], evidence_paths['mac'])
        payload = prepare_payload(out, evidence_paths, receipt['evidenceVerification'])
        receipt['releasePayload'] = payload
        before = read_channel()
        require(before['data'] == BASE_CHANNEL, 'Expected unchanged published52 Mac channel before owner preview')
        protected = preserved_state()
        receipt['previousChannel'] = before
        receipt['preservedBefore'] = protected
        record()
        base = f'repos/{RELEASE_REPO}'
        require_unused_tag(base)
        release = gh_api(f'{base}/releases', 'POST', {'tag_name': TAG, 'target_commitish': publisher,
                         'name': TITLE, 'body': NOTES, 'draft': True, 'prerelease': True, 'make_latest': 'false'})
        require(type(release.get('id')) is int and release['id'] > 0 and release.get('tag_name') == TAG
                and release.get('target_commitish') == publisher and release['draft'] and release['prerelease']
                and not release['assets'], 'Unexpected initial release identity/state')
        release_id = release['id']
        receipt['draftRelease'] = {'id': release_id, 'url': release['html_url']}
        record()
        for name in PAYLOAD:
            upload_asset(release_id, out / name)
        release = gh_api(f'{base}/releases/{release_id}')
        verify_release(release, publisher, payload, True)
        require(preserved_state() == protected and read_channel() == before,
                'Main, previous releases, website registry or a feed changed before owner publication')
        release = gh_api(f'{base}/releases/{release_id}', 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
        verify_release(release, publisher, payload, False)
        receipt['publishedRelease'] = release
        record()
        receipt['publicAssets'] = {}
        for name in PAYLOAD:
            receipt['publicAssets'][name] = anonymous_asset(name, payload[name])
            record()
        receipt['preservedAfter'] = preserved_state()
        require(receipt['preservedAfter'] == protected and read_channel() == before,
                'Main, published53/52/51/50/49, website registry or an existing feed changed')
        receipt['allExistingMainFeedsAndReleasesPreserved'] = True
        receipt['pass'] = True
        record()
        print(json.dumps({'release': release['html_url'], 'publicAssets': receipt['publicAssets'],
                          'channelActivated': False, 'websiteChanged': False, 'fullAcceptance': False,
                          'physicalPhoneVerified': False}, indent=2))
    except BaseException as error:
        receipt['pass'] = False
        receipt['error'] = str(error)
        record()
        raise


if __name__ == '__main__':
    main()
