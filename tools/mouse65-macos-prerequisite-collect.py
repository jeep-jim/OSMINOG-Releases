#!/usr/bin/env python3
"""Collect an actual completed Mac65 publication using the frozen Windows validators."""
import argparse
import copy
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess

SOURCE_REPO = 'jeep-jim/OSMINOG'
RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
BRANCH = 'mouse/read-only-mac65-prerequisite'
WORKFLOW = '.github/workflows/mouse65-macos-prerequisite-collect.yml'
SPEC = 'tools/mouse65-macos-prerequisite-collect.json'
READER = '4691c396d7abc74b9ee35ab16c8f337509dc9376'
PUBLISHER = '8b8467450129def4ae97a74d0a8785140d309e70'

def require(value, message):
    if not value:
        raise ValueError(message)

def git(tree, *args):
    return subprocess.check_output(['git', '-C', str(tree), *args], text=True, timeout=90).strip()

def immutable(tree, commit):
    require(git(tree, 'rev-parse', 'HEAD') == commit, 'Immutable checkout commit differs')
    require(not git(tree, 'status', '--porcelain', '--untracked-files=no'), 'Immutable tracked checkout changed')

def module(tree, relative, name):
    spec = importlib.util.spec_from_file_location(name, tree / relative)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

def execution(root):
    require(os.environ.get('GITHUB_REPOSITORY') == RELEASE_REPO
            and os.environ.get('GITHUB_REF') == 'refs/heads/' + BRANCH
            and os.environ.get('GITHUB_WORKFLOW_REF') == RELEASE_REPO + '/' + WORKFLOW + '@refs/heads/' + BRANCH
            and os.environ.get('GITHUB_EVENT_NAME') == 'push', 'Unexpected prerequisite collection execution')
    sha, run, attempt = (os.environ.get(key, '') for key in ('GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'))
    require(re.fullmatch('[a-f0-9]{40}', sha) and re.fullmatch('[1-9][0-9]*', run)
            and re.fullmatch('[1-9][0-9]*', attempt), 'Exact collector execution required')
    immutable(root, sha)
    return {'repository': RELEASE_REPO, 'workflow': WORKFLOW, 'branch': BRANCH,
            'sha': sha, 'runId': int(run), 'attempt': int(attempt)}

class OriginalAPI:
    def __init__(self, directory, p, spec):
        self.directory, self.p, self.spec = directory, p, spec
        self.cache, self.records = {}, []
        directory.mkdir(parents=True, exist_ok=False)

    def name(self, endpoint):
        base, actions = 'repos/' + RELEASE_REPO, 'repos/' + RELEASE_REPO + '/actions'
        names = {
            actions + '/runs/%s/attempts/%s' % (self.spec['run'], self.spec['attempt']): 'publisher-run',
            actions + '/runs/%s/attempts/%s/jobs?per_page=100' % (self.spec['run'], self.spec['attempt']): 'publisher-jobs',
            actions + '/runs/%s/artifacts?per_page=100' % self.spec['run']: 'publisher-artifacts',
            base + '/releases/tags/' + self.p.MAC['tag']: 'release',
            base + '/git/ref/tags/' + self.p.MAC['tag']: 'tag-ref',
            base + '/git/ref/heads/main': 'main-ref',
        }
        if endpoint in names:
            return names[endpoint]
        if re.fullmatch(re.escape(base) + '/git/commits/[a-f0-9]{40}', endpoint):
            return 'main-commit'
        if re.fullmatch(re.escape(base) + '/git/trees/[a-f0-9]{40}[?]recursive=1', endpoint):
            return 'main-tree'
        if re.fullmatch(re.escape(base + '/contents/' + self.p.MAC['feed']) + '[?]ref=[a-f0-9]{40}', endpoint):
            return 'macos-feed'
        if re.fullmatch('repos/' + re.escape(SOURCE_REPO) + '/actions/runs/[1-9][0-9]*/attempts/[1-9][0-9]*', endpoint):
            return 'source-run'
        raise ValueError('Unexpected GitHub GET endpoint')

    def __call__(self, endpoint, method='GET', data=None, missing=False):
        require(method == 'GET' and data is None and missing is False, 'Only GitHub GET is permitted')
        name = self.name(endpoint)
        if endpoint in self.cache:
            return copy.deepcopy(self.cache[endpoint])
        target = self.directory / (name + '.json')
        require(not target.exists(), 'Raw API identity would overwrite a different request')
        completed = subprocess.run(['gh', 'api', '--method', 'GET', endpoint],
                                   capture_output=True, timeout=120)
        target.write_bytes(completed.stdout)
        require(completed.returncode == 0, 'Original GitHub API GET failed: ' + endpoint)
        require(0 < len(completed.stdout) <= 16 * 1024**2, 'Original API body exceeds bound')
        value = json.loads(completed.stdout)
        self.records.append({'endpoint': endpoint, 'file': target.name, **self.p.identity(target)})
        self.p.write(self.directory / 'index.json', self.records)
        self.cache[endpoint] = value
        return copy.deepcopy(value)

