#!/usr/bin/env python3
"""Independently accept one complete Windows64 source without duplicate extraction."""
import argparse
import base64
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import time
import zipfile


READER_COMMIT = '762624b93db92a63140707c9b45e4ae121a760ce'
REVIEW_HELPER_SHA256 = '23da17a567777b51a87cadba307f56d6745867b668337bfa841080cfa079bcfd'
FROZEN_FILES = {
    'tools/mouse664-windows-publish.py': 'c8e317b66b80ab3f32d0403512804099a1772d10a827101d31462926daee4795',
    'tools/mouse664-windows-site.py': '5e5e7947eb87aae0e668b436407da241e643b841b54f4a2da064709376b34ddc',
    'tools/mouse664-windows-pin.json': '229e70c5e3829bf7814202d34285de786119834d3ef3884e5181f5f2ba77e677',
    'tools/mouse664-windows-publication-contract.md': '794672d8a90977261cae971194d341a2e47a6337bc90ac963b48466225ac0e59',
}


def need(value, message):
    if not value:
        raise ValueError(message)


def module(path, name, checked_bytes):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    # Execute the already checked bytes, not a second file read after the guard.
    exec(compile(checked_bytes, str(path), 'exec'), result.__dict__)
    return result


def no_links(tree):
    tree = Path(tree)
    need(tree.is_dir() and not tree.is_symlink(), 'Ordinary raw evidence root required: ' + str(tree))
    for path in tree.rglob('*'):
        need(not path.is_symlink(), 'Linked raw evidence: ' + str(path))
        if not path.is_dir():
            need(path.is_file() and path.stat().st_nlink == 1, 'Every raw source file must remain ordinary with nlink=1')


