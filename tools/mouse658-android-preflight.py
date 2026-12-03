#!/usr/bin/env python3
"""Freeze a signed, actually upgraded candidate before Mac publication; restore only exact bytes."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess

WORKFLOW = '.github/workflows/prepare-mouse658-android-home.yml'
BRANCH = 'mouse/publish58-android-mac'
JOB = 'Sign and verify production57 to Mouse58'
REPO = 'jeep-jim/OSMINOG-Releases'
LIMIT = 768 * 1024 * 1024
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
    need(type(anchor) is dict and set(anchor) == {'publisher', 'workflowSha256', 'run', 'attempt', 'job', 'artifact'},
         'Exact signed preflight identity is required before publication')
    need(hex_value(anchor['publisher'], 40) and hex_value(anchor['workflowSha256'], 64)
         and all(positive(anchor[key]) for key in ('run', 'attempt', 'job')), 'Invalid signed preflight source/run/job')
    artifact = anchor['artifact']
    need(type(artifact) is dict and set(artifact) == {'id', 'name', 'size', 'sha256', 'files'}, 'Closed signed preflight artifact pin required')
    need(positive(artifact['id']) and positive(artifact['size']) and artifact['size'] <= LIMIT
         and hex_value(artifact['sha256'], 64) and artifact['name'] == 'mouse-home58-signed-preflight-' + str(anchor['attempt']),
         'Signed preflight artifact identity differs')
    files = artifact['files']
    need(type(files) is dict and 1 <= len(files) <= 6000 and ROOT_FILES | {'signed-preflight.json', 'signed/apk.json',
         'signed/receipt.json', 'signed/upgrade57/receipt.json', 'release/Mouse-Home-6.0.58-Android.apk'} <= set(files),
         'All signed/source/upgrade evidence must be pinned')
    for name, record in files.items():
        need(safe_file(name) and (name in ROOT_FILES | {'signed-preflight.json'} or any(name.startswith(folder + '/') for folder in FOLDERS)),
             'Foreign or unsafe signed preflight member')
        need(type(record) is dict and set(record) == {'size', 'sha256'} and type(record['size']) is int
             and 0 <= record['size'] <= LIMIT and hex_value(record['sha256'], 64), 'Exact signed preflight member bytes required')
    need(sum(record['size'] for record in files.values()) <= LIMIT, 'Signed preflight expands beyond the reviewed limit')
    return anchor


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
    return {path.relative_to(out).as_posix(): {'size': path.stat().st_size, 'sha256': publisher.digest(path)} for path in sorted(paths)}


def verify_receipt(pin, out, meta, publisher, anchor=None):
    receipt = publisher.read_json(out / 'signed-preflight.json')
    need(receipt.get('schema') == 'mouse-home58-signed-preflight/v1' and receipt.get('passed') is True
         and receipt.get('published') is False and receipt.get('feedAdvanced') is False
         and receipt.get('physicalPhoneVerified') is False and receipt.get('fullAcceptance') is False,
         'A successful preparation receipt with no publication is required')
    need(receipt.get('sourcePinSHA256') == hashlib.sha256(json.dumps(publisher.source_pin(pin), sort_keys=True).encode()).hexdigest()
         and receipt.get('candidate') == meta and receipt.get('baseline') == pin['upgradeBaseline']
         and receipt.get('actualSigned57To58UpgradeVerified') is True and receipt.get('actualSignedApkEmulatorVerified') is True,
         'Preparation source, signed bytes or actual upgrade binding changed')
    observed = members(out, publisher)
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
    receipt = {'schema': 'mouse-home58-signed-preflight/v1', 'passed': True, 'preparer': preparer,
               'sourcePinSHA256': hashlib.sha256(json.dumps(publisher.source_pin(pin), sort_keys=True).encode()).hexdigest(),
               'candidate': meta, 'baseline': pin['upgradeBaseline'], 'actualSignedApkEmulatorVerified': True,
               'actualSigned57To58UpgradeVerified': True, 'published': False, 'feedAdvanced': False,
               'physicalPhoneVerified': False, 'fullAcceptance': False, 'files': members(out, publisher)}
    need(not (out / 'signed-preflight.json').exists(), 'Preparation receipt is immutable')
    publisher.write_json(out / 'signed-preflight.json', receipt)
    verify_receipt(pin, out, meta, publisher)
    print('MOUSE_HOME58_SIGNED_PRODUCTION57_UPGRADE_SEALED_WITHOUT_PUBLICATION')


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
    for kind, source in pin['artifacts'].items():
        need(all(item['files'].get('input/' + kind + '/' + name) == record for name, record in source['files'].items()),
             'Prepared source files differ from the final reviewed source pin')
    archive = out / 'signed-preflight.zip'
    with archive.open('xb') as stream:
        result = subprocess.run(['gh', 'api', f'repos/{REPO}/actions/artifacts/{item["id"]}/zip', '--method', 'GET'],
                                stdout=stream, stderr=subprocess.DEVNULL, timeout=900)
    need(result.returncode == 0, 'Exact signed preparation artifact download failed')
    publisher.extract_artifact(archive, item, out)
    publisher.configure(out / 'reviewed-pin.json', publication=False)
    meta = publisher.verify_signed_acceptance(pin, out, sdk)
    verify_receipt(pin, out, meta, publisher, anchor)
    publisher.write_json(out / 'preflight-origin.json', origin)
    shutil.copyfile(pin_path, out / 'publication-pin.json')
    publisher.provenance(pin)
    publisher.verify_macos_order(pin, out, fresh=True)
    print('MOUSE_HOME58_EXACT_PREPARED_SIGNED_BYTES_AND_MAC_FIRST_PUBLICATION_VERIFIED')


def verify_restored(pin, out, meta):
    # Imported lazily so this helper is also usable by standalone contract tests.
    import importlib.util
    spec = importlib.util.spec_from_file_location('mouse58_preflight_publisher_reader', Path(__file__).with_name('mouse658-android-publish.py'))
    publisher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(publisher)
    validate_anchor(pin['signedPreflight'])
    need(publisher.read_json(out / 'publication-pin.json') == pin, 'Final publication pin changed')
    need(publisher.read_json(out / 'preflight-origin.json').get('anchor') == pin['signedPreflight'], 'Preparation artifact origin changed')
    return verify_receipt(pin, out, meta, publisher, pin['signedPreflight'])
