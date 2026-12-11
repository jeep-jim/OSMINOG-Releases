#!/usr/bin/env python3
# Windows65 successor of the frozen Windows64 publication helpers; Windows56 remains the published predecessor.
"""Publish the exact verified Windows65 candidate after Mac65; preserve every other channel."""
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
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import zipfile

SOURCE_REPO = 'jeep-jim/OSMINOG'
RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
VERSION = '6.0.65'
BRANCH = 'mouse/publish65-windows-session'
WORKFLOW = '.github/workflows/publish-mouse665-windows.yml'
SOURCE_WORKFLOW = '.github/workflows/mouse-windows-ui65.yml'
SOURCE_BRANCH = 'mouse/windows65-session-continuity'
PIN_PATH = 'tools/mouse665-windows-pin.json'
KINDS = {'windows': {'platform': 'win32', 'arch': 'x64', 'runner': 'windows-latest',
    'package': 'Mouse-Browser-6.0.65-Windows-x64.exe', 'manifest': 'mouse-windows-build.json',
    'candidate': 'mouse65-windows-x64-candidate', 'tag': 'mouse-windows-v6.0.65-x64',
    'feed': 'platforms/windows/mouse-x64/latest.json', 'previousVersion': '6.0.56',
    'previousBlob': '073bdd823fab4dc37dcac312c6b11f9859506703'}}
COMMON_JOBS = {'public-readiness', 'ui-contracts'}
PLATFORM_JOBS = {'windows': {'mouse-windows-x64', 'mouse-windows-x64-modern'}}
PLATFORM_PROOFS = {'windows': ('windows', 'windows-modern', 'ui-contracts', 'public-readiness')}
JOB_NAMES = {'public-readiness': 'Mouse65 public identity and file rendezvous readiness',
    'ui-contracts': 'Mouse65 Windows renderer and retained profile contracts',
    'mouse-windows-x64': 'Mouse65 installed Windows x64 editing tools',
    'mouse-windows-x64-modern': 'Mouse65 installed Windows x64 modern runner'}
JOB_RUNNERS = {'public-readiness': 'ubuntu-24.04', 'ui-contracts': 'ubuntu-24.04',
    'mouse-windows-x64': 'windows-2022', 'mouse-windows-x64-modern': 'windows-latest'}
PROOF_NAMES = {'windows': 'mouse65-windows-x64-verification-',
    'windows-modern': 'mouse65-windows-x64-modern-verification-',
    'ui-contracts': 'mouse65-windows-ui-contracts-', 'public-readiness': 'mouse65-windows-public-readiness-'}
ARTIFACT_JOBS = {'windows': 'mouse-windows-x64', 'windows-modern': 'mouse-windows-x64-modern',
    'ui-contracts': 'ui-contracts', 'public-readiness': 'public-readiness'}
NATIVE_PROOF_MEMBERS = {'mouse65-native/summary.json', 'mouse65-native/upgrades/windows56/upgrade-acceptance.json',
    'mouse65-native/avatar/avatar-summary.json', 'mouse65-native/notebook/notebook-summary.json',
    'mouse65-native/notebook/capture-preservation65.json',
    'mouse65-native/documents/summary.json', 'mouse65-native/connections/summary.json',
    'mouse65-native/tools/tools-summary.json', 'mouse65-native/tools/tools64-controls.json'}
NATIVE_PROOF_MEMBERS |= {'mouse65-native/owner/' + name for name in (
    'owner-summary.json', 'owner-write.json', 'owner-read.json', 'owner-guest-read.json',
    'account665-write.json', 'account665-read.json', 'account665-guest-read.json',
    'password65-write.json', 'password65-read.json', 'mouse665-fullscreen.json', 'mouse665-gestures.json')}
WORKSPACE_PHASES = ('b', 'return-a', 'restored-a')
WORKSPACE_JSON = {'workspace65-' + phase + suffix + '.json' for phase in WORKSPACE_PHASES
                  for suffix in ('', '-entry', '-observed', '-exit', '-termination')}
WORKSPACE_JSON |= {'workspace65-a-vault-before.json', 'workspace65-b-closed-files.json',
                   'workspace65-return-a-closed-files.json', 'workspace65-native-cancel-input.json',
                   'workspace65-native-restore-input.json'}
WORKSPACE_MEMBERS = WORKSPACE_JSON | {'workspace65-native.log'} | {'workspace65-' + label + '.png' for label in (
    'b-before-logout', 'a-offer', 'a-cancel-dialog', 'a-restore-dialog', 'a-restored',
    'a-cancel-dialog-display', 'a-restore-dialog-display')}
NATIVE_PROOF_MEMBERS |= {'mouse65-native/owner/' + name for name in WORKSPACE_MEMBERS}
NATIVE_MENU_POSITIVE = ('button', 'shortcut', 'alt-ctrl-s', 'alt-repeat-ctrl-s')
NATIVE_MENU_NEGATIVE = ('alt-only', 'ctrl-alt-no-s', 'disabled-ctrl-alt-s')
NATIVE_MENU_JSON = {'notebook/native-menu-capture65.json'} | {
    'notebook/capture65-native-menu-' + trigger + '-input.json'
    for trigger in NATIVE_MENU_POSITIVE + NATIVE_MENU_NEGATIVE}
NATIVE_MENU_MEMBERS = NATIVE_MENU_JSON | {
    'notebook/capture65-native-menu-' + trigger + '-' + image + '.png'
    for trigger in NATIVE_MENU_POSITIVE for image in ('closed', 'menu-first', 'menu-second', 'screen', 'frozen')}
NATIVE_PROOF_MEMBERS |= {'mouse65-native/' + name for name in NATIVE_MENU_MEMBERS}
SYSTEM_MENU_POSITIVE = ('button', 'ctrl-alt-s', 'alt-ctrl-s', 'alt-repeat-ctrl-s')
SYSTEM_MENU_JSON = {'windows-system-menu-capture65.json'}
SYSTEM_MENU_MEMBERS = SYSTEM_MENU_JSON | {
    'capture65-windows-system-menu-' + trigger + '-' + image + '.png'
    for trigger in SYSTEM_MENU_POSITIVE for image in ('closed', 'menu-first', 'menu-second', 'screen', 'frozen')}
NATIVE_PROOF_MEMBERS |= {'mouse65-native/owner/' + name for name in SYSTEM_MENU_MEMBERS}
ACCOUNT_UPGRADE_JSON = {'account-upgrade-acceptance.json', 'account-upgrade56.json', 'account-upgrade65.json',
    'owner-fixture.json', 'package-inspection.json'}
ACCOUNT_UPGRADE_JSON |= {'account-upgrade' + version + '-' + phase + '-' + kind + '.json'
    for version, phase in (('56', 'register'), ('56', 'relaunched'), ('56', 'signed-write'), ('65', 'signed-read'))
    for kind in ('entry', 'observed', 'termination')}
NATIVE_PROOF_MEMBERS |= {'mouse65-native/upgrades/account56/' + name for name in ACCOUNT_UPGRADE_JSON}
REQUIRED_PROOF_MEMBERS = {'windows': NATIVE_PROOF_MEMBERS, 'windows-modern': NATIVE_PROOF_MEMBERS,
    'ui-contracts': {'windows-renderer.json', 'room-tabs/summary.json', 'room-tabs/room-tabs-dark.png',
        'room-tabs/room-tabs-light.png', 'ui/summary.json', 'avatars/avatar-ui-result.json',
        'room-raster/room-surface-raster.json', 'notebook/summary.json', 'own-site-theme/summary.json',
        'documents/documents-ui.json', 'input-anchor/summary.json', 'capture64/summary.json',
        'room-raster/chrome-edges-raster.json', 'capture-preservation65/summary.json', 'start-page/start-ui.json'},
    'public-readiness': {'mouse65-public-readiness.json'}}
