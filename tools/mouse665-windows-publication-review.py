#!/usr/bin/env python3
"""Read-only independent acceptance of an already successful Windows65 publisher.

No source/native rebuild, install, release mutation, channel write or saved
second public installer. Root must pin a completed independent source review.
The unchanged frozen wrapper reads the fresh native proof and exact candidate;
the unchanged site reader and anonymous_asset stream the real public bytes.
"""
import argparse
import base64
import zlib
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import types

REPO = 'jeep-jim/OSMINOG-Releases'
READER_COMMIT = '1da963916358e818b740129afaefd1516491d1f5'
REVIEWER_COMMIT = '7fe87250594a5e3369c649c7271f736c444855e0'
BRANCH = 'mouse/review65-windows-publication'
WORKFLOW = '.github/workflows/review-mouse665-windows-publication.yml'
SPEC_PATH = 'tools/mouse665-windows-publication-review.json'
SOURCE_REVIEW_BRANCH = 'mouse/review65-windows-source'
SOURCE_REVIEW_WORKFLOW = '.github/workflows/review-mouse665-windows-source.yml'
SOURCE_REVIEW_HELPER_SHA = '9d72a891724d236a93c9c149b75a1a48f33c1f6638acded70a95a5b3f9737e43'
SOURCE_REVIEW_WORKFLOW_SHA = '916923d745beb32be3ea26c09bd319e8bd25070f0097782305ad02d9a36c3a23'
PUBLISHER_SHA = 'ed429637eb077adfec0de86f36c3458449f2ec65ae020a43c3eba5778ee4c530'
SITE_SHA = 'f13885631ba7c70dc51a36aa3bfc9881e78bf2d719f490716b2206bed3852848'
PUBLISHER_WORKFLOW_SHA = '7a5ad84be21037a867ddf772f53a03fc3dd8b2ae4662398e2c513cf9a5859ea9'
INVENTORY_SHA = '9d72a891724d236a93c9c149b75a1a48f33c1f6638acded70a95a5b3f9737e43'
WRAPPER_SHA = 'cc8d2c8fab65beab192d7bff860c2b8a078039f5aad39b3a92947ab30d629da8'
SOURCE_RESULTS = {
    'accepted-pin.json', 'accepted-source.json', 'source-provenance.json',
    'api-final.json', 'macosPublished.json', 'protected-feeds.json',
    'contract-fields.json', 'review-status.json', 'source-readback-files.json',
}
NATIVE_JSON = (
    'summary.json', 'authenticode.json', 'package-inspection.json',
    'avatar/avatar-summary.json', 'notebook/notebook-summary.json',
    'notebook/capture-preservation65.json',
    'documents/summary.json', 'connections/summary.json',
    'tools/tools-summary.json', 'tools/tools64-controls.json',
)
UPGRADE_JSON = {
    'upgrade-acceptance.json', 'mouse-637-update-button.json',
    'mouse-637-update-button-native.json', 'mouse-637-update-button-profile-write.json',
    'mouse-637-update-button-profile-read.json', 'mouse-637-upgrade.json',
    'mouse-637-upgrade-write.json', 'mouse-637-upgrade-read.json',
}
ACCOUNT_UPGRADE_JSON = {'account-upgrade-acceptance.json', 'account-upgrade56.json', 'account-upgrade65.json',
                        'owner-fixture.json', 'package-inspection.json'}
ACCOUNT_UPGRADE_JSON |= {'account-upgrade' + version + '-' + phase + '-' + kind + '.json'
    for version, phase in (('56', 'register'), ('56', 'relaunched'), ('56', 'signed-write'), ('65', 'signed-read'))
    for kind in ('entry', 'observed', 'termination')}
WORKSPACE_JSON = {'workspace65-' + phase + suffix + '.json' for phase in ('b', 'return-a', 'restored-a')
                  for suffix in ('', '-entry', '-observed', '-exit', '-termination')}
WORKSPACE_JSON |= {'workspace65-a-vault-before.json', 'workspace65-b-closed-files.json',
                   'workspace65-return-a-closed-files.json', 'workspace65-native-cancel-input.json',
                   'workspace65-native-restore-input.json'}
WORKSPACE_MEMBERS = WORKSPACE_JSON | {'workspace65-native.log'} | {'workspace65-' + label + '.png' for label in (
    'b-before-logout', 'a-offer', 'a-cancel-dialog', 'a-restore-dialog', 'a-restored',
    'a-cancel-dialog-display', 'a-restore-dialog-display')}
NATIVE_MENU_POSITIVE = ('button', 'shortcut', 'alt-ctrl-s', 'alt-repeat-ctrl-s')
NATIVE_MENU_NEGATIVE = ('alt-only', 'ctrl-alt-no-s', 'disabled-ctrl-alt-s')
NATIVE_MENU_JSON = {'notebook/native-menu-capture65.json'} | {
    'notebook/capture65-native-menu-' + trigger + '-input.json'
    for trigger in NATIVE_MENU_POSITIVE + NATIVE_MENU_NEGATIVE}
