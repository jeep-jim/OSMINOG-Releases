#!/usr/bin/env python3
"""Observe the exact Publisher2 release/feed after its failed public readback.

This is a one-publication, read-only continuation. The original run remains
failed and its receipt remains unchanged. No signing or publication is invoked.
"""
import argparse
import base64
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time
from types import SimpleNamespace
import zipfile


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


P = module('home57_original_publisher', 'mouse657-android-publish.py')
SITE = module('home57_original_site', 'mouse657-android-site.py')
need, read, write = P.require, P.read_json, P.write_json
PUBLIC_GET = P.public_get
REPO = P.RELEASE_REPO
BASE = 'repos/' + REPO
SOURCE = 'e41516475bbb35566db5876ce15803969668e647'
PUBLISHER = '6b0fd3f8c773a4bd39579fd2de7438795cd55125'
RUN, ATTEMPT, JOB = 47044576806, 1, 144041493018
PREFLIGHT_JOB, WEBSITE_JOB = 144041050869, 144045484858
ARTIFACT = {'id': 15690950015, 'size': 287032704,
            'sha256': 'a0dbed0a55bfa178a35dfd344ec12707a53076e464fcfd9b34403951febf76a6'}
PIN_SHA = '19a113c714e4454f2011101023abe693ad82b5244b077566e2436d48257a52a6'
RELEASE = 467312038
PARENT = 'be34cb2b0cd5d5ae4c3b6c80d426eefbd24128d3'
COMMIT = '62f1f0baa649c9f62a792128982dcc007474f5b8'
PARENT_TREE = 'adcc0a42bcab0ef362954d0ae3a9e2049d80f1bf'
COMMIT_TREE = '0f5ad9ef8743593db39469a49dbfa53ccd4ed99e'
FAILURE_STEP = 'Verify public bytes and advance only the pinned Home55 feed to Home57'
REQUIRED_STEPS = (
    'Verify source run, both native jobs, exact artifact bytes and receipts',
    'Sign the frozen unsigned APK without rebuilding it',
    'Verify the immutable public signed Home55 upgrade baseline',
    'Run reactivecircus/android-emulator-runner@v2',
    'Preserve real production Home55 browser state through the signed Home57 APK update',
)
RAW_FEED = f'https://raw.githubusercontent.com/{REPO}/main/{P.FEED}'


def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def record(path):
    return {'size': path.stat().st_size, 'sha256': P.digest(path)}


def observer_identity(environment):
    repository, source = environment.get('GITHUB_REPOSITORY'), environment.get('GITHUB_SHA', '')
    run, attempt = environment.get('GITHUB_RUN_ID', ''), environment.get('GITHUB_RUN_ATTEMPT', '')
    need(repository == REPO and re.fullmatch('[0-9a-f]{40}', source)
         and re.fullmatch('[1-9][0-9]*', run) and re.fullmatch('[1-9][0-9]*', attempt)
         and int(run) != RUN, 'Exact independent read-only CI identity required')
    return {'repository': repository, 'source': source, 'run': int(run), 'attempt': int(attempt)}