MAC = {'package': 'Mouse-Browser-6.0.65-mac-arm64.dmg', 'tag': 'quadro-macos-v6.0.65-arm64',
    'feed': 'channels/mouse/macos-arm64.json', 'workflow': '.github/workflows/publish-mouse665-macos.yml',
    'branch': 'mouse/publish65-macos-session', 'sourceWorkflow': '.github/workflows/mouse-macos-ui65.yml',
    'sourceBranch': 'mouse/macos65-session-continuity'}
MAC_JOB_RUNNERS = {'preflight': 'ubuntu-24.04', 'prepare': 'ubuntu-24.04', 'fresh-macos': 'macos-26',
    'publish': 'ubuntu-24.04', 'website': 'ubuntu-24.04'}
FEEDS = {'macos': MAC['feed'], 'windows': KINDS['windows']['feed'],
    'android': 'channels/mouse/home-android.json', 'linux': 'platforms/linux/mouse-x64/latest.json',
    'androidTv': 'platforms/android/mouse-tv/latest.json'}
PROTECTED_FEEDS = tuple(path for kind, path in FEEDS.items() if kind != 'windows') + ('registry.json',)
TV_FEED = 'platforms/android/mouse-tv/latest.json'
TV_FEED_BLOB = 'c3c8e6fd5a6e8ecd82cb2c8f09c83b0d35b977ea'
TV_DOWNLOAD = {'platform': 'androidTv', 'version': '1.0.1', 'filename': 'Mouse-TV-1.0.1-Android.apk',
               'url': '/downloads/Mouse-TV-1.0.1-Android.apk', 'size': 1471713,
               'sha256': '66e2fd71ff35bb66b7326b554471146fbcaaca8c6d9b3038cff43347f3277407'}
PREDECESSOR_TAGS = ('quadro-macos-v6.0.52-arm64', 'quadro-macos-v6.0.55-arm64',
                    'mouse-windows-v6.0.46-x64', 'mouse-home-android-v6.0.55', 'mouse-linux-v6.0.42-x64')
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
PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.62-arm64'] = 'dafae798d9ad8b4021e37cc05deda6b909a0dcad'
PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.63-arm64'] = '0fecb8bee2aaa06a6715673b5f5d9e71efa898c1'
PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.64-arm64'] = 'e7189de4f62763215ad0aa8458922505db39636a'
PREDECESSOR_TAGS = tuple(PREDECESSOR_TAG_COMMITS)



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
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def read(path):
    def pairs(rows):
        result = dict(rows)
        require(len(result) == len(rows), 'Duplicate JSON object key')
        return result
    def finite(value):
        number = float(value)
        require(abs(number) != float('inf'), 'Nonfinite JSON number')
        return number
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=pairs,
                      parse_float=finite,
                      parse_constant=lambda value: require(False, 'Nonfinite JSON value: ' + value))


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


def verify_source_archives(output, pin):
    output = Path(output)
    for key, item in pin['artifacts'].items():
        directory = output / 'candidates' / key.removesuffix('-candidate') if key.endswith('-candidate') else output / 'proofs' / key
        verify_member_tree(directory, item['members'])


def required_jobs(pin):
    scoped_kinds(pin)
    return COMMON_JOBS | PLATFORM_JOBS[pin['scope']]


def require_ready(pin):
    require(isinstance(pin, dict) and pin.get('template') is False and pin.get('readiness') == 'READY',
            'NOT_READY desktop65 template cannot prepare or publish')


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


def source_provenance(pin):
    base = f'repos/{SOURCE_REPO}/actions'
    run = api(f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}')
    require(run['id'] == pin['run'] and run['run_attempt'] == pin['attempt'] and run['head_sha'] == pin['source']
            and run['head_branch'] == pin['branch'] and run['path'] == SOURCE_WORKFLOW
            and run['event'] in ('push', 'workflow_dispatch')
            and run['repository']['full_name'] == SOURCE_REPO and run['head_repository']['full_name'] == SOURCE_REPO
            and run['status'] == 'completed' and run['conclusion'] == 'success',
            'Source run identity or lifecycle differs from the reviewed source')
    workflow = api(f'repos/{SOURCE_REPO}/contents/{SOURCE_WORKFLOW}?ref={pin["source"]}')
    require(workflow.get('type') == 'file' and workflow.get('encoding') == 'base64'
            and hashlib.sha256(base64.b64decode(''.join(workflow['content'].split()), validate=True)).hexdigest() == pin['workflowSha256'],
            'Source workflow bytes differ from the reviewed run')
    require(set(pin['jobs']) == required_jobs(pin), 'Scoped source gates are incomplete')
    result = {'scope': pin['scope'], 'run': run, 'jobs': {}, 'artifacts': {}}
    for key, expected in pin['jobs'].items():
        job = api(f'{base}/jobs/{expected["id"]}')
        require(job['id'] == expected['id'] and job['name'] == expected['name'] and job['labels'] == [expected['runner']]
                and job['run_id'] == pin['run'] and job['run_attempt'] == pin['attempt'] and job['head_sha'] == pin['source']
                and job['status'] == 'completed' and job['conclusion'] == 'success', 'Native source job mismatch: ' + key)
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


def publisher_identity():
    publisher = os.environ.get('GITHUB_SHA', '')
    require(os.environ.get('GITHUB_REPOSITORY') == RELEASE_REPO and exact_sha(publisher, 40)
            and os.environ.get('GITHUB_REF') == 'refs/heads/' + BRANCH
            and os.environ.get('GITHUB_WORKFLOW_REF') == RELEASE_REPO + '/' + WORKFLOW + '@refs/heads/' + BRANCH
            and os.environ.get('GITHUB_EVENT_NAME') in ('push', 'workflow_dispatch'), 'Unexpected publisher context')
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
    validate_file_pin(expected)
    parsed = urllib.parse.urlsplit(url)
    require(parsed.scheme == 'https' and parsed.hostname == 'github.com' and parsed.path.startswith('/' + RELEASE_REPO + '/releases/download/'), 'Unexpected public asset URL')
    request = urllib.request.Request(url, headers={'User-Agent': 'Mouse65-public-delivery', 'Cache-Control': 'no-cache'})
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
    expected_name = 'mouse65-windows-publisher-' + purpose + '-' + str(attempt)
    names = {'prepared': ('prepare', 'ubuntu-24.04'), 'windows': ('fresh-windows', 'windows-latest')}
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


def scoped_kinds(pin):
    require(isinstance(pin, dict) and pin.get('scope') == 'windows', 'Publication scope must be exactly windows')
    return {'windows': KINDS['windows']}


def validate_jobs(jobs, expected_names, expected_runners):
    require(isinstance(jobs, dict) and set(jobs) == set(expected_names), 'Every exact required job must be pinned')
    ids = []
    for key, item in jobs.items():
        require(isinstance(item, dict) and set(item) == {'id', 'name', 'runner'}
                and type(item['id']) is int and item['id'] > 0 and item['name'] == expected_names[key]
                and item['runner'] == expected_runners[key], 'Malformed exact job pin: ' + key)
        ids.append(item['id'])
    require(len(set(ids)) == len(ids), 'Pinned jobs must have distinct IDs')


