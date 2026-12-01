#!/usr/bin/env python3
"""Read-only reconciliation of the already published Android54 release.

This handles only publisher run46659462999/attempt1: signing, signed-APK smoke,
the four public asset readbacks and the feed commit succeeded, but the bounded
raw-feed readback failed. The original failed receipt stays byte-for-byte intact.
No signing, publishing, ref updates, credentials or APK HTTP requests are used.
After review, the unchanged website verifier can consume prepared-input/.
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
import time
from types import SimpleNamespace
import urllib.parse
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('mouse54_site_for_reconciliation', HERE / 'mouse654-android-site.py')
SITE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SITE)
PUBLISHER = SITE.PUBLISHER
need, exact, decode = SITE.need, SITE.exact_fields, SITE.decode
SOURCE = '0318f22d660b846592a448e27193a409a1b71c9b'
SOURCE_RUN = 46657507183
PUBLISHER_SHA = '22ca006ed47f192a21092d43af68b5d69247cf6d'
PUBLISHER_RUN, PUBLISHER_ATTEMPT, PUBLISHER_JOB = 46659462999, 1, 142684898299
ARTIFACT_ID = 15493708614
ARCHIVE = {'size': 278829760, 'sha256': '2a990931b3bb92b4d6c24d0a5bfa4ae57f969502bb3b66148680a34d853ff723'}
SIGNED_APK = {'size': 268952411, 'sha256': '3cbc315138acf33707fd6f40085e0da4f45266234707a9eae8e5a1e58d9a9652'}
RELEASE_ID = 464842592
FEED_PARENT = '8ea2da128da815ec9a4a9a0479e2d9256122f293'
FEED_COMMIT = '048ce903eb08d7442f7e515aae497e2559a936b1'
FEED_BYTES = {'size': 1352, 'sha256': '015cca0f195d6d05ba574ee04b33e2e3751bfaad1eaf6a5cc91fa8af8fabc5c8'}
WORKFLOW = '.github/workflows/publish-mouse654-android-home.yml'
PIN = 'tools/mouse654-android-pin.json'
PUBLISH_STEP = 'Verify public services, publish immutable APK, read every public byte, create only Home Android feed'
API = 'https://api.github.com/repos/' + SITE.REPO + '/'
ORIGINAL_FILES = (
    'receipt.json', 'feed-intent.json', 'reviewed-pin.json', 'signed/receipt.json',
    'release/verification.json', 'release/SHA256SUMS.txt',
)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def git_blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def stream_record(stream, limit):
    digest, size = hashlib.sha256(), 0
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        size += len(block)
        need(size <= limit, 'Local archive/member exceeds its verified bound')
        digest.update(block)
    return {'size': size, 'sha256': digest.hexdigest()}


def archive_records(path, output):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size == ARCHIVE['size'], 'Original archive size differs')
    with path.open('rb') as stream:
        need(stream_record(stream, ARCHIVE['size']) == ARCHIVE, 'Original archive SHA256 differs')
    with zipfile.ZipFile(path) as bundle:
        infos = bundle.infolist()
        names = [item.filename for item in infos]
        need(len(names) == len(set(names)) and all(PUBLISHER.safe_member(name) for name in names), 'Unsafe or duplicate archive member')
        need(all(not item.is_dir() and not stat.S_ISLNK(item.external_attr >> 16) and not item.flag_bits & 1
                 for item in infos), 'Unexpected archive directory, link or encrypted member')
        need(sum(item.file_size for item in infos) <= PUBLISHER.LIMIT, 'Archive expands beyond publisher bound')
        need(set(ORIGINAL_FILES) | {'release/' + name for name in PUBLISHER.PAYLOAD_FILES} <= set(names),
             'Original publisher evidence members are missing')
        records = {}
        for name in ORIGINAL_FILES:
            need(bundle.getinfo(name).file_size <= 2 * 1024 * 1024, 'Original metadata exceeds bound')
            records[name] = bundle.read(name)
            target = output / 'original' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(records[name])
        files = decode(records['receipt.json']).get('files')
        need(isinstance(files, dict) and set(files) == PUBLISHER.PAYLOAD_FILES, 'Original four release files required')
        for name, expected in files.items():
            need(isinstance(expected, dict) and set(expected) == {'size', 'sha256'}
                 and type(expected['size']) is int and 0 < expected['size'] <= PUBLISHER.LIMIT
                 and PUBLISHER.sha(expected['sha256']), 'Invalid original release file identity')
            item = bundle.getinfo('release/' + name)
            need(item.file_size == expected['size'], 'Archived release member size differs')
            with bundle.open(item) as stream:
                need(stream_record(stream, expected['size']) == expected, 'Archived release member SHA256 differs')
    return records


def original_context(records, pin):
    original, intent, signed, verification = (
        decode(records[name]) for name in ('receipt.json', 'feed-intent.json', 'signed/receipt.json', 'release/verification.json')
    )
    exact(pin, {'source': SOURCE, 'run': SOURCE_RUN, 'attempt': 1, 'template': False}, 'This recovery is only for source20')
    need(decode(records['reviewed-pin.json']) == pin, 'Archived reviewed pin differs')
    exact(original, {'schema': 'mouse-home54-publication/v1', 'source': SOURCE, 'publisher': PUBLISHER_SHA,
                     'published': True, 'feedAdvanced': False, 'releaseId': RELEASE_ID}, 'Original pending publication identity differs')
    need('channel' not in original and 'derivedFromReconciliation' not in original, 'Original failed receipt must not be rewritten')
    need(original.get('files', {}).get(SITE.APK) == SIGNED_APK, 'Original signed APK differs')
    exact(signed, {'schema': 'mouse-home54-signed-native/v1', 'filename': SITE.APK, **SIGNED_APK,
                   'signerSha256': SITE.SIGNER, 'passed': True, 'physicalPhoneVerified': False,
                   'payloadUnchangedAfterSigning': True, 'actualSignedApkInstalled': True,
                   'nativeHomeVisible': True, 'bottomNorkaVisible': True, 'newWindowVisible': True,
                   'processRestartVisible': True, 'emulatorApi': 35}, 'Original signed smoke proof differs')
    need(signed.get('unsignedSha256') == pin['artifacts']['unsigned']['files'][PUBLISHER.UNSIGNED]['sha256']
         == verification.get('unsignedSha256'), 'Original signed/unsigned payload binding differs')
    exact(intent, {'expectedParent': FEED_PARENT, 'commit': FEED_COMMIT, 'onlyChangedPath': SITE.FEED}, 'Original feed intent differs')
    need(set(intent) == {'expectedParent', 'commit', 'onlyChangedPath', 'feed'}, 'Ambiguous original feed intent')
    raw = encoded(intent['feed'])
    need(SITE.byte_record(raw) == FEED_BYTES, 'Original intended feed bytes differ')
    readback = original.get('publicReadback')
    need(isinstance(readback, dict) and set(readback) == PUBLISHER.PAYLOAD_FILES, 'Original four full asset readbacks required')
    for name in PUBLISHER.PAYLOAD_FILES:
        exact(readback[name], {**original['files'][name], 'anonymousFullGet': True}, 'Original full asset readback differs')
    return original, intent, raw


def verify_publisher_metadata(run, job, artifact):
    exact(run, {'id': PUBLISHER_RUN, 'run_attempt': PUBLISHER_ATTEMPT, 'head_sha': PUBLISHER_SHA,
                'status': 'completed', 'conclusion': 'failure', 'path': WORKFLOW}, 'Original failed workflow identity differs')
    need(run.get('repository', {}).get('full_name') == SITE.REPO, 'Publisher repository differs')
    exact(job, {'id': PUBLISHER_JOB, 'run_id': PUBLISHER_RUN, 'run_attempt': PUBLISHER_ATTEMPT,
                'head_sha': PUBLISHER_SHA, 'name': 'signed-release', 'status': 'completed', 'conclusion': 'failure'},
          'Original failed signing job identity differs')
    steps = job.get('steps')
    need(isinstance(steps, list) and len({step['name'] for step in steps}) == len(steps), 'Ambiguous original job steps')
    need([step['name'] for step in steps if step.get('conclusion') == 'failure'] == [PUBLISH_STEP],
         'Original failure was not the feed publication step')
    by_name = {step['name']: step for step in steps}
    for name in ('Verify source run, both native jobs, exact artifact bytes and receipts',
                 'Sign the frozen unsigned APK without rebuilding it', 'Run reactivecircus/android-emulator-runner@v2',
                 'Preserve signed candidate and publication evidence even on failure'):
        exact(by_name.get(name), {'status': 'completed', 'conclusion': 'success'}, 'Required original job gate did not succeed')
    exact(artifact, {'id': ARTIFACT_ID, 'name': 'mouse-home54-publisher-1', 'size_in_bytes': ARCHIVE['size'],
                     'digest': 'sha256:' + ARCHIVE['sha256'], 'expired': False}, 'Original artifact API identity differs')
    exact(artifact.get('workflow_run'), {'id': PUBLISHER_RUN, 'head_sha': PUBLISHER_SHA}, 'Artifact belongs to another run/source')
    need(job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'],
         'Artifact timestamp is outside the original signing attempt')


def leaves(tree, expected_sha):
    need(tree.get('sha') == expected_sha and tree.get('truncated') is False, 'Complete exact Git tree required')
    entries = tree.get('tree')
    need(isinstance(entries, list) and len({item['path'] for item in entries}) == len(entries), 'Duplicate Git tree entries')
    need(all(PUBLISHER.safe_member(item['path']) and re.fullmatch('[0-9a-f]{40}', item.get('sha', ''))
             for item in entries), 'Invalid Git tree path or identity')
    return {item['path']: (item['mode'], item['type'], item['sha']) for item in entries if item['type'] != 'tree'}


def verify_feed_commit(parent, commit, before_tree, after_tree, main, raw):
    need(parent.get('sha') == FEED_PARENT and commit.get('sha') == FEED_COMMIT
         and [item['sha'] for item in commit.get('parents', [])] == [FEED_PARENT], 'Feed commit or exact parent differs')
    before, after = leaves(before_tree, parent['tree']['sha']), leaves(after_tree, commit['tree']['sha'])
    need(SITE.FEED not in before and after.get(SITE.FEED) == ('100644', 'blob', git_blob(raw))
         and {name: value for name, value in after.items() if name != SITE.FEED} == before,
         'Feed commit changed another leaf or did not create the exact Home feed')
    exact(main, {'ref': 'refs/heads/main'}, 'Main reference differs')
    exact(main.get('object'), {'type': 'commit', 'sha': FEED_COMMIT}, 'Current main is not the exact recorded feed commit')


class RecoveryReader(SITE.Reader):
    """Anonymous GETs for the fixed recovery metadata only; no installer URLs."""
    def __init__(self, output):
        super().__init__()
        self.output = output
        self.allowed = {API + value for value in (
            f'actions/runs/{PUBLISHER_RUN}/attempts/{PUBLISHER_ATTEMPT}', f'actions/jobs/{PUBLISHER_JOB}',
            f'actions/artifacts/{ARTIFACT_ID}', f'git/commits/{PUBLISHER_SHA}', f'git/commits/{FEED_PARENT}',
            f'git/commits/{FEED_COMMIT}', 'git/ref/heads/main', f'git/ref/tags/{SITE.TAG}', f'releases/tags/{SITE.TAG}',
        )}

    def open(self, url, method='GET', extra=None, deadline=None):
        need(method == 'GET' and extra is None, 'Reconciliation permits only anonymous metadata GET')
        tree = re.fullmatch(re.escape(API) + r'git/trees/[0-9a-f]{40}\?recursive=1', url)
        feed = re.fullmatch(re.escape(SITE.FEED_URL) + r'\?mouse54=[0-9]+', url)
        need(url in self.allowed or tree is not None or feed is not None, 'URL is outside fixed recovery metadata')
        request = urllib.request.Request(url, method='GET', headers={
            'User-Agent': 'Mouse-Home54-Read-Only-Reconciliation/1.0',
            'Accept-Encoding': 'identity', 'Cache-Control': 'no-cache', 'Pragma': 'no-cache',
        })
        item = {'method': 'GET', 'url': url, 'startedAt': SITE.now(), 'anonymous': True}
        self.requests.append(item)
        response = self.opener.open(request, timeout=20)
        item.update(status=response.status, finalUrl=response.url,
                    headers={name: response.headers.get(name) for name in SITE.HEADER_NAMES if response.headers.get(name) is not None})
        if response.status != 200 or response.url != url or response.headers.get('Location') is not None:
            response.close()
            raise ValueError('Metadata status or exact URL differs')
        return response

    def observe(self, url, name):
        raw = self.small(url, 2 * 1024 * 1024)
        (self.output / name).write_bytes(raw)
        return decode(raw)


def reconcile(archive, output, reader, report):
    records = archive_records(archive, output)
    pin_path = HERE / 'mouse654-android-pin.json'
    pin = PUBLISHER.configure(pin_path)
    original, intent, intended_raw = original_context(records, pin)
    report['originalPublicationReceipt'] = SITE.byte_record(records['receipt.json'])
    report['stage'] = 'original failed publisher attempt and artifact'
    run = reader.observe(API + f'actions/runs/{PUBLISHER_RUN}/attempts/{PUBLISHER_ATTEMPT}', 'original-run.json')
    job = reader.observe(API + f'actions/jobs/{PUBLISHER_JOB}', 'original-job.json')
    artifact = reader.observe(API + f'actions/artifacts/{ARTIFACT_ID}', 'original-artifact.json')
    verify_publisher_metadata(run, job, artifact)
    report['stage'] = 'exact original publisher code and reviewed pin'
    publisher = reader.observe(API + f'git/commits/{PUBLISHER_SHA}', 'publisher-commit.json')
    need(publisher.get('sha') == PUBLISHER_SHA, 'Original publisher commit differs')
    publisher_tree = reader.observe(API + f'git/trees/{publisher["tree"]["sha"]}?recursive=1', 'publisher-tree.json')
    original_leaves = leaves(publisher_tree, publisher['tree']['sha'])
    for name in (PIN, 'tools/mouse654-android-publish.py', 'tools/mouse654-android-site.py', WORKFLOW):
        local = HERE.parent / name
        need(original_leaves.get(name) == ('100644', 'blob', git_blob(SITE.small_file(local))),
             'Recovery checkout changed original publisher/verifier/pin/workflow: ' + name)
    report['stage'] = 'already recorded feed commit and exact public bytes'
    parent = reader.observe(API + f'git/commits/{FEED_PARENT}', 'feed-parent-commit.json')
    commit = reader.observe(API + f'git/commits/{FEED_COMMIT}', 'feed-commit.json')
    before = reader.observe(API + f'git/trees/{parent["tree"]["sha"]}?recursive=1', 'feed-parent-tree.json')
    after = reader.observe(API + f'git/trees/{commit["tree"]["sha"]}?recursive=1', 'feed-tree.json')
    main = reader.observe(API + 'git/ref/heads/main', 'observed-main.json')
    verify_feed_commit(parent, commit, before, after, main, intended_raw)
    feed_raw = reader.small(SITE.FEED_URL + '?mouse54=' + str(time.time_ns()))
    (output / 'observed-feed.json').write_bytes(feed_raw)
    need(feed_raw == intended_raw, 'Current anonymous raw feed bytes differ from original committed intent')
    report['stage'] = 'immutable release, signed proof and four original full readbacks'
    release = reader.observe(SITE.RELEASE_URL, 'observed-release.json')
    tag = reader.observe(SITE.TAG_URL, 'observed-tag.json')
    channel = {**intent, 'allOtherLeavesPreserved': True, 'publicReadback': {**SITE.byte_record(feed_raw), 'anonymousFullGet': True}}
    derived = {**copy.deepcopy(original), 'feedAdvanced': True, 'channel': channel}
    with tempfile.TemporaryDirectory(prefix='.context-', dir=output) as temporary:
        stage = Path(temporary)
        (stage / 'release').mkdir()
        (stage / 'checked').mkdir()
        for name in ('reviewed-pin.json', 'release/verification.json', 'release/SHA256SUMS.txt'):
            (stage / name).write_bytes(records[name])
        (stage / 'receipt.json').write_bytes(encoded(derived))
        args = SimpleNamespace(input=stage, output=stage / 'checked', publisher_source=PUBLISHER_SHA,
                               publisher_run=PUBLISHER_RUN, publisher_attempt=PUBLISHER_ATTEMPT)
        context = SITE.load_context(args, pin)
        SITE.verify_public_identity(context, feed_raw, release, tag)
    report.update(passed=True, stage='complete', reconciledAt=SITE.now(), source={'sha': SOURCE, 'run': SOURCE_RUN, 'attempt': 1},
                  channel=channel, releaseId=RELEASE_ID, signedApk=SIGNED_APK, signerSha256=SITE.SIGNER,
                  actualSignedApkEmulatorVerified=True, allFourOriginalPublicReadbacksVerified=True,
                  preparedInput='prepared-input', websiteApkVerified=False)
    report['evidence'] = {path.relative_to(output).as_posix(): SITE.byte_record(path.read_bytes())
                          for path in sorted(output.rglob('*')) if path.is_file()}
    proof_raw = encoded(report)
    derived['derivedFromReconciliation'] = {
        'schema': report['schema'], 'receipt': '../receipt.json', **SITE.byte_record(proof_raw),
        'originalPublisherConclusion': 'failure', 'originalPublicationReceipt': report['originalPublicationReceipt'],
        'originalFeedAdvanced': False, 'observationOnly': True,
    }
    prepared = output / 'prepared-input'
    (prepared / 'release').mkdir(parents=True)
    for name in ('reviewed-pin.json', 'release/verification.json', 'release/SHA256SUMS.txt'):
        (prepared / name).write_bytes(records[name])
    (prepared / 'receipt.json').write_bytes(encoded(derived))
    (output / 'receipt.json').write_bytes(proof_raw)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True, help='Original artifact15493708614 ZIP, already downloaded')
    parser.add_argument('--output', type=Path, required=True, help='A new directory; the original artifact is never modified')
    args = parser.parse_args()
    need(not args.output.exists() and not args.output.is_symlink(), 'Recovery output must be a new directory')
    args.output.mkdir(parents=True)
    report = {'schema': 'mouse-home54-reconciliation/v1', 'startedAt': SITE.now(), 'passed': False,
              'stage': 'original immutable archive', 'originalPublisherConclusion': 'failure',
              'publisher': {'sha': PUBLISHER_SHA, 'run': PUBLISHER_RUN, 'attempt': PUBLISHER_ATTEMPT,
                            'job': PUBLISHER_JOB, 'artifact': ARTIFACT_ID, 'archive': ARCHIVE},
              'reconciliationScriptSha256': PUBLISHER.digest(Path(__file__)),
              'signingOperations': 0, 'publicationOperations': 0, 'refWriteOperations': 0,
              'apkHttpRequests': 0, 'desktopInstallerRequests': 0, 'physicalPhoneVerified': False, 'fullAcceptance': False}
    reader = RecoveryReader(args.output)
    report['requests'] = reader.requests
    try:
        reconcile(args.archive, args.output, reader, report)
    except Exception as error:
        report.update(passed=False, error=type(error).__name__ + ': ' + str(error), failedAt=SITE.now())
        (args.output / 'receipt.json').write_bytes(encoded(report))
        raise
    finally:
        print('MOUSE_HOME54_READ_ONLY_RECONCILIATION_RECEIPT_BEGIN', flush=True)
        print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
        print('MOUSE_HOME54_READ_ONLY_RECONCILIATION_RECEIPT_END', flush=True)


if __name__ == '__main__':
    main()
