#!/usr/bin/env python3
"""Publish the owner's explicit Android206 test through the existing updater.

This is a separate, limited test contract. It does not accept or claim the full
production-engine/native suite. The production publisher stays unchanged.
Its existing cryptographic signing, package, payload, fresh-install and signed
804-to806 data-preservation readers are reused after this module's exact test
source/engine/gesture validation. No downloaded APK is rebuilt while signing.
"""
import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace
import zipfile


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BASE = load('mouse206_retained_signed_package_checks', 'mouse663-android-publish.py')
BASE.VERSION, BASE.CODE = '6.0.206', 806
BASE.APK = 'Mouse-Home-6.0.206-Android.apk'
BASE.UNSIGNED = 'Mouse-Home-6.0.206-Android-unsigned.apk'
BASE.TAG = 'mouse-home-android-v6.0.206'
BASE.UNSIGNED_FILES = {BASE.UNSIGNED, 'build.json', 'badging.txt', 'manifest.txt', 'SHA256SUMS.txt'}
BASE.PAYLOAD_FILES = {BASE.APK, 'SHA256SUMS.txt', 'verification.json', 'mouse-home206-evidence.zip'}
UI = load('mouse206_signed_interface_reader', 'mouse806-android-signed-ui.py')
INTERFACE = load('mouse206_original_interface_evidence', 'home64-interface-evidence.py')
FILTER = load('mouse206_original_filter_evidence', 'home64-filter-evidence.py')
PULL = load('mouse63_test_reused_gesture_reader', 'home63-pull-refresh-evidence.py')
OMNI = load('mouse63_test_reused_optimized_omni_reader', 'home63-test-omni-reader.py')
SOURCE_REPO = BASE.SOURCE_REPO
RELEASE_REPO = BASE.RELEASE_REPO
SOURCE_BRANCH = 'mouse/android206-home'
SOURCE_WORKFLOW = '.github/workflows/mouse-android206-test-update.yml'
PUBLISHER_BRANCH = 'mouse/publish206-test-android'
PREPARE_WORKFLOW = '.github/workflows/prepare-mouse806-android-test.yml'
PUBLISH_WORKFLOW = '.github/workflows/publish-mouse806-android-test.yml'
PREPARE_JOB = 'Sign and verify the exact Android206 test update'
ENGINE_WORKFLOW = '.github/workflows/mouse-android63-fat-bootstrap-check.yml'
ENGINE_BRANCH = 'mouse/android74-fat-package'
ENGINE_COORDINATE = 'black.mouse.geckoview:geckoview-rgba:161.0.20261227124412-mouse-rgba1'
ENGINE_AAR_MEMBER = 'black/mouse/geckoview/geckoview-rgba/161.0.20261227124412-mouse-rgba1/geckoview-rgba-161.0.20261227124412-mouse-rgba1.aar'
VERSION, CODE, PACKAGE, SIGNER = BASE.VERSION, BASE.CODE, BASE.PACKAGE, BASE.SIGNER
APK, UNSIGNED, TAG, FEED = BASE.APK, BASE.UNSIGNED, BASE.TAG, BASE.FEED
PAYLOAD_FILES = BASE.PAYLOAD_FILES
UNSIGNED_FILES = BASE.UNSIGNED_FILES | {'test-scope.json'}
RELEASE_NAME = 'Mouse · Android 6.0.206 — тестовая версия'
JOBS = {'unsigned': ('Build Mouse206 test update', 'ubuntu-24.04'),
        'native': ('Verify Mouse206 test gestures', 'ubuntu-22.04')}
NATIVE_FILES = {'source-check-receipt.json', 'pull-refresh63-instrumentation.txt', 'home63-pull-refresh.json'} | PULL.FILES
NATIVE_FILES |= {'screens/home54-evidence/' + name for name in PULL.FILES | {'home63-pull-refresh.json'}}
NATIVE_FILES |= {'home64-interface-instrumentation.txt', 'home64-private-storage-instrumentation.txt'} | {prefix + name for prefix in ('', 'screens/home54-evidence/')
    for name in INTERFACE.UI_SCREENSHOTS | {'home64-simplify.json'}}
NATIVE_FILES |= {FILTER.LOG, FILTER.PROOF, 'screens/home54-evidence/' + FILTER.PROOF}
NATIVE_FILES |= {'home67-media-instrumentation.txt', 'home67-system-media.json',
                 'home67-media-home.png', 'home67-media-home.xml'}
LIMIT = 768 * 1024**2
ARCHIVE_LIMIT = 512 * 1024**2
require, read_json, write_json = BASE.require, BASE.read_json, BASE.write_json
sha, positive, safe_member = BASE.sha, BASE.positive, BASE.safe_member
digest, run, api, public_get = BASE.digest, BASE.run, BASE.api, BASE.public_get
extract_artifact, verify_members, source_pin = BASE.extract_artifact, BASE.verify_members, BASE.source_pin
tools, signature_report, prepare_signed_emulator = BASE.tools, BASE.signature_report, BASE.prepare_signed_emulator
platform_helper = BASE.platform_helper


def upgrade_helper():
    return load('mouse206_signed804_upgrade', 'mouse806-android-upgrade.py')


def preflight_helper():
    # A private module instance: original production constants/contracts and all
    # files are unchanged. Identity and receipt schemas cannot cross the modes.
    helper = load('mouse63_test_sealed_preflight_reader', 'mouse806-android-preflight.py')
    helper.WORKFLOW = PREPARE_WORKFLOW
    helper.BRANCH = PUBLISHER_BRANCH
    helper.JOB = PREPARE_JOB
    helper.RECEIPT_SCHEMA = 'mouse-home206-test-signed-preflight/v1'
    helper.ANCHOR_SCHEMA = 'mouse-home206-test-signed-preflight-anchor/v1'
    helper.FOLDERS = ('input/unsigned', 'input/native', 'release', 'signed')
    return helper


