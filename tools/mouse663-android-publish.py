#!/usr/bin/env python3
"""Sign one reviewed Android Home artifact, verify its real launch, publish once."""
import argparse
import base64
import datetime as dt
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
from types import SimpleNamespace
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

SOURCE_REPO = 'jeep-jim/OSMINOG'
RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
SOURCE_BRANCH = 'mouse/android63-viewport'
SOURCE_WORKFLOW = '.github/workflows/mouse-android-home63.yml'
VERSION, CODE, PACKAGE = '6.0.63', 663, 'black.mouse.home'
APK = 'Mouse-Home-6.0.63-Android.apk'
UNSIGNED = 'Mouse-Home-6.0.63-Android-unsigned.apk'
TAG = 'mouse-home-android-v6.0.63'
FEED = 'channels/mouse/home-android.json'
SIGNER = 'd0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf'
PUBLIC_PROBE_SHA = '9d9865dd78ffe299599d91946ede04a545a43c02b3ed9727208c331467d54836'
UNSIGNED_FILES = {UNSIGNED, 'build.json', 'badging.txt', 'manifest.txt', 'SHA256SUMS.txt'}
PAYLOAD_FILES = {APK, 'SHA256SUMS.txt', 'verification.json', 'mouse-home63-evidence.zip'}
JOBS = {'unsigned': ('Android Mouse source, filters, vault and APK', 'ubuntu-24.04'),
        'native': ('Actual Android TV controller and retained Home', 'ubuntu-22.04'),
        'flashLayout': ('Android Mouse source, filters, vault and APK', 'ubuntu-24.04')}
CREDENTIAL_EVIDENCE = {
    'credentials-save-fill': {'saveCallback', 'metadataHasNoSecret', 'explicitSelectCallback', 'actualFilledFormSubmitted'},
    'credentials-cross-origin-frame': {'differentHttpsOriginFrame', 'noSecretFill', 'noVaultUnlock'},
    'credentials-private-navigation': {'privateMetadataBlocked', 'actualSameOriginNavigation', 'staleSelectionRejected'},
}
CREDENTIAL_FILES = {f'screens/home54-evidence/{name}.{ext}' for name in CREDENTIAL_EVIDENCE for ext in ('json', 'png', 'xml')}
# Exact deterministic payloads in the pinned HomeFileInteractionTest:
# upload byte[i]=(19*i+23)%251, download byte[i]=(31*i+7)%251.
WEB_FILE_EVIDENCE = {
    'web-file-input-saf-upload': {
        'bytes': 1048613, 'sha256': '467f627223bc3ab71f8b9cc85f8bd0c63c28c382c26faf472343e65ddf14b144',
        'serverSha256': '467f627223bc3ab71f8b9cc85f8bd0c63c28c382c26faf472343e65ddf14b144', 'requests': 1,
        'selection': 'explicit SAF document via instrumentation activity result',
    },
    'web-cookie-download-saf': {
        'bytes': 1048667, 'sha256': '52e206d80bb69773c3065533009fb6da2cf45ac28a4a48b0b93ce7e3fdc68b2e',
        'expectedSha256': '52e206d80bb69773c3065533009fb6da2cf45ac28a4a48b0b93ce7e3fdc68b2e', 'requests': 1,
        'authenticatedRequests': 1, 'selection': 'explicit SAF destination via instrumentation activity result',
    },
}
WEB_FILE_FILES = {f'screens/home54-evidence/{name}.{ext}' for name in WEB_FILE_EVIDENCE for ext in ('json', 'png', 'xml')}
NATIVE_GROUPS = {
    'instrumentedTests': ('instrumentation.txt', 6, True),
    'avatarTests': ('avatar-instrumentation.txt', 2, False),
    'welcomeTests': ('welcome-instrumentation.txt', 3, True),
    'layoutTests': ('layout-instrumentation.txt', 4, False),
    'tvPortTests': ('tv-port-instrumentation.txt', 3, False),
    'flashNativeTests': ('flash-instrumentation.txt', 6, True),
    'flashDurabilityTests': ('flash-durability-instrumentation.txt', 3, True),
    'iconDecodeTests': ('icon-instrumentation.txt', 3, False),
    'credentialTests': ('credential-instrumentation.txt', 3, False),
    'webFileTests': ('web-file-instrumentation.txt', 2, False),
    'glassTests': ('glass-instrumentation.txt', 1, False),
    'chromeTests': ('chrome-instrumentation.txt', 1, False),
    'viewport63Tests': ('viewport63-instrumentation.txt', 1, False),
    'previews63Tests': ('previews63-instrumentation.txt', 1, False),
    'glassMotion63Tests': ('glass-motion63-instrumentation.txt', 1, False),
    'pullRefresh63Tests': ('pull-refresh63-instrumentation.txt', 1, False),
    'shortsViewportTests': ('shorts-viewport-instrumentation.txt', 1, False),
    'mediaPlaybackTests': ('media-playback-instrumentation.txt', 1, False),
    'promptPresentationTests': ('prompt-presentation-instrumentation.txt', 1, False),
    'pageBoundaryTests': ('boundaries-instrumentation.txt', 1, False),
    'searchTests': ('search-instrumentation.txt', 1, False),
    'updatePolicyTests': ('update-policy-instrumentation.txt', 3, False),
    'updateButtonTests': ('update-instrumentation.txt', 1, False),
}
WELCOME_CAPTURES = {'welcome-language-russian', 'welcome-after-restart', 'welcome-optional-mouse-id',
                    'compact-home-light', 'compact-home-dark', 'compact-settings-dark', 'compact-burrow-flush'}
HOME60_FILES = ({f'screens/home54-evidence/{name}.{ext}' for name in WELCOME_CAPTURES for ext in ('png', 'xml')}
               | {'screens/home54-evidence/welcome-preservation.json', 'screens/home54-evidence/compact-geometry.json',
                  'screens/home54-evidence/flash-process-prepare.json', 'screens/home54-evidence/flash-process-restart.json',
                  'flash-process-stop.json', 'flash-process-prepare-instrumentation.txt', 'flash-process-restore-instrumentation.txt',
                  'after-process-restart.png', 'after-process-restart.xml'})
GLASS_FILES = {'home62-glass.json', 'screens/home54-evidence/home62-glass.json',
               'screens/home54-evidence/home60-surface-files.json',
               'screens/home54-evidence/flash-unified-downloads.json',
               'screens/home54-evidence/flash-desktop-to-android.json',
               'screens/home54-evidence/flash-unified-downloads.png'} | {
                 prefix + 'home62-' + surface + '-' + theme + '.png'
                 for prefix in ('', 'screens/home54-evidence/') for surface in ('page', 'drawer') for theme in ('light', 'dark')}
FLASH_COMPLETION_FILES = {f'screens/home54-evidence/{name}.json' for name in
                          ('flash-background-observation', 'flash-background-screen-off', 'flash-seventeen-file-timing')}
UPDATE_CAPTURES = {'update-install-ready', 'update-install-return-ready', 'update-unknown-sources-before',
                   'update-unknown-sources-after', 'update-system-confirmation', 'update-restored-home', 'update-restored-settings'}
UPDATE_FILES = ({f'{name}.{ext}' for name in UPDATE_CAPTURES for ext in ('png', 'xml')}
                | {f'screens/home54-evidence/{name}.{ext}' for name in ('update-available', 'update-ready') for ext in ('png', 'xml')}
                | {f'screens/home54-evidence/home-update-policy-{name}.json' for name in ('feed', 'archive', 'stream')}
                | {'screens/home54-evidence/update-expectation.json', 'update-fixture.json', 'update-feed.json', 'update-http.json',
                   'update-native-install.json', 'update-replaced-process.json', 'update-before-package.txt', 'update-after-package.txt',
                   'update-preserved-home.json', 'update-restored-workspace.json', 'update-restored-preferences.xml'})
NATIVE_REQUIRED_FILES = ({'receipt.json'} | {item[0] for item in NATIVE_GROUPS.values()} | CREDENTIAL_FILES
                         | WEB_FILE_FILES | HOME60_FILES | GLASS_FILES | FLASH_COMPLETION_FILES | UPDATE_FILES)
TV60_FILES = {f'screens/home54-evidence/{name}.{ext}' for name in
              ('home60-tv-retired-screen', 'home59-tv-phone-control', 'home59-tv-one-click', 'home60-tv-home-return')
              for ext in ('json', 'xml', 'png')}
NATIVE_REQUIRED_FILES |= TV60_FILES
NATIVE_REQUIRED_FILES |= {'screens/home54-evidence/avatar-catalog.json', 'screens/home54-evidence/avatar-native-choice.json'} | {
    f'screens/home54-evidence/{name}.{ext}' for name in ('avatars-first-choice-light', 'avatars-rare-locked-dark') for ext in ('png', 'xml')}
PLATFORM_FILES = {'platform/' + name for name in ('image-provenance.json', 'source.properties', 'package.xml',
                 'build.prop', 'avd-config.ini', 'avd-name.txt', 'runtime-properties.txt', 'context.json')}
NATIVE_REQUIRED_FILES |= PLATFORM_FILES
KEYBOARD_FILES = {'keyboard/' + name for name in ('runtime-properties.txt', 'avd-name.txt', 'before.json',
                 'after.json', 'input-method-before.txt', 'input-method-after.txt', 'keyboard-precondition.json')}
NATIVE_REQUIRED_FILES |= KEYBOARD_FILES
NATIVE_REQUIRED_FILES |= {'home62-chrome.json', 'screens/home54-evidence/home62-chrome.json'}
NATIVE_REQUIRED_FILES |= {prefix + name
    for prefix in ('', 'screens/home54-evidence/')
    for name in ('home62-media-playback.json', 'home62-shorts-viewport.json')} | {
    prefix + 'home62-shorts-viewport-' + theme + '-' + frame + '.png'
    for prefix in ('', 'screens/home54-evidence/')
    for theme in ('light', 'dark') for frame in ('dvh', 'first', 'advanced', 'next')} | {
    'screens/home54-evidence/home62-media-' + frame + '.' + extension
    for frame in ('overview', 'finished') for extension in ('png', 'xml')}
NATIVE_REQUIRED_FILES |= {'home62-owner-design.json', 'screens/home54-evidence/home62-owner-design.json',
    'home62-owner-theme-frames.json', 'screens/home54-evidence/home62-owner-theme-frames.json',
    'home62-boundaries.json', 'screens/home54-evidence/home62-boundaries.json',
    'screens/home54-evidence/avatar-pending-choice-boundary.json'} | {
    prefix + 'home62-boundary-' + orientation + '-' + theme + '-' + kind + '.png'
    for prefix in ('', 'screens/home54-evidence/') for orientation in ('portrait', 'landscape')
    for theme in ('light', 'dark') for kind in ('short', 'long', 'fixed')}
NATIVE_REQUIRED_FILES |= {f'{prefix}{name}.{ext}'
    for prefix in ('', 'screens/home54-evidence/')
    for name in ('home62-owner-grid-light', 'home62-owner-grid-dark', 'home62-owner-overflow-light')
    for ext in ('png', 'xml')}
NATIVE_REQUIRED_FILES |= {'home61-tv-contrast.json', 'screens/home54-evidence/home61-tv-contrast.json'} | {
    prefix + 'home61-tv-' + theme + '-' + tag + '.png'
    for prefix in ('', 'screens/home54-evidence/') for theme in ('light', 'dark')
    for tag in ('intro_title', 'intro_body', 'mouse_title', 'mouse_body', 'other_title', 'other_body')}
NATIVE_REQUIRED_FILES |= {'home61-search.json', 'screens/home54-evidence/home61-search.json'} | {
    prefix + 'home61-search-' + theme + '.png'
    for prefix in ('', 'screens/home54-evidence/') for theme in ('light', 'dark')}