NATIVE_MENU_MEMBERS = NATIVE_MENU_JSON | {
    'notebook/capture65-native-menu-' + trigger + '-' + image + '.png'
    for trigger in NATIVE_MENU_POSITIVE for image in ('closed', 'menu-first', 'menu-second', 'screen', 'frozen')}
SYSTEM_MENU_POSITIVE = ('button', 'ctrl-alt-s', 'alt-ctrl-s', 'alt-repeat-ctrl-s')
SYSTEM_MENU_JSON = {'windows-system-menu-capture65.json'}
SYSTEM_MENU_MEMBERS = SYSTEM_MENU_JSON | {
    'capture65-windows-system-menu-' + trigger + '-' + image + '.png'
    for trigger in SYSTEM_MENU_POSITIVE for image in ('closed', 'menu-first', 'menu-second', 'screen', 'frozen')}
MAX_BYTES = 16 * 1024**2


def need(value, message):
    if not value:
        raise ValueError(message)


def compressed_record(raw):
    # Preserve the original bytes, size and digest. Never parse/reserialize a source report.
    packed = zlib.compress(raw, level=9) if len(raw) >= 1024 else raw
    use_packed = len(packed) < len(raw)
    return {**digest(raw), 'encoding': 'zlib+base64' if use_packed else 'base64',
            'data': base64.b64encode(packed if use_packed else raw).decode('ascii')}


PACKED_REPORTS = ('publication-receipt.json', 'public-provenance.json',
                  'publisher-archive-pins.json', 'independent-native-acceptance.json')


def pack_reports(files, canonical):
    """Lossless transport only. Bound both the group of originals and the wire output."""
    originals = {name: canonical(files[name]) for name in PACKED_REPORTS}
    need(sum(map(len, originals.values())) <= MAX_BYTES, 'Publication metadata exceeds bound')
    packed = {}
    for name, raw in originals.items():
        record = compressed_record(raw)
        need(original_record(record) == raw and record['sha256'] == digest(raw)['sha256'],
             'Publication metadata round trip failed: ' + name)
        packed[name] = record
    return {**files, **packed}


def charge_part(totals, name, size, prefixes):
    # Separate the primary installation, modern installation and common records.
    part = next((prefix for prefix in prefixes if name.startswith(prefix)), 'shared')
    totals[part] = totals.get(part, 0) + size
    need(totals[part] <= MAX_BYTES, 'Raw installation or shared reports exceed bound: ' + part)


def original_record(item):
    size = item['size']
    need(type(size) is int and 0 < size <= MAX_BYTES and type(item['data']) is str,
         'Invalid raw size or data')
    coded = base64.b64decode(item['data'], validate=True)
    need(base64.b64encode(coded).decode('ascii') == item['data'], 'Non-canonical base64')
    if item['encoding'] == 'base64':
        need(len(coded) == size, 'Raw byte length differs')
        return coded
    need(item['encoding'] == 'zlib+base64' and size >= 1024 and 0 < len(coded) < size,
         'Invalid compressed record or size')
    inflater = zlib.decompressobj()
    raw = inflater.decompress(coded, size + 1)
    need(inflater.eof and not inflater.unused_data and not inflater.unconsumed_tail
         and len(raw) == size, 'Unexpected stream, tail or length')
    return raw


def digest(raw):
    return {'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def utc():
    return datetime.now(timezone.utc).isoformat()


def ordinary(path):
    info = Path(path).lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
         'Ordinary single-link file required: ' + str(path))
    return info


def strict_json(path):
    info = ordinary(path)
    need(0 < info.st_size <= MAX_BYTES, 'Bounded JSON file required')
    def pairs(items):
        value = dict(items)
        need(len(value) == len(items), 'Duplicate JSON key')
        return value
    def invalid(value):
        raise ValueError('Nonfinite JSON value')
    return json.loads(Path(path).read_text(encoding='utf-8'),
                      object_pairs_hook=pairs, parse_constant=invalid)


def checked_module(path, expected, name):
    ordinary(path)
    raw = path.read_bytes()
    need(digest(raw)['sha256'] == expected, 'Frozen reader bytes differ: ' + str(path))
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


def sha(value, size=40):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{' + str(size) + '}', value) is not None


def positive(value):
    return type(value) is int and value > 0


def check_spec(root):
    value = strict_json(root / SPEC_PATH)
    need(isinstance(value, dict) and set(value) == {'schema', 'source', 'publisher', 'run', 'attempt', 'sourceReview'}
         and type(value['schema']) is int and value['schema'] == 1
         and sha(value['source']) and sha(value['publisher'])
         and positive(value['run']) and positive(value['attempt']), 'Exact reviewed publisher specification required')
    review = value['sourceReview']
    need(isinstance(review, dict) and set(review) == {'sha', 'run', 'attempt', 'artifact'}
         and sha(review['sha']) and positive(review['run']) and positive(review['attempt']),
         'Exact completed source review execution required')
    item = review['artifact']
    need(isinstance(item, dict) and set(item) == {'id', 'name', 'job', 'size', 'sha256'}
         and positive(item['id']) and positive(item['size']) and item['size'] <= 2 * MAX_BYTES
         and sha(item['sha256'], 64) and item['job'] == 'review-source'
         and item['name'] == 'mouse65-windows-source-review-' + str(review['attempt']),
         'Exact bounded source review artifact pin required')
    return value


