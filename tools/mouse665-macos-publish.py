#!/usr/bin/env python3
# Mac65 successor of immutable Mac64 publisher e7189de4f62763215ad0aa8458922505db39636a.
"""Publish the exact verified Mac65 candidate; Windows/Linux/Android remain unchanged."""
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
BRANCH = 'mouse/publish65-macos-session'
WORKFLOW = '.github/workflows/publish-mouse665-macos.yml'
SOURCE_WORKFLOW = '.github/workflows/mouse-macos-ui65.yml'
SOURCE_BRANCH = 'mouse/macos65-session-continuity'
PIN_PATH = 'tools/mouse665-macos-pin.json'
KINDS = {
    'macos': {'platform': 'darwin', 'arch': 'arm64', 'runner': 'macos-26',
              'package': 'Mouse-Browser-6.0.65-mac-arm64.dmg',
              'manifest': 'mouse-build.json', 'candidate': 'mouse65-macos-arm64-candidate',
              'tag': 'quadro-macos-v6.0.65-arm64', 'feed': 'channels/mouse/macos-arm64.json',
              'previousVersion': '6.0.64', 'previousBlob': '6561e1de4df71f6475c48090257de3bfc5c429f8'},
}
COMMON_JOBS = {'public-readiness', 'tv-contracts'}
PLATFORM_JOBS = {'macos': {'mouse-arm64'}}
PLATFORM_PROOFS = {'macos': ('macos', 'ui-contracts', 'public-readiness')}
JOB_NAMES = {'public-readiness': 'Mouse65 public identity and file rendezvous readiness',
             'tv-contracts': 'Mouse65 glass chrome and retained profile contracts',
             'mouse-arm64': 'Mouse65 installed macOS arm64 session continuity'}
PROOF_NAMES = {'macos': 'mouse65-macos-arm64-verification-',
               'ui-contracts': 'mouse65-tv-contracts-', 'public-readiness': 'mouse65-public-readiness-'}
ARTIFACT_JOBS = {'macos': 'mouse-arm64', 'ui-contracts': 'tv-contracts', 'public-readiness': 'public-readiness'}
WORKSPACE_RESTORE_PHASES = ('b', 'return-a', 'restored-a')
WORKSPACE_RESTORE_RAW = {
    'workspace65-' + phase + suffix + '.json'
    for phase in WORKSPACE_RESTORE_PHASES for suffix in ('', '-entry', '-observed', '-exit', '-termination')
} | {'workspace65-b-closed-files.json', 'workspace65-return-a-closed-files.json', 'workspace65-a-vault-before.json',
     'workspace65-native.log'} | {
    'workspace65-' + label + '.png'
    for label in ('b-before-logout', 'a-offer', 'a-cancel-dialog', 'a-restore-dialog', 'a-restored')
}
REQUIRED_PROOF_MEMBERS = {
    'macos': {'mouse65-native/summary.json', 'mouse65-avatars/avatar-summary.json', 'mouse65-notebook/notebook-summary.json',
              'mouse65-documents/documents-summary.json', 'mouse65-owner/owner-summary.json',
              'mouse65-owner/owner-write.json', 'mouse65-owner/owner-read.json', 'mouse65-owner/owner-guest-read.json',
              'mouse65-owner/account665-write.json', 'mouse65-owner/account665-read.json', 'mouse65-owner/account665-guest-read.json',
              'mouse65-owner/password65-write.json', 'mouse65-owner/password65-read.json', 'mouse65-owner/mouse665-fullscreen.json',
              'mouse65-owner/mouse665-gestures.json',
              'mouse65-notebook/tools64-capture.json', 'mouse65-notebook/tools64-controls.json',
              'mouse65-notebook/capture-preservation65.json',
              'upgrades/mac64/upgrade-acceptance.json', 'upgrades/account64/account665-upgrade.json',
              'upgrades/account64/account-upgrade64.json', 'upgrades/account64/account-upgrade65.json'},
    'ui-contracts': {'room-tabs/summary.json', 'room-tabs/room-tabs-dark.png', 'room-tabs/room-tabs-light.png',
                     'ui/summary.json', 'avatars/avatar-ui-result.json', 'room-raster/room-surface-raster.json',
                     'notebook/summary.json', 'own-site-theme/summary.json', 'documents/documents-ui.json', 'input-anchor/summary.json',
                     'capture64/summary.json', 'room-raster/chrome-edges-raster.json',
                     'capture-preservation65/summary.json', 'start-page/start-ui.json'},
    'public-readiness': {'mouse65-public-readiness.json'},
}
REQUIRED_PROOF_MEMBERS['macos'].update('mouse65-owner/' + name for name in WORKSPACE_RESTORE_RAW)
TV_FEED = 'platforms/android/mouse-tv/latest.json'
TV_FEED_BLOB = 'c3c8e6fd5a6e8ecd82cb2c8f09c83b0d35b977ea'
TV_DOWNLOAD = {'platform': 'androidTv', 'version': '1.0.1', 'filename': 'Mouse-TV-1.0.1-Android.apk',
               'url': '/downloads/Mouse-TV-1.0.1-Android.apk', 'size': 1471713,
               'sha256': '66e2fd71ff35bb66b7326b554471146fbcaaca8c6d9b3038cff43347f3277407'}