CURRENT63_FILES = {'home63-viewport-proof.json', 'home63-window-previews.json', 'home63-glass-motion.json',
                   'home63-pull-refresh.json', 'home63-pull-refresh-server.json'} | {
    'home63-viewport-' + orientation + '-' + kind + '-' + phase + '.' + ext
    for orientation in ('portrait', 'landscape') for kind in ('fixed', 'sticky')
    for phase in ('initial', 'scrolled') for ext in ('png', 'json')} | {
    'home63-preview-' + phase + '.' + ext
    for phase in ('loaded', 'home', 'restored', 'preloaded', 'selected', 'partition') for ext in ('png', 'xml')} | {
    'home63-preview-cache-' + phase + '.png' for phase in ('original', 'restored')} | {
    'home63-motion-' + theme + '.' + ext for theme in ('light', 'dark') for ext in ('png', 'xml')} | {
    'home63-pull-refresh-' + case + '.json'
    for case in ('top', 'short', 'midpage', 'inner-scroll', 'overscroll-none', 'prevent-default', 'horizontal')} | {
    'home63-pull-refresh-' + case + '-indicator.' + ext for case in ('top', 'short') for ext in ('png', 'xml')}
NATIVE_REQUIRED_FILES |= {prefix + name for prefix in ('', 'screens/home54-evidence/') for name in CURRENT63_FILES}
FLASH_RESTART_BYTES, FLASH_RESTART_OFFSET = 2097243, 1048576
# FlashProcessRestartTest.payload: byte[i]=(19*i+7)%251, 2 MiB + 91 bytes.
FLASH_RESTART_SHA = '5d352492645e20cdf7ec7d4f743a3553fb656894604078260e5f593310b24401'
LIMIT = 768 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def sha(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def positive(value):
    return type(value) is int and value > 0


def unique_json(items):
    value = {}
    for key, item in items:
        require(key not in value, 'Duplicate JSON field: ' + key)
        value[key] = item
    return value


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def read_json(path, limit=8 * 1024 * 1024):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= limit, 'Missing or oversized private stage record')
    return json.loads(path.read_text(), object_pairs_hook=unique_json)


def safe_member(name):
    p = PurePosixPath(name)
    return (isinstance(name, str) and 0 < len(name) <= 240 and not p.is_absolute()
            and str(p) == name and all(part not in ('', '.', '..') for part in p.parts)
            and '\\' not in name and not re.search(r'[\x00-\x1f\x7f:]', name))