class ReadOnly:
    """Finite API allowlist; every authenticated command explicitly uses GET."""
    def __init__(self, pin, output):
        source = 'repos/' + P.SOURCE_REPO + '/actions'
        self.allowed = {
            f'{BASE}/actions/runs/{RUN}/attempts/{ATTEMPT}',
            f'{BASE}/actions/runs/{RUN}/attempts/{ATTEMPT}/jobs',
            f'{BASE}/actions/artifacts/{ARTIFACT["id"]}',
            f'{BASE}/releases/{RELEASE}', f'{BASE}/git/ref/tags/{P.TAG}',
            f'{BASE}/git/ref/heads/main',
            f'{source}/runs/{pin["run"]}/attempts/{pin["attempt"]}',
        }
        for commit, tree in ((PARENT, PARENT_TREE), (COMMIT, COMMIT_TREE)):
            self.allowed.update({f'{BASE}/git/commits/{commit}',
                                 f'{BASE}/git/trees/{tree}?recursive=1',
                                 f'{BASE}/contents/{P.FEED}?ref={commit}'})
        self.archives = {f'{BASE}/actions/artifacts/{ARTIFACT["id"]}/zip': ARTIFACT}
        for item in pin['artifacts'].values():
            self.allowed.update({f'{source}/jobs/{item["job"]}', f'{source}/artifacts/{item["id"]}'})
            self.archives[f'{source}/artifacts/{item["id"]}/zip'] = item
        self.public = {RAW_FEED, f'https://raw.githubusercontent.com/{REPO}/{COMMIT}/{P.FEED}',
                       f'https://raw.githubusercontent.com/{P.SOURCE_REPO}/{SOURCE}/{P.SOURCE_WORKFLOW}'}
        self.public.update(f'https://github.com/{REPO}/releases/download/{P.TAG}/{name}' for name in P.PAYLOAD_FILES)
        self.output, self.requests = output, []

    def api(self, endpoint, method='GET', payload=None, missing=False):
        need(method == 'GET' and payload is None and missing is False and endpoint in self.allowed,
             'Reconciliation refuses any non-allowlisted or non-GET API request')
        result = subprocess.run(['gh', 'api', endpoint, '--method', 'GET'],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        need(result.returncode == 0 and len(result.stdout) <= 16 * 1024 * 1024, 'Read-only GitHub GET failed: ' + endpoint)
        value = json.loads(result.stdout, object_pairs_hook=P.unique_json)
        self.requests.append({'method': 'GET', 'endpoint': endpoint})
        write(self.output / ('api-' + str(len(self.requests)) + '.json'), {'endpoint': endpoint, 'value': value})
        return value

    def archive(self, endpoint, destination):
        need(endpoint in self.archives and not destination.exists(), 'Only exact immutable artifact GETs are allowed')
        expected = self.archives[endpoint]
        self.requests.append({'method': 'GET', 'endpoint': endpoint})
        with destination.open('xb') as target:
            result = subprocess.run(['gh', 'api', endpoint, '--method', 'GET'], stdout=target,
                                    stderr=subprocess.PIPE, timeout=600)
        need(result.returncode == 0 and record(destination) == {key: expected[key] for key in ('size', 'sha256')},
             'Exact artifact GET bytes differ')

    def public_get(self, url, limit, target=None):
        bare, _, query = url.partition('?')
        need(bare in self.public and target is None
             and (not query or (bare == RAW_FEED and re.fullmatch(r'mouse57=[0-9]+', query))),
             'Public GET is outside the exact Android57 observation')
        info, raw = PUBLIC_GET(url, limit)
        self.requests.append({'method': 'GET', 'url': url, **info})
        return info, raw

    @contextmanager
    def publisher_reads(self):
        old_api, old_public = P.api, P.public_get
        P.api, P.public_get = self.api, self.public_get
        try:
            yield
        finally:
            P.api, P.public_get = old_api, old_public


def publisher_identity(run, jobs, artifact):
    SITE.exact_fields(run, {'id': RUN, 'run_attempt': ATTEMPT, 'head_sha': PUBLISHER,
                           'head_branch': 'mouse/publish57-android-home', 'event': 'push',
                           'path': '.github/workflows/publish-mouse657-android-home.yml',
                           'status': 'completed', 'conclusion': 'failure'}, 'Original failed publisher run differs')
    need(run['repository']['full_name'] == REPO and run['head_repository']['full_name'] == REPO,
         'Original publisher repository differs')
    need(jobs.get('total_count') == 3 and len(jobs.get('jobs', [])) == 3, 'Exact original publisher jobs required')
    by_id = {j['id']: j for j in jobs['jobs']}
    need(set(by_id) == {PREFLIGHT_JOB, JOB, WEBSITE_JOB}, 'Original publisher job identities differ')
    for identifier, name, conclusion in ((PREFLIGHT_JOB, 'preflight', 'success'), (JOB, 'signed-release', 'failure'),
                                        (WEBSITE_JOB, 'Verify public Mouse Home website delivery', 'skipped')):
        SITE.exact_fields(by_id[identifier], {'name': name, 'run_id': RUN, 'run_attempt': ATTEMPT,
                                           'head_sha': PUBLISHER, 'status': 'completed', 'conclusion': conclusion},
                          'Original publisher job status differs')
    job = by_id[JOB]
    steps = job['steps']
    need(len({s['name'] for s in steps}) == len(steps), 'Ambiguous publisher step names')
    indexed = {s['name']: s for s in steps}
    for name in REQUIRED_STEPS:
        step = indexed.get(name, {})
        need(step.get('status') == 'completed' and step.get('conclusion') == 'success'
             and step.get('number', 999) < indexed.get(FAILURE_STEP, {}).get('number', 0),
             'Signing, fresh smoke and production upgrade must precede the failed publication step')
    need([s['name'] for s in steps if s.get('conclusion') == 'failure'] == [FAILURE_STEP],
         'Only the original publication observation step may have failed')
    SITE.exact_fields(artifact, {'id': ARTIFACT['id'], 'name': 'mouse-home57-publisher-1', 'expired': False,
                                'size_in_bytes': ARTIFACT['size'], 'digest': 'sha256:' + ARTIFACT['sha256']},
                      'Original publisher artifact metadata differs')
    SITE.exact_fields(artifact.get('workflow_run'), {'id': RUN, 'head_sha': PUBLISHER,
                       'head_branch': 'mouse/publish57-android-home', 'repository_id': run['repository']['id'],
                       'head_repository_id': run['head_repository']['id']}, 'Publisher artifact run binding differs')
    need(job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'],
         'Artifact is outside the exact publisher job attempt')


def extract_exact(archive, output, expected, count):
    need(not output.exists() and record(archive) == {key: expected[key] for key in ('size', 'sha256')},
         'Immutable evidence ZIP size or SHA256 differs')
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        need(len(entries) == count and len({e.filename for e in entries}) == count
             and sum(e.file_size for e in entries) <= P.LIMIT, 'Evidence member count, duplicate or total size differs')
        files = {}
        for entry in entries:
            need(P.safe_member(entry.filename) and not entry.is_dir() and not entry.flag_bits & 1
                 and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
                 and not entry.filename.lower().endswith(('.jks', '.keystore', '.p12', '.pem', '.key')),
                 'Unsafe evidence ZIP member')
            digest, size = hashlib.sha256(), 0
            with bundle.open(entry) as source:
                for block in iter(lambda: source.read(1024 * 1024), b''):
                    size += len(block); need(size <= entry.file_size, 'Expanded evidence exceeds size')
                    digest.update(block)
            files[entry.filename] = {'size': size, 'sha256': digest.hexdigest()}
    P.extract_artifact(archive, {**expected, 'files': files}, output)
    return files


def original_receipt(folder, pin):
    receipt, intent = read(folder / 'receipt.json'), read(folder / 'feed-intent.json')
    SITE.exact_fields(receipt, {'schema': 'mouse-home57-publication/v1', 'source': SOURCE, 'publisher': PUBLISHER,
                               'published': True, 'feedAdvanced': False, 'releaseId': RELEASE}, 'Original partial receipt differs')
    need(set(receipt) == {'schema', 'source', 'publisher', 'files', 'published', 'feedAdvanced', 'releaseId', 'publicReadback'},
         'Original failed receipt was rewritten or extended')
    need(set(receipt['files']) == P.PAYLOAD_FILES and set(receipt['publicReadback']) == P.PAYLOAD_FILES,
         'Original immutable asset set differs')
    for name, expected in receipt['files'].items():
        need(record(folder / 'release' / name) == expected
             and receipt['publicReadback'][name] == {**expected, 'anonymousFullGet': True}, 'Original release asset/readback differs')
    SITE.exact_fields(intent, {'expectedParent': PARENT, 'commit': COMMIT, 'onlyChangedPath': P.FEED,
                              'previousFeed': pin['existingFeed'], 'previousFeedVerified': True}, 'Exact feed intent differs')
    need(read(folder / 'reviewed-pin.json') == pin and P.digest(folder / 'reviewed-pin.json') == PIN_SHA,
         'Original reviewed pin differs')
    return receipt, intent


def verify_raw_smoke(folder, meta):
    proof = read(folder / 'receipt.json')
    SITE.exact_fields(proof, {**meta, 'schema': 'mouse-home57-signed-native/v1', 'passed': True,
                              'physicalPhoneVerified': False, 'emulatorApi': 35}, 'Exact fresh signed smoke proof required')
    need(all(proof.get(k) is True for k in ('actualSignedApkInstalled', 'firstLaunchWelcomeVisible', 'explicitLanguageChoice',
         'welcomeNotRepeatedAfterRestart', 'nativeHomeVisible', 'topHomeVisible', 'newWindowVisible', 'processRestartVisible')),
         'Fresh signed smoke gates missing')
    upgrade = P.upgrade_helper()
    upgrade.installed((folder / 'installed-package.txt').read_text(), 657)
    for name in ('00-signed-welcome', '00b-signed-language-choice', '01-signed-home', '02-signed-rooms',
                 '03-signed-windows', '04-signed-restart'):
        raw = SITE.small_file(folder / (name + '.png'), 32 * 1024 * 1024)
        need(len(raw) > 1000 and raw.startswith(b'\x89PNG\r\n\x1a\n'), 'Fresh signed native capture missing')
        upgrade.read_tree(folder, name)
    welcome = upgrade.read_tree(folder, '00-signed-welcome')
    need(upgrade.control(welcome, 'welcome_screen') is not None and upgrade.control(welcome, 'welcome_continue') is not None,
         'Fresh production welcome controls missing')
    need(upgrade.selected(upgrade.control(upgrade.read_tree(folder, '00b-signed-language-choice'), 'welcome_language_en')),
         'Explicit fresh production language choice missing')
    for name in ('01-signed-home', '04-signed-restart'):
        tree = upgrade.read_tree(folder, name)
        P.layout_helper().reference_snapshot(tree, P.PACKAGE)
        need(upgrade.control(tree, 'welcome_screen') is None, 'Completed welcome returned after restart')
    need(upgrade.control(upgrade.read_tree(folder, '03-signed-windows'), 'new_window') is not None,
         'Production new-window UI missing')
    stopped = read(folder / 'process-stop.json')
    need(P.positive(proof.get('processIdBefore')) and P.positive(proof.get('processIdAfter'))
         and proof['processIdBefore'] != proof['processIdAfter'] and stopped.get('processBefore') == proof['processIdBefore']
         and stopped.get('forceStopSucceeded') is True and stopped.get('pidofExitCode') in (0, 1)
         and stopped.get('pidofOutput') == '', 'Fresh production process replacement proof differs')
    errors = (folder / 'runtime-errors.txt').read_text()
    need('FATAL EXCEPTION' not in errors and 'Process: ' + P.PACKAGE not in errors, 'Fresh production runtime crash evidence')


def verify_source_and_signed(reader, original, stage, pin, sdk):
    with reader.publisher_reads():
        provenance = P.provenance(pin)
    write(reader.output / 'source-provenance-current.json', provenance)
    shutil.copytree(original, stage)
    for kind, item in pin['artifacts'].items():
        archive = stage.parent / (kind + '.zip')
        reader.archive(f'repos/{P.SOURCE_REPO}/actions/artifacts/{item["id"]}/zip', archive)
        P.extract_artifact(archive, item, stage / 'input' / kind)
    meta = P.verify_signed(pin, stage, sdk)
    verify_raw_smoke(original / 'signed', meta)
    P.upgrade_helper().verify_upgrade_evidence(pin, original / 'signed/upgrade55', meta, read)
    inner = stage.parent / 'release-evidence'
    receipt = read(original / 'receipt.json')
    files = extract_exact(original / 'release/mouse-home57-evidence.zip', inner,
                          receipt['files']['mouse-home57-evidence.zip'], 397)
    expected = {'reviewed-pin.json', 'source-provenance.json', 'source-provenance-final.json',
                'unsigned-entry-sha256.json', 'public-services.json'}
    expected.update('input/native/' + name for name in pin['artifacts']['native']['files'])
    expected.update('source/' + name for name in ('build.json', 'badging.txt', 'SHA256SUMS.txt'))
    expected.update(path.relative_to(original).as_posix() for path in (original / 'signed').rglob('*') if path.is_file())
    need(set(files) == expected, 'Public evidence bundle exact members differ')
    for name in expected:
        source = (stage / 'input/unsigned' / name[7:]) if name.startswith('source/') else stage / name
        if source.is_file():
            need(record(inner / name) == record(source), 'Shared original/public/source evidence differs: ' + name)
    need(read(inner / 'unsigned-entry-sha256.json') == P.apk_entries(stage / 'input/unsigned' / P.UNSIGNED),
         'Public unsigned-entry ledger differs from actual pinned source APK')
    P.verify_members(inner / 'input/native', pin['artifacts']['native']['files'])
    P.validate_native(pin, inner / 'input/native')
    P.validate_build(pin, inner / 'source')
    return meta


def observe_feed(reader, pin, intent):
    need(reader.api(f'{BASE}/git/ref/heads/main')['object']['sha'] == COMMIT, 'Current main differs from exact feed commit')
    parent, commit = (reader.api(f'{BASE}/git/commits/{sha}') for sha in (PARENT, COMMIT))
    need(parent['sha'] == PARENT and commit['sha'] == COMMIT
         and [p['sha'] for p in commit['parents']] == [PARENT], 'Feed commit parent differs')
    need(parent['tree']['sha'] == PARENT_TREE and commit['tree']['sha'] == COMMIT_TREE,
         'Pinned commit-to-tree binding differs')
    old_tree, new_tree = (reader.api(f'{BASE}/git/trees/{sha}?recursive=1') for sha in (PARENT_TREE, COMMIT_TREE))
    need(old_tree['sha'] == parent['tree']['sha'] and new_tree['sha'] == commit['tree']['sha'], 'Feed commit tree identity differs')
    before, after = P.leaf_map(old_tree), P.leaf_map(new_tree)
    with reader.publisher_reads():
        P.require_existing_feed(pin, PARENT, before)
    need({k: v for k, v in before.items() if k != P.FEED} == {k: v for k, v in after.items() if k != P.FEED},
         'Unrelated release tree leaves changed')
    raw = (json.dumps(intent['feed'], ensure_ascii=False, indent=2) + '\n').encode()
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\x00' + raw).hexdigest()
    need(after.get(P.FEED) == ('100644', 'blob', blob), 'Exact candidate Android feed blob differs')
    item = reader.api(f'{BASE}/contents/{P.FEED}?ref={COMMIT}')
    SITE.exact_fields(item, {'type': 'file', 'path': P.FEED, 'sha': blob, 'size': len(raw), 'encoding': 'base64'},
                      'Current committed feed metadata differs')
    need(base64.b64decode(''.join(item['content'].split()), validate=True) == raw, 'Committed feed bytes differ')
    for url in (f'https://raw.githubusercontent.com/{REPO}/{COMMIT}/{P.FEED}', RAW_FEED + '?mouse57=' + str(time.time_ns())):
        observed, data = reader.public_get(url, 65536)
        need(data == raw and observed == {**SITE.byte_record(raw), 'anonymousFullGet': True}, 'Public feed bytes differ')
    need(reader.api(f'{BASE}/git/ref/heads/main')['object']['sha'] == COMMIT, 'Main changed during observation')
    (reader.output / 'observed-feed.json').write_bytes(raw)
    return {**intent, 'allOtherLeavesPreserved': True, 'publicReadback': observed}, raw


def observed_receipt(receipt, channel, source_record, observer):
    return {**receipt, 'feedAdvanced': True, 'channel': channel,
                   'reconciliation': {'schema': 'mouse-home57-read-only-observation/v1', 'observedAt': now(),
                                      'originalRun': RUN, 'originalAttempt': ATTEMPT, 'originalConclusion': 'failure',
                                      'originalPublisher': PUBLISHER, 'originalArtifact': ARTIFACT,
                                      'originalReceipt': source_record, 'originalFeedAdvanced': False,
                                      'observer': observer,
                                      'publicationOperations': 0, 'readOnly': True}}


def context_stage(original, stage, observation):
    stage.mkdir()
    for name in ('reviewed-pin.json', 'release/verification.json', 'release/SHA256SUMS.txt'):
        target = stage / name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original / name, target)
    write(stage / 'receipt.json', observation)


