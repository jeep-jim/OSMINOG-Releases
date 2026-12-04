#!/usr/bin/env python3
"""Build inactive source-pin drafts from saved GitHub metadata and exact ZIP bytes.

This is an offline review aid. It never downloads, signs, activates, or publishes.
The production publishers independently re-fetch and verify all provenance.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent


def module(filename):
    spec = importlib.util.spec_from_file_location(filename.replace('-', '_'), ROOT / filename)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


MAC = module('mouse659-macos-publish.py')
PHONE = module('mouse659-android-publish.py')
TV = module('mouse-tv101-publish.py')
need = MAC.require


def read(path):
    return PHONE.read_json(Path(path))


def select(records, key, value):
    found = [record for record in records if record.get(key) == value]
    need(len(found) == 1, 'Exactly one metadata record required for ' + str(value))
    return found[0]


def successful_job(bundle, name, runner):
    job, run = select(bundle['jobs'], 'name', name), bundle['run']
    need(job['run_id'] == run['id'] and job['run_attempt'] == run['run_attempt']
         and job['head_sha'] == run['head_sha'] and job['labels'] == [runner]
         and job['status'] == 'completed' and job['conclusion'] == 'success',
         'Exact successful source job required: ' + name)
    return job


def archive_members(path, *, limit, directories=False):
    files = {}
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        need(0 < len(entries) <= 10000 and sum(e.file_size for e in entries) <= limit,
             'Archive exceeds the existing review bounds')
        seen = set()
        for entry in entries:
            name = entry.filename.rstrip('/') if entry.is_dir() else entry.filename
            mode = stat.S_IFMT(entry.external_attr >> 16)
            need(PHONE.safe_member(name) and name.casefold() not in seen
                 and not entry.flag_bits & 1 and mode in (0, stat.S_IFREG, stat.S_IFDIR)
                 and not name.lower().endswith(('.jks', '.keystore', '.p12', '.pem', '.key')),
                 'Unsafe or duplicate artifact member')
            seen.add(name.casefold())
            if entry.is_dir():
                need(directories and entry.file_size == 0, 'Unexpected directory member')
                continue
            need(mode in (0, stat.S_IFREG), 'Artifact member is not an ordinary file')
            digest, size = hashlib.sha256(), 0
            with archive.open(entry) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    size += len(chunk)
                    need(size <= entry.file_size, 'Expanded artifact member exceeds declared size')
                    digest.update(chunk)
            need(size == entry.file_size, 'Expanded artifact member size differs')
            files[entry.filename] = {'size': size, 'sha256': digest.hexdigest()}
    return files


def artifact(bundle, name, job, *, limit, directories=False):
    record = select(bundle['artifacts'], 'name', name)
    archive = bundle['directory'] / (str(record['id']) + '.zip')
    need(archive.is_file() and not archive.is_symlink() and 0 < archive.stat().st_size <= limit,
         'Exact downloaded artifact ZIP is missing or oversized: ' + archive.name)
    item = {'id': record['id'], 'name': name, **MAC.identity(archive)}
    MAC.verify_artifact_record(record, item, bundle['run'], job)
    return item, archive_members(archive, limit=limit, directories=directories), archive


def archive_json(path, name):
    with zipfile.ZipFile(path) as archive:
        need(archive.getinfo(name).file_size <= 8 * 1024 * 1024, 'Oversized artifact JSON')
        return json.loads(archive.read(name), object_pairs_hook=PHONE.unique_json)


def load_bundle(directory, source, workflow):
    need(PHONE.SOURCE_BRANCH == TV.SOURCE_BRANCH == MAC.SOURCE_BRANCH == 'mouse/home-avatar-collection',
         'All release readers must review the same exact avatar source branch')
    run = read(directory / 'run.json')
    jobs = read(directory / 'jobs.json')
    artifacts = read(directory / 'artifacts.json')
    need(run['head_sha'] == source and run['head_branch'] == PHONE.SOURCE_BRANCH
         and run['repository']['full_name'] == PHONE.SOURCE_REPO
         and run['head_repository']['full_name'] == PHONE.SOURCE_REPO
         and run['path'] == workflow and run['event'] in ('push', 'workflow_dispatch')
         and run['status'] == 'completed' and run['conclusion'] == 'success'
         and PHONE.positive(run['id']) and PHONE.positive(run['run_attempt']),
         'The entire exact source workflow must have completed successfully')
    need(jobs['total_count'] == len(jobs['jobs']) and artifacts['total_count'] == len(artifacts['artifacts']),
         'Save all metadata pages before building review pins')
    return {'directory': directory, 'run': run, 'jobs': jobs['jobs'], 'artifacts': artifacts['artifacts']}


def draft(args):
    workflow = {'macos': MAC.SOURCE_WORKFLOW, 'android': PHONE.SOURCE_WORKFLOW,
                'tv': TV.WORKFLOW, 'cross': TV.CROSS_WORKFLOW}[args.kind]
    bundle = load_bundle(args.bundle, args.source, workflow)
    raw = subprocess.check_output(['git', '-C', str(args.checkout), 'show', args.source + ':' + workflow])
    shared = {'source': args.source, 'run': bundle['run']['id'], 'attempt': bundle['run']['run_attempt'],
              'workflowSha256': hashlib.sha256(raw).hexdigest()}
    if args.kind == 'cross':
        job = successful_job(bundle, 'Actual phone UI, actual TV MP4 and phone display off', 'ubuntu-22.04')
        item, files, archive = artifact(bundle, 'mouse659-tv101-cross-' + str(shared['attempt']), job, limit=80 * 1024**2)
        proof = archive_json(archive, 'cross.json')
        need(proof.get('source') == args.source and proof.get('harnessSource') == args.source
             and str(proof.get('run')) == str(shared['run']) and str(proof.get('attempt')) == str(shared['attempt'])
             and proof.get('passed') is True and proof.get('twoInstalledApps') is True
             and proof.get('phoneDisplayOffVerified') is True and proof.get('phoneKeyguardLockedVerified') is True
             and all(proof.get('phoneAfterWake', {}).get(key) is True for key in
                     ('phoneKeyguardLocked', 'phoneSecureKeyguardConfigured', 'phoneKeyguardUnlockedAfterWake')),
             'Cross artifact has no accepted two-app secure-keyguard receipt')
        return {key: value for key, value in shared.items() if key != 'source'} | {
            'job': job['id'], 'artifact': {key: item[key] for key in ('id', 'size', 'sha256')} | {'files': files}}

    pin_file = {'macos': 'mouse659-macos-pin.json', 'android': 'mouse659-android-pin.json', 'tv': 'mouse-tv101-pin.json'}[args.kind]
    pin = read(ROOT / pin_file)
    pin.update(shared, template=True)
    if args.kind == 'macos':
        jobs = {key: successful_job(bundle, expected['name'], expected['runner']) for key, expected in pin['jobs'].items()}
        for key, job in jobs.items():
            pin['jobs'][key]['id'] = job['id']
        for key, expected in pin['artifacts'].items():
            name = 'mouse59-macos-arm64-candidate' if key == 'macos-candidate' else 'mouse59-macos-arm64-verification-' + str(shared['attempt'])
            item, files, _ = artifact(bundle, name, jobs[expected['job']], limit=3 * 1024**3, directories=True)
            pin['artifacts'][key] = item | {'job': expected['job']}
            if key == 'macos-candidate':
                pin['files']['macos'] = files
    else:
        pin['macosPublished'] = None
        for key, expected in pin['artifacts'].items():
            if args.kind == 'android':
                name, runner = PHONE.JOBS[key]
                artifact_name = 'mouse-home59-unsigned' if key == 'unsigned' else 'mouse-home59-native-' + str(shared['attempt'])
                limit = PHONE.LIMIT
            else:
                name, runner = TV.JOBS[key], 'ubuntu-24.04' if key == 'candidate' else 'ubuntu-22.04'
                artifact_name = 'mouse-tv101-candidate' if key == 'candidate' else 'mouse-tv101-native-' + str(shared['attempt'])
                limit = 80 * 1024**2
            job = successful_job(bundle, name, runner)
            item, files, archive = artifact(bundle, artifact_name, job, limit=limit)
            pin['artifacts'][key] = {field: item[field] for field in ('id', 'size', 'sha256')} | {'job': job['id'], 'files': files}
            if args.kind == 'android' and key == 'native':
                receipt = archive_json(archive, 'receipt.json')
                need(receipt.get('source') == args.source and receipt.get('passed') is True
                     and str(receipt.get('run')) == str(shared['run']) and str(receipt.get('attempt')) == str(shared['attempt']),
                     'Native Android receipt was not accepted')
                pin['debugApkSha256'] = receipt['apkSha256']
        if args.kind == 'android':
            pin.update(enabled=False, readiness=False, signedPreflight=None)
        else:
            pin['cross'] = None

    # Reuse the production structural validator without activating the draft.
    if args.kind in ('macos', 'android'):
        active = copy.deepcopy(pin)
        active['template'] = False
        if args.kind == 'android':
            active.update(enabled=True, readiness=True)
        with tempfile.TemporaryDirectory(prefix='mouse59-pin-review-') as directory:
            path = Path(directory) / 'pin.json'
            MAC.write(path, active)
            MAC.configure(path) if args.kind == 'macos' else PHONE.configure(path, publication=False)
    return pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', choices=('macos', 'android', 'tv', 'cross'), required=True)
    parser.add_argument('--source', required=True, help='Accepted immutable source SHA')
    parser.add_argument('--checkout', type=Path, required=True, help='Git checkout containing the accepted source object')
    parser.add_argument('--bundle', type=Path, required=True, help='Raw metadata JSON and artifact-ID ZIP files')
    parser.add_argument('--output', type=Path, required=True, help='New draft file outside the live publisher pins')
    args = parser.parse_args()
    need(MAC.exact_sha(args.source, 40), 'Exact accepted source SHA required')
    need(not args.output.exists() and args.output.resolve().parent != ROOT,
         'Write a new review draft outside the live tools directory')
    result = draft(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(json.dumps({'kind': args.kind, 'source': args.source, 'run': result['run'],
                      'attempt': result['attempt'], 'output': str(args.output), 'activated': False}))


if __name__ == '__main__':
    main()