def execution_context(h, root):
    commit = os.environ.get('GITHUB_SHA', '')
    run, attempt = os.environ.get('GITHUB_RUN_ID', ''), os.environ.get('GITHUB_RUN_ATTEMPT', '')
    need(os.environ.get('GITHUB_REPOSITORY') == REPO
         and os.environ.get('GITHUB_REF') == 'refs/heads/' + BRANCH
         and os.environ.get('GITHUB_WORKFLOW_REF') == REPO + '/' + WORKFLOW + '@refs/heads/' + BRANCH
         and os.environ.get('GITHUB_EVENT_NAME') in ('push', 'workflow_dispatch')
         and sha(commit) and re.fullmatch('[1-9][0-9]*', run) and re.fullmatch('[1-9][0-9]*', attempt),
         'Unexpected read-only publisher review execution')
    h.clean_tracked(root, commit)
    return {'repository': REPO, 'workflow': WORKFLOW, 'branch': BRANCH,
            'sha': commit, 'runId': int(run), 'attempt': int(attempt)}


def remote_file(p, path, commit, expected_sha):
    record = p.api(f'repos/{REPO}/contents/{path}?ref={commit}')
    need(record.get('type') == 'file' and record.get('encoding') == 'base64',
         'Exact committed reader/workflow API content required')
    raw = base64.b64decode(''.join(record['content'].split()), validate=True)
    need(digest(raw)['sha256'] == expected_sha, 'Committed reader/workflow differs: ' + path)
    return record


def whole_run(p, run_id, attempt, commit, branch, workflow, required_jobs):
    base = f'repos/{REPO}/actions'
    run = p.api(f'{base}/runs/{run_id}/attempts/{attempt}')
    need(run.get('id') == run_id and run.get('run_attempt') == attempt and run.get('head_sha') == commit
         and run.get('head_branch') == branch and run.get('path') == workflow
         and run.get('repository', {}).get('full_name') == REPO
         and run.get('head_repository', {}).get('full_name') == REPO
         and run.get('event') in ('push', 'workflow_dispatch')
         and run.get('status') == 'completed' and run.get('conclusion') == 'success',
         'Complete successful exact run required: ' + str(run_id))
    jobs = p.api(f'{base}/runs/{run_id}/attempts/{attempt}/jobs?per_page=100')
    rows = jobs.get('jobs', [])
    need(jobs.get('total_count') == len(rows) == len(required_jobs)
         and {row.get('name') for row in rows} == set(required_jobs)
         and len({row.get('id') for row in rows}) == len(rows), 'Every unique exact job required')
    mapped = {row['name']: row for row in rows}
    for name, job in mapped.items():
        need(positive(job.get('id')) and job.get('run_id') == run_id and job.get('run_attempt') == attempt
             and job.get('head_sha') == commit and job.get('labels') == [required_jobs[name]]
             and job.get('status') == 'completed' and job.get('conclusion') == 'success',
             'Exact successful job differs: ' + name)
    artifacts = p.api(f'{base}/runs/{run_id}/artifacts?per_page=100')
    return {'run': run, 'jobs': jobs, 'artifacts': artifacts}, mapped


def source_review_api(p, value):
    review = value['sourceReview']
    api, jobs = whole_run(p, review['run'], review['attempt'], review['sha'],
                         SOURCE_REVIEW_BRANCH, SOURCE_REVIEW_WORKFLOW, {'review-source': 'ubuntu-24.04'})
    rows = api['artifacts'].get('artifacts', [])
    need(api['artifacts'].get('total_count') == len(rows) == 1, 'One complete source review result archive required')
    p.verify_artifact_record(rows[0], review['artifact'], api['run'], jobs['review-source'])
    api['workflow'] = remote_file(p, SOURCE_REVIEW_WORKFLOW, review['sha'], SOURCE_REVIEW_WORKFLOW_SHA)
    api['helper'] = remote_file(p, 'tools/mouse665-windows-source-review.py', review['sha'], SOURCE_REVIEW_HELPER_SHA)
    return api


def publisher_api(p, w, value):
    api, jobs = whole_run(p, value['run'], value['attempt'], value['publisher'], p.BRANCH, p.WORKFLOW, w.JOBS)
    rows = api['artifacts'].get('artifacts', [])
    expected_names = {'mouse65-windows-' + stem + '-' + str(value['attempt']) for stem, _ in w.ARTIFACTS.values()}
    need(api['artifacts'].get('total_count') == len(rows) == 4
         and {row.get('name') for row in rows} == expected_names
         and len({row.get('id') for row in rows}) == 4, 'All four exact publisher artifact records required')
    by_name, pins = {row['name']: row for row in rows}, {}
    for purpose, (stem, job) in w.ARTIFACTS.items():
        row = by_name['mouse65-windows-' + stem + '-' + str(value['attempt'])]
        need(isinstance(row.get('digest'), str) and re.fullmatch('sha256:[a-f0-9]{64}', row['digest']),
             'Exact publisher ZIP digest required')
        item = {'id': row['id'], 'name': row['name'], 'job': job,
                'size': row['size_in_bytes'], 'sha256': row['digest'].removeprefix('sha256:')}
        p.validate_file_pin({key: item[key] for key in ('size', 'sha256')})
        p.verify_artifact_record(row, item, api['run'], jobs[job])
        pins[purpose] = item
    api['workflow'] = remote_file(p, p.WORKFLOW, value['publisher'], PUBLISHER_WORKFLOW_SHA)
    return api, pins


