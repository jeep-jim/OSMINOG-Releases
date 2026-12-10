#!/usr/bin/env python3
"""Read-only hosted acceptance of a complete Mouse65 Windows source run.

The repository publisher pin remains NOT_READY. Only completed acceptance emits
a separate candidate pin for human/agent review; this script cannot publish.
"""
import argparse
import base64
import zlib
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
import zipfile

READER_COMMIT = '8b8467450129def4ae97a74d0a8785140d309e70'
RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
SOURCE_REPO = 'jeep-jim/OSMINOG'
REVIEW_BRANCH = 'mouse/review65-windows-source'
REVIEW_WORKFLOW = '.github/workflows/review-mouse665-windows-source.yml'
SPEC_PATH = 'tools/mouse665-windows-source-review.json'
MAX_RESULT_BYTES = 16 * 1024**2
CHUNK_CHARS = 4096
PREREQUISITE_PATH = 'tools/mouse665-windows-macos-prerequisite.json'


def require(value, message):
    if not value:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'),
                       allow_nan=False) + '\n').encode('ascii')


def compressed_record(raw):
    # Preserve the original bytes, size and digest. Never parse/reserialize a source report.
    packed = zlib.compress(raw, level=9) if len(raw) >= 1024 else raw
    use_packed = len(packed) < len(raw)
    return {**digest(raw), 'encoding': 'zlib+base64' if use_packed else 'base64',
            'data': base64.b64encode(packed if use_packed else raw).decode('ascii')}


def charge_part(totals, name, size, prefixes):
    # Separate the primary installation, modern installation and common records.
    part = next((prefix for prefix in prefixes if name.startswith(prefix)), 'shared')
    totals[part] = totals.get(part, 0) + size
    require(totals[part] <= MAX_RESULT_BYTES, 'Raw installation or shared reports exceed bound: ' + part)


def digest(raw):
    return {'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read_json(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_RESULT_BYTES,
            'Bounded ordinary JSON input required')
    def pairs(items):
        result = dict(items)
        require(len(result) == len(items), 'Duplicate JSON key')
        return result
    def invalid(value):
        raise ValueError('Nonfinite JSON value')
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=pairs, parse_constant=invalid)


def check_spec(path):
    spec = read_json(path)
    require(isinstance(spec, dict) and set(spec) == {'schema', 'source', 'run', 'attempt'},
            'Closed source review specification required')
    require(type(spec['schema']) is int and spec['schema'] == 1
            and isinstance(spec['source'], str) and re.fullmatch('[a-f0-9]{40}', spec['source'])
            and all(type(spec[key]) is int and spec[key] > 0 for key in ('run', 'attempt')),
            'An exact source SHA/run/attempt must be reviewed before activation')
    return spec


