#!/usr/bin/env python3
"""Read the three canonical publisher proof ZIPs; no downloads or remote writes.

This wrapper reuses the frozen archive and native readers. It requires an
independently collected successful whole publisher API snapshot. Public package
streams and the unchanged site reader remain separate required work.
"""
import argparse
import base64
import hashlib
import stat
import types
from pathlib import Path

PUBLISHER = ('tools/mouse665-windows-publish.py', '14f6e10b8d7dcf5e9b59511db6f29ab31e764b028857553f8a3e2025fd5a1dc5')
HELPER_SHA = '4b012189ec92a5d65e2e0ce186deb606abaedd8acdf8834460081fe3babb54b2'
JOBS = {key: ('windows-latest' if key == 'fresh-windows' else 'ubuntu-24.04')
        for key in ('preflight', 'prepare', 'fresh-windows', 'publish', 'website')}
ARTIFACTS = {'prepared': ('publisher-prepared', 'prepare'),
             'fresh-windows': ('publisher-windows', 'fresh-windows'),
             'publication': ('publication', 'publish'), 'website': ('website', 'website')}


def need(value, message):
    if not value:
        raise ValueError(message)


def ordinary(path):
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'Ordinary single-link file required: ' + str(path))


def no_links(root):
    need(stat.S_ISDIR(root.lstat().st_mode), 'Ordinary directory root required: ' + str(root))
    for path in root.rglob('*'):
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        ordinary(path)


def load_checked(path, digest, name):
    ordinary(path)
    raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == digest, 'Frozen executable bytes differ: ' + str(path))
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module, raw


def accepted_native_owner(p, purpose, original, pin, expected_package):
    members = pin['artifacts'][purpose]['members']
    need(original.get('execution') == p.binding(pin) and original.get('package') == expected_package
         and original.get('summary') == members['mouse65-native/summary.json']
         and original.get('owner') == members['mouse65-native/owner/owner-summary.json']
         and original.get('signedIn56Upgrade') == members['mouse65-native/upgrades/account56/account-upgrade-acceptance.json'],
         'Accepted source native/owner result belongs to another pin: ' + purpose)


