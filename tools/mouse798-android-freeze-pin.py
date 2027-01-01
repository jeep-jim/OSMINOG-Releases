#!/usr/bin/env python3
"""Freeze exact downloaded Actions originals into the Android198 TEST pins.

This local reader does not sign, upload, publish or change a feed. CI re-fetches
the authenticated GitHub provenance before signing and before publication.
The metadata directory contains run.json, jobs.json, artifacts.json and the
exact workflow.yml from run.head_sha, plus unsigned.zip/native.zip for source
or signed-preflight.zip for preparation. Metadata values are actual API output,
not generated evidence. All archive bytes and members are independently read.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import stat
import tempfile
import zipfile


SPEC = importlib.util.spec_from_file_location('android198_freeze_publisher', Path(__file__).with_name('mouse798-android-test-publish.py'))
P = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(P)


def read_rows(path, key):
    value = P.read_json(path)
    P.require(type(value) is dict and type(value.get(key)) is list, 'Original API array is required: ' + key)
    return value[key]


def metadata(directory, repository, branch, workflow, jobs):
    run = P.read_json(directory / 'run.json')
    P.require(type(run) is dict and run.get('repository', {}).get('full_name') == repository
        and run.get('head_repository', {}).get('full_name') == repository
        and run.get('head_branch') == branch and run.get('path') == workflow
        and run.get('event') in ('push', 'workflow_dispatch') and run.get('status') == 'completed'
        and run.get('conclusion') == 'success' and type(run.get('head_sha')) is str
        and re.fullmatch(r'[a-f0-9]{40}', run['head_sha'])
        and all(P.positive(run.get(key)) for key in ('id', 'run_attempt')),
        'The exact owned whole workflow must already have succeeded')
    rows = read_rows(directory / 'jobs.json', 'jobs')
    P.require(len(rows) == len(jobs) and {row.get('name') for row in rows} == set(jobs),
              'Complete exact source/preparation job list required')
    for row in rows:
        P.require(row.get('run_id') == run['id'] and row.get('run_attempt') == run['run_attempt']
            and row.get('head_sha') == run['head_sha'] and P.positive(row.get('id'))
            and row.get('labels') == [jobs[row['name']]] and row.get('status') == 'completed'
            and row.get('conclusion') == 'success', 'A selected job did not succeed in the exact run attempt')
    artifacts = read_rows(directory / 'artifacts.json', 'artifacts')
    raw = (directory / 'workflow.yml').read_bytes()
    P.require(0 < len(raw) <= 128 * 1024, 'Bounded original workflow bytes required')
    return run, {row['name']: row for row in rows}, artifacts, hashlib.sha256(raw).hexdigest()


def archive_record(path, metadata, run, job):
    owner = metadata.get('workflow_run', {})
    P.require(metadata.get('expired') is False and P.positive(metadata.get('id'))
        and owner.get('id') == run['id'] and owner.get('head_sha') == run['head_sha']
        and owner.get('repository_id') == run['repository']['id']
        and owner.get('head_repository_id') == run['head_repository']['id']
        and job['started_at'] <= metadata['created_at'] <= metadata['updated_at'] <= job['completed_at'],
        'Archive is not bound to the exact successful job')
    P.require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size < P.ARCHIVE_LIMIT,
        'Bounded ordinary complete archive required')
    sha = P.digest(path)
    P.require(path.stat().st_size == metadata.get('size_in_bytes') and metadata.get('digest') == 'sha256:' + sha,
        'Downloaded archive differs from the GitHub digest or length')
    files = {}
    expanded = 0
    safe_file = P.preflight_helper().safe_file
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        P.require(0 < len(entries) <= 6000 and len({entry.filename for entry in entries}) == len(entries),
            'Bounded unique original archive member inventory required')
        for entry in entries:
            P.require(P.safe_member(entry.filename) and safe_file(entry.filename) and not entry.is_dir() and not entry.flag_bits & 1
                and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG), 'Unsafe original artifact member')
            expanded += entry.file_size
            P.require(0 <= entry.file_size <= P.LIMIT and expanded <= P.LIMIT, 'Original artifact expands past its byte bound')
            digest = hashlib.sha256()
            count = 0
            with archive.open(entry) as stream:
                while block := stream.read(1024 * 1024):
                    count += len(block)
                    P.require(count <= entry.file_size, 'Original member length changed while reading')
                    digest.update(block)
            P.require(count == entry.file_size, 'Original member length differs')
            files[entry.filename] = {'size': count, 'sha256': digest.hexdigest()}
    return {'id': metadata['id'], 'name': metadata['name'], 'size': path.stat().st_size, 'sha256': sha, 'files': files}


def one_artifact(rows, name):
    selected = [row for row in rows if row.get('name') == name]
    P.require(len(selected) == 1, 'Exactly one current artifact with the reviewed name is required: ' + name)
    return selected[0]


def freeze_source(template, directory):
    pin = copy.deepcopy(template)
    run, jobs, artifacts, workflow_sha = metadata(directory, P.SOURCE_REPO, P.SOURCE_BRANCH,
        P.SOURCE_WORKFLOW, {name: runner for name, runner in P.JOBS.values()})
    pin.update(template=False, enabled=True, readiness=True, source=run['head_sha'], run=run['id'],
               attempt=run['run_attempt'], workflowSha256=workflow_sha, artifacts={}, signedPreflight=None)
    with tempfile.TemporaryDirectory(prefix='mouse198-source-freeze-') as temporary:
        extracted = Path(temporary)
        for kind, (name, _) in P.JOBS.items():
            artifact_name = 'mouse-home198-test-unsigned' if kind == 'unsigned' else 'mouse-home198-test-native-' + str(run['run_attempt'])
            record = archive_record(directory / (kind + '.zip'), one_artifact(artifacts, artifact_name), run, jobs[name])
            pin['artifacts'][kind] = {'job': jobs[name]['id'], **{key: record[key] for key in ('id', 'size', 'sha256', 'files')}}
            P.extract_artifact(directory / (kind + '.zip'), pin['artifacts'][kind], extracted / kind)
        scope = P.read_json(extracted / 'unsigned/test-scope.json')
        pin['debugApkSha256'] = scope['debug']['sha256']
        _, scope = P.validate_build(pin, extracted / 'unsigned')
        P.validate_native(pin, extracted / 'native', scope, extracted / 'unsigned' / P.UNSIGNED)
    return pin


def freeze_preparation(prepared, directory):
    P.require(prepared.get('signedPreflight') is None, 'Only the original source preparation pin may receive an anchor')
    helper = P.preflight_helper()
    run, jobs, artifacts, workflow_sha = metadata(directory, P.RELEASE_REPO, P.PUBLISHER_BRANCH,
        P.PREPARE_WORKFLOW, {'preflight': 'ubuntu-24.04', P.PREPARE_JOB: 'ubuntu-22.04'})
    name = 'mouse-home198-signed-preflight-' + str(run['run_attempt'])
    item = archive_record(directory / 'signed-preflight.zip', one_artifact(artifacts, name), run, jobs[P.PREPARE_JOB])
    anchor = {'schema': helper.ANCHOR_SCHEMA, 'publisher': run['head_sha'], 'workflowSha256': workflow_sha,
              'run': run['id'], 'attempt': run['run_attempt'], 'job': jobs[P.PREPARE_JOB]['id'], 'artifact': item}
    helper.validate_anchor(anchor)
    pin = copy.deepcopy(prepared)
    pin['signedPreflight'] = anchor
    with tempfile.TemporaryDirectory(prefix='mouse198-preflight-freeze-') as temporary:
        directory_out = Path(temporary)
        P.extract_artifact(directory / 'signed-preflight.zip', item, directory_out)
        P.require(P.read_json(directory_out / 'reviewed-pin.json') == prepared,
                  'The sealed preparation used another source pin')
        meta = P.read_json(directory_out / 'signed/apk.json')
        helper.verify_receipt(pin, directory_out, meta, P, anchor, source_binary_present=False)
        P.UI.verify_signed_observations(pin, directory_out, meta, P)
        apk = directory_out / 'release' / P.APK
        P.require(apk.stat().st_size == meta['size'] and P.digest(apk) == meta['sha256'],
                  'The actual sealed signed APK bytes differ from the accepted receipt')
    return pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('source', 'preparation'), required=True)
    parser.add_argument('--pin', type=Path, required=True)
    parser.add_argument('--originals', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    current = P.read_json(args.pin)
    if args.phase == 'source':
        P.require(current.get('schema') == 'mouse-home198-test-pin/v1' and current.get('template') is True
            and current.get('enabled') is False and current.get('readiness') is False,
            'Source freeze requires the explicit inactive198 template')
        pin = freeze_source(current, args.originals)
    else:
        P.configure(args.pin, publication=False)
        pin = freeze_preparation(current, args.originals)
    with tempfile.TemporaryDirectory(prefix='mouse198-pin-validation-') as temporary:
        check = Path(temporary) / 'pin.json'
        P.write_json(check, pin)
        P.configure(check, publication=args.phase == 'preparation')
    P.require(not args.output.exists() or P.read_json(args.output).get('template') is True,
              'Do not replace an already active frozen pin')
    P.write_json(args.output, pin)
    print(json.dumps({'frozen': str(args.output), 'phase': args.phase, 'source': pin['source'],
        'run': pin['run'], 'attempt': pin['attempt'], 'published': False, 'feedChanged': False}))


if __name__ == '__main__':
    main()
