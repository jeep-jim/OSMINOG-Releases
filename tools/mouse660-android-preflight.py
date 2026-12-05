#!/usr/bin/env python3
"""Freeze a signed, actually upgraded candidate before Mac publication; restore only exact bytes."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import time

WORKFLOW = '.github/workflows/prepare-mouse660-android-home.yml'
BRANCH = 'mouse/publish60-ui'
JOB = 'Sign and verify production59 to Mouse60'
REPO = 'jeep-jim/OSMINOG-Releases'
LIMIT = 768 * 1024 * 1024
ARCHIVE_LIMIT = 512 * 1024 * 1024
RECEIPT_SCHEMA = 'mouse-home60-signed-preflight/v2'
ANCHOR_SCHEMA = 'mouse-home60-signed-preflight-anchor/v2'
OMITTED_UNSIGNED = 'input/unsigned/Mouse-Home-6.0.60-Android-unsigned.apk'
ROOT_FILES = {'prepared.json', 'reviewed-pin.json', 'source-provenance.json', 'unsigned-entry-sha256.json'}
FOLDERS = ('input/unsigned', 'input/native', 'release', 'signed')


def need(condition, message):
    if not condition:
        raise ValueError(message)


def positive(value):
    return type(value) is int and value > 0


def hex_value(value, length):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{' + str(length) + '}', value) is not None


def safe_file(name):
    if not isinstance(name, str) or not 0 < len(name) <= 240:
        return False
    path = PurePosixPath(name)
    return (not path.is_absolute() and str(path) == name and all(part not in ('', '.', '..') for part in path.parts)
            and '\\' not in name and not re.search(r'[\x00-\x1f\x7f:]', name)
            and not name.lower().endswith(('.jks', '.keystore', '.p12', '.pem', '.key')))


def validate_anchor(anchor):
    need(type(anchor) is dict and set(anchor) == {'schema', 'publisher', 'workflowSha256', 'run', 'attempt', 'job', 'artifact'}
         and anchor['schema'] == ANCHOR_SCHEMA,
         'Exact signed preflight identity is required before publication')
    need(hex_value(anchor['publisher'], 40) and hex_value(anchor['workflowSha256'], 64)
         and all(positive(anchor[key]) for key in ('run', 'attempt', 'job')), 'Invalid signed preflight source/run/job')
    artifact = anchor['artifact']
    need(type(artifact) is dict and set(artifact) == {'id', 'name', 'size', 'sha256', 'files'}, 'Closed signed preflight artifact pin required')
    need(positive(artifact['id']) and positive(artifact['size']) and artifact['size'] < ARCHIVE_LIMIT
         and hex_value(artifact['sha256'], 64) and artifact['name'] == 'mouse-home60-signed-preflight-' + str(anchor['attempt']),
         'Signed preflight artifact identity differs')
    files = artifact['files']
    need(type(files) is dict and OMITTED_UNSIGNED not in files, 'The redundant unsigned APK must be referenced, never archived')
    need(type(files) is dict and 1 <= len(files) <= 6000 and ROOT_FILES | {'signed-preflight.json', 'signed/apk.json',
         'signed/receipt.json', 'signed/upgrade59/receipt.json', 'release/Mouse-Home-6.0.60-Android.apk'} <= set(files),
         'All signed/source/upgrade evidence must be pinned')
    for name, record in files.items():
        need(safe_file(name) and (name in ROOT_FILES | {'signed-preflight.json'} or any(name.startswith(folder + '/') for folder in FOLDERS)),
             'Foreign or unsafe signed preflight member')
        need(type(record) is dict and set(record) == {'size', 'sha256'} and type(record['size']) is int
             and 0 <= record['size'] <= LIMIT and hex_value(record['sha256'], 64), 'Exact signed preflight member bytes required')
    need(sum(record['size'] for record in files.values()) <= LIMIT, 'Signed preflight expands beyond the reviewed limit')
    return anchor


def unsigned_reference(pin, publisher):
    """The sole omitted path is bound to the complete successful source ZIP."""
    source = pin['artifacts']['unsigned']
    need(OMITTED_UNSIGNED == 'input/unsigned/' + publisher.UNSIGNED, 'Unexpected unsigned APK identity')
    need(positive(source['size']) and source['size'] < ARCHIVE_LIMIT, 'Unsigned source ZIP must fit the full review download bound')
    return {'path': OMITTED_UNSIGNED, 'repository': publisher.SOURCE_REPO, 'source': pin['source'],
            'run': pin['run'], 'attempt': pin['attempt'],
            'artifact': {key: source[key] for key in ('job', 'id', 'size', 'sha256')},
            'member': {'name': publisher.UNSIGNED, **source['files'][publisher.UNSIGNED]}}


def source_transport_members(pin):
    return {'input/' + kind + '/' + name: record for kind, artifact in pin['artifacts'].items()
            for name, record in artifact['files'].items() if 'input/' + kind + '/' + name != OMITTED_UNSIGNED}


def validate_source_transport(pin, files):
    actual = {name: record for name, record in files.items() if name.startswith('input/')}
    need(actual == source_transport_members(pin), 'Only the exact unsigned APK may be omitted from source evidence')


def validate_uploaded_artifact(artifact, ident, run, attempt, publisher):
    need(positive(ident) and positive(run) and positive(attempt) and hex_value(publisher, 40), 'Exact upload identity required')
    need(artifact.get('id') == ident and artifact.get('name') == 'mouse-home60-signed-preflight-' + str(attempt)
         and artifact.get('expired') is False and artifact.get('workflow_run', {}).get('id') == run
         and artifact.get('workflow_run', {}).get('head_sha') == publisher, 'Uploaded preparation artifact identity differs')
    need(positive(artifact.get('size_in_bytes')) and artifact['size_in_bytes'] < ARCHIVE_LIMIT,
         'Uploaded preparation ZIP exceeds the full review download bound')
    need(isinstance(artifact.get('digest'), str) and re.fullmatch('sha256:[0-9a-f]{64}', artifact['digest']),
         'Uploaded preparation ZIP digest missing')
    return artifact['size_in_bytes']


def upload_http_response(stdout, stderr):
    """Read only HTTP codes, never echo remote bodies, headers or CLI errors."""
    text = lambda value: value.decode('utf-8', errors='replace') if isinstance(value, bytes) else (value or '')
    stdout, stderr = text(stdout).replace('\r\n', '\n'), text(stderr)
    headers, separator, body = stdout.partition('\n\n')
    match = re.match(r'^HTTP/[0-9.]+ ([1-5][0-9]{2})(?: [^\n]*)?(?:\n|$)', headers)
    header_status = int(match[1]) if match else None
    error_statuses = {int(value) for value in re.findall(r'(?m)^gh: [^\r\n]*\(HTTP ([1-5][0-9]{2})\)\s*$', stderr)}
    statuses = error_statuses | ({header_status} if header_status is not None else set())
    return (next(iter(statuses)) if len(statuses) == 1 else None,
            len(statuses) > 1, body if header_status is not None and separator else None)


def verify_uploaded_artifact(ident, run, attempt, publisher):
    """Bounded GET-only observation after upload; all signing gates remain separate."""
    need(positive(ident) and positive(run) and positive(attempt) and hex_value(publisher, 40), 'Exact upload identity required')
    expected = {'repository': REPO, 'artifact': ident, 'name': 'mouse-home60-signed-preflight-' + str(attempt),
                'run': run, 'attempt': attempt, 'publisher': publisher}
    endpoint = f'repos/{REPO}/actions/artifacts/{ident}'
    command = ['gh', 'api', endpoint, '--hostname', 'github.com', '--method', 'GET', '--include']
    started = time.monotonic()
    deadline = started + 45
    for number in range(1, 5):
        observation = {'schema': 'mouse-home60-upload-observation/v1', 'expected': expected, 'readAttempt': number,
                       'returncode': None, 'timeout': False, 'httpStatus': None, 'retry': False}
        remaining = deadline - time.monotonic()
        stdout, stderr, client_error = b'', b'', False
        if remaining > 0:
            try:
                result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, timeout=min(10, remaining))
                stdout, stderr = result.stdout, result.stderr
                observation['returncode'] = result.returncode
            except subprocess.TimeoutExpired as error:
                stdout, stderr = error.stdout or b'', error.stderr or b''
                observation['timeout'] = True
            except OSError:
                client_error = True
        observation.update(stdoutBytes=len(stdout), stderrBytes=len(stderr))
        # Bound diagnostic/JSON parsing; a remote message can never become a log line.
        oversized = len(stdout) > 65536 or len(stderr) > 65536
        status, conflict, body = upload_http_response(stdout, stderr) if not oversized else (None, False, None)
        observation['httpStatus'] = status
        transient = status in (404, 408, 429) or status is not None and 500 <= status <= 599
        size = None
        if remaining <= 0:
            outcome = 'deadline-exhausted'
        elif oversized:
            outcome = 'oversized-response'
        elif conflict:
            outcome = 'conflicting-http-status'
        elif client_error:
            outcome = 'client-error'
        elif status is not None and status != 200 and not transient:
            outcome = 'permanent-http-error'
        elif observation['timeout'] or transient:
            outcome = 'transport-timeout' if observation['timeout'] else 'transient-http-error'
            observation['retry'] = True
        elif observation['returncode'] != 0 or status != 200 or body is None:
            outcome = 'unknown-read-failure'
        else:
            try:
                artifact = json.loads(body)
                need(type(artifact) is dict, 'Artifact metadata must be an object')
                size = validate_uploaded_artifact(artifact, ident, run, attempt, publisher)
                outcome = 'verified'
            except (ValueError, TypeError, AttributeError, KeyError):
                outcome = 'invalid-metadata'
        now = time.monotonic()
        observation['elapsedMs'] = round((now - started) * 1000)
        if now >= deadline:
            outcome, size, observation['retry'] = 'deadline-exhausted', None, False
        elif observation['retry']:
            delay = 2 ** (number - 1)
            if number == 4 or now + delay >= deadline:
                outcome, observation['retry'] = 'retry-budget-exhausted', False
            else:
                observation['retryDelaySeconds'] = delay
        observation['outcome'] = outcome
        print('MOUSE_HOME60_UPLOAD_OBSERVATION ' + json.dumps(observation, sort_keys=True), flush=True)
        if outcome == 'verified':
            return size
        need(observation['retry'], 'Uploaded artifact metadata verification failed: ' + outcome)
        time.sleep(observation['retryDelaySeconds'])


def identity():
    value = {'publisher': os.environ.get('GITHUB_SHA'), 'run': os.environ.get('GITHUB_RUN_ID'),
             'attempt': os.environ.get('GITHUB_RUN_ATTEMPT')}
    need(os.environ.get('GITHUB_REPOSITORY') == REPO and os.environ.get('GITHUB_REF') == 'refs/heads/' + BRANCH
         and hex_value(value['publisher'], 40) and all(isinstance(value[key], str) and re.fullmatch('[1-9][0-9]*', value[key])
                                                     for key in ('run', 'attempt')), 'Trusted exact preflight workflow identity required')
    value['run'], value['attempt'] = int(value['run']), int(value['attempt'])
    value['workflowSha256'] = hashlib.sha256(Path(WORKFLOW).read_bytes()).hexdigest()
    return value


def members(out, publisher):
    paths = {out / name for name in ROOT_FILES}
    for folder in FOLDERS:
        paths.update(path for path in (out / folder).rglob('*') if path.is_file())
    need(paths and all(path.is_file() and not path.is_symlink() for path in paths), 'Preflight evidence missing or symlinked')
    need(not any(path.is_symlink() for folder in FOLDERS for path in (out / folder).rglob('*')), 'Preflight symlink refused')
    return {path.relative_to(out).as_posix(): {'size': path.stat().st_size, 'sha256': publisher.digest(path)}
            for path in sorted(paths) if path.relative_to(out).as_posix() != OMITTED_UNSIGNED}


def verify_receipt(pin, out, meta, publisher, anchor=None, source_binary_present=True):
    receipt = publisher.read_json(out / 'signed-preflight.json')
    need(receipt.get('schema') == RECEIPT_SCHEMA and receipt.get('passed') is True
         and receipt.get('published') is False and receipt.get('feedAdvanced') is False
         and receipt.get('physicalPhoneVerified') is False and receipt.get('physicalTvVerified') is False
         and receipt.get('fullAcceptance') is False,
         'A successful preparation receipt with no publication is required')
    need(receipt.get('sourcePinSHA256') == hashlib.sha256(json.dumps(publisher.source_pin(pin), sort_keys=True).encode()).hexdigest()
         and receipt.get('candidate') == meta and receipt.get('baseline') == pin['upgradeBaseline']
         and receipt.get('actualSigned59To60UpgradeVerified') is True and receipt.get('actualSignedApkEmulatorVerified') is True,
         'Preparation source, signed bytes or actual upgrade binding changed')
    reference = unsigned_reference(pin, publisher)
    need(receipt.get('omittedSourceBinary') == reference, 'Omitted unsigned APK source binding differs')
    binary = out / OMITTED_UNSIGNED
    if source_binary_present:
        need(binary.is_file() and not binary.is_symlink() and binary.stat().st_size == reference['member']['size']
             and publisher.digest(binary) == reference['member']['sha256'], 'Exact original unsigned APK was not restored')
    else:
        need(not binary.exists() and not binary.is_symlink(), 'Preflight archive unexpectedly supplied the omitted APK')
    observed = members(out, publisher)
    validate_source_transport(pin, observed)
    need(receipt.get('files') == observed, 'Preparation raw files changed after sealing')
    if anchor is not None:
        need(receipt.get('preparer') == {key: anchor[key] for key in ('publisher', 'run', 'attempt', 'workflowSha256')},
             'Preparation receipt belongs to another workflow/source')
        need(observed == {name: record for name, record in anchor['artifact']['files'].items() if name != 'signed-preflight.json'},
             'Reviewed preparation archive members differ from the sealed receipt')
    return receipt


def seal(pin, out, sdk, publisher):
    need(pin['signedPreflight'] is None and pin['macosPublished'] is None, 'Signing and publication anchors must be separate')
    meta = publisher.verify_signed_acceptance(pin, out, sdk)
    preparer = identity()
    need(publisher.run(['git', 'rev-parse', 'HEAD']).stdout.decode().strip() == preparer['publisher']
         and not publisher.run(['git', 'status', '--porcelain', '--untracked-files=no']).stdout.strip(),
         'Clean exact preparation checkout required')
    publisher.provenance(pin)  # All source jobs/artifacts remain successful and exact.
    receipt = {'schema': RECEIPT_SCHEMA, 'passed': True, 'preparer': preparer,
               'sourcePinSHA256': hashlib.sha256(json.dumps(publisher.source_pin(pin), sort_keys=True).encode()).hexdigest(),
               'candidate': meta, 'baseline': pin['upgradeBaseline'], 'actualSignedApkEmulatorVerified': True,
               'actualSigned59To60UpgradeVerified': True, 'published': False, 'feedAdvanced': False,
               'physicalPhoneVerified': False, 'physicalTvVerified': False, 'fullAcceptance': False, 'files': members(out, publisher),
               'omittedSourceBinary': unsigned_reference(pin, publisher)}
    need(not (out / 'signed-preflight.json').exists(), 'Preparation receipt is immutable')
    publisher.write_json(out / 'signed-preflight.json', receipt)
    verify_receipt(pin, out, meta, publisher)
    print('MOUSE_HOME60_SIGNED_PRODUCTION59_UPGRADE_SEALED_WITHOUT_PUBLICATION')


def provenance(anchor, publisher):
    validate_anchor(anchor)
    base = 'repos/' + REPO + '/actions'
    run = publisher.api(f'{base}/runs/{anchor["run"]}/attempts/{anchor["attempt"]}')
    need(run['id'] == anchor['run'] and run['run_attempt'] == anchor['attempt'] and run['head_sha'] == anchor['publisher']
         and run['path'] == WORKFLOW and run['head_branch'] == BRANCH and run['event'] in ('push', 'workflow_dispatch')
         and run['status'] == 'completed' and run['conclusion'] == 'success'
         and run['repository']['full_name'] == REPO and run['head_repository']['full_name'] == REPO,
         'The exact signed preparation workflow must have completed successfully')
    job = publisher.api(f'{base}/jobs/{anchor["job"]}')
    need(job['id'] == anchor['job'] and job['run_id'] == anchor['run'] and job['run_attempt'] == anchor['attempt']
         and job['head_sha'] == anchor['publisher'] and job['name'] == JOB and job['labels'] == ['ubuntu-22.04']
         and job['status'] == 'completed' and job['conclusion'] == 'success', 'Exact signed preparation job did not pass')
    expected = anchor['artifact']
    artifact = publisher.api(f'{base}/artifacts/{expected["id"]}')
    owner = artifact['workflow_run']
    need(artifact['id'] == expected['id'] and artifact['name'] == expected['name'] and artifact['expired'] is False
         and artifact['size_in_bytes'] == expected['size'] and artifact.get('digest') == 'sha256:' + expected['sha256']
         and owner['id'] == anchor['run'] and owner['head_sha'] == anchor['publisher']
         and owner['repository_id'] == run['repository']['id'] and owner['head_repository_id'] == run['head_repository']['id']
         and job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'],
         'Signed preparation artifact must belong to the exact successful job attempt')
    info, _ = publisher.public_get(f'https://raw.githubusercontent.com/{REPO}/{anchor["publisher"]}/{WORKFLOW}', 128 * 1024)
    need(info['sha256'] == anchor['workflowSha256'], 'Preparation workflow bytes changed')
    return {'anchor': anchor, 'run': run, 'job': job, 'artifact': artifact}


def restore(pin, pin_path, out, sdk, publisher):
    need(not out.exists() or not any(out.iterdir()), 'Fresh publication stage required')
    out.mkdir(parents=True, exist_ok=True)
    anchor = validate_anchor(pin['signedPreflight'])
    origin = provenance(anchor, publisher)
    item = anchor['artifact']
    validate_source_transport(pin, item['files'])
    archive = out / 'signed-preflight.zip'
    with archive.open('xb') as stream:
        result = subprocess.run(['gh', 'api', f'repos/{REPO}/actions/artifacts/{item["id"]}/zip', '--method', 'GET'],
                                stdout=stream, stderr=subprocess.DEVNULL, timeout=900)
    need(result.returncode == 0, 'Exact signed preparation artifact download failed')
    publisher.extract_artifact(archive, item, out)
    reviewed = publisher.configure(out / 'reviewed-pin.json', publication=False)
    need(publisher.source_pin(reviewed) == publisher.source_pin(pin), 'Immutable signing source pin differs')
    verify_receipt(pin, out, publisher.read_json(out / 'signed/apk.json'), publisher, anchor, source_binary_present=False)
    source_proof = publisher.provenance(pin)
    origin['restoredUnsignedSource'] = restore_unsigned(pin, out, publisher, source_proof)
    meta = publisher.verify_signed_acceptance(pin, out, sdk)
    verify_receipt(pin, out, meta, publisher, anchor)
    publisher.write_json(out / 'preflight-origin.json', origin)
    shutil.copyfile(pin_path, out / 'publication-pin.json')
    publisher.verify_macos_order(pin, out, fresh=True)
    print('MOUSE_HOME60_EXACT_PREPARED_SIGNED_BYTES_AND_MAC_FIRST_PUBLICATION_VERIFIED')


def restore_unsigned(pin, out, publisher, source_proof):
    reference = unsigned_reference(pin, publisher)
    destination = out / OMITTED_UNSIGNED
    need(not destination.exists() and not destination.is_symlink(), 'Unsigned restoration cannot replace an existing file')
    source = pin['artifacts']['unsigned']
    archive = out / 'source-unsigned.zip'
    with archive.open('xb') as stream:
        result = subprocess.run(['gh', 'api', f'repos/{publisher.SOURCE_REPO}/actions/artifacts/{source["id"]}/zip', '--method', 'GET'],
                                stdout=stream, stderr=subprocess.DEVNULL, timeout=900)
    need(result.returncode == 0, 'Exact unsigned source artifact download failed')
    directory = out / 'restored-source/unsigned'
    publisher.extract_artifact(archive, source, directory)
    for name in source['files']:
        if name != publisher.UNSIGNED:
            retained = out / 'input/unsigned' / name
            need(retained.is_file() and not retained.is_symlink() and retained.read_bytes() == (directory / name).read_bytes(),
                 'Restored source metadata differs from the sealed evidence')
    with (directory / publisher.UNSIGNED).open('rb') as stream, destination.open('xb') as target:
        shutil.copyfileobj(stream, target, 1024 * 1024)
    publisher.verify_members(out / 'input/unsigned', source['files'])
    return {'schema': 'mouse-home60-unsigned-source-restoration/v1', 'reference': reference,
            'sourceProvenance': source_proof, 'allSourceMembersVerified': True,
            'retainedMetadataByteIdentical': True, 'restoredMember': source['files'][publisher.UNSIGNED]}


def verify_restored(pin, out, meta):
    # Imported lazily so this helper is also usable by standalone contract tests.
    import importlib.util
    spec = importlib.util.spec_from_file_location('mouse60_preflight_publisher_reader', Path(__file__).with_name('mouse660-android-publish.py'))
    publisher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(publisher)
    validate_anchor(pin['signedPreflight'])
    need(publisher.read_json(out / 'publication-pin.json') == pin, 'Final publication pin changed')
    origin = publisher.read_json(out / 'preflight-origin.json')
    need(origin.get('anchor') == pin['signedPreflight'], 'Preparation artifact origin changed')
    restored = origin.get('restoredUnsignedSource', {})
    need(restored.get('schema') == 'mouse-home60-unsigned-source-restoration/v1'
         and restored.get('reference') == unsigned_reference(pin, publisher)
         and restored.get('allSourceMembersVerified') is True and restored.get('retainedMetadataByteIdentical') is True
         and restored.get('restoredMember') == pin['artifacts']['unsigned']['files'][publisher.UNSIGNED],
         'Original unsigned source artifact restoration proof missing')
    return verify_receipt(pin, out, meta, publisher, pin['signedPreflight'])


def validate_before_macos(receipt, anchor, source):
    validate_anchor(anchor)
    need(hex_value(source, 40), 'Exact shared source required before Mac publication')
    member = anchor['artifact']['files'].get('release/Mouse-Home-6.0.60-Android.apk')
    expected = {'name': 'Mouse-Home-6.0.60-Android.apk', **member,
                'signerSha256': 'd0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf'}
    need(type(receipt) is dict and set(receipt) == {'schema', 'passed', 'source', 'anchor', 'package',
         'signedUpgradeVerified', 'fileOnlyNativeVerified', 'preparedSignedBytesVerified', 'physicalPhoneVerified', 'fullAcceptance'},
         'Closed Android preparation binding required')
    need(receipt.get('schema') == 'mouse-home60-before-macos/v1' and receipt.get('source') == source
         and receipt.get('anchor') == anchor and receipt.get('package') == expected,
         'Mac must use the exact reviewed signed Android package and shared source')
    need(all(receipt.get(key) is True for key in ('passed', 'signedUpgradeVerified', 'fileOnlyNativeVerified', 'preparedSignedBytesVerified'))
         and receipt.get('physicalPhoneVerified') is False and receipt.get('fullAcceptance') is False,
         'Actual bounded signed preparation is required before Mac publication')
    return receipt


def verify_before_macos(anchor, source, directory):
    """Read exact signed preparation first; no signing, releases or feed mutations."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('mouse60_android_before_mac', Path(__file__).with_name('mouse660-android-publish.py'))
    publisher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(publisher)
    validate_anchor(anchor)
    pin = publisher.configure(Path(__file__).with_name('mouse660-android-prepare-pin.json'), publication=False)
    need(pin['source'] == source, 'Mac and Android preparation must use exactly one accepted source')
    origin = provenance(anchor, publisher)
    directory = Path(directory)
    need(not directory.exists() or not any(directory.iterdir()), 'Fresh private read-only verification stage required')
    directory.mkdir(parents=True, exist_ok=True)
    archive = directory / 'signed-preflight.zip'
    with archive.open('xb') as stream:
        result = subprocess.run(['gh', 'api', f'repos/{REPO}/actions/artifacts/{anchor["artifact"]["id"]}/zip', '--method', 'GET'],
                                stdout=stream, stderr=subprocess.DEVNULL, timeout=900)
    need(result.returncode == 0, 'Exact Android preparation artifact download failed')
    publisher.extract_artifact(archive, anchor['artifact'], directory)
    reviewed = publisher.configure(directory / 'reviewed-pin.json', publication=False)
    need(publisher.source_pin(reviewed) == publisher.source_pin(pin), 'Prepared Android source pin changed')
    meta = publisher.read_json(directory / 'signed/apk.json')
    package = directory / 'release' / publisher.APK
    member = anchor['artifact']['files']['release/' + publisher.APK]
    need(package.is_file() and not package.is_symlink() and package.stat().st_size == meta['size'] == member['size']
         and publisher.digest(package) == meta['sha256'] == member['sha256']
         and meta.get('signerSha256') == publisher.SIGNER and meta.get('payloadUnchangedAfterSigning') is True,
         'Actual prepared APK/signing byte identity differs')
    verify_receipt(pin, directory, meta, publisher, anchor, source_binary_present=False)
    publisher.provenance(pin)
    publisher.validate_native(pin, directory / 'input/native')
    publisher.verify_signed_observations(pin, directory, meta)
    receipt = {'schema': 'mouse-home60-before-macos/v1', 'passed': True, 'source': source, 'anchor': anchor,
               'package': {'name': publisher.APK, **member, 'signerSha256': publisher.SIGNER},
               'signedUpgradeVerified': True, 'fileOnlyNativeVerified': True, 'preparedSignedBytesVerified': True,
               'physicalPhoneVerified': False, 'fullAcceptance': False}
    validate_before_macos(receipt, anchor, source)
    publisher.write_json(directory / 'before-macos-origin.json', origin)
    return receipt
