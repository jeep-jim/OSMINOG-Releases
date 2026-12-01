#!/usr/bin/env python3
"""Publish the explicitly requested Mac52 preview to its existing update channel."""
import argparse
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import urllib.parse
import urllib.request
import zipfile

SOURCE_REPO = 'jeep-jim/OSMINOG'
RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
VERSION = '6.0.52'
TAG = f'quadro-macos-v{VERSION}-arm64'
TITLE = f'Mouse {VERSION} — подключение телефона по запросу владельца'
DMG = f'Mouse-Browser-{VERSION}-mac-arm64.dmg'
ZIP = f'Mouse-Browser-{VERSION}-mac-arm64.zip'
ALIAS = f'Quadro-Browser-{VERSION}-mac-arm64.dmg'
PAYLOAD = (DMG, ZIP, ALIAS, 'SHA256SUMS.txt', 'mouse-build.json')
CHANNEL_PATH = 'channels/mouse/macos-arm64.json'
CHANNEL_URL = f'https://raw.githubusercontent.com/{RELEASE_REPO}/main/{CHANNEL_PATH}'
BASE_CHANNEL = {
    'schema': 1, 'platform': 'darwin', 'arch': 'arm64', 'version': '6.0.51',
    'url': f'https://github.com/{RELEASE_REPO}/releases/download/quadro-macos-v6.0.51-arm64/Mouse-Browser-6.0.51-mac-arm64.dmg',
    'size': 146944770,
    'digest': 'sha256:6aecac29c823c25f5f1dea93f24e27c6c0334b96ee85b8e5fe39ae85e5229c52',
    'publishedAt': '2026-12-01T04:06:07Z',
    'prerelease': True, 'fullAcceptance': False,
    'source': 'f5654127b6e4da2e790de7f358cd66aafa052cd5',
    'sourceRun': 46570426243,
}
PRESERVED_MACS = {
    '51': {**BASE_CHANNEL, 'releaseId': 464266736,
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
SOURCE_WORKFLOW_RUNNERS = {
    ('.github/workflows/mouse-macos-port52.yml', 'macos-26'),
}
SOURCE_JOB = 'mouse-arm64'
NATIVE_JOB = 'Real Android52 native input and51 upgrade'
NATIVE_RUNNER = 'ubuntu-24.04'


def evidence_reader():
    spec = importlib.util.spec_from_file_location('mouse652_evidence', Path(__file__).with_name('mouse652-evidence.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def configure(pin_path):
    """Load a separately reviewed immutable pin; there is no latest-run selection."""
    global SOURCE, RUN, ATTEMPT, JOB, ARTIFACT, ARCHIVE_SIZE, ARCHIVE_SHA, FILES, NOTES, SOURCE_WORKFLOW, SOURCE_RUNNER, EVIDENCE_PINS
    pin = json.loads(pin_path.read_text())
    require(pin.get('schema') == 1 and pin.get('version') == VERSION, 'Wrong52 pin schema/version')
    require(pin.get('template') is not True, 'Unreviewed template cannot publish')
    require(all(pin.get(key) is True for key in ('nativeAndroidEmulatorVerified', 'nativeScrcpyEmulatorVerified',
                                               'mainProcessWebRTCVerified', 'directUIVerified', 'easeUIVerified', 'routeUIVerified', 'stabilityUIVerified')),
            'Reviewed native companion, native scrcpy, real main-process WebRTC and direct/connection/route/stability UI evidence required')
    source = pin.get('source', '')
    require(isinstance(source, str) and len(source) == 40 and all(c in '0123456789abcdef' for c in source), 'Exact source SHA required')
    workflow, runner = pin.get('workflow'), pin.get('runner')
    require(isinstance(workflow, str) and isinstance(runner, str) and (workflow, runner) in SOURCE_WORKFLOW_RUNNERS, 'Exact approved workflow/runner pair required')
    numbers = [pin.get(k) for k in ('run', 'attempt', 'job', 'artifact', 'archiveSize')]
    require(all(type(n) is int and n > 0 for n in numbers), 'Exact source run/job/artifact sizes required')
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
    NOTES = f"""Предварительное обновление Port по прямому запросу владельца от01.12.2026.

Неизменённые DMG и ZIP из source `{SOURCE}`, [source run {RUN}](https://github.com/{SOURCE_REPO}/actions/runs/{RUN}), attempt {ATTEMPT}, native job {JOB}, runner `{SOURCE_RUNNER}`, workflow `{SOURCE_WORKFLOW}`, artifact {ARTIFACT}. Перед публикацией проверяются успешный исходный Mac CI, точная привязка пакета к source/run/attempt, SHA/размер каждого файла и полная публичная загрузка DMG. Отдельные закреплённые Android и Mac evidence artifacts повторно проверяются по сырым данным: native scrcpy при выключенном дисплее, русский текст и emoji, живой drag, восстановление дисплея, настоящий Node→Chromium WebRTC без перекодирования H.264, direct UI и сохранённые companion/update проверки.

Изменения:
""" + '\n'.join('- ' + x for x in changes) + f"""

Полная свежая publisher-приёмка macOS26 и подключение физических телефонов владельца этим выпуском не подтверждены. `fullAcceptance: false`, `physicalPhoneVerified: false`. Успешная сборка не доказывает подключение конкретного телефона. Требуемые разрешения устройства остаются явными.

Mac arm64, ad-hoc подпись, без Developer ID/нотариализации. Prerelease. Используются новый тег `{TAG}` и существующий Mac feed. Релизы51/50/49 и данные профиля не заменяются или не удаляются; Windows/Linux не меняются. DMG alias `Quadro-Browser` побайтно совпадает с Mouse DMG. `mouse-build.json` сохранён из source artifact; checksum-файл дополнен alias, исходный файл и hash сохраняются в provenance receipt.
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
    command = ['gh', 'api', endpoint, '--method', method]
    if payload is not None:
        command += ['--input', '-']
    result = subprocess.run(command, input=None if payload is None else json.dumps(payload), text=True, capture_output=True, timeout=90)
    if missing and result.returncode and 'HTTP 404' in result.stderr:
        return None
    require(result.returncode == 0, f'GitHub API failed for {endpoint}: {result.stderr}')
    return json.loads(result.stdout)


def source_provenance():
    base = f'repos/{SOURCE_REPO}/actions'
    run = gh_api(f'{base}/runs/{RUN}/attempts/{ATTEMPT}')
    job = gh_api(f'{base}/jobs/{JOB}')
    artifact = gh_api(f'{base}/artifacts/{ARTIFACT}')
    require(run['id'] == RUN and run['run_attempt'] == ATTEMPT and run['head_sha'] == SOURCE, 'Source run identity mismatch')
    require(run['repository']['full_name'] == SOURCE_REPO and run['head_repository']['full_name'] == SOURCE_REPO, 'Source repository mismatch')
    require(run['event'] == 'push' and run['path'] == SOURCE_WORKFLOW, 'Source workflow mismatch')
    require(run['status'] == 'completed' and run['conclusion'] == 'success', 'Source run is not successful')
    require(job['id'] == JOB and job['run_id'] == RUN and job['run_attempt'] == ATTEMPT and job['head_sha'] == SOURCE, 'Native job identity mismatch')
    require(job['name'] == SOURCE_JOB and job['status'] == 'completed' and job['conclusion'] == 'success' and job['labels'] == [SOURCE_RUNNER], 'Pinned native Mac job/runner is not successful')
    require(artifact['id'] == ARTIFACT and artifact['name'] == 'mouse-arm64-candidate' and not artifact['expired'], 'Candidate artifact identity mismatch')
    require(artifact['size_in_bytes'] == ARCHIVE_SIZE and artifact['digest'] == 'sha256:' + ARCHIVE_SHA, 'Candidate REST size/digest mismatch')
    binding = artifact['workflow_run']
    require(binding['id'] == RUN and binding['head_sha'] == SOURCE and binding['repository_id'] == run['repository']['id'] and binding['head_repository_id'] == run['head_repository']['id'], 'Artifact run/source binding mismatch')
    require(job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'], 'Artifact/native-job time binding mismatch')
    evidence = {
        'android': evidence_provenance(run, EVIDENCE_PINS['android'], f'mouse52-native-android-{ATTEMPT}', NATIVE_JOB, NATIVE_RUNNER),
        'mac': evidence_provenance(run, EVIDENCE_PINS['mac'], f'mouse52-arm64-verification-{ATTEMPT}', SOURCE_JOB, SOURCE_RUNNER),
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
            return result
        finally:
            mac.close()
    finally:
        android.close()


def verify_archive(archive, out):
    require(archive.stat().st_size == ARCHIVE_SIZE and digest(archive) == ARCHIVE_SHA, 'Candidate archive bytes mismatch')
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
    require(build.get('easeUIVerified') is True, 'Packaged simple connection UI binding missing')
    require(build.get('routeUIVerified') is True, 'Packaged companion-to-direct route UI binding missing')
    require(build.get('stabilityUIVerified') is True, 'Packaged periodic refresh stability UI binding missing')
    native = build.get('nativeAndroidInput', {})
    require(native.get('actualAndroidEmulator') is True and native.get('physicalPhoneVerified') is False and native.get('protocolEchoOnly') is False and native.get('source') == SOURCE and native.get('runId') == str(RUN), 'Real native Android source proof missing')
    required = ('apk51To52SameSignerAndPackageIdentity', 'controlInitiallyOff', 'actualDispatchGestureChangedNativeView', 'actualHeldDownAndDragBeforeUp', 'actualNativeUnicodeAndBackspace', 'secureFieldRefused', 'revokedNativeGrantRejectsWithoutEffect', 'lockedNativeDeviceRejectsInput', 'unlockResumeThenNativeTap')
    require(all(native.get('checks', {}).get(name) is True for name in required), 'Native Android behavior gates missing')
    require(native.get('unsignedApkSHA256') == build.get('companion', {}).get('apk', {}).get('sha256'), 'Native verified APK differs from packaged companion')
    require(any(row.get('file') == 'mouse52-native-android/summary.json' and row.get('sha256') == native.get('summarySHA256') for row in build.get('reports', [])), 'Native Android summary is not bound')
    evidence = evidence_reader()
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
    for name, summary in (('mouse52-native-android/scrcpy/mouse649-scrcpy-native.json', scrcpy), ('mouse52-scrcpy-rtc/summary.json', rtc)):
        require(any(row.get('file') == name and row.get('sha256') == summary.get('summarySHA256') for row in build.get('reports', [])), 'New native/RTC summary is not package-bound')
    require(all(any(row.get('file') == 'mouse52-port-ui/summary-' + mode + '.json' for row in build.get('reports', [])) for mode in ('direct', 'ease', 'route', 'stability')), 'Direct, simple connection, route and stability UI receipts must all be package-bound')
    update = build.get('nativeUpdate', {})
    require(update.get('from') == '6.0.51' and update.get('to') == VERSION and update.get('actualNativeButtons') is True and update.get('rawProfileReadbackVerified') is True, 'Actual51 to52 native update proof required')
    require(update.get('candidate') == {'name': DMG, 'size': FILES[DMG][0], 'sha256': FILES[DMG][1]}, 'Native updater tested different DMG bytes')
    sums = (out / 'SHA256SUMS.txt').read_text()
    require(sums == ''.join(f'{FILES[name][1]}  {name}\n' for name in (DMG, ZIP)), 'Source checksum ledger mismatch')
    return {'archiveBytes': ARCHIVE_SIZE, 'archiveSHA256': ARCHIVE_SHA, 'safeMembers': 4, 'allMembersCRCAndSHA256Verified': True,
            'members': {name: {'bytes': size, 'sha256': sha} for name, (size, sha) in FILES.items()},
            'sourceChecksumLedger': {'bytes': FILES['SHA256SUMS.txt'][0], 'sha256': FILES['SHA256SUMS.txt'][1], 'text': sums}}


def prepare_payload(out):
    original = (out / 'SHA256SUMS.txt').read_bytes()
    require(len(original) == FILES['SHA256SUMS.txt'][0] and hashlib.sha256(original).hexdigest() == FILES['SHA256SUMS.txt'][1], 'Original checksum bytes changed')
    (out / 'source-SHA256SUMS.txt').write_bytes(original)
    os.link(out / DMG, out / ALIAS)
    require((out / ALIAS).stat().st_size == FILES[DMG][0] and digest(out / ALIAS) == FILES[DMG][1], 'Legacy DMG alias differs')
    (out / 'SHA256SUMS.txt').write_bytes(original + f'{FILES[DMG][1]}  {ALIAS}\n'.encode())
    return {name: {'size': (out / name).stat().st_size, 'digest': 'sha256:' + digest(out / name)} for name in PAYLOAD}


def require_unused_tag(base):
    for page in range(1, 21):
        releases = gh_api(f'{base}/releases?per_page=100&page={page}')
        require(all(item['tag_name'] != TAG for item in releases), 'Canonical52 release/draft already exists; refusing overwrite')
        if len(releases) < 100:
            break
    else:
        raise ValueError('Release collection exceeds the bounded safety check')
    require(gh_api(f'{base}/releases/tags/{TAG}', missing=True) is None, 'Canonical52 release already exists')
    require(gh_api(f'{base}/git/ref/tags/{TAG}', missing=True) is None, 'Canonical52 tag already exists; it will not be moved')


def upload_asset(release_id, path):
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
    require(release.get('tag_name') == TAG and release.get('target_commitish') == publisher, 'Release identity mismatch')
    require(release.get('draft') is draft and release.get('prerelease') is True and release.get('body') == NOTES, 'Release status/notes mismatch')
    assets = release['assets']
    require(len(assets) == len(PAYLOAD) and {x['name'] for x in assets} == set(PAYLOAD), 'Unexpected release asset set')
    for asset in assets:
        local = payload[asset['name']]
        expected_url = f'https://github.com/{RELEASE_REPO}/releases/download/{TAG}/{asset["name"]}'
        require(asset['state'] == 'uploaded' and asset['size'] == local['size'] and asset.get('digest') == local['digest'] and (draft or asset['browser_download_url'] == expected_url), 'Uploaded asset identity/size/digest mismatch')


def anonymous_dmg(url):
    require(url == f'https://github.com/{RELEASE_REPO}/releases/download/{TAG}/{DMG}', 'Unexpected public DMG URL')
    request = urllib.request.Request(url, headers={'User-Agent': 'Mouse-owner-update-byte-verifier', 'Accept': 'application/octet-stream'})
    h, size = hashlib.sha256(), 0
    # No gh/token/cookies: read every public DMG byte before advancing the feed.
    with urllib.request.urlopen(request, timeout=120) as response:
        require(response.status == 200, 'Anonymous DMG GET failed')
        for chunk in iter(lambda: response.read(1024 * 1024), b''):
            size += len(chunk)
            require(size <= FILES[DMG][0], 'Public DMG exceeds pinned size')
            h.update(chunk)
    require((size, h.hexdigest()) == FILES[DMG], 'Anonymous public DMG bytes mismatch')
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
    """Snapshot50 and49 plus every other feed and the complete registries."""
    base = f'repos/{RELEASE_REPO}'
    tree = gh_api(f'{base}/git/trees/main?recursive=1')
    require(tree.get('truncated') is False, 'Complete release registry tree required for preservation')
    entries = {item['path']: item for item in tree['tree']}
    required = ('platforms', 'platforms/windows', 'platforms/linux',
                'platforms/windows/mouse-x64/latest.json', 'platforms/linux/mouse-x64/latest.json', 'registry.json')
    require(all(name in entries for name in required), 'Existing platform preservation targets missing')
    selected = {name: entries[name]['sha'] for name in required}
    selected.update({name: item['sha'] for name, item in entries.items()
                     if name.startswith('channels/') and name != CHANNEL_PATH and item['type'] == 'blob'})
    protected = {'registryBlobs': selected}
    release_fields = ('id', 'tag_name', 'target_commitish', 'name', 'body', 'draft', 'prerelease', 'published_at')
    asset_fields = ('id', 'name', 'size', 'digest', 'state', 'browser_download_url', 'created_at', 'updated_at')
    for number, expected in PRESERVED_MACS.items():
        tag_name = f'quadro-macos-v{expected["version"]}-arm64'
        release = gh_api(f'{base}/releases/tags/{tag_name}')
        require(release.get('id') == expected['releaseId'] and release.get('tag_name') == tag_name
                and release.get('target_commitish') == expected['publisher']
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
                and tag['object'].get('sha') == expected['publisher'], 'Preserved Mac' + number + ' tag identity differs')
        protected['mac' + number + 'Release'] = snapshot
        protected['mac' + number + 'TagObject'] = tag['object']
    return protected


def channel_payload(release):
    require(isinstance(release.get('published_at'), str) and release['published_at'].endswith('Z'), 'Release publication time is missing')
    asset = next(a for a in release['assets'] if a['name'] == DMG)
    return {'schema': 1, 'platform': 'darwin', 'arch': 'arm64', 'version': VERSION,
            'url': asset['browser_download_url'], 'size': asset['size'], 'digest': asset['digest'],
            'publishedAt': release['published_at'], 'prerelease': True, 'fullAcceptance': False,
            'source': SOURCE, 'sourceRun': RUN}


def activate_channel(before, data):
    current = read_channel()
    require(before['data'] == BASE_CHANNEL and current == before, 'Mac51 channel lease changed; refusing overwrite')
    encoded = base64.b64encode((json.dumps(data, indent=2) + '\n').encode()).decode()
    result = gh_api(f'repos/{RELEASE_REPO}/contents/{CHANNEL_PATH}', 'PUT', {
        'message': 'Activate owner-requested Mouse52 Mac preview update; full acceptance remains pending',
        'branch': 'main', 'sha': before['blob'], 'content': encoded,
    })
    observed = read_channel()
    require(observed['data'] == data and observed['blob'] == result['content']['sha'], 'Mac channel write/readback mismatch')
    return {'path': CHANNEL_PATH, 'url': CHANNEL_URL, 'previous': before, 'current': observed,
            'commit': result['commit']['sha'], 'fullAcceptance': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-archive', type=Path, help='Verify candidate plus both raw evidence archives against an immutable local source commit; no network or publication')
    parser.add_argument('--android-evidence', type=Path)
    parser.add_argument('--mac-evidence', type=Path)
    parser.add_argument('--source-tree', type=Path, help='Local source repository containing the exact pinned commit, used only by --check-archive')
    parser.add_argument('--pin', type=Path, default=Path(__file__).with_name('mouse652-owner-update-pin.json'))
    args = parser.parse_args()
    pin_receipt = configure(args.pin)
    if args.check_archive:
        require(args.android_evidence and args.mac_evidence and args.source_tree, 'Offline checking requires both reviewed evidence archives and the exact local source repository')
        with tempfile.TemporaryDirectory(prefix='mouse652-owner-update-check-') as temporary:
            out = Path(temporary)
            proof = verify_archive(args.check_archive, out)
            proof['evidence'] = verify_evidence(json.loads((out / 'mouse-build.json').read_text()), args.android_evidence, args.mac_evidence, args.source_tree)
            proof['releasePayload'] = prepare_payload(out)
            print(json.dumps(proof, indent=2))
        return
    require(not any((args.android_evidence, args.mac_evidence, args.source_tree)), 'Publication always downloads the pinned CI evidence itself')
    require(os.environ.get('GITHUB_REPOSITORY') == RELEASE_REPO and os.environ.get('GITHUB_REF') == 'refs/heads/main', 'Publication is restricted to the publisher main branch')
    publisher = os.environ['GITHUB_SHA']
    require(len(publisher) == 40 and all(c in '0123456789abcdef' for c in publisher), 'Publisher commit is not exact')
    out = Path(os.environ['MOUSE_OWNER_UPDATE_OUT'])
    out.mkdir(parents=True, exist_ok=False)
    receipt = {'scope': 'owner-requested-online-macos-preview', 'version': VERSION, 'fullAcceptance': False,
               'freshPublisherInstallVerified': False, 'websiteVerified': False, 'physicalPhoneVerified': False,
               'channelActivated': False, 'source': SOURCE, 'publisher': publisher, 'tag': TAG,
               'pin': pin_receipt}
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
        receipt['evidenceVerification'] = verify_evidence(json.loads((out / 'mouse-build.json').read_text()), evidence_paths['android'], evidence_paths['mac'])
        (out / 'verification-evidence.json').write_text(json.dumps(receipt['evidenceVerification'], ensure_ascii=False, indent=2) + '\n')
        payload = prepare_payload(out)
        receipt['releasePayload'] = payload
        before = read_channel()
        require(before['data'] == BASE_CHANNEL, 'Expected unchanged Mac51 channel before publication')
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
        require(preserved_state() == protected, 'Mac51/50/49 or another platform changed before publication')
        require(read_channel() == before, 'Mac51 channel lease changed before publication')
        release = gh_api(f'{base}/releases/{release_id}', 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
        verify_release(release, publisher, payload, False)
        receipt['publishedRelease'] = release
        record()
        receipt['publicDmg'] = anonymous_dmg(next(x['browser_download_url'] for x in release['assets'] if x['name'] == DMG))
        record()
        require(preserved_state() == protected, 'Mac51/50/49 or another platform changed before feed activation')
        receipt['channel'] = activate_channel(before, channel_payload(release))
        receipt['channelActivated'] = True
        record()
        receipt['preservedAfter'] = preserved_state()
        require(receipt['preservedAfter'] == protected, 'Mac51/50/49, Windows, Linux or another existing feed changed')
        receipt['otherPlatformsAndMac51And50And49Preserved'] = True
        record()
        print(json.dumps({'release': release['html_url'], 'dmg': receipt['publicDmg'],
                          'channel': receipt['channel'], 'websiteVerified': False, 'fullAcceptance': False}, indent=2))
    except BaseException as error:
        receipt['error'] = str(error)
        record()
        raise


if __name__ == '__main__':
    main()