def check_prerequisite(path):
    """An observed final Mac65 publication replaces the old hardcoded Mac64."""
    value = read_json(path)
    require(isinstance(value, dict) and set(value) == {'schema', 'version', 'readiness', 'macosPublished', 'protectedFeeds'}
            and type(value['schema']) is int and value['schema'] == 1 and value['version'] == '6.0.65'
            and value['readiness'] == 'READY', 'Actual final Mac65 prerequisite is NOT_READY')
    anchor, protected = value['macosPublished'], value['protectedFeeds']
    fields = {'publisher', 'source', 'sourceRun', 'sourceAttempt', 'releaseId', 'feedBlob', 'package',
              'releaseSnapshotSHA256', 'publicationReceiptSHA256', 'websiteResultSHA256', 'publication'}
    require(isinstance(anchor, dict) and set(anchor) == fields, 'Closed actual Mac65 publication prerequisite required')
    for field in ('publisher', 'source', 'feedBlob'):
        require(isinstance(anchor[field], str) and re.fullmatch('[a-f0-9]{40}', anchor[field]), 'Exact Mac65 commit/blob identity required')
    for field in ('sourceRun', 'sourceAttempt', 'releaseId'):
        require(type(anchor[field]) is int and anchor[field] > 0, 'Exact Mac65 run/attempt/release required')
    for field in ('releaseSnapshotSHA256', 'publicationReceiptSHA256', 'websiteResultSHA256'):
        require(isinstance(anchor[field], str) and re.fullmatch('[a-f0-9]{64}', anchor[field]), 'Exact Mac65 original receipt/snapshot digest required')
    package = anchor['package']
    require(isinstance(package, dict) and set(package) == {'size', 'sha256'} and type(package['size']) is int
            and 0 < package['size'] <= 1024**3 and isinstance(package['sha256'], str) and re.fullmatch('[a-f0-9]{64}', package['sha256']), 'Exact Mac65 public DMG bytes required')
    publication = anchor['publication']
    require(isinstance(publication, dict) and set(publication) == {'run', 'attempt', 'jobs', 'artifacts'}
            and all(type(publication[key]) is int and publication[key] > 0 for key in ('run', 'attempt')), 'Exact Mac65 publication attempt required')
    runners = {'preflight': 'ubuntu-24.04', 'prepare': 'ubuntu-24.04', 'fresh-macos': 'macos-26', 'publish': 'ubuntu-24.04', 'website': 'ubuntu-24.04'}
    jobs = publication['jobs']
    require(isinstance(jobs, dict) and set(jobs) == set(runners), 'All five completed Mac65 jobs must be pinned')
    for key, row in jobs.items():
        require(isinstance(row, dict) and set(row) == {'id', 'name', 'runner'} and type(row['id']) is int and row['id'] > 0
                and row['name'] == key and row['runner'] == runners[key], 'Exact Mac65 job identity required')
    require(len({row['id'] for row in jobs.values()}) == 5, 'Mac65 job identities must be distinct')
    artifacts = publication['artifacts']
    require(isinstance(artifacts, dict) and set(artifacts) == {'publication', 'website'}, 'Both complete Mac65 result ZIPs must be pinned')
    for key, row in artifacts.items():
        require(isinstance(row, dict) and set(row) == {'id', 'name', 'job', 'size', 'sha256'} and type(row['id']) is int and row['id'] > 0
                and row['name'] == 'mouse65-' + key + '-' + str(publication['attempt']) and row['job'] == ('publish' if key == 'publication' else 'website')
                and type(row['size']) is int and 0 < row['size'] <= 1024**3 and isinstance(row['sha256'], str)
                and re.fullmatch('[a-f0-9]{64}', row['sha256']), 'Exact Mac65 archive identity required before independent inventory')
    require(artifacts['publication']['id'] != artifacts['website']['id'], 'Mac65 publication and website ZIPs must be distinct')
    feeds = {'channels/mouse/home-android.json', 'channels/mouse/macos-arm64.json', 'platforms/android/mouse-tv/latest.json',
             'platforms/linux/mouse-x64/latest.json', 'registry.json'}
    require(isinstance(protected, dict) and set(protected) == feeds
            and all(isinstance(blob, str) and re.fullmatch('[a-f0-9]{40}', blob) for blob in protected.values())
            and protected['channels/mouse/macos-arm64.json'] == anchor['feedBlob'], 'Current protected feeds must bind the final Mac65 publication')
    return value


def git(tree, *args):
    return subprocess.check_output(['git', '-C', str(tree), *args], text=True, timeout=90).strip()


def clean_tracked(tree, expected):
    require(git(tree, 'rev-parse', 'HEAD') == expected, 'Checkout commit differs: ' + str(tree))
    require(not git(tree, 'status', '--porcelain', '--untracked-files=no'),
            'Tracked checkout bytes changed: ' + str(tree))