def verify_mac(p, h, directory, api, registry):
    anchor = p.read(directory / 'macosPublished.json')
    expected = copy.deepcopy(h.MAC_ANCHOR)
    for purpose, item in expected['publication']['artifacts'].items():
        item['members'] = anchor['publication']['artifacts'][purpose]['members']
    need(anchor == expected, 'Recovered Mac64 anchor differs from the reviewed immutable publication')
    p.validate_macos_publication_pin(anchor)
    need(registry['commit'] == api['main-ref']['object']['sha'] == api['main-commit']['sha']
         and registry['tree'] == api['main-commit']['tree']['sha'], 'Current registry API/tree identity differs')
    raw_tree = api['main-tree']
    need(raw_tree.get('sha') == registry['tree'] and raw_tree.get('truncated') is False
         and isinstance(raw_tree.get('tree'), list), 'Complete current canonical recursive tree required')
    rows = raw_tree['tree']
    need(len({item['path'] for item in rows}) == len(rows)
         and all(isinstance(item['path'], str) and p.exact_sha(item['sha'], 40)
                 and item['type'] in ('blob', 'tree', 'commit') and isinstance(item['mode'], str) for item in rows),
         'Canonical recursive tree records are incomplete or malformed')
    need(registry['blobs'] == {item['path']: item['sha'] for item in rows if item['type'] == 'blob'}
         and registry['leaves'] == {item['path']: [item['mode'], item['type'], item['sha']]
                                   for item in rows if item['type'] != 'tree'},
         'Derived registry maps do not equal the complete fetched Git tree')
    need({key: registry['blobs'].get(key) for key in h.PROTECTED} == h.PROTECTED,
         'Current protected feeds differ from accepted Mac64 publication')
    source = api['source-run']
    need(source.get('id') == anchor['sourceRun'] and source.get('run_attempt') == anchor['sourceAttempt']
         and source.get('head_sha') == anchor['source'] and source.get('head_branch') == p.MAC['sourceBranch']
         and source.get('path') == p.MAC['sourceWorkflow'] and source.get('event') in ('push', 'workflow_dispatch')
         and source.get('repository', {}).get('full_name') == p.SOURCE_REPO
         and source.get('head_repository', {}).get('full_name') == p.SOURCE_REPO
         and source.get('status') == 'completed' and source.get('conclusion') == 'success',
         'Exact complete final Mac64 source API differs')
    source_jobs = api['source-jobs']
    need(source_jobs.get('total_count') == len(source_jobs.get('jobs', [])) == 3
         and len({item['id'] for item in source_jobs['jobs']}) == 3, 'All original Mac source jobs required')
    for job in source_jobs['jobs']:
        need(job['run_id'] == source['id'] and job['run_attempt'] == source['run_attempt']
             and job['head_sha'] == source['head_sha'] and job['status'] == 'completed' and job['conclusion'] == 'success',
             'Mac source job did not succeed')
    run = api['publisher-run']
    pub = anchor['publication']
    need(run.get('id') == pub['run'] and run.get('run_attempt') == pub['attempt']
         and run.get('head_sha') == anchor['publisher'] and run.get('head_branch') == p.MAC['branch']
         and run.get('path') == p.MAC['workflow'] and run.get('event') in ('push', 'workflow_dispatch')
         and run.get('repository', {}).get('full_name') == p.RELEASE_REPO
         and run.get('head_repository', {}).get('full_name') == p.RELEASE_REPO
         and run.get('status') == 'completed' and run.get('conclusion') == 'success',
         'Whole exact final Mac64 publisher API differs')
    rows = api['publisher-jobs']
    need(rows.get('total_count') == len(rows.get('jobs', [])) == 5, 'All five Mac publisher jobs required')
    jobs = {item['name']: item for item in rows['jobs']}
    need(set(jobs) == set(pub['jobs']), 'Mac publisher job set differs')
    for name, expected_job in pub['jobs'].items():
        job = jobs[name]
        need(job['id'] == expected_job['id'] and job['labels'] == [expected_job['runner']]
             and job['run_id'] == run['id'] and job['run_attempt'] == run['run_attempt']
             and job['head_sha'] == run['head_sha'] and job['status'] == 'completed' and job['conclusion'] == 'success',
             'Exact Mac publisher job differs: ' + name)
    need(jobs['publish']['completed_at'] <= jobs['website']['started_at'], 'Mac website did not follow publication')
    rows = api['publisher-artifacts']
    need(rows.get('total_count') == len(rows.get('artifacts', [])) == 4, 'Complete Mac publisher artifact list required')
    artifacts = {item['id']: item for item in rows['artifacts']}
    for purpose, item in pub['artifacts'].items():
        archive = directory / (purpose + '.zip')
        need(archive.is_file() and not archive.is_symlink() and archive.stat().st_nlink == 1,
             'Recovered Mac ZIP must remain an ordinary single-link file')
        no_links(directory / purpose)
        need(p.identity(archive) == {key: item[key] for key in ('size', 'sha256')}, 'Whole recovered Mac archive differs')
        with zipfile.ZipFile(archive) as bundle:
            need(all(value.orig_filename == value.filename for value in bundle.infolist()), 'Noncanonical Mac member name')
        need(h.inventory(p, archive) == item['members'], 'Recovered Mac member map differs')
        p.verify_artifact_record(artifacts[item['id']], item, run, jobs[item['job']])
        p.verify_member_tree(directory / purpose, item['members'])
    raw = api['current-feed'].encode('utf-8')
    need(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == anchor['feedBlob'],
         'Fresh canonical Mac feed bytes differ')
    feed = json.loads(raw)
    snapshot = p.release_snapshot(p.MAC['tag'], anchor['publisher'])
    need(snapshot['id'] == anchor['releaseId'] and snapshot['target_commitish'] == anchor['publisher']
         and snapshot['prerelease'] is True and snapshot['published_at'] == feed.get('publishedAt')
         and p.json_sha(snapshot) == anchor['releaseSnapshotSHA256'], 'Fresh immutable Mac release snapshot differs')
    receipts = p.validate_mac_receipts(anchor, directory, snapshot, feed)
    return anchor, {'anchor': anchor, 'releaseSnapshot': snapshot, 'feed': feed, 'receipts': receipts,
                    'validationPhase': 'local-source-acceptance-of-published-mac-evidence',
                    'currentPublicPackageBytesRechecked': False}


