#!/usr/bin/env python3
"""Require completed exact-cohort TV public delivery before publishing the sealed phone."""
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import stat
import subprocess
import zipfile

PIN = Path(__file__).with_name('mouse659-android-tv-publication.json')
SCHEMA = 'mouse-home59-tv-before-phone/v1'
REPO = 'jeep-jim/OSMINOG-Releases'
BRANCH = 'mouse/publish59-tv-only'
WORKFLOW = '.github/workflows/publish-mouse-tv101.yml'
JOB = 'Sign, install and publish exact Mouse TV APK'
LIMIT = 512 * 1024 * 1024


def need(condition, message):
    if not condition:
        raise ValueError(message)


def positive(value):
    return type(value) is int and value > 0


def hex_value(value, size=64):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{' + str(size) + '}', value) is not None


def validate_anchor(anchor, phone):
    keys = {'schema', 'template', 'source', 'publisher', 'run', 'attempt', 'job', 'workflowSha256', 'artifact',
            'publicationReceiptSHA256', 'websiteReceiptSHA256', 'releaseSnapshotSHA256', 'feedBlob', 'package'}
    need(type(anchor) is dict and set(anchor) == keys and anchor.get('schema') == SCHEMA and anchor.get('template') is False,
         'Completed TV publication anchor is still an inactive template')
    need(anchor['source'] == phone['source'] and hex_value(anchor['source'], 40) and hex_value(anchor['publisher'], 40),
         'TV and phone must use the exact same accepted source cohort')
    need(all(positive(anchor[key]) for key in ('run', 'attempt', 'job'))
         and all(hex_value(anchor[key]) for key in ('workflowSha256', 'publicationReceiptSHA256', 'websiteReceiptSHA256', 'releaseSnapshotSHA256'))
         and hex_value(anchor['feedBlob'], 40), 'Exact TV publication identities and receipt hashes required')
    item = anchor['artifact']
    need(type(item) is dict and set(item) == {'id', 'name', 'size', 'sha256'} and positive(item['id'])
         and positive(item['size']) and item['size'] <= LIMIT and hex_value(item['sha256'])
         and item['name'] == 'mouse-tv101-publisher-' + str(anchor['attempt']), 'Exact completed TV artifact required')
    package = anchor['package']
    need(type(package) is dict and set(package) == {'size', 'sha256'} and positive(package['size'])
         and package['size'] <= 80 * 1024 * 1024 and hex_value(package['sha256']), 'Exact signed public TV APK required')
    return anchor