def validate_macos_publication_pin(anchor):
    fields = {'publisher', 'source', 'sourceRun', 'sourceAttempt', 'releaseId', 'feedBlob', 'package',
              'releaseSnapshotSHA256', 'publicationReceiptSHA256', 'websiteResultSHA256', 'publication'}
    require(isinstance(anchor, dict) and set(anchor) == fields, 'Exact completed Mac65 publication anchor required')
    require(all(exact_sha(anchor[key], 40) for key in ('publisher', 'source', 'feedBlob'))
            and all(exact_sha(anchor[key]) for key in ('releaseSnapshotSHA256', 'publicationReceiptSHA256', 'websiteResultSHA256')),
            'Exact Mac65 publication and website hashes required')
    require(all(type(anchor[key]) is int and anchor[key] > 0 for key in ('sourceRun', 'sourceAttempt', 'releaseId')),
            'Exact Mac65 source and release identities required')
    validate_file_pin(anchor['package'])
    publication = anchor['publication']
    require(isinstance(publication, dict) and set(publication) == {'run', 'attempt', 'jobs', 'artifacts'}
            and all(type(publication[key]) is int and publication[key] > 0 for key in ('run', 'attempt')),
            'Exact complete Mac65 publication execution required')
    validate_jobs(publication['jobs'], {key: key for key in MAC_JOB_RUNNERS}, MAC_JOB_RUNNERS)
    artifacts = publication['artifacts']
    require(isinstance(artifacts, dict) and set(artifacts) == {'publication', 'website'},
            'Both exact Mac65 publication and website artifact archives required')
    for key, item in artifacts.items():
        require(isinstance(item, dict) and set(item) == {'id', 'name', 'job', 'size', 'sha256', 'members'}
                and type(item['id']) is int and item['id'] > 0
                and item['name'] == 'mouse65-' + key + '-' + str(publication['attempt'])
                and item['job'] == ('publish' if key == 'publication' else 'website'), 'Mac65 artifact purpose differs')
        validate_file_pin({k: item[k] for k in ('size', 'sha256')})
        validate_member_map(item['members'])
        name = 'receipt.json' if key == 'publication' else 'public-downloads.json'
        digest = anchor['publicationReceiptSHA256'] if key == 'publication' else anchor['websiteResultSHA256']
        require(name in item['members'] and item['members'][name]['sha256'] == digest,
                'Mac65 receipt hash is not bound to the complete pinned archive')
    require(artifacts['publication']['id'] != artifacts['website']['id'], 'Mac65 artifacts must be distinct')


def configure(path):
    pin = read(path)
    require_ready(pin)
    fields = {'schema', 'version', 'scope', 'template', 'readiness', 'publicationMode', 'physicalPhoneVerified',
              'fullAcceptance', 'source', 'workflow', 'workflowSha256', 'branch', 'run', 'attempt',
              'jobs', 'artifacts', 'files', 'changes', 'macosPublished', 'protectedFeeds'}
    require(set(pin) == fields and type(pin['schema']) is int and pin['schema'] == 1 and pin['version'] == VERSION,
            'Closed reviewed Windows65 pin required')
    scoped_kinds(pin)
    require(pin['publicationMode'] == 'desktop-channels-and-website'
            and pin['physicalPhoneVerified'] is False and pin['fullAcceptance'] is False,
            'Windows65 publication cannot claim physical user-device acceptance')
    require(exact_sha(pin['source'], 40) and exact_sha(pin['workflowSha256'])
            and pin['workflow'] == SOURCE_WORKFLOW and pin['branch'] == SOURCE_BRANCH,
            'Exact reviewed Windows65 source and workflow bytes required')
    require(all(type(pin[key]) is int and pin[key] > 0 for key in ('run', 'attempt')), 'Exact source run/attempt required')
    validate_jobs(pin['jobs'], JOB_NAMES, JOB_RUNNERS)
    validate_macos_publication_pin(pin['macosPublished'])
    protected = pin['protectedFeeds']
    require(isinstance(protected, dict) and set(protected) == set(PROTECTED_FEEDS)
            and all(exact_sha(value, 40) for value in protected.values()),
            'Every current protected channel and registry blob must be pinned')
    artifacts = pin['artifacts']
    require(isinstance(artifacts, dict) and set(artifacts) == {'windows-candidate', *PLATFORM_PROOFS['windows']},
            'Candidate and all four Windows65 proof archives required')
    ids = []
    for key, item in artifacts.items():
        require(isinstance(item, dict) and set(item) == {'id', 'name', 'job', 'size', 'sha256', 'members'}
                and type(item['id']) is int and item['id'] > 0, 'Exact bounded source artifact identity required')
        validate_file_pin({k: item[k] for k in ('size', 'sha256')})
        purpose = key.removesuffix('-candidate')
        name = KINDS['windows']['candidate'] if key == 'windows-candidate' else PROOF_NAMES[key] + str(pin['attempt'])
        require(item['name'] == name and item['job'] == ARTIFACT_JOBS[purpose], 'Source artifact purpose/job differs')
        validate_member_map(item['members'])
        if key in REQUIRED_PROOF_MEMBERS:
            require(REQUIRED_PROOF_MEMBERS[key] <= set(item['members']), 'Required raw proof members absent: ' + key)
        ids.append(item['id'])
    require(len(set(ids)) == len(ids), 'Source artifact IDs must be distinct')
    require(isinstance(pin['files'], dict) and set(pin['files']) == {'windows'}, 'Only the reviewed Windows candidate may publish')
    names = {KINDS['windows']['package'], KINDS['windows']['manifest'], 'SHA256SUMS.txt'}
    require(set(pin['files']['windows']) == names, 'Exactly three Windows65 candidate files required')
    for item in pin['files']['windows'].values():
        validate_file_pin(item)
    require(artifacts['windows-candidate']['members'] == pin['files']['windows'], 'Candidate archive member pins differ')
    require(isinstance(pin['changes'], list) and 1 <= len(pin['changes']) <= 12
            and all(isinstance(value, str) and 0 < len(value) <= 600 for value in pin['changes']), 'Reviewed release changes required')
    return pin