def review_context(root):
    source = os.environ.get('GITHUB_SHA', '')
    run = os.environ.get('GITHUB_RUN_ID', '')
    attempt = os.environ.get('GITHUB_RUN_ATTEMPT', '')
    require(os.environ.get('GITHUB_REPOSITORY') == RELEASE_REPO
            and os.environ.get('GITHUB_REF') == 'refs/heads/' + REVIEW_BRANCH
            and os.environ.get('GITHUB_WORKFLOW_REF') == RELEASE_REPO + '/' + REVIEW_WORKFLOW + '@refs/heads/' + REVIEW_BRANCH
            and os.environ.get('GITHUB_EVENT_NAME') in ('push', 'workflow_dispatch')
            and re.fullmatch('[a-f0-9]{40}', source) and re.fullmatch('[1-9][0-9]*', run)
            and re.fullmatch('[1-9][0-9]*', attempt), 'Unexpected read-only review execution')
    clean_tracked(root, source)
    return {'repository': RELEASE_REPO, 'workflow': REVIEW_WORKFLOW, 'branch': REVIEW_BRANCH,
            'sha': source, 'runId': int(run), 'attempt': int(attempt)}


def import_publisher(tree):
    clean_tracked(tree, READER_COMMIT)
    path = tree / 'tools/mouse665-windows-publish.py'
    require(path.is_file() and not path.is_symlink(), 'Frozen publisher reader missing')
    spec = importlib.util.spec_from_file_location('readonly_windows65_publisher', path)
    publisher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(publisher)
    original = publisher.api
    def get_only(endpoint, method='GET', data=None, missing=False):
        require(method == 'GET' and data is None, 'Read-only review refuses GitHub mutation')
        require(isinstance(endpoint, str) and any(endpoint.startswith('repos/' + repo + '/')
                for repo in (RELEASE_REPO, SOURCE_REPO)), 'Unexpected GitHub repository')
        return original(endpoint, method='GET', missing=missing)
    publisher.api = get_only
    return publisher


def collect_source_api(p, spec, source_tree):
    base = 'repos/' + SOURCE_REPO + '/actions'
    run = p.api(f'{base}/runs/{spec["run"]}/attempts/{spec["attempt"]}')
    require(run.get('id') == spec['run'] and run.get('run_attempt') == spec['attempt']
            and run.get('head_sha') == spec['source'] and run.get('head_branch') == p.SOURCE_BRANCH
            and run.get('path') == p.SOURCE_WORKFLOW and run.get('event') in ('push', 'workflow_dispatch')
            and run.get('repository', {}).get('full_name') == SOURCE_REPO
            and run.get('head_repository', {}).get('full_name') == SOURCE_REPO
            and run.get('status') == 'completed' and run.get('conclusion') == 'success',
            'The complete exact Windows source attempt must succeed before acceptance')
    jobs = p.api(f'{base}/runs/{spec["run"]}/attempts/{spec["attempt"]}/jobs?per_page=100')
    rows = jobs.get('jobs', [])
    require(jobs.get('total_count') == len(rows) == 4
            and {row.get('name') for row in rows} == set(p.JOB_NAMES.values()),
            'Exactly all four source jobs are required; partial/paginated results refused')
    by_name = {row['name']: row for row in rows}
    job_pins = {}
    for key, name in p.JOB_NAMES.items():
        job = by_name[name]
        require(type(job.get('id')) is int and job['id'] > 0
                and job.get('run_id') == spec['run'] and job.get('run_attempt') == spec['attempt']
                and job.get('head_sha') == spec['source'] and job.get('labels') == [p.JOB_RUNNERS[key]]
                and job.get('status') == 'completed' and job.get('conclusion') == 'success',
                'Exact successful source job identity differs: ' + key)
        job_pins[key] = {'id': job['id'], 'name': name, 'runner': p.JOB_RUNNERS[key]}
    p.validate_jobs(job_pins, p.JOB_NAMES, p.JOB_RUNNERS)
    artifacts = p.api(f'{base}/runs/{spec["run"]}/artifacts?per_page=100')
    rows = artifacts.get('artifacts', [])
    names = {key: prefix + str(spec['attempt']) for key, prefix in p.PROOF_NAMES.items()}
    names['windows-candidate'] = p.KINDS['windows']['candidate']
    require(artifacts.get('total_count') == len(rows) == 5
            and {row.get('name') for row in rows} == set(names.values()),
            'Exactly all five source archives from one completed attempt are required')
    by_name_artifact = {row['name']: row for row in rows}
    artifact_pins = {}
    for key, name in names.items():
        row = by_name_artifact[name]
        job_key = p.ARTIFACT_JOBS[key.removesuffix('-candidate')]
        value = row.get('digest', '')
        require(isinstance(value, str) and re.fullmatch('sha256:[a-f0-9]{64}', value)
                and type(row.get('id')) is int and row['id'] > 0, 'Exact archive REST digest/ID required')
        item = {'id': row['id'], 'name': name, 'job': job_key,
                'size': row['size_in_bytes'], 'sha256': value.removeprefix('sha256:')}
        p.validate_file_pin({field: item[field] for field in ('size', 'sha256')})
        p.verify_artifact_record(row, item, run, by_name[p.JOB_NAMES[job_key]])
        artifact_pins[key] = item
    require(len({item['id'] for item in artifact_pins.values()}) == 5, 'Source archive IDs are not distinct')
    workflow = p.api(f'repos/{SOURCE_REPO}/contents/{p.SOURCE_WORKFLOW}?ref={spec["source"]}')
    require(workflow.get('type') == 'file' and workflow.get('encoding') == 'base64',
            'Exact source workflow content API required')
    raw = base64.b64decode(''.join(workflow['content'].split()), validate=True)
    require(raw == (source_tree / p.SOURCE_WORKFLOW).read_bytes(),
            'Immutable source workflow differs from the exact checkout')
    return {'run': run, 'jobs': jobs, 'artifacts': artifacts, 'workflow': workflow}, job_pins, artifact_pins, digest(raw)['sha256']


