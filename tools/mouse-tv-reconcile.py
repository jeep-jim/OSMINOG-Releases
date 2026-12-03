#!/usr/bin/env python3
"""Read-only reconciliation of the first TV publication's evidence-upload failure."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import zipfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('mouse_tv_publisher', HERE / 'mouse-tv-publish.py')
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)
require = publisher.require
write = publisher.write
read = publisher.read
digest = publisher.digest
SOURCE = '7b6d5cb4c3769fee5c7bd24d52bfbb7d8ec996cf'
SOURCE_RUN = 47092555674
ORIGINAL = '5acf7bf4cc0ef1cf4b550194b51cba39d3573657'
ORIGINAL_RUN = 47093653354
ORIGINAL_JOB = 144209045856
PREFLIGHT_JOB = 144208813422
ORIGINAL_WORKFLOW = '.github/workflows/publish-mouse-tv.yml'
ORIGINAL_WORKFLOW_SHA256 = '8d70c6608a6c465bfbf8f41cbcdd95a96ce195642ad8ac6db457ecf41dc0e9b5'
PUBLISHER_SHA256 = '1b10e8efade81619d8877e406c8337be5b8e962a6444b4610836731df10f9aec'
PIN_SHA256 = 'f8ac6dffdb8a5c21c52853934d48a4f5d0623899cbc5997310bc226f1f658c2f'
RELEASE_ID = 467631539
FEED_COMMIT = '5a7bbbf718790a558250d476b7d0c9df1421a38c'
FEED_PARENT = '62f1f0baa649c9f62a792128982dcc007474f5b8'
SIGNED_TEST_APK_SHA256 = 'b5052141a36672652c25cedf1400e0d7f84a670ab5950b461b2f72b8b3a0d894'
PUBLIC = {
    publisher.APK: {'size': 1213665, 'sha256': '3005b13e25f3171c40597f73f22c9c7498a3db22c96d39702b6ab3e0bfafcc9c'},
    'mouse-tv-evidence.zip': {'size': 3535888, 'sha256': '21e4574c9ffe5f52187c09181f86bd5ba7139d7e7c3c83aaa6852cd1272c8c07'},
    'verification.json': {'size': 733, 'sha256': '5adea8b4dd95a39fd9e35d7d39c0b18b99af247d4cb356a91dbdf338995f2b1a'},
    'SHA256SUMS.txt': {'size': 265, 'sha256': 'ae7272d287edb4259c025df20aa67b9fde11f28e92cde300d7de5aaa2d3ec7fa'},
}
STEPS = {
    1: 'Set up job',
    2: 'Run actions/checkout@v4',
    3: 'Run actions/setup-java@v4',
    4: 'Install the pinned package verification tools',
    5: 'Verify exact source, successful TV native job and immutable artifacts',
    6: 'Sign frozen TV app and instrumentation with the existing Android key',
    7: 'Enable Android TV emulator acceleration',
    8: 'Run reactivecircus/android-emulator-runner@v2',
    9: 'Publish exact signed bytes and the independent TV feed',
    10: 'Verify the live Mouse TV button and complete same-domain APK',
    11: 'Run actions/upload-artifact@v4',
    21: 'Post Run actions/setup-java@v4',
    22: 'Post Run actions/checkout@v4',
    23: 'Complete job',
}
BASE = 'repos/' + publisher.RELEASE_REPO
_api = publisher.api


def api(path, method='GET', data=None, missing=False):
    require(method == 'GET' and data is None, 'Reconciliation permits only read-only GitHub requests')
    return _api(path, method='GET', missing=missing)


# The reused provenance/prepare functions also go through this read-only guard.
publisher.api = api


def original_publisher(out):
    run = api(f'{BASE}/actions/runs/{ORIGINAL_RUN}/attempts/1')
    require(run['id'] == ORIGINAL_RUN and run['run_attempt'] == 1 and run['head_sha'] == ORIGINAL
            and run['head_branch'] == 'mouse/publish-tv-1' and run['event'] == 'push'
            and run['path'] == ORIGINAL_WORKFLOW and run['status'] == 'completed'
            and run['conclusion'] == 'failure' and run['repository']['full_name'] == publisher.RELEASE_REPO
            and run['head_repository']['full_name'] == publisher.RELEASE_REPO, 'Original failed publisher identity differs')
    jobs = api(f'{BASE}/actions/runs/{ORIGINAL_RUN}/attempts/1/jobs?per_page=100')
    require(jobs['total_count'] == 2 and len(jobs['jobs']) == 2
            and {job['id'] for job in jobs['jobs']} == {ORIGINAL_JOB, PREFLIGHT_JOB}, 'Original job inventory differs')
    checked = {}
    for job_id, name, conclusion in ((PREFLIGHT_JOB, 'preflight', 'success'),
            (ORIGINAL_JOB, 'Sign, install and publish exact Mouse TV APK', 'failure')):
        job = api(f'{BASE}/actions/jobs/{job_id}')
        require(job['id'] == job_id and job['run_id'] == ORIGINAL_RUN and job['run_attempt'] == 1
                and job['head_sha'] == ORIGINAL and job['name'] == name and job['status'] == 'completed'
                and job['conclusion'] == conclusion, 'Original publisher job differs')
        checked[str(job_id)] = job
        if job_id == PREFLIGHT_JOB:
            require(bool(job['steps']) and all(s['status'] == 'completed' and s['conclusion'] == 'success'
                    for s in job['steps']), 'Original preflight was not entirely successful')
        else:
            steps = {s['number']: s for s in job['steps']}
            require(len(steps) == len(job['steps']) and set(steps) == set(STEPS), 'Original step inventory differs')
            for number, expected_name in STEPS.items():
                step = steps[number]
                require(step['name'] == expected_name and step['status'] == 'completed'
                        and step['conclusion'] == ('failure' if number == 11 else 'success'),
                        'Original failure was not limited to evidence upload')
    workflow = api(f'{BASE}/contents/{ORIGINAL_WORKFLOW}?ref={ORIGINAL}')
    workflow_bytes = base64.b64decode(workflow['content'])
    require(hashlib.sha256(workflow_bytes).hexdigest() == ORIGINAL_WORKFLOW_SHA256, 'Original publisher workflow changed')
    metadata = {'run': run, 'jobs': checked, 'workflowSha256': ORIGINAL_WORKFLOW_SHA256}
    write(out / 'metadata/original-publisher.json', metadata)
    # ANSI-containing CI logs remain captured bytes, never terminal output.
    # Only bounded matching failure lines are persisted through JSON escaping.
    fetched = publisher.command(['gh', 'api', f'{BASE}/actions/jobs/{ORIGINAL_JOB}/logs',
                                 '--allow-escape-sequences'],
                                timeout=180, check=False)
    if fetched.returncode:
        # Keep a bounded transport diagnostic without exposing redirect tokens.
        diagnostic = re.sub(r'https?://[^\s]+', '<redacted-url>',
                            fetched.stderr.decode('utf-8', errors='replace'))[:2000]
        write(out / 'metadata/original-log-download-failure.json',
              {'job': ORIGINAL_JOB, 'returncode': fetched.returncode, 'stderr': diagnostic})
        raise ValueError('Original publisher log GET failed: ' + diagnostic)
    log = fetched.stdout
    text = log.decode('utf-8', errors='replace')
    error_lines = [line for line in text.splitlines() if 'Invalid pattern ' in line or "Relative pathing '.' and '..' is not allowed" in line]
    require(any('/../mouse-tv-publisher-stage/release/' in line for line in error_lines)
            and any("Relative pathing '.' and '..' is not allowed" in line for line in error_lines), 'Original upload-path failure not confirmed')
    metadata.update({'jobLogSha256': hashlib.sha256(log).hexdigest(), 'uploadFailureLines': error_lines})
    write(out / 'metadata/original-publisher.json', metadata)
    return metadata


def public_release(out):
    release = api(f'{BASE}/releases/{RELEASE_ID}')
    tag = api(f'{BASE}/git/ref/tags/{publisher.TAG}')
    require(release['id'] == RELEASE_ID and release['tag_name'] == publisher.TAG
            and release['target_commitish'] == ORIGINAL and release['draft'] is False and release['prerelease'] is True
            and tag['object']['type'] == 'commit' and tag['object']['sha'] == ORIGINAL, 'Original public release/tag differs')
    assets = release['assets']
    require(len(assets) == 4 and {a['name'] for a in assets} == set(PUBLIC), 'Public release must contain exactly four original assets')
    destination = out / 'public'
    destination.mkdir()
    for asset in assets:
        expected = PUBLIC[asset['name']]
        url = f'https://github.com/{publisher.RELEASE_REPO}/releases/download/{publisher.TAG}/{asset["name"]}'
        require(asset['state'] == 'uploaded' and asset['size'] == expected['size']
                and asset['digest'] == 'sha256:' + expected['sha256'] and asset['browser_download_url'] == url,
                'Public asset metadata differs')
        raw = publisher.public_bytes(url, expected['size'])
        require(len(raw) == expected['size'] and hashlib.sha256(raw).hexdigest() == expected['sha256'], 'Fresh public asset bytes differ')
        (destination / asset['name']).write_bytes(raw)
    expected_sums = ''.join(PUBLIC[name]['sha256'] + '  ' + name + '\n' for name in sorted(PUBLIC) if name != 'SHA256SUMS.txt')
    require((destination / 'SHA256SUMS.txt').read_text() == expected_sums, 'Original checksum manifest differs')
    write(out / 'metadata/release.json', {'release': release, 'tag': tag})
    return release


def extract_evidence(pin, archive, destination):
    expected = {'reviewed-pin.json', 'source-provenance.json', 'source-provenance-final.json',
                'signed/signed.json', 'signed/badging.txt', 'signed/' + publisher.APK + '.signature.txt'}
    for prefix in ('input/native/', 'signed/native/'):
        expected.update(prefix + name for name in pin['artifacts']['native']['files'])
    require(archive.stat().st_size == PUBLIC['mouse-tv-evidence.zip']['size']
            and digest(archive) == PUBLIC['mouse-tv-evidence.zip']['sha256'], 'Unpinned original evidence archive')
    destination.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        require(len(entries) == len(expected) and {e.filename for e in entries} == expected, 'Original evidence inventory differs')
        require(sum(e.file_size for e in entries) <= 32 * 1024 * 1024, 'Oversized evidence ZIP')
        for entry in entries:
            require(publisher.safe_name(entry.filename) and not entry.is_dir() and not entry.flag_bits & 1
                    and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
                    and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and 0 <= entry.file_size <= 8 * 1024 * 1024, 'Unsafe original evidence entry')
            raw = bundle.read(entry)
            require(len(raw) == entry.file_size, 'Truncated original evidence entry')
            path = destination / entry.filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)


def raw_native_tests(path):
    text = path.read_text()
    require(re.findall(r'(?m)^OK \((\d+) tests\)\s*$', text) == ['5']
            and re.findall(r'(?m)^INSTRUMENTATION_CODE: (-?\d+)\s*$', text) == ['-1']
            and not any(marker in text for marker in ('FAILURES!!!', 'INSTRUMENTATION_FAILED', 'shortMsg=')), 'Raw native run did not finish successfully')
    fields, statuses = {}, []
    for line in text.splitlines():
        match = re.fullmatch(r'INSTRUMENTATION_STATUS: (class|test|numtests|current)=(.*)', line)
        if match:
            require(match[1] not in fields, 'Duplicate native status field')
            fields[match[1]] = match[2]
        match = re.fullmatch(r'INSTRUMENTATION_STATUS_CODE: (-?\d+)', line)
        if match:
            require(set(fields) == {'class', 'test', 'numtests', 'current'}
                    and fields['class'] == 'black.mouse.tv.TvNavigationTest' and fields['numtests'] == '5', 'Incomplete native test status')
            statuses.append((fields['test'], int(match[1]), fields['current']))
            fields = {}
    require(not fields and len(statuses) == 10, 'Native run must have exactly five start/completion pairs')
    passed = []
    for index in range(5):
        start, end = statuses[index * 2:index * 2 + 2]
        require(start[0] == end[0] and start[1] == 1 and end[1] == 0
                and start[2] == end[2] == str(index + 1), 'Native test failed, skipped, duplicated or incomplete')
        passed.append(end[0])
    require(len(set(passed)) == 5 and set(passed) == publisher.EXPECTED_TESTS, 'Unexpected native test names')
    return sorted(passed)


def verify_original_evidence(pin, out, sdk):
    evidence = out / 'original-evidence'
    extract_evidence(pin, out / 'public/mouse-tv-evidence.zip', evidence)
    require(read(evidence / 'reviewed-pin.json') == pin, 'Original public evidence used a different source pin')
    for name, item in pin['artifacts']['native']['files'].items():
        path = evidence / 'input/native' / name
        require(path.stat().st_size == item['size'] and digest(path) == item['sha256'], 'Original source native evidence differs from pinned artifact')
    for name in ('source-provenance.json', 'source-provenance-final.json'):
        recorded = read(evidence / name)
        require(recorded['run']['id'] == SOURCE_RUN and recorded['run']['head_sha'] == SOURCE
                and recorded['run']['run_attempt'] == 1 and recorded['run']['conclusion'] == 'success', 'Original source provenance differs')
        for kind, item in pin['artifacts'].items():
            require(recorded['artifacts'][kind]['artifact']['id'] == item['id']
                    and recorded['artifacts'][kind]['artifact']['digest'] == 'sha256:' + item['sha256']
                    and recorded['artifacts'][kind]['job']['id'] == item['job'], 'Original source artifact provenance differs')
    signed = read(evidence / 'signed/signed.json')
    unsigned = out / 'source/input/candidate' / publisher.UNSIGNED
    require(signed == {'apk': PUBLIC[publisher.APK], 'testApkSha256': SIGNED_TEST_APK_SHA256,
            'signerSha256': publisher.SIGNER, 'unsignedSha256': digest(unsigned),
            'payloadUnchangedAfterSigning': True}, 'Original signed receipt differs')
    native = read(evidence / 'signed/native/native.json')
    require(native['schema'] == 'mouse-tv-native/v1' and native['source'] == SOURCE
            and str(native['run']) == str(ORIGINAL_RUN) and str(native['attempt']) == '1'
            and native['package'] == publisher.PACKAGE and native['release'] is True and native['passed'] is True
            and native['physicalTvVerified'] is False and native['androidTvImage'] is True
            and native['actualApkInstalled'] is True and native['leanbackLauncherResolved'] is True
            and native['apkSha256'] == signed['apk']['sha256'] and native['testApkSha256'] == signed['testApkSha256']
            and native['testsPassed'] == 5 and len(native['tests']) == 5 and set(native['tests']) == publisher.EXPECTED_TESTS,
            'Original signed installed-APK native receipt differs')
    tests = raw_native_tests(evidence / 'signed/native/instrumentation.txt')
    require(tests == sorted(native['tests']), 'Signed native receipt and raw statuses differ')
    raw_native_tests(evidence / 'input/native/instrumentation.txt')
    verification = read(out / 'public/verification.json')
    require(verification == {'schema': 'mouse-tv-release/v1', 'applicationId': publisher.PACKAGE,
            'version': publisher.VERSION, 'versionCode': 1, 'minSdk': 26, 'targetSdk': 35,
            'source': SOURCE, 'sourceRun': SOURCE_RUN, 'sourceAttempt': 1, 'publisher': ORIGINAL,
            'publisherRun': str(ORIGINAL_RUN), 'publisherAttempt': '1', 'filename': publisher.APK,
            **PUBLIC[publisher.APK], 'signerSha256': publisher.SIGNER, 'actualSignedApkEmulatorVerified': True,
            'physicalTvVerified': False, 'fullAcceptance': False, 'nativeTestsPassed': 5}, 'Public verification receipt differs')
    tools = publisher.build_tools(sdk)
    apk = out / 'public' / publisher.APK
    report_dir = out / 'package-verification'
    report_dir.mkdir()
    (report_dir / 'signature.txt').write_text(publisher.certificate(tools['apksigner'], apk))
    (report_dir / 'badging.txt').write_text(publisher.badging(tools['aapt2'], apk))
    publisher.command([tools['zipalign'], '-c', '-P', '16', '4', apk])
    require(publisher.payload(apk) == publisher.payload(unsigned), 'Published production APK payload differs from exact unsigned source artifact')
    return {'tests': tests, 'testsPassed': 5, 'originalRun': ORIGINAL_RUN, 'originalAttempt': 1,
            'apkSha256': signed['apk']['sha256'], 'testApkSha256': signed['testApkSha256'],
            'nativeRerun': False, 'signedTestApkIndependentlyDownloaded': False}


def verify_feed(out, release):
    current = api(f'{BASE}/git/ref/heads/main')['object']['sha']
    commits = api(f'{BASE}/commits?sha={current}&path={publisher.FEED}&per_page=2')
    require(len(commits) == 1 and commits[0]['sha'] == FEED_COMMIT, 'Independent TV feed history differs')
    commit = api(f'{BASE}/git/commits/{FEED_COMMIT}')
    require([p['sha'] for p in commit['parents']] == [FEED_PARENT], 'Original TV feed parent differs')
    parent = api(f'{BASE}/git/commits/{FEED_PARENT}')
    before = publisher.leaf_map(api(f'{BASE}/git/trees/{parent["tree"]["sha"]}?recursive=1'))
    after = publisher.leaf_map(api(f'{BASE}/git/trees/{commit["tree"]["sha"]}?recursive=1'))
    require(publisher.FEED not in before and publisher.FEED in after
            and {k: v for k, v in after.items() if k != publisher.FEED} == before, 'TV feed commit changed unrelated release paths')
    contents = api(f'{BASE}/contents/{publisher.FEED}?ref={current}')
    raw = base64.b64decode(contents['content'])
    require(after[publisher.FEED] == ('100644', 'blob', contents['sha']), 'Current TV feed differs from original addition')
    feed = json.loads(raw)
    expected = {'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': publisher.PACKAGE,
                'version': publisher.VERSION, 'versionCode': 1, 'minSdk': 26, 'targetSdk': 35,
                'url': f'https://github.com/{publisher.RELEASE_REPO}/releases/download/{publisher.TAG}/{publisher.APK}',
                'size': PUBLIC[publisher.APK]['size'], 'digest': 'sha256:' + PUBLIC[publisher.APK]['sha256'],
                'signerSha256': publisher.SIGNER, 'source': SOURCE, 'sourceRun': SOURCE_RUN, 'sourceAttempt': 1,
                'publishedAt': release['published_at'], 'prerelease': True, 'physicalTvVerified': False,
                'fullAcceptance': False, 'actualSignedApkEmulatorVerified': True}
    require(all(feed.get(k) == v for k, v in expected.items()), 'Current TV feed contract differs')
    url = f'https://raw.githubusercontent.com/{publisher.RELEASE_REPO}/main/{publisher.FEED}'
    require(publisher.public_bytes(url, 65536) == raw, 'Public current TV feed bytes differ')
    require(api(f'{BASE}/contents/{publisher.FEED}?ref=main')['sha'] == contents['sha'], 'TV feed changed during reconciliation')
    proof = {'commit': FEED_COMMIT, 'parent': FEED_PARENT, 'mainAtCheck': current, 'blob': contents['sha'],
             'sha256': hashlib.sha256(raw).hexdigest(), 'onlyTvFeedAdded': True, 'allOtherLeavesPreserved': True, 'feed': feed}
    write(out / 'metadata/feed.json', proof)
    write(out / 'metadata/feed-commit.json', commit)
    return proof


def verify_website(out):
    raw = publisher.public_bytes('https://mouse.black/downloads.json', 65536)
    catalog = json.loads(raw)
    item = catalog.get('androidTv', {})
    expected = PUBLIC[publisher.APK]
    require(item.get('filename') == publisher.APK and item.get('version') == publisher.VERSION
            and item.get('size') == expected['size'] and item.get('sha256') == expected['sha256']
            and item.get('url') == '/downloads/' + publisher.APK, 'Current website TV download differs')
    url = 'https://mouse.black' + item['url']
    data = publisher.public_bytes(url, expected['size'])
    require(len(data) == expected['size'] and hashlib.sha256(data).hexdigest() == expected['sha256'], 'Fresh full website APK differs')
    page = publisher.public_bytes('https://mouse.black/', 2 * 1024 * 1024)
    html = page.decode('utf-8')
    require(re.search(r'<a\b[^>]*\shref=["\']/downloads/' + re.escape(publisher.APK)
            + r'["\'][^>]*>(?:(?!</a\s*>).)*Mouse TV(?:(?!</a\s*>).)*</a\s*>', html, re.S),
            'Live HTML TV download button missing')
    after = json.loads(publisher.public_bytes('https://mouse.black/downloads.json', 65536))
    require(after.get('androidTv') == item, 'TV catalog changed during full-byte website verification')
    (out / 'metadata/website.html').write_bytes(page)
    proof = {'passed': True, 'url': url, **expected, 'sameDomainNoRedirect': True,
             'catalog': catalog, 'catalogSha256': hashlib.sha256(raw).hexdigest(), 'tvButtonVerified': True}
    write(out / 'metadata/website.json', proof)
    return proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sdk', type=Path, default=Path(os.environ.get('ANDROID_HOME', '/missing-android-sdk')))
    args = parser.parse_args()
    require(os.environ.get('GITHUB_REPOSITORY') == publisher.RELEASE_REPO
            and os.environ.get('GITHUB_REF') == 'refs/heads/mouse/verify-tv-1', 'Dedicated read-only verification branch required')
    require(digest(HERE / 'mouse-tv-publish.py') == PUBLISHER_SHA256, 'Reviewed publisher helpers changed')
    pin_path = HERE / 'mouse-tv-pin.json'
    require(digest(pin_path) == PIN_SHA256, 'Original reviewed source pin changed')
    pin = publisher.configure(pin_path)
    require(pin['source'] == SOURCE and pin['run'] == SOURCE_RUN and pin['attempt'] == 1, 'Exact successful source run required')
    out = args.output.resolve()
    require(not out.exists(), 'Fresh reconciliation output required')
    out.mkdir(parents=True)
    original = original_publisher(out)
    publisher.prepare(pin, pin_path, out / 'source')
    release = public_release(out)
    native = verify_original_evidence(pin, out, args.sdk)
    feed = verify_feed(out, release)
    site = verify_website(out)
    proof = {'schema': 'mouse-tv-reconciliation/v1', 'passed': True, 'readOnly': True,
             'observedAt': datetime.now(timezone.utc).isoformat(), 'source': SOURCE, 'sourceRun': SOURCE_RUN,
             'sourceAttempt': 1, 'publisher': ORIGINAL, 'publisherRun': ORIGINAL_RUN, 'publisherAttempt': 1,
             'originalPublisherConclusion': 'failure', 'originalPublisherUploadOnlyFailure': True,
             'originalPublisherFailureStep': 11, 'originalPublisherFailureScope': 'evidence-upload-only',
             'originalSignedNativeVerified': True, 'originalSignedNative': native,
             'nativeRerun': False, 'signingRepeated': False, 'publicationRepeated': False,
             'sourceArtifactsVerified': True, 'productionApkSignatureAndPayloadVerified': True,
             'releaseId': RELEASE_ID, 'tag': publisher.TAG, 'publicAssets': PUBLIC, 'publicBytesVerified': True,
             'feedCommit': feed['commit'], 'onlyTvFeedAdded': True, 'websiteVerified': site['passed'],
             'physicalTvVerified': False, 'fullAcceptance': False,
             'reconciliationCommit': os.environ['GITHUB_SHA'], 'reconciliationRun': os.environ['GITHUB_RUN_ID'],
             'reconciliationAttempt': os.environ['GITHUB_RUN_ATTEMPT']}
    write(out / 'proof.json', proof)
    print('MOUSE_TV_READ_ONLY_RECONCILIATION_PASSED_ORIGINAL_UPLOAD_FAILURE_PRESERVED')


if __name__ == '__main__':
    main()