def native_exports(members):
    owner_prefix = 'mouse65-native/owner/'
    need({owner_prefix + name for name in WORKSPACE_MEMBERS} <= set(members),
         'All original workspace continuation files required')
    need({'mouse65-native/' + name for name in NATIVE_MENU_MEMBERS} <= set(members),
         'All original native menu capture files required')
    need({owner_prefix + name for name in SYSTEM_MENU_MEMBERS} <= set(members),
         'All original system menu capture files required')
    prefix = 'mouse65-native/upgrades/windows56/'
    upgrades = {name for name in members if name.startswith(prefix) and name.endswith('.json')}
    need({prefix + name for name in UPGRADE_JSON} <= upgrades, 'Both original published56 process chains required')
    names = {'mouse65-native/' + name for name in NATIVE_JSON} | upgrades
    names |= {'mouse65-native/' + name for name in NATIVE_MENU_JSON}
    owners = {name for name in members if name.startswith(owner_prefix) and name.endswith('.json')}
    need({owner_prefix + name for name in ('owner-summary.json', 'owner-write.json', 'owner-read.json', 'owner-guest-read.json',
          'account665-write.json', 'account665-read.json', 'account665-guest-read.json', 'password65-write.json', 'password65-read.json',
          'mouse665-fullscreen.json', 'mouse665-gestures.json')} <= owners, 'All installed65 owner raw scenarios required')
    need({owner_prefix + name for name in WORKSPACE_JSON} <= owners, 'All original workspace continuation JSON required')
    need({owner_prefix + name for name in SYSTEM_MENU_JSON} <= owners, 'All original system menu capture JSON required')
    names |= owners
    account_prefix = 'mouse65-native/upgrades/account56/'
    accounts = {name for name in members if name.startswith(account_prefix) and name.endswith('.json')}
    need({account_prefix + name for name in ACCOUNT_UPGRADE_JSON} <= accounts,
         'Actual signed56 account/vault and all four kernel process chains required')
    names |= accounts
    need(names <= set(members), 'Mandatory native raw readback member missing')
    return names


def verify_source_bundle(p, bundle, pin, accepted):
    need(accepted.get('actualSignedIn56UpgradeVerified') is True, 'Accepted source must include the standalone signed56 migration')
    need(isinstance(bundle, dict) and set(bundle) == {'schema', 'kind', 'source', 'files'}
         and bundle['schema'] == 1 and bundle['kind'] == 'source-readback-files'
         and bundle['source'] == p.binding(pin), 'Exact source raw readback bundle required')
    expected = {'prepared.json': None, 'public-services.json': None,
                'macos-anchor/verified-macos.json': None}
    for purpose in ('windows', 'windows-modern'):
        members = pin['artifacts'][purpose]['members']
        for name in native_exports(members):
            expected['proofs/' + purpose + '/' + name] = members[name]
    for purpose, name in (('ui-contracts', 'windows-renderer.json'),
                          ('ui-contracts', 'capture-preservation65/summary.json'),
                          ('ui-contracts', 'start-page/start-ui.json'),
                          ('public-readiness', 'mouse65-public-readiness.json')):
        need(name in pin['artifacts'][purpose]['members'], 'Mandatory source auxiliary raw readback member missing')
        expected['proofs/' + purpose + '/' + name] = pin['artifacts'][purpose]['members'][name]
    need(isinstance(bundle['files'], dict) and set(bundle['files']) == set(expected),
         'Closed complete source raw readback file list required')
    decoded = {}
    totals = {}
    for name, item in bundle['files'].items():
        p.safe_name(name)
        need(isinstance(item, dict) and set(item) == {'size', 'sha256', 'encoding', 'data'}
             and type(item['size']) is int and 0 < item['size'] <= MAX_BYTES, 'Exact byte-preserving source export required')
        charge_part(totals, name, item['size'], ('proofs/windows/', 'proofs/windows-modern/'))
        raw = original_record(item)
        identity = digest(raw)
        need(identity == {key: item[key] for key in ('size', 'sha256')}
             and (expected[name] is None or identity == expected[name]), 'Source raw export hash differs: ' + name)
        if name in ('prepared.json', 'macos-anchor/verified-macos.json'):
            decoded[name] = json.loads(raw)
        if name == 'public-services.json' or name == 'proofs/public-readiness/mouse65-public-readiness.json':
            p.persistent_public_policy(json.loads(raw))
    prepared = decoded['prepared.json']
    need(prepared.get('pass') is True and prepared.get('scope') == 'windows'
         and prepared.get('source') == p.binding(pin) and prepared.get('verified') == accepted['verified'],
         'Original frozen prepared result differs from accepted source')
    need(decoded['macos-anchor/verified-macos.json'].get('anchor') == pin['macosPublished'],
         'Original current Mac65 public readback belongs to another anchor')


