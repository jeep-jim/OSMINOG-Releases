#!/usr/bin/env python3
"""Sign exact tested Mouse TV bytes; publish a separate, verified TV channel."""
import argparse
import base64
import hashlib
import io
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

SOURCE_REPO = 'jeep-jim/OSMINOG'
RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
WORKFLOW = '.github/workflows/mouse-tv-port59.yml'
SOURCE_BRANCH = 'mouse/tv102-release'
PUBLISH_BRANCH = 'mouse/publish-tv102'
PUBLISH_WORKFLOW = '.github/workflows/publish-mouse-tv102.yml'
CROSS_WORKFLOW = '.github/workflows/mouse-tv-cross59.yml'
PACKAGE = 'black.mouse.tv'
VERSION = '1.0.2'
APK = 'Mouse-TV-1.0.2-Android.apk'
UNSIGNED = 'Mouse-TV-1.0.2-Android-unsigned.apk'
TAG = 'mouse-tv-android-v1.0.2'
FEED = 'platforms/android/mouse-tv/latest.json'
SIGNER = 'd0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf'
JOBS = {'candidate': 'Mouse TV source, filters and APK', 'native': 'Actual Mouse TV Port, playback and retained controls'}
EXPECTED_TESTS = {'remoteKeyboardEntersEditsAndClosesWithoutTouch', 'themeAndProtectionSurviveActivityRestart',
                  'realPageRequestsRespectFilterAndItsVisibleToggle', 'cursorButtonDpadAndPhysicalMouseReachRealPageTargets',
                  'fullscreenVideoAndBackRestoreBrowserControls',
                  'localApprovalAndSocketDpadOpenRealPageInFullscreen',
                  'directMediaContinuesAfterControllerDisconnectReconnectAndRevoke',
                  'rejectedPairWrongSecretAndReplayCannotControlInstalledTv'}
BASELINE = {
    'applicationId': 'black.mouse.tv', 'version': '1.0.1', 'versionCode': 2,
    'url': 'https://github.com/jeep-jim/OSMINOG-Releases/releases/download/mouse-tv-android-v1.0.1/Mouse-TV-1.0.1-Android.apk',
    'size': 1471713, 'sha256': '66e2fd71ff35bb66b7326b554471146fbcaaca8c6d9b3038cff43347f3277407',
    'signerSha256': SIGNER,
}
CROSS_TESTS = (
    'black.mouse.home.tv.TvCrossDeviceTest#actualPhoneUiPairsSendsMediaSleepsAndControlsActualTvAfterWake',
    'black.mouse.tv.TvCrossReceiverTest#actualPhoneScreenOffLeavesActualTvDecoderRunning',
)


