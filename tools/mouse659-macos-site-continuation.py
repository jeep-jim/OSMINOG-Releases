#!/usr/bin/env python3
"""Read-only website continuation of an already published, exactly pinned Mac59.

The original publisher run remains failed. Its four successful jobs and failed
website evidence are retained; a separate successful workflow supplies the
missing website proof. Nothing in this module publishes, signs or changes refs.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M = load(Path(__file__).with_name('mouse659-macos-publish.py'), 'mac59_continuation_publisher')
need = M.require
SCHEMA = 'mouse-mac59-website-continuation/v1'
RESULT_SCHEMA = 'mouse-mac59-website-continuation-result/v1'
WORKFLOW = '.github/workflows/verify-mouse659-macos-website.yml'
PIN_PATH = 'tools/mouse659-macos-site-continuation.json'
JOB = 'website'
PUBLISHED_FIELDS = {'publisher', 'source', 'sourceRun', 'sourceAttempt', 'releaseId', 'feedBlob',
                    'package', 'releaseSnapshotSHA256', 'publicationReceiptSHA256'}
JOBS = {'preflight': 'ubuntu-24.04', 'prepare': 'ubuntu-24.04', 'fresh-macos': 'macos-26',
        'publish': 'ubuntu-24.04', 'website': 'ubuntu-24.04'}
ARTIFACTS = {'prepared': ('mouse59-publisher-prepared-', 'prepare'),
             'fresh': ('mouse59-publisher-macos-', 'fresh-macos'),
             'publication': ('mouse59-publication-', 'publish'),
             'website': ('mouse59-website-', 'website')}
VERIFIERS = {'tools/mouse659-macos-site.py', 'tools/mouse659-macos-publish.py',
             M.WORKFLOW, M.PIN_PATH}


def positive(value):
    return type(value) is int and value > 0


def validate_pin(pin):
    need(isinstance(pin, dict) and set(pin) == {'schema', 'template', 'published', 'publication', 'verifiers'}
         and pin['schema'] == SCHEMA and pin['template'] is False,
         'Activated closed website continuation pin required; templates cannot verify a publication')
    published = pin['published']
    need(isinstance(published, dict) and set(published) == PUBLISHED_FIELDS,
         'Closed original Mac publication identity required')
    need(all(M.exact_sha(published[k], 40) for k in ('publisher', 'source', 'feedBlob'))
         and all(M.exact_sha(published[k]) for k in ('releaseSnapshotSHA256', 'publicationReceiptSHA256'))
         and all(positive(published[k]) for k in ('sourceRun', 'sourceAttempt', 'releaseId')),
         'Exact original source, publication and package identities required')
    M.validate_file_pin(published['package'])
    original = pin['publication']
    need(isinstance(original, dict) and set(original) == {'run', 'attempt', 'receiptSize', 'jobs', 'artifacts'}
         and all(positive(original[k]) for k in ('run', 'attempt', 'receiptSize')),
         'Closed original publication attempt required')
    need(isinstance(original['jobs'], dict) and set(original['jobs']) == set(JOBS)
         and all(positive(value) for value in original['jobs'].values())
         and len(set(original['jobs'].values())) == len(JOBS), 'All five distinct original jobs required')
    need(isinstance(original['artifacts'], dict) and set(original['artifacts']) == set(ARTIFACTS),
         'All original prepared, fresh, publication and failed website archives required')
    for key, (prefix, _) in ARTIFACTS.items():
        item = original['artifacts'][key]
        need(isinstance(item, dict) and set(item) == {'id', 'name', 'size', 'sha256'}
             and positive(item['id']) and item['name'] == prefix + str(original['attempt']),
             'Original artifact identity/attempt differs: ' + key)
        M.validate_file_pin({k: item[k] for k in ('size', 'sha256')})
    need(len({item['id'] for item in original['artifacts'].values()}) == len(ARTIFACTS),
         'Original artifact IDs must be distinct')
    need(isinstance(pin['verifiers'], dict) and set(pin['verifiers']) == VERIFIERS,
         'Exact original site, imported publisher, workflow and source pin bytes required')
    for item in pin['verifiers'].values():
        M.validate_file_pin(item)
    return pin


def configure(path):
    return validate_pin(M.read(path))


def checked_original_tree(path, pin):
    path = Path(path).resolve()
    actual = subprocess.check_output(['git', '-C', str(path), 'rev-parse', 'HEAD'], text=True).strip()
    need(actual == pin['published']['publisher'], 'Original verifier checkout is not the published commit')
    for name, expected in pin['verifiers'].items():
        need(M.identity(path / name) == expected, 'Original verifier bytes changed: ' + name)
        committed = subprocess.check_output(['git', '-C', str(path), 'show', 'HEAD:' + name])
        need((path / name).read_bytes() == committed, 'Original verifier differs from its Git object: ' + name)
    return path


def original_provenance(pin):
    """All calls are GET. A successful old website or any other failed job is refused."""
    published, original = pin['published'], pin['publication']
    base = f'repos/{M.RELEASE_REPO}/actions'
    run = M.api(f'{base}/runs/{original["run"]}/attempts/{original["attempt"]}')
    need(run['id'] == original['run'] and run['run_attempt'] == original['attempt']
         and run['head_sha'] == published['publisher'] and run['path'] == M.WORKFLOW
         and run['head_branch'] == M.BRANCH and run['event'] in ('push', 'workflow_dispatch')
         and run['repository']['full_name'] == M.RELEASE_REPO and run['head_repository']['full_name'] == M.RELEASE_REPO
         and run['status'] == 'completed' and run['conclusion'] == 'failure',
         'Original run must remain the exact failed publication attempt')
    listing = M.api(f'{base}/runs/{original["run"]}/attempts/{original["attempt"]}/jobs?per_page=100')
    values = listing.get('jobs', [])
    need(listing.get('total_count') == len(JOBS) and len(values) == len(JOBS)
         and {job['id'] for job in values} == set(original['jobs'].values()),
         'Original attempt must contain exactly the five pinned jobs')
    jobs = {}
    for name, runner in JOBS.items():
        found = [job for job in values if job['id'] == original['jobs'][name]]
        need(len(found) == 1, 'Original job missing: ' + name)
        job = found[0]
        need(job['name'] == name and job['labels'] == [runner] and job['run_id'] == original['run']
             and job['run_attempt'] == original['attempt'] and job['head_sha'] == published['publisher']
             and job['status'] == 'completed' and job['conclusion'] == ('failure' if name == 'website' else 'success'),
             'Only the original website job may have failed: ' + name)
        jobs[name] = job
    artifacts = {}
    for key, (_, job_name) in ARTIFACTS.items():
        expected = original['artifacts'][key]
        item = M.api(f'{base}/artifacts/{expected["id"]}')
        M.verify_artifact_record(item, expected, run, jobs[job_name])
        artifacts[key] = item
    return {'run': run, 'jobs': jobs, 'artifacts': artifacts}


def execution_identity():
    env = os.environ
    sha = env.get('GITHUB_SHA', '')
    need(env.get('GITHUB_REPOSITORY') == M.RELEASE_REPO and M.exact_sha(sha, 40)
         and env.get('GITHUB_REF') == 'refs/heads/' + M.BRANCH
         and env.get('GITHUB_WORKFLOW_REF') == M.RELEASE_REPO + '/' + WORKFLOW + '@refs/heads/' + M.BRANCH
         and env.get('GITHUB_EVENT_NAME') in ('push', 'workflow_dispatch') and env.get('GITHUB_JOB') == JOB,
         'Unexpected read-only website continuation context')
    run, attempt = env.get('GITHUB_RUN_ID', ''), env.get('GITHUB_RUN_ATTEMPT', '')
    need(run.isdecimal() and attempt.isdecimal() and int(run) > 0 and int(attempt) > 0,
         'Actual continuation run and attempt required')
    head = subprocess.check_output(['git', '-C', str(Path(__file__).resolve().parent.parent),
                                    'rev-parse', 'HEAD'], text=True).strip()
    need(head == sha, 'Continuation checkout is not the actual workflow commit')
    listing = M.api(f'repos/{M.RELEASE_REPO}/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100')
    values = listing.get('jobs', [])
    need(listing.get('total_count') == 1 and len(values) == 1, 'Single read-only website job required')
    job = values[0]
    need(job['name'] == JOB and job['labels'] == ['ubuntu-24.04'] and job['run_id'] == int(run)
         and job['run_attempt'] == int(attempt) and job['head_sha'] == sha and job['status'] == 'in_progress',
         'Actual continuation job identity differs')
    return {'repository': M.RELEASE_REPO, 'sha': sha, 'run': int(run), 'attempt': int(attempt),
            'workflow': WORKFLOW, 'branch': M.BRANCH, 'job': job['id']}


def archive_inventory(path, expected):
    need(M.identity(path) == {k: expected[k] for k in ('size', 'sha256')}, 'Original archive bytes differ')
    entries = []
    with zipfile.ZipFile(path) as bundle:
        for member in bundle.infolist():
            # The shared extractor separately refuses unsafe paths, links and duplicate members.
            digest, length = hashlib.sha256(), 0
            with bundle.open(member) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(block)
                    length += len(block)
            need(length == member.file_size, 'Original archive member size differs')
            entries.append({'name': member.filename, 'size': length, 'crc32': member.CRC,
                            'directory': member.is_dir(), 'sha256': digest.hexdigest()})
    return {'artifact': expected, 'entries': entries}


def verify_saved_members(directory, inventory, expected, prefix=''):
    need(isinstance(inventory, dict) and set(inventory) == {'artifact', 'entries'}
         and inventory['artifact'] == expected and isinstance(inventory['entries'], list)
         and 0 < len(inventory['entries']) <= 10000, 'Original archive inventory differs')
    selected = {}
    names = set()
    for item in inventory['entries']:
        need(isinstance(item, dict) and set(item) == {'name', 'size', 'crc32', 'directory', 'sha256'}
             and isinstance(item['name'], str) and type(item['directory']) is bool
             and type(item['size']) is int and 0 <= item['size'] <= 1024**3
             and type(item['crc32']) is int and 0 <= item['crc32'] <= 0xffffffff
             and M.exact_sha(item['sha256']), 'Invalid original archive member inventory')
        M.safe_name(item['name'].rstrip('/') if item['directory'] else item['name'])
        need(item['name'].casefold() not in names, 'Duplicate original inventory member')
        names.add(item['name'].casefold())
        if not item['directory'] and item['name'].startswith(prefix):
            selected[item['name'][len(prefix):]] = {key: item[key] for key in ('size', 'sha256')}
    directory = Path(directory)
    files = [path for path in directory.rglob('*') if path.is_file()]
    need(selected and {path.relative_to(directory).as_posix() for path in files} == set(selected),
         'Retained original proof members differ')
    for path in files:
        need(M.identity(path) == selected[path.relative_to(directory).as_posix()], 'Retained original proof bytes differ')


def validate_original_receipt(receipt_path, pin, provenance, original_site):
    published, original = pin['published'], pin['publication']
    need(M.identity(receipt_path) == {'size': original['receiptSize'], 'sha256': published['publicationReceiptSHA256']},
         'Original publication receipt bytes differ')
    receipt = M.read(receipt_path)
    original_site.validate_receipt(receipt, published['publisher'], original['run'], original['attempt'])
    need(receipt['scope'] == 'macos' and receipt['source'] == published['source']
         and receipt['sourceRun'] == published['sourceRun'] and receipt['sourceAttempt'] == published['sourceAttempt']
         and receipt.get('actual58UpgradeVerified') is True and receipt.get('physicalTVVerified') is False,
         'Original source or actual Mac58 upgrade proof differs')
    for received, key, job in ((receipt['preparedProvenance'], 'prepared', 'prepare'),
                               (receipt['fresh']['macos']['provenance'], 'fresh', 'fresh-macos')):
        need(received['job'] == provenance['jobs'][job] and received['artifact'] == provenance['artifacts'][key],
             'Original receipt is not linked to the exact successful job/archive: ' + key)
    definition = M.KINDS['macos']
    need(receipt['pin']['files']['macos'][definition['package']] == published['package']
         and receipt['releases']['macos']['id'] == published['releaseId']
         and receipt['feedIntent']['blobs'] == {definition['feed']: published['feedBlob']},
         'Original published installer, release or feed differs')
    return receipt


def validate_failed_website(result, pin):
    original, published = pin['publication'], pin['published']
    need(result.get('schema') == 1 and result.get('version') == M.VERSION and result.get('scope') == 'macos'
         and result.get('publisher') == published['publisher'] and result.get('publisherRun') == original['run']
         and result.get('publisherAttempt') == original['attempt']
         and result.get('receiptSHA256') == published['publicationReceiptSHA256']
         and result.get('pass') is False and result.get('pages') == []
         and result.get('error') == '<urlopen error timed out>' and 'websiteInstallers' not in result,
         'Exact pre-installer website timeout evidence must remain failed')


def public_state(pin, receipt, original):
    state = original.registry_state()
    need(state == receipt['registryAfter'], 'Published registry changed before or during website continuation')
    snapshot = original.release_snapshot(M.KINDS['macos']['tag'], pin['published']['publisher'])
    need(snapshot['id'] == pin['published']['releaseId']
         and original.json_sha(snapshot) == pin['published']['releaseSnapshotSHA256'],
         'Published Mac release/tag/assets changed before or during website continuation')
    return {'registry': state, 'releaseSnapshot': snapshot}


def reverify_native(original, source_tree, prepared, fresh, receipt, pin):
    source_pin = original.configure(prepared / 'reviewed-pin.json')
    need(source_pin == receipt['pin'], 'Original prepared source pin differs from the publication receipt')
    original.verify_checkout(source_tree, source_pin)
    source = original.source_provenance(source_pin)
    need(source == receipt['sourceProvenance'], 'Original successful source proof changed')
    prepared_result = original.verify_prepared(prepared, source_tree, source_pin)
    package = prepared / 'candidates/macos' / M.KINDS['macos']['package']
    execution = {'sha': pin['published']['publisher'], 'runId': str(pin['publication']['run']),
                 'attempt': str(pin['publication']['attempt'])}
    summary = original.native_verify(source_tree, fresh / 'mouse59-native', package, source_pin, execution)
    avatars = original.avatar_verify(source_tree, fresh / 'mouse59-avatars', package, source_pin, execution)
    upgrade = original.upgrade_verify(source_tree, fresh / 'upgrades/mac58', package)
    expected = receipt['fresh']['macos']
    need(summary == expected['summary'] and avatars == expected['avatars'] and upgrade == expected['actual58Upgrade'],
         'Original fresh native, avatar pixels or actual Mac58 upgrade proof differs')
    return {'source': prepared_result, 'fresh': {'summary': summary, 'avatars': avatars, 'actual58Upgrade': upgrade},
            'package': M.identity(package), 'nativeRerun': False, 'readOnlyPortableReadersPassed': True}


def run_site(original_tree, receipt_path, output, pin, log):
    # These arguments identify the original receipt. Actual GITHUB_* remains the
    # independent continuation environment and is recorded separately.
    command = [sys.executable, '-B', str(original_tree / 'tools/mouse659-macos-site.py'),
               '--receipt', str(receipt_path), '--output', str(output),
               '--publisher', pin['published']['publisher'], '--run', str(pin['publication']['run']),
               '--attempt', str(pin['publication']['attempt'])]
    with Path(log).open('xb') as stream:
        subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=True)


def run(pin_path, output, original_tree, source_tree):
    pin = configure(pin_path)
    execution = execution_identity()
    need((execution['run'], execution['attempt']) != (pin['publication']['run'], pin['publication']['attempt']),
         'Continuation must have a separate actual execution identity')
    output = Path(output).resolve()
    need(not output.exists(), 'Continuation output already exists')
    output.mkdir(parents=True)
    shutil.copyfile(pin_path, output / 'reviewed-pin.json')
    report = {'schema': RESULT_SCHEMA, 'pass': False, 'execution': execution,
              'pinSHA256': M.sha(pin_path), 'published': pin['published'],
              'publicationRun': pin['publication']['run'], 'publicationAttempt': pin['publication']['attempt'],
              'originalWorkflowConclusion': 'failure', 'originalWorkflowAccepted': False,
              'publicationMutationPerformed': False, 'physicalUserDeviceVerified': False}
    record = lambda: M.write(output / 'continuation.json', report)
    record()
    try:
        original_tree = checked_original_tree(original_tree, pin)
        original_site = load(original_tree / 'tools/mouse659-macos-site.py', 'mac59_original_site')
        original = original_site.publisher
        need(original.configure(original_tree / M.PIN_PATH)['source'] == pin['published']['source'],
             'Original publisher source pin differs')
        provenance = original_provenance(pin)
        M.write(output / 'original-provenance.json', provenance)
        for name in VERIFIERS:
            target = output / 'original-verifiers' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original_tree / name, target)
        with tempfile.TemporaryDirectory(prefix='mouse59-website-original-', dir=output.parent) as directory:
            working = Path(directory)
            for key, expected in pin['publication']['artifacts'].items():
                archive = working / (key + '.zip')
                M.download_artifact(M.RELEASE_REPO, expected, archive)
                M.extract(archive, working / key)
                M.write(output / 'original-inventories' / (key + '.json'), archive_inventory(archive, expected))
            receipt_path = working / 'publication/receipt.json'
            receipt = validate_original_receipt(receipt_path, pin, provenance, original_site)
            need(receipt['pin'] == original.configure(original_tree / M.PIN_PATH),
                 'Published source pin differs from the original committed pin')
            failed = M.read(working / 'website/public-downloads.json')
            validate_failed_website(failed, pin)
            shutil.copytree(working / 'publication', output / 'original-publication')
            shutil.copytree(working / 'website', output / 'original-failed-website')
            report['portable'] = reverify_native(original, Path(source_tree).resolve(), working / 'prepared',
                                                 working / 'fresh', receipt, pin)
            shutil.copytree(working / 'fresh', output / 'original-fresh')
            shutil.copytree(working / 'prepared/proofs/macos', output / 'original-source')
            M.write(output / 'public-before.json', public_state(pin, receipt, original))
            record()
            run_site(original_tree, receipt_path, output / 'website', pin, output / 'website-verifier.log')
            result = M.read(output / 'website/public-downloads.json')
            # The unchanged verifier's identity is the original publication,
            # not this workflow. Reuse the normal result contract accordingly.
            original.verify_macos_website_result(result, {**pin['published'], 'website': {
                'run': pin['publication']['run'], 'attempt': pin['publication']['attempt']}})
            after = public_state(pin, receipt, original)
            need(after == M.read(output / 'public-before.json'), 'Publication state changed during website verification')
            M.write(output / 'public-after.json', after)
            report.update({'pass': True, 'originalFourSuccessfulJobsVerified': True,
                           'originalFailedWebsitePreserved': True, 'originalNativeProofsReverified': True,
                           'unchangedOriginalVerifierExecuted': True, 'publicationStatePreserved': True,
                           'websiteResult': M.identity(output / 'website/public-downloads.json')})
            record()
    except BaseException as error:
        report['error'] = str(error)
        record()
        raise
    return report


def verify_completed(anchor, run, job, output):
    """Consumer of a completed continuation; the old run is never relabeled green."""
    output = Path(output)
    continuation = anchor['website']['continuation']
    website = anchor['website']
    need(run['id'] == website['run'] and run['run_attempt'] == website['attempt']
         and run['head_sha'] == continuation['publisher'] and run['path'] == WORKFLOW
         and run['head_branch'] == M.BRANCH and run['event'] in ('push', 'workflow_dispatch')
         and run['repository']['full_name'] == M.RELEASE_REPO and run['head_repository']['full_name'] == M.RELEASE_REPO
         and run['status'] == 'completed' and run['conclusion'] == 'success'
         and job['id'] == website['job'] and job['name'] == JOB and job['labels'] == ['ubuntu-24.04']
         and job['run_id'] == run['id'] and job['run_attempt'] == run['run_attempt']
         and job['head_sha'] == continuation['publisher'] and job['status'] == 'completed' and job['conclusion'] == 'success',
         'Complete independent website workflow and job success required')
    jobs = M.api(f'repos/{M.RELEASE_REPO}/actions/runs/{run["id"]}/attempts/{run["run_attempt"]}/jobs?per_page=100')
    need(jobs.get('total_count') == 1 and jobs.get('jobs') == [job], 'Completed continuation must contain one successful website job')
    pin_path = output / 'reviewed-pin.json'
    need(M.sha(pin_path) == continuation['pinSHA256'], 'Continuation reviewed pin bytes differ')
    pin = configure(pin_path)
    need(pin['published'] == {k: anchor[k] for k in PUBLISHED_FIELDS}
         and pin['publication']['run'] == continuation['publicationRun']
         and pin['publication']['attempt'] == continuation['publicationAttempt'],
         'Continuation is not bound to the original publication anchor')
    report = M.read(output / 'continuation.json')
    execution = {'repository': M.RELEASE_REPO, 'sha': continuation['publisher'], 'run': run['id'],
                 'attempt': run['run_attempt'], 'workflow': WORKFLOW, 'branch': M.BRANCH, 'job': job['id']}
    fields = {'schema', 'pass', 'execution', 'pinSHA256', 'published', 'publicationRun', 'publicationAttempt',
              'originalWorkflowConclusion', 'originalWorkflowAccepted', 'publicationMutationPerformed',
              'physicalUserDeviceVerified', 'portable', 'originalFourSuccessfulJobsVerified',
              'originalFailedWebsitePreserved', 'originalNativeProofsReverified',
              'unchangedOriginalVerifierExecuted', 'publicationStatePreserved', 'websiteResult'}
    need(isinstance(report, dict) and set(report) == fields and report.get('schema') == RESULT_SCHEMA and report.get('execution') == execution
         and report.get('pinSHA256') == continuation['pinSHA256'] and report.get('published') == pin['published']
         and report.get('publicationRun') == continuation['publicationRun']
         and report.get('publicationAttempt') == continuation['publicationAttempt']
         and report.get('originalWorkflowConclusion') == 'failure'
         and report.get('originalWorkflowAccepted') is False and report.get('publicationMutationPerformed') is False
         and report.get('physicalUserDeviceVerified') is False,
         'Continuation result mixes original publication and actual verifier execution')
    need(all(report.get(key) is True for key in ('pass', 'originalFourSuccessfulJobsVerified',
              'originalFailedWebsitePreserved', 'originalNativeProofsReverified',
              'unchangedOriginalVerifierExecuted', 'publicationStatePreserved')),
         'Read-only continuation did not finish every mandatory gate')
    provenance = original_provenance(pin)
    need(provenance == M.read(output / 'original-provenance.json'), 'Original job or archive provenance changed')
    for name, expected in pin['verifiers'].items():
        need(M.identity(output / 'original-verifiers' / name) == expected,
             'Retained original verifier bytes differ: ' + name)
    original_site = load(output / 'original-verifiers/tools/mouse659-macos-site.py', 'mac59_retained_original_site')
    receipt = validate_original_receipt(output / 'original-publication/receipt.json', pin, provenance, original_site)
    validate_failed_website(M.read(output / 'original-failed-website/public-downloads.json'), pin)
    for key, name, prefix in (('publication', 'original-publication', ''), ('website', 'original-failed-website', ''),
                              ('fresh', 'original-fresh', ''), ('prepared', 'original-source', 'proofs/macos/')):
        verify_saved_members(output / name, M.read(output / 'original-inventories' / (key + '.json')),
                             pin['publication']['artifacts'][key], prefix)
    before, after = M.read(output / 'public-before.json'), M.read(output / 'public-after.json')
    need(before == after and before['registry'] == receipt['registryAfter']
         and M.json_sha(before['releaseSnapshot']) == anchor['releaseSnapshotSHA256'],
         'Continuation did not preserve the exact published state')
    need(report.get('websiteResult') == M.identity(output / 'website/public-downloads.json'),
         'Raw completed website result bytes differ')
    portable = report.get('portable', {})
    need(portable.get('readOnlyPortableReadersPassed') is True and portable.get('nativeRerun') is False
         and portable.get('package') == pin['published']['package']
         and portable.get('fresh') == {k: receipt['fresh']['macos'][k] for k in ('summary', 'avatars', 'actual58Upgrade')},
         'Original portable native proof chain is incomplete')
    fresh = output / 'original-fresh'
    need(M.identity(fresh / 'mouse59-native/summary.json') == portable['fresh']['summary']
         and M.identity(fresh / 'mouse59-avatars/avatar-summary.json') == portable['fresh']['avatars'],
         'Retained native or avatar summary bytes differ')
    source = output / 'original-source'
    need(M.identity(source / 'mouse59-native/summary.json') == portable['source']['macos']
         and M.identity(source / 'mouse59-avatars/avatar-summary.json') == portable['source']['avatars'],
         'Retained original source summary bytes differ')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('check-pin', 'run'))
    parser.add_argument('--pin', type=Path, default=Path(__file__).resolve().parent.parent / PIN_PATH)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--original-tree', type=Path)
    parser.add_argument('--source-tree', type=Path)
    args = parser.parse_args()
    pin = configure(args.pin)
    if args.phase == 'check-pin':
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
                stream.write('publisher=' + pin['published']['publisher'] + '\n')
                stream.write('source=' + pin['published']['source'] + '\n')
        print('Activated read-only continuation pin validated; no website acceptance yet.')
    else:
        need(args.output and args.original_tree and args.source_tree, 'All isolated proof paths are required')
        run(args.pin, args.output, args.original_tree, args.source_tree)


if __name__ == '__main__':
    main()