PROTECTED_FEEDS = ('channels/mouse/home-android.json', 'platforms/windows/mouse-x64/latest.json',
                   'platforms/linux/mouse-x64/latest.json', TV_FEED, 'registry.json')
PROTECTED_BASELINE = {
    'channels/mouse/home-android.json': 'b59b6260ec8c97fb973ea49e281e8b537897cdbb',
    'platforms/windows/mouse-x64/latest.json': '073bdd823fab4dc37dcac312c6b11f9859506703',
    'platforms/linux/mouse-x64/latest.json': 'a2785eb072ab4e564d063e5618c2f5fb8c516da6',
    TV_FEED: TV_FEED_BLOB,
}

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
PREDECESSOR_TAG_COMMITS['mouse-home-android-v6.0.63'] = 'd0b10948253ce52c9c28c84bbf7078ddcd906bd0'
PREDECESSOR_TAG_COMMITS['mouse-home-android-v6.0.64'] = '5aa8212f94a3ddc18042784ea47257b403e663d1'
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
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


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


def verify_auxiliary_proofs(proofs, source_tree, pin):
    proofs, source_tree = Path(proofs), Path(source_tree)
    ui = proofs / 'ui-contracts'
    room = read(ui / 'room-tabs/summary.json')
    require(room.get('pass') is True and room.get('pageErrors') == [], 'Room tab UI source evidence did not pass')
    hashes = room.get('sourceHashes')
    require(isinstance(hashes, dict) and set(hashes) == {'browser.js', 'room-tabs.js', 'room-tabs.css', 'index.html',
            'mouse-613-ui.js', 'mouse-613.css', 'mac-workspace-polish.css', 'browser.css', 'chrome-glass.css', 'layout.js', 'mac-polish.css'},
            'Room tab UI source hashes are incomplete')
    for name, digest in hashes.items():
        require(exact_sha(digest) and sha(source_tree / 'desktop/mouse' / name) == digest,
                'Room tab UI proof belongs to different source bytes')
    settings = read(ui / 'ui/summary.json')
    require(settings.get('version') == VERSION and type(settings.get('passed')) is int and settings['passed'] >= 11,
            'Mac65 Settings/Flash and retained UI evidence did not pass')
    avatars = read(ui / 'avatars/avatar-ui-result.json')
    require(avatars.get('passed') is True and avatars.get('errors') == [], 'Avatar renderer source evidence did not pass')
    require(read(ui / 'room-raster/room-surface-raster.json').get('pass') is True,
            'Room raster source evidence did not pass')
    readiness = read(proofs / 'public-readiness/mouse65-public-readiness.json')
    require(readiness.get('ready') is True and readiness.get('connectionRequestsRequired') is True
            and readiness.get('avatarPresetsRequired') is True and readiness.get('persistentDeviceSessionsRequired') is True
            and readiness.get('identity', {}).get('persistentDeviceSessionsReady') is True
            and type(readiness['identity'].get('persistentDeviceSessionsVersion')) is int
            and readiness['identity']['persistentDeviceSessionsVersion'] == 1, 'Complete public source readiness and persistent device-session policy required')
    renderer = renderer_verify(source_tree, ui, pin)
    return {'roomTabs': identity(ui / 'room-tabs/summary.json'), 'settingsAndFlash': identity(ui / 'ui/summary.json'),
            'avatars': identity(ui / 'avatars/avatar-ui-result.json'),
            'roomRaster': identity(ui / 'room-raster/room-surface-raster.json'),
            'publicReadiness': identity(proofs / 'public-readiness/mouse65-public-readiness.json'),
            'renderer': renderer}