def fresh_native_owner(receipt, native, upgrade, owner, account_upgrade):
    fresh = receipt.get('fresh', {}).get('windows', {})
    need(fresh.get('native') == native and fresh.get('actual56Upgrade') == upgrade
         and fresh.get('owner') == owner and receipt.get('ownerContinuityVerified') is True
         and fresh.get('signedIn56Upgrade') == account_upgrade and receipt.get('actualSignedIn56UpgradeVerified') is True,
         'Publication receipt differs from independently replayed fresh native/owner evidence')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('publisher-tree', 'source-tree', 'source-review', 'source-prepared', 'evidence', 'api'):
        parser.add_argument('--' + key, type=Path, required=True)
    parser.add_argument('--publisher-sha', required=True)
    parser.add_argument('--run', type=int, required=True)
    parser.add_argument('--attempt', type=int, required=True)
    args = parser.parse_args()
    paths = [args.publisher_tree, args.source_tree, args.source_review, args.source_prepared, args.evidence]
    need(all(path.is_dir() and not path.is_symlink() for path in paths), 'All canonical input roots must exist')
    evidence = args.evidence.resolve()
    need(all(evidence != path.resolve() and evidence not in path.resolve().parents
             and path.resolve() not in evidence.parents for path in paths[:-1]), 'Publisher evidence overlaps protected inputs')
    no_links(evidence)
    no_links(args.source_prepared)
    report = evidence / 'independent-native-acceptance.json'
    need(not report.exists(), 'Independent publisher report already exists')
    publisher_file = args.publisher_tree / PUBLISHER[0]
    helper_file = Path(__file__).with_name('tools') / 'mouse665-windows-source-review.py'
    p, publisher_bytes = load_checked(publisher_file, PUBLISHER[1], 'frozen_windows_publisher')
    h, helper_bytes = load_checked(helper_file, HELPER_SHA, 'reviewed_archive_inventory')
    immutable = [args.api, args.source_review / 'accepted-pin.json', args.source_review / 'accepted-source.json', Path(__file__)]
    for path in immutable:
        ordinary(path)
    original = {path: path.read_bytes() for path in immutable}
    api = p.read(args.api)
    pin = p.configure(args.source_review / 'accepted-pin.json')
    source_review = p.read(args.source_review / 'accepted-source.json')
    need(source_review.get('pass') is True and source_review.get('originalEvidenceUnmodified') is True
         and source_review.get('actualSignedIn56UpgradeVerified') is True
         and all(source_review.get(key) == pin[key] for key in ('source', 'run', 'attempt')),
         'Previously accepted exact source evidence required')
    run, jobs, artifacts = api['run'], api['jobs'], api['artifacts']
    need(p.exact_sha(args.publisher_sha, 40) and args.run > 0 and args.attempt > 0, 'Exact publisher identity required')
    need(run['id'] == args.run and run['run_attempt'] == args.attempt and run['head_sha'] == args.publisher_sha
         and run['head_branch'] == p.BRANCH and run['path'] == p.WORKFLOW
         and run['repository']['full_name'] == run['head_repository']['full_name'] == p.RELEASE_REPO
         and run['event'] in ('push', 'workflow_dispatch') and run['status'] == 'completed'
         and run['conclusion'] == 'success', 'Whole exact publisher attempt must succeed')
    need(jobs['total_count'] == len(jobs['jobs']) == 5 and len({row['id'] for row in jobs['jobs']}) == 5
         and {row['name'] for row in jobs['jobs']} == set(JOBS), 'All five unique publisher jobs required')
    by_job = {row['name']: row for row in jobs['jobs']}
    for name, job in by_job.items():
        need(job['head_sha'] == args.publisher_sha and job['run_id'] == args.run and job['run_attempt'] == args.attempt
             and job['labels'] == [JOBS[name]] and job['status'] == 'completed' and job['conclusion'] == 'success',
             'Exact successful publisher job differs: ' + name)
    workflow = api['workflow']
    need(workflow['type'] == 'file' and workflow['encoding'] == 'base64', 'Exact publisher workflow bytes required')
    raw_workflow = base64.b64decode(''.join(workflow['content'].split()), validate=True)
    need(raw_workflow == (args.publisher_tree / p.WORKFLOW).read_bytes(), 'Publisher workflow differs from reviewed checkout')
    need(artifacts['total_count'] == len(artifacts['artifacts']) == 4
         and len({row['id'] for row in artifacts['artifacts']}) == 4, 'Exactly four publisher artifact records required')
    by_name = {row['name']: row for row in artifacts['artifacts']}
    need(set(by_name) == {'mouse65-windows-' + stem + '-' + str(args.attempt) for stem, _ in ARTIFACTS.values()},
         'Publisher artifact names differ')
    pins, artifact_records, metadata_pins = {}, {}, {}
    for purpose, (stem, job_name) in ARTIFACTS.items():
        item = by_name['mouse65-windows-' + stem + '-' + str(args.attempt)]
        pin_row = {'id': item['id'], 'name': item['name'], 'job': job_name,
                   'size': item['size_in_bytes'], 'sha256': item['digest'].removeprefix('sha256:')}
        p.validate_file_pin({key: pin_row[key] for key in ('size', 'sha256')})
        p.verify_artifact_record(item, pin_row, run, by_job[job_name])
        artifact_records[purpose], metadata_pins[purpose] = item, dict(pin_row)
        if purpose == 'prepared':
            continue  # Hosted prepare/publish already consumed it; do not duplicate its candidate bytes.
        archive, directory = evidence / (purpose + '.zip'), evidence / purpose
        ordinary(archive)
        need(p.identity(archive) == {key: pin_row[key] for key in ('size', 'sha256')}, 'Whole publisher ZIP differs: ' + purpose)
        pin_row['members'] = h.inventory(p, archive)
        if not directory.exists():
            p.extract(archive, directory, pin_row['members'])
        no_links(directory)
        p.verify_member_tree(directory, pin_row['members'])
        for path, value in [(evidence / (purpose + '.pin.json'), pin_row), (evidence / (purpose + '.api.json'), item)]:
            if path.exists():
                ordinary(path)
                need(p.read(path) == value, 'Existing immutable archive metadata differs: ' + str(path))
            else:
                p.write(path, value)
        pins[purpose] = pin_row
    tree = p.verify_checkout(args.source_tree, pin)
    candidates = args.source_prepared / 'candidates/windows'
    no_links(candidates)
    p.verify_member_tree(candidates, pin['files']['windows'])
    package = candidates / p.KINDS['windows']['package']
    expected_package = {'name': package.name, **pin['files']['windows'][package.name]}
    for purpose in ('windows', 'windows-modern'):
        original_native = source_review['verified']['native'][purpose]
        accepted_native_owner(p, purpose, original_native, pin, expected_package)
    execution = {'sha': args.publisher_sha, 'runId': str(args.run), 'attempt': str(args.attempt)}
    fresh = evidence / 'fresh-windows/mouse65-native'
    native = p.native_verify(tree, fresh, package, pin, execution)
    p.compare_installed(source_review['verified']['native']['windows'], native)
    upgrade = p.upgrade_verify(tree, fresh / 'upgrades/windows56', package)
    owner = p.owner_verify(tree, fresh / 'owner', package, pin, execution)
    account_upgrade = p.account_upgrade_verify(tree, fresh / 'upgrades/account56', package, pin, execution)
    receipt = p.read(evidence / 'publication/receipt.json')
    need(receipt['pin'] == pin and receipt['publisher'] == args.publisher_sha and receipt['publisherRun'] == args.run
         and receipt['publisherAttempt'] == args.attempt and receipt['pass'] is True and receipt['scope'] == 'windows'
         and receipt['version'] == p.VERSION and receipt['source'] == pin['source'] and receipt['sourceRun'] == pin['run']
         and receipt['sourceAttempt'] == pin['attempt'], 'Publication receipt binding differs')
    for purpose, provenance in [('prepared', receipt['preparedProvenance']),
                                ('fresh-windows', receipt['fresh']['windows']['provenance'])]:
        job = by_job[ARTIFACTS[purpose][1]]
        need(set(provenance) == {'job', 'artifact'}
             and all(provenance['job'].get(key) == job[key] for key in
                     ('id', 'name', 'run_id', 'run_attempt', 'head_sha', 'status', 'conclusion', 'labels', 'started_at', 'completed_at'))
             and all(provenance['artifact'].get(key) == artifact_records[purpose][key] for key in
                     ('id', 'name', 'size_in_bytes', 'digest', 'expired', 'workflow_run', 'created_at', 'updated_at')),
             'Receipt consumed another exact publisher job/archive: ' + purpose)
        p.verify_artifact_record(provenance['artifact'], metadata_pins[purpose], run, job)
    fresh_native_owner(receipt, native, upgrade, owner, account_upgrade)
    for purpose, item in pins.items():
        no_links(evidence / purpose)
        p.verify_member_tree(evidence / purpose, item['members'])
        need(p.identity(evidence / (purpose + '.zip')) == {key: item[key] for key in ('size', 'sha256')},
             'Publisher ZIP changed during review')
    no_links(evidence)
    no_links(args.source_prepared)
    p.verify_member_tree(candidates, pin['files']['windows'])
    p.verify_checkout(tree, pin)
    need(publisher_file.read_bytes() == publisher_bytes and helper_file.read_bytes() == helper_bytes
         and all(path.read_bytes() == raw for path, raw in original.items()), 'Reviewed executable or input bytes changed')
    p.write(report, {'pass': True, 'source': p.binding(pin), 'execution': execution,
                    'native': native, 'actual56Upgrade': upgrade, 'owner': owner, 'ownerContinuityVerified': True,
                    'signedIn56Upgrade': account_upgrade, 'actualSignedIn56UpgradeVerified': True, 'sameSourceAndFreshInstalledBytes': True,
                    'wholePublisherSuccessObserved': True, 'originalEvidenceUnmodified': True,
                    'archives': pins, 'api': p.identity(args.api), 'reviewer': p.identity(Path(__file__)),
                    'physicalUserDeviceVerified': False, 'independentPublicPackageStreamsCompleted': False})
    print('Independent publisher ZIP/member/native readers passed: ' + str(report))


if __name__ == '__main__':
    main()