def badging(report):
    lines = [line.strip() for line in report.splitlines()]
    packages = [line for line in lines if line.startswith('package:')]
    require(len(packages) == 1 and re.match(r"package:\s+name='black\.mouse\.home'\s+versionCode='806'\s+versionName='6\.0\.206'(?:\s|$)", packages[0]),
            'Wrong or ambiguous Android package/version; downgrade refused')
    for key in ('name', 'versionCode', 'versionName'):
        require(len(re.findall(r"(?:^|\s)" + key + r"='[^']*'", packages[0])) == 1, 'Duplicate package identity/version field')
    # AOSP d228691c8c4e renamed sdkVersion to minSdkVersion. Exactly one
    # spelling may report the actual manifest minimum; neither is a fallback.
    minimum = [line for line in lines if re.match(r'(?:minSdkVersion|sdkVersion)\s*:', line)]
    target = [line for line in lines if re.match(r'targetSdkVersion\s*:', line)]
    require(len(minimum) == 1 and len(target) == 1
            and re.fullmatch(r"(?:minSdkVersion|sdkVersion)\s*:\s*'26'", minimum[0])
            and re.fullmatch(r"targetSdkVersion\s*:\s*'35'", target[0]),
            'SDK contract differs: exactly one minimum 26 and target 35 record required')
    launch = [line for line in lines if line.startswith('launchable-activity:')]
    require(len(launch) == 1 and re.match(r"launchable-activity:\s+name='black\.mouse\.home\.MainActivity'(?:\s|$)", launch[0])
            and len(re.findall(r"(?:^|\s)name='[^']*'", launch[0])) == 1, 'Wrong or ambiguous Android launch activity')
    require('application-debuggable' not in report, 'Release APK must not be debuggable')
    labels = [line for line in lines if re.match(r'application-label(?:-[^:]+)?:', line)]
    require(labels and all(re.fullmatch(r"application-label(?:-[^:]+)?:'Mouse'", line) for line in labels), 'Installed app label must be Mouse')


BASE.badging = badging
BASE.upgrade_helper = upgrade_helper


def byte_record(value, label):
    require(type(value) is dict and set(value) == {'size', 'sha256'} and positive(value['size'])
            and value['size'] <= ARCHIVE_LIMIT and sha(value['sha256']), label + ': exact bounded bytes required')


def validate_engine(engine):
    require(type(engine) is dict and set(engine) == {'kind', 'coordinate', 'aar', 'provenance'}, 'Closed selected test engine descriptor required')
    require(engine['kind'] == 'diagnostic-custom-rgba', 'Only the explicitly selected custom RGBA test engine is allowed')
    require(engine['coordinate'] == ENGINE_COORDINATE, 'Only the exact selected diagnostic Gecko coordinate is allowed')
    byte_record(engine['aar'], 'Selected AAR')
    origin = engine['provenance']
    require(type(origin) is dict and set(origin) == {'repository', 'source', 'run', 'attempt', 'job', 'artifact', 'aarMember'}, 'Closed diagnostic engine provenance required')
    require(origin['repository'] == SOURCE_REPO and type(origin['source']) is str and re.fullmatch('[0-9a-f]{40}', origin['source'])
            and all(positive(origin[key]) for key in ('run', 'attempt', 'job')), 'Exact diagnostic source/run/attempt/job required')
    artifact = origin['artifact']
    require(type(artifact) is dict and set(artifact) == {'id', 'name', 'size', 'sha256'} and positive(artifact['id']), 'Exact original Maven artifact required')
    byte_record({key: artifact[key] for key in ('size', 'sha256')}, 'Maven artifact')
    require(artifact['name'] == f'mouse63-test-gecko-maven-{origin["run"]}-{origin["attempt"]}', 'Diagnostic Maven artifact name differs')
    require(origin['aarMember'] == ENGINE_AAR_MEMBER, 'Exact selected diagnostic AAR artifact member required')
    return engine