def collect(args, r, p, spec, context):
    require(not args.output.exists() and not args.work.exists(), 'Fresh output and work directories required')
    args.output.mkdir(parents=True)
    args.work.mkdir(parents=True)
    api = OriginalAPI(args.output / 'api', p, spec)
    p.api = api
    base = 'repos/' + RELEASE_REPO + '/actions'
    run = api(base + '/runs/%s/attempts/%s' % (spec['run'], spec['attempt']))
    require(run.get('id') == spec['run'] and run.get('run_attempt') == spec['attempt']
            and run.get('head_sha') == spec['publisher'] and run.get('head_branch') == p.MAC['branch']
            and run.get('path') == p.MAC['workflow'] and run.get('event') in ('push', 'workflow_dispatch')
            and run.get('status') == 'completed' and run.get('conclusion') == 'success'
            and run.get('repository', {}).get('full_name') == RELEASE_REPO
            and run.get('head_repository', {}).get('full_name') == RELEASE_REPO,
            'Whole successful exact Mac publication including website is required')
    jobs_body = api(base + '/runs/%s/attempts/%s/jobs?per_page=100' % (spec['run'], spec['attempt']))
    rows = jobs_body.get('jobs', [])
    require(jobs_body.get('total_count') == len(rows) == len(p.MAC_JOB_RUNNERS)
            and {row.get('name') for row in rows} == set(p.MAC_JOB_RUNNERS), 'Complete five-job publication required')
    jobs = {row['name']: row for row in rows}
    job_pins = {}
    for key, runner in p.MAC_JOB_RUNNERS.items():
        job = jobs[key]
        require(job.get('run_id') == spec['run'] and job.get('run_attempt') == spec['attempt']
                and job.get('head_sha') == spec['publisher'] and job.get('labels') == [runner]
                and job.get('status') == 'completed' and job.get('conclusion') == 'success',
                'Exact successful publication job required: ' + key)
        job_pins[key] = {'id': job['id'], 'name': key, 'runner': runner}
    require(jobs['publish']['completed_at'] <= jobs['website']['started_at'], 'Website proof must follow publication')
    artifact_body = api(base + '/runs/%s/artifacts?per_page=100' % spec['run'])
    artifacts = artifact_body.get('artifacts', [])
    require(artifact_body.get('total_count') == len(artifacts), 'Incomplete publication artifact API')
    archive_dir, evidence = args.output / 'archives', args.output / 'evidence'
    archive_dir.mkdir()
    evidence.mkdir()
    archive_pins, inventories = {}, {}
    for purpose, job_key in (('publication', 'publish'), ('website', 'website')):
        name = 'mouse65-' + purpose + '-' + str(spec['attempt'])
        job = jobs[job_key]
        matches = [row for row in artifacts if row.get('name') == name
                   and job['started_at'] <= row.get('created_at', '') <= row.get('updated_at', '') <= job['completed_at']]
        require(len(matches) == 1, 'One exact publication result archive required: ' + purpose)
        row = matches[0]
        digest = row.get('digest', '')
        require(isinstance(digest, str) and re.fullmatch('sha256:[a-f0-9]{64}', digest), 'Artifact SHA256 required')
        item = {'id': row['id'], 'name': name, 'job': job_key, 'size': row['size_in_bytes'], 'sha256': digest[7:]}
        p.validate_file_pin({key: item[key] for key in ('size', 'sha256')})
        p.verify_artifact_record(row, item, run, job)
        archive = archive_dir / (purpose + '.zip')
        p.download_artifact(RELEASE_REPO, item, archive)
        inventories[purpose] = r.inventory(p, archive)
        p.extract(archive, evidence / purpose, inventories[purpose])
        archive_pins[purpose] = item
    receipt_file = evidence / 'publication/receipt.json'
    website_file = evidence / 'website/public-downloads.json'
    receipt = p.read(receipt_file)
    state = p.registry_state()
    feed = p.read_feed(state, p.MAC['feed'])
    snapshot = p.release_snapshot(p.MAC['tag'], spec['publisher'])
    require(snapshot['target_commitish'] == spec['publisher'] and snapshot['prerelease'] is True
            and snapshot['published_at'] == feed.get('publishedAt'), 'Actual Mac release/feed publication differs')
    anchor = {
        'publisher': spec['publisher'], 'source': receipt.get('source'),
        'sourceRun': receipt.get('sourceRun'), 'sourceAttempt': receipt.get('sourceAttempt'),
        'releaseId': snapshot['id'], 'feedBlob': state['blobs'][p.MAC['feed']],
        'package': {'size': feed['size'], 'sha256': feed['digest'].removeprefix('sha256:')},
        'releaseSnapshotSHA256': p.json_sha(snapshot),
        'publicationReceiptSHA256': p.sha(receipt_file), 'websiteResultSHA256': p.sha(website_file),
        'publication': {'run': spec['run'], 'attempt': spec['attempt'], 'jobs': job_pins, 'artifacts': archive_pins},
    }
    enriched = copy.deepcopy(anchor)
    for purpose, item in enriched['publication']['artifacts'].items():
        item['members'] = inventories[purpose]
    p.validate_macos_publication_pin(enriched)
    verified = p.validate_mac_receipts(enriched, evidence, snapshot, feed)
    source_run = api('repos/' + SOURCE_REPO + '/actions/runs/%s/attempts/%s' % (anchor['sourceRun'], anchor['sourceAttempt']))
    require(source_run.get('id') == anchor['sourceRun'] and source_run.get('run_attempt') == anchor['sourceAttempt']
            and source_run.get('head_sha') == anchor['source'] and source_run.get('head_branch') == p.MAC['sourceBranch']
            and source_run.get('path') == p.MAC['sourceWorkflow'] and source_run.get('status') == 'completed'
            and source_run.get('event') in ('push', 'workflow_dispatch') and source_run.get('conclusion') == 'success'
            and source_run.get('repository', {}).get('full_name') == SOURCE_REPO
            and source_run.get('head_repository', {}).get('full_name') == SOURCE_REPO, 'Whole Mac source success required')
    value = {'schema': 1, 'version': p.VERSION, 'readiness': 'READY', 'macosPublished': anchor,
             'protectedFeeds': {path: state['blobs'][path] for path in p.PROTECTED_FEEDS}}
    provisional = args.work / 'prerequisite.json'
    provisional.write_bytes(r.canonical(value))
    require(r.check_prerequisite(provisional) == value, 'Frozen prerequisite reader differs')
    immutable(args.reader_tree, READER)
    immutable(args.publisher_tree, PUBLISHER)
    for purpose, item in archive_pins.items():
        require(p.identity(archive_dir / (purpose + '.zip')) == {key: item[key] for key in ('size', 'sha256')},
                'Original result archive changed')
    p.write(args.output / 'release-snapshot.json', snapshot)
    p.write(args.output / 'registry-state.json', state)
    p.write(args.output / 'archive-inventories.json', inventories)
    result = {'schema': 1, 'execution': context, 'frozenReader': READER,
              'frozenPublisher': PUBLISHER, 'publisher': spec,
              'validatedReceipts': verified, 'prerequisiteSchemaVerified': True,
              'publicationTriggered': False, 'publicProbeRerun': False, 'sourceOrPublisherRefChanged': False}
    encoded, manifest = r.emit_chunks({'mouse665-windows-macos-prerequisite.json': value,
                                       'prerequisite-collection-receipt.json': result})
    for name, raw in encoded.items():
        (args.output / name).write_bytes(raw)
    p.write(args.output / 'result-manifest.json', manifest)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'reader-tree', 'publisher-tree', 'output', 'work'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    context = execution(args.root.resolve())
    immutable(args.reader_tree, READER)
    immutable(args.publisher_tree, PUBLISHER)
    r = module(args.reader_tree, 'tools/mouse665-windows-source-review.py', 'frozen_windows_source_review')
    p = r.import_publisher(args.publisher_tree)
    spec = r.read_json(args.root / SPEC)
    require(isinstance(spec, dict) and set(spec) == {'schema', 'publisher', 'run', 'attempt'}
            and type(spec['schema']) is int and spec['schema'] == 1 and p.exact_sha(spec['publisher'], 40)
            and all(type(spec[key]) is int and spec[key] > 0 for key in ('run', 'attempt')),
            'Closed exact future publisher specification required')
    collect(args, r, p, spec, context)

if __name__ == '__main__':
    main()
