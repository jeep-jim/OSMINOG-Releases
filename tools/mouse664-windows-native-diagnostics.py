#!/usr/bin/env python3
"""Export bounded raw Source23 failure evidence; never accept or publish a source."""
import argparse
import base64
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import zipfile

RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
SOURCE_REPO = 'jeep-jim/OSMINOG'
BRANCH = 'mouse/inspect64-windows-native'
WORKFLOW = '.github/workflows/inspect-mouse664-windows-native.yml'
SPEC = 'tools/mouse664-windows-native-diagnostics.json'
PREFIX = 'mouse64-native/retained/'
FILES = (
    'mouse-637-features.json',
    'mouse-632-footer-failure.json',
    'mouse-windows-smoke-write.json',
)


def need(value, message):
    if not value:
        raise ValueError(message)


def import_helper(root):
    path = root / 'tools/mouse664-windows-source-review.py'
    spec = importlib.util.spec_from_file_location('review_primitives', path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper


def emit(helper, value):
    raw = helper.canonical(value)
    need(len(raw) <= 16 * 1024**2, 'Diagnostic payload exceeds 16 MiB')
    text = raw.decode('ascii')
    parts = [text[start:start + 4096] for start in range(0, len(text), 4096)]
    record = {'name': 'diagnostic.json', **helper.digest(raw), 'parts': len(parts),
              'encoding': 'canonical-ascii-json'}
    print('MOUSE64_DIAGNOSTIC_BEGIN ' + json.dumps(record, separators=(',', ':')), flush=True)
    for index, data in enumerate(parts):
        print('MOUSE64_DIAGNOSTIC_PART ' + json.dumps({'name': 'diagnostic.json', 'index': index, 'data': data},
              ensure_ascii=True, separators=(',', ':')), flush=True)
    print('MOUSE64_DIAGNOSTIC_END ' + json.dumps(record, separators=(',', ':')), flush=True)
    return raw, record


def run(args, helper):
    root, readers = args.root.resolve(), args.readers.resolve()
    commit, run_id, attempt = (os.environ.get(key, '') for key in
                               ('GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'))
    need(os.environ.get('GITHUB_REPOSITORY') == RELEASE_REPO
         and os.environ.get('GITHUB_REF') == 'refs/heads/' + BRANCH
         and os.environ.get('GITHUB_WORKFLOW_REF') == RELEASE_REPO + '/' + WORKFLOW + '@refs/heads/' + BRANCH
         and os.environ.get('GITHUB_EVENT_NAME') in ('push', 'workflow_dispatch')
         and re.fullmatch('[a-f0-9]{40}', commit)
         and re.fullmatch('[1-9][0-9]*', run_id) and re.fullmatch('[1-9][0-9]*', attempt),
         'Unexpected read-only diagnostic execution')
    helper.clean_tracked(root, commit)
    p = helper.import_publisher(readers)
    template = p.read(readers / p.PIN_PATH)
    need(template.get('template') is True and template.get('readiness') == 'NOT_READY',
         'Frozen publisher pin must remain NOT_READY')
    spec = helper.read_json(root / SPEC)
    need(isinstance(spec, dict) and set(spec) == {'schema', 'source', 'run', 'attempt', 'job', 'artifact', 'files'}
         and type(spec['schema']) is int and spec['schema'] == 1
         and isinstance(spec['source'], str) and re.fullmatch('[a-f0-9]{40}', spec['source'])
         and all(type(spec[key]) is int and spec[key] > 0 for key in ('run', 'attempt', 'job'))
         and spec['files'] == [PREFIX + name for name in FILES], 'Exact bounded diagnostic specification required')
    item = spec['artifact']
    need(isinstance(item, dict) and set(item) == {'id', 'name', 'size', 'sha256'}
         and type(item['id']) is int and item['id'] > 0
         and item['name'] == 'mouse64-windows-x64-verification-' + str(spec['attempt']),
         'Only the exact primary native failure artifact can be inspected')
    p.validate_file_pin({key: item[key] for key in ('size', 'sha256')})
    base = 'repos/' + SOURCE_REPO + '/actions'
    source = p.api(f'{base}/runs/{spec["run"]}/attempts/{spec["attempt"]}')
    need(source.get('id') == spec['run'] and source.get('run_attempt') == spec['attempt']
         and source.get('head_sha') == spec['source'] and source.get('head_branch') == p.SOURCE_BRANCH
         and source.get('path') == p.SOURCE_WORKFLOW and source.get('event') in ('push', 'workflow_dispatch')
         and source.get('repository', {}).get('full_name') == SOURCE_REPO
         and source.get('head_repository', {}).get('full_name') == SOURCE_REPO
         and source.get('status') == 'completed' and source.get('conclusion') == 'failure',
         'The exact failed source attempt is required; this is not an acceptance workflow')
    job = p.api(f'{base}/jobs/{spec["job"]}')
    need(job.get('id') == spec['job'] and job.get('run_id') == spec['run']
         and job.get('run_attempt') == spec['attempt'] and job.get('head_sha') == spec['source']
         and job.get('name') == p.JOB_NAMES['mouse-windows-x64']
         and job.get('labels') == [p.JOB_RUNNERS['mouse-windows-x64']]
         and job.get('status') == 'completed' and job.get('conclusion') == 'failure',
         'Exact failed primary native job binding differs')
    artifact = p.api(f'{base}/artifacts/{item["id"]}')
    p.verify_artifact_record(artifact, item, source, job)
    work = args.work.resolve()
    need(not work.exists() and work not in (root, readers, args.results), 'Fresh separate diagnostic work required')
    work.mkdir(parents=True)
    archive = work / 'source23-native.zip'
    p.download_artifact(SOURCE_REPO, item, archive)
    need(archive.stat().st_nlink == 1, 'Diagnostic ZIP must be an ordinary single-link file')
    with zipfile.ZipFile(archive) as bundle:
        need(all(member.orig_filename == member.filename for member in bundle.infolist()),
             'Noncanonical ZIP member name')
    members = helper.inventory(p, archive)
    need(set(spec['files']) <= set(members), 'A required raw diagnostic member is missing')
    exported, total = {}, 0
    with zipfile.ZipFile(archive) as bundle:
        for name in spec['files']:
            bound = 4 * 1024**2 if name.endswith('.png') else 2 * 1024**2
            need(0 < members[name]['size'] <= bound, 'Selected diagnostic member exceeds bound: '
                 + helper.canonical({'name': name, 'bound': bound, 'identity': members[name]}).decode('ascii').strip())
            raw = bundle.read(name)
            total += len(raw)
            need(total <= 8 * 1024**2 and helper.digest(raw) == members[name],
                 'Selected diagnostic bytes changed or total bound exceeded')
            value = {'identity': members[name], 'encoding': 'base64',
                     'mediaType': 'image/png' if name.endswith('.png') else
                                  'application/json' if name.endswith('.json') else 'text/plain',
                     'data': base64.b64encode(raw).decode('ascii')}
            if name.endswith('.png'):
                need(raw.startswith(b'\x89PNG\r\n\x1a\n') and len(raw) >= 24, 'Expected raw PNG member')
                value['width'] = int.from_bytes(raw[16:20], 'big')
                value['height'] = int.from_bytes(raw[20:24], 'big')
            else:
                value['text'] = raw.decode('utf-8')
            exported[name] = value
    need(p.identity(archive) == {key: item[key] for key in ('size', 'sha256')},
         'Original diagnostic ZIP changed during inspection')
    again = p.api(f'{base}/artifacts/{item["id"]}')
    p.verify_artifact_record(again, item, source, job)
    helper.clean_tracked(root, commit)
    helper.clean_tracked(readers, helper.READER_COMMIT)
    result = {
        'schema': 1, 'diagnosticOnly': True, 'sourceAccepted': False, 'readiness': 'NOT_READY',
        'publicationTriggered': False, 'repositoryPublisherPin': 'NOT_READY',
        'readOnly': True, 'physicalUserDeviceVerified': False,
        'source': spec['source'], 'sourceRun': spec['run'], 'sourceAttempt': spec['attempt'],
        'sourceConclusion': 'failure', 'sourceJob': spec['job'],
        'execution': {'repository': RELEASE_REPO, 'workflow': WORKFLOW, 'branch': BRANCH,
                      'sha': commit, 'runId': int(run_id), 'attempt': int(attempt)},
        'readerCommit': helper.READER_COMMIT, 'helper': p.identity(Path(__file__)),
        'artifact': {**item, 'members': members}, 'api': {'run': source, 'job': job, 'artifact': artifact},
        'wholeZipVerified': True, 'allMemberHashesAndCRCVerified': True,
        'selectedTotalBytes': total, 'files': exported,
    }
    raw, manifest = emit(helper, result)
    (args.results / 'diagnostic.json').write_bytes(raw)
    (args.results / 'diagnostic-manifest.json').write_bytes(helper.canonical(manifest))
    print('MOUSE64_DIAGNOSTIC_MANIFEST ' + helper.canonical(manifest).decode('ascii').rstrip('\n'), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('root', 'readers', 'work', 'results'):
        parser.add_argument('--' + key, type=Path, required=True)
    args = parser.parse_args()
    args.results = args.results.resolve()
    need(not args.results.exists(), 'Fresh diagnostic results directory required')
    args.results.mkdir(parents=True)
    helper = import_helper(args.root.resolve())
    try:
        run(args, helper)
    except Exception as error:
        for file in args.results.iterdir():
            need(file.is_file() and not file.is_symlink(), 'Unexpected diagnostic output')
            file.unlink()
        failure = {'diagnosticOnly': True, 'sourceAccepted': False, 'readiness': 'NOT_READY',
                   'publicationTriggered': False, 'errorType': type(error).__name__, 'error': str(error)[-2000:]}
        (args.results / 'diagnostic-failure.json').write_bytes(helper.canonical(failure))
        print('MOUSE64_DIAGNOSTIC_REFUSED ' + json.dumps(failure, ensure_ascii=True), flush=True)
        raise


if __name__ == '__main__':
    main()