def read_source_results(p, h, value, api, work):
    item = dict(value['sourceReview']['artifact'])
    archive, directory = work / 'source-review.zip', work / 'source-review'
    p.download_artifact(REPO, item, archive)
    item['members'] = h.inventory(p, archive)
    need(set(item['members']) == SOURCE_RESULTS | {'result-manifest.json'}, 'Closed source review artifact file set required')
    p.extract(archive, directory, item['members'])
    manifest = h.read_json(directory / 'result-manifest.json')
    need(set(manifest) == SOURCE_RESULTS, 'Source result manifest must describe every accepted output')
    for name in sorted(SOURCE_RESULTS):
        path = directory / name
        raw = path.read_bytes()
        row = manifest[name]
        need(raw == h.canonical(h.read_json(path))
             and row == {**digest(raw), 'parts': math.ceil(len(raw) / h.CHUNK_CHARS), 'encoding': 'canonical-ascii-json'},
             'Canonical source result/log transport identity differs: ' + name)
    pin = p.configure(directory / 'accepted-pin.json')
    accepted = h.read_json(directory / 'accepted-source.json')
    review = value['sourceReview']
    expected_execution = {'repository': REPO, 'workflow': SOURCE_REVIEW_WORKFLOW,
                          'branch': SOURCE_REVIEW_BRANCH, 'sha': review['sha'],
                          'runId': review['run'], 'attempt': review['attempt']}
    helper_raw = base64.b64decode(''.join(api['helper']['content'].split()), validate=True)
    need(pin['source'] == value['source'] and accepted.get('pass') is True
         and all(accepted.get(key) == pin[key] for key in ('source', 'run', 'attempt'))
         and accepted.get('reviewExecution') == expected_execution
         and accepted.get('readerCommit') == READER_COMMIT
         and accepted.get('reviewHelper') == digest(helper_raw)
         and accepted.get('originalEvidenceUnmodified') is True
         and accepted.get('repositoryPinRemainedNotReady') is True
         and accepted.get('readOnly') is True and accepted.get('physicalUserDeviceVerified') is False
         and accepted.get('actualSignedIn56UpgradeVerified') is True
         and accepted.get('sourceJobsVerified') == 4 and accepted.get('sourceArchivesVerified') == 5,
         'Accepted source result lacks the exact independent completed review')
    status = h.read_json(directory / 'review-status.json')
    need(status.get('pass') is True and status.get('readiness') == 'READY_CANDIDATE_FOR_REVIEW'
         and status.get('execution') == expected_execution and status.get('publicationTriggered') is False,
         'Completed source result status differs')
    bundle = h.read_json(directory / 'source-readback-files.json')
    verify_source_bundle(p, bundle, pin, accepted)
    return directory, pin, accepted, bundle, item


def checked_source_api(p, h, pin, tree):
    records, jobs, artifacts, workflow_sha = h.collect_source_api(
        p, {key: pin[key] for key in ('source', 'run', 'attempt')}, tree)
    need(jobs == pin['jobs'] and workflow_sha == pin['workflowSha256']
         and artifacts == {key: {field: val for field, val in item.items() if field != 'members'}
                           for key, item in pin['artifacts'].items()}, 'Current source API no longer matches accepted pin')
    return records


def raw_record(path):
    info = ordinary(path)
    need(0 < info.st_size <= MAX_BYTES, 'Bounded raw review output required: ' + str(path))
    raw = path.read_bytes()
    need(len(raw) == info.st_size, 'Raw output size changed')
    return compressed_record(raw)