def configure(path, publication=True):
    pin = read_json(path)
    expected = {'schema', 'scope', 'releaseMode', 'engine', 'customEngine', 'productionQualified', 'template', 'enabled', 'readiness',
                'version', 'source', 'run', 'attempt', 'workflowSha256', 'debugApkSha256', 'artifacts', 'existingFeed',
                'upgradeBaseline', 'signedPreflight', 'physicalPhoneVerified', 'fullAcceptance', 'changes'}
    require(type(pin) is dict and set(pin) == expected, 'Closed explicit test pin required')
    require(pin['schema'] == 'mouse-home206-test-pin/v1' and pin['scope'] == 'android-only' and pin['releaseMode'] == 'test'
            and pin['template'] is False and pin['enabled'] is True and pin['readiness'] is True and pin['version'] == VERSION,
            'An enabled reviewed Android-only test pin is required')
    require(pin['customEngine'] is True and pin['productionQualified'] is False and pin['physicalPhoneVerified'] is False
            and pin['fullAcceptance'] is False, 'Do not turn diagnostic/test evidence into production or physical acceptance')
    validate_engine(pin['engine'])
    require(type(pin['source']) is str and re.fullmatch('[0-9a-f]{40}', pin['source']) and positive(pin['run']) and positive(pin['attempt'])
            and sha(pin['workflowSha256']) and sha(pin['debugApkSha256']), 'Exact successful app source/run/digests required')
    require(pin['upgradeBaseline'] == upgrade_helper().BASELINE, 'The signed804 baseline and signer must remain exact')
    if publication:
        preflight_helper().validate_anchor(pin['signedPreflight'])
    else:
        require(pin['signedPreflight'] is None, 'Signing preparation cannot reuse a completed preparation anchor')
    previous = pin['existingFeed']
    require(type(previous) is dict and set(previous) == {'path', 'gitBlobSha', 'size', 'sha256', 'version', 'versionCode', 'signerSha256'}, 'Closed previous feed record required')
    require(previous['path'] == FEED and previous['version'] == '6.0.204' and type(previous['versionCode']) is int
            and previous['versionCode'] == 804 and previous['signerSha256'] == SIGNER and re.fullmatch('[0-9a-f]{40}', previous['gitBlobSha'])
            and positive(previous['size']) and previous['size'] <= 65536 and sha(previous['sha256']), 'Exact existing804 channel required')
    require(type(pin['changes']) is list and 1 <= len(pin['changes']) <= 12
            and all(type(text) is str and 0 < len(text) <= 500 and '\x00' not in text for text in pin['changes'])
            and pin['changes'][0].startswith('Тестовая версия'), 'Test status must be the first updater release note')
    require(type(pin['artifacts']) is dict and set(pin['artifacts']) == set(JOBS), 'Exactly the test unsigned/native artifacts are required')
    for kind, item in pin['artifacts'].items():
        require(type(item) is dict and set(item) == {'job', 'id', 'size', 'sha256', 'files'} and positive(item['job']) and positive(item['id']), 'Closed actual test artifact binding required')
        byte_record({key: item[key] for key in ('size', 'sha256')}, 'Test source archive')
        files = item['files']
        require(type(files) is dict and 1 <= len(files) <= 6000, 'Exact source member inventory required')
        for name, record in files.items():
            require(safe_member(name) and not name.lower().endswith(('.jks', '.keystore', '.p12', '.pem', '.key')), 'Unsafe or private source evidence member')
            require(type(record) is dict and set(record) == {'size', 'sha256'} and type(record['size']) is int and 0 <= record['size'] <= LIMIT
                    and sha(record['sha256']), 'Exact bounded source member bytes required')
        require(sum(record['size'] for record in files.values()) <= LIMIT, 'Source evidence expands beyond the review bound')
        require(set(files) == UNSIGNED_FILES if kind == 'unsigned' else NATIVE_FILES <= set(files), 'Required test original package/gesture evidence missing')
    require(pin['artifacts']['unsigned']['id'] != pin['artifacts']['native']['id']
            and pin['artifacts']['unsigned']['job'] != pin['artifacts']['native']['job'], 'Build and native evidence must be distinct')
    return pin


