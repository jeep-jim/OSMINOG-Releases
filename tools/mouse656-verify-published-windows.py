#!/usr/bin/env python3
"""Read-only public delivery verification for one already published Windows release."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys

REPO = 'jeep-jim/OSMINOG-Releases'
REPO_ID = 1352249842
BRANCH = 'mouse/verify56-windows-public'
WORKFLOW = '.github/workflows/verify-mouse656-windows-public.yml'
PUBLISHER = '4a2124bff14e0545bd1dd94a50027cc014919a80'
PUBLICATION = {'publisher': PUBLISHER, 'run': 46934390137, 'attempt': 1, 'job': 143661499092,
               'artifact': {'id': 15639926420, 'name': 'mouse56-publication-1', 'size': 321505,
                            'sha256': '68fe1aae4b8d240aaa51813863f33c6fe0de5522e1878f7d2b8585a484b8f44b'},
               'receiptSHA256': 'db019e411ddf1b1a29e5c5d893fc06e1fdd43c5e6cb3a0b556e44ea2836c03fa'}
VERIFIER_FILES = {
    'tools/mouse656-desktop-site.py': {'size': 14638, 'sha256': 'cc42bdcc051ec77299b06bb36d870aab58cebadea86b566072236129120bd6bb'},
    'tools/mouse656-desktop-publish.py': {'size': 66072, 'sha256': 'f320b29d857456bea82d047c1547fbd7b6b5e7f134d3a8a65922bf01400ea6c0'},
}
SOURCE_PIN = {'size': 5361, 'sha256': 'c08e17d6b6bb92e51b755247380a51d30bca584b11a87e333d3368ca9f9a452a'}
ORIGINAL_JOBS = {
    'preflight': (143651883771, 'ubuntu-24.04', 'success'),
    'prepare': (143651986198, 'ubuntu-24.04', 'success'),
    'fresh-windows': (143653222100, 'windows-latest', 'success'),
    'fresh-macos': (143653224228, 'macos-26', 'skipped'),
    'publish': (143661499092, 'ubuntu-24.04', 'success'),
    'website': (143671648485, 'ubuntu-24.04', 'failure'),
}
# Preserve the observed skipped Mac row, including its one-second timestamp inversion.
# The original website job actually failed; it must never be relabelled as skipped/success.
SKIPPED_TIMES = {
    'fresh-macos': ('2026-12-02T17:50:05Z', '2026-12-02T17:50:05Z', '2026-12-02T17:50:04Z'),
}


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), 'Expected ordinary verifier/evidence file')
    with path.open('rb') as stream:
        return {'size': path.stat().st_size, 'sha256': hashlib.file_digest(stream, 'sha256').hexdigest()}


def stamp(value):
    need(isinstance(value, str), 'Missing job/run timestamp')
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    need(parsed.tzinfo is not None, 'Timestamp must include timezone')
    return parsed


def api(endpoint, method='GET', data=None, missing=False):
    need(method == 'GET' and data is None and not missing and endpoint.startswith('repos/' + REPO + '/'),
         'Recovery permits only explicit read-only repository GETs')
    result = subprocess.run(['gh', 'api', endpoint, '--method', 'GET'], capture_output=True, text=True, timeout=90)
    need(result.returncode == 0, 'Read-only GitHub request failed: ' + endpoint + ': ' + result.stderr[-1000:])
    return json.loads(result.stdout)


def validate_run(run, sha, run_id, attempt, branch, workflow, status, conclusion=None):
    need(run.get('id') == run_id and run.get('run_attempt') == attempt and run.get('head_sha') == sha
         and run.get('head_branch') == branch and run.get('path') == workflow and run.get('event') == 'push'
         and run.get('status') == status and run.get('conclusion') == conclusion,
         'Exact publication/verification run identity or state differs')
    for key in ('repository', 'head_repository'):
        need(run.get(key, {}).get('id') == REPO_ID and run[key].get('full_name') == REPO,
             'Run repository identity differs')
    validate_run_times(run)


def validate_run_times(run):
    created, started, updated = (stamp(run.get(key)) for key in ('created_at', 'run_started_at', 'updated_at'))
    # Actual run46933545196 records started17:30:27Z, created17:30:28Z.
    # Allow only that observed one-second metadata skew; preserve raw values.
    need(created <= started + timedelta(seconds=1) and max(created, started) <= updated
         <= datetime.now(timezone.utc), 'Run timestamps differ')


def validate_original_jobs(listing, run):
    rows = listing.get('jobs', [])
    need(listing.get('total_count') == len(rows) == 6 and {row.get('name') for row in rows} == set(ORIGINAL_JOBS),
         'Complete exact original six-job listing required')
    ids = [row.get('id') for row in rows]
    need(all(type(value) is int and value > 0 for value in ids) and len(set(ids)) == 6, 'Unique original job IDs required')
    jobs = {}
    for row in rows:
        name = row['name']
        job_id, label, conclusion = ORIGINAL_JOBS[name]
        need(row['id'] == job_id and row.get('run_id') == PUBLICATION['run']
             and row.get('run_attempt') == 1 and row.get('head_sha') == PUBLISHER
             and row.get('status') == 'completed' and row.get('conclusion') == conclusion
             and row.get('labels') == [label], 'Original publication job identity differs: ' + name)
        times = tuple(row.get(key) for key in ('created_at', 'started_at', 'completed_at'))
        parsed = [stamp(value) for value in times]
        if conclusion == 'skipped':
            need(times == SKIPPED_TIMES[name] and row.get('runner_id') is None,
                 'Original skipped job was not the exact observed unexecuted row')
        else:
            need(stamp(run['created_at']) <= parsed[0] <= parsed[1] <= parsed[2] <= stamp(run['updated_at'])
                 and type(row.get('runner_id')) is int and row['runner_id'] > 0,
                 'Original executed job timestamps/runner differ: ' + name)
        jobs[name] = row
    return jobs


def verification_execution():
    sha, run_id, attempt = (os.environ.get(key, '') for key in ('GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'))
    need(os.environ.get('GITHUB_REPOSITORY') == REPO and os.environ.get('GITHUB_REF') == 'refs/heads/' + BRANCH
         and os.environ.get('GITHUB_WORKFLOW_REF') == REPO + '/' + WORKFLOW + '@refs/heads/' + BRANCH
         and os.environ.get('GITHUB_EVENT_NAME') == 'push' and os.environ.get('GITHUB_JOB') == 'website'
         and re.fullmatch('[a-f0-9]{40}', sha) and sha != PUBLISHER
         and re.fullmatch('[1-9][0-9]*', run_id) and attempt == '1', 'Unexpected recovery execution context')
    run_id, attempt = int(run_id), int(attempt)
    base = f'repos/{REPO}/actions/runs/{run_id}/attempts/{attempt}'
    run = api(base)
    validate_run(run, sha, run_id, attempt, BRANCH, WORKFLOW, 'in_progress')
    listing = api(base + '/jobs?per_page=100')
    rows = listing.get('jobs', [])
    need(listing.get('total_count') == len(rows) == 1, 'Only the single read-only website job is expected')
    job = rows[0]
    need(type(job.get('id')) is int and job['id'] > 0 and job.get('name') == 'website'
         and job.get('run_id') == run_id and job.get('run_attempt') == attempt and job.get('head_sha') == sha
         and job.get('status') == 'in_progress' and job.get('conclusion') is None
         and job.get('labels') == ['ubuntu-24.04'] and type(job.get('runner_id')) is int and job['runner_id'] > 0
         and stamp(run['created_at']) <= stamp(job['created_at']) <= stamp(job['started_at']) <= datetime.now(timezone.utc),
         'Actual recovery website job identity differs')
    return {'repository': REPO, 'sha': sha, 'run': run_id, 'attempt': attempt, 'job': job['id'],
            'workflow': WORKFLOW, 'branch': BRANCH}


def load_verifiers(tree):
    for path, expected in VERIFIER_FILES.items():
        need(identity(tree / path) == expected, 'Original verifier bytes changed: ' + path)
    need(identity(tree / 'tools/mouse656-desktop-pin.json') == SOURCE_PIN, 'Original Windows source pin changed')
    head = subprocess.check_output(['git', '-C', str(tree), 'rev-parse', 'HEAD'], text=True).strip()
    need(head == PUBLISHER, 'Original publisher checkout is not4a')
    spec = importlib.util.spec_from_file_location('original_mouse56_site', tree / 'tools/mouse656-desktop-site.py')
    site = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(site)
    site.publisher.api = api
    return site, site.publisher


def validate_publication_artifact(item, run, jobs, publisher):
    publisher.verify_artifact_record(item, PUBLICATION['artifact'], run, jobs['publish'])


def verify_public_state(receipt, publisher):
    need(publisher.registry_state() == receipt['registryAfter'], 'Published registry changed before/during recovery')
    tag = publisher.KINDS['windows']['tag']
    snapshot = publisher.release_snapshot(tag, PUBLISHER)
    prior = receipt['releases']['windows']
    fields = ('id', 'tag_name', 'target_commitish', 'name', 'body', 'draft', 'prerelease', 'published_at')
    asset_fields = ('id', 'name', 'size', 'digest', 'state', 'browser_download_url', 'created_at', 'updated_at')
    expected = {**{key: prior['release'].get(key) for key in fields}, 'tagObject': prior['tagObject'],
                'assets': sorted([{key: item.get(key) for key in asset_fields} for item in prior['release']['assets']],
                                 key=lambda item: item['name'])}
    need(snapshot == expected and snapshot['id'] == 466708374, 'Published Windows release/tag/assets changed')
    need({tag: publisher.release_snapshot(tag) for tag in publisher.PREDECESSOR_TAGS} == receipt['predecessorsBefore'],
         'Historical releases changed before/during recovery')
    mac = receipt['pin']['macosPublished']
    need(publisher.release_snapshot(publisher.KINDS['macos']['tag'], mac['publisher'])
         == receipt['publishedMac']['releaseSnapshot'], 'Already verified Mac56 release changed during Windows recovery')


def validate_windows_website_result(result, pin, publisher):
    expected = {'schema': 1, 'version': '6.0.56', 'scope': 'windows', 'publishedPlatforms': ['windows'],
                'publisher': PUBLISHER, 'publisherRun': PUBLICATION['run'], 'publisherAttempt': 1,
                'receiptSHA256': PUBLICATION['receiptSHA256']}
    need(all(result.get(key) == value and type(result.get(key)) is type(value) for key, value in expected.items()),
         'Public Windows result is not bound to the original publication')
    flags = ('pass', 'publicFeedsVerified', 'catalogVerified', 'visibleLinksVerified', 'downloadScriptVerified',
             'selectedInstallersVerified', 'metadataRecheckedAfterFullDownloads', 'otherPlatformsPreserved')
    need(all(result.get(key) is True for key in flags), 'Windows public delivery verification did not pass fully')
    installers = result.get('websiteInstallers', {})
    need(isinstance(installers, dict) and set(installers) == {'windows'}, 'Only the selected Windows installer is expected')
    name = publisher.KINDS['windows']['package']
    package = pin['files']['windows'][name]
    expected_installer = {'url': 'https://mouse.black/downloads/' + name, **package,
                          'anonymousFullGet': True, 'sameOriginNoRedirect': True, 'headVerified': True, 'rangeVerified': True}
    need(all(installers['windows'].get(key) == value and type(installers['windows'].get(key)) is type(value)
             for key, value in expected_installer.items()), 'Exact public Windows installer bytes/HEAD/range are required')


def site_command(tree, receipt, output):
    return [sys.executable, '-B', str(tree / 'tools/mouse656-desktop-site.py'),
            '--receipt', str(receipt), '--output', str(output), '--publisher', PUBLISHER,
            '--run', str(PUBLICATION['run']), '--attempt', str(PUBLICATION['attempt'])]


def verify(tree, output):
    tree, output = Path(tree).resolve(), Path(output).resolve()
    need(not output.exists(), 'Recovery output already exists')
    output.mkdir(parents=True)
    website = output / 'website'
    bridge = {'schema': 1, 'purpose': 'mouse56-windows-public-verification', 'pass': False,
              'publication': PUBLICATION, 'verification': None, 'publicDownloadsSHA256': None,
              'verifierFiles': VERIFIER_FILES}
    try:
        site, publisher = load_verifiers(tree)
        execution = verification_execution()
        bridge['verification'] = execution
        base = f'repos/{REPO}/actions'
        run = api(f'{base}/runs/{PUBLICATION["run"]}/attempts/1')
        validate_run(run, PUBLISHER, PUBLICATION['run'], 1, publisher.BRANCH, publisher.WORKFLOW, 'completed', 'failure')
        jobs = validate_original_jobs(api(f'{base}/runs/{PUBLICATION["run"]}/attempts/1/jobs?per_page=100'), run)
        artifact = api(f'{base}/artifacts/{PUBLICATION["artifact"]["id"]}')
        validate_publication_artifact(artifact, run, jobs, publisher)
        archive = output / 'publication.zip'
        with archive.open('xb') as stream:
            subprocess.run(['gh', 'api', f'{base}/artifacts/{artifact["id"]}/zip', '--method', 'GET'],
                           stdout=stream, check=True, timeout=1200)
        need(identity(archive) == {key: PUBLICATION['artifact'][key] for key in ('size', 'sha256')},
             'Original publication ZIP bytes differ')
        publisher.extract(archive, output / 'publication')
        receipt_path = output / 'publication/receipt.json'
        need(identity(receipt_path) == {'size': 1188007, 'sha256': PUBLICATION['receiptSHA256']},
             'Original successful publication receipt bytes differ')
        receipt = publisher.read(receipt_path)
        site.validate_receipt(receipt, PUBLISHER, PUBLICATION['run'], 1)
        pin = publisher.configure(tree / publisher.PIN_PATH)
        need(receipt['pin'] == pin and receipt['scope'] == 'windows'
             and receipt['feedIntent']['commit'] == 'be34cb2b0cd5d5ae4c3b6c80d426eefbd24128d3'
             and receipt['feedIntent']['blobs'] == {'platforms/windows/mouse-x64/latest.json': '073bdd823fab4dc37dcac312c6b11f9859506703'},
             'Original Windows publication source/feed binding differs')
        verify_public_state(receipt, publisher)
        subprocess.run(site_command(tree, receipt_path, website), check=True, timeout=3000)
        result_path = website / 'public-downloads.json'
        result = publisher.read(result_path)
        validate_windows_website_result(result, pin, publisher)
        verify_public_state(receipt, publisher)
        need(verification_execution() == execution, 'Recovery job changed during public verification')
        for path, expected in VERIFIER_FILES.items():
            need(identity(tree / path) == expected, 'Original verifier changed during recovery')
        bridge.update({'pass': True, 'publicDownloadsSHA256': identity(result_path)['sha256']})
    except BaseException as error:
        bridge['error'] = str(error)
        raise
    finally:
        website.mkdir(parents=True, exist_ok=True)
        (website / 'verification-execution.json').write_text(json.dumps(bridge, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(bridge, indent=2))
    return bridge


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--published-tree', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    verify(args.published_tree, args.output)


if __name__ == '__main__':
    main()