def run_review(args):
    roots = [args.root, args.readers, args.reviewer, args.publisher_tree, args.source_tree]
    need(all(path.is_dir() and not path.is_symlink() for path in roots), 'Ordinary checkout roots required')
    roots = [path.resolve() for path in roots]
    root, readers, reviewer, publisher_tree, source_tree = roots
    need(len(set(roots)) == len(roots) and all(path.is_dir() and not path.is_symlink() for path in roots),
         'Separate ordinary review, frozen readers, publisher and source checkouts required')
    h = checked_module(reviewer / 'tools/mouse665-windows-source-review.py', INVENTORY_SHA, 'review_inventory')
    w = checked_module(reviewer / 'verify-mouse665-windows-publisher-proofs.py', WRAPPER_SHA, 'review_native_wrapper')
    execution = execution_context(h, root)
    value = check_spec(root)
    h.clean_tracked(reviewer, REVIEWER_COMMIT)
    h.clean_tracked(publisher_tree, value['publisher'])
    h.clean_tracked(source_tree, value['source'])
    for path, expected in (
        (readers / 'tools/mouse665-windows-publish.py', PUBLISHER_SHA),
        (readers / 'tools/mouse665-windows-site.py', SITE_SHA),
        (publisher_tree / 'tools/mouse665-windows-publish.py', PUBLISHER_SHA),
        (publisher_tree / 'tools/mouse665-windows-site.py', SITE_SHA),
        (publisher_tree / '.github/workflows/publish-mouse665-windows.yml', PUBLISHER_WORKFLOW_SHA),
    ):
        ordinary(path)
        need(digest(path.read_bytes())['sha256'] == expected, 'Frozen publisher reader/workflow differs')
    p = h.import_publisher(readers)  # Retains the reviewed GET-only GitHub API adapter.
    need(all(args.work != path and args.work not in path.parents and path not in args.work.parents
             and args.results != path and args.results not in path.parents and path not in args.results.parents
             for path in roots), 'Work/results overlap a protected checkout')
    need(not args.work.exists() and not args.work.is_symlink(), 'Fresh review work root required')
    args.work.mkdir(parents=True)
    work = args.work
    print('MOUSE65_PUBLICATION_REVIEW_STAGE whole-publisher-and-source-review-api', flush=True)
    publisher_before, metadata_pins = publisher_api(p, w, value)
    review_before = source_review_api(p, value)
    review_job = review_before['jobs']['jobs'][0]
    preflight = next(row for row in publisher_before['jobs']['jobs'] if row['name'] == 'preflight')
    need(review_job['completed_at'] <= preflight['started_at'],
         'Independent source acceptance must complete before publisher preflight')
    source_review, pin, accepted, source_bundle, review_artifact = read_source_results(p, h, value, review_before, work)
    need(p.configure(publisher_tree / p.PIN_PATH) == pin, 'Activated publisher pin differs from accepted independent source')
    p.verify_checkout(source_tree, pin)
    source_before = checked_source_api(p, h, pin, source_tree)
    need(source_before == h.read_json(source_review / 'api-final.json'), 'Source API differs from completed acceptance')
    prepared, evidence = work / 'source-prepared', work / 'publisher-evidence'
    prepared.mkdir()
    (prepared / 'candidates').mkdir()
    evidence.mkdir()
    candidate = pin['artifacts']['windows-candidate']
    candidate_zip = work / 'windows-candidate.zip'
    p.download_artifact(p.SOURCE_REPO, candidate, candidate_zip)
    need(h.inventory(p, candidate_zip) == candidate['members'], 'Candidate CRC/member inventory differs from source acceptance')
    p.extract(candidate_zip, prepared / 'candidates/windows', candidate['members'])
    for purpose in ('fresh-windows', 'publication', 'website'):
        p.download_artifact(REPO, metadata_pins[purpose], evidence / (purpose + '.zip'))
    api_path = work / 'publisher-api.json'
    p.write(api_path, publisher_before)
    print('MOUSE65_PUBLICATION_REVIEW_STAGE unchanged-fresh-native-readers', flush=True)
    subprocess.run([sys.executable, '-B', str(reviewer / 'verify-mouse665-windows-publisher-proofs.py'),
                    '--publisher-tree', str(publisher_tree), '--source-tree', str(source_tree),
                    '--source-review', str(source_review), '--source-prepared', str(prepared),
                    '--evidence', str(evidence), '--api', str(api_path),
                    '--publisher-sha', value['publisher'], '--run', str(value['run']),
                    '--attempt', str(value['attempt'])], check=True, timeout=5400)
    native_path = evidence / 'independent-native-acceptance.json'
    native_bytes = native_path.read_bytes()
    native = h.read_json(native_path)
    need(native.get('pass') is True and native.get('originalEvidenceUnmodified') is True
         and native.get('independentPublicPackageStreamsCompleted') is False and native.get('ownerContinuityVerified') is True
         and native.get('actualSignedIn56UpgradeVerified') is True,
         'Original frozen native acceptance result must remain separate from public streams')
    receipt = h.read_json(evidence / 'publication/receipt.json')
    p.persistent_public_policy(h.read_json(evidence / 'publication/public-services.json'))
    archived_site = h.read_json(evidence / 'website/public-downloads.json')
    site = checked_module(readers / 'tools/mouse665-windows-site.py', SITE_SHA, 'frozen_site_readback')
    site.validate_receipt(receipt, value['publisher'], value['run'], value['attempt'])
    need(archived_site.get('pass') is True and archived_site.get('publisher') == value['publisher']
         and archived_site.get('publisherRun') == value['run'] and archived_site.get('publisherAttempt') == value['attempt']
         and archived_site.get('receiptSHA256') == p.sha(evidence / 'publication/receipt.json'),
         'Published website proof belongs to another successful receipt')
    registry_before = p.registry_state()
    need(registry_before == receipt['registryAfter'], 'Current release registry differs from publication receipt')
    predecessors_before = p.predecessor_state(pin)
    need(predecessors_before == receipt['predecessorsBefore'], 'Historical or Mac65 release changed since publication')
    definition = p.KINDS['windows']
    release = p.api(f'repos/{REPO}/releases/tags/{definition["tag"]}')
    released = receipt['releases']['windows']
    p.verify_release(release, 'windows', value['publisher'], released['payload'], False)
    snapshot = p.release_snapshot(definition['tag'], value['publisher'])
    need(released['published'] is True and released['id'] == snapshot['id']
         and released['release']['published_at'] == snapshot['published_at']
         and set(released['publicAssets']) == set(released['payload']),
         'Current release or complete original public-asset receipt differs')
    for asset in snapshot['assets']:
        need(released['publicAssets'][asset['name']] == {
            'url': asset['browser_download_url'], **released['payload'][asset['name']], 'anonymousFullGet': True},
            'Original full public release-asset proof differs')
    package = pin['files']['windows'][definition['package']]
    url = receipt['feedIntent']['feeds']['windows']['url']
    need(url == f'https://github.com/{REPO}/releases/download/{definition["tag"]}/{definition["package"]}',
         'Canonical public Windows package URL required')
    print('MOUSE65_PUBLICATION_REVIEW_STAGE fresh-anonymous-github-and-same-origin-streams', flush=True)
    started = utc()
    github = p.anonymous_asset(url, package)
    github_record = {'schema': 1, 'pass': True, 'source': p.binding(pin),
                     'publisher': value['publisher'], 'publisherRun': value['run'], 'publisherAttempt': value['attempt'],
                     'startedAtUTC': started, 'completedAtUTC': utc(), 'readerCommit': READER_COMMIT,
                     'readerSHA256': PUBLISHER_SHA, 'package': github,
                     'authorizationHeaderSent': False, 'storedPackageCopy': False}
    p.write(work / 'independent-github-readback.json', github_record)
    site_output = work / 'independent-public-readback'
    subprocess.run([sys.executable, '-B', str(readers / 'tools/mouse665-windows-site.py'),
                    '--receipt', str(evidence / 'publication/receipt.json'), '--output', str(site_output),
                    '--publisher', value['publisher'], '--run', str(value['run']),
                    '--attempt', str(value['attempt'])], check=True, timeout=2700)
    public = h.read_json(site_output / 'public-downloads.json')
    need(public.get('pass') is True and public.get('publisher') == value['publisher']
         and public.get('publisherRun') == value['run'] and public.get('publisherAttempt') == value['attempt']
         and public.get('receiptSHA256') == p.sha(evidence / 'publication/receipt.json'),
         'Independent same-origin public readback did not pass')
    print('MOUSE65_PUBLICATION_REVIEW_STAGE final-api-registry-and-byte-immutability', flush=True)
    publisher_after, final_metadata = publisher_api(p, w, value)
    review_after = source_review_api(p, value)
    source_after = checked_source_api(p, h, pin, source_tree)
    registry_after, predecessors_after = p.registry_state(), p.predecessor_state(pin)
    need(publisher_after == publisher_before and final_metadata == metadata_pins
         and review_after == review_before and source_after == source_before,
         'A completed source/review/publisher execution changed during independent readback')
    need(registry_after == registry_before and predecessors_after == predecessors_before
         and p.release_snapshot(definition['tag'], value['publisher']) == snapshot,
         'A public channel, predecessor or current release changed during full streams')
    for purpose, item in native['archives'].items():
        w.no_links(evidence / purpose)
        p.verify_member_tree(evidence / purpose, item['members'])
        need(p.identity(evidence / (purpose + '.zip')) == {key: item[key] for key in ('size', 'sha256')},
             'Original publisher archive changed during public readback')
    w.no_links(prepared)
    p.verify_member_tree(prepared / 'candidates/windows', candidate['members'])
    need(p.identity(candidate_zip) == {key: candidate[key] for key in ('size', 'sha256')}
         and p.identity(work / 'source-review.zip') == {key: review_artifact[key] for key in ('size', 'sha256')},
         'Exact source input archive changed during public readback')
    w.no_links(work)
    need(native_path.read_bytes() == native_bytes and p.identity(api_path) == native['api'],
         'Original independent native result or bound API bytes changed')
    w.no_links(source_review)
    p.verify_member_tree(source_review, review_artifact['members'])
    for path, commit in zip(roots, (execution['sha'], READER_COMMIT, REVIEWER_COMMIT,
                                    value['publisher'], value['source'])):
        h.clean_tracked(path, commit)
    p.verify_checkout(source_tree, pin)
    raw_files = {}
    for purpose, item in native['archives'].items():
        names = native_exports(item['members']) if purpose == 'fresh-windows' else set(item['members'])
        for name in sorted(names):
            record = raw_record(evidence / purpose / name)
            need({key: record[key] for key in ('size', 'sha256')} == item['members'][name],
                 'Exported publisher member differs from its whole ZIP pin')
            raw_files[purpose + '/' + name] = record
    for name, path in (
        ('review/independent-native-acceptance.json', evidence / 'independent-native-acceptance.json'),
        ('review/independent-github-readback.json', work / 'independent-github-readback.json'),
        ('review/publisher-api.json', api_path),
    ):
        raw_files[name] = raw_record(path)
    w.no_links(site_output)
    for path in sorted(site_output.rglob('*')):
        if path.is_file():
            raw_files['independent-public-readback/' + path.relative_to(site_output).as_posix()] = raw_record(path)
    totals = {}
    for relative, item in raw_files.items():
        charge_part(totals, relative, item['size'], ('fresh-windows/',))
    readbacks = {'schema': 1, 'kind': 'publication-readback-files', 'source': p.binding(pin),
                 'publisher': value['publisher'], 'publisherRun': value['run'],
                 'publisherAttempt': value['attempt'], 'files': raw_files}
    status = {'schema': 1, 'pass': True, 'readiness': 'PUBLISHED_AND_INDEPENDENTLY_REVIEWED',
              'source': p.binding(pin), 'publisher': value['publisher'], 'publisherRun': value['run'],
              'publisherAttempt': value['attempt'], 'execution': execution, 'readerCommit': READER_COMMIT,
              'reviewerCommit': REVIEWER_COMMIT, 'readOnly': True, 'publicationTriggered': False,
              'wholePublisherSuccessObserved': True, 'sameSourceAndFreshInstalledBytes': True,
              'ownerContinuityVerified': True,
              'actualSignedIn56UpgradeVerified': True,
              'independentPublicPackageStreamsCompleted': True, 'originalEvidenceUnmodified': True,
              'physicalUserDeviceVerified': False, 'fullAcceptance': False}
    files = {
        'accepted-pin.json': pin, 'accepted-source.json': accepted,
        'source-readback-files.json': source_bundle, 'source-api-final.json': source_after,
        'source-review-api.json': review_after, 'source-review-artifact-pin.json': review_artifact,
        'publisher-api-final.json': publisher_after,
        'publisher-archive-pins.json': {'preparedMetadataOnly': metadata_pins['prepared'],
                                       'verifiedArchives': native['archives']},
        'publication-receipt.json': receipt, 'website-result.json': archived_site,
        'independent-native-acceptance.json': native, 'independent-public-downloads.json': public,
        'independent-github-readback.json': github_record, 'publication-readback-files.json': readbacks,
        'public-provenance.json': {'registryBefore': registry_before, 'registryAfter': registry_after,
                                   'releaseSnapshot': snapshot, 'predecessors': predecessors_after},
        'publication-review-status.json': status,
    }
    files = pack_reports(files, h.canonical)
    need(sum(len(h.canonical(value)) for value in files.values()) <= MAX_BYTES,
         'Complete result exceeds bounded transport; no partial accepted output permitted')
    for name, value in files.items():
        (args.results / name).write_bytes(h.canonical(value))
    _, manifest = h.emit_chunks(files)
    (args.results / 'result-manifest.json').write_bytes(h.canonical(manifest))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    for key in ('readers', 'reviewer', 'publisher-tree', 'source-tree', 'work', 'results'):
        parser.add_argument('--' + key, type=Path)
    parser.add_argument('--check-spec', action='store_true')
    args = parser.parse_args()
    if args.check_spec:
        value = check_spec(args.root)
        target = os.environ.get('GITHUB_OUTPUT')
        need(target, 'Workflow output path required')
        with open(target, 'a', encoding='utf-8') as stream:
            stream.write('source=' + value['source'] + '\npublisher=' + value['publisher'] + '\n')
        print('Exact pending review specification syntax accepted; no source or publisher acceptance claimed.')
        return
    need(all(getattr(args, key) is not None for key in
             ('readers', 'reviewer', 'publisher_tree', 'source_tree', 'work', 'results')),
         'Complete exact checkout, work and result paths required')
    need(not args.work.is_symlink() and not args.results.is_symlink(), 'Ordinary new work/result roots required')
    args.work, args.results = args.work.resolve(), args.results.resolve()
    protected = [getattr(args, key).resolve() for key in ('root', 'readers', 'reviewer', 'publisher_tree', 'source_tree')]
    need(all(output != path and output not in path.parents and path not in output.parents
             for output in (args.work, args.results) for path in protected), 'Output overlaps a protected checkout')
    need(args.work != args.results and args.work not in args.results.parents and args.results not in args.work.parents
         and not args.results.exists() and not args.results.is_symlink(), 'Separate fresh work and result roots required')
    args.results.mkdir(parents=True)
    pending = {'schema': 1, 'pass': False, 'readiness': 'NOT_READY', 'readOnly': True,
               'publicationTriggered': False, 'physicalUserDeviceVerified': False, 'fullAcceptance': False}
    try:
        run_review(args)
    except Exception as error:
        for path in args.results.iterdir():
            ordinary(path)
            path.unlink()
        failure = {**pending, 'errorType': type(error).__name__, 'error': str(error)[-2000:]}
        raw = (json.dumps(failure, ensure_ascii=True, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')
        (args.results / 'publication-review-status.json').write_bytes(raw)
        print('MOUSE65_PUBLICATION_REVIEW_REFUSED ' + raw.decode('ascii').strip(), flush=True)
        raise


if __name__ == '__main__':
    main()