def engine_provenance(engine):
    origin = engine['provenance']; base = f'repos/{SOURCE_REPO}/actions'
    engine_run = api(f'{base}/runs/{origin["run"]}/attempts/{origin["attempt"]}')
    require(engine_run['id'] == origin['run'] and engine_run['run_attempt'] == origin['attempt'] and engine_run['head_sha'] == origin['source']
            and engine_run['path'] == ENGINE_WORKFLOW and engine_run['head_branch'] == ENGINE_BRANCH
            and engine_run['event'] in ('push', 'workflow_dispatch') and engine_run['status'] == 'completed' and engine_run['conclusion'] == 'success'
            and engine_run['repository']['full_name'] == SOURCE_REPO and engine_run['head_repository']['full_name'] == SOURCE_REPO,
            'The exact diagnostic packaging workflow must succeed; it remains non-production')
    job = api(f'{base}/jobs/{origin["job"]}'); artifact = api(f'{base}/artifacts/{origin["artifact"]["id"]}')
    require(job['run_id'] == origin['run'] and job['run_attempt'] == origin['attempt'] and job['head_sha'] == origin['source']
            and job['name'] == 'package-diagnostic' and job['labels'] == ['ubuntu-24.04']
            and job['status'] == 'completed' and job['conclusion'] == 'success', 'Exact diagnostic packaging job must pass')
    expected = origin['artifact']; owner = artifact['workflow_run']
    require(artifact['id'] == expected['id'] and artifact['name'] == expected['name'] and artifact['size_in_bytes'] == expected['size']
            and artifact.get('digest') == 'sha256:' + expected['sha256'] and artifact['expired'] is False
            and owner['id'] == origin['run'] and owner['head_sha'] == origin['source']
            and owner['repository_id'] == engine_run['repository']['id'] and owner['head_repository_id'] == engine_run['head_repository']['id']
            and job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'], 'Original diagnostic Maven artifact provenance differs')
    return {'run': engine_run, 'job': job, 'artifact': artifact, 'diagnosticOnly': True, 'productionQualified': False}


def provenance(pin):
    base = f'repos/{SOURCE_REPO}/actions'
    source_run = api(f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}')
    require(source_run['id'] == pin['run'] and source_run['run_attempt'] == pin['attempt'] and source_run['head_sha'] == pin['source']
            and source_run['repository']['full_name'] == SOURCE_REPO and source_run['head_repository']['full_name'] == SOURCE_REPO
            and source_run['path'] == SOURCE_WORKFLOW and source_run['head_branch'] == SOURCE_BRANCH
            and source_run['event'] in ('push', 'workflow_dispatch') and source_run['status'] == 'completed' and source_run['conclusion'] == 'success',
            'The exact complete test source workflow must pass')
    result = {'run': source_run, 'artifacts': {}, 'engine': engine_provenance(pin['engine'])}
    rows = api(f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}/jobs?per_page=100')
    require(rows['total_count'] == 2 and len(rows['jobs']) == 2 and {job['name'] for job in rows['jobs']} == {name for name, _ in JOBS.values()}
            and all(job['status'] == 'completed' and job['conclusion'] == 'success' for job in rows['jobs']), 'Both current-attempt test source jobs must pass')
    for kind, item in pin['artifacts'].items():
        job = api(f'{base}/jobs/{item["job"]}'); artifact = api(f'{base}/artifacts/{item["id"]}')
        name, runner = JOBS[kind]
        require(job['id'] == item['job'] and job['run_id'] == pin['run'] and job['run_attempt'] == pin['attempt'] and job['head_sha'] == pin['source']
                and job['name'] == name and job['labels'] == [runner] and job['status'] == 'completed' and job['conclusion'] == 'success', 'Test artifact job provenance differs')
        expected_name = 'mouse-home206-test-unsigned' if kind == 'unsigned' else f'mouse-home206-test-native-{pin["attempt"]}'
        owner = artifact['workflow_run']
        require(artifact['id'] == item['id'] and artifact['name'] == expected_name and artifact['expired'] is False
                and artifact['size_in_bytes'] == item['size'] and artifact.get('digest') == 'sha256:' + item['sha256']
                and owner['id'] == pin['run'] and owner['head_sha'] == pin['source']
                and owner['repository_id'] == source_run['repository']['id'] and owner['head_repository_id'] == source_run['head_repository']['id']
                and job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'], 'Exact test source artifact bytes/provenance differ')
        result['artifacts'][kind] = {'job': job, 'artifact': artifact}
    info, _ = public_get(f'https://raw.githubusercontent.com/{SOURCE_REPO}/{pin["source"]}/{SOURCE_WORKFLOW}', 128 * 1024)
    require(info['sha256'] == pin['workflowSha256'], 'Pinned test workflow bytes changed')
    return result


def validate_build(pin, directory):
    build = BASE.validate_build(pin, directory)
    scope = read_json(directory / 'test-scope.json')
    expected = {'schema': 'mouse-home206-test-source/v1', 'releaseMode': 'test', 'customEngine': True,
                'productionQualified': False, 'fullAcceptance': False, 'physicalPhoneVerified': False,
                'source': pin['source'], 'run': pin['run'], 'attempt': pin['attempt'], 'repository': SOURCE_REPO,
                'workflow': SOURCE_WORKFLOW, 'branch': SOURCE_BRANCH, 'applicationId': PACKAGE, 'version': VERSION,
                'versionCode': CODE, 'engine': pin['engine'], 'engineMatchesUnsigned': True, 'engineMatchesDebug': True}
    require(all(scope.get(key) == value and type(scope.get(key)) is type(value) for key, value in expected.items()), 'Exact honest test source and selected engine scope required')
    require(set(scope) == set(expected) | {'unsigned', 'debug', 'instrumentation', 'engineEntries', 'nativeOrigin', 'licensePage'}, 'Closed test source scope required')
    require(scope['nativeOrigin'] == {'source': 'bc481dabc4192c4a3ff0cc7ae52bfb79b2c251fd', 'run': 52110391421,
                                    'attempt': 1, 'buildId': '20261227124412', 'producerConclusion': 'failure'},
            'Reused successful native jobs must retain their original failed whole-producer identity')
    unsigned = pin['artifacts']['unsigned']['files'][UNSIGNED]
    require(scope['unsigned'] == {'file': UNSIGNED, **unsigned}, 'Test scope does not bind the exact unsigned APK')
    for key, name in [('debug', 'app-debug.apk'), ('instrumentation', 'app-debug-androidTest.apk')]:
        value = scope[key]
        require(type(value) is dict and set(value) == {'file', 'size', 'sha256'} and value['file'] == name, 'Exact tested APK binding required')
        byte_record({field: value[field] for field in ('size', 'sha256')}, 'Tested APK')
    require(scope['debug']['sha256'] == pin['debugApkSha256'], 'Reviewed tested debug APK differs')
    entries = scope['engineEntries']
    require(type(entries) is dict and len(entries) == 46 and 'assets/omni.ja' in entries, 'All45 selected native payloads and the original omni are required')
    actual = BASE.apk_entries(directory / UNSIGNED)
    for name, value in entries.items():
        require(safe_member(name) and type(value) is dict and set(value) == {'aarMember', 'size', 'sha256'}, 'Closed engine APK member record required')
        require(name == 'assets/omni.ja' and value['aarMember'] == name or re.fullmatch(r'lib/(?:armeabi-v7a|arm64-v8a|x86_64)/[A-Za-z0-9_.+-]+\.so', name)
                and value['aarMember'] == 'jni/' + name[4:], 'Unexpected native/omni engine mapping')
        require(actual.get(name) == {key: value[key] for key in ('size', 'sha256')}, 'Actual APK engine member differs from the reviewed selected AAR')
    require({name.split('/')[1] for name in entries if name.startswith('lib/')} == {'armeabi-v7a', 'arm64-v8a', 'x86_64'}, 'All three real selected engine ABIs required')
    require(all(len([name for name in entries if name.startswith('lib/' + abi + '/')]) == 15
                and 'lib/' + abi + '/libxul.so' in entries for abi in ('armeabi-v7a', 'arm64-v8a', 'x86_64')),
            'Each selected ABI must retain all15 native payloads including libxul')
    license_page = scope['licensePage']
    require(license_page == {'path': 'chrome/toolkit/content/global/license.html', 'bytes': 303455,
                            'sha256': 'fd93b9201bf88b85a5b978348111ea864fd4016a492a579ac5f6db3c843849a5'},
            'The full verified license page must remain intact in the test engine')
    require(OMNI.verify_apk_license(directory / UNSIGNED, license_page) == license_page,
            'Actual unsigned APK full license page differs')
    return build, scope


def validate_filter_native(directory, receipt, unsigned_apk):
    require(receipt.get('filterInstrumentationSelector') == FILTER.SELECTOR,
            'Exact installed all-site filter method required')
    raw = (directory / FILTER.LOG).read_bytes()
    FILTER.verify_instrumentation(raw)
    require(receipt.get('filterInstrumentation') == {'file': FILTER.LOG, 'size': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}, 'Original network filter instrumentation binding differs')
    proof_raw = (directory / FILTER.PROOF).read_bytes()
    require(receipt.get('filterProof') == {'file': FILTER.PROOF, 'size': len(proof_raw),
            'sha256': hashlib.sha256(proof_raw).hexdigest()}, 'Original network filter proof binding differs')
    require(proof_raw == (directory / 'screens/home54-evidence' / FILTER.PROOF).read_bytes(),
            'Host/native network filter mirror differs')
    review = FILTER.verify_filter_evidence(FILTER.decode_json(proof_raw), FILTER.apk_asset_digests(unsigned_apk))
    require(receipt.get('filterReview') == review, 'Independent real network filter review differs')
    return review


def validate_music(directory, receipt):
    selector = 'black.mouse.home.HomeMediaPlaybackNativeTest#systemMediaControlsOnly'
    log = (directory / 'home67-media-instrumentation.txt').read_text()
    require(receipt.get('mediaShortcut', {}).get('selector') == selector
            and re.findall(r'(?m)^OK \((\d+) tests?\)\s*$', log) == ['1']
            and not re.search('FAILURES!!!|Process crashed|INSTRUMENTATION_ABORTED', log),
            'Installed system media instrumentation must pass')
    proof = read_json(directory / 'home67-system-media.json')
    require(proof.get('schema') == 'mouse-home67-system-media/v1'
            and all(proof.get(k) is True for k in ('passed', 'sameDocument', 'notification', 'noOverlay',
                       'noteReturnedToSource', 'screenOffPauseResume', 'localHttpFixture'))
            and proof['physicalPhoneVerified'] is False and proof['systemUiTapVerified'] is False
            and proof['windowId'] != proof['readerWindowId'] and proof['pageLoads'] == 1,
            'Real source window, notification and display-off media proof required')
    for ext in ('png', 'xml'):
        path = directory / ('home67-media-home.' + ext)
        require(proof['capture'][ext]['sha256'] == digest(path), 'Media capture hash differs')
    x, y, right, bottom = proof['fieldBounds']
    a, b, c, d = proof['noteBounds']
    require(x <= proof['addressBounds'][2] <= a < c <= right and y <= b < d <= bottom
            and proof['gridBounds'][3] <= b, 'Music note must be inside the field after the address')
    frames = [proof[k] for k in ('start', 'beforeTap', 'afterTap', 'locked', 'beforePause', 'paused', 'resumed')]
    require(len({row['loadId'] for row in frames}) == 1 and frames[5]['paused'] is True
            and all(frames[i]['paused'] is False for i in (0, 1, 2, 3, 4, 6))
            and all(frames[i+1]['timeSeconds'] > frames[i]['timeSeconds'] + 1 for i in (0, 1, 3, 5)),
            'The same HTML audio clock must advance across Home, return, screen off and resume')


def validate_native(pin, directory, scope, unsigned_apk):
    receipt = read_json(directory / 'source-check-receipt.json')
    require(receipt.get('schema') == 'mouse-home206-test-native/v1' and receipt.get('source') == pin['source']
            and str(receipt.get('run')) == str(pin['run']) and str(receipt.get('attempt')) == str(pin['attempt'])
            and receipt.get('passed') is True and receipt.get('releaseMode') == 'test' and receipt.get('customEngine') is True
            and receipt.get('productionQualified') is False and receipt.get('fullAcceptance') is False and receipt.get('physicalPhoneVerified') is False
            and receipt.get('engine') == pin['engine'] and receipt.get('diagnosticsComplete') is True and receipt.get('failedStages') == [],
            'Complete actual test native receipt and honest engine scope required')
    require(receipt.get('apks') == {scope[key]['file']: scope[key] for key in ('debug', 'instrumentation')}, 'Native tested APKs differ from the exact source build')
    require(receipt.get('testScope') == {'file': 'test-scope.json', **pin['artifacts']['unsigned']['files']['test-scope.json']}
            and receipt.get('unsignedTestApk') == scope['unsigned'], 'Native receipt must bind the exact original unsigned test scope')
    validate_filter_native(directory, receipt, unsigned_apk)
    validate_music(directory, receipt)
    selector = 'black.mouse.home.HomePullRefresh63NativeTest#nativePullRefreshRespectsPageOwnership'
    require(receipt.get('instrumentationSelector') == selector, 'Exact installed gesture method required')
    raw = (directory / 'pull-refresh63-instrumentation.txt').read_bytes()
    require(0 < len(raw) <= 8 * 1024**2, 'Bounded complete original instrumentation required')
    text = raw.decode('utf-8')
    require(re.findall(r'(?m)^OK \((\d+) tests?\)\s*$', text) == ['1']
            and set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: class=(\S+)\s*$', text)) == {selector.split('#')[0]}
            and set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', text)) == {selector.split('#')[1]}
            and not re.search(r'FAILURES!!!|INSTRUMENTATION_FAILED|Process crashed|INSTRUMENTATION_ABORTED', text), 'Original installed gesture instrumentation did not pass')
    require(receipt.get('instrumentation') == {'file': 'pull-refresh63-instrumentation.txt', 'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}, 'Original instrumentation byte binding differs')
    proof = PULL.decode_json((directory / 'home63-pull-refresh.json').read_bytes())
    for name in PULL.FILES | {'home63-pull-refresh.json'}:
        require((directory / name).read_bytes() == (directory / 'screens/home54-evidence' / name).read_bytes(), 'Host/native gesture mirror differs')
    review = PULL.verify_pull_refresh(proof, lambda name: (directory / name).read_bytes(), BASE.glass_helper().decode_compositor_png)
    require(review.get('passed') is True and receipt.get('review') == review, 'Independent seven-gesture review differs')
    ui_selector = 'black.mouse.home.HomeSimplify64NativeTest#simplifiedInterfaceAndPrivateState'
    require(receipt.get('interfaceInstrumentationSelector') == ui_selector, 'Exact installed Android206 interface/private-state method required')
    raw = (directory / 'home64-interface-instrumentation.txt').read_bytes()
    require(0 < len(raw) <= 8 * 1024**2, 'Bounded complete interface instrumentation required')
    text = raw.decode('utf-8')
    require(re.findall(r'(?m)^OK \((\d+) tests?\)\s*$', text) == ['1']
            and set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: class=(\S+)\s*$', text)) == {ui_selector.split('#')[0]}
            and set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', text)) == {ui_selector.split('#')[1]}
            and not re.search(r'FAILURES!!!|INSTRUMENTATION_FAILED|Process crashed|INSTRUMENTATION_ABORTED', text),
            'Original installed Android206 interface instrumentation did not pass')
    require(receipt.get('interfaceInstrumentation') == {'file': 'home64-interface-instrumentation.txt',
            'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}, 'Original interface instrumentation binding differs')
    proof_raw = (directory / 'home64-simplify.json').read_bytes()
    require(receipt.get('interfaceProof') == {'file': 'home64-simplify.json', 'size': len(proof_raw),
            'sha256': hashlib.sha256(proof_raw).hexdigest()}, 'Original interface proof binding differs')
    for name in INTERFACE.UI_SCREENSHOTS | {'home64-simplify.json'}:
        require((directory / name).read_bytes() == (directory / 'screens/home54-evidence' / name).read_bytes(),
                'Host/native interface mirror differs')
    ui_review = INTERFACE.verify_interface_evidence(PULL.decode_json(proof_raw),
        lambda name: (directory / name).read_bytes(), BASE.glass_helper().decode_compositor_png)
    require(receipt.get('interfaceReview') == ui_review, 'Independent exact Android206 interface/private-state review differs')
    storage_selector = 'black.mouse.home.HomePrivateState64NativeTest#privateVisitsNeverEnterDiskAndClosingTheLastWindowReturnsToNormal'
    require(receipt.get('privateStorageInstrumentationSelector') == storage_selector, 'Exact installed private storage method required')
    raw = (directory / 'home64-private-storage-instrumentation.txt').read_bytes()
    require(0 < len(raw) <= 8 * 1024**2, 'Bounded complete private storage instrumentation required')
    text = raw.decode('utf-8')
    require(re.findall(r'(?m)^OK \((\d+) tests?\)\s*$', text) == ['1']
            and set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: class=(\S+)\s*$', text)) == {storage_selector.split('#')[0]}
            and set(re.findall(r'(?m)^INSTRUMENTATION_STATUS: test=(\S+)\s*$', text)) == {storage_selector.split('#')[1]}
            and not re.search(r'FAILURES!!!|INSTRUMENTATION_FAILED|Process crashed|INSTRUMENTATION_ABORTED', text),
            'Original installed private storage instrumentation did not pass')
    require(receipt.get('privateStorageInstrumentation') == {'file': 'home64-private-storage-instrumentation.txt',
            'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}, 'Original private storage instrumentation binding differs')
    return receipt


def stage(pin, out):
    stamp = read_json(out / 'prepared.json'); reviewed = read_json(out / 'reviewed-pin.json')
    require(stamp == {'schema': 'mouse-home206-test-prepared/v1', 'pinSHA256': hashlib.sha256(json.dumps(reviewed, sort_keys=True).encode()).hexdigest()}, 'Prepared test pin changed')
    require(source_pin(reviewed) == source_pin(pin) and reviewed['signedPreflight'] is None, 'Test signing source changed after preparation')
    for kind, item in pin['artifacts'].items():
        verify_members(out / 'input' / kind, item['files'])
    _, scope = validate_build(pin, out / 'input/unsigned')
    validate_native(pin, out / 'input/native', scope, out / 'input/unsigned' / UNSIGNED)
    return stamp


def prepare(pin, pin_path, out):
    require(not out.exists() or not any(out.iterdir()), 'Fresh private test publisher stage required')
    out.mkdir(parents=True, exist_ok=True)
    proof = provenance(pin)
    for kind, item in pin['artifacts'].items():
        archive = out / (kind + '.zip')
        with archive.open('xb') as stream:
            result = subprocess.run(['gh', 'api', f'repos/{SOURCE_REPO}/actions/artifacts/{item["id"]}/zip', '--method', 'GET'], stdout=stream, stderr=subprocess.DEVNULL, timeout=900)
        require(result.returncode == 0, 'Exact original test source archive download failed')
        extract_artifact(archive, item, out / 'input' / kind)
    _, scope = validate_build(pin, out / 'input/unsigned')
    validate_native(pin, out / 'input/native', scope, out / 'input/unsigned' / UNSIGNED)
    write_json(out / 'source-provenance.json', proof)
    shutil.copyfile(pin_path, out / 'reviewed-pin.json')
    write_json(out / 'prepared.json', {'schema': 'mouse-home206-test-prepared/v1', 'pinSHA256': hashlib.sha256(json.dumps(pin, sort_keys=True).encode()).hexdigest()})


# Only this private import is adapted. Signing and payload/signature validation
# execute their unchanged implementation after the explicit test contract above.
BASE.stage = stage
sign, verify_signed = BASE.sign, BASE.verify_signed


def signed_smoke(pin, out, sdk):
    return UI.signed_smoke(pin, out, sdk, SimpleNamespace(**globals()))


def verify_signed_acceptance(pin, out, sdk):
    return UI.verify_signed_observations(pin, out, verify_signed(pin, out, sdk), SimpleNamespace(**globals()))


def verify_release(release, channel_revision, files, notes, draft):
    require(release.get('tag_name') == TAG and release.get('target_commitish') == channel_revision and release.get('draft') is draft
            and release.get('prerelease') is True and release.get('body') == notes and release.get('name') == RELEASE_NAME,
            'Exact test release identity and disclosure required')
    assets = release['assets']
    require(len(assets) == len(PAYLOAD_FILES) and {asset['name'] for asset in assets} == PAYLOAD_FILES, 'Immutable test release asset set differs')
    for asset in assets:
        expected = files[asset['name']]
        require(asset['state'] == 'uploaded' and asset['size'] == expected['size'] and asset.get('digest') == 'sha256:' + expected['sha256'], 'Published test asset bytes differ')
        if not draft:
            require(asset['browser_download_url'] == f'https://github.com/{RELEASE_REPO}/releases/download/{TAG}/{asset["name"]}', 'Updater requires the exact public asset URL')


def activate_feed(pin, release, files, out):
    base = f'repos/{RELEASE_REPO}'
    parent = api(f'{base}/git/ref/heads/main')['object']['sha']
    commit = api(f'{base}/git/commits/{parent}')
    before = BASE.leaf_map(api(f'{base}/git/trees/{commit["tree"]["sha"]}?recursive=1'))
    BASE.require_existing_feed(pin, parent, before)
    apk = next(asset for asset in release['assets'] if asset['name'] == APK)
    value = {'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': PACKAGE, 'versionCode': CODE, 'version': VERSION,
             'url': apk['browser_download_url'], 'size': files[APK]['size'], 'digest': 'sha256:' + files[APK]['sha256'], 'minSdk': 26, 'targetSdk': 35,
             'signerSha256': SIGNER, 'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'],
             'publishedAt': release['published_at'], 'prerelease': True, 'releaseMode': 'test', 'customEngine': True,
             'productionQualified': False, 'physicalPhoneVerified': False, 'fullAcceptance': False,
             'actualSignedApkEmulatorVerified': True, 'notes': '\n'.join(pin['changes'])}
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()
    blob = api(f'{base}/git/blobs', 'POST', {'content': BASE.base64.b64encode(raw).decode(), 'encoding': 'base64'})
    tree = api(f'{base}/git/trees', 'POST', {'base_tree': commit['tree']['sha'], 'tree': [{'path': FEED, 'mode': '100644', 'type': 'blob', 'sha': blob['sha']}]})
    after = BASE.leaf_map(api(f'{base}/git/trees/{tree["sha"]}?recursive=1'))
    require({key: value for key, value in after.items() if key != FEED} == {key: value for key, value in before.items() if key != FEED}
            and after.get(FEED) == ('100644', 'blob', blob['sha']), 'Other platform feeds or repository files changed')
    candidate = api(f'{base}/git/commits', 'POST', {'message': 'Publish owner-requested Mouse Android206 test through existing updater', 'tree': tree['sha'], 'parents': [parent]})
    require([entry['sha'] for entry in candidate['parents']] == [parent], 'Unexpected channel commit parent')
    write_json(out / 'feed-intent.json', {'expectedParent': parent, 'commit': candidate['sha'], 'onlyChangedPath': FEED,
                                       'previousFeed': pin['existingFeed'], 'previousFeedVerified': True, 'feed': value})
    require(api(f'{base}/git/ref/heads/main')['object']['sha'] == parent, 'Main changed before test feed update; re-review its fresh parent')
    api(f'{base}/git/refs/heads/main', 'PATCH', {'sha': candidate['sha'], 'force': False})
    item = api(f'{base}/contents/{FEED}?ref={candidate["sha"]}')
    require(item['sha'] == blob['sha'] and BASE.base64.b64decode(item['content']) == raw, 'Committed test feed bytes differ')
    url = f'https://raw.githubusercontent.com/{RELEASE_REPO}/main/{FEED}?mouse206test={candidate["sha"]}'
    observed = None
    for attempt in range(6):
        try:
            observed, data = public_get(url, 65536)
            if data == raw:
                break
        except (BASE.urllib.error.URLError, ValueError):
            pass
        BASE.time.sleep(5)
    else:
        raise ValueError('Public test feed readback pending; do not claim Update-button availability')
    return {'commit': candidate['sha'], 'expectedParent': parent, 'onlyChangedPath': FEED, 'allOtherLeavesPreserved': True,
            'previousFeed': pin['existingFeed'], 'previousFeedVerified': True, 'publicReadback': observed, 'feed': value}


def publish(pin, out, sdk):
    meta = verify_signed_acceptance(pin, out, sdk)
    preflight_helper().verify_restored(pin, out, meta)
    publisher = run(['git', 'rev-parse', 'HEAD']).stdout.decode().strip()
    require(re.fullmatch('[0-9a-f]{40}', publisher) and publisher == os.environ.get('GITHUB_SHA') and os.environ.get('GITHUB_REPOSITORY') == RELEASE_REPO
            and os.environ.get('GITHUB_REF') == 'refs/heads/' + PUBLISHER_BRANCH, 'Exact isolated test publisher checkout required')
    require(not run(['git', 'status', '--porcelain', '--untracked-files=no']).stdout.strip(), 'Test publisher checkout has tracked edits')
    write_json(out / 'source-provenance-final.json', provenance(pin))
    BASE.public_services(pin, out); BASE.require_unused_tag()
    base = f'repos/{RELEASE_REPO}'
    parent = api(f'{base}/git/ref/heads/main')['object']['sha']
    BASE.require_existing_feed(pin, parent, BASE.leaf_map(api(f'{base}/git/trees/{parent}?recursive=1')))
    release_dir = out / 'release'
    verification = {'schema': 'mouse-home206-test-release/v1', 'releaseMode': 'test', 'applicationId': PACKAGE, 'version': VERSION, 'versionCode': CODE,
                    'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'], 'sourceArtifacts': pin['artifacts'],
                    'publisher': publisher, 'publisherRun': os.environ.get('GITHUB_RUN_ID'), 'publisherAttempt': os.environ.get('GITHUB_RUN_ATTEMPT'),
                    **meta, 'engine': pin['engine'], 'customEngine': True, 'productionQualified': False, 'fullAcceptance': False,
                    'actualSignedApkEmulatorVerified': True, 'actualSigned74To206UpgradeVerified': True,
                    'productionUpgradeFromCode': 804, 'productionUpgradeToCode': 806, 'inAppUpdaterVerifiedBeforePublication': False,
                    'upgradePreservesWindowsBookmarksThemeAndSiteData': True,
                    'actualSevenGesturesVerifiedOnSourceDebugApk': True, 'sourceNativeStageCount': 1,
                    'fullProductionNativeSuiteVerified': False, 'physicalPhoneVerified': False, 'physicalTvVerified': False,
                    'signedPreflight': pin['signedPreflight'], 'nextUpdateRequiresHigherVersionAndCode': True}
    write_json(release_dir / 'verification.json', verification)
    with zipfile.ZipFile(release_dir / 'mouse-home206-evidence.zip', 'x', zipfile.ZIP_DEFLATED) as bundle:
        roots = ('reviewed-pin.json', 'publication-pin.json', 'signed-preflight.json', 'preflight-origin.json',
                 'source-provenance.json', 'source-provenance-final.json', 'unsigned-entry-sha256.json', 'public-services.json')
        for name in roots:
            bundle.write(out / name, name)
        for folder in ('signed', 'input/unsigned', 'input/native'):
            for path in sorted((out / folder).rglob('*')):
                if path.is_file() and path.name != UNSIGNED:
                    bundle.write(path, path.relative_to(out).as_posix())
    sums = ''.join(digest(release_dir / name) + '  ' + name + '\n' for name in sorted(PAYLOAD_FILES - {'SHA256SUMS.txt'}))
    (release_dir / 'SHA256SUMS.txt').write_text(sums)
    files = {name: {'size': (release_dir / name).stat().st_size, 'sha256': digest(release_dir / name)} for name in PAYLOAD_FILES}
    notes = '\n\n'.join(pin['changes']) + '\n\nПроверена подпись и установка поверх 6.0.204 с сохранением данных на эмуляторе. Полная приёмка и проверка физического телефона ещё не завершены.'
    receipt = {'schema': 'mouse-home206-test-publication/v1', 'source': pin['source'], 'publisher': publisher, 'files': files,
               'releaseMode': 'test', 'productionQualified': False, 'published': False, 'feedAdvanced': False}
    write_json(out / 'receipt.json', receipt)
    # Tag the exact pre-update channel revision. The publisher and application
    # commits are separately pinned by verification.json and the release receipt.
    notes += '\n\nSource: ' + pin['source'] + '\nPublisher: ' + publisher + '\nChannel base: ' + parent
    created = api(f'{base}/releases', 'POST', {'tag_name': TAG, 'target_commitish': parent, 'name': RELEASE_NAME, 'body': notes,
                                           'draft': True, 'prerelease': True, 'make_latest': 'false'})
    receipt['releaseId'] = created['id']; write_json(out / 'receipt.json', receipt)
    for name in sorted(PAYLOAD_FILES):
        BASE.upload(created['id'], release_dir / name)
    verify_release(api(f'{base}/releases/{created["id"]}'), parent, files, notes, True)
    api(f'{base}/releases/{created["id"]}', 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
    release = api(f'{base}/releases/{created["id"]}'); verify_release(release, parent, files, notes, False)
    require(api(f'{base}/git/ref/tags/{TAG}')['object']['sha'] == parent, 'Immutable test release tag differs')
    receipt['published'] = True; receipt['publicReadback'] = {}; write_json(out / 'receipt.json', receipt)
    for asset in release['assets']:
        observed, _ = public_get(asset['browser_download_url'], files[asset['name']]['size'])
        require({key: observed[key] for key in ('size', 'sha256')} == files[asset['name']]
                and observed.get('anonymousFullGet') is True, 'Full anonymous published test asset bytes differ')
        receipt['publicReadback'][asset['name']] = observed
        write_json(out / 'receipt.json', receipt)
    receipt['channel'] = activate_feed(pin, release, files, out)
    receipt['feedAdvanced'] = True; write_json(out / 'receipt.json', receipt)
    print('MOUSE_HOME206_TEST_SIGNED_BYTES_PUBLISHED_TO_EXISTING_UPDATE_CHANNEL')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('preflight', 'prepare', 'sign', 'smoke', 'upgrade-prepare', 'upgrade', 'preflight-seal', 'publication-prepare', 'publish'), required=True)
    parser.add_argument('--pin', type=Path, default=Path(__file__).with_name('mouse806-android-test-pin.json'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--sdk', type=Path, default=Path(os.environ.get('ANDROID_HOME', '/missing-android-sdk')))
    args = parser.parse_args()
    pin = configure(args.pin, publication=args.phase in ('preflight', 'publication-prepare', 'publish'))
    if args.phase == 'preflight':
        print('MOUSE_HOME206_EXPLICIT_TEST_PIN_ACCEPTED_NO_WRITES'); return
    require(args.output is not None, 'Private test staging directory required')
    module = sys.modules[__name__]
    if args.phase == 'prepare': prepare(pin, args.pin, args.output)
    elif args.phase == 'sign': sign(pin, args.output, args.sdk)
    elif args.phase == 'smoke': signed_smoke(pin, args.output, args.sdk)
    elif args.phase == 'preflight-seal': preflight_helper().seal(pin, args.output, args.sdk, module)
    elif args.phase == 'publication-prepare': preflight_helper().restore(pin, args.pin, args.output, args.sdk, module)
    elif args.phase in ('upgrade-prepare', 'upgrade'):
        meta = verify_signed(pin, args.output, args.sdk)
        if args.phase == 'upgrade-prepare': upgrade_helper().prepare_baseline(args.output, args.sdk, module)
        else: upgrade_helper().run_upgrade(pin, args.output, args.sdk, module, meta)
    else: publish(pin, args.output, args.sdk)


if __name__ == '__main__':
    main()