def verify_checkout(source_tree, pin):
    tree = Path(source_tree).resolve()
    require(subprocess.check_output(['git', '-C', str(tree), 'rev-parse', 'HEAD'], text=True).strip() == pin['source'],
            'Verifier checkout is not the exact pinned Windows source')
    result = subprocess.run(['git', '-C', str(tree), 'diff', '--quiet', 'HEAD', '--',
                             'tools', 'desktop', 'shared', 'website', 'infra/mouse-services', SOURCE_WORKFLOW], check=False)
    require(result.returncode == 0, 'Verifier or shipped source bytes were modified')
    ancestor = subprocess.run(['git', '-C', str(tree), 'merge-base', '--is-ancestor', pin['macosPublished']['source'], pin['source']],
                              check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    require(ancestor.returncode == 0, 'Windows source does not contain the final published Mac65 source')
    return tree


def source_reader(tree, filename):
    path = Path(tree) / 'tools' / filename
    require(path.is_file() and not path.is_symlink(), 'Exact source verifier is missing: ' + filename)
    spec = importlib.util.spec_from_file_location('windows65_publication_' + filename.replace('-', '_').replace('.', '_'), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def binding(pin):
    return {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}


def verify_candidate(kind, directory, pin, source_tree):
    require(kind == 'windows', 'Only the Windows65 source candidate is accepted')
    directory = Path(directory)
    verify_member_tree(directory, pin['files'][kind])
    return source_reader(source_tree, 'mouse665-windows-verify.py').verify_candidate(
        directory, Path(source_tree), pin['source'], str(pin['run']), str(pin['attempt']))


def required_raw_receipt(directory, relative, maximum=16 * 1024 * 1024):
    file = Path(directory) / relative
    require(file.is_file() and not file.is_symlink() and 0 < file.stat().st_size <= maximum,
            'Mandatory Windows65 raw receipt missing, nonregular or unbounded: ' + relative)
    return file


def native_verify(source_tree, directory, package, pin, execution=None):
    expected = binding(pin) if execution is None else execution
    required_raw_receipt(directory, 'notebook/capture-preservation65.json')
    for name in sorted(NATIVE_MENU_MEMBERS):
        required_raw_receipt(directory, name, 32 * 1024**2 if name.endswith('.png') else 16 * 1024**2)
    result = source_reader(source_tree, 'mouse665-windows-native.py').verify(
        Path(directory), Path(package), Path(source_tree), pin['source'], str(pin['run']), str(pin['attempt']), execution=expected)
    require(result.get('source') == binding(pin) and result.get('execution') == expected
            and result.get('status') == 'PASS' and result.get('physicalUserDeviceVerified') is False,
            'Complete source/execution-bound Windows native verification required')
    require(result.get('actualSignedIn56UpgradeVerified') is True,
            'Complete native evidence must include the actual signed-in56 account/vault migration')
    return {'summary': identity(Path(directory) / 'summary.json'), 'execution': expected,
            'package': result['package'], 'installed': result['installed'], 'authenticode': result['authenticode']}


def upgrade_verify(source_tree, directory, package):
    result = source_reader(source_tree, 'mouse665-windows-upgrade-evidence.py').verify(Path(directory), Path(package))
    require(result.get('from') == '6.0.56' and result.get('to') == VERSION and result.get('platform') == 'win32'
            and result.get('status') == 'PASS' and result.get('passed') is True and result.get('actual56Upgrade') is True
            and result.get('physicalUserDeviceVerified') is False and result.get('publicChannelDownloadVerified') is False,
            'Both actual published Windows56 upgrade paths must be independently re-read')
    return result


def owner_verify(source_tree, directory, package, pin, execution=None):
    """Replay raw installed Windows owner/vault/fullscreen/gesture evidence."""
    expected = binding(pin) if execution is None else execution
    for name in sorted(WORKSPACE_MEMBERS):
        required_raw_receipt(directory, name, 64 * 1024**2 if name.endswith('-display.png') else 16 * 1024**2)
    for name in sorted(SYSTEM_MENU_MEMBERS):
        required_raw_receipt(directory, name, 32 * 1024**2 if name.endswith('.png') else 16 * 1024**2)
    original = read(required_raw_receipt(directory, 'owner-summary.json'))
    require(isinstance(original, dict), 'Original Windows65 owner summary object required')
    chain = original.get('workspaceRestore', {})
    require(isinstance(chain, dict), 'Original Windows65 workspace continuation object required')
    observed = chain.get('observedPids', {})
    require(chain.get('phases') == list(WORKSPACE_PHASES) and isinstance(observed, dict)
            and set(observed) == set(WORKSPACE_PHASES) and all(type(pid) is int and pid > 0 for pid in observed.values())
            and len(set(observed.values())) == 3 and type(chain.get('pid')) is int and chain['pid'] == observed['b']
            and type(chain.get('exitCode')) is int and chain['exitCode'] == 0
            and chain.get('flag') == '--mouse-665-owner-read' and type(chain.get('elapsedMs')) is int
            and 0 < chain['elapsedMs'] <= 370000 and chain.get('log') == 'workspace65-native.log'
            and chain.get('logSha256') == identity(Path(directory) / 'workspace65-native.log')['sha256'],
            'Complete observed Windows65 workspace continuation is required')
    result = source_reader(source_tree, 'mouse665-windows-owner-native.py').verify(
        Path(directory), Path(package), Path(source_tree), binding(pin), expected)
    require(result == original and result.get('source') == binding(pin) and result.get('execution') == expected
            and result.get('version') == VERSION and result.get('passed') is True and result.get('actualInstalled') is True
            and result.get('fixtureOnly') is True and result.get('physicalUserDeviceVerified') is False,
            'Complete source/execution-bound installed Windows65 owner evidence required')
    return identity(Path(directory) / 'owner-summary.json')


def account_upgrade_verify(source_tree, directory, package, pin, execution=None):
    """Replay signed published56 account/v1-vault replacement independently."""
    expected = binding(pin) if execution is None else execution
    result = source_reader(source_tree, 'mouse665-windows-account-upgrade.py').verify(
        Path(directory), Path(package), Path(source_tree), binding(pin), expected)
    file = Path(directory) / 'account-upgrade-acceptance.json'
    require(result == read(file) and result.get('source') == binding(pin) and result.get('execution') == expected
            and result.get('version') == VERSION and result.get('platform') == 'win32' and result.get('arch') == 'x64'
            and result.get('passed') is True and result.get('actualSignedIn56Upgrade') is True
            and result.get('actualInstalled') is True and result.get('fixtureOnly') is True
            and result.get('physicalUserDeviceVerified') is False
            and result.get('package') == {'name': Path(package).name, **identity(package)},
            'Actual signed-in published56 account/v1-vault migration must pass for this source, execution and package')
    return identity(file)


def persistent_public_policy(readiness):
    require(readiness.get('ready') is True and readiness.get('connectionRequestsRequired') is True
            and readiness.get('avatarPresetsRequired') is True and readiness.get('persistentDeviceSessionsRequired') is True
            and readiness.get('identity', {}).get('persistentDeviceSessionsReady') is True
            and type(readiness['identity'].get('persistentDeviceSessionsVersion')) is int
            and readiness['identity']['persistentDeviceSessionsVersion'] == 1,
            'Complete current public identity/avatar/Flash and persistent device-session policy required')


def verify_auxiliary_proofs(proofs, source_tree, pin):
    proofs = Path(proofs)
    for relative in ('capture-preservation65/summary.json', 'start-page/start-ui.json'):
        required_raw_receipt(proofs / 'ui-contracts', relative)
    result = source_reader(source_tree, 'mouse665-windows-renderer-evidence.py').verify(proofs / 'ui-contracts', Path(source_tree), binding(pin))
    require(result.get('actualNative') is False and result.get('actualInstalledWindows') is False,
            'Renderer fixtures cannot replace installed Windows proofs')
    readiness = read(proofs / 'public-readiness/mouse65-public-readiness.json')
    persistent_public_policy(readiness)
    return {'renderer': result, 'publicReadiness': identity(proofs / 'public-readiness/mouse65-public-readiness.json')}


def validate_previous_registry(state, pin):
    definition = KINDS['windows']
    require(state['blobs'].get(definition['feed']) == definition['previousBlob'], 'Windows56 official predecessor feed changed')
    require(all(state['blobs'].get(path) == value for path, value in pin['protectedFeeds'].items()),
            'A protected current channel changed; review fresh pins before publication')


def read_feed(state, path):
    record = api(f'repos/{RELEASE_REPO}/contents/{path}?ref={state["commit"]}')
    require(record.get('type') == 'file' and record.get('encoding') == 'base64'
            and record.get('sha') == state['blobs'].get(path), 'Current canonical feed blob differs')
    raw = base64.b64decode(''.join(record['content'].split()), validate=True)
    require(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == record['sha'], 'Feed bytes differ')
    return json.loads(raw)


def read_historical_feed(blob):
    """The verified Mac65 source anchor remains available after a later Mac release."""
    require(exact_sha(blob, 40), 'Exact historical feed blob required')
    record = api(f'repos/{RELEASE_REPO}/git/blobs/{blob}')
    require(record.get('sha') == blob and record.get('encoding') == 'base64'
            and type(record.get('size')) is int and 0 < record['size'] <= 65536,
            'Historical canonical feed identity differs')
    raw = base64.b64decode(''.join(record['content'].split()), validate=True)
    require(len(raw) == record['size']
            and hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == blob,
            'Historical canonical feed bytes differ')
    return json.loads(raw)


def preserved_macos_identity(feed):
    """Validate the independently pinned current Mac without coupling its version to Windows."""
    version = feed.get('version')
    require(isinstance(version, str) and len(version) <= 32
            and re.fullmatch(r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)', version)
            and tuple(map(int, version.split('.'))) >= (6, 0, 65), 'Current Mac version is invalid or regressed')
    name = 'Mouse-Browser-' + version + '-mac-arm64.dmg'
    tag = 'quadro-macos-v' + version + '-arm64'
    url = f'https://github.com/{RELEASE_REPO}/releases/download/{tag}/{name}'
    require(type(feed.get('schema')) is int and feed['schema'] == 1
            and feed.get('platform') == 'darwin' and feed.get('arch') == 'arm64'
            and feed.get('url') == url and exact_sha(feed.get('source'), 40) and exact_sha(feed.get('publisher'), 40)
            and type(feed.get('sourceRun')) is int and feed['sourceRun'] > 0
            and type(feed.get('sourceAttempt')) is int and feed['sourceAttempt'] > 0
            and feed.get('freshPublisherInstallVerified') is True and feed.get('prerelease') is True
            and feed.get('physicalPhoneVerified') is False and feed.get('fullAcceptance') is False,
            'Current preserved Mac feed lacks exact published installation provenance')
    digest = feed.get('digest')
    require(isinstance(digest, str) and digest.startswith('sha256:') and exact_sha(digest[7:]),
            'Current preserved Mac package digest is invalid')
    package = {'size': feed.get('size'), 'sha256': digest[7:]}
    validate_file_pin(package)
    return {'platform': 'macos', 'version': version, 'filename': name, 'url': '/downloads/' + name, **package}


def validate_mac_receipts(anchor, directory, snapshot, feed):
    directory = Path(directory)
    for purpose, item in anchor['publication']['artifacts'].items():
        verify_member_tree(directory / purpose, item['members'])
    receipt_file, website_file = directory / 'publication/receipt.json', directory / 'website/public-downloads.json'
    require(sha(receipt_file) == anchor['publicationReceiptSHA256'] and sha(website_file) == anchor['websiteResultSHA256'],
            'Pinned Mac65 publication/site receipt bytes differ')
    receipt, website = read(receipt_file), read(website_file)
    expected = {'schema': 1, 'version': VERSION, 'scope': 'macos', 'source': anchor['source'],
                'sourceRun': anchor['sourceRun'], 'sourceAttempt': anchor['sourceAttempt'], 'publisher': anchor['publisher'],
                'publisherRun': anchor['publication']['run'], 'publisherAttempt': anchor['publication']['attempt'],
                'channelsActivated': True, 'protectedFeedsAndPredecessorsPreserved': True, 'freshPublisherInstallVerified': True,
                'actual64UpgradeVerified': True, 'actualSignedIn64UpgradeVerified': True, 'ownerContinuityVerified': True,
                'macosOnlyPublication': True, 'mouseTvPreserved': True,
                'physicalPhoneVerified': False, 'fullAcceptance': False, 'pass': True}
    require(all(type(receipt.get(key)) is type(value) and receipt.get(key) == value for key, value in expected.items()),
            'Mac65 publication receipt lacks the complete native/upgrade/publication gates')
    require(receipt.get('pin', {}).get('source') == anchor['source'] and receipt['pin'].get('readiness') == 'READY'
            and receipt['pin'].get('template') is False and receipt['pin'].get('scope') == 'macos'
            and receipt.get('registryAfter', {}).get('blobs', {}).get(MAC['feed']) == anchor['feedBlob']
            and receipt.get('feedIntent', {}).get('feeds') == {'macos': feed}, 'Mac65 publication feed binding differs')
    require(set(receipt.get('releases', {})) == {'macos'}, 'Exact Mac65 publication release required')
    released = receipt['releases']['macos']
    require(released.get('published') is True and released.get('id') == anchor['releaseId'], 'Mac65 release was not published')
    assets = {asset['name']: asset for asset in snapshot['assets']}
    require(set(released.get('publicAssets', {})) == set(assets) == set(released.get('payload', {})),
            'Every Mac65 public release asset must have its complete download proof')
    for name, asset in assets.items():
        expected_file = {'size': asset['size'], 'sha256': asset['digest'].removeprefix('sha256:')}
        require(released['payload'][name] == expected_file
                and released['publicAssets'][name] == {'url': asset['browser_download_url'], **expected_file, 'anonymousFullGet': True},
                'Mac65 public asset proof differs from current immutable release')
    require(website.get('schema') == 1 and website.get('version') == VERSION and website.get('scope') == 'macos'
            and website.get('publishedPlatforms') == ['macos'] and website.get('publisher') == anchor['publisher']
            and website.get('publisherRun') == anchor['publication']['run'] and website.get('publisherAttempt') == anchor['publication']['attempt']
            and website.get('receiptSHA256') == anchor['publicationReceiptSHA256'], 'Mac65 website proof execution or receipt differs')
    for field in ('pass', 'publicFeedsVerified', 'catalogVerified', 'visibleLinksVerified', 'downloadScriptVerified',
                  'selectedInstallersVerified', 'metadataRecheckedAfterFullDownloads', 'otherPlatformsPreserved', 'androidTvPreserved'):
        require(website.get(field) is True, 'Mac65 website acceptance is incomplete: ' + field)
    installer = website.get('websiteInstallers', {}).get('macos', {})
    require(installer.get('url') == 'https://mouse.black/downloads/' + MAC['package']
            and all(installer.get(key) == value for key, value in anchor['package'].items())
            and all(installer.get(key) is True for key in ('anonymousFullGet', 'sameOriginNoRedirect', 'headVerified', 'rangeVerified')),
            'Mac65 website installer did not pass exact full GET, HEAD and Range')
    return {'publicationReceipt': identity(receipt_file), 'websiteResult': identity(website_file)}


def verify_current_macos_website(state, anchor):
    spec = importlib.util.spec_from_file_location('windows65_anchor_site', Path(__file__).with_name('mouse665-windows-site.py'))
    site = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(site)
    feeds = {kind: read_feed(state, path) for kind, path in FEEDS.items()}
    expected = {}
    for kind, feed in feeds.items():
        if kind == 'androidTv':
            continue
        filename = feed['url'].rsplit('/', 1)[-1]
        expected[kind] = {'platform': kind, 'version': feed['version'], 'filename': filename, 'url': '/downloads/' + filename,
                          'size': feed['size'], 'sha256': feed['digest'].removeprefix('sha256:')}
    current = feeds['macos']
    require(expected['macos'] == preserved_macos_identity(current), 'Current preserved Mac download identity differs')
    if current['version'] == VERSION:
        require(expected['macos'] == {'platform': 'macos', 'version': VERSION, 'filename': MAC['package'],
                                     'url': '/downloads/' + MAC['package'], **anchor['package']},
                'Current Mac65 download identity differs')
    tag = 'quadro-macos-v' + current['version'] + '-arm64'
    snapshot = release_snapshot(tag, current['publisher'])
    require(snapshot.get('prerelease') is True and snapshot.get('published_at') == current.get('publishedAt'),
            'Preserved current Mac release differs from its feed')
    assets = [row for row in snapshot['assets'] if row['name'] == expected['macos']['filename']]
    require(len(assets) == 1 and assets[0]['state'] == 'uploaded' and assets[0]['size'] == current['size']
            and assets[0]['digest'] == current['digest'] and assets[0]['browser_download_url'] == current['url'],
            'Preserved current Mac release package differs')
    github = anonymous_asset(current['url'], {key: expected['macos'][key] for key in ('size', 'sha256')})
    before = json.loads(site.get_small(site.ORIGIN + '/downloads.json', cache_control=True))
    site.validate_catalog(before, expected)
    site.validate_television_catalog(before, feeds['androidTv'])
    for path in ('/', '/ru/', '/en/'):
        site.validate_page(site.get_small(site.ORIGIN + path, limit=2*1024**2), expected, path)
    site.validate_script(site.get_small(site.ORIGIN + '/downloads-current.js'), before)
    installer = site.full_package(expected['macos'])
    after = json.loads(site.get_small(site.ORIGIN + '/downloads.json', cache_control=True))
    require(before == after, 'Catalog changed during the current Mac full download')
    site.validate_script(site.get_small(site.ORIGIN + '/downloads-current.js'), after)
    require(registry_state() == state, 'Canonical channels changed during Mac preservation check')
    return {'feedBlob': state['blobs'][MAC['feed']], 'feed': current, 'releaseSnapshot': snapshot,
            'githubInstaller': github, 'websiteInstaller': installer}


def verify_published_macos(pin, state, output, source_tree):
    anchor = pin['macosPublished']
    validate_macos_publication_pin(anchor)
    verify_checkout(source_tree, pin)
    require(state['blobs'].get(MAC['feed']) == pin['protectedFeeds'][MAC['feed']],
            'Current protected Mac channel changed')
    feed = (read_feed(state, MAC['feed']) if state['blobs'][MAC['feed']] == anchor['feedBlob']
            else read_historical_feed(anchor['feedBlob']))
    required = {'schema': 1, 'version': VERSION, 'platform': 'darwin', 'arch': 'arm64',
                'source': anchor['source'], 'sourceRun': anchor['sourceRun'], 'sourceAttempt': anchor['sourceAttempt'],
                'publisher': anchor['publisher'], **{'size': anchor['package']['size'], 'digest': 'sha256:' + anchor['package']['sha256']},
                'freshPublisherInstallVerified': True, 'physicalPhoneVerified': False, 'fullAcceptance': False, 'prerelease': True,
                'url': f'https://github.com/{RELEASE_REPO}/releases/download/{MAC["tag"]}/{MAC["package"]}'}
    require(all(type(feed.get(key)) is type(value) and feed.get(key) == value for key, value in required.items()),
            'Final Mac65 feed is not the exact reviewed publication')
    snapshot = release_snapshot(MAC['tag'], anchor['publisher'])
    require(snapshot['id'] == anchor['releaseId'] and snapshot['target_commitish'] == anchor['publisher']
            and snapshot['prerelease'] is True and snapshot['published_at'] == feed.get('publishedAt')
            and json_sha(snapshot) == anchor['releaseSnapshotSHA256'], 'Final Mac65 release/tag changed')
    packages = [asset for asset in snapshot['assets'] if asset['name'] == MAC['package']]
    require(len(packages) == 1 and packages[0]['state'] == 'uploaded' and packages[0]['size'] == anchor['package']['size']
            and packages[0]['digest'] == 'sha256:' + anchor['package']['sha256']
            and packages[0]['browser_download_url'] == required['url'], 'Mac65 public installer differs')
    source_run = api(f'repos/{SOURCE_REPO}/actions/runs/{anchor["sourceRun"]}/attempts/{anchor["sourceAttempt"]}')
    require(source_run.get('id') == anchor['sourceRun'] and source_run.get('run_attempt') == anchor['sourceAttempt']
            and source_run.get('head_sha') == anchor['source'] and source_run.get('head_branch') == MAC['sourceBranch']
            and source_run.get('path') == MAC['sourceWorkflow'] and source_run.get('status') == 'completed'
            and source_run.get('event') in ('push', 'workflow_dispatch')
            and source_run.get('conclusion') == 'success' and source_run.get('repository', {}).get('full_name') == SOURCE_REPO
            and source_run.get('head_repository', {}).get('full_name') == SOURCE_REPO, 'Whole Mac65 source run must succeed')
    publication = anchor['publication']
    base = f'repos/{RELEASE_REPO}/actions'
    run = api(f'{base}/runs/{publication["run"]}/attempts/{publication["attempt"]}')
    require(run.get('id') == publication['run'] and run.get('run_attempt') == publication['attempt']
            and run.get('head_sha') == anchor['publisher'] and run.get('path') == MAC['workflow'] and run.get('head_branch') == MAC['branch']
            and run.get('event') in ('push', 'workflow_dispatch') and run.get('status') == 'completed' and run.get('conclusion') == 'success'
            and run.get('repository', {}).get('full_name') == RELEASE_REPO and run.get('head_repository', {}).get('full_name') == RELEASE_REPO,
            'Whole Mac65 publication including website must be successfully completed')
    jobs = {}
    for key, expected in publication['jobs'].items():
        job = api(f'{base}/jobs/{expected["id"]}')
        require(job.get('id') == expected['id'] and job.get('name') == key and job.get('labels') == [MAC_JOB_RUNNERS[key]]
                and job.get('run_id') == publication['run'] and job.get('run_attempt') == publication['attempt']
                and job.get('head_sha') == anchor['publisher'] and job.get('status') == 'completed' and job.get('conclusion') == 'success',
                'Mac65 publication gate did not complete successfully: ' + key)
        jobs[key] = job
    require(jobs['publish']['completed_at'] <= jobs['website']['started_at'], 'Mac65 website proof did not follow publication')
    output = Path(output)
    require(not output.exists(), 'Mac65 prerequisite evidence output must be fresh')
    output.mkdir(parents=True)
    for purpose, item in publication['artifacts'].items():
        actual = api(f'{base}/artifacts/{item["id"]}')
        verify_artifact_record(actual, item, run, jobs[item['job']])
        archive = output / (purpose + '.zip')
        download_artifact(RELEASE_REPO, item, archive)
        extract(archive, output / purpose, item['members'])
        archive.unlink()
    receipts = validate_mac_receipts(anchor, output, snapshot, feed)
    github = anonymous_asset(required['url'], anchor['package'])
    website = verify_current_macos_website(state, anchor)
    result = {'anchor': anchor, 'releaseSnapshot': snapshot, 'feed': feed, 'run': run, 'jobs': jobs,
              'receipts': receipts, 'currentPublicInstaller': github,
              'currentWebsiteInstaller': website['websiteInstaller'], 'preservedMacos': website}
    write(output / 'verified-macos.json', result)
    return result


def verify_prepared(output, source_tree, pin):
    require_ready(pin)
    output = Path(output)
    tree = verify_checkout(source_tree, pin)
    require(read(output / 'reviewed-pin.json') == pin, 'Prepared reviewed pin differs')
    verify_source_archives(output, pin)
    directory = output / 'candidates/windows'
    metadata = verify_candidate('windows', directory, pin, tree)
    package = directory / KINDS['windows']['package']
    native = {}
    for purpose in ('windows', 'windows-modern'):
        proof = output / 'proofs' / purpose / 'mouse65-native'
        native[purpose] = native_verify(tree, proof, package, pin)
        native[purpose]['actual56Upgrade'] = upgrade_verify(tree, proof / 'upgrades/windows56', package)
        native[purpose]['owner'] = owner_verify(tree, proof / 'owner', package, pin)
        native[purpose]['signedIn56Upgrade'] = account_upgrade_verify(tree, proof / 'upgrades/account56', package, pin)
    require(native['windows']['installed']['sha256'] == native['windows-modern']['installed']['sha256']
            and native['windows']['installed']['asar'] == native['windows-modern']['installed']['asar']
            and native['windows']['installed']['nativeAddon'] == native['windows-modern']['installed']['nativeAddon'],
            'The two source Windows runners did not install identical runtime bytes')
    for field, relative in {'nativeProof': 'mouse65-native/summary.json', 'ownerProof': 'mouse65-native/owner/owner-summary.json',
                            'accountUpgradeProof': 'mouse65-native/upgrades/account56/account-upgrade-acceptance.json',
                            'upgradeProof': 'mouse65-native/upgrades/windows56/upgrade-acceptance.json'}.items():
        file = output / 'proofs/windows' / relative
        require(metadata.get(field) == {'path': relative, **identity(file)}, 'Candidate/source proof binding differs: ' + field)
    require(metadata.get('ownerContinuityVerified') is True, 'Candidate did not complete its independently verified owner lifecycle')
    require(metadata.get('actualSignedIn56UpgradeVerified') is True, 'Candidate lacks the independently verified signed-in56 account/vault migration')
    auxiliary = verify_auxiliary_proofs(output / 'proofs', tree, pin)
    mac = read(output / 'macos-anchor/verified-macos.json')
    require(mac.get('anchor') == pin['macosPublished']
            and json_sha(mac.get('releaseSnapshot')) == pin['macosPublished']['releaseSnapshotSHA256'],
            'Prepared final Mac65 publication anchor differs')
    validate_mac_receipts(pin['macosPublished'], output / 'macos-anchor', mac['releaseSnapshot'], mac['feed'])
    verify_source_archives(output, pin)
    return {'native': native, 'auxiliary': auxiliary, 'macosPublished': pin['macosPublished']}


def prepare(output, source_tree, pin):
    require_ready(pin)
    output = Path(output)
    require(not output.exists(), 'Preparation output must be fresh')
    output.mkdir(parents=True)
    write(output / 'reviewed-pin.json', pin)
    verify_checkout(source_tree, pin)
    state = registry_state()
    validate_previous_registry(state, pin)
    verify_published_macos(pin, state, output / 'macos-anchor', source_tree)
    provenance = source_provenance(pin)
    write(output / 'source-provenance.json', provenance)
    for purpose, item in pin['artifacts'].items():
        archive = output / (purpose + '.zip')
        download_artifact(SOURCE_REPO, item, archive)
        destination = output / 'candidates/windows' if purpose == 'windows-candidate' else output / 'proofs' / purpose
        extract(archive, destination, item['members'])
        archive.unlink()
    result = verify_prepared(output, source_tree, pin)
    subprocess.run([sys.executable, '-B', str(Path(source_tree) / 'infra/mouse-services/public-probe.py'),
                    '--output', str(output / 'public-services.json'), '--require-ready', '--require-connections', '--require-avatars', '--require-persistent-device-sessions', '--attempts', '3'],
                   check=True, timeout=300)
    persistent_public_policy(read(output / 'public-services.json'))
    write(output / 'prepared.json', {'pass': True, 'scope': 'windows', 'source': binding(pin), 'verified': result})


def predecessor_state(pin):
    value = {tag: release_snapshot(tag) for tag in PREDECESSOR_TAGS}
    value[MAC['tag']] = release_snapshot(MAC['tag'], pin['macosPublished']['publisher'])
    current = read_historical_feed(pin['protectedFeeds'][MAC['feed']])
    preserved_macos_identity(current)
    tag = 'quadro-macos-v' + current['version'] + '-arm64'
    value[tag] = release_snapshot(tag, current['publisher'])
    return value


def compare_installed(first, second):
    require(first['package'] == second['package']
            and first['installed']['sha256'] == second['installed']['sha256']
            and first['installed']['asar'] == second['installed']['asar']
            and first['installed']['nativeAddon'] == second['installed']['nativeAddon'],
            'Fresh publisher did not install the identical source-tested executable/ASAR/native payload')


def publish(output, source_tree, pin, prepared_artifact, windows_artifact):
    require_ready(pin)
    publisher = publisher_identity()
    require(type(prepared_artifact) is int and prepared_artifact > 0
            and type(windows_artifact) is int and windows_artifact > 0 and prepared_artifact != windows_artifact,
            'Distinct exact prepared and fresh Windows publisher artifacts required')
    output = Path(output)
    require(not output.exists(), 'Publication output must be fresh')
    output.mkdir(parents=True)
    receipt = {'schema': 1, 'version': VERSION, 'scope': 'windows', 'source': pin['source'], 'sourceRun': pin['run'],
               'sourceAttempt': pin['attempt'], 'publisher': publisher, 'publisherRun': int(os.environ['GITHUB_RUN_ID']),
               'publisherAttempt': int(os.environ['GITHUB_RUN_ATTEMPT']), 'pin': pin,
               'physicalPhoneVerified': False, 'physicalUserDeviceVerified': False, 'fullAcceptance': False, 'pass': False}
    record = lambda: write(output / 'receipt.json', receipt)
    record()
    try:
        prepared = output / 'prepared'
        receipt['preparedProvenance'] = read_publisher_artifact(prepared_artifact, 'prepared', prepared, publisher)
        original = verify_prepared(prepared, source_tree, pin)
        receipt['sourceProvenance'] = source_provenance(pin)
        fresh = output / 'fresh-windows'
        provenance = read_publisher_artifact(windows_artifact, 'windows', fresh, publisher)
        package = prepared / 'candidates/windows' / KINDS['windows']['package']
        execution = {'sha': publisher, 'runId': os.environ['GITHUB_RUN_ID'], 'attempt': os.environ['GITHUB_RUN_ATTEMPT']}
        native = native_verify(source_tree, fresh / 'mouse65-native', package, pin, execution)
        compare_installed(original['native']['windows'], native)
        upgrade = upgrade_verify(source_tree, fresh / 'mouse65-native/upgrades/windows56', package)
        owner = owner_verify(source_tree, fresh / 'mouse65-native/owner', package, pin, execution)
        account_upgrade = account_upgrade_verify(source_tree, fresh / 'mouse65-native/upgrades/account56', package, pin, execution)
        receipt['fresh'] = {'windows': {'provenance': provenance, 'native': native, 'actual56Upgrade': upgrade, 'owner': owner,
                                      'signedIn56Upgrade': account_upgrade}}
        subprocess.run([sys.executable, '-B', str(Path(source_tree) / 'infra/mouse-services/public-probe.py'),
                        '--output', str(output / 'public-services.json'), '--require-ready', '--require-connections', '--require-avatars', '--require-persistent-device-sessions', '--attempts', '3'],
                       check=True, timeout=300)
        persistent_public_policy(read(output / 'public-services.json'))
        before = registry_state()
        validate_previous_registry(before, pin)
        receipt['macosPublished'] = verify_published_macos(pin, before, output / 'macos-anchor', source_tree)
        predecessors = predecessor_state(pin)
        receipt.update(registryBefore=before, predecessorsBefore=predecessors, releases={})
        record()
        base, definition = f'repos/{RELEASE_REPO}', KINDS['windows']
        require(api(f'{base}/releases/tags/{definition["tag"]}', missing=True) is None
                and api(f'{base}/git/ref/tags/{definition["tag"]}', missing=True) is None,
                'Windows65 release/tag already exists; inspect before resuming')
        release_dir = output / 'release/windows'
        release_dir.mkdir(parents=True)
        for name in pin['files']['windows']:
            shutil.copyfile(prepared / 'candidates/windows' / name, release_dir / name)
        (release_dir / 'SHA256SUMS.txt').rename(release_dir / 'source-SHA256SUMS.txt')
        for purpose in PLATFORM_PROOFS['windows']:
            archive_proof(prepared / 'proofs' / purpose, release_dir / ('mouse65-' + purpose + '-source-evidence.zip'))
        archive_proof(fresh, release_dir / 'mouse65-windows-publisher-evidence.zip')
        write(release_dir / 'verification-evidence.json', {'source': binding(pin), 'publisher': execution,
              'sourceNative': original['native'], 'freshNative': receipt['fresh']['windows'], 'pin': pin,
              'macosPublished': pin['macosPublished'], 'physicalUserDeviceVerified': False, 'fullAcceptance': False})
        changes = '\n'.join('- ' + text for text in pin['changes'])
        notes = f'Mouse {VERSION} — Windows x64.\n\n{changes}\n\n'
        notes += f'Исходники `{pin["source"]}`, [native CI](https://github.com/{SOURCE_REPO}/actions/runs/{pin["run"]}), attempt {pin["attempt"]}. '
        notes += 'Один EXE установлен на двух Windows runners исходной сборки и на отдельном runner издателя без пересборки. '
        notes += 'Проверены реальные действия приложения, сохранение профиля после перезапуска, локальные пароли, файлы Флэша, комнаты, блокнот, документы и редактор снимков.\n\n'
        notes += 'Проверены замена опубликованной Windows 6.0.56 и её настоящая кнопка обновления до 6.0.65 с сохранением профиля. '
        notes += 'Проверка кнопки использует изолированную доставку тех же байтов кандидата. Предварительно подтверждены публикация Mac 6.0.65 и его публичный установщик.\n\n'
        signed = native['authenticode']['installer']['status'] == 'Valid'
        notes += ('Подпись Authenticode проверена для конкретного установщика.\n' if signed
                  else 'Предварительная сборка без Authenticode.\n')
        notes += 'Проверки выполнены в CI. Физический компьютер владельца отдельно не проверялся.\n'
        (release_dir / 'README-Mouse-6.0.65-Windows.txt').write_text(notes, encoding='utf-8')
        (release_dir / 'SHA256SUMS.txt').write_text(''.join(sha(file) + '  ' + file.name + '\n'
            for file in sorted(release_dir.iterdir())), encoding='utf-8')
        payload = {file.name: identity(file) for file in release_dir.iterdir()}
        require(registry_state() == before and predecessor_state(pin) == predecessors,
                'Canonical channels or immutable predecessor releases changed before draft creation')
        release = api(f'{base}/releases', 'POST', {'tag_name': definition['tag'], 'target_commitish': publisher,
                      'name': f'Mouse {VERSION} — Windows x64', 'body': notes, 'draft': True,
                      'prerelease': True, 'make_latest': 'false'})
        item = receipt['releases']['windows'] = {'id': release['id'], 'payload': payload, 'published': False}
        record()
        for name in payload:
            upload_asset(release['id'], release_dir / name)
        release = api(f'{base}/releases/{release["id"]}')
        verify_release(release, 'windows', publisher, payload, True)
        require(registry_state() == before and predecessor_state(pin) == predecessors,
                'Canonical channels or predecessor releases changed before activation')
        release = api(f'{base}/releases/{release["id"]}', 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
        verify_release(release, 'windows', publisher, payload, False)
        tag = api(f'{base}/git/ref/tags/{definition["tag"]}')
        validate_release_tag(tag, definition['tag'], publisher)
        item.update(published=True, release=release, tagObject=tag['object'], publicAssets={})
        record()
        for asset in release['assets']:
            item['publicAssets'][asset['name']] = anonymous_asset(asset['browser_download_url'], payload[asset['name']])
            record()
        require(registry_state() == before and predecessor_state(pin) == predecessors,
                'Publication lease or predecessor release changed during full public downloads')
        validate_release_tag(api(f'{base}/git/ref/tags/{definition["tag"]}'), definition['tag'], publisher)
        package_identity = pin['files']['windows'][definition['package']]
        feed = {'schema': 1, 'version': VERSION, 'platform': 'win32', 'arch': 'x64',
                'url': f'https://github.com/{RELEASE_REPO}/releases/download/{definition["tag"]}/{definition["package"]}',
                'size': package_identity['size'], 'digest': 'sha256:' + package_identity['sha256'], 'publishedAt': release['published_at'],
                'prerelease': True, 'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'],
                'publisher': publisher, 'freshPublisherInstallVerified': True, 'physicalPhoneVerified': False,
                'fullAcceptance': False, 'notes': '\n'.join(pin['changes'])}
        content = json.dumps(feed, ensure_ascii=False, indent=2) + '\n'
        raw = content.encode('utf-8')
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        expected_blobs = {definition['feed']: blob}
        tree = api(f'{base}/git/trees', 'POST', {'base_tree': before['tree'],
                   'tree': [{'path': definition['feed'], 'mode': '100644', 'type': 'blob', 'content': content}]})
        commit = api(f'{base}/git/commits', 'POST', {'message': 'Publish verified Mouse65 Windows update feed after Mac65',
                                                  'tree': tree['sha'], 'parents': [before['commit']]})
        require(api(f'{base}/git/ref/heads/main')['object']['sha'] == before['commit'], 'Main lease changed before compare-and-swap')
        receipt['feedIntent'] = {'parent': before['commit'], 'commit': commit['sha'], 'blobs': expected_blobs, 'feeds': {'windows': feed}}
        record()
        api(f'{base}/git/refs/heads/main', 'PATCH', {'sha': commit['sha'], 'force': False})
        after = registry_state()
        require(after['commit'] == commit['sha'], 'Activated main commit readback differs')
        check_registry_change(before, after, expected_blobs, 'windows')
        require(predecessor_state(pin) == predecessors, 'A historical or current preserved Mac release was changed')
        receipt.update({'registryAfter': after, 'channelsActivated': True, 'protectedFeedsAndPredecessorsPreserved': True,
                        'freshPublisherInstallVerified': True, 'actual56UpgradeVerified': True, 'actualSignedIn56UpgradeVerified': True,
                        'ownerContinuityVerified': True, 'windowsOnlyPublication': True,
                        'macos65PublicationVerified': True, 'mouseTvPreserved': True, 'physicalTVVerified': False, 'pass': True})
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
    parser.add_argument('--windows-artifact', type=int)
    args = parser.parse_args()
    pin = configure(args.pin)
    if args.phase == 'check-pin':
        print(json.dumps({'source': pin['source'], 'reviewed': True, 'scope': 'windows'}))
        return
    require(args.output is not None and args.source_tree is not None, 'Output and exact source checkout required')
    if args.phase == 'prepare':
        prepare(args.output, args.source_tree, pin)
    elif args.phase == 'verify-prepared':
        verify_prepared(args.output, args.source_tree, pin)
    else:
        publish(args.output, args.source_tree, pin, args.prepared_artifact, args.windows_artifact)


if __name__ == '__main__':
    main()