def layout_helper():
    spec = importlib.util.spec_from_file_location('home60_layout', Path(__file__).with_name('mouse663-android-layout.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def avatar_helper():
    spec = importlib.util.spec_from_file_location('home60_avatar_evidence', Path(__file__).with_name('mouse660-avatar-evidence.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def glass_helper():
    spec = importlib.util.spec_from_file_location('home60_glass_evidence', Path(__file__).with_name('mouse663-android-glass.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def upgrade_helper():
    spec = importlib.util.spec_from_file_location('home60_production_upgrade', Path(__file__).with_name('mouse663-android-upgrade.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def platform_helper():
    spec = importlib.util.spec_from_file_location('home60_android_platform', Path(__file__).with_name('home60-android-platform.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module




def preflight_helper():
    spec = importlib.util.spec_from_file_location('mouse60_signed_preflight', Path(__file__).with_name('mouse663-android-preflight.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def source63_helper():
    spec = importlib.util.spec_from_file_location('home61_new_evidence', Path(__file__).with_name('mouse663-android-source-evidence.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def media_helper():
    spec = importlib.util.spec_from_file_location('home62_media_evidence', Path(__file__).with_name('home62-media-evidence.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def source_pin(pin):
    """Only the completed signed-preparation anchor may be added after signing."""
    return {key: value for key, value in pin.items() if key != 'signedPreflight'}






def configure(path, publication=True):
    pin = read_json(path)
    require(set(pin) == {'schema', 'scope', 'template', 'enabled', 'readiness', 'version', 'source', 'run', 'attempt', 'workflowSha256',
                         'debugApkSha256', 'artifacts', 'existingFeed', 'upgradeBaseline', 'signedPreflight', 'physicalPhoneVerified', 'fullAcceptance', 'changes'}, 'Closed reviewed pin required')
    require(pin['schema'] == 'mouse-home-android63-pin/v1' and pin['scope'] == 'android-only' and pin['template'] is False
            and pin['enabled'] is True and pin['readiness'] is True and pin['version'] == VERSION,
            'Unreviewed, disabled or unready template cannot sign or publish')
    require(isinstance(pin['source'], str) and re.fullmatch('[0-9a-f]{40}', pin['source']), 'Exact source commit required')
    require(positive(pin['run']) and positive(pin['attempt']) and sha(pin['workflowSha256']) and sha(pin['debugApkSha256']), 'Exact run, attempt and workflow/debug APK digests required')
    require(pin['physicalPhoneVerified'] is False and pin['fullAcceptance'] is False, 'Do not imply physical-phone or complete acceptance')
    require(pin['upgradeBaseline'] == upgrade_helper().BASELINE, 'Immutable signed Home62 upgrade baseline must remain exact')
    if publication:
        preflight_helper().validate_anchor(pin['signedPreflight'])
    else:
        require(pin['signedPreflight'] is None,
                'The preparation pin cannot reuse a completed signed candidate')
    previous = pin['existingFeed']
    require(type(previous) is dict and set(previous) == {'path', 'gitBlobSha', 'size', 'sha256', 'version', 'versionCode', 'signerSha256'}, 'Closed previous-feed pin required')
    require(previous['path'] == FEED and previous['version'] == '6.0.62' and type(previous['versionCode']) is int
            and previous['versionCode'] == 662 and previous['signerSha256'] == SIGNER,
            'Only the reviewed Home62 feed with the existing signer may advance to Home63')
    require(isinstance(previous['gitBlobSha'], str) and re.fullmatch('[0-9a-f]{40}', previous['gitBlobSha'])
            and positive(previous['size']) and previous['size'] <= 65536 and sha(previous['sha256']), 'Exact previous feed bytes required')
    require(type(pin['changes']) is list and 1 <= len(pin['changes']) <= 12
            and all(isinstance(s, str) and 0 < len(s) <= 500 and '\x00' not in s for s in pin['changes']), 'Reviewed release notes required')
    require(type(pin['artifacts']) is dict and set(pin['artifacts']) == set(JOBS), 'Exact unsigned, native and renderer artifacts required')
    for kind, item in pin['artifacts'].items():
        require(type(item) is dict and set(item) == {'job', 'id', 'size', 'sha256', 'files'}, 'Closed artifact pin required')
        require(all(positive(item[k]) for k in ('job', 'id', 'size')) and item['size'] <= LIMIT and sha(item['sha256']), 'Invalid artifact identity or bytes')
        files = item['files']
        require(type(files) is dict and 1 <= len(files) <= 4000 and all(safe_member(n) for n in files), 'Invalid artifact member names')
        require(not any(n.lower().endswith(('.jks', '.keystore', '.p12', '.pem', '.key')) for n in files), 'Private key material cannot enter publication evidence')
        require(sum(m.get('size', LIMIT + 1) for m in files.values() if type(m) is dict and type(m.get('size')) is int) <= LIMIT, 'Artifact expands beyond limit')
        for record in files.values():
            require(type(record) is dict and set(record) == {'size', 'sha256'} and type(record['size']) is int
                    and 0 <= record['size'] <= LIMIT and sha(record['sha256']), 'Exact member size and SHA256 required')
        if kind == 'unsigned':
            require(set(files) == UNSIGNED_FILES, 'Exact five unsigned package and manifest members required')
        elif kind == 'flashLayout':
            require(set(files) == {'mouse61-flash-layout.json', 'mouse61-flash-layout.log'},
                    'Exact renderer proof and raw test log required')
        else:
            require(NATIVE_REQUIRED_FILES | layout_helper().REQUIRED <= set(files), 'All native logs, direct TV, measured glass, welcome, credentials, files, process-death and system-update evidence required')
            require(any(n.startswith('screens/') and n.endswith('.png') for n in files)
                    and any(n.startswith('desktop-flash/') and n.endswith('.png') for n in files), 'Native Home and desktop direct Flash captures required')
    require(pin['artifacts']['unsigned']['id'] != pin['artifacts']['native']['id']
            and pin['artifacts']['unsigned']['job'] != pin['artifacts']['native']['job'], 'Distinct build and native jobs/artifacts required')
    require(pin['artifacts']['flashLayout']['job'] == pin['artifacts']['unsigned']['job']
            and len({item['id'] for item in pin['artifacts'].values()}) == 3,
            'Renderer proof must belong to the same successful build job and a distinct artifact')
    return pin


def api(endpoint, method='GET', payload=None, missing=False):
    require(method in ('GET', 'POST', 'PATCH'), 'Historical release/asset deletion is forbidden')
    args = ['gh', 'api', endpoint, '--method', method]
    if payload is not None:
        args += ['--input', '-']
    result = subprocess.run(args, input=None if payload is None else json.dumps(payload), text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if missing and result.returncode and 'HTTP 404' in result.stderr:
        return None
    require(result.returncode == 0, 'GitHub request failed: ' + endpoint + ' ' + result.stderr[:350])
    return json.loads(result.stdout)


class HTTPSOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require(urllib.parse.urlparse(newurl).scheme == 'https', 'Insecure public redirect refused')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def public_get(url, limit, target=None):
    require(urllib.parse.urlparse(url).scheme == 'https', 'HTTPS download required')
    opener = urllib.request.build_opener(HTTPSOnly())  # No cookies or Authorization header.
    request = urllib.request.Request(url, headers={'User-Agent': 'Mouse-Home63-byte-verifier', 'Accept': 'application/octet-stream'})
    data, h, size = bytearray(), hashlib.sha256(), 0
    with opener.open(request, timeout=120) as response:
        require(response.status == 200, 'Public full GET failed')
        for chunk in iter(lambda: response.read(1024 * 1024), b''):
            size += len(chunk); require(size <= limit, 'Public response exceeds reviewed size'); h.update(chunk)
            if target:
                target.write(chunk)
            elif limit <= 8 * 1024 * 1024:
                data.extend(chunk)
    return {'size': size, 'sha256': h.hexdigest(), 'anonymousFullGet': True}, bytes(data)


def provenance(pin):
    base = f'repos/{SOURCE_REPO}/actions'
    run = api(f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}')
    require(run['id'] == pin['run'] and run['run_attempt'] == pin['attempt'] and run['head_sha'] == pin['source'], 'Source SHA/run/attempt mismatch')
    require(run['repository']['full_name'] == SOURCE_REPO and run['head_repository']['full_name'] == SOURCE_REPO, 'Untrusted source repository')
    require(run['path'] == SOURCE_WORKFLOW and run['head_branch'] == SOURCE_BRANCH and run['event'] in ('push', 'workflow_dispatch'), 'Wrong source workflow or branch')
    require(run['status'] == 'completed' and run['conclusion'] == 'success', 'Entire source workflow must pass')
    result = {'run': run, 'artifacts': {}}
    for kind, item in pin['artifacts'].items():
        job = api(f'{base}/jobs/{item["job"]}')
        artifact = api(f'{base}/artifacts/{item["id"]}')
        name, runner = JOBS[kind]
        require(job['id'] == item['job'] and job['run_id'] == pin['run'] and job['run_attempt'] == pin['attempt'] and job['head_sha'] == pin['source'], 'Job source binding differs')
        require(job['name'] == name and job['labels'] == [runner] and job['status'] == 'completed' and job['conclusion'] == 'success', 'Required build/native job did not pass')
        expected_name = {'unsigned': 'mouse-home63-unsigned', 'native': f'mouse-home63-native-{pin["attempt"]}',
                         'flashLayout': f'mouse-home63-flash-layout-{pin["attempt"]}'}[kind]
        require(artifact['id'] == item['id'] and artifact['name'] == expected_name and artifact['expired'] is False, 'Artifact identity changed or expired')
        require(artifact['size_in_bytes'] == item['size'] and artifact.get('digest') == 'sha256:' + item['sha256'], 'Artifact API size/digest mismatch')
        owner = artifact['workflow_run']
        require(owner['id'] == pin['run'] and owner['head_sha'] == pin['source']
                and owner['repository_id'] == run['repository']['id'] and owner['head_repository_id'] == run['head_repository']['id'], 'Artifact not from approved source run')
        require(job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'], 'Artifact not from approved job attempt')
        result['artifacts'][kind] = {'job': job, 'artifact': artifact}
    workflow_url = f'https://raw.githubusercontent.com/{SOURCE_REPO}/{pin["source"]}/{SOURCE_WORKFLOW}'
    info, _ = public_get(workflow_url, 128 * 1024)
    require(info['sha256'] == pin['workflowSha256'], 'Pinned source workflow bytes changed')
    return result


def extract_artifact(archive, item, out):
    require(archive.stat().st_size == item['size'] and digest(archive) == item['sha256'], 'Downloaded artifact bytes differ')
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        require(len(entries) == len(item['files']) and {e.filename for e in entries} == set(item['files']), 'Artifact member set or duplicate differs')
        for e in entries:
            mode = (e.external_attr >> 16) & 0xffff
            require(safe_member(e.filename) and not e.is_dir() and not e.flag_bits & 1
                    and stat.S_IFMT(mode) in (0, stat.S_IFREG), 'Unsafe artifact entry')
            expected = item['files'][e.filename]
            require(e.file_size == expected['size'], 'Artifact member size differs')
            target = out / e.filename; target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(e) as source, target.open('xb') as destination:
                h, size = hashlib.sha256(), 0
                for chunk in iter(lambda: source.read(1024 * 1024), b''):
                    size += len(chunk); require(size <= expected['size'], 'Expanded member exceeds pin'); h.update(chunk); destination.write(chunk)
            require(size == expected['size'] and h.hexdigest() == expected['sha256'], 'Artifact member digest differs')


def verify_members(directory, files):
    actual = {p.relative_to(directory).as_posix() for p in directory.rglob('*') if p.is_file()}
    require(actual == set(files) and not any(p.is_symlink() for p in directory.rglob('*')), 'Prepared artifact member set changed')
    for name, expected in files.items():
        p = directory / name
        require(p.stat().st_size == expected['size'] and digest(p) == expected['sha256'], 'Prepared artifact member changed: ' + name)


def validate_build(pin, directory):
    build = read_json(directory / 'build.json')
    required = {'schema': 'mouse-home-android-build/v1', 'source': pin['source'], 'run': pin['run'], 'attempt': pin['attempt'],
                'applicationId': PACKAGE, 'version': VERSION, 'versionCode': CODE, 'minSdk': 26, 'targetSdk': 35,
                'unsigned': True, 'filename': UNSIGNED, 'physicalPhoneVerified': False, 'displayName': 'Mouse'}
    require(all(build.get(k) == v and type(build.get(k)) is type(v) for k, v in required.items()), 'Unsigned build identity/receipt mismatch')
    expected = pin['artifacts']['unsigned']['files'][UNSIGNED]
    require(build.get('size') == expected['size'] and build.get('sha256') == expected['sha256'], 'Build receipt does not bind unsigned APK')
    require(set(build.get('abis', [])) >= {'arm64-v8a', 'x86_64'}, 'Real phone and emulator Gecko ABIs required')
    require((directory / 'SHA256SUMS.txt').read_text() == expected['sha256'] + '  ' + UNSIGNED + '\n', 'Unsigned checksum ledger differs')
    badging((directory / 'badging.txt').read_text())
    validate_tv_manifest((directory / 'manifest.txt').read_text())
    avatar_helper().verify_apk(directory / UNSIGNED)
    return build


def validate_native(pin, directory):
    r = read_json(directory / 'receipt.json')
    require(r.get('schema') == 'mouse-home-android-native/v1' and r.get('source') == pin['source']
            and str(r.get('run')) == str(pin['run']) and str(r.get('attempt')) == str(pin['attempt']), 'Native source/run/attempt binding differs')
    require(r.get('passed') is True and r.get('physicalPhoneVerified') is False and r.get('apkSha256') == pin['debugApkSha256'], 'Native APK or pass status differs')
    platform_helper().validate_platform(directory, 'mouse-home60-source')
    platform_helper().validate_software_keyboard(directory, 'mouse-home60-source')
    require(r.get('failedStages') == [], 'Every independent native gate must pass')
    require(all(r.get(key) is True for key in ('avatarChoiceVerified', 'directFlashVerified', 'credentialSaveFillVerified', 'webFileInteractionsVerified',
                                             'glassPageNativeVerified', 'screenSharingRemoved', 'searchAndPasswordEyeVerified', 'actualSettingsUpdateVerified', 'updatePreservesHome', 'updateFixtureOnly', 'referenceLayoutVerified',
                                             'retiredScreenBridgeRefused', 'receivedFlashDownloadsVerified',
                                             'receivedFlashDownloadsSurviveProcessDeath')),
            'Actual file-only Flash, glass pages, Gecko credentials/files and native Settings update gates required')
    require(type(r.get('updateFromCode')) is int and r['updateFromCode'] == 663
            and type(r.get('updateToCode')) is int and r['updateToCode'] == 664 and sha(r.get('updateCandidateSha256')),
            'Native updater must test the isolated higher664 fixture after all663 app tests')
    groups = []
    for key, (filename, expected, minimum) in NATIVE_GROUPS.items():
        count = r.get(key)
        require(type(count) is int and (count >= expected if minimum else count == expected), 'Native test group missing or incomplete: ' + key)
        groups.append((filename, count))
    require(type(r.get('flashProcessRestartTests')) is int and r['flashProcessRestartTests'] == 2
            and r.get('flashCheckpointSurvivesProcessDeath') is True and r.get('flashResumeRequiresNewConsent') is True,
            'Real Flash force-stop, durable checkpoint and renewed approval required')
    groups += [('flash-process-prepare-instrumentation.txt', 1), ('flash-process-restore-instrumentation.txt', 1)]
    require(all(r.get(k) is True for k in ('normalWorkspaceSurvivesProcessDeath', 'themeSurvivesProcessDeath', 'processRestartVisible')), 'Native process-death persistence gates required')
    for filename, count in groups:
        path = directory / filename
        require(path.is_file() and path.stat().st_size <= 8 * 1024 * 1024, 'Missing or oversized raw instrumentation: ' + filename)
        raw = path.read_text(); matches = re.findall(r'(?m)^OK \((\d+) tests?\)\s*$', raw)
        require(matches == [str(count)] and not re.search(r'FAILURES!!!|INSTRUMENTATION_FAILED|Process crashed|INSTRUMENTATION_ABORTED', raw), 'Raw instrumentation result differs: ' + filename)
    for name, checks in CREDENTIAL_EVIDENCE.items():
        evidence = read_json(directory / f'screens/home54-evidence/{name}.json')
        expected = {'schema': 'mouse-gecko-credentials/v1', 'passed': True, 'actualGecko': True,
                    'actualHttps': True, 'certificateExceptionUsed': False, 'actualNativePromptDelegate': True,
                    'actualNativeDialogs': name != 'credentials-cross-origin-frame',
                    'syntheticAccountPasswordFixture': True, 'biometricAuthenticationVerified': False,
                    'physicalPhoneVerified': False}
        require(all(evidence.get(k) == v and type(evidence.get(k)) is type(v) for k, v in expected.items()), 'Credential fixture provenance or actual HTTPS evidence differs: ' + name)
        require(type(evidence.get('checks')) is dict and set(evidence['checks']) == checks
                and all(value is True for value in evidence['checks'].values()), 'Credential origin/privacy assertion did not pass: ' + name)
    for name, expected in WEB_FILE_EVIDENCE.items():
        evidence = read_json(directory / f'screens/home54-evidence/{name}.json')
        require(type(evidence) is dict and set(evidence) == set(expected)
                and all(evidence.get(k) == v and type(evidence.get(k)) is type(v) for k, v in expected.items()),
                'Exact web-file bytes, hashes, one authenticated response or explicit fixture selection differs: ' + name)
    validate_welcome(directory)
    validate_flash_restart(directory)
    spec = importlib.util.spec_from_file_location('mouse663_android_evidence', Path(__file__).with_name('mouse663-android-evidence.py'))
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    tv = reader.verify_tv_port(directory / 'screens/home54-evidence', 'black.mouse.home.debug')
    require(all(r.get(key) == value and type(r.get(key)) is type(value) for key, value in tv.items()),
            'Root native receipt must bind retired phone control and the actual TV sender fixture')
    tv_log = (directory / 'tv-port-instrumentation.txt').read_text()
    expected_tv_tests = {'phoneControlServicesAndPermissionsAreRemoved',
                         'realPhoneUiPairsSendsLinkAndDpadThenReconnectsAfterScreenOff',
                         'savedPairOpensRequestedLinkOnceAndInvalidQrNeverConnects'}
    observed_tv_tests = set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', tv_log))
    require(observed_tv_tests == expected_tv_tests, 'Exact installed TV Port tests are required, not an unrelated three-test pass')
    layout_helper().verify(directory, read_json)
    reader.verify_flash_completion(directory, read_json)
    glass_helper().verify(directory, read_json, r)
    reader.verify_files_and_downloads(directory, read_json)
    candidate_sha = reader.verify_update(pin, directory, read_json)
    require(r['updateCandidateSha256'] == candidate_sha, 'Root native updater digest differs from installed-package evidence')
    avatar_helper().verify_native(directory, read_json)
    source63_helper().verify_native(directory, read_json, r, glass_helper(), layout_helper())
    return r


def validate_welcome(directory):
    evidence = directory / 'screens/home54-evidence'
    welcome = read_json(evidence / 'welcome-preservation.json')
    require(welcome.get('language') == 'ru' and type(welcome.get('languageCatalogCount')) is int and welcome['languageCatalogCount'] == 72
            and positive(welcome.get('normalWindowsPreserved'))
            and all(welcome.get(key) is True for key in ('explicitNativeChoice', 'welcomePersisted', 'activityRestartVerified')),
            'Visible language choice, 72-language catalog and retained workspace required')
    geometry = read_json(evidence / 'compact-geometry.json')
    require(geometry.get('schema') == 'mouse-home57-reference-geometry/v1', 'The retained Android57 geometry must be measured')
    require(all(type(geometry.get(key)) in (int, float) and math.isfinite(geometry[key]) for key in ('density', 'toolbarDp'))
            and geometry['density'] > 0 and 48 - 2 / geometry['density'] <= geometry['toolbarDp'] <= 88 + 2 / geometry['density'],
            'The labeled five-icon header must retain its verified compact bounds')
    fields = ('toolbarPx', 'toolbarTop', 'toolbarLeft', 'toolbarRight', 'contentTop', 'contentBottom', 'roomsTop', 'roomsBottom',
              'addressTop', 'addressBottom', 'sheetLeft', 'sheetRight', 'screenWidth', 'screenHeight', 'sheetBottom')
    require(all(type(geometry.get(key)) is int for key in fields)
            and geometry['toolbarPx'] > 0 and geometry['screenWidth'] > 0 and geometry['screenHeight'] > 0
            and abs(geometry['toolbarPx'] / geometry['density'] - geometry['toolbarDp']) < .01,
            'Actual pixel/density measurements must substantiate the header and search bounds')
    safe = geometry.get('safeInsets')
    require(type(safe) is dict and set(safe) == {'top', 'left', 'right', 'bottom'}
            and all(type(v) is int and v >= 0 for v in safe.values()), 'Actual safe system and cutout insets required')
    require(safe['top'] <= geometry['toolbarTop'] <= safe['top'] + 1
            and geometry['toolbarLeft'] >= safe['left'] and geometry['toolbarRight'] <= geometry['screenWidth'] - safe['right'],
            'The top header must use the real safe insets exactly once')
    require(geometry.get('burrowInsideHeader') is True
            and geometry['toolbarTop'] + geometry['toolbarPx'] <= geometry['roomsTop'] < geometry['roomsBottom']
            <= geometry['contentTop'] < geometry['contentBottom'] <= geometry['addressTop'] < geometry['addressBottom']
            <= geometry['screenHeight'] - safe['bottom'] + 1
            and geometry['addressBottom'] >= geometry['screenHeight'] - safe['bottom'] - 24 * geometry['density'],
            'The measured order must be top Home, rooms, grid and bottom search above system navigation')
    require(0 <= geometry['sheetLeft'] <= 1
            and geometry['screenWidth'] - 1 <= geometry['sheetRight'] <= geometry['screenWidth'] + 1
            and geometry['sheetBottom'] >= geometry['contentBottom'], 'The actual room-management sheet must reach the screen edges')
    layout = layout_helper()
    root, size = layout.capture(evidence, 'compact-home-light')
    require(size == [geometry['screenWidth'], geometry['screenHeight']], 'The compact capture viewport must match its measured geometry')
    package = 'black.mouse.home.debug'
    header = layout.control(root, 'home_toolbar', package)[1]
    rooms = layout.control(root, 'home_rooms_strip', package)[1]
    content = layout.control(root, 'home_content', package)[1]
    address = layout.control(root, 'home_address_bar', package)[1]
    burrow = layout.control(root, 'home_burrow', package)[1]
    require(header == [geometry['toolbarLeft'], geometry['toolbarTop'], geometry['toolbarRight'], geometry['toolbarTop'] + geometry['toolbarPx']]
            and rooms[1::2] == [geometry['roomsTop'], geometry['roomsBottom']]
            and content[1::2] == [geometry['contentTop'], geometry['contentBottom']]
            and address[1::2] == [geometry['addressTop'], geometry['addressBottom']]
            and layout.contains(header, burrow), 'Independent native bounds must match the compact JSON proof')
    cutouts = geometry.get('displayCutoutRects')
    require(type(cutouts) is list and len(cutouts) <= 8, 'Observed display cutout bounds required')
    for row in cutouts:
        cutout = layout.rectangle(row)
        require(header[2] <= cutout[0] or cutout[2] <= header[0] or header[3] <= cutout[1] or cutout[3] <= header[1],
                'The actual header must not intersect a camera cutout')


def validate_flash_restart(directory):
    evidence = directory / 'screens/home54-evidence'
    before = read_json(evidence / 'flash-process-prepare.json')
    stop = read_json(directory / 'flash-process-stop.json')
    after = read_json(evidence / 'flash-process-restart.json')
    require(before.get('fixture') is True and positive(before.get('pid'))
            and type(before.get('checkpointBytes')) is int and before['checkpointBytes'] == FLASH_RESTART_OFFSET
            and type(before.get('totalBytes')) is int and before['totalBytes'] == FLASH_RESTART_BYTES
            and before.get('sha256') == FLASH_RESTART_SHA, 'Exact partial Flash payload/checkpoint required')
    require(type(stop.get('processBefore')) is int and stop['processBefore'] == before['pid']
            and type(stop.get('pidofExitCode')) is int and stop['pidofExitCode'] in (0, 1)
            and stop.get('pidofOutput') == '' and stop.get('forceStopSucceeded') is True, 'Force-stop must actually remove the previous process')
    require(after.get('fixture') is True and type(after.get('processBefore')) is int and after['processBefore'] == before['pid']
            and positive(after.get('processAfter')) and after['processAfter'] != before['pid'], 'Flash restore must run in a different actual process')
    require(type(after.get('resumedOffset')) is int and after['resumedOffset'] == FLASH_RESTART_OFFSET
            and type(after.get('verifiedBytes')) is int and after['verifiedBytes'] == FLASH_RESTART_BYTES
            and after.get('sha256') == FLASH_RESTART_SHA, 'Resumed Flash must publish the exact complete bytes from its acknowledged offset')
    require(all(after.get(key) is True for key in ('freshSourceCapability', 'freshReceiveCapability', 'newPeerApprovalRequired'))
            and after.get('automaticReconnect') is False, 'Restarted Flash requires new capabilities and owner approval')
    require(type(before.get('completedDownloadCount')) is int and before['completedDownloadCount'] == 1
            and type(after.get('receivedDownloadCount')) is int and after['receivedDownloadCount'] == 2
            and after.get('receivedDownloadsSurviveProcessDeath') is True and after.get('receivedDownloadUrisVerified') is True,
            'Completed Flash Downloads and their actual SAF URIs must survive force-stop and remain distinct after the resumed transfer')


def badging(report):
    lines = [line.strip() for line in report.splitlines()]
    packages = [line for line in lines if line.startswith('package:')]
    require(len(packages) == 1 and re.match(r"package:\s+name='black\.mouse\.home'\s+versionCode='663'\s+versionName='6\.0\.63'(?:\s|$)", packages[0]),
            'Wrong or ambiguous Android package/version; downgrade refused')
    for key in ('name', 'versionCode', 'versionName'):
        require(len(re.findall(r"(?:^|\s)" + key + r"='[^']*'", packages[0])) == 1, 'Duplicate package identity/version field')
    # AOSP d228691c8c4e renamed sdkVersion to minSdkVersion. Exactly one
    # spelling may report the actual manifest minimum; neither is a fallback.
    minimum = [line for line in lines if re.match(r'(?:minSdkVersion|sdkVersion)\s*:', line)]
    target = [line for line in lines if re.match(r'targetSdkVersion\s*:', line)]
    require(len(minimum) == 1 and len(target) == 1
            and re.fullmatch(r"(?:minSdkVersion|sdkVersion)\s*:\s*'26'", minimum[0])
            and re.fullmatch(r"targetSdkVersion\s*:\s*'35'", target[0]),
            'SDK contract differs: exactly one minimum 26 and target 35 record required')
    launch = [line for line in lines if line.startswith('launchable-activity:')]
    require(len(launch) == 1 and re.match(r"launchable-activity:\s+name='black\.mouse\.home\.MainActivity'(?:\s|$)", launch[0])
            and len(re.findall(r"(?:^|\s)name='[^']*'", launch[0])) == 1, 'Wrong or ambiguous Android launch activity')
    require('application-debuggable' not in report, 'Release APK must not be debuggable')
    labels = [line for line in lines if re.match(r'application-label(?:-[^:]+)?:', line)]
    require(labels and all(re.fullmatch(r"application-label(?:-[^:]+)?:'Mouse'", line) for line in labels), 'Installed app label must be Mouse')


def validate_tv_manifest(report):
    """Read actual aapt2 XML-tree bytes, independently of source-native pass flags."""
    require(isinstance(report, str) and 0 < len(report.encode('utf-8')) <= 512 * 1024,
            'Actual bounded Android manifest report required')
    namespace = 'http://schemas.android.com/apk/res/android'
    require(re.findall(r'(?m)^\s*N:\s+android=(\S+)(?:\s+\(line=\d+\))?\s*$', report) == [namespace],
            'Exactly one official Android XML namespace binding required')
    attribute_namespace = r'(?:android|http://schemas\.android\.com/apk/res/android)'
    retired = ('PortAccessibility', 'PortNotifications', 'mouse-port',
               'FOREGROUND_SERVICE_MEDIA_PROJECTION', 'FOREGROUND_SERVICE_CONNECTED_DEVICE', 'READ_PHONE_STATE',
               'BIND_ACCESSIBILITY_SERVICE', 'BIND_NOTIFICATION_LISTENER_SERVICE',
               'PortEntryActivity', 'PortActivity', 'PortService', 'HomeShareProvider')
    require(not any(name in report for name in retired), 'Retired phone-control service, entry or permission remains in the APK')
    # Build the actual element ancestry. Metadata attributes and nested fake
    # components cannot impersonate a direct application entry.
    nodes, stack = [], []
    lines = report.splitlines()
    for index, line in enumerate(lines):
        node = re.match(r'^(\s*)E:\s+(\S+)', line)
        if node:
            level = len(node[1])
            while stack and level <= stack[-1]['indent']:
                stack.pop()
            current = {'kind': node[2], 'indent': level, 'parent': stack[-1] if stack else None, 'attributes': []}
            nodes.append(current); stack.append(current)
        elif stack and len(line) - len(line.lstrip()) == stack[-1]['indent'] + 2 and line.lstrip().startswith('A:'):
            stack[-1]['attributes'].append((index, line))
    applications = [node for node in nodes if node['kind'] == 'application']
    require(len(applications) == 1 and applications[0]['parent'] is not None
            and applications[0]['parent']['kind'] == 'manifest', 'Exactly one manifest application required')
    application = applications[0]

    def attributes(node, key):
        pattern = r'^\s*A:\s+' + attribute_namespace + ':' + key + r'(?:\([^)]*\))?=(.*)$'
        return [(index, match[1]) for index, line in node['attributes'] if (match := re.match(pattern, line))]

    def string_attribute(value):
        match = re.fullmatch(r'"([^"\r\n]+)"(?:\s+\(Raw: "\1"\))?\s*', value)
        require(match is not None, 'Unambiguous compiled component name required')
        return match[1]

    components = {}
    for node in nodes:
        if node['kind'] not in ('activity', 'activity-alias', 'service', 'receiver', 'provider'):
            continue
        require(node['parent'] is application, 'Nested component cannot impersonate an installed native entry')
        names = attributes(node, 'name')
        require(len(names) == 1, 'Exactly one direct native component name required')
        name = string_attribute(names[0][1])
        require(name not in components, 'Duplicate installed component')
        node['name_line'] = names[0][0]; components[name] = node
    require(not any('.port.' in name or 'HomeShare' in name for name in components),
            'Retired screen and Port components must not be packaged')
    required = {'black.mouse.home.tv.TvActivity': 'activity',
                'black.mouse.home.flash.FlashActivity': 'activity',
                'black.mouse.home.flash.FlashService': 'service'}
    for name, kind in required.items():
        require(name in components and components[name]['kind'] == kind, 'Required native feature component is absent or has the wrong kind')
        node = components[name]; exported = attributes(node, 'exported')
        require(len(exported) == 1 and re.fullmatch(r'\s*(?:\(type 0x12\)\s*)?(?:0x0+|false)\s*', exported[0][1]),
                'TV and Flash components must explicitly be non-exported')
        if name in required:
            for child in nodes:
                if child['kind'] != 'intent-filter':
                    continue
                parent = child['parent']
                while parent is not None and parent is not node:
                    parent = parent['parent']
                require(parent is not node, 'Private feature must not expose an intent filter')
        if name == 'black.mouse.home.flash.FlashService':
            service_type = attributes(node, 'foregroundServiceType')
            require(len(service_type) == 1 and re.fullmatch(r'\s*(?:\(type 0x11\)\s*)?(?:0x0*1|1)\s*', service_type[0][1]),
                    'Files foreground service must use only dataSync')
    for node in nodes:
        for _, value in attributes(node, 'targetActivity'):
            require(string_attribute(value) not in required, 'An Activity alias must not expose a private feature entry')
    media_helper().verify_manifest(report)


def run(args, timeout=120, allow_failure=False):
    result = subprocess.run([str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    require(allow_failure or result.returncode == 0, 'Required local verification command failed: ' + Path(str(args[0])).name)
    return result


def tools(sdk):
    base = sdk / 'build-tools/36.0.0'
    result = {name: base / name for name in ('aapt2', 'apksigner', 'zipalign')}
    require(all(p.is_file() for p in result.values()), 'Pinned Android build-tools 36.0.0 required')
    return result


def apk_entries(path):
    with zipfile.ZipFile(path) as bundle:
        entries = bundle.infolist()
        require(len(entries) == len({e.filename for e in entries}) and sum(e.file_size for e in entries) < 2 * 1024**3, 'Unsafe APK ZIP entries')
        require(all(safe_member(e.filename.rstrip('/')) and not e.flag_bits & 1 for e in entries), 'Unsafe APK member names')
        names = [entry.filename for entry in entries]
        require(not any(n.startswith('assets/port/') or re.search(r'assets/flash/(?:home-share|port-viewer)[.]', n) for n in names), 'Retired screen assets in APK')
        for name in names:
            if re.fullmatch(r'classes(?:[2-9][0-9]*)?\.dex', name):
                dex = bundle.read(name)
                require(not any(token in dex for token in (b'Lblack/mouse/home/port/', b'Lblack/mouse/home/flash/HomeShare', b'Lblack/mouse/home/ui/HomeSharingOverlay')), 'Retired native screen code in APK')
        return {e.filename: {'size': e.file_size, 'sha256': hashlib.sha256(bundle.read(e)).hexdigest()} for e in entries if not e.is_dir()}


def stage(pin, out):
    stamp = read_json(out / 'prepared.json')
    reviewed = read_json(out / 'reviewed-pin.json')
    require(stamp.get('pinSHA256') == hashlib.sha256(json.dumps(reviewed, sort_keys=True).encode()).hexdigest(), 'Reviewed pin changed after preparation')
    require(source_pin(reviewed) == source_pin(pin), 'Source, gates or signing contract changed after preparation')
    require(reviewed['signedPreflight'] is None, 'Original preparation pin must remain unchanged')
    for kind, item in pin['artifacts'].items():
        verify_members(out / 'input' / kind, item['files'])
    validate_build(pin, out / 'input/unsigned'); validate_native(pin, out / 'input/native')
    source63_helper().verify_flash_layout(out / 'input/flashLayout', out / 'input/unsigned' / UNSIGNED, read_json)
    return stamp


def prepare(pin, pin_path, out):
    require(not out.exists() or not any(out.iterdir()), 'Fresh private publisher stage required')
    out.mkdir(parents=True, exist_ok=True)
    evidence = provenance(pin)
    for kind, item in pin['artifacts'].items():
        archive = out / (kind + '.zip')
        with archive.open('xb') as stream:
            result = subprocess.run(['gh', 'api', f'repos/{SOURCE_REPO}/actions/artifacts/{item["id"]}/zip'], stdout=stream, stderr=subprocess.DEVNULL, timeout=900)
        require(result.returncode == 0, 'Pinned artifact download failed')
        extract_artifact(archive, item, out / 'input' / kind)
    validate_build(pin, out / 'input/unsigned'); validate_native(pin, out / 'input/native')
    source63_helper().verify_flash_layout(out / 'input/flashLayout', out / 'input/unsigned' / UNSIGNED, read_json)
    write_json(out / 'source-provenance.json', evidence)
    shutil.copyfile(pin_path, out / 'reviewed-pin.json')
    write_json(out / 'prepared.json', {'schema': 'mouse-home63-prepared/v1', 'pinSHA256': hashlib.sha256(json.dumps(pin, sort_keys=True).encode()).hexdigest()})
    print('MOUSE_HOME63_EXACT_SOURCE_ARTIFACTS_VERIFIED')


def signature_report(signer, apk):
    result = run([signer, 'verify', '--verbose', '--print-certs', apk])
    report = result.stdout.decode('utf-8', 'strict')
    certs = re.findall(r'(?m)^Signer #\d+ certificate SHA-256 digest: ([0-9a-f]{64})\s*$', report)
    require(certs == [SIGNER] and 'Verified using v2 scheme (APK Signature Scheme v2): true' in report, 'APK signer or v2 authentication mismatch')
    return report


def sign(pin, out, sdk):
    stage(pin, out); t = tools(sdk); source = out / 'input/unsigned' / UNSIGNED
    require(run([t['apksigner'], 'verify', source], allow_failure=True).returncode != 0, 'Expected an unsigned source APK')
    run([t['zipalign'], '-c', '-P', '16', '4', source])
    source_report = run([t['aapt2'], 'dump', 'badging', source]).stdout.decode(); badging(source_report)
    require(source_report == (out / 'input/unsigned/badging.txt').read_text(), 'Source package tool report differs')
    source_manifest = run([t['aapt2'], 'dump', 'xmltree', '--file', 'AndroidManifest.xml', source]).stdout.decode()
    validate_tv_manifest(source_manifest)
    require(source_manifest == (out / 'input/unsigned/manifest.txt').read_text(), 'Actual unsigned manifest differs from source evidence')
    original = apk_entries(source)
    secret = os.environ.pop('SIGNING_BUNDLE_B64', '')
    require(secret and len(secret) <= 1400000, 'Signing bundle unavailable')
    raw = bytearray(base64.b64decode(''.join(secret.split()), validate=True)); secret = None
    require(len(raw) <= 1000000, 'Signing bundle too large')
    release = out / 'release'; release.mkdir()
    destination = release / APK
    with tempfile.TemporaryDirectory(prefix='mouse-home63-sign-', dir=os.environ.get('RUNNER_TEMP')) as temporary:
        keydir = Path(temporary); keydir.chmod(0o700)
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
                allowed = {'OSMINOG-Vision-release.jks', 'STORE_PASSWORD.txt', 'KEY_PASSWORD.txt', 'KEY_ALIAS.txt'}
                entries = bundle.infolist()
                require(len(entries) == 4 and {e.filename for e in entries} == allowed and sum(e.file_size for e in entries) <= 1000000, 'Unexpected signing bundle members')
                for e in entries:
                    require(not e.is_dir() and not e.flag_bits & 1 and stat.S_IFMT(e.external_attr >> 16) in (0, stat.S_IFREG), 'Unsafe signing bundle member')
                    p = keydir / e.filename; p.write_bytes(bundle.read(e)); p.chmod(0o600)
            alias = (keydir / 'KEY_ALIAS.txt').read_text().strip()
            require(re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', alias), 'Invalid signing alias')
            run([t['apksigner'], 'sign', '--ks', keydir / 'OSMINOG-Vision-release.jks', '--ks-key-alias', alias,
                 '--ks-pass', 'file:' + str(keydir / 'STORE_PASSWORD.txt'), '--key-pass', 'file:' + str(keydir / 'KEY_PASSWORD.txt'),
                 '--v1-signing-enabled', 'false', '--v2-signing-enabled', 'true', '--v3-signing-enabled', 'true', '--v4-signing-enabled', 'false',
                 '--out', destination, source], timeout=240)
        finally:
            raw[:] = bytes(len(raw))
    require(apk_entries(destination) == original, 'Signing changed APK payload entries')
    report = signature_report(t['apksigner'], destination)
    package_report = run([t['aapt2'], 'dump', 'badging', destination]).stdout.decode(); badging(package_report)
    signed_manifest = run([t['aapt2'], 'dump', 'xmltree', '--file', 'AndroidManifest.xml', destination]).stdout.decode()
    validate_tv_manifest(signed_manifest)
    require(signed_manifest == source_manifest, 'Signing changed the independently inspected Files/TV manifest')
    (out / 'signed').mkdir(); (out / 'signed/signature.txt').write_text(report); (out / 'signed/badging.txt').write_text(package_report)
    (out / 'signed/manifest.txt').write_text(signed_manifest)
    write_json(out / 'unsigned-entry-sha256.json', original)
    write_json(out / 'signed/apk.json', {'filename': APK, 'size': destination.stat().st_size, 'sha256': digest(destination), 'signerSha256': SIGNER,
                                     'unsignedSha256': digest(source), 'payloadUnchangedAfterSigning': True})
    print('MOUSE_HOME63_EXACT_PAYLOAD_SIGNED_WITH_APPROVED_CERTIFICATE')


def verify_signed(pin, out, sdk):
    stage(pin, out); apk = out / 'release' / APK; r = read_json(out / 'signed/apk.json')
    require(r == {'filename': APK, 'size': apk.stat().st_size, 'sha256': digest(apk), 'signerSha256': SIGNER,
                  'unsignedSha256': pin['artifacts']['unsigned']['files'][UNSIGNED]['sha256'], 'payloadUnchangedAfterSigning': True}, 'Signed artifact changed')
    require(apk_entries(apk) == apk_entries(out / 'input/unsigned' / UNSIGNED), 'Signed APK payload differs from source')
    t = tools(sdk)
    run([t['zipalign'], '-c', '-P', '16', '4', apk])
    signature_report(t['apksigner'], apk); badging(run([t['aapt2'], 'dump', 'badging', apk]).stdout.decode())
    manifest = run([t['aapt2'], 'dump', 'xmltree', '--file', 'AndroidManifest.xml', apk]).stdout.decode()
    validate_tv_manifest(manifest)
    require(manifest == (out / 'signed/manifest.txt').read_text() == (out / 'input/unsigned/manifest.txt').read_text(),
            'Signed Files/TV manifest changed after preparation')
    return r


def wait_for_launcher_home(evidence, deadline, boot_text):
    """Observe the SDK image's automatic first-boot handoff without completing setup."""
    attempts = []
    path = evidence / 'boot-home-readiness.json'

    def read(*arguments):
        seconds = deadline - time.monotonic()
        require(seconds > 0, 'Launcher HOME readiness deadline exceeded')
        return boot_text(*arguments, timeout=min(10, seconds))

    while True:
        resolved = read('shell', 'cmd', 'package', 'resolve-activity', '--brief',
                        '-a', 'android.intent.action.MAIN', '-c', 'android.intent.category.HOME')
        attempt = {'attempt': len(attempts) + 1, 'resolveHome': resolved,
                   'remainingSeconds': max(0, round(deadline - time.monotonic(), 3)), 'provisioning': {}}
        attempts.append(attempt)
        write_json(path, attempts)
        components = [line.strip() for line in resolved.splitlines()
                      if re.fullmatch(r'[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+', line.strip())]
        launcher = len(components) == 1 and re.fullmatch(r'com\.android\.launcher3/[^\s]+', components[0])
        setup = components == ['com.android.sdksetup/.DefaultActivity']
        attempt['state'] = 'launcher' if launcher else 'sdk_setup' if setup else 'unexpected'
        write_json(path, attempts)
        for name, arguments in (
                ('sys.boot_completed', ('getprop', 'sys.boot_completed')),
                ('device_provisioned', ('settings', 'get', 'global', 'device_provisioned')),
                ('user_setup_complete', ('settings', 'get', 'secure', 'user_setup_complete'))):
            attempt['provisioning'][name] = read('shell', *arguments)
            write_json(path, attempts)
        require(launcher or setup, 'Unexpected resolved HOME before signed APK testing: ' + resolved)
        seconds = deadline - time.monotonic()
        require(seconds > 0, 'Launcher HOME readiness deadline exceeded')
        if launcher:
            return components[0]
        # Source6 observed this exact SDKSetup component after boot_completed=1.
        # Wait only for its own transition within the original preparation budget.
        # Never write provisioning settings, launch a substitute HOME or accept setup.
        time.sleep(min(1, seconds))


def prepare_signed_emulator(evidence):
    def adb(*args, **kwargs):
        return run(['adb', *args], **kwargs).stdout.decode('utf-8', 'replace')
    deadline = time.monotonic() + 120
    recovered = False; healthy = 0; index = 0; transport_epoch = 0
    transport_failure = re.compile(r'device offline|waiting for device|(?:^|\n)(?:adb: )?(?:error: )?closed\s*$|unexpected EOF', re.I)
    def remaining(cap):
        seconds = deadline - time.monotonic()
        require(seconds > 0, 'Emulator readiness deadline exceeded')
        return min(cap, seconds)
    def boot_command(*args, timeout=30, allow_failure=False):
        # Only pre-install observations use this helper. App installation,
        # launch, interaction and observed-dialog actions are never retried.
        nonlocal healthy, transport_epoch
        while True:
            timed_out = None
            try:
                result = run(['adb', *args], timeout=remaining(timeout), allow_failure=True)
                if result.returncode == 0:
                    return result
                output = result.stdout
            except subprocess.TimeoutExpired as error:
                timed_out = error; output = error.stdout or b''
            message = output.decode('utf-8', 'replace')
            if not transport_failure.search(message):
                if timed_out is not None:
                    raise timed_out
                require(allow_failure, 'Pre-install ADB observation failed: ' + ' '.join(args))
                return result
            transport_epoch += 1; healthy = 0
            write_json(evidence / f'boot-transport-{transport_epoch}.json', {'command': list(args),
                       'returnCode': None if timed_out is not None else result.returncode,
                       'timedOut': timed_out is not None, 'output': message})
            for operation, cap in ((('reconnect', 'offline'), 10), (('wait-for-device',), 20)):
                try:
                    recovery = run(['adb', *operation], timeout=remaining(cap), allow_failure=True)
                    record = {'returnCode': recovery.returncode, 'timedOut': False, 'output': recovery.stdout.decode('utf-8', 'replace')}
                except subprocess.TimeoutExpired as error:
                    record = {'returnCode': None, 'timedOut': True, 'output': (error.stdout or b'').decode('utf-8', 'replace')}
                write_json(evidence / f'boot-transport-{transport_epoch}-{operation[0]}.json', record)
                require(record['timedOut'] or record['returnCode'] == 0 or transport_failure.search(record['output']), 'Unexpected ADB recovery failure')
            time.sleep(min(.25, max(0, deadline - time.monotonic())))
    def boot_text(*args, **kwargs):
        return boot_command(*args, **kwargs).stdout.decode('utf-8', 'replace')
    boot_text('wait-for-device', timeout=30)
    require(boot_text('shell', 'getprop', 'ro.kernel.qemu').strip() == '1', 'Actual Android emulator required')
    require(boot_text('shell', 'getprop', 'ro.build.version.sdk').strip() == '36', 'Android36 emulator required')
    require(boot_text('shell', 'getprop', 'sys.boot_completed').strip() == '1', 'Emulator boot is incomplete')
    (evidence / 'device-display.txt').write_text(boot_text('shell', 'wm', 'size') + boot_text('shell', 'wm', 'density'))
    adb('shell', 'input', 'keyevent', 'KEYCODE_WAKEUP', timeout=remaining(10))
    adb('shell', 'wm', 'dismiss-keyguard', timeout=remaining(10))
    (evidence / 'boot-logcat.txt').write_text(boot_text('logcat', '-d', '-b', 'all'))
    (evidence / 'boot-last-anr.txt').write_text(boot_text('shell', 'dumpsys', 'activity', 'lastanr'))
    home = wait_for_launcher_home(evidence, deadline, boot_text)
    while time.monotonic() < deadline:
        index += 1
        remote = f'/sdcard/mouse-home63-boot-{index}.xml'
        adb('shell', 'rm', '-f', remote, timeout=remaining(10))
        observed_transport_epoch = transport_epoch
        phase = 'dump'
        try:
            dumped = boot_command('shell', 'uiautomator', 'dump', remote, timeout=30, allow_failure=True)
            write_json(evidence / f'boot-dump-{index}.json', {'returnCode': dumped.returncode, 'output': dumped.stdout.decode('utf-8', 'replace')})
            phase = 'read'
            readback = boot_command('shell', 'cat', remote, timeout=10, allow_failure=True)
            xml = readback.stdout.decode('utf-8', 'replace')
            write_json(evidence / f'boot-read-{index}.json', {'returnCode': readback.returncode, 'output': xml})
            if transport_epoch != observed_transport_epoch or readback.returncode != 0 or not xml.strip():
                healthy = 0; time.sleep(min(1, max(0, deadline - time.monotonic()))); continue
            (evidence / f'boot-window-{index}.xml').write_text(xml)
            tree = ET.fromstring(xml); nodes = list(tree.iter('node'))
            if tree.tag != 'hierarchy' or not nodes:
                healthy = 0; time.sleep(min(1, max(0, deadline - time.monotonic()))); continue
        except (subprocess.TimeoutExpired, ET.ParseError) as error:
            partial = getattr(error, 'stdout', None)
            write_json(evidence / f'boot-unavailable-{index}.json', {'phase': phase, 'reason': type(error).__name__,
                       'output': partial.decode('utf-8', 'replace') if isinstance(partial, bytes) else ''})
            healthy = 0; time.sleep(min(1, max(0, deadline - time.monotonic()))); continue
        titles = [n.get('text') for n in nodes if n.get('resource-id') == 'android:id/alertTitle']
        close = [n for n in nodes if n.get('resource-id') == 'android:id/aerr_close']
        if titles:
            require(titles == ["Quickstep isn't responding"] and len(close) == 1 and not recovered,
                    'Unexpected or repeated emulator dialog before signed APK testing')
            screenshot = run(['adb', 'exec-out', 'screencap', '-p'], timeout=remaining(30)).stdout
            require(screenshot.startswith(b'\x89PNG\r\n\x1a\n'), 'Launcher ANR screenshot missing')
            (evidence / 'boot-launcher-anr.png').write_bytes(screenshot)
            bounds = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', close[0].get('bounds', ''))
            require(bounds is not None, 'Observed launcher close button bounds missing')
            x1, y1, x2, y2 = map(int, bounds.groups())
            require(x2 > x1 and y2 > y1, 'Observed launcher close button bounds invalid')
            adb('shell', 'input', 'tap', str((x1 + x2) // 2), str((y1 + y2) // 2), timeout=remaining(10))
            restarted = adb('shell', 'am', 'start', '-W', '-a', 'android.intent.action.MAIN',
                            '-c', 'android.intent.category.HOME', '-n', home, timeout=remaining(45))
            (evidence / 'boot-home-restart.txt').write_text(restarted)
            require('Status: ok' in restarted and 'Error:' not in restarted, 'Emulator launcher restart failed')
            recovered = True; healthy = 0
        else:
            require(not close and not any(n.get('package') == 'android' for n in nodes), 'Unexpected system modal before signed APK testing')
            require(any(n.get('package') == 'com.android.launcher3' for n in nodes), 'Emulator launcher is not visibly ready')
            healthy += 1
            if healthy == 2:
                write_json(evidence / 'emulator-ready.json', {'responsiveDumps': 2, 'bootLauncherRecovered': recovered})
                return
        time.sleep(min(1, max(0, deadline - time.monotonic())))
    raise ValueError('Emulator did not become responsive before signed APK testing')


def signed_hierarchy_reader(evidence):
    """Reuse the upgrade's fresh, bounded observations without repeating UI actions."""
    helper = upgrade_helper()
    sequence = 0

    def command(*args, **kwargs):
        return run(['adb', *args], **kwargs)

    def hierarchy(deadline=None):
        nonlocal sequence
        end = time.monotonic() + 35 if deadline is None else deadline
        sequence += 1
        raw, _ = helper.fresh_hierarchy(command, evidence, sequence, end)
        return raw

    return hierarchy


def signed_smoke(pin, out, sdk):
    meta = verify_signed(pin, out, sdk); evidence = out / 'signed'; receipt = {**meta, 'schema': 'mouse-home63-signed-native/v1', 'passed': False, 'physicalPhoneVerified': False}
    def adb(*args, **kwargs):
        return run(['adb', *args], **kwargs).stdout.decode('utf-8', 'replace')
    hierarchy = signed_hierarchy_reader(evidence)
    def wait_for(tag):
        end = time.monotonic() + 35
        while time.monotonic() < end:
            xml = hierarchy(end)
            root = ET.fromstring(xml)
            matches = [e for e in root.iter('node') if (e.get('resource-id', '').split('/')[-1].startswith(tag[:-1]) if tag.endswith('*') else e.get('resource-id', '').split('/')[-1] == tag)]
            if matches:
                return xml, matches[0]
            time.sleep(min(1, max(0, end - time.monotonic())))
        raise ValueError('Signed APK native control missing: ' + tag)
    def capture(name):
        image = run(['adb', 'exec-out', 'screencap', '-p']).stdout
        require(image.startswith(b'\x89PNG\r\n\x1a\n') and len(image) > 1000, 'Native screenshot missing')
        (evidence / (name + '.png')).write_bytes(image); (evidence / (name + '.xml')).write_text(hierarchy())
    def click(tag):
        if tag in ('home_menu', 'home_burrow', 'home_quick_tv', 'home_quick_flash', 'home_quick_theme'):
            current = ET.fromstring(hierarchy())
            if not any(n.get('resource-id', '').split('/')[-1] == tag for n in current.iter('node')):
                click('home_windows')
        _, node = wait_for(tag); bounds = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', node.get('bounds', ''))
        require(bounds is not None, 'Native control bounds unavailable')
        x1, y1, x2, y2 = map(int, bounds.groups()); require(x2 > x1 and y2 > y1, 'Invalid native target')
        adb('shell', 'input', 'tap', str((x1 + x2) // 2), str((y1 + y2) // 2))
    def wait_gone(tag):
        end = time.monotonic() + 35
        while time.monotonic() < end:
            if not any(node.get('resource-id', '').split('/')[-1] == tag for node in ET.fromstring(hierarchy(end)).iter('node')):
                return
            time.sleep(min(1, max(0, end - time.monotonic())))
        raise ValueError('Signed APK native control did not close: ' + tag)
    def avatar_state(tag, **expected):
        end = time.monotonic() + 35
        while time.monotonic() < end:
            tree = ET.fromstring(hierarchy(end))
            try:
                return avatar_helper().node(tree, tag, PACKAGE, **expected)
            except ValueError:
                time.sleep(min(.3, max(0, end - time.monotonic())))
        raise ValueError('Signed avatar control did not reach the required state: ' + tag)
    def scroll_to_avatar(tag):
        for _ in range(8):
            if any(node.get('resource-id', '').split('/')[-1] == tag for node in ET.fromstring(hierarchy()).iter('node')):
                return
            grid = avatar_state('avatar_grid')
            x1, y1, x2, y2 = map(int, re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', grid.get('bounds')).groups())
            require(x2 > x1 and y2 - y1 > 40, 'Actual avatar scroll region unavailable')
            adb('shell', 'input', 'swipe', str((x1 + x2) // 2), str(y2 - 12), str((x1 + x2) // 2), str(y1 + 12), '400')
            time.sleep(.3)
        raise ValueError('Reviewed rare avatar not visible after bounded native scrolling')
    try:
        prepare_signed_emulator(evidence)
        platform_helper().capture_platform(evidence, 'mouse-home60-signed')
        platform_helper().prepare_software_keyboard(evidence, 'mouse-home60-signed')
        adb('logcat', '-c')
        adb('install', '--no-streaming', str(out / 'release' / APK), timeout=240)
        installed = adb('shell', 'dumpsys', 'package', PACKAGE); (evidence / 'installed-package.txt').write_text(installed)
        require(re.search(r'\bversionCode=663\b', installed) and re.search(r'\bversionName=6\.0\.63\b', installed)
                and not re.search(r'flags=\[[^\]]*\bDEBUGGABLE\b', installed), 'Installed release package differs')
        started = adb('shell', 'am', 'start', '-W', '-n', PACKAGE + '/black.mouse.home.MainActivity')
        (evidence / 'launch.txt').write_text(started)
        require('Status: ok' in started and 'Error:' not in started, 'Signed APK launch failed')
        wait_for('welcome_screen'); wait_for('welcome_continue'); capture('00-signed-welcome')
        click('welcome_language_en'); capture('00b-signed-language-choice'); click('welcome_continue')
        wait_for('avatar_picker'); avatar_state('avatar_choose', enabled=False); capture('00c-signed-avatar-first')
        click('avatar_mouse-m01-erik'); avatar_state('avatar_mouse-m01-erik', checked=True)
        avatar_state('avatar_choose', enabled=True); capture('00d-signed-avatar-selected')
        click('avatar_choose'); wait_gone('avatar_picker')
        wait_for('home_address'); wait_for('home_burrow'); capture('01-signed-home')
        wait_for('home_grid'); wait_for('home_rooms_strip'); wait_for('home_private_toggle')
        layout_helper().reference_snapshot(ET.fromstring(hierarchy()), PACKAGE)
        click('home_quick_tv'); wait_for('tv_port'); wait_for('tv_scan')
        capture('01a-signed-tv-entry'); capture('01b-signed-tv-port')
        require(not any('mouse-port' in node.get('text', '') or 'PortAccessibility' in node.get('text', '')
                        for node in ET.fromstring(hierarchy()).iter('node')), 'Retired phone-control UI reappeared')
        adb('shell', 'input', 'keyevent', '4')
        wait_for('home_address')
        click('home_menu'); click('home_rooms'); wait_for('room_*'); capture('02-signed-rooms'); adb('shell', 'input', 'keyevent', '4')
        click('home_menu'); click('home_windows'); wait_for('new_window'); capture('03-signed-windows'); click('new_window'); wait_for('home_address')
        before_pid = adb('shell', 'pidof', PACKAGE).strip()
        require(re.fullmatch('[1-9][0-9]*', before_pid), 'One production main process required before restart')
        adb('shell', 'am', 'force-stop', PACKAGE)
        stopped = run(['adb', 'shell', 'pidof', PACKAGE], allow_failure=True)
        require(stopped.returncode in (0, 1) and not stopped.stdout.strip(), 'Signed production process survived force-stop')
        write_json(evidence / 'process-stop.json', {'processBefore': int(before_pid), 'pidofExitCode': stopped.returncode,
                                                 'pidofOutput': stopped.stdout.decode().strip(), 'forceStopSucceeded': True})
        adb('shell', 'am', 'start', '-W', '-n', PACKAGE + '/black.mouse.home.MainActivity')
        wait_for('home_address'); capture('04-signed-restart')
        after_pid = adb('shell', 'pidof', PACKAGE).strip()
        require(re.fullmatch('[1-9][0-9]*', after_pid) and after_pid != before_pid, 'A new production process must restore Home')
        require(not any(node.get('resource-id', '').split('/')[-1] == 'welcome_screen' for node in ET.fromstring(hierarchy()).iter('node')),
                'Completed welcome must not return after process death')
        require(not any(node.get('resource-id', '').split('/')[-1] == 'avatar_picker' for node in ET.fromstring(hierarchy()).iter('node')),
                'Completed avatar introduction must not return after process death')
        click('home_menu'); click('home_account'); click('profile_choose_mouse'); wait_for('avatar_picker')
        avatar_state('avatar_mouse-m01-erik', checked=True); avatar_state('avatar_choose', enabled=True)
        capture('04a-signed-avatar-restored')
        scroll_to_avatar('avatar_mouse-m10-lev'); click('avatar_mouse-m10-lev')
        avatar_state('avatar_mouse-m10-lev', checked=True); avatar_state('avatar_choose', enabled=False)
        capture('04b-signed-avatar-rare-locked'); click('avatar_skip'); wait_gone('avatar_picker')
        click('home_menu'); click('home_account'); click('profile_choose_mouse'); wait_for('avatar_picker')
        avatar_state('avatar_mouse-m01-erik', checked=True); avatar_state('avatar_choose', enabled=True)
        capture('04c-signed-avatar-unchanged'); click('avatar_skip'); wait_gone('avatar_picker')
        errors = adb('logcat', '-d', '-s', 'AndroidRuntime:E')
        require('FATAL EXCEPTION' not in errors and 'Process: ' + PACKAGE not in errors, 'Signed release crashed')
        receipt.update(actualSignedApkInstalled=True, firstLaunchWelcomeVisible=True, explicitLanguageChoice=True,
                       nativeTvPortVisible=True, retiredPhoneControlAbsent=True, physicalTvVerified=False,
                       welcomeNotRepeatedAfterRestart=True, nativeHomeVisible=True, topHomeVisible=True, newWindowVisible=True,
                       processRestartVisible=True, processIdBefore=int(before_pid), processIdAfter=int(after_pid), emulatorApi=36)
        selected = next(item for item in avatar_helper().catalog()[1]['items'] if item['presetId'] == 'mouse-m01-erik')
        receipt.update(firstLaunchAvatarVisible=True, nativeAvatarSelected=True, avatarPreservedAfterProcessDeath=True,
                       avatarRareDisabled=True, avatarCancelPreservesChoice=True, nativeDirectTvEntryVisible=True,
                       avatarCollection=avatar_helper().COLLECTION, avatarPresetId=selected['presetId'], avatarSha256=selected['sha256'])
        avatar_helper().verify_signed(evidence, receipt)
        receipt['passed'] = True
    finally:
        (evidence / 'runtime-errors.txt').write_text(adb('logcat', '-d', '-s', 'AndroidRuntime:E', allow_failure=True))
        write_json(evidence / 'receipt.json', receipt)
    print('MOUSE_HOME63_PRODUCTION_SIGNED_APK_NATIVE_LAUNCH_PASSED')


def public_services(pin, out):
    url = f'https://raw.githubusercontent.com/{SOURCE_REPO}/{pin["source"]}/infra/mouse-services/public-probe.py'
    record, data = public_get(url, 65536)
    require(record['size'] == 5780 and record['sha256'] == PUBLIC_PROBE_SHA, 'Public probe differs from reviewed code')
    script = out / 'public-probe.py'; script.write_bytes(data)
    run([sys.executable, '-B', script, '--output', out / 'public-services.json', '--require-ready', '--require-connections', '--require-avatars'], timeout=75)
    result = read_json(out / 'public-services.json')
    require(result.get('ready') is True and result.get('avatarPresetsRequired') is True
            and result.get('connectionRequestsRequired') is True
            and all(result.get('identity', {}).get(key) is True for key in ('avatarPresetsReady', 'pinnedIssuerMatches', 'connectionRequestsReady'))
            and all(type(result.get(k)) is int and result[k] == 0 for k in ('accountsCreated', 'transferRoomsCreated', 'filesUploaded')),
            'Pinned Mouse ID/avatar/Flash read-only readiness missing')
    return result


def require_unused_tag():
    base = f'repos/{RELEASE_REPO}'
    require(api(f'{base}/git/ref/tags/{TAG}', missing=True) is None and api(f'{base}/releases/tags/{TAG}', missing=True) is None, 'Immutable Home63 tag/release already exists')
    for page in range(1, 21):
        rows = api(f'{base}/releases?per_page=100&page={page}')
        require(not any(row['tag_name'] == TAG for row in rows), 'Existing Home63 draft will not be overwritten')
        if len(rows) < 100:
            return
    raise ValueError('Release inventory exceeds bounded check')


def upload(release_id, path):
    url = f'https://uploads.github.com/repos/{RELEASE_REPO}/releases/{release_id}/assets?name=' + urllib.parse.quote(path.name, safe='')
    request = urllib.request.Request(url, data=path.read_bytes(), method='POST', headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
             'Accept': 'application/vnd.github+json', 'Content-Type': 'application/octet-stream', 'X-GitHub-Api-Version': '2022-11-28'})
    with urllib.request.urlopen(request, timeout=600) as response:
        value = json.load(response)
    require(value.get('name') == path.name and value.get('state') == 'uploaded', 'Asset upload result differs')


def verify_release(release, publisher, files, notes, draft):
    require(release.get('tag_name') == TAG and release.get('target_commitish') == publisher and release.get('draft') is draft
            and release.get('prerelease') is True and release.get('body') == notes
            and release.get('name') == 'Mouse · Android 6.0.63', 'Release identity/status changed')
    assets = release['assets']
    require(len(assets) == len(PAYLOAD_FILES) and {a['name'] for a in assets} == PAYLOAD_FILES, 'Immutable asset set differs')
    for asset in assets:
        expected = files[asset['name']]
        require(asset['state'] == 'uploaded' and asset['size'] == expected['size'] and asset.get('digest') == 'sha256:' + expected['sha256'], 'Published asset digest differs')
        if not draft:
            require(asset['browser_download_url'] == f'https://github.com/{RELEASE_REPO}/releases/download/{TAG}/{asset["name"]}', 'Public asset URL differs')


def require_existing_feed(pin, parent, entries):
    previous = pin['existingFeed']
    require(entries.get(FEED) == ('100644', 'blob', previous['gitBlobSha']),
            'Existing Home Android feed differs from the reviewed predecessor; refusing creation, replacement or downgrade')
    item = api(f'repos/{RELEASE_REPO}/contents/{FEED}?ref={parent}')
    require(item.get('type') == 'file' and item.get('path') == FEED and item.get('sha') == previous['gitBlobSha']
            and item.get('size') == previous['size'] and item.get('encoding') == 'base64'
            and isinstance(item.get('content'), str) and len(item['content']) <= 100000, 'Previous feed content identity differs')
    raw = base64.b64decode(''.join(item['content'].split()), validate=True)
    require(len(raw) == previous['size'] and hashlib.sha256(raw).hexdigest() == previous['sha256'], 'Previous feed exact bytes differ')
    value = json.loads(raw, object_pairs_hook=unique_json)
    expected = {'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': PACKAGE,
                'version': previous['version'], 'versionCode': previous['versionCode'], 'signerSha256': SIGNER}
    require(type(value) is dict and all(value.get(k) == v and type(value.get(k)) is type(v) for k, v in expected.items())
            and value['versionCode'] < CODE, 'Previous Home version, package or signing identity differs')
    return value


def leaf_map(tree):
    require(tree.get('truncated') is False, 'Complete release tree required')
    return {e['path']: (e['mode'], e['type'], e['sha']) for e in tree['tree'] if e['type'] != 'tree'}


def activate_feed(pin, release, files, out):
    base = f'repos/{RELEASE_REPO}'
    # A fresh main parent plus non-force update is a compare-and-swap lease:
    # concurrent commits make this candidate a non-fast-forward and are refused.
    parent = api(f'{base}/git/ref/heads/main')['object']['sha']
    commit = api(f'{base}/git/commits/{parent}'); before = leaf_map(api(f'{base}/git/trees/{commit["tree"]["sha"]}?recursive=1'))
    require_existing_feed(pin, parent, before)
    apk = next(a for a in release['assets'] if a['name'] == APK)
    value = {'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': PACKAGE, 'versionCode': CODE, 'version': VERSION,
             'url': apk['browser_download_url'], 'size': files[APK]['size'], 'digest': 'sha256:' + files[APK]['sha256'], 'minSdk': 26, 'targetSdk': 35,
             'signerSha256': SIGNER, 'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'],
             'publishedAt': release['published_at'], 'prerelease': True, 'physicalPhoneVerified': False, 'fullAcceptance': False,
             'actualSignedApkEmulatorVerified': True, 'notes': '\n'.join(pin['changes'])}
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()
    blob = api(f'{base}/git/blobs', 'POST', {'content': base64.b64encode(raw).decode(), 'encoding': 'base64'})
    tree = api(f'{base}/git/trees', 'POST', {'base_tree': commit['tree']['sha'], 'tree': [{'path': FEED, 'mode': '100644', 'type': 'blob', 'sha': blob['sha']}]})
    after = leaf_map(api(f'{base}/git/trees/{tree["sha"]}?recursive=1'))
    require({k: v for k, v in after.items() if k != FEED} == {k: v for k, v in before.items() if k != FEED}
            and after.get(FEED) == ('100644', 'blob', blob['sha']), 'Other feed/registry/source paths changed')
    candidate = api(f'{base}/git/commits', 'POST', {'message': 'Publish verified Mouse Android 6.0.63 download channel', 'tree': tree['sha'], 'parents': [parent]})
    require([p['sha'] for p in candidate['parents']] == [parent], 'Unexpected publication commit parent')
    write_json(out / 'feed-intent.json', {'expectedParent': parent, 'commit': candidate['sha'], 'onlyChangedPath': FEED,
                                       'previousFeed': pin['existingFeed'], 'previousFeedVerified': True, 'feed': value})
    require(api(f'{base}/git/ref/heads/main')['object']['sha'] == parent, 'Main changed before feed commit; publication requires a fresh review')
    api(f'{base}/git/refs/heads/main', 'PATCH', {'sha': candidate['sha'], 'force': False})
    item = api(f'{base}/contents/{FEED}?ref={candidate["sha"]}')
    require(item['sha'] == blob['sha'] and base64.b64decode(item['content']) == raw, 'Feed commit readback differs')
    observed = None
    url = f'https://raw.githubusercontent.com/{RELEASE_REPO}/main/{FEED}?mouse61={candidate["sha"]}'
    for attempt in range(6):
        try:
            observed, data = public_get(url, 65536)
            if data == raw:
                break
        except (urllib.error.URLError, ValueError):
            pass
        time.sleep(5)
    else:
        raise ValueError('Public feed readback pending; do not claim site delivery')
    return {'commit': candidate['sha'], 'expectedParent': parent, 'onlyChangedPath': FEED, 'allOtherLeavesPreserved': True,
            'previousFeed': pin['existingFeed'], 'previousFeedVerified': True, 'publicReadback': observed, 'feed': value}


def verify_signed_observations(pin, out, meta):
    platform_helper().validate_platform(out / 'signed', 'mouse-home60-signed')
    platform_helper().validate_software_keyboard(out / 'signed', 'mouse-home60-signed')
    native = read_json(out / 'signed/receipt.json')
    require(native.get('passed') is True and native.get('sha256') == meta['sha256'] and native.get('size') == meta['size']
            and native.get('signerSha256') == SIGNER and native.get('physicalPhoneVerified') is False
            and type(native.get('emulatorApi')) is int and native['emulatorApi'] == 36
            and all(native.get(k) is True for k in ('actualSignedApkInstalled', 'firstLaunchWelcomeVisible', 'explicitLanguageChoice',
                                                   'welcomeNotRepeatedAfterRestart', 'nativeHomeVisible', 'topHomeVisible',
                                                   'newWindowVisible', 'processRestartVisible', 'nativeTvPortVisible', 'retiredPhoneControlAbsent'))
            and native.get('physicalTvVerified') is False
            and positive(native.get('processIdBefore')) and positive(native.get('processIdAfter'))
            and native['processIdBefore'] != native['processIdAfter'], 'Actual signed production APK welcome and process-restart acceptance required')
    upgrade_helper().verify_upgrade_evidence(pin, out / 'signed/upgrade62', meta, read_json)
    avatar_helper().verify_signed(out / 'signed', native)
    return meta


def verify_signed_acceptance(pin, out, sdk):
    return verify_signed_observations(pin, out, verify_signed(pin, out, sdk))


def publish(pin, out, sdk):
    meta = verify_signed_acceptance(pin, out, sdk)
    preflight_helper().verify_restored(pin, out, meta)
    publisher = run(['git', 'rev-parse', 'HEAD']).stdout.decode().strip()
    require(re.fullmatch('[0-9a-f]{40}', publisher) and publisher == os.environ.get('GITHUB_SHA') and os.environ.get('GITHUB_REPOSITORY') == RELEASE_REPO
            and os.environ.get('GITHUB_REF') == 'refs/heads/mouse/publish63-android', 'Exact trusted publisher checkout required')
    require(not run(['git', 'status', '--porcelain', '--untracked-files=no']).stdout.strip(), 'Publisher checkout has uncommitted tracked edits')
    current = provenance(pin); write_json(out / 'source-provenance-final.json', current)
    public_services(pin, out); require_unused_tag()
    base = f'repos/{RELEASE_REPO}'
    parent = api(f'{base}/git/ref/heads/main')['object']['sha']
    require_existing_feed(pin, parent, leaf_map(api(f'{base}/git/trees/{parent}?recursive=1')))
    release_dir = out / 'release'
    verification = {'schema': 'mouse-home63-release/v1', 'applicationId': PACKAGE, 'version': VERSION, 'versionCode': CODE, 'minSdk': 26, 'targetSdk': 35,
                    'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'], 'sourceArtifacts': pin['artifacts'],
                    'publisher': publisher, 'publisherRun': os.environ.get('GITHUB_RUN_ID'), 'publisherAttempt': os.environ.get('GITHUB_RUN_ATTEMPT'),
                    **meta, 'actualSignedApkEmulatorVerified': True, 'actualSigned62To63UpgradeVerified': True,
                    'productionUpgradeFromCode': 662, 'productionUpgradeToCode': 663,
                    'upgradePreservesWindowsBookmarksThemeAndSiteData': True, 'scope': 'android-only',
                    'ownerDesignVerified': True, 'pageSafeAreasVerified': True, 'flashLayoutVerified': True,
                    'viewport63Verified': True, 'previews63Verified': True, 'glassMotion63Verified': True,
                    'pullRefresh63Verified': True, 'sourceNativeStageCount': 25,
                    'tvThemeContrastVerified': True,
                    'searchProviderIconsVerified': True, 'searchSuggestionsFixtureVerified': True,
                    'searchProviderCount': 12, 'searchSuggestionAdapterCount': 11,
                    'searchUnavailableProviders': ['yahoo-jp'], 'searchLiveProviderAvailabilityVerified': False,
                    'signedPreflight': pin['signedPreflight'],
                    'avatarCollection': avatar_helper().COLLECTION,
                    'avatarCatalogSHA256': avatar_helper().CATALOG_SHA256, 'actualSignedAvatarChoiceVerified': True,
                    'screenSharingRemoved': True, 'directHomeTvEntry': True, 'oldPhoneControlRetired': True, 'nativeTvPortVisible': True,
                    'physicalTvVerified': False, 'physicalPhoneVerified': False, 'fullAcceptance': False}
    write_json(release_dir / 'verification.json', verification)
    with zipfile.ZipFile(release_dir / 'mouse-home63-evidence.zip', 'x', zipfile.ZIP_DEFLATED) as bundle:
        for name in ('reviewed-pin.json', 'publication-pin.json', 'signed-preflight.json', 'preflight-origin.json',
                     'source-provenance.json', 'source-provenance-final.json', 'unsigned-entry-sha256.json', 'public-services.json'):
            bundle.write(out / name, name)
        for folder in ('input/native', 'input/flashLayout', 'signed'):
            for p in sorted((out / folder).rglob('*')):
                if p.is_file():
                    bundle.write(p, p.relative_to(out).as_posix())
        for name in ('build.json', 'badging.txt', 'manifest.txt', 'SHA256SUMS.txt'):
            bundle.write(out / 'input/unsigned' / name, 'source/' + name)
    sums = ''.join(digest(release_dir / name) + '  ' + name + '\n' for name in sorted(PAYLOAD_FILES - {'SHA256SUMS.txt'}))
    (release_dir / 'SHA256SUMS.txt').write_text(sums)
    files = {name: {'size': (release_dir / name).stat().st_size, 'sha256': digest(release_dir / name)} for name in PAYLOAD_FILES}
    notes = ('Mouse · Android 6.0.63 — предварительная версия для проверки на телефоне.\n\n'
             + '\n'.join('- ' + s for s in pin['changes']) + '\n\n'
             + f'Исходники: https://github.com/{SOURCE_REPO}/commit/{pin["source"]}\n'
             + f'Проверки: https://github.com/{SOURCE_REPO}/actions/runs/{pin["run"]}, attempt {pin["attempt"]}.\n'
             + 'Подписан точный APK из успешного CI, без пересборки. Проверены исходные native-тесты и запуск подписанного APK на эмуляторе Android 16 (API 36).\n'
             + 'Проверено обновление подписанной 62-й версии установкой APK поверх: окна, закладка, язык, тема, cookie и localStorage сохранены. Отдельный native-тест проверяет кнопку обновления в Настройках на изолированной следующей версии.\n'
             + 'Раздел «Телевизор» объединяет пульт, тачпад и аэромышь. Выбранная ссылка открывается в Mouse TV; совместимое видео воспроизводит сам телевизор. Управление телефоном с компьютера удалено. DLNA доступен для обнаруженного MediaRenderer и прямых медиассылок.\n'
             + 'Физический телефон и телевизор ещё не проверены; ограничения сайтов, воспроизведения и локальной сети требуют проверки владельцем.\n'
             + f'APK SHA-256: {files[APK]["sha256"]}\nSigner SHA-256: {SIGNER}\n')
    receipt = {'schema': 'mouse-home63-publication/v1', 'source': pin['source'], 'publisher': publisher, 'files': files, 'published': False, 'feedAdvanced': False}
    write_json(out / 'receipt.json', receipt)
    created = api(f'{base}/releases', 'POST', {'tag_name': TAG, 'target_commitish': publisher, 'name': 'Mouse · Android 6.0.63', 'body': notes, 'draft': True, 'prerelease': True, 'make_latest': 'false'})
    receipt['releaseId'] = created['id']; write_json(out / 'receipt.json', receipt)
    for name in sorted(PAYLOAD_FILES):
        upload(created['id'], release_dir / name)
    draft = api(f'{base}/releases/{created["id"]}'); verify_release(draft, publisher, files, notes, True)
    api(f'{base}/releases/{created["id"]}', 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
    release = api(f'{base}/releases/{created["id"]}'); verify_release(release, publisher, files, notes, False)
    require(api(f'{base}/git/ref/tags/{TAG}')['object']['sha'] == publisher, 'Immutable release tag points elsewhere')
    receipt['published'] = True; write_json(out / 'receipt.json', receipt)
    receipt['publicReadback'] = {}
    for asset in release['assets']:
        info, _ = public_get(asset['browser_download_url'], files[asset['name']]['size'])
        require(info['size'] == files[asset['name']]['size'] and info['sha256'] == files[asset['name']]['sha256'], 'Anonymous full asset readback differs')
        receipt['publicReadback'][asset['name']] = info
    write_json(out / 'receipt.json', receipt)
    receipt['channel'] = activate_feed(pin, release, files, out); receipt['feedAdvanced'] = True
    write_json(out / 'receipt.json', receipt)
    print('MOUSE_HOME63_IMMUTABLE_APK_PUBLIC_READBACK_AND_PINNED_FEED_ADVANCE_VERIFIED')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('preflight', 'prepare', 'sign', 'smoke', 'upgrade-prepare', 'upgrade',
                                          'preflight-seal', 'publication-prepare', 'publish'), required=True)
    parser.add_argument('--pin', type=Path, default=Path(__file__).with_name('mouse663-android-pin.json'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--sdk', type=Path, default=Path(os.environ.get('ANDROID_HOME', '/missing-android-sdk')))
    args = parser.parse_args(); pin = configure(args.pin, publication=args.phase in ('preflight', 'publication-prepare', 'publish'))
    if args.phase == 'preflight':
        print('MOUSE_HOME63_REVIEWED_PIN_ACCEPTED_NO_WRITES'); return
    require(args.output is not None, 'Private output directory required')
    if args.phase == 'prepare': prepare(pin, args.pin, args.output)
    elif args.phase == 'sign': sign(pin, args.output, args.sdk)
    elif args.phase == 'smoke': signed_smoke(pin, args.output, args.sdk)
    elif args.phase == 'preflight-seal': preflight_helper().seal(pin, args.output, args.sdk, sys.modules[__name__])
    elif args.phase == 'publication-prepare': preflight_helper().restore(pin, args.pin, args.output, args.sdk, sys.modules[__name__])
    elif args.phase in ('upgrade-prepare', 'upgrade'):
        meta = verify_signed(pin, args.output, args.sdk)
        module = sys.modules[__name__]
        helper = upgrade_helper()
        if args.phase == 'upgrade-prepare': helper.prepare_baseline(args.output, args.sdk, module)
        else: helper.run_upgrade(pin, args.output, args.sdk, module, meta)
    else: publish(pin, args.output, args.sdk)


if __name__ == '__main__':
    main()
