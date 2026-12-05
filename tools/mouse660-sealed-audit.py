#!/usr/bin/env python3
"""Audit one completed signed Mouse60 preparation; read-only, no signing or publication."""
import argparse
import base64
import datetime as dt
import hashlib
import importlib.util
import json
import re
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

SOURCE = '9641b69d560d044e3833b3259818e9432f78d31a'
SOURCE_RUN, SOURCE_ATTEMPT = 47459702327, 1
SOURCE_REPO, RELEASE_REPO = 'jeep-jim/OSMINOG', 'jeep-jim/OSMINOG-Releases'
ORIGINAL_COMMIT = 'c4430039bb223d9113181dfba611190ae1aa33cb'
ORIGINAL_TREE = '599a0f087caa9b81941be8fb79ce5532fa4bad76'
RELEASE_MAIN = 'b958e22fae4dc01d554884d0d9be283b45d4db23'
PIN_PATH = 'tools/mouse660-android-prepare-pin.json'
APPROVED_PUBLISHER = '7b3d09a644feca80687e82ee101a46e198ab9de2'
APPROVED_TREE = '5cb092eef8848a9e258f7d6aff19c81197a3c9fb'
APPROVED_PIN_SHA256 = '3e3bb8c52e83bfad5f81d3af1f09fcb8909d2f47bbb4ed6109cbcea0740d35ec'
WORKFLOW_SHA256 = '71627f6fa9027e252166169eaeb00cae8bf79abc7f0435e0a225037ec2cff422'


def need(value, message):
    if not value:
        raise ValueError(message)


def exact_hex(length):
    def parse(value):
        if not re.fullmatch('[0-9a-f]{' + str(length) + '}', value):
            raise argparse.ArgumentTypeError('Exact lowercase hexadecimal digest required')
        return value
    return parse


def positive(value):
    if not value.isdecimal() or int(value) <= 0:
        raise argparse.ArgumentTypeError('Positive decimal identifier required')
    return int(value)


def unique_json(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'Duplicate JSON key')
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_json)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], timeout=120)


def leaves(root):
    result = {}
    for row in git(root, 'ls-tree', '-rz', 'HEAD').split(b'\0'):
        if row:
            metadata, path = row.split(b'\t', 1)
            result[path.decode()] = tuple(metadata.decode().split())
    return result