def required_raw_receipt(directory, relative):
    file = Path(directory) / relative
    require(file.is_file() and not file.is_symlink() and 0 < file.stat().st_size <= 8 * 1024 * 1024,
            'Mandatory Mac65 raw receipt missing, nonregular or unbounded: ' + relative)
    return file


def renderer_verify(source_tree, directory, pin):
    tree = verify_checkout(source_tree, pin)
    for relative in ('capture-preservation65/summary.json', 'start-page/start-ui.json'):
        required_raw_receipt(directory, relative)
    spec = importlib.util.spec_from_file_location('mouse65_renderer_reader', tree / 'tools/mouse665-renderer-evidence.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.verify(Path(directory), tree, {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])})


def scoped_kinds(pin):
    require(isinstance(pin.get('scope'), str) and pin['scope'] in KINDS,
            'Publication scope must be exactly macos')
    return {pin['scope']: KINDS[pin['scope']]}


def required_jobs(pin):
    scoped_kinds(pin)
    return COMMON_JOBS | PLATFORM_JOBS[pin['scope']]


def require_ready(pin):
    require(isinstance(pin, dict) and pin.get('template') is False and pin.get('readiness') == 'READY',
            'NOT_READY desktop65 template cannot prepare or publish')


def configure(path):
    pin = read(path)
    require_ready(pin)
    require(set(pin) == {'schema', 'version', 'scope', 'template', 'readiness', 'publicationMode', 'physicalPhoneVerified',
                        'fullAcceptance', 'source', 'workflow', 'workflowSha256', 'branch', 'run', 'attempt',
                        'jobs', 'artifacts', 'files', 'changes'}, 'Closed reviewed Mac65 pin required')
    require(pin.get('schema') == 1 and pin.get('version') == VERSION and pin.get('template') is False,
            'Unreviewed desktop65 template cannot publish')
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
        expected_runner = 'macos-26' if key == 'mouse-arm64' else 'ubuntu-24.04'
        require(set(job) == {'id', 'name', 'runner'} and type(job['id']) is int and job['id'] > 0
                and job['name'] == JOB_NAMES[key]
                and job['runner'] == expected_runner, 'Malformed native job pin: ' + key)
        ids.append(job['id'])
    require(len(set(ids)) == len(ids), 'Native jobs cannot reuse an identity')
    artifacts = pin.get('artifacts', {})
    expected = {pin['scope'] + '-candidate', *PLATFORM_PROOFS[pin['scope']]}
    require(isinstance(artifacts, dict) and set(artifacts) == expected, 'Scoped candidate and every desktop removal proof archive required')
    artifact_ids = []
    for key, item in artifacts.items():
        require(set(item) == {'id', 'name', 'job', 'size', 'sha256', 'members'} and type(item['id']) is int and item['id'] > 0,
                'Exact artifact ID required')
        validate_file_pin({k: item[k] for k in ('size', 'sha256')})
        kind = key.removesuffix('-candidate')
        expected_name = KINDS[kind]['candidate'] if key.endswith('-candidate') else PROOF_NAMES[key] + str(pin['attempt'])
        require(item['name'] == expected_name and item['job'] == ARTIFACT_JOBS[kind], 'Artifact purpose/job mismatch')
        validate_member_map(item['members'])
        if key in REQUIRED_PROOF_MEMBERS:
            require(REQUIRED_PROOF_MEMBERS[key] <= set(item['members']), 'Required raw source proof members missing: ' + key)
        artifact_ids.append(item['id'])
    require(len(set(artifact_ids)) == len(artifact_ids), 'Artifacts must be distinct')
    require(isinstance(pin.get('files'), dict) and set(pin['files']) == set(kinds), 'Scoped platform requires exact files')
    for kind, definition in kinds.items():
        names = {definition['package'], definition['manifest'], 'SHA256SUMS'}
        if kind == 'macos':
            names.add('Mouse-Browser-6.0.65-mac-arm64.zip')
        require(set(pin['files'][kind]) == names, 'Candidate member set differs: ' + kind)
        for item in pin['files'][kind].values():
            validate_file_pin(item)
        require(artifacts[kind + '-candidate']['members'] == pin['files'][kind],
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


def verify_checkout(source_tree, pin):
    source_tree = Path(source_tree).resolve()
    commit = subprocess.check_output(['git', '-C', str(source_tree), 'rev-parse', 'HEAD'], text=True).strip()
    require(commit == pin['source'], 'Verifier checkout is not exact pinned source')
    result = subprocess.run(['git', '-C', str(source_tree), 'diff', '--quiet', 'HEAD', '--', 'tools', 'desktop', 'shared/mouse-avatars', 'infra/mouse-services'], check=False)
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


def expected_execution(summary, pin, execution=None):
    expected = execution or {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
    require(summary.get('execution') == expected, 'Native receipt belongs to another execution run/attempt')


def native_verify(source_tree, proof_dir, package, pin, execution=None):
    expected_execution(read(Path(proof_dir) / 'summary.json'), pin, execution)
    command = [sys.executable, '-B', str(Path(source_tree) / 'tools/mouse665-macos-native.py'), '--verify-only',
               '--output', str(Path(proof_dir).resolve()), '--source-tree', str(Path(source_tree).resolve()),
               '--package', str(Path(package).resolve()), '--source', pin['source'],
               '--run', str(pin['run']), '--attempt', str(pin['attempt'])]
    subprocess.run(command, check=True, timeout=300)
    return identity(Path(proof_dir) / 'summary.json')


def avatar_verify(source_tree, proof_dir, package, pin, execution=None):
    """Use the exact reviewed source reader with separate source/execution bindings."""
    tree = verify_checkout(source_tree, pin)
    binding = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
    expected = execution or binding
    expected_execution(read(Path(proof_dir) / 'avatar-summary.json'), pin, expected)
    spec = importlib.util.spec_from_file_location('mouse65_avatar_source_reader', tree / 'tools/mouse665-avatar-native.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.verify(Path(proof_dir), Path(package), tree, binding, expected)
    return identity(Path(proof_dir) / 'avatar-summary.json')


def notebook_verify(source_tree, proof_dir, package, pin, execution=None):
    tree = verify_checkout(source_tree, pin)
    binding = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
    expected = execution or binding
    expected_execution(read(Path(proof_dir) / 'notebook-summary.json'), pin, expected)
    # Both source and fresh publisher installations must carry the original
    # receipt. The pinned source reader below replays its native input, first
    # capture pixels, page identities and source/execution/package bindings.
    required_raw_receipt(proof_dir, 'capture-preservation65.json')
    spec = importlib.util.spec_from_file_location('mouse65_notebook_source_reader', tree / 'tools/mouse665-notebook-native.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.verify(Path(proof_dir), Path(package), tree, binding, expected)
    return identity(Path(proof_dir) / 'notebook-summary.json')


def documents_verify(source_tree, proof_dir, package, pin, execution=None):
    tree = verify_checkout(source_tree, pin)
    binding = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
    expected = execution or binding
    expected_execution(read(Path(proof_dir) / 'documents-summary.json'), pin, expected)
    spec = importlib.util.spec_from_file_location('mouse65_documents_source_reader', tree / 'tools/mouse665-documents-native.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.verify(Path(proof_dir), Path(package), tree, binding, expected)
    return identity(Path(proof_dir) / 'documents-summary.json')


def owner_verify(source_tree, proof_dir, package, pin, execution=None):
    """Replay raw continuity and explicit A/B/A restore against the frozen source."""
    tree = verify_checkout(source_tree, pin)
    binding = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
    expected = execution or binding
    report = read(Path(proof_dir) / 'owner-summary.json')
    expected_execution(report, pin, expected)
    for relative in sorted(WORKSPACE_RESTORE_RAW):
        required_raw_receipt(proof_dir, relative)
    chain = report.get('workspaceRestore')
    require(isinstance(chain, dict) and chain.get('phases') == list(WORKSPACE_RESTORE_PHASES)
            and isinstance(chain.get('observedPids'), dict) and set(chain['observedPids']) == set(WORKSPACE_RESTORE_PHASES)
            and all(type(pid) is int and pid > 0 for pid in chain['observedPids'].values())
            and len(set(chain['observedPids'].values())) == 3 and type(chain.get('pid')) is int
            and chain['pid'] == chain['observedPids']['b'] and type(chain.get('exitCode')) is int and chain['exitCode'] == 0
            and chain.get('flag') == '--mouse-665-owner-read' and type(chain.get('elapsedMs')) is int
            and 0 < chain['elapsedMs'] <= 370000 and chain.get('log') == 'workspace65-native.log'
            and chain.get('logSha256') == sha(Path(proof_dir) / 'workspace65-native.log'),
            'Complete installed A/B/A workspace restore chain required')
    spec = importlib.util.spec_from_file_location('mouse65_owner_source_reader', tree / 'tools/mouse665-owner-native.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    verified = module.verify(Path(proof_dir), Path(package), tree, binding, expected)
    require(verified == report, 'Source owner reader did not return the exact raw summary')
    return identity(Path(proof_dir) / 'owner-summary.json')


def account_upgrade_verify(source_tree, proof_dir, package, pin, execution=None):
    """Replay real signed-in64/v1-vault migration, separate from fresh signup65."""
    tree = verify_checkout(source_tree, pin)
    binding = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
    expected = execution or binding
    report = read(Path(proof_dir) / 'account665-upgrade.json')
    expected_execution(report, pin, expected)
    require(report.get('passed') is True and report.get('actualSignedIn64Upgrade') is True
            and report.get('fixtureOnly') is True and report.get('physicalUserDeviceVerified') is False,
            'Actual signed-in published64 to65 account and v1-vault evidence required')
    spec = importlib.util.spec_from_file_location('mouse65_account_upgrade_source_reader', tree / 'tools/mouse665-account-upgrade-evidence.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.verify(Path(proof_dir), Path(package), tree, binding, expected)
    return identity(Path(proof_dir) / 'account665-upgrade.json')


def upgrade_verify(source_tree, proof_dir, package):
    path = Path(source_tree) / 'tools/mouse665-upgrade-evidence.py'
    spec = importlib.util.spec_from_file_location('mouse665_published_predecessor_evidence', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    package = Path(package)
    result = module.verify(Path(proof_dir), 'darwin', '6.0.64', {'name': package.name, **identity(package)})
    require(result.get('from') == '6.0.64' and result.get('to') == VERSION
            and result.get('platform') == 'darwin' and result.get('publicChannelDownloadVerified') is False,
            'Actual immutable Mac64 replacement and native Update button evidence required')
    # The source verify() returns the freshly re-read raw proof. Its CLI writes
    # the acceptance envelope separately; validate that actual archived record.
    flags = {'schema': 'mouse-mac64-upgrade-acceptance/v1', 'passed': True,
             'actual64Upgrade': True, 'physicalUserDeviceVerified': False}
    require(not set(flags).intersection(result), 'Raw upgrade proof must not impersonate its acceptance envelope')
    receipt_path = Path(proof_dir) / 'upgrade-acceptance.json'
    require(receipt_path.is_file() and not receipt_path.is_symlink()
            and 0 < receipt_path.stat().st_size <= 8 * 1024 * 1024,
            'Actual archived Mac64 upgrade acceptance receipt required')
    receipt = read(receipt_path)
    require(json.dumps(receipt, sort_keys=True, allow_nan=False) ==
            json.dumps({**flags, **result}, sort_keys=True, allow_nan=False),
            'Archived Mac64 upgrade acceptance differs from verified raw evidence')
    return receipt


def verify_prepared(output, source_tree, pin):
    require_ready(pin)
    output = Path(output)
    verify_checkout(source_tree, pin)
    require(read(output / 'reviewed-pin.json') == pin, 'Prepared reviewed pin differs')
    verify_source_archives(output, pin)
    for kind in scoped_kinds(pin):
        verify_candidate(kind, output / 'candidates' / kind, pin)
    package = output / 'candidates/macos' / KINDS['macos']['package']
    receipt = native_verify(source_tree, output / 'proofs/macos/mouse65-native', package, pin)
    avatars = avatar_verify(source_tree, output / 'proofs/macos/mouse65-avatars', package, pin)
    notebook = notebook_verify(source_tree, output / 'proofs/macos/mouse65-notebook', package, pin)
    documents = documents_verify(source_tree, output / 'proofs/macos/mouse65-documents', package, pin)
    owner = owner_verify(source_tree, output / 'proofs/macos/mouse65-owner', package, pin)
    account_upgrade = account_upgrade_verify(source_tree, output / 'proofs/macos/upgrades/account64', package, pin)
    upgrade = upgrade_verify(source_tree, output / 'proofs/macos/upgrades/mac64', package)
    auxiliary = verify_auxiliary_proofs(output / 'proofs', source_tree, pin)
    manifest = read(output / 'candidates/macos/mouse-build.json')
    for field, file in {'nativeProof': output / 'proofs/macos/mouse65-native/summary.json',
                        'notebookProof': output / 'proofs/macos/mouse65-notebook/notebook-summary.json',
                        'documentsProof': output / 'proofs/macos/mouse65-documents/documents-summary.json',
                        'ownerProof': output / 'proofs/macos/mouse65-owner/owner-summary.json',
                        'accountUpgradeProof': output / 'proofs/macos/upgrades/account64/account665-upgrade.json',
                        'upgradeProof': output / 'proofs/macos/upgrades/mac64/upgrade-acceptance.json'}.items():
        require(manifest.get(field) == {'name': file.name, **identity(file)}, 'Candidate proof identity differs: ' + field)
    require(manifest.get('actualInstalled') is True and manifest.get('actual64Upgrade') is True and manifest.get('actualSignedIn64Upgrade') is True
            and manifest.get('notarized') is False and manifest.get('signing') == 'ad-hoc'
            and manifest.get('publicChannelDownloadVerified') is False
            and manifest.get('freshPublisherInstallVerified') is False, 'Candidate acceptance scope differs')
    verify_source_archives(output, pin)
    return {'macos': receipt, 'avatars': avatars, 'notebook': notebook, 'documents': documents, 'owner': owner, 'signedIn64Upgrade': account_upgrade, 'actual64Upgrade': upgrade, 'auxiliary': auxiliary}


def prepare(output, source_tree, pin):
    require_ready(pin)
    output = Path(output)
    require(not output.exists(), 'Preparation output already exists')
    output.mkdir(parents=True)
    write(output / 'reviewed-pin.json', pin)
    verify_checkout(source_tree, pin)
    provenance = source_provenance(pin)
    write(output / 'source-provenance.json', provenance)
    for key, expected in pin['artifacts'].items():
        archive = output / (key + '.zip')
        download_artifact(SOURCE_REPO, expected, archive)
        if key.endswith('-candidate'):
            kind = key.removesuffix('-candidate')
            destination, files = output / 'candidates' / kind, pin['files'][kind]
        else:
            destination, files = output / 'proofs' / key, expected['members']
        extract(archive, destination, files)
        archive.unlink()
    result = verify_prepared(output, source_tree, pin)
    subprocess.run([sys.executable, '-B', str(Path(source_tree) / 'infra/mouse-services/public-probe.py'),
                    '--output', str(output / 'public-services.json'), '--require-ready', '--require-connections', '--require-avatars', '--require-persistent-device-sessions', '--attempts', '3'], check=True, timeout=300)
    write(output / 'prepared.json', {'pass': True, 'scope': pin['scope'], 'source': pin['source'], 'sourceRun': pin['run'],
                                   'sourceAttempt': pin['attempt'], 'nativeSummaries': result})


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


def validate_previous_registry(state, pin):
    for definition in scoped_kinds(pin).values():
        require(state['blobs'].get(definition['feed']) == definition['previousBlob'],
                'Official predecessor feed changed; review the current channel before publishing')
    require(all(state['blobs'].get(name) == blob for name, blob in PROTECTED_BASELINE.items()),
            'Reviewed Android64 TEST updater/Windows56/Linux42/TV1.0.1 feed changed before Mac65 publication')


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
    expected_name = 'mouse65-publisher-' + purpose + '-' + str(attempt)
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
        verify_prepared(prepared, source_tree, pin)
        receipt['sourceProvenance'] = source_provenance(pin)
        receipt['fresh'] = {}
        for kind in kinds:
            artifact_id = artifact_ids[kind]
            directory = output / ('fresh-' + kind)
            provenance = read_publisher_artifact(artifact_id, kind, directory, publisher)
            summary = native_verify(source_tree, directory / 'mouse65-native', prepared / 'candidates' / kind / KINDS[kind]['package'], pin,
                                    {'sha': publisher, 'runId': os.environ['GITHUB_RUN_ID'], 'attempt': os.environ['GITHUB_RUN_ATTEMPT']})
            avatars = avatar_verify(source_tree, directory / 'mouse65-avatars', prepared / 'candidates' / kind / KINDS[kind]['package'], pin,
                                    {'sha': publisher, 'runId': os.environ['GITHUB_RUN_ID'], 'attempt': os.environ['GITHUB_RUN_ATTEMPT']})
            notebook = notebook_verify(source_tree, directory / 'mouse65-notebook', prepared / 'candidates' / kind / KINDS[kind]['package'], pin,
                                    {'sha': publisher, 'runId': os.environ['GITHUB_RUN_ID'], 'attempt': os.environ['GITHUB_RUN_ATTEMPT']})
            documents = documents_verify(source_tree, directory / 'mouse65-documents', prepared / 'candidates' / kind / KINDS[kind]['package'], pin,
                                    {'sha': publisher, 'runId': os.environ['GITHUB_RUN_ID'], 'attempt': os.environ['GITHUB_RUN_ATTEMPT']})
            owner = owner_verify(source_tree, directory / 'mouse65-owner', prepared / 'candidates' / kind / KINDS[kind]['package'], pin,
                                 {'sha': publisher, 'runId': os.environ['GITHUB_RUN_ID'], 'attempt': os.environ['GITHUB_RUN_ATTEMPT']})
            account_upgrade = account_upgrade_verify(source_tree, directory / 'upgrades/account64', prepared / 'candidates' / kind / KINDS[kind]['package'], pin,
                                 {'sha': publisher, 'runId': os.environ['GITHUB_RUN_ID'], 'attempt': os.environ['GITHUB_RUN_ATTEMPT']})
            upgrade = upgrade_verify(source_tree, directory / 'upgrades/mac64', prepared / 'candidates' / kind / KINDS[kind]['package'])
            receipt['fresh'][kind] = {'provenance': provenance, 'summary': summary, 'avatars': avatars, 'notebook': notebook, 'documents': documents, 'owner': owner, 'signedIn64Upgrade': account_upgrade, 'actual64Upgrade': upgrade}
        subprocess.run([sys.executable, '-B', str(Path(source_tree) / 'infra/mouse-services/public-probe.py'),
                        '--output', str(output / 'public-services.json'), '--require-ready', '--require-connections', '--require-avatars', '--require-persistent-device-sessions', '--attempts', '3'], check=True, timeout=300)
        before = registry_state()
        validate_previous_registry(before, pin)
        predecessors = {tag: release_snapshot(tag) for tag in PREDECESSOR_TAGS}
        receipt['registryBefore'] = before
        receipt['predecessorsBefore'] = predecessors
        receipt['releases'] = {}
        record()
        base = f'repos/{RELEASE_REPO}'
        # The selected release must be absent. The other platform is protected.
        for definition in kinds.values():
            require(api(f'{base}/releases/tags/{definition["tag"]}', missing=True) is None
                    and api(f'{base}/git/ref/tags/{definition["tag"]}', missing=True) is None,
                    'New desktop65 release/tag already exists; inspect before resuming')
        for kind, definition in kinds.items():
            release_dir = output / 'release' / kind
            release_dir.mkdir(parents=True)
            for name in pin['files'][kind]:
                shutil.copyfile(prepared / 'candidates' / kind / name, release_dir / name)
            shutil.copyfile(release_dir / 'SHA256SUMS', release_dir / 'source-SHA256SUMS.txt')
            (release_dir / 'SHA256SUMS').unlink()
            if kind == 'macos':
                shutil.copyfile(release_dir / definition['package'], release_dir / 'Quadro-Browser-6.0.65-mac-arm64.dmg')
            archive_proof(prepared / 'proofs' / kind, release_dir / ('mouse65-' + kind + '-source-evidence.zip'))
            for proof in ('ui-contracts', 'public-readiness'):
                archive_proof(prepared / 'proofs' / proof, release_dir / ('mouse65-' + proof + '-source-evidence.zip'))
            archive_proof(output / ('fresh-' + kind), release_dir / ('mouse65-' + kind + '-publisher-evidence.zip'))
            write(release_dir / 'verification-evidence.json', {'source': pin['source'], 'run': pin['run'], 'attempt': pin['attempt'],
                  'publisher': publisher, 'freshNative': receipt['fresh'][kind], 'pin': pin,
                  'physicalPhoneVerified': False, 'fullAcceptance': False})
            text = '\n'.join('- ' + value for value in pin['changes'])
            label = 'macOS Apple Silicon' if kind == 'macos' else 'Windows x64'
            notes = f'Mouse {VERSION} — {label}.\n\n{text}\n\n'
            notes += f'Исходники `{pin["source"]}`, [native CI](https://github.com/{SOURCE_REPO}/actions/runs/{pin["run"]}), attempt{pin["attempt"]}. '
            notes += 'Пакет повторно установлен на отдельном native runner издателя. Проверены настоящее окно приложения, ввод, отсутствие Порта и показа Дома, стеклянное оформление, передача файлов и сохранение профиля после перезапуска.\n\n'
            notes += 'Нативное Glass верхней и нижней панелей сохранено. При открытой Норе её поверхность и нижняя панель используют согласованный непрозрачный режим, сохраняя живые страницы и немедленное начало анимации.\n\n'
            notes += 'Проверены замена опубликованной Mac 6.0.64 и её настоящая кнопка обновления до 6.0.65 с сохранением профиля. Тест кнопки использует изолированную доставку тех же байтов кандидата.\n\n'
            notes += ('Mac: ad-hoc подпись, без Developer ID/нотариализации и Touch ID entitlement.\n' if kind == 'macos'
                      else 'Windows: предварительная сборка без Authenticode.\n')
            (release_dir / 'README-Mouse-6.0.65.txt').write_text(notes, encoding='utf-8')
            checksum_files = sorted(file for file in release_dir.iterdir() if file.name != 'SHA256SUMS.txt')
            (release_dir / 'SHA256SUMS.txt').write_text(''.join(sha(file) + '  ' + file.name + '\n' for file in checksum_files))
            payload = {file.name: identity(file) for file in release_dir.iterdir()}
            release = api(f'{base}/releases', 'POST', {'tag_name': definition['tag'], 'target_commitish': publisher,
                          'name': f'Mouse {VERSION} — ' + ('macOS Apple Silicon' if kind == 'macos' else 'Windows x64'),
                          'body': notes, 'draft': True, 'prerelease': True, 'make_latest': 'false'})
            receipt['releases'][kind] = {'id': release['id'], 'payload': payload, 'published': False}
            record()
            for name in payload:
                upload_asset(release['id'], release_dir / name)
            release = api(f'{base}/releases/{release["id"]}')
            verify_release(release, kind, publisher, payload, True)
        require(registry_state() == before and {tag: release_snapshot(tag) for tag in PREDECESSOR_TAGS} == predecessors,
                'Official registry or predecessor release changed before activation')
        for kind, item in receipt['releases'].items():
            release = api(f'{base}/releases/{item["id"]}', 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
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
        tree = api(f'{base}/git/trees', 'POST', {'base_tree': before['tree'], 'tree': entries})
        commit = api(f'{base}/git/commits', 'POST', {'message': 'Publish verified Mouse65 ' + pin['scope'] + ' update feed',
                                                  'tree': tree['sha'], 'parents': [before['commit']]})
        require(api(f'{base}/git/ref/heads/main')['object']['sha'] == before['commit'], 'Main lease changed before compare-and-swap')
        receipt['feedIntent'] = {'parent': before['commit'], 'commit': commit['sha'], 'blobs': expected_blobs, 'feeds': feeds}
        record()
        api(f'{base}/git/refs/heads/main', 'PATCH', {'sha': commit['sha'], 'force': False})
        after = registry_state()
        require(after['commit'] == commit['sha'], 'Main readback differs from activated commit')
        check_registry_change(before, after, expected_blobs, pin['scope'])
        require({tag: release_snapshot(tag) for tag in PREDECESSOR_TAGS} == predecessors, 'Historical release mutated')
        receipt.update({'registryAfter': after, 'channelsActivated': True, 'protectedFeedsAndPredecessorsPreserved': True,
                        'freshPublisherInstallVerified': True, 'ownerContinuityVerified': True, 'actual64UpgradeVerified': True, 'actualSignedIn64UpgradeVerified': True,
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