def stage_observation(original, output, observation, source_record):
    original_raw = (original / 'receipt.json').read_bytes()
    need(record(original / 'receipt.json') == source_record, 'Original publisher receipt changed')
    stage = output / 'site-input'
    context_stage(original, stage, observation)
    (output / 'original-publisher-receipt.json').write_bytes(original_raw)
    write(output / 'reconciled-publication-observation.json', observation)
    need((original / 'receipt.json').read_bytes() == original_raw and record(original / 'receipt.json') == source_record,
         'Original publisher receipt changed')
    return stage


def reconcile(args, reader, pin, report):
    run = reader.api(f'{BASE}/actions/runs/{RUN}/attempts/{ATTEMPT}')
    jobs = reader.api(f'{BASE}/actions/runs/{RUN}/attempts/{ATTEMPT}/jobs')
    artifact = reader.api(f'{BASE}/actions/artifacts/{ARTIFACT["id"]}')
    publisher_identity(run, jobs, artifact)
    archive = args.archive or args.output / 'publisher.zip'
    if args.archive is None:
        reader.archive(f'{BASE}/actions/artifacts/{ARTIFACT["id"]}/zip', archive)
    original = args.output / 'original'
    members = extract_exact(archive, original, ARTIFACT, 175)
    write(args.output / 'original-artifact-members.json', members)
    receipt, intent = original_receipt(original, pin)
    source_record = record(original / 'receipt.json')
    shutil.copyfile(original / 'receipt.json', args.output / 'original-publisher-receipt.json')
    report['stage'] = 'fresh source, actual signed payload and raw native proofs'
    verify_source_and_signed(reader, original, args.output / 'verification-stage', pin, args.sdk)
    report['stage'] = 'immutable release and exact isolated feed observation'
    release = reader.api(f'{BASE}/releases/{RELEASE}')
    tag = reader.api(f'{BASE}/git/ref/tags/{P.TAG}')
    channel, raw = observe_feed(reader, pin, intent)
    # Reuse the unchanged site's complete identity/checksum/verification readers.
    observation = observed_receipt(receipt, channel, source_record, report['observer'])
    candidate = args.output / 'context-input'
    context_stage(original, candidate, observation)
    checked = args.output / 'context-check'; checked.mkdir()
    context_args = SimpleNamespace(input=candidate, output=checked, publisher_source=PUBLISHER,
                                   publisher_run=RUN, publisher_attempt=ATTEMPT)
    context = SITE.load_context(context_args, pin)
    SITE.verify_public_identity(context, raw, release, tag)
    for asset in release['assets']:
        expected = receipt['files'][asset['name']]
        observed, _ = reader.public_get(asset['browser_download_url'], expected['size'])
        need(observed == {**expected, 'anonymousFullGet': True}, 'Current anonymous full asset readback differs')
    need(reader.api(f'{BASE}/git/ref/heads/main')['object']['sha'] == COMMIT, 'Main changed during public asset reads')
    P.verify_members(original, members)
    stage = stage_observation(original, args.output, observation, source_record)
    report.update(passed=True, stage='complete', originalPublisherConclusion='failure', originalReceipt=source_record,
                  originalArtifact={**ARTIFACT, 'members': 175}, source=SOURCE, publisher=PUBLISHER,
                  feedCommit=COMMIT, expectedParent=PARENT, allOtherLeavesPreserved=True,
                  actualSignedPayloadReverified=True, actualProductionUpgradeRawProofReverified=True,
                  publicationOperations=0, websiteVerified=False,
                  stagedObservation=record(stage / 'receipt.json'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pin', type=Path, default=Path(__file__).with_name('mouse657-android-pin.json'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--sdk', type=Path, default=Path(os.environ.get('ANDROID_HOME', '/missing-android-sdk')))
    args = parser.parse_args()
    need(not args.output.exists(), 'Fresh reconciliation output directory required')
    need(P.digest(args.pin) == PIN_SHA, 'Only the unchanged accepted Source7 pin is allowed')
    pin = P.configure(args.pin)
    need(pin['source'] == SOURCE and pin['run'] == 47038417475 and pin['attempt'] == 1, 'Exact accepted source required')
    args.output.mkdir(parents=True)
    reader = ReadOnly(pin, args.output / 'observations')
    report = {'schema': 'mouse-home57-reconciliation/v1', 'startedAt': now(), 'passed': False, 'readOnly': True,
              'observer': observer_identity(os.environ),
              'originalPublisherRun': RUN, 'originalPublisherAttempt': ATTEMPT, 'originalPublisherConclusion': 'failure',
              'stage': 'original failed publisher identity', 'physicalPhoneVerified': False, 'fullAcceptance': False,
              'requests': reader.requests}
    try:
        reconcile(args, reader, pin, report)
    except Exception as error:
        report['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        if not report['passed']:
            # A partial observation must never be consumed by the website step.
            shutil.rmtree(args.output / 'site-input', ignore_errors=True)
            (args.output / 'reconciled-publication-observation.json').unlink(missing_ok=True)
        report['finishedAt'] = now()
        write(args.output / 'reconciliation.json', report)
        print('MOUSE_HOME57_READ_ONLY_RECONCILIATION ' + json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