def emit(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()
    encoded = base64.b64encode(raw).decode('ascii')
    chunks = [encoded[i:i + 3072] for i in range(0, len(encoded), 3072)]
    print('MOUSE60_SEALED_RECORD ' + json.dumps({'name': name, 'bytes': len(raw),
          'sha256': hashlib.sha256(raw).hexdigest(), 'chunks': len(chunks)}), flush=True)
    for i, chunk in enumerate(chunks, 1):
        print('MOUSE60_SEALED_CHUNK ' + json.dumps({'name': name, 'index': i,
              'total': len(chunks), 'base64': chunk}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publisher-root', type=Path, required=True)
    parser.add_argument('--publisher-original', type=Path, required=True)
    parser.add_argument('--publisher-sha', type=exact_hex(40), required=True)
    parser.add_argument('--prepare-pin-sha256', type=exact_hex(64), required=True)
    parser.add_argument('--run', type=positive, required=True)
    parser.add_argument('--attempt', type=positive, required=True)
    parser.add_argument('--artifact-id', type=positive, required=True)
    parser.add_argument('--sdk', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    need(args.publisher_sha == APPROVED_PUBLISHER and args.prepare_pin_sha256 == APPROVED_PIN_SHA256,
         'Only the reviewed immutable Source21 preparation commit and pin are accepted')
    publisher_root, original, out = (x.resolve() for x in
                                    (args.publisher_root, args.publisher_original, args.output))
    need(not out.is_relative_to(publisher_root) and not out.is_relative_to(original),
         'Audit stage must be outside immutable checkouts')
    need(not out.exists() or not any(out.iterdir()), 'Fresh sealed-candidate audit output required')
    out.mkdir(parents=True, exist_ok=True)
    report = {'schema': 'mouse60-signed-preparation-audit/v1', 'passed': False,
              'recordedAtUTC': dt.datetime.now(dt.timezone.utc).isoformat(), 'source': SOURCE,
              'publisher': args.publisher_sha, 'run': args.run, 'attempt': args.attempt,
              'artifactId': args.artifact_id, 'preparePinSHA256': args.prepare_pin_sha256,
              'signedOrResignedByAudit': False, 'publishedByAudit': False,
              'activatedPinByAudit': False, 'physicalPhoneVerified': False,
              'physicalTvVerified': False, 'fullAcceptance': False, 'checks': {}, 'errors': [],
              'apiRecords': []}
    anchor = None
    accepted_receipt = None

    def api(endpoint, method='GET', payload=None, missing=False):
        need(method == 'GET' and payload is None, 'All non-GET API methods are forbidden')
        need(endpoint.startswith('repos/' + SOURCE_REPO + '/') or
             endpoint.startswith('repos/' + RELEASE_REPO + '/'), 'Foreign repository endpoint refused')
        result = subprocess.run(['gh', 'api', endpoint, '--method', 'GET'], capture_output=True, timeout=120)
        need(len(result.stdout) <= 32 * 1024 * 1024, 'Oversized API record')
        if result.returncode:
            need(missing and b'HTTP 404' in result.stderr, 'GitHub GET failed: ' + endpoint)
            value = None
            raw = json.dumps({'status': 404, 'endpoint': endpoint,
                              'stderr': result.stderr.decode('utf-8')[:4096]}).encode()
        else:
            raw = result.stdout
            value = parse(raw)
        filename = str(len(report['apiRecords'])) + '-' + hashlib.sha256(endpoint.encode()).hexdigest() + '.json'
        path = out / 'api' / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        report['apiRecords'].append({'endpoint': endpoint, 'file': 'api/' + filename,
                                    'status': 404 if value is None else 200,
                                    'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        return value

    def checkouts():
        need(git(publisher_root, 'rev-parse', 'HEAD').decode().strip() == args.publisher_sha,
             'Expected exact preparer checkout required')
        need(git(publisher_root, 'rev-parse', 'HEAD^{tree}').decode().strip() == APPROVED_TREE,
             'Reviewed preparation tree differs')
        need(git(original, 'rev-parse', 'HEAD').decode().strip() == ORIGINAL_COMMIT and
             git(original, 'rev-parse', 'HEAD^{tree}').decode().strip() == ORIGINAL_TREE,
             'Original reader checkout changed')
        for root in (publisher_root, original):
            need(not git(root, 'status', '--porcelain', '--untracked-files=all').strip(),
                 'Immutable checkout modified: ' + root.name)
        before, after = leaves(original), leaves(publisher_root)
        need(set(before) == set(after) and
             all(before[path] == after[path] for path in before if path != PIN_PATH),
             'Preparation changed files other than the reviewed preparation pin')
        names = [p for p, record in before.items() if record[1] == 'blob' and ('660' in p or 'home60' in p)]
        need(len(names) == 38, 'Exact original38 inventory required')
        for name in names:
            path = publisher_root / name
            need(path.is_file() and not path.is_symlink(), 'Unsafe original publisher file')
            raw = path.read_bytes()
            blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            need(blob == after[name][2], 'Publisher working bytes differ from approved Git tree')
        need(digest(publisher_root / PIN_PATH) == args.prepare_pin_sha256, 'Reviewed preparation pin digest differs')
        need(digest(publisher_root / '.github/workflows/prepare-mouse660-android-home.yml') == WORKFLOW_SHA256,
             'Original signing-preparation workflow bytes changed')
        return True

    def archive_map(path, meta, p, f):
        need(path.stat().st_size == meta['size_in_bytes'] and digest(path) == meta['digest'][7:],
             'Sealed ZIP full size/SHA256 mismatch')
        files, total = {}, 0
        with zipfile.ZipFile(path) as bundle:
            entries = bundle.infolist()
            names = [e.filename for e in entries]
            need(0 < len(entries) <= 6000 and len(names) == len(set(names)) == len(set(n.casefold() for n in names)),
                 'Duplicate or excessive sealed ZIP members')
            for entry in entries:
                mode = (entry.external_attr >> 16) & 0xffff
                need(f.safe_file(entry.filename) and not entry.is_dir() and not entry.flag_bits & 1 and
                     stat.S_IFMT(mode) in (0, stat.S_IFREG), 'Unsafe sealed ZIP member')
                total += entry.file_size
                need(0 <= entry.file_size <= p.LIMIT and total <= p.LIMIT, 'Sealed ZIP expansion exceeds original bound')
                h, size = hashlib.sha256(), 0
                with bundle.open(entry) as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b''):
                        size += len(block)
                        need(size <= entry.file_size, 'Sealed ZIP member grew beyond declared size')
                        h.update(block)
                need(size == entry.file_size, 'Sealed ZIP member size differs')
                files[entry.filename] = {'size': size, 'sha256': h.hexdigest()}
        return files

    try:
        checkouts()
        report['checks']['original37UnchangedAndOnlyReviewedPreparePinChanged'] = True
        spec = importlib.util.spec_from_file_location('mouse60_original_signed_reader',
                                                     publisher_root / 'tools/mouse660-android-publish.py')
        p = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(p)
        p.api = api
        f = p.preflight_helper()
        pin = p.configure(publisher_root / PIN_PATH, publication=False)
        need((pin['source'], pin['run'], pin['attempt']) == (SOURCE, SOURCE_RUN, SOURCE_ATTEMPT),
             'Only the accepted exact Source21 run may be audited')
        need(pin['artifacts']['unsigned']['id'] == 15906940390 and
             pin['artifacts']['native']['id'] == 15907368486, 'Accepted Source21 artifact IDs changed')
        base = 'repos/' + RELEASE_REPO + '/actions'
        run = api(base + '/runs/' + str(args.run) + '/attempts/' + str(args.attempt))
        jobs = api(base + '/runs/' + str(args.run) + '/attempts/' + str(args.attempt) + '/jobs?per_page=100')
        need((run['id'], run['run_attempt'], run['head_sha'], run['head_branch'], run['path']) ==
             (args.run, args.attempt, args.publisher_sha, f.BRANCH, f.WORKFLOW) and
             run['event'] in ('push', 'workflow_dispatch') and
             run['repository']['full_name'] == RELEASE_REPO and run['head_repository']['full_name'] == RELEASE_REPO and
             run['status'] == 'completed' and run['conclusion'] == 'success', 'Whole signed preparation did not succeed')
        need(jobs['total_count'] == len(jobs['jobs']) == 2 and
             {j['name'] for j in jobs['jobs']} == {'preflight', f.JOB} and
             all((j['run_id'], j['run_attempt'], j['head_sha'], j['status'], j['conclusion']) ==
                 (args.run, args.attempt, args.publisher_sha, 'completed', 'success') for j in jobs['jobs']),
             'Every preparation job must succeed in the same exact attempt')
        job = next(j for j in jobs['jobs'] if j['name'] == f.JOB)
        meta = api(base + '/artifacts/' + str(args.artifact_id))
        f.validate_uploaded_artifact(meta, args.artifact_id, args.run, args.attempt, args.publisher_sha)
        need(job['started_at'] <= meta['created_at'] <= meta['updated_at'] <= job['completed_at'],
             'Sealed artifact not produced in the accepted job attempt')
        owner = meta['workflow_run']
        need(owner['repository_id'] == run['repository']['id'] and
             owner['head_repository_id'] == run['head_repository']['id'], 'Sealed artifact repository differs')
        archive = out / 'signed-preflight.zip'
        with archive.open('xb') as stream:
            download = subprocess.run(['gh', 'api', base + '/artifacts/' + str(args.artifact_id) + '/zip',
                                       '--method', 'GET'], stdout=stream, stderr=subprocess.PIPE, timeout=900)
        need(download.returncode == 0, 'Full sealed candidate artifact download failed')
        files = archive_map(archive, meta, p, f)
        anchor = {'schema': f.ANCHOR_SCHEMA, 'publisher': args.publisher_sha,
                  'workflowSha256': WORKFLOW_SHA256, 'run': args.run, 'attempt': args.attempt,
                  'job': job['id'], 'artifact': {'id': args.artifact_id, 'name': meta['name'],
                  'size': meta['size_in_bytes'], 'sha256': meta['digest'][7:], 'files': files}}
        f.validate_anchor(anchor)
        f.validate_source_transport(pin, files)
        origin = f.provenance(anchor, p)
        write(out / 'preparation-origin.json', origin)
        report['checks']['fullSealedZipCRCAndMemberMap'] = True
        stage = out / 'stage'
        p.extract_artifact(archive, anchor['artifact'], stage)
        p.verify_members(stage, files)
        reviewed = p.configure(stage / 'reviewed-pin.json', publication=False)
        need(reviewed == pin, 'Sealed reviewed pin is not the exact accepted preparation pin')
        sealed_meta = p.read_json(stage / 'signed/apk.json')
        f.verify_receipt(pin, stage, sealed_meta, p, anchor, source_binary_present=False)
        report['checks']['sealedReceiptAndOmittedUnsignedReference'] = True
        source_proof = p.provenance(pin)
        restoration = f.restore_unsigned(pin, stage, p, source_proof)
        write(out / 'unsigned-source-restoration.json', restoration)
        report['checks']['exactFullUnsignedSourceRestored'] = True
        signed = p.verify_signed_acceptance(pin, stage, args.sdk.resolve())
        accepted_receipt = f.verify_receipt(pin, stage, signed, p, anchor, source_binary_present=True)
        report['checks']['originalSignedPackageAndNativeUpgradeReaders'] = True
        # No publication has occurred at this preparation-only boundary.
        release = 'repos/' + RELEASE_REPO
        need(api(release + '/git/ref/heads/main')['object']['sha'] == RELEASE_MAIN, 'Release main changed before Mac publication')
        for kind, path, blob, tag in (
            ('android', 'channels/mouse/home-android.json', pin['existingFeed']['gitBlobSha'], 'mouse-home-android-v6.0.60'),
            ('macos', 'channels/mouse/macos-arm64.json', 'b1661476e1ea537e4f843a51018a35fe9ff8c4ba', 'quadro-macos-v6.0.60-arm64')):
            item = api(release + '/contents/' + path + '?ref=' + RELEASE_MAIN)
            need(item['encoding'] == 'base64' and item['sha'] == blob, 'Prior ' + kind + ' feed changed')
            raw = base64.b64decode(item['content'])
            need(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == blob and
                 parse(raw)['version'] == '6.0.59', 'Prior feed bytes changed')
            need(api(release + '/releases/tags/' + tag, missing=True) is None and
                 api(release + '/git/ref/tags/' + tag, missing=True) is None, 'Unexpected release60 before Mac stage')
        report['checks']['feedsUnchangedAnd60Unpublished'] = True
        checkouts()
        report['checks']['immutableCheckoutsAfterReaders'] = True
        report['signedPackage'] = signed
        report['memberCount'] = len(files)
        report['anchor'] = anchor
        report['passed'] = True
        write(out / 'android-prepared-anchor.json', anchor)
        write(out / 'signed-preparation-reviewed.json', accepted_receipt)
        emit('android-prepared-anchor.json', anchor)
        emit('signed-preparation-reviewed.json', accepted_receipt)
        emit('signed-apk.json', signed)
        emit('signed-native-receipt.json', p.read_json(stage / 'signed/receipt.json'))
        emit('signed-upgrade59-receipt.json', p.read_json(stage / 'signed/upgrade59/receipt.json'))
    except Exception as exc:
        report['passed'] = False
        report['errors'].append({'type': type(exc).__name__, 'message': str(exc)})
    write(out / 'api-record-index.json', report['apiRecords'])
    write(out / 'sealed-audit-report.json', report)
    emit('sealed-audit-report.json', report)
    print('MOUSE60_SEALED_AUDIT ' + ('PASS' if report['passed'] else 'FAIL'), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    raise SystemExit(main())