def macos_helper():
    spec = importlib.util.spec_from_file_location('mouse59_for_tv101', Path(__file__).with_name('mouse659-macos-publish.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def write(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def read(path):
    require(Path(path).stat().st_size < 8 * 1024 * 1024, 'Oversized JSON')
    return json.loads(Path(path).read_text())


def command(args, timeout=120, check=True, input_data=None):
    result = subprocess.run([str(a) for a in args], input=input_data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    require(not check or result.returncode == 0, 'Required command failed: ' + Path(str(args[0])).name)
    return result


def api(path, method='GET', data=None, missing=False):
    args = ['gh', 'api', path, '--method', method]
    if data is not None:
        args += ['--input', '-']
    result = command(args, check=False, input_data=None if data is None else json.dumps(data).encode())
    if missing and result.returncode and b'404' in result.stderr:
        return None
    require(result.returncode == 0, 'GitHub API refused ' + method + ' ' + path.split('?')[0])
    return json.loads(result.stdout) if result.stdout.strip() else None


def configure(path):
    pin = read(path)
    require(set(pin) == {'schema', 'template', 'source', 'run', 'attempt', 'workflowSha256', 'artifacts',
                        'existingFeed', 'upgradeBaseline', 'macosPublished', 'cross'}, 'Closed TV source pin required')
    require(pin['schema'] == 'mouse-tv-pin/v2' and pin['template'] is False, 'Unreviewed TV pin')
    require(bool(re.fullmatch('[0-9a-f]{40}', pin['source'] or '')), 'Invalid source')
    require(all(type(pin[k]) is int and pin[k] > 0 for k in ('run', 'attempt')), 'Invalid run/attempt')
    require(bool(re.fullmatch('[0-9a-f]{64}', pin['workflowSha256'] or '')), 'Unpinned workflow')
    require(set(pin['artifacts']) == set(JOBS), 'Build and native evidence both required')
    for item in pin['artifacts'].values():
        require(set(item) == {'id', 'job', 'size', 'sha256', 'files'}, 'Closed artifact pin required')
        require(all(type(item[k]) is int and item[k] > 0 for k in ('id', 'job', 'size')), 'Invalid artifact identity')
        require(item['size'] < 80 * 1024 * 1024 and re.fullmatch('[0-9a-f]{64}', item['sha256']), 'Invalid artifact size/hash')
        require(1 <= len(item['files']) <= 1000, 'Invalid artifact member count')
        for name, meta in item['files'].items():
            require(safe_name(name), 'Unsafe pinned artifact name')
            require(set(meta) == {'size', 'sha256'} and type(meta['size']) is int and 0 <= meta['size'] < 60 * 1024 * 1024
                    and bool(re.fullmatch('[0-9a-f]{64}', meta['sha256'])), 'Invalid pinned member')
    require(pin['artifacts']['candidate']['id'] != pin['artifacts']['native']['id'], 'Distinct artifacts required')
    require(pin['upgradeBaseline'] == BASELINE, 'Exact immutable published TV1 baseline required')
    previous = pin['existingFeed']
    require(type(previous) is dict and set(previous) == {'gitBlobSha', 'size', 'sha256'}
            and previous['gitBlobSha'] == 'c3c8e6fd5a6e8ecd82cb2c8f09c83b0d35b977ea'
            and type(previous['size']) is int and previous['size'] > 0
            and bool(re.fullmatch('[0-9a-f]{64}', previous['sha256'] or '')), 'Exact previous TV feed required')
    require(pin['source']=='1b71c9f853fff49615efd3913d0c980f28456ce8' and pin['macosPublished']['source']=='e36d489649ec10462137078eab041462d30ad69b', 'Unexpected TV or Mac revision')
    cross = pin['cross']
    require(type(cross) is dict and set(cross) == {'run', 'attempt', 'job', 'workflowSha256', 'artifact'}
            and all(type(cross[k]) is int and cross[k] > 0 for k in ('run', 'attempt', 'job'))
            and bool(re.fullmatch('[0-9a-f]{64}', cross['workflowSha256'] or '')), 'Exact two-app source run required')
    item = cross['artifact']
    require(type(item) is dict and set(item) == {'id', 'size', 'sha256', 'files'}
            and all(type(item[k]) is int and item[k] > 0 for k in ('id', 'size'))
            and item['size'] < 80 * 1024 * 1024 and bool(re.fullmatch('[0-9a-f]{64}', item['sha256'] or '')),
            'Exact two-app artifact required')
    require(type(item['files']) is dict and {'cross.json', 'phone-instrumentation.txt', 'tv-instrumentation.txt'} <= set(item['files'])
            and len(item['files']) <= 1000, 'Raw two-app evidence required')
    for name, meta in item['files'].items():
        require(safe_name(name) and set(meta) == {'size', 'sha256'} and type(meta['size']) is int
                and 0 <= meta['size'] < 60 * 1024 * 1024 and bool(re.fullmatch('[0-9a-f]{64}', meta['sha256'])),
                'Invalid cross-app evidence member')
    return pin


def safe_name(name):
    p = PurePosixPath(name)
    return bool(name) and not p.is_absolute() and '\\' not in name and '\0' not in name and all(x not in ('', '.', '..') for x in name.split('/'))


def provenance(pin):
    base = f'repos/{SOURCE_REPO}/actions'
    run = api(f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}')
    require(run['head_sha'] == pin['source'] and run['run_attempt'] == pin['attempt'] and run['status'] == 'completed'
            and run['conclusion'] == 'success' and run['path'] == WORKFLOW and run['event'] in ('push', 'workflow_dispatch')
            and run['head_repository']['full_name'] == SOURCE_REPO and run['head_branch'] == SOURCE_BRANCH,
            'Source run identity or acceptance differs')
    proofs = {'run': run, 'artifacts': {}}
    for kind, item in pin['artifacts'].items():
        job = api(f'{base}/jobs/{item["job"]}')
        artifact = api(f'{base}/artifacts/{item["id"]}')
        expected_name = 'mouse-tv101-candidate' if kind == 'candidate' else f'mouse-tv101-native-{pin["attempt"]}'
        require(job['run_id'] == pin['run'] and job['run_attempt'] == pin['attempt'] and job['head_sha'] == pin['source']
                and job['name'] == JOBS[kind] and job['conclusion'] == 'success', 'Exact successful TV job required')
        require(artifact['name'] == expected_name and not artifact['expired'] and artifact['size_in_bytes'] == item['size']
                and artifact['digest'] == 'sha256:' + item['sha256'] and artifact['workflow_run']['id'] == pin['run']
                and artifact['workflow_run']['head_sha'] == pin['source'], 'Artifact identity, bytes or source differs')
        require(job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'], 'Artifact is from another attempt')
        proofs['artifacts'][kind] = {'job': job, 'artifact': artifact}
    workflow = api(f'repos/{SOURCE_REPO}/contents/{WORKFLOW}?ref={pin["source"]}')
    require(hashlib.sha256(base64.b64decode(workflow['content'])).hexdigest() == pin['workflowSha256'], 'Workflow bytes differ')
    return proofs


def extract(archive, pin, destination):
    require(archive.stat().st_size == pin['size'] and digest(archive) == pin['sha256'], 'Artifact ZIP changed')
    destination.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        require(len(entries) == len({e.filename for e in entries}) and {e.filename for e in entries} == set(pin['files']), 'Artifact members differ')
        require(sum(e.file_size for e in entries) < 100 * 1024 * 1024, 'Oversized artifact contents')
        for entry in entries:
            require(safe_name(entry.filename) and not entry.is_dir() and not entry.flag_bits & 1
                    and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG), 'Unsafe artifact entry')
            raw = bundle.read(entry)
            expected = pin['files'][entry.filename]
            require(len(raw) == expected['size'] and hashlib.sha256(raw).hexdigest() == expected['sha256'], 'Artifact member bytes differ')
            target = destination / entry.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)


def validate_stage(pin, out):
    require(read(out / 'reviewed-pin.json') == pin, 'Reviewed pin changed')
    for kind, item in pin['artifacts'].items():
        folder = out / 'input' / kind
        require({p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()} == set(item['files']), 'Prepared member set changed')
        for name, meta in item['files'].items():
            file = folder / name
            require(not file.is_symlink() and file.stat().st_size == meta['size'] and digest(file) == meta['sha256'], 'Prepared member changed')
    build = read(out / 'input/candidate/build.json')
    require(build['source'] == pin['source'] and build['run'] == pin['run'] and build['attempt'] == pin['attempt']
            and build['applicationId'] == PACKAGE and build['version'] == VERSION and build['versionCode'] == 3
            and build['minSdk'] == 26 and build['targetSdk'] == 35 and build['unsignedRelease'] is True, 'Wrong TV build receipt')
    for name, meta in build['files'].items():
        require(meta == pin['artifacts']['candidate']['files'][name], 'Build receipt does not bind exact APK bytes')
    native = read(out / 'input/native/native.json')
    require(native['source'] == pin['source'] and int(native['run']) == pin['run'] and int(native['attempt']) == pin['attempt']
            and native['passed'] is True and native['androidTvImage'] is True and native['release'] is False
            and native['actualApkInstalled'] is True and native['leanbackLauncherResolved'] is True
            and native['testsPassed'] == len(EXPECTED_TESTS) and len(native.get('tests', [])) == len(EXPECTED_TESTS) and set(native['tests']) == EXPECTED_TESTS
            and native['apkSha256'] == build['files']['app-debug.apk']['sha256']
            and native['testApkSha256'] == build['files']['app-debug-androidTest.apk']['sha256'], 'Actual TV native acceptance required')


def previous_feed(pin):
    value = api(f'repos/{RELEASE_REPO}/contents/{FEED}?ref=main')
    raw = base64.b64decode(value['content'])
    expected = pin['existingFeed']
    require(value['sha'] == expected['gitBlobSha'] and len(raw) == expected['size']
            and hashlib.sha256(raw).hexdigest() == expected['sha256'], 'Published TV1 feed changed')
    feed = json.loads(raw)
    require(all(feed.get(k) == BASELINE[k] for k in ('applicationId', 'version', 'versionCode', 'url', 'size', 'signerSha256'))
            and feed.get('digest') == 'sha256:' + BASELINE['sha256'], 'TV1 feed no longer names the immutable baseline')
    return {'gitBlobSha': value['sha'], 'feed': feed}


def verify_cross_receipt(pin, out):
    cross, directory = pin['cross'], out / 'input/cross'
    proof = read(directory / 'cross.json')
    require(proof.get('schema') == 'mouse659-tv101-cross/v1' and proof.get('source') == pin['source']
            and proof.get('harnessSource') == pin['source'] and str(proof.get('run')) == str(cross['run'])
            and str(proof.get('attempt')) == str(cross['attempt']) and proof.get('passed') is True
            and proof.get('twoInstalledApps') is True and proof.get('phoneDisplayOffVerified') is True
            and proof.get('phoneKeyguardLockedVerified') is True
            and proof.get('physicalPhoneVerified') is False and proof.get('physicalTvVerified') is False,
            'Exact two-installed-app secure-keyguard and screen-off proof required')
    tv = proof.get('tv', {})
    expected = pin['artifacts']['candidate']['files']
    require(tv.get('appSha256') == expected['app-debug.apk']['sha256']
            and tv.get('testSha256') == expected['app-debug-androidTest.apk']['sha256'], 'Cross-app TV bytes differ')
    phone_pin = read(Path(__file__).with_name('mouse-tv102-phone.json'))
    require(phone_pin.get('source') == pin['source'] and proof.get('phone', {}).get('appSha256') == phone_pin.get('debugApkSha256'),
            'Cross-app phone differs from the accepted Android candidate')
    playback = proof.get('tvPlaybackWhilePhoneOff', {})
    require(playback.get('continuedAfterPhoneScreenOff') is True and playback.get('actualVideoRequests', 0) > 0
            and playback.get('afterSeconds', 0) - playback.get('beforeSeconds', 0) > .7,
            'Actual TV playback must progress with the phone display off')
    require(all(proof.get('phoneAfterWake', {}).get(k) is True for k in
                ('phoneDisplayOff', 'phoneKeyguardLocked', 'phoneSecureKeyguardConfigured',
                 'phoneKeyguardUnlockedAfterWake', 'reconnectedAfterWake', 'actualTvPauseObserved', 'actualTvPlayObserved')),
            'Actual phone must remain securely locked during playback, then unlock and control the playing TV')
    require(proof.get('tests') == list(CROSS_TESTS), 'Exact cross-device tests required')
    for file, test in zip(('phone-instrumentation.txt', 'tv-instrumentation.txt'), CROSS_TESTS):
        verify_instrumentation((directory / file).read_text(), test)
    return proof


def prepare_cross(pin, out):
    cross, base = pin['cross'], f'repos/{SOURCE_REPO}/actions'
    run = api(f'{base}/runs/{cross["run"]}/attempts/{cross["attempt"]}')
    require(run['head_sha'] == pin['source'] and run['run_attempt'] == cross['attempt']
            and run['status'] == 'completed' and run['conclusion'] == 'success'
            and run['path'] == CROSS_WORKFLOW and run['head_branch'] == SOURCE_BRANCH
            and run['head_repository']['full_name'] == SOURCE_REPO, 'Two-app workflow has not passed for the exact source')
    job = api(f'{base}/jobs/{cross["job"]}')
    artifact = api(f'{base}/artifacts/{cross["artifact"]["id"]}')
    require(job['run_id'] == cross['run'] and job['run_attempt'] == cross['attempt'] and job['head_sha'] == pin['source']
            and job['name'] == 'Actual phone UI, actual TV MP4 and phone display off' and job['conclusion'] == 'success',
            'Exact successful two-app job required')
    item = cross['artifact']
    require(artifact['name'] == 'mouse659-tv101-cross-' + str(cross['attempt']) and not artifact['expired']
            and artifact['size_in_bytes'] == item['size'] and artifact['digest'] == 'sha256:' + item['sha256']
            and artifact['workflow_run']['id'] == cross['run'] and artifact['workflow_run']['head_sha'] == pin['source']
            and job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'],
            'Cross-app artifact source or attempt differs')
    workflow = api(f'repos/{SOURCE_REPO}/contents/{CROSS_WORKFLOW}?ref={pin["source"]}')
    require(hashlib.sha256(base64.b64decode(workflow['content'])).hexdigest() == cross['workflowSha256'],
            'Cross-app workflow bytes differ')
    write(out / 'cross-provenance.json', {'run': run, 'job': job, 'artifact': artifact})
    archive = out / 'cross.zip'
    with archive.open('xb') as stream:
        result = subprocess.run(['gh', 'api', f'{base}/artifacts/{item["id"]}/zip'], stdout=stream,
                                stderr=subprocess.DEVNULL, timeout=300)
    require(result.returncode == 0, 'Pinned cross-app artifact download failed')
    extract(archive, item, out / 'input/cross')
    verify_cross_receipt(pin, out)


def verify_macos_order(pin, out, fresh=False):
    entry=api(f'repos/{RELEASE_REPO}/contents/channels/mouse/macos-arm64.json?ref=main')
    current=json.loads(base64.b64decode(entry['content']))
    anchor=pin['macosPublished']
    require(current==anchor and current['version']=='6.0.176', 'Mac channel changed')
    run=api(f"repos/{SOURCE_REPO}/actions/runs/{current['sourceRun']}")
    require(run['head_sha']==anchor['source'] and run['conclusion']=='success','Mac build failed')
    raw=public_bytes(current['url'],current['size'])
    require(len(raw)==current['size'] and 'sha256:'+hashlib.sha256(raw).hexdigest()==current['digest'],'Mac release mismatch')
    proof={'anchor':anchor,'feedBlob':entry['sha']}
    if fresh: write(out / 'macos-first.json', proof)
    else: require(read(out / 'macos-first.json')==proof,'Mac proof changed')
    return proof

def prepare(pin, pin_path, out):
    require(not out.exists() or not any(out.iterdir()), 'Fresh private staging directory required')
    out.mkdir(parents=True, exist_ok=True)
    write(out / 'source-provenance.json', provenance(pin))
    for kind, item in pin['artifacts'].items():
        archive = out / (kind + '.zip')
        with archive.open('xb') as stream:
            result = subprocess.run(['gh', 'api', f'repos/{SOURCE_REPO}/actions/artifacts/{item["id"]}/zip'], stdout=stream, stderr=subprocess.DEVNULL, timeout=300)
        require(result.returncode == 0, 'Pinned artifact download failed')
        extract(archive, item, out / 'input' / kind)
    shutil.copyfile(pin_path, out / 'reviewed-pin.json')
    validate_stage(pin, out)
    write(out / 'previous-feed.json', previous_feed(pin))
    prepare_cross(pin, out)
    verify_macos_order(pin, out, fresh=True)
    print('MOUSE_TV_EXACT_SOURCE_AND_NATIVE_ARTIFACTS_VERIFIED')


def build_tools(sdk):
    folder = sdk / 'build-tools/35.0.0'
    tools = {name: folder / name for name in ('aapt2', 'apksigner', 'zipalign')}
    require(all(p.is_file() for p in tools.values()), 'Pinned Android build tools unavailable')
    return tools


def payload(path):
    with zipfile.ZipFile(path) as bundle:
        entries = bundle.infolist()
        require(len(entries) == len({e.filename for e in entries}), 'Duplicate APK entries')
        return {e.filename: hashlib.sha256(bundle.read(e)).hexdigest() for e in entries if not e.is_dir()
                and not re.fullmatch(r'META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))', e.filename, re.I)}


def certificate(signer, apk):
    report = command([signer, 'verify', '--verbose', '--print-certs', apk]).stdout.decode()
    require(re.findall(r'(?m)^Signer #\d+ certificate SHA-256 digest: ([0-9a-f]{64})\s*$', report) == [SIGNER]
            and 'Verified using v2 scheme (APK Signature Scheme v2): true' in report, 'Approved existing signer required')
    return report


def badging(tool, apk):
    report = command([tool, 'dump', 'badging', apk]).stdout.decode()
    require(re.search(r"package: name='black\.mouse\.tv' versionCode='3' versionName='1\.0\.2'", report)
            and 'application-debuggable' not in report and 'android.software.leanback' in report, 'Wrong production TV APK')
    require(re.search(r"(?m)^(?:minSdkVersion|sdkVersion):'26'", report) and "targetSdkVersion:'35'" in report, 'Unexpected SDK contract')
    require("uses-feature: name='android.hardware.touchscreen'" not in report, 'TV must not require a touchscreen')
    manifest = command([tool, 'dump', 'xmltree', '--file', 'AndroidManifest.xml', apk]).stdout.decode()
    require('android.intent.category.LEANBACK_LAUNCHER' in manifest, 'TV launcher missing')
    return report


def sign(pin, out, sdk):
    validate_stage(pin, out)
    tools = build_tools(sdk)
    original = out / 'input/candidate' / UNSIGNED
    badging(tools['aapt2'], original)
    require(command([tools['apksigner'], 'verify', original], check=False).returncode != 0, 'Expected unsigned production artifact')
    command([tools['zipalign'], '-c', '-P', '16', '4', original])
    secret = os.environ.pop('SIGNING_BUNDLE_B64', '')
    require(secret and len(secret) < 1400000, 'Owned Android signing bundle unavailable')
    raw = bytearray(base64.b64decode(''.join(secret.split()), validate=True))
    secret = None
    destination = out / 'signed'
    destination.mkdir()
    pairs = [(original, destination / APK), (out / 'input/candidate/app-release-androidTest.apk', destination / 'app-release-androidTest.apk')]
    with tempfile.TemporaryDirectory(prefix='mouse-tv-sign-', dir=os.environ.get('RUNNER_TEMP')) as temporary:
        folder = Path(temporary)
        folder.chmod(0o700)
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
                allowed = {'OSMINOG-Vision-release.jks', 'STORE_PASSWORD.txt', 'KEY_PASSWORD.txt', 'KEY_ALIAS.txt'}
                entries = bundle.infolist()
                require(len(entries) == 4 and {e.filename for e in entries} == allowed and sum(e.file_size for e in entries) < 1000000, 'Unexpected signing bundle')
                for e in entries:
                    require(not e.is_dir() and not e.flag_bits & 1 and stat.S_IFMT(e.external_attr >> 16) in (0, stat.S_IFREG), 'Unsafe signing bundle')
                    path = folder / e.filename
                    path.write_bytes(bundle.read(e))
                    path.chmod(0o600)
            alias = (folder / 'KEY_ALIAS.txt').read_text().strip()
            require(bool(re.fullmatch('[A-Za-z0-9_.-]{1,128}', alias)), 'Invalid signing alias')
            for source, target in pairs:
                command([tools['apksigner'], 'sign', '--ks', folder / 'OSMINOG-Vision-release.jks', '--ks-key-alias', alias,
                         '--ks-pass', 'file:' + str(folder / 'STORE_PASSWORD.txt'), '--key-pass', 'file:' + str(folder / 'KEY_PASSWORD.txt'),
                         '--v1-signing-enabled', 'false', '--v2-signing-enabled', 'true', '--v3-signing-enabled', 'true', '--v4-signing-enabled', 'false',
                         '--out', target, source], timeout=240)
                require(payload(source) == payload(target), 'Signing changed APK payload')
                (destination / (target.name + '.signature.txt')).write_text(certificate(tools['apksigner'], target))
        finally:
            raw[:] = bytes(len(raw))
    (destination / 'badging.txt').write_text(badging(tools['aapt2'], destination / APK))
    write(destination / 'signed.json', {'apk': {'size': (destination / APK).stat().st_size, 'sha256': digest(destination / APK)},
                                      'testApkSha256': digest(destination / 'app-release-androidTest.apk'), 'signerSha256': SIGNER,
                                      'unsignedSha256': digest(original), 'payloadUnchangedAfterSigning': True})
    print('MOUSE_TV_SIGNED_WITH_EXISTING_ANDROID_CERTIFICATE')


def verify_signed(pin, out, sdk):
    validate_stage(pin, out)
    signed = read(out / 'signed/signed.json')
    apk = out / 'signed' / APK
    require(signed['apk'] == {'size': apk.stat().st_size, 'sha256': digest(apk)} and signed['signerSha256'] == SIGNER
            and signed['testApkSha256'] == digest(out / 'signed/app-release-androidTest.apk')
            and signed['unsignedSha256'] == digest(out / 'input/candidate' / UNSIGNED)
            and signed['payloadUnchangedAfterSigning'] is True, 'Signed package receipt changed')
    tools = build_tools(sdk)
    certificate(tools['apksigner'], apk)
    badging(tools['aapt2'], apk)
    require(payload(apk) == payload(out / 'input/candidate' / UNSIGNED), 'Signed payload changed')
    return signed


def smoke(pin, out, sdk):
    verify_signed(pin, out, sdk)
    source = Path('source').resolve()
    require(command(['git', '-C', source, 'rev-parse', 'HEAD']).stdout.decode().strip() == pin['source']
            and not command(['git', '-C', source, 'diff', '--name-only']).stdout.strip(), 'Exact unchanged source verifier checkout required')
    upgrade(pin, out, sdk)
    os.environ['MOUSE_TV_SOURCE'] = pin['source']
    subprocess.run(['python3', '-B', 'source/tools/mouse-tv-native.py', '--release', '--apks', str(out / 'signed'),
                    '--output', str(out / 'signed/native')], timeout=900, check=True)


def verify_instrumentation(raw, selector):
    require(not any(value in raw for value in ('FAILURES!!!', 'INSTRUMENTATION_FAILED', 'Process crashed', 'shortMsg=')),
            'Instrumentation did not finish successfully')
    require(re.findall(r'OK \((\d+) tests?\)', raw) == ['1'], 'One exact instrumentation method must complete')
    status, passed = {}, []
    for line in raw.splitlines():
        if line.startswith('INSTRUMENTATION_STATUS: ') and '=' in line:
            key, value = line[len('INSTRUMENTATION_STATUS: '):].split('=', 1)
            status[key] = value
        elif line.startswith('INSTRUMENTATION_STATUS_CODE: '):
            if line.strip() == 'INSTRUMENTATION_STATUS_CODE: 0':
                passed.append(status.get('class', '') + '#' + status.get('test', ''))
            status = {}
    require(passed == [selector], 'Instrumentation method missing, substituted or skipped')


def verify_upgrade(pin, out, signed):
    directory = out / 'signed/upgrade1'
    proof = read(directory / 'receipt.json')
    before, after = read(directory / 'before.json'), read(directory / 'after.json')
    require(proof.get('schema') == 'mouse-tv-one-to-two-upgrade/v1' and proof.get('source') == pin['source']
            and proof.get('baseline') == BASELINE and proof.get('candidate') == signed['apk']
            and proof.get('testApkSha256') == signed['testApkSha256'] and proof.get('passed') is True
            and proof.get('physicalTvVerified') is False, 'Exact signed TV1 to TV2 upgrade required')
    for phase, value, version, code, test in (
            ('before', before, '1.0.1', 2, 'seedPublishedOneState'),
            ('after', after, '1.0.2', 3, 'verifyPublishedOneStateAfterUpgrade')):
        require(value.get('schema') == 'mouse-tv-one-to-two-state/v1' and value.get('phase') == phase
                and value.get('fixture') == 'mouse-tv-published-one-upgrade-fixture'
                and value.get('applicationId') == PACKAGE and value.get('version') == version and value.get('versionCode') == code,
                'Upgrade state belongs to the wrong app or version')
        require(all(value.get(key) is True for key in ('lightTheme', 'russianKeyboard', 'filterDisabled',
                'siteExceptionPreserved', 'webViewCookiePreserved', 'passed')) and value.get('physicalTvVerified') is False
                and value.get('nativeFileBytes') == 4099
                and value.get('nativeFileSha256') == hashlib.sha256(bytes((i * 29 + 17) % 251 for i in range(4099))).hexdigest(),
                'Published TV settings, native file or WebView cookie were not preserved')
        require(type(value.get('uid')) is int and value['uid'] > 0 and type(value.get('firstInstallTime')) is int
                and value['firstInstallTime'] > 0, 'Actual package identity metadata missing')
        verify_instrumentation((directory / (phase + '-instrumentation.txt')).read_text(), 'black.mouse.tv.TvUpgradeTest#' + test)
        expected = BASELINE if phase == 'before' else signed['apk']
        require(proof['installed'][phase] == {'size': expected['size'], 'sha256': expected['sha256']},
                'Actually installed TV APK bytes differ')
    require(before['uid'] == after['uid'] and before['firstInstallTime'] == after['firstInstallTime'],
            'TV update replaced the application identity or first install time')
    require(set(proof.get('raw', {})) == {'baseline-signature.txt', 'baseline-badging.txt', 'before-install.txt',
            'before-instrumentation.txt', 'before.json', 'after-install.txt', 'after-instrumentation.txt', 'after.json'},
            'Complete raw TV upgrade evidence required')
    for name, expected in proof['raw'].items():
        require(safe_name(name) and '/' not in name and (directory / name).is_file()
                and {'size': (directory / name).stat().st_size, 'sha256': digest(directory / name)} == expected,
                'Raw TV upgrade evidence changed')
    return proof


def upgrade(pin, out, sdk):
    signed, tools = verify_signed(pin, out, sdk), build_tools(sdk)
    directory = out / 'signed/upgrade1'
    directory.mkdir()
    baseline = directory / 'Mouse-TV-1.0.1-Android.apk'
    raw = public_bytes(BASELINE['url'], BASELINE['size'])
    require(len(raw) == BASELINE['size'] and hashlib.sha256(raw).hexdigest() == BASELINE['sha256'],
            'Immutable public TV1 baseline bytes differ')
    baseline.write_bytes(raw)
    (directory / 'baseline-signature.txt').write_text(certificate(tools['apksigner'], baseline))
    report = command([tools['aapt2'], 'dump', 'badging', baseline]).stdout.decode()
    require(re.search(r"package: name='black\.mouse\.tv' versionCode='2' versionName='1\.0\.1'", report)
            and 'application-debuggable' not in report, 'Production TV1 baseline identity differs')
    (directory / 'baseline-badging.txt').write_text(report)
    installed = {}
    for phase, apk, method in (
            ('before', baseline, 'seedPublishedOneState'),
            ('after', out / 'signed' / APK, 'verifyPublishedOneStateAfterUpgrade')):
        output = command(['adb', 'install', '-r', '-t', apk], timeout=180).stdout.decode()
        require('Success' in output, 'Signed TV in-place install failed')
        (directory / (phase + '-install.txt')).write_text(output)
        if phase == 'before':
            output = command(['adb', 'install', '-r', '-t', out / 'signed/app-release-androidTest.apk'], timeout=180).stdout.decode()
            require('Success' in output, 'Production TV upgrade instrumentation installation failed')
        location = command(['adb', 'shell', 'pm', 'path', PACKAGE]).stdout.decode().strip()
        require(re.fullmatch(r'package:/data/app/[^\s]+/base\.apk', location), 'One actual production TV APK required')
        installed_file = directory / (phase + '-installed.apk')
        command(['adb', 'pull', location.removeprefix('package:'), installed_file], timeout=180)
        installed[phase] = {'size': installed_file.stat().st_size, 'sha256': digest(installed_file)}
        require(installed[phase] == {'size': apk.stat().st_size, 'sha256': digest(apk)}, 'Installed APK differs from signed bytes')
        installed_file.unlink()
        selector = 'black.mouse.tv.TvUpgradeTest#' + method
        output = command(['adb', 'shell', 'am', 'instrument', '-w', '-r', '-e', 'class', selector,
                          PACKAGE + '.test/androidx.test.runner.AndroidJUnitRunner'], timeout=180).stdout.decode()
        (directory / (phase + '-instrumentation.txt')).write_text(output)
        verify_instrumentation(output, selector)
        command(['adb', 'pull', '/sdcard/Android/data/' + PACKAGE + '/files/tv-upgrade-evidence/' + phase + '.json',
                 directory / (phase + '.json')])
        command(['adb', 'shell', 'am', 'force-stop', PACKAGE])
    baseline.unlink()
    raw = {p.name: {'size': p.stat().st_size, 'sha256': digest(p)} for p in directory.iterdir() if p.is_file()}
    write(directory / 'receipt.json', {'schema': 'mouse-tv-one-to-two-upgrade/v1', 'source': pin['source'],
          'baseline': BASELINE, 'candidate': signed['apk'], 'testApkSha256': signed['testApkSha256'],
          'installed': installed, 'raw': raw, 'physicalTvVerified': False, 'passed': True})
    verify_upgrade(pin, out, signed)
    print('MOUSE_TV_PUBLIC1_TO_SIGNED2_DATA_PRESERVATION_VERIFIED')


def public_bytes(url, size_limit):
    require(url.startswith(('https://github.com/jeep-jim/OSMINOG-Releases/releases/download/', 'https://raw.githubusercontent.com/jeep-jim/OSMINOG-Releases/', 'https://mouse.black/')), 'Unexpected public origin')
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mouse-TV-release-verification/1'}), timeout=60) as response:
        require(response.status == 200 and response.geturl().startswith('https://'), 'Public HTTPS download failed')
        if url.startswith('https://mouse.black/'):
            require(response.geturl() == url, 'Website must deliver on the same domain without a redirect')
        raw = response.read(size_limit + 1)
        require(len(raw) <= size_limit, 'Oversized public download')
        return raw


def upload(release, path):
    endpoint = f'https://uploads.github.com/repos/{RELEASE_REPO}/releases/{release}/assets?name={path.name}'
    request = urllib.request.Request(endpoint, data=path.read_bytes(), method='POST', headers={
        'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Content-Type': 'application/octet-stream', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.load(response)


def leaf_map(tree):
    require(tree.get('truncated') is False, 'Complete release tree required')
    return {e['path']: (e['mode'], e['type'], e['sha']) for e in tree['tree'] if e['type'] != 'tree'}


def publish(pin, out, sdk):
    signed = verify_signed(pin, out, sdk)
    upgrade_proof = verify_upgrade(pin, out, signed)
    verify_cross_receipt(pin, out)
    previous_feed(pin)
    verify_macos_order(pin, out)
    native = read(out / 'signed/native/native.json')
    require(native['source'] == pin['source'] and str(native['run']) == os.environ['GITHUB_RUN_ID']
            and str(native['attempt']) == os.environ['GITHUB_RUN_ATTEMPT']
            and native['passed'] is True and native['release'] is True and native['androidTvImage'] is True
            and native['package'] == PACKAGE and native['testsPassed'] == len(EXPECTED_TESTS) and len(native.get('tests', [])) == len(EXPECTED_TESTS)
            and set(native['tests']) == EXPECTED_TESTS and native['physicalTvVerified'] is False
            and native['actualEncryptedTvReceiverVerified'] is True and native['mediaContinuesAfterControllerDisconnect'] is True
            and native['apkSha256'] == signed['apk']['sha256'] and native['testApkSha256'] == signed['testApkSha256'],
            'Actual signed TV native acceptance required')
    publisher = command(['git', 'rev-parse', 'HEAD']).stdout.decode().strip()
    require(publisher == os.environ['GITHUB_SHA'] and os.environ['GITHUB_REPOSITORY'] == RELEASE_REPO
            and os.environ.get('GITHUB_REF') == 'refs/heads/' + PUBLISH_BRANCH
            and os.environ.get('GITHUB_WORKFLOW_REF') == RELEASE_REPO + '/' + PUBLISH_WORKFLOW + '@refs/heads/' + PUBLISH_BRANCH,
            'Wrong publisher checkout or workflow')
    require(not command(['git', 'diff', '--name-only']).stdout.strip(), 'Publisher tracked files changed')
    write(out / 'source-provenance-final.json', provenance(pin))
    base = f'repos/{RELEASE_REPO}'
    require(api(f'{base}/releases/tags/{TAG}', missing=True) is None and api(f'{base}/git/ref/tags/{TAG}', missing=True) is None, 'Immutable TV release already exists')
    release_dir = out / 'release'
    release_dir.mkdir()
    shutil.copyfile(out / 'signed' / APK, release_dir / APK)
    verification = {'schema': 'mouse-tv-release/v1', 'applicationId': PACKAGE, 'version': VERSION, 'versionCode': 3,
                    'minSdk': 26, 'targetSdk': 35, 'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'],
                    'publisher': publisher, 'publisherRun': os.environ['GITHUB_RUN_ID'], 'publisherAttempt': os.environ['GITHUB_RUN_ATTEMPT'],
                    'filename': APK, **signed['apk'], 'signerSha256': SIGNER, 'actualSignedApkEmulatorVerified': True,
                    'physicalTvVerified': False, 'fullAcceptance': False, 'nativeTestsPassed': native['testsPassed'],
                    'actualSigned1To2Upgrade': True, 'upgrade': upgrade_proof,
                    'twoInstalledAppsPhoneScreenOffVerified': True, 'physicalPhoneVerified': False}
    write(release_dir / 'verification.json', verification)
    with zipfile.ZipFile(release_dir / 'mouse-tv101-evidence.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
        for name in ('reviewed-pin.json', 'source-provenance.json', 'source-provenance-final.json',
                     'cross-provenance.json', 'previous-feed.json', 'macos-first.json'):
            archive.write(out / name, name)
        for folder in ('input/native', 'input/cross', 'signed/native', 'signed/upgrade1'):
            for p in (out / folder).rglob('*'):
                if p.is_file():
                    archive.write(p, p.relative_to(out).as_posix())
        for name in ('signed.json', 'badging.txt', APK + '.signature.txt'):
            archive.write(out / 'signed' / name, 'signed/' + name)
    (release_dir / 'SHA256SUMS.txt').write_text(''.join(digest(p) + '  ' + p.name + '\n' for p in sorted(release_dir.iterdir())))
    files = {p.name: {'size': p.stat().st_size, 'sha256': digest(p)} for p in release_dir.iterdir()}
    notes = ('Mouse TV 1.0.2 — предварительная версия для Android TV / Google TV (Android 8+).\n\n'
             'Подтверждённое подключение телефона Mouse по локальной сети, пульт и курсор внутри Mouse TV, открытие найденной ссылки с телефона. '
             'Телевизор воспроизводит поддерживаемое видео самостоятельно; блокировка телефона не отправляет остановку.\n\n'
             'Подписан точный APK из успешного CI, без пересборки. Выполнены проверки установленного приложения на Android TV AVD, включая подписанный пакет. '
             'Проверено обновление подписанной версии1.0.1 с сохранением настроек, локального файла и WebView cookie; две установленные тестовые программы подтвердили продолжение видео при системной PIN-блокировке телефона и управление после разблокировки. '
             'Физический телевизор ещё не проверен. VIDAA/Tizen/webOS этим APK не поддерживаются. Поддержка видео зависит от WebView, кодеков и сайта; удаление всей потоковой рекламы не гарантируется.\n\n'
             f'Исходники: https://github.com/{SOURCE_REPO}/commit/{pin["source"]}\nПроверки: https://github.com/{SOURCE_REPO}/actions/runs/{pin["run"]}\n'
             f'APK SHA-256: {signed["apk"]["sha256"]}\n')
    receipt = {'schema': 'mouse-tv-publication/v1', 'source': pin['source'], 'publisher': publisher, 'files': files, 'published': False, 'feedAdvanced': False}
    write(out / 'receipt.json', receipt)
    release = api(f'{base}/releases', 'POST', {'tag_name': TAG, 'target_commitish': publisher, 'name': 'Mouse TV 1.0.2', 'body': notes,
                                             'draft': True, 'prerelease': True, 'make_latest': 'false'})
    receipt['releaseId'] = release['id']
    write(out / 'receipt.json', receipt)
    for path in sorted(release_dir.iterdir()):
        upload(release['id'], path)
    draft = api(f'{base}/releases/{release["id"]}')
    require({a['name'] for a in draft['assets']} == set(files), 'Draft asset set differs')
    for a in draft['assets']:
        require(a['size'] == files[a['name']]['size'] and a['digest'] == 'sha256:' + files[a['name']]['sha256'], 'Uploaded asset bytes differ')
    api(f'{base}/releases/{release["id"]}', 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
    release = api(f'{base}/releases/{release["id"]}')
    require(not release['draft'] and release['prerelease'] and api(f'{base}/git/ref/tags/{TAG}')['object']['sha'] == publisher, 'Published tag differs')
    receipt['published'] = True
    write(out / 'receipt.json', receipt)
    for a in release['assets']:
        raw = public_bytes(a['browser_download_url'], files[a['name']]['size'])
        require(len(raw) == files[a['name']]['size'] and hashlib.sha256(raw).hexdigest() == files[a['name']]['sha256'], 'Public full-byte verification failed')
    asset = next(a for a in release['assets'] if a['name'] == APK)
    feed = {'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': PACKAGE, 'version': VERSION, 'versionCode': 3,
            'minSdk': 26, 'targetSdk': 35, 'url': asset['browser_download_url'], 'size': signed['apk']['size'], 'digest': 'sha256:' + signed['apk']['sha256'],
            'signerSha256': SIGNER, 'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'],
            'publishedAt': release['published_at'], 'prerelease': True, 'physicalTvVerified': False, 'fullAcceptance': False,
            'actualSignedApkEmulatorVerified': True,
            'notes': 'Mouse TV: компактная клавиатура и строка поиска, подключение телефона по локальной сети, пульт, курсор и отправка ссылки. Совместимое видео воспроизводится телевизором независимо от экрана телефона; сохранены поиск, темы и фильтры.'}
    # The reviewed TV feed is the ONLY change to a fresh main parent. Other platforms stay byte-identical.
    parent = api(f'{base}/git/ref/heads/main')['object']['sha']
    commit = api(f'{base}/git/commits/{parent}')
    before = leaf_map(api(f'{base}/git/trees/{commit["tree"]["sha"]}?recursive=1'))
    require(before.get(FEED) == ('100644', 'blob', pin['existingFeed']['gitBlobSha']), 'Reviewed TV1 feed changed; refuse overwrite')
    raw = (json.dumps(feed, ensure_ascii=False, indent=2) + '\n').encode()
    blob = api(f'{base}/git/blobs', 'POST', {'content': base64.b64encode(raw).decode(), 'encoding': 'base64'})
    tree = api(f'{base}/git/trees', 'POST', {'base_tree': commit['tree']['sha'], 'tree': [{'path': FEED, 'mode': '100644', 'type': 'blob', 'sha': blob['sha']}]})
    after = leaf_map(api(f'{base}/git/trees/{tree["sha"]}?recursive=1'))
    require({k: v for k, v in after.items() if k != FEED} == {k: v for k, v in before.items() if k != FEED} and after[FEED] == ('100644', 'blob', blob['sha']), 'Unrelated release path changed')
    candidate = api(f'{base}/git/commits', 'POST', {'message': 'Publish independent Mouse TV 1.0.2 Android download channel', 'tree': tree['sha'], 'parents': [parent]})
    require(api(f'{base}/git/ref/heads/main')['object']['sha'] == parent, 'Main advanced; preserve concurrent publication')
    api(f'{base}/git/refs/heads/main', 'PATCH', {'sha': candidate['sha'], 'force': False})
    written = api(f'{base}/contents/{FEED}?ref={candidate["sha"]}')
    require(written['sha'] == blob['sha'] and base64.b64decode(written['content']) == raw, 'Feed readback differs')
    receipt.update(feedAdvanced=True, feedCommit=candidate['sha'], allOtherLeavesPreserved=True, feed=feed)
    write(out / 'receipt.json', receipt)
    print('MOUSE_TV_SIGNED_APK_PUBLIC_BYTES_AND_INDEPENDENT_FEED_VERIFIED')


def website(out):
    receipt = read(out / 'receipt.json')
    require(receipt['published'] is True and receipt['feedAdvanced'] is True, 'TV publication incomplete')
    expected = receipt['files'][APK]
    for attempt in range(40):
        try:
            raw = public_bytes('https://mouse.black/downloads.json', 65536)
            catalog = json.loads(raw)
            item = catalog.get('androidTv')
            if item and item['filename'] == APK and item['version'] == VERSION and item['size'] == expected['size'] and item['sha256'] == expected['sha256']:
                require(item['url'] == '/downloads/' + APK, 'Unexpected website URL')
                data = public_bytes('https://mouse.black' + item['url'], expected['size'])
                require(len(data) == expected['size'] and hashlib.sha256(data).hexdigest() == expected['sha256'], 'Website APK bytes differ')
                page = public_bytes('https://mouse.black/', 2 * 1024 * 1024).decode()
                require(APK in page and 'Mouse TV' in page, 'Website TV button not published')
                write(out / 'website.json', {'passed': True, 'url': 'https://mouse.black' + item['url'], **expected,
                                           'catalog': catalog, 'physicalTvVerified': False})
                print('MOUSE_TV_WEBSITE_BUTTON_AND_FULL_APK_BYTES_VERIFIED')
                return
        except (ValueError, KeyError, urllib.error.URLError):
            pass
        time.sleep(15)
    raise ValueError('Website TV delivery not yet verified')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=['prepare', 'sign', 'smoke', 'publish', 'website'], required=True)
    parser.add_argument('--pin', type=Path, default=Path('tools/mouse-tv102-pin.json'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sdk', type=Path, default=Path(os.environ.get('ANDROID_HOME', '/missing-android-sdk')))
    args = parser.parse_args()
    pin = configure(args.pin)
    if args.phase == 'prepare':
        prepare(pin, args.pin, args.output)
    elif args.phase == 'sign':
        sign(pin, args.output, args.sdk)
    elif args.phase == 'smoke':
        smoke(pin, args.output, args.sdk)
    elif args.phase == 'publish':
        publish(pin, args.output, args.sdk)
    else:
        website(args.output)


if __name__ == '__main__':
    main()