def inventory(p, archive):
    """Read every member fully: zipfile checks CRC at EOF, then SHA binds bytes."""
    result = {}
    with zipfile.ZipFile(archive) as bundle:
        members = bundle.infolist()
        require(0 < len(members) <= 10000, 'Bounded complete ZIP inventory required')
        names = [member.filename for member in members]
        require(len(set(names)) == len(names) and len({name.casefold() for name in names}) == len(names),
                'Duplicate or case-colliding ZIP member')
        total = 0
        for member in members:
            require(member.orig_filename == member.filename, 'Noncanonical ZIP member name')
            p.safe_name(member.filename.rstrip('/') if member.is_dir() else member.filename)
            require(not member.flag_bits & 1 and not stat.S_ISLNK(member.external_attr >> 16)
                    and stat.S_IFMT(member.external_attr >> 16) in (0, stat.S_IFREG, stat.S_IFDIR),
                    'Encrypted, linked or special ZIP member')
            require(0 <= member.file_size <= 1024**3, 'Oversized ZIP member')
            total += member.file_size
            require(total <= 3 * 1024**3, 'Expanded ZIP exceeds the frozen reader limit')
            value, size = hashlib.sha256(), 0
            with bundle.open(member) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    size += len(block)
                    require(size <= member.file_size, 'ZIP stream exceeds declared size')
                    value.update(block)
            require(size == member.file_size, 'ZIP stream size differs')
            if member.is_dir():
                require(size == 0, 'Directory member has unexpected bytes')
            else:
                result[member.filename] = {'size': size, 'sha256': value.hexdigest()}
    p.validate_member_map(result)
    return result


def emit_chunks(files):
    """Each JSON log line is under 64 KiB; concatenated data restores file bytes."""
    encoded = {name: canonical(value) for name, value in files.items()}
    require(sum(len(raw) for raw in encoded.values()) <= MAX_RESULT_BYTES, 'Complete review logs exceed bound')
    manifest = {}
    require(all(re.fullmatch('[A-Za-z0-9-]+[.]json', name) for name in encoded), 'Unsafe review result name')
    for name, raw in encoded.items():
        text = raw.decode('ascii')
        parts = [text[start:start + CHUNK_CHARS] for start in range(0, len(text), CHUNK_CHARS)]
        manifest[name] = {**digest(raw), 'parts': len(parts), 'encoding': 'canonical-ascii-json'}
        print('MOUSE65_REVIEW_BEGIN ' + json.dumps({'name': name, **manifest[name]}, separators=(',', ':')), flush=True)
        for index, value in enumerate(parts):
            print('MOUSE65_REVIEW_PART ' + json.dumps({'name': name, 'index': index, 'data': value},
                  ensure_ascii=True, separators=(',', ':')), flush=True)
        print('MOUSE65_REVIEW_END ' + json.dumps({'name': name, **digest(raw)}, separators=(',', ':')), flush=True)
    print('MOUSE65_REVIEW_MANIFEST ' + json.dumps(manifest, sort_keys=True, separators=(',', ':')), flush=True)
    return encoded, manifest