def run(args):
    started = time.monotonic()
    self_bytes = Path(__file__).read_bytes()
    helper_file = Path(__file__).with_name('mouse664-windows-source-review.py')
    publisher_root, source_tree, downloads, mac = (path.resolve() for path in
                                                 (args.publisher, args.source_tree, args.downloads, args.macos))
    need(helper_file.is_file() and not helper_file.is_symlink() and helper_file.stat().st_nlink == 1,
         'Ordinary reviewed helper required before import')
    helper_bytes = helper_file.read_bytes()
    need(hashlib.sha256(helper_bytes).hexdigest() == REVIEW_HELPER_SHA256,
         'Exact reviewed helper bytes differ before import')
    original_reader_bytes = {}
    for relative, expected_sha in FROZEN_FILES.items():
        path = publisher_root / relative
        need(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
             'Ordinary frozen publisher file required: ' + relative)
        raw = path.read_bytes()
        need(hashlib.sha256(raw).hexdigest() == expected_sha,
             'Exact independently pinned frozen publisher bytes differ before import: ' + relative)
        original_reader_bytes[relative] = raw
    h = module(helper_file, 'local_windows64_review_primitives', helper_bytes)
    need(h.READER_COMMIT == READER_COMMIT, 'Reviewed helper references a different frozen publisher')
    p = module(publisher_root / 'tools/mouse664-windows-publish.py', 'exact_windows64_local_publisher',
               original_reader_bytes['tools/mouse664-windows-publish.py'])
    template = p.read(publisher_root / p.PIN_PATH)
    need(template.get('template') is True and template.get('readiness') == 'NOT_READY',
         'Repository Windows publisher pin must remain NOT_READY')
    need(args.api.is_file() and not args.api.is_symlink() and args.api.stat().st_nlink == 1
         and args.api.stat().st_size <= 32 * 1024**2, 'Bounded ordinary independently captured API capsule required')
    api_bytes = args.api.read_bytes()
    api_identity = {'size': len(api_bytes), 'sha256': hashlib.sha256(api_bytes).hexdigest()}
    api_snapshot = args.output / 'api-capsule.json'
    api_snapshot.write_bytes(api_bytes)
    data = p.read(api_snapshot)
    need(set(data) == {'schema', 'source', 'run', 'attempt', 'readAtUTC', 'runRecord', 'jobsRecord',
                      'artifactsRecord', 'workflowText', 'mac', 'registry'}
         and data['schema'] == 1, 'Closed independently fetched API capsule required')
    spec = {key: data[key] for key in ('schema', 'source', 'run', 'attempt')}
    need(p.exact_sha(spec['source'], 40) and all(type(spec[key]) is int and spec[key] > 0 for key in ('run', 'attempt')),
         'Exact reviewed source SHA/run/attempt required')
    workflow_bytes = data['workflowText'].encode('utf-8')
    # The connector exposes decoded immutable Contents text. Restore only the
    # normal REST wire encoding; all source lifecycle/raw validation is unchanged.
    workflow_response = {'type': 'file', 'encoding': 'base64', 'content': base64.b64encode(workflow_bytes).decode('ascii')}
    base = f'repos/{p.SOURCE_REPO}/actions'
    responses = {
        f'{base}/runs/{spec["run"]}/attempts/{spec["attempt"]}': data['runRecord'],
        f'{base}/runs/{spec["run"]}/attempts/{spec["attempt"]}/jobs?per_page=100': data['jobsRecord'],
        f'{base}/runs/{spec["run"]}/artifacts?per_page=100': data['artifactsRecord'],
        f'repos/{p.SOURCE_REPO}/contents/{p.SOURCE_WORKFLOW}?ref={spec["source"]}': workflow_response,
        f'repos/{p.RELEASE_REPO}/releases/tags/{p.MAC["tag"]}': data['mac']['release'],
        f'repos/{p.RELEASE_REPO}/git/ref/tags/{p.MAC["tag"]}': data['mac']['tag'],
    }
    for row in data['jobsRecord'].get('jobs', []):
        responses[f'{base}/jobs/{row["id"]}'] = row
    for row in data['artifactsRecord'].get('artifacts', []):
        responses[f'{base}/artifacts/{row["id"]}'] = row
    def api(endpoint, method='GET', data=None, missing=False):
        need(method == 'GET' and data is None and endpoint in responses, 'Uncaptured or mutating API call refused')
        return copy.deepcopy(responses[endpoint])
    p.api = api
    print('LOCAL_SOURCE_ACCEPTANCE_STAGE whole-source-api', flush=True)
    api_records, jobs, artifacts, workflow_sha = h.collect_source_api(p, spec, source_tree)
    h.clean_tracked(source_tree, spec['source'])
    prepared = downloads / 'prepared'
    need(prepared.is_dir() and not prepared.is_symlink(), 'Canonical already-extracted prepared tree required')
    no_links(prepared)
    print('LOCAL_SOURCE_ACCEPTANCE_STAGE full-zip-member-and-extracted-byte-check', flush=True)
    for purpose, item in artifacts.items():
        archive = downloads / (purpose + '.zip')
        need(archive.is_file() and not archive.is_symlink() and archive.stat().st_nlink == 1
             and p.identity(archive) == {key: item[key] for key in ('size', 'sha256')},
             'Whole source ZIP identity differs: ' + purpose)
        with zipfile.ZipFile(archive) as bundle:
            need(all(member.orig_filename == member.filename for member in bundle.infolist()), 'Noncanonical source ZIP member')
        item['members'] = h.inventory(p, archive)
        need(p.read(downloads / (purpose + '-pin.json')) == item, 'Independent full map differs from downloader pin: ' + purpose)
        destination = prepared / 'candidates/windows' if purpose == 'windows-candidate' else prepared / 'proofs' / purpose
        no_links(destination)
        p.verify_member_tree(destination, item['members'])
    print('LOCAL_SOURCE_ACCEPTANCE_STAGE accepted-mac-archive-and-current-api', flush=True)
    anchor, verified_mac = verify_mac(p, h, mac, data['mac'], data['registry'])
    pin = copy.deepcopy(template)
    pin.update(template=False, readiness='READY', source=spec['source'], run=spec['run'], attempt=spec['attempt'],
               workflowSha256=workflow_sha, jobs=jobs, artifacts=artifacts,
               files={'windows': copy.deepcopy(artifacts['windows-candidate']['members'])},
               macosPublished=anchor, protectedFeeds=copy.deepcopy(h.PROTECTED))
    p.validate_previous_registry(data['registry'], pin)
    p.verify_checkout(source_tree, pin)
    internal_pin = prepared / 'reviewed-pin.json'
    need(not internal_pin.exists(), 'Review candidate already exists; do not silently replace an earlier review')
    p.write(internal_pin, pin)
    need(p.configure(internal_pin) == pin, 'Frozen publication pin validator refused source candidate')
    anchor_output = prepared / 'macos-anchor'
    need(not anchor_output.exists(), 'Canonical source tree already contains a Mac review envelope')
    anchor_output.mkdir()
    for purpose, item in anchor['publication']['artifacts'].items():
        shutil.copytree(mac / purpose, anchor_output / purpose)
        p.verify_member_tree(anchor_output / purpose, item['members'])
    p.write(anchor_output / 'verified-macos.json', verified_mac)
    provenance = p.source_provenance(pin)
    print('LOCAL_SOURCE_ACCEPTANCE_STAGE unchanged-frozen-readers', flush=True)
    verified = p.verify_prepared(prepared, source_tree, pin)
    print('LOCAL_SOURCE_ACCEPTANCE_STAGE final-byte-and-checkout-immutability', flush=True)
    p.verify_source_archives(prepared, pin)
    no_links(prepared)
    h.clean_tracked(source_tree, spec['source'])
    for relative, original in original_reader_bytes.items():
        need((publisher_root / relative).read_bytes() == original, 'Frozen publisher/template changed during review')
    need(p.read(publisher_root / p.PIN_PATH) == template and template['readiness'] == 'NOT_READY',
         'Repository pin was changed before acceptance completed')
    need(p.configure(internal_pin) == pin, 'Internal reviewed candidate changed')
    need(args.api.read_bytes() == api_bytes and api_snapshot.read_bytes() == api_bytes,
         'The independently captured API bytes changed during review')
    need(helper_file.read_bytes() == helper_bytes and Path(__file__).read_bytes() == self_bytes,
         'Reviewed local/helper implementation changed during execution')
    result = {
        'pass': True, 'source': spec['source'], 'run': spec['run'], 'attempt': spec['attempt'],
        'workflowSha256': workflow_sha, 'verified': verified,
        'originalEvidenceUnmodified': True, 'repositoryPinRemainedNotReady': True,
        'physicalUserDeviceVerified': False, 'readerCommit': h.READER_COMMIT,
        'reviewExecution': {'kind': 'local-independent-read-only',
                            'helper': {'size': len(self_bytes), 'sha256': hashlib.sha256(self_bytes).hexdigest()},
                            'apiCapsule': api_identity, 'apiReadAtUTC': data['readAtUTC']},
        'sourceJobsVerified': 4, 'sourceArchivesVerified': 5,
        'sourceArchiveMemberCounts': {name: len(item['members']) for name, item in artifacts.items()},
        'currentMacPublicPackageBytesRechecked': False,
        'elapsedSeconds': round(time.monotonic() - started, 3),
    }
    p.write(args.output / 'accepted-pin.json', pin)
    p.write(args.output / 'accepted-source.json', result)
    p.write(args.output / 'source-provenance.json', provenance)
    p.write(args.output / 'api-final.json', api_records)
    p.write(args.output / 'review-status.json', {'pass': True, 'readiness': 'READY_CANDIDATE_FOR_REVIEW',
                                              'repositoryPublisherPin': 'NOT_READY', 'source': spec,
                                              'publicationTriggered': False})
    print(json.dumps({'pass': True, 'source': spec['source'], 'run': spec['run'],
                      'attempt': spec['attempt'], 'output': str(args.output),
                      'acceptedPin': p.identity(args.output / 'accepted-pin.json')}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('publisher', 'source-tree', 'downloads', 'macos', 'api', 'output'):
        parser.add_argument('--' + key, type=Path, required=True)
    args = parser.parse_args()
    args.output = args.output.resolve()
    protected = [path.resolve() for path in (args.publisher, args.source_tree, args.downloads, args.macos, args.api)]
    need(all(args.output != path and args.output not in path.parents and path not in args.output.parents
             for path in protected), 'Review output overlaps protected source/evidence/API paths')
    need(not args.output.exists(), 'Independent source review output must be new')
    args.output.mkdir(parents=True)
    try:
        run(args)
    except Exception as error:
        for filename in ('accepted-pin.json', 'accepted-source.json'):
            path = args.output / filename
            if path.exists():
                path.unlink()
        status = {'pass': False, 'readiness': 'NOT_READY', 'sourceAccepted': False,
                  'publicationTriggered': False, 'errorType': type(error).__name__, 'error': str(error)[-2000:]}
        (args.output / 'review-status.json').write_text(json.dumps(status, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        raise


if __name__ == '__main__':
    main()