def tv_helper():
    spec = importlib.util.spec_from_file_location('mouse59_completed_tv', Path(__file__).with_name('mouse-tv101-publish.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def provenance(anchor, publisher):
    base = 'repos/' + REPO + '/actions'
    run = publisher.api(f'{base}/runs/{anchor["run"]}/attempts/{anchor["attempt"]}')
    need(run['id'] == anchor['run'] and run['run_attempt'] == anchor['attempt'] and run['head_sha'] == anchor['publisher']
         and run['path'] == WORKFLOW and run['head_branch'] == BRANCH and run['event'] in ('push', 'workflow_dispatch')
         and run['status'] == 'completed' and run['conclusion'] == 'success'
         and run['repository']['full_name'] == REPO and run['head_repository']['full_name'] == REPO,
         'TV publication including website must have completed successfully')
    job = publisher.api(f'{base}/jobs/{anchor["job"]}')
    need(job['id'] == anchor['job'] and job['run_id'] == anchor['run'] and job['run_attempt'] == anchor['attempt']
         and job['head_sha'] == anchor['publisher'] and job['name'] == JOB and job['labels'] == ['ubuntu-22.04']
         and job['status'] == 'completed' and job['conclusion'] == 'success', 'Exact TV signing and website job did not pass')
    website = [step for step in job.get('steps', []) if step.get('name') == 'Verify the live Mouse TV button and complete same-domain APK']
    need(len(website) == 1 and website[0].get('status') == 'completed' and website[0].get('conclusion') == 'success',
         'TV website step was skipped or unsuccessful')
    expected = anchor['artifact']
    artifact = publisher.api(f'{base}/artifacts/{expected["id"]}')
    owner = artifact['workflow_run']
    need(artifact['id'] == expected['id'] and artifact['name'] == expected['name'] and artifact['expired'] is False
         and artifact['size_in_bytes'] == expected['size'] and artifact.get('digest') == 'sha256:' + expected['sha256']
         and owner['id'] == anchor['run'] and owner['head_sha'] == anchor['publisher']
         and owner['repository_id'] == run['repository']['id'] and owner['head_repository_id'] == run['head_repository']['id']
         and job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'],
         'TV artifact belongs to a different execution attempt')
    info, _ = publisher.public_get(f'https://raw.githubusercontent.com/{REPO}/{anchor["publisher"]}/{WORKFLOW}', 128 * 1024)
    need(info['sha256'] == anchor['workflowSha256'], 'TV publisher workflow bytes differ')
    return {'run': run, 'job': job, 'artifact': artifact}


def zip_read(bundle, name, limit):
    entries = bundle.infolist()
    safe_name = tv_helper().safe_name
    need(len(entries) <= 4000 and len(entries) == len({item.filename for item in entries})
         and all(not item.flag_bits & 1 and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG, stat.S_IFDIR)
                 and safe_name(item.filename.rstrip('/')) for item in entries)
         and sum(item.file_size for item in entries) <= LIMIT, 'Unsafe completed TV evidence ZIP')
    need(name in bundle.namelist() and 0 < bundle.getinfo(name).file_size <= limit, 'Completed TV raw evidence missing: ' + name)
    return bundle.read(name)


def archive_evidence(archive, anchor, phone, publisher):
    need(archive.stat().st_size == anchor['artifact']['size'] and publisher.digest(archive) == anchor['artifact']['sha256'],
         'Completed TV evidence ZIP bytes changed')
    parse = lambda raw: json.loads(raw, object_pairs_hook=publisher.unique_json)
    with zipfile.ZipFile(archive) as bundle:
        raw_receipt = zip_read(bundle, 'receipt.json', 1024 * 1024)
        raw_website = zip_read(bundle, 'website.json', 1024 * 1024)
        need(hashlib.sha256(raw_receipt).hexdigest() == anchor['publicationReceiptSHA256']
             and hashlib.sha256(raw_website).hexdigest() == anchor['websiteReceiptSHA256'], 'Completed TV receipt bytes differ')
        receipt, website = parse(raw_receipt), parse(raw_website)
        reviewed = parse(zip_read(bundle, 'reviewed-pin.json', 8 * 1024 * 1024))
        raw_verification = zip_read(bundle, 'release/verification.json', 4 * 1024 * 1024)
        verification = parse(raw_verification)
        nested = zip_read(bundle, 'release/mouse-tv101-evidence.zip', 80 * 1024 * 1024)
        for name, data in (('verification.json', raw_verification), ('mouse-tv101-evidence.zip', nested)):
            need(receipt.get('files', {}).get(name) == {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()},
                 'TV artifact evidence differs from the published release bytes: ' + name)
        with zipfile.ZipFile(io.BytesIO(nested)) as evidence:
            cross = parse(zip_read(evidence, 'input/cross/cross.json', 2 * 1024 * 1024))
            need(parse(zip_read(evidence, 'reviewed-pin.json', 8 * 1024 * 1024)) == reviewed,
                 'Public TV evidence contains a different reviewed source pin')
    validate_receipts(anchor, phone, receipt, website, reviewed, verification, cross, publisher)
    return {'receipt': receipt, 'website': website, 'reviewed': reviewed, 'verification': verification, 'cross': cross}


def validate_receipts(anchor, phone, receipt, website, reviewed, verification, cross, publisher):
    tv = tv_helper()
    need(receipt.get('schema') == 'mouse-tv-publication/v1' and receipt.get('source') == phone['source']
         and receipt.get('publisher') == anchor['publisher'] and receipt.get('published') is True
         and receipt.get('feedAdvanced') is True and receipt.get('allOtherLeavesPreserved') is True
         and positive(receipt.get('releaseId')) and receipt.get('files', {}).get(tv.APK) == anchor['package'],
         'TV publication or independent feed was not completed')
    need(reviewed.get('schema') == 'mouse-tv-pin/v2' and reviewed.get('template') is False
         and reviewed.get('source') == phone['source'] and reviewed.get('macosPublished') == phone['macosPublished']
         and positive(reviewed.get('run')) and positive(reviewed.get('attempt')),
         'TV, Mac and phone do not share the accepted publication cohort')
    expected = {'schema': 'mouse-tv-release/v1', 'source': phone['source'], 'sourceRun': reviewed.get('run'),
                'sourceAttempt': reviewed.get('attempt'), 'publisher': anchor['publisher'], 'filename': tv.APK,
                'applicationId': tv.PACKAGE, 'version': tv.VERSION, 'versionCode': 2, 'signerSha256': tv.SIGNER,
                'actualSignedApkEmulatorVerified': True, 'actualSigned1To2Upgrade': True,
                'nativeTestsPassed': len(tv.EXPECTED_TESTS),
                'twoInstalledAppsPhoneScreenOffVerified': True, 'physicalPhoneVerified': False,
                'physicalTvVerified': False, 'fullAcceptance': False, **anchor['package']}
    need(all(verification.get(key) == value and type(verification.get(key)) is type(value) for key, value in expected.items())
         and str(verification.get('publisherRun')) == str(anchor['run'])
         and str(verification.get('publisherAttempt')) == str(anchor['attempt']), 'TV signed upgrade and release identity differ')
    need(cross.get('schema') == 'mouse659-tv101-cross/v1' and cross.get('source') == phone['source'] and cross.get('harnessSource') == phone['source']
         and positive(reviewed.get('cross', {}).get('run')) and positive(reviewed.get('cross', {}).get('attempt'))
         and str(cross.get('run')) == str(reviewed.get('cross', {}).get('run'))
         and str(cross.get('attempt')) == str(reviewed.get('cross', {}).get('attempt'))
         and cross.get('phone', {}).get('appSha256') == phone['debugApkSha256']
         and all(cross.get(key) is True for key in ('passed', 'twoInstalledApps', 'phoneDisplayOffVerified', 'phoneKeyguardLockedVerified'))
         and cross.get('physicalPhoneVerified') is False and cross.get('physicalTvVerified') is False
         and all(cross.get('phoneAfterWake', {}).get(key) is True for key in
                 ('phoneKeyguardLocked', 'phoneSecureKeyguardConfigured', 'phoneKeyguardUnlockedAfterWake', 'reconnectedAfterWake', 'actualTvPauseObserved', 'actualTvPlayObserved')),
         'Completed TV run did not use this accepted phone APK with a real locked-screen cross test')
    candidate = reviewed.get('artifacts', {}).get('candidate', {}).get('files', {})
    need(cross.get('tv', {}).get('appSha256') == candidate.get('app-debug.apk', {}).get('sha256')
         and cross.get('tv', {}).get('testSha256') == candidate.get('app-debug-androidTest.apk', {}).get('sha256')
         and publisher.sha(cross.get('tv', {}).get('appSha256')) and publisher.sha(cross.get('tv', {}).get('testSha256')),
         'Completed TV cross test used different TV APK bytes')
    need(website.get('passed') is True and website.get('physicalTvVerified') is False
         and website.get('url') == 'https://mouse.black/downloads/' + tv.APK
         and all(website.get(key) == value for key, value in anchor['package'].items()), 'Completed TV website proof missing')


def current_public(anchor, evidence, publisher):
    tv, mac = tv_helper(), publisher.macos_helper()
    record = publisher.api(f'repos/{REPO}/contents/{tv.FEED}?ref=main')
    need(record.get('type') == 'file' and record.get('path') == tv.FEED and record.get('sha') == anchor['feedBlob']
         and record.get('encoding') == 'base64' and 0 < record.get('size', 0) <= 65536, 'Reviewed public TV feed changed')
    raw = base64.b64decode(''.join(record['content'].split()), validate=True)
    need(len(raw) == record['size'] and hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == anchor['feedBlob'],
         'Public TV feed bytes differ')
    feed = json.loads(raw, object_pairs_hook=publisher.unique_json)
    need(feed == evidence['receipt']['feed'] and feed.get('source') == anchor['source']
         and feed.get('version') == tv.VERSION and feed.get('versionCode') == 2 and feed.get('applicationId') == tv.PACKAGE
         and feed.get('size') == anchor['package']['size'] and feed.get('digest') == 'sha256:' + anchor['package']['sha256']
         and feed.get('signerSha256') == tv.SIGNER, 'Current TV feed is not the reviewed signed cohort')
    snapshot = mac.release_snapshot(tv.TAG, anchor['publisher'])
    need(snapshot['id'] == evidence['receipt']['releaseId'] and snapshot['target_commitish'] == anchor['publisher']
         and snapshot['prerelease'] is True and mac.json_sha(snapshot) == anchor['releaseSnapshotSHA256'], 'Current TV release or immutable tag changed')
    assets = {item['name']: item for item in snapshot['assets']}
    need(set(assets) == set(evidence['receipt']['files']), 'Current TV public asset set differs')
    for name, expected in evidence['receipt']['files'].items():
        asset = assets[name]
        need(asset['state'] == 'uploaded' and asset['size'] == expected['size'] and asset['digest'] == 'sha256:' + expected['sha256']
             and asset['browser_download_url'] == f'https://github.com/{REPO}/releases/download/{tv.TAG}/{name}', 'Current TV public asset differs')
    catalog = json.loads(tv.public_bytes('https://mouse.black/downloads.json', 65536), object_pairs_hook=publisher.unique_json)
    item = catalog.get('androidTv', {})
    need(item.get('filename') == tv.APK and item.get('version') == tv.VERSION and item.get('url') == '/downloads/' + tv.APK
         and all(item.get(key) == value for key, value in anchor['package'].items()), 'Current website TV catalog differs')
    data = tv.public_bytes('https://mouse.black' + item['url'], anchor['package']['size'])
    need(len(data) == anchor['package']['size'] and hashlib.sha256(data).hexdigest() == anchor['package']['sha256'],
         'Complete current same-domain TV download differs')
    page = tv.public_bytes('https://mouse.black/', 2 * 1024 * 1024).decode()
    need(tv.APK in page and 'Mouse TV' in page, 'Current website TV button missing')
    return {'feedBlob': anchor['feedBlob'], 'releaseSnapshotSHA256': mac.json_sha(snapshot),
            'website': {'url': 'https://mouse.black' + item['url'], **anchor['package'], 'anonymousFullGet': True, 'sameOriginNoRedirect': True}}


def verify(phone, out, publisher):
    anchor = validate_anchor(publisher.read_json(PIN), phone)
    directory = Path(out) / 'tv-order'
    directory.mkdir(parents=True, exist_ok=True)
    origin = provenance(anchor, publisher)
    archive = directory / 'publisher.zip'
    need(not archive.is_symlink(), 'Completed TV archive cannot be a symlink')
    if not archive.exists():
        with archive.open('xb') as stream:
            result = subprocess.run(['gh', 'api', f'repos/{REPO}/actions/artifacts/{anchor["artifact"]["id"]}/zip', '--method', 'GET'],
                                    stdout=stream, stderr=subprocess.DEVNULL, timeout=900)
        need(result.returncode == 0, 'Completed TV evidence download failed')
    evidence = archive_evidence(archive, anchor, phone, publisher)
    public = current_public(anchor, evidence, publisher)
    proof = {'schema': SCHEMA, 'passed': True, 'anchor': anchor, 'provenance': origin, 'evidence': evidence, 'currentPublic': public}
    publisher.write_json(Path(out) / 'tv-first.json', proof)
    return proof