def export_readbacks(p, prepared, pin):
    """Export exact already-verified JSON bytes, not new acceptance verdicts."""
    native_json = (
        'summary.json', 'authenticode.json', 'package-inspection.json',
        'avatar/avatar-summary.json', 'notebook/notebook-summary.json',
        'notebook/capture-preservation65.json',
        'documents/summary.json', 'connections/summary.json',
        'tools/tools-summary.json', 'tools/tools64-controls.json',
    )
    upgrade_json = {
        'upgrade-acceptance.json', 'mouse-637-update-button.json',
        'mouse-637-update-button-native.json',
        'mouse-637-update-button-profile-write.json',
        'mouse-637-update-button-profile-read.json', 'mouse-637-upgrade.json',
        'mouse-637-upgrade-write.json', 'mouse-637-upgrade-read.json',
    }
    expected = {
        'prepared.json': None, 'public-services.json': None,
        'macos-anchor/verified-macos.json': None,
    }
    for purpose in ('windows', 'windows-modern'):
        members = pin['artifacts'][purpose]['members']
        owner_prefix = 'mouse65-native/owner/'
        require({owner_prefix + name for name in p.WORKSPACE_MEMBERS} <= set(members),
                'All original workspace continuation files are required for raw export')
        require({'mouse65-native/' + name for name in p.NATIVE_MENU_MEMBERS} <= set(members),
                'All original native menu capture files are required for raw export')
        require({owner_prefix + name for name in p.SYSTEM_MENU_MEMBERS} <= set(members),
                'All original system menu capture files are required for raw export')
        prefix = 'mouse65-native/upgrades/windows56/'
        upgrades = {name for name in members if name.startswith(prefix) and name.endswith('.json')}
        require({prefix + name for name in upgrade_json} <= upgrades,
                'Both exact published56 process chains are required for raw export')
        names = {'mouse65-native/' + name for name in native_json} | upgrades
        names |= {'mouse65-native/' + name for name in p.NATIVE_MENU_JSON}
        owners = {name for name in members if name.startswith(owner_prefix) and name.endswith('.json')}
        require({owner_prefix + name for name in ('owner-summary.json', 'owner-write.json', 'owner-read.json', 'owner-guest-read.json',
                'account665-write.json', 'account665-read.json', 'account665-guest-read.json', 'password65-write.json', 'password65-read.json',
                'mouse665-fullscreen.json', 'mouse665-gestures.json')} <= owners, 'All original installed owner scenarios must be exported')
        require({owner_prefix + name for name in p.WORKSPACE_JSON} <= owners,
                'All original workspace continuation JSON must be exported')
        require({owner_prefix + name for name in p.SYSTEM_MENU_JSON} <= owners,
                'All original system menu capture JSON must be exported')
        names |= owners
        account_prefix = 'mouse65-native/upgrades/account56/'
        accounts = {name for name in members if name.startswith(account_prefix) and name.endswith('.json')}
        require({account_prefix + name for name in p.ACCOUNT_UPGRADE_JSON} <= accounts,
                'Actual signed56 account/vault and all four kernel process chains must be exported')
        names |= accounts
        require(names <= set(members), 'Already accepted native JSON export member missing')
        for name in names:
            expected['proofs/' + purpose + '/' + name] = members[name]
    for purpose, name in (
        ('ui-contracts', 'windows-renderer.json'),
        ('ui-contracts', 'capture-preservation65/summary.json'),
        ('ui-contracts', 'start-page/start-ui.json'),
        ('public-readiness', 'mouse65-public-readiness.json'),
    ):
        require(name in pin['artifacts'][purpose]['members'], 'Already accepted auxiliary JSON export member missing')
        expected['proofs/' + purpose + '/' + name] = pin['artifacts'][purpose]['members'][name]
    files = {}
    totals = {}
    for relative, identity in sorted(expected.items()):
        p.safe_name(relative)
        path = prepared / relative
        for parent in (path.parent, *path.parent.parents):
            if parent == prepared.parent:
                break
            require(stat.S_ISDIR(parent.lstat().st_mode) and not parent.is_symlink(),
                    'Raw readback export directory must remain ordinary')
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and 0 < info.st_size <= MAX_RESULT_BYTES, 'Bounded ordinary raw JSON export required: ' + relative)
        raw = path.read_bytes()
        actual = digest(raw)
        require(actual['size'] == info.st_size and (identity is None or actual == identity)
                and p.identity(path) == actual, 'Accepted raw JSON changed before export: ' + relative)
        charge_part(totals, relative, actual['size'], ('proofs/windows/', 'proofs/windows-modern/'))
        files[relative] = compressed_record(raw)
    return {'schema': 1, 'kind': 'source-readback-files', 'source': p.binding(pin), 'files': files}


def accept(args):
    started = time.monotonic()
    root, readers, source_tree = (value.resolve() for value in (args.root, args.readers, args.source_tree))
    require(len({root, readers, source_tree}) == 3, 'Separate helper/reader/source checkouts required')
    execution = review_context(root)
    spec = check_spec(root / SPEC_PATH)
    prerequisite = check_prerequisite(root / PREREQUISITE_PATH)
    clean_tracked(source_tree, spec['source'])
    p = import_publisher(readers)
    template_path = readers / p.PIN_PATH
    template_bytes = template_path.read_bytes()
    template = p.read(template_path)
    require(template.get('template') is True and template.get('readiness') == 'NOT_READY',
            'Frozen repository publisher pin must remain NOT_READY')
    work = args.work.resolve()
    require(not work.exists() and work not in (root, readers, source_tree), 'Fresh separate review work directory required')
    work.mkdir(parents=True)
    cache_dir = work / 'zip-cache'
    cache_dir.mkdir()
    print('MOUSE65_REVIEW_STAGE whole-source-api', flush=True)
    api_before, job_pins, artifact_pins, workflow_sha = collect_source_api(p, spec, source_tree)
    cache = {}
    original_download = p.download_artifact
    def cache_archive(repo, purpose, item):
        path = cache_dir / (('source-' if repo == SOURCE_REPO else 'macos-') + purpose + '.zip')
        original_download(repo, item, path)
        require(path.stat().st_nlink == 1, 'Downloaded ZIP must have a single ordinary file identity')
        item['members'] = inventory(p, path)
        cache[(repo, item['id'])] = {'path': path, 'pin': copy.deepcopy(item)}
        print('MOUSE65_REVIEW_ARCHIVE ' + json.dumps({'repository': repo, 'purpose': purpose,
              'id': item['id'], 'size': item['size'], 'sha256': item['sha256'],
              'members': len(item['members'])}, separators=(',', ':')), flush=True)
    print('MOUSE65_REVIEW_STAGE full-zip-and-member-inventory', flush=True)
    for key, item in artifact_pins.items():
        cache_archive(SOURCE_REPO, key, item)
    anchor = copy.deepcopy(prerequisite['macosPublished'])
    protected = copy.deepcopy(prerequisite['protectedFeeds'])
    for key, item in anchor['publication']['artifacts'].items():
        cache_archive(RELEASE_REPO, key, item)
    p.validate_macos_publication_pin(anchor)
    state_before = p.registry_state()
    require({path: state_before['blobs'].get(path) for path in p.PROTECTED_FEEDS} == protected,
            'Accepted Mac65/protected registry blobs changed; fresh root review required')
    pin = copy.deepcopy(template)
    pin.update(template=False, readiness='READY', source=spec['source'], run=spec['run'], attempt=spec['attempt'],
               workflowSha256=workflow_sha, jobs=job_pins, artifacts=artifact_pins,
               files={'windows': copy.deepcopy(artifact_pins['windows-candidate']['members'])},
               macosPublished=anchor, protectedFeeds=copy.deepcopy(protected))
    internal_pin = work / 'candidate-pin.internal.json'
    p.write(internal_pin, pin)
    require(p.configure(internal_pin) == pin, 'Candidate pin refused by frozen publisher')
    p.validate_previous_registry(state_before, pin)
    p.verify_checkout(source_tree, pin)
    def cached_download(repo, item, destination):
        key = (repo, item['id'])
        require(key in cache, 'Unreviewed or repeated archive request')
        record = cache[key]
        require(record['pin'] == item, 'Requested archive pin differs from independently inventoried ZIP')
        destination = Path(destination)
        require(not destination.exists() and not destination.is_symlink(), 'Archive destination must be new')
        original = record['path']
        require(original.is_file() and not original.is_symlink() and original.stat().st_nlink == 1
                and p.identity(original) == {field: item[field] for field in ('size', 'sha256')},
                'Cached whole ZIP changed')
        # Move exactly the checked file; no second transfer, copy, symlink or hardlink.
        original.rename(destination)
        del cache[key]
    p.download_artifact = cached_download
    print('MOUSE65_REVIEW_STAGE frozen-publisher-prepare', flush=True)
    prepared = work / 'prepared'
    p.prepare(prepared, source_tree, pin)
    require(not cache, 'Not every independently inventoried archive was consumed')
    result = p.read(prepared / 'prepared.json')
    require(result.get('pass') is True and result.get('scope') == 'windows'
            and result.get('source') == p.binding(pin), 'Complete frozen source preparation did not pass')
    p.verify_source_archives(prepared, pin)
    for name in ('proofs', 'candidates'):
        for path in (prepared / name).rglob('*'):
            if path.is_dir():
                require(not path.is_symlink(), 'Proof directory became linked')
                continue
            require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
                    'Every original Windows evidence file must retain its ordinary single-link identity')
    print('MOUSE65_REVIEW_STAGE final-provenance-and-immutability', flush=True)
    api_after, final_jobs, final_artifacts, final_workflow_sha = collect_source_api(p, spec, source_tree)
    require(final_jobs == job_pins and final_workflow_sha == workflow_sha
            and final_artifacts == {key: {field: value for field, value in item.items() if field != 'members'}
                                    for key, item in artifact_pins.items()},
            'Source execution/archive identities changed during review')
    provenance = p.source_provenance(pin)
    require(p.registry_state() == state_before, 'Canonical channels changed during complete source review')
    clean_tracked(root, execution['sha'])
    clean_tracked(readers, READER_COMMIT)
    clean_tracked(source_tree, spec['source'])
    require(template_path.read_bytes() == template_bytes and p.read(template_path).get('readiness') == 'NOT_READY',
            'Repository publisher pin changed during review')
    require(p.read(internal_pin) == pin and p.configure(internal_pin) == pin,
            'Candidate pin changed during reader execution')
    accepted = {
        'pass': True, 'source': spec['source'], 'run': spec['run'], 'attempt': spec['attempt'],
        'workflowSha256': workflow_sha, 'verified': result['verified'],
        'originalEvidenceUnmodified': True, 'repositoryPinRemainedNotReady': True,
        'physicalUserDeviceVerified': False, 'readerCommit': READER_COMMIT,
        'reviewExecution': execution, 'reviewHelper': p.identity(Path(__file__)),
        'readOnly': True, 'sourceJobsVerified': 4, 'sourceArchivesVerified': 5,
        'actualSignedIn56UpgradeVerified': True,
        'sourceArchiveMemberCounts': {key: len(value['members']) for key, value in artifact_pins.items()},
        'elapsedSeconds': round(time.monotonic() - started, 3),
    }
    contract = {
        'schema': 1, 'version': p.VERSION, 'scope': 'windows',
        'sourceAcceptance': 'PASS', 'source': spec['source'], 'run': spec['run'], 'attempt': spec['attempt'],
        'actualSignedIn56UpgradeVerified': True,
        'sourceWorkflow': p.SOURCE_WORKFLOW, 'sourceWorkflowSha256': workflow_sha,
        'candidate': pin['files']['windows'], 'sourceJobs': job_pins,
        'sourceArchives': {key: {field: value for field, value in item.items() if field != 'members'}
                           for key, item in artifact_pins.items()},
        'macosPublished': anchor, 'protectedFeeds': pin['protectedFeeds'],
        'publisherCheckpoint': READER_COMMIT, 'repositoryPublisherPin': 'NOT_READY',
        'freshWindowsPublisherVerified': False, 'windowsPublished': False, 'windowsWebsiteVerified': False,
        'physicalUserDeviceVerified': False, 'fullAcceptance': False,
        'nextAction': 'Root reviews exact complete output, commits final publisher pin/contract, then activates the five-job publisher.',
    }
    state = {'pass': True, 'readiness': 'READY_CANDIDATE_FOR_REVIEW',
             'repositoryPublisherPin': 'NOT_READY', 'execution': execution, 'source': spec,
             'publicationTriggered': False, 'readOnly': True}
    files = {
        'accepted-pin.json': pin, 'accepted-source.json': accepted,
        'source-provenance.json': provenance, 'api-final.json': api_after,
        'macosPublished.json': anchor, 'protected-feeds.json': protected,
        'contract-fields.json': contract, 'review-status.json': state,
        'source-readback-files.json': export_readbacks(p, prepared, pin),
    }
    # Validate all payload sizes before writing any accepted result.
    require(sum(len(canonical(value)) for value in files.values()) <= MAX_RESULT_BYTES,
            'Complete review output exceeds bound')
    for name, value in files.items():
        (args.results / name).write_bytes(canonical(value))
    encoded, manifest = emit_chunks(files)
    (args.results / 'result-manifest.json').write_bytes(canonical(manifest))
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--readers', type=Path)
    parser.add_argument('--source-tree', type=Path)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--results', type=Path)
    parser.add_argument('--check-spec', action='store_true')
    args = parser.parse_args()
    if args.check_spec:
        spec = check_spec(args.root / SPEC_PATH)
        check_prerequisite(args.root / PREREQUISITE_PATH)
        target = os.environ.get('GITHUB_OUTPUT')
        require(isinstance(target, str) and target, 'Workflow outputs path required')
        with open(target, 'a', encoding='utf-8') as stream:
            stream.write('source=' + spec['source'] + '\n')
        print('Exact review source SHA/run/attempt syntax accepted; source evidence remains pending.')
        return
    require(all(value is not None for value in (args.readers, args.source_tree, args.work, args.results)),
            'Review requires exact reader/source checkouts, fresh work and separate result paths')
    args.results = args.results.resolve()
    require(not args.results.exists(), 'Fresh review result directory required')
    args.results.mkdir(parents=True)
    pending = {'pass': False, 'readiness': 'NOT_READY', 'publicationTriggered': False,
               'repositoryPublisherPin': 'NOT_READY', 'readOnly': True}
    (args.results / 'review-status.json').write_bytes(canonical(pending))
    try:
        accept(args)
    except Exception as error:
        # Do not expose an internal READY candidate in a failing artifact.
        for file in args.results.iterdir():
            require(file.is_file() and not file.is_symlink(), 'Unexpected review output during failure cleanup')
            file.unlink()
        failure = {**pending, 'errorType': type(error).__name__, 'error': str(error)[-2000:]}
        (args.results / 'review-status.json').write_bytes(canonical(failure))
        print('MOUSE65_REVIEW_REFUSED ' + json.dumps(failure, ensure_ascii=True, separators=(',', ':')), flush=True)
        raise


if __name__ == '__main__':
    main()
