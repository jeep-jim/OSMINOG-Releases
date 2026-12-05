#!/usr/bin/env python3
"""Read-only review of completed Mouse60 Android publication and public bytes."""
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
from types import SimpleNamespace

sys.dont_write_bytecode = True
SOURCE = '9641b69d560d044e3833b3259818e9432f78d31a'
SOURCE_TREE = '0abe0279e48b0051ea3b5454fcdd07ce617ed28f'
SOURCE_RUN, SOURCE_ATTEMPT = 47459702327, 1
MAC_SOURCE_RUN = 47459702377
REPO = 'jeep-jim/OSMINOG-Releases'
ORIGINAL_COMMIT = 'c4430039bb223d9113181dfba611190ae1aa33cb'
ORIGINAL_TREE = '599a0f087caa9b81941be8fb79ce5532fa4bad76'
PREPARE_PIN_SHA = '3e3bb8c52e83bfad5f81d3af1f09fcb8909d2f47bbb4ed6109cbcea0740d35ec'
PREPARER = '7b3d09a644feca80687e82ee101a46e198ab9de2'
WORKFLOW = '.github/workflows/publish-mouse660-android-home.yml'
WORKFLOW_BLOB = 'd79d34c968ac4b8a709a02f8009fb05cb1e76a00'
MAC_WORKFLOW_BLOB = '07f8f07760db1e31cd73753593641cad84e0a860'
BRANCH = 'mouse/publish60-ui'
PIN_PATHS = {'tools/mouse660-android-pin.json', 'tools/mouse660-android-prepare-pin.json', 'tools/mouse660-macos-pin.json'}
JOBS = {'preflight': 'ubuntu-24.04', 'Publish exact prepared Mouse60 Android': 'ubuntu-22.04',
        'Verify public Mouse Android website delivery': 'ubuntu-24.04'}
MAX = 768 * 1024 * 1024


def need(value, message):
    if not value:
        raise ValueError(message)


def hex_arg(length):
    def parse(value):
        if not re.fullmatch('[0-9a-f]{' + str(length) + '}', value):
            raise argparse.ArgumentTypeError('Exact lowercase hexadecimal identity required')
        return value
    return parse


def positive(value):
    if not value.isdecimal() or int(value) <= 0:
        raise argparse.ArgumentTypeError('Actual positive decimal identity required')
    return int(value)


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, 'Duplicate JSON key')
        result[key] = value
    return result


def read(path, limit=32 * 1024 * 1024):
    path = Path(path)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= limit, 'Unsafe/missing JSON: ' + str(path))
    return json.loads(path.read_bytes(), object_pairs_hook=pairs)


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def identity(path):
    return {'size': Path(path).stat().st_size, 'sha256': sha(path)}


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], timeout=120)


def git_leaves(root):
    result = {}
    for row in git(root, 'ls-tree', '-rz', 'HEAD').split(b'\0'):
        if row:
            metadata, name = row.split(b'\t', 1)
            result[name.decode()] = tuple(metadata.decode().split())
    return result


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def emit(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()
    encoded = base64.b64encode(raw).decode('ascii')
    chunks = [encoded[i:i + 3072] for i in range(0, len(encoded), 3072)]
    print('MOUSE60_ANDROID_PUBLIC_RECORD ' + json.dumps({'name': name, 'bytes': len(raw),
          'sha256': hashlib.sha256(raw).hexdigest(), 'chunks': len(chunks)}), flush=True)
    for i, chunk in enumerate(chunks, 1):
        print('MOUSE60_ANDROID_PUBLIC_CHUNK ' + json.dumps({'name': name, 'index': i,
              'total': len(chunks), 'base64': chunk}), flush=True)


def website_layout(directory, members, publisher):
    """The reviewed upload includes a directory and sibling log; retain their LCA."""
    prefix = 'mouse-home60-website-evidence/'
    receipt_path = directory / prefix / 'receipt.json'
    receipt = read(receipt_path)
    expected = {prefix + 'receipt.json', 'mouse-home60-website.log'}
    need(type(receipt.get('evidence')) is dict and
         all(publisher.safe_member(name) and '/' not in name for name in receipt['evidence']),
         'Closed flat original website evidence paths required')
    expected |= {prefix + name for name in receipt['evidence']}
    need(set(members) == expected and
         all(members[prefix + name] == value for name, value in receipt['evidence'].items()),
         'Original website raw evidence and exact upload layout differ')
    return directory / prefix, receipt


def archived_metadata(S, directory, receipt, context, output):
    """Replay original pure page/catalog readers against all saved public bytes."""
    output.mkdir()
    parent = context['receipt']['channel']['expectedParent']
    requests = receipt['requests']
    need(type(requests) is list and requests and all(x.get('anonymous') is True for x in requests),
         'Archived original anonymous request records missing')

    class SavedReader:
        def __init__(self):
            self.requests = []
            self.script_index = 0
            self.desktop = {}

        def desktop_feed_urls(self, value):
            need(value == parent, 'Archived immutable desktop baseline changed')
            result = {platform: 'https://raw.githubusercontent.com/' + REPO + '/' + parent + '/' + item[0]
                      for platform, item in S.DESKTOP_FEEDS.items()}
            self.desktop.update({url: 'desktop-parent-' + platform + '.json' for platform, url in result.items()})
            return result

        def small(self, url, limit=65536, deadline=None):
            index = 0
            if url in self.desktop:
                name = self.desktop[url]
            elif url == S.ORIGIN + '/downloads-current.js':
                need(self.script_index < 2, 'Unexpected archived script read')
                index = self.script_index
                name = ('downloads-current.js', 'downloads-current-after.js')[index]
                self.script_index += 1
            elif url in (S.ORIGIN + '/ru/', S.ORIGIN + '/en/'):
                name = url.rsplit('/', 2)[-2] + '.html'
            elif url == S.ORIGIN + '/downloads.json':
                name = 'catalog-optional-addition.json'
            else:
                raise ValueError('Unexpected archived metadata request')
            raw = (directory / name).read_bytes()
            need(len(raw) <= limit, 'Archived metadata exceeds original bound')
            matches = [x for x in requests if x.get('url') == url and x.get('method') == 'GET'
                       and x.get('status') == 200 and x.get('finalUrl') == url and
                       all(x.get(k) == v for k, v in S.byte_record(raw).items())]
            need(matches, 'Saved metadata lacks its original full-byte HTTP record: ' + name)
            self.requests.append(matches[0])
            return raw

    before, matched, after = (read(directory / name) for name in
                              ('catalog-before.json', 'catalog-matched.json', 'catalog-after.json'))
    baseline = S.desktop_records(before)
    reader = SavedReader()
    S.verify_desktop_baseline(reader, output, parent, baseline)
    need(receipt['desktopBaselineFeedCommit'] == parent and receipt['desktopBefore'] == baseline and
         S.desktop_records(matched) == baseline and matched.get('android') == context['expected'],
         'Archived catalog/immutable desktop baseline differs')
    S.preserve_optional(S.optional_downloads(before), S.optional_downloads(matched))
    polls = receipt['catalogPolls']
    need(polls and polls[-1]['state'] == 'exact' and
         read(directory / ('catalog-poll-%02d.json' % polls[-1]['attempt'])) == matched,
         'Archived matched catalog lacks its exact poll bytes')
    cards = {}
    catalog = S.verify_cards(reader, output, matched, cards)
    need(cards['cards'] == receipt['cards'], 'Archived visible card evidence differs')
    S.compare_catalog(catalog, after)
    need(S.desktop_records(after) == baseline, 'Archived final desktop records changed')
    after = S.verify_download_script(reader, output, after, 'downloads-current-after.js')
    need(receipt['desktopAfter'] == baseline and receipt['optionalMetadataPreserved'] is True and
         receipt['optionalDownloadsBefore'] == S.optional_downloads(before) and
         receipt['optionalDownloadsAfter'] == S.optional_downloads(after), 'Archived optional metadata preservation differs')
    for name, raw in (('feed.json', (directory / 'feed.json').read_bytes()),
                      ('release.json', (directory / 'release.json').read_bytes()),
                      ('tag.json', (directory / 'tag.json').read_bytes())):
        url = {'feed.json': S.FEED_URL, 'release.json': S.RELEASE_URL, 'tag.json': S.TAG_URL}[name]
        matches = [x for x in requests if x.get('method') == 'GET' and x.get('status') == 200 and
                   (x.get('url') == url or (name == 'feed.json' and re.fullmatch(re.escape(url) + r'\?mouse60=[0-9]+', x.get('url', ''))))
                   and x.get('finalUrl') == x.get('url') and all(x.get(k) == v for k, v in S.byte_record(raw).items())]
        need(len(matches) >= (2 if name == 'feed.json' else 1), 'Archived release/feed HTTP bytes missing: ' + name)
    S.verify_public_identity(context, (directory / 'feed.json').read_bytes(), read(directory / 'release.json'), read(directory / 'tag.json'))
    return {'originalDesktopBaselineReader': True, 'originalCardsAndScriptsReader': True,
            'originalCatalogPreservationReader': True, 'originalReleaseIdentityReader': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publisher', type=Path, required=True)
    parser.add_argument('--publisher-original', type=Path, required=True)
    parser.add_argument('--publisher-sha', type=hex_arg(40), required=True)
    parser.add_argument('--publisher-tree', type=hex_arg(40), required=True)
    parser.add_argument('--final-pin-sha256', type=hex_arg(64), required=True)
    parser.add_argument('--macos-pin-sha256', type=hex_arg(64), required=True)
    parser.add_argument('--run', type=positive, required=True)
    parser.add_argument('--attempt', type=positive, required=True)
    parser.add_argument('--publisher-artifact', type=positive, required=True)
    parser.add_argument('--website-artifact', type=positive, required=True)
    parser.add_argument('--sealed-review-proof', type=Path, required=True)
    parser.add_argument('--sealed-review-proof-sha256', type=hex_arg(64), required=True)
    parser.add_argument('--macos-review-proof', type=Path, required=True)
    parser.add_argument('--macos-review-proof-sha256', type=hex_arg(64), required=True)
    parser.add_argument('--macos-review-runner', choices=('ubuntu-22.04', 'ubuntu-24.04'), required=True)
    parser.add_argument('--macos-review-workflow-blob', type=hex_arg(40), required=True)
    parser.add_argument('--macos-review-helper-blob', type=hex_arg(40), required=True)
    parser.add_argument('--macos-review-helper-path', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    publisher, original, out = (x.resolve() for x in (args.publisher, args.publisher_original, args.output))
    need(not out.is_relative_to(publisher) and not out.is_relative_to(original), 'Separate audit output required')
    need(not out.exists() or not any(out.iterdir()), 'Fresh final-publication audit output required')
    out.mkdir(parents=True, exist_ok=True)
    report = {'schema': 'mouse60-android-publication-audit/v1', 'passed': False,
              'source': SOURCE, 'sourceTree': SOURCE_TREE, 'sourceRun': SOURCE_RUN, 'sourceAttempt': SOURCE_ATTEMPT,
              'repository': REPO, 'publisher': args.publisher_sha, 'publisherTree': args.publisher_tree,
              'run': args.run, 'attempt': args.attempt, 'checkedAtUTC': dt.datetime.now(dt.timezone.utc).isoformat(),
              'physicalPhoneVerified': False, 'physicalTvVerified': False, 'fullAcceptance': False,
              'nativeExecutionPerformedByAudit': False, 'signingPerformedByAudit': False,
              'publicationPerformedByAudit': False, 'releasePinActivatedByAudit': False,
              'checks': {}, 'apiRecords': [], 'errors': []}
    maps = {}

    def api(endpoint, method='GET', payload=None, missing=False):
        need(method == 'GET' and payload is None and endpoint.startswith('repos/jeep-jim/'), 'Read-only owned-repository API required')
        need(endpoint.split('/')[2] in ('OSMINOG', 'OSMINOG-Releases'), 'Foreign repository refused')
        result = subprocess.run(['gh', 'api', endpoint, '--method', 'GET'], capture_output=True, timeout=120)
        need(result.returncode == 0 and len(result.stdout) <= 32 * 1024 * 1024, 'GitHub GET failed or response oversized: ' + endpoint)
        value = json.loads(result.stdout, object_pairs_hook=pairs)
        name = str(len(report['apiRecords'])) + '-' + hashlib.sha256(endpoint.encode()).hexdigest() + '.json'
        path = out / 'api' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(result.stdout)
        report['apiRecords'].append({'endpoint': endpoint, 'file': 'api/' + name, **identity(path)})
        return value

    def checkout_identity():
        need(git(original, 'rev-parse', 'HEAD').decode().strip() == ORIGINAL_COMMIT and
             git(original, 'rev-parse', 'HEAD^{tree}').decode().strip() == ORIGINAL_TREE, 'Wrong original reader checkout')
        need(git(publisher, 'rev-parse', 'HEAD').decode().strip() == args.publisher_sha and
             git(publisher, 'rev-parse', 'HEAD^{tree}').decode().strip() == args.publisher_tree, 'Wrong final publisher checkout')
        for root in (publisher, original):
            need(not git(root, 'status', '--porcelain', '--untracked-files=all').strip(), 'Reader/publisher checkout modified')
        before, after = git_leaves(original), git_leaves(publisher)
        added = {WORKFLOW, '.github/workflows/publish-mouse660-macos.yml'}
        need(set(after) - set(before) == added and not set(before) - set(after) and
             all(before[k] == after[k] for k in before if k not in PIN_PATHS), 'Unexpected publisher file/registry change')
        originals = [k for k in before if before[k][1] == 'blob' and ('660' in k or 'home60' in k)]
        need(len(originals) == 38, 'Original38 inventory differs')
        for path in originals + sorted(added):
            target = publisher / path
            need(target.is_file() and not target.is_symlink() and blob(target.read_bytes()) == after[path][2], 'Publisher file bytes differ: ' + path)
        need(after[WORKFLOW][2] == WORKFLOW_BLOB and after['.github/workflows/publish-mouse660-macos.yml'][2] == MAC_WORKFLOW_BLOB,
             'New reviewed final workflow bytes differ')
        for name, expected in (('mouse660-android-prepare-pin.json', PREPARE_PIN_SHA),
                               ('mouse660-android-pin.json', args.final_pin_sha256), ('mouse660-macos-pin.json', args.macos_pin_sha256)):
            need(sha(publisher / 'tools' / name) == expected, 'Reviewed pin digest differs: ' + name)
        return True

    def lifecycle(repo, run_id, attempt, commit, workflow, branch):
        run = api('repos/' + repo + '/actions/runs/' + str(run_id) + '/attempts/' + str(attempt))
        need((run['id'], run['run_attempt'], run['head_sha'], run['path'], run['head_branch'], run['status'], run['conclusion']) ==
             (run_id, attempt, commit, workflow, branch, 'completed', 'success') and
             run['event'] in ('push', 'workflow_dispatch') and run['repository']['full_name'] == repo and
             run['head_repository']['full_name'] == repo, 'Whole exact workflow must have completed successfully')
        return run

    def successful_job(job, run, name, runner):
        need((job['run_id'], job['run_attempt'], job['head_sha'], job['name'], job['status'], job['conclusion'], job['labels']) ==
             (run['id'], run['run_attempt'], run['head_sha'], name, 'completed', 'success', [runner]), 'Exact successful producing job required')
        need(job.get('steps') and all(s['status'] == 'completed' and s['conclusion'] == 'success' for s in job['steps']),
             'A producing job step was skipped or failed')

    def bind_artifact(record, expected, run, job):
        need(all(record[k] == expected[k] for k in ('id', 'name')) and record['expired'] is False and
             record['size_in_bytes'] == expected['size'] and record.get('digest') == 'sha256:' + expected['sha256'], 'Artifact metadata differs')
        owner = record['workflow_run']
        need((owner['id'], owner['head_sha'], owner['repository_id'], owner['head_repository_id']) ==
             (run['id'], run['head_sha'], run['repository']['id'], run['head_repository']['id']) and
             job['started_at'] <= record['created_at'] <= record['updated_at'] <= job['completed_at'], 'Artifact ownership/attempt differs')

    def archive(path, destination, label):
        files, total = {}, 0
        with zipfile.ZipFile(path) as bundle:
            entries = bundle.infolist()
            names = [e.filename for e in entries]
            need(0 < len(entries) <= 6000 and len(names) == len(set(names)) == len(set(x.casefold() for x in names)), 'Duplicate/excessive archive paths')
            for entry in entries:
                mode = (entry.external_attr >> 16) & 0xffff
                need(P.safe_member(entry.filename) and not entry.is_dir() and not entry.flag_bits & 1 and
                     stat.S_IFMT(mode) in (0, stat.S_IFREG), 'Unsafe artifact member')
                total += entry.file_size
                need(0 <= entry.file_size <= MAX and total <= MAX, 'Archive expansion exceeds original bound')
                count, h = 0, hashlib.sha256()
                with bundle.open(entry) as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b''):
                        count += len(block)
                        need(count <= entry.file_size, 'Member exceeded declared size')
                        h.update(block)
                need(count == entry.file_size, 'Member size mismatch')
                files[entry.filename] = {'size': count, 'sha256': h.hexdigest()}
        item = {**identity(path), 'files': files}
        P.extract_artifact(path, item, destination)
        P.verify_members(destination, files)
        maps[label] = item
        write(out / (label + '-archive-map.json'), item)
        return files

    def download_artifact(repo, record, label):
        need(type(record['size_in_bytes']) is int and 0 < record['size_in_bytes'] <= MAX and
             re.fullmatch('sha256:[0-9a-f]{64}', record.get('digest', '')), 'Invalid artifact full size/digest')
        path = out / (label + '.zip')
        with path.open('xb') as stream:
            r = subprocess.run(['gh', 'api', 'repos/' + repo + '/actions/artifacts/' + str(record['id']) + '/zip', '--method', 'GET'],
                               stdout=stream, stderr=subprocess.PIPE, timeout=900)
        need(r.returncode == 0 and identity(path) == {'size': record['size_in_bytes'], 'sha256': record['digest'][7:]}, 'Complete artifact download digest differs')
        directory = out / label
        return directory, archive(path, directory, label)

    def reviewed_proof(path, expected_sha, label, runner, workflow_blob, helper_path, helper_blob):
        need(sha(path) == expected_sha, 'Reviewed audit binding bytes changed')
        proof = read(path)
        fields = {'schema', 'repository', 'publisher', 'workflow', 'branch', 'run', 'attempt', 'job', 'jobName', 'artifact', 'member', 'reportSHA256'}
        need(set(proof) == fields and proof['schema'] == 'mouse60-reviewed-audit-output/v1' and
             proof['repository'] == REPO and re.fullmatch('[0-9a-f]{40}', proof['publisher']) and
             re.fullmatch('[0-9a-f]{64}', proof['reportSHA256']), 'Closed exact reviewed audit binding required')
        need(P.safe_member(proof['workflow']) and proof['workflow'].startswith('.github/workflows/') and
             P.safe_member(helper_path) and helper_path.endswith('.py') and P.safe_member(proof['member']), 'Unsafe reviewed proof path')
        for key in ('run', 'attempt', 'job'):
            need(type(proof[key]) is int and proof[key] > 0, 'Actual reviewed audit identities required')
        for name, expected in ((proof['workflow'], workflow_blob), (helper_path, helper_blob)):
            item = api('repos/' + REPO + '/contents/' + name + '?ref=' + proof['publisher'])
            need(item['type'] == 'file' and item['encoding'] == 'base64' and item['sha'] == expected and
                 blob(base64.b64decode(item['content'])) == expected, 'Reviewed audit implementation bytes differ')
        run = lifecycle(REPO, proof['run'], proof['attempt'], proof['publisher'], proof['workflow'], proof['branch'])
        job = api('repos/' + REPO + '/actions/jobs/' + str(proof['job']))
        successful_job(job, run, proof['jobName'], runner)
        need(job['id'] == proof['job'] and set(proof['artifact']) == {'id', 'name', 'size', 'sha256'}, 'Audit producing job/artifact differs')
        record = api('repos/' + REPO + '/actions/artifacts/' + str(proof['artifact']['id']))
        bind_artifact(record, proof['artifact'], run, job)
        directory, members = download_artifact(REPO, record, label)
        need(proof['member'] in members and sha(directory / proof['member']) == proof['reportSHA256'], 'Accepted report member bytes differ')
        value = read(directory / proof['member'])
        report[label + 'Origin'] = {'proof': proof, 'report': identity(directory / proof['member']), 'completeArchiveVerified': True}
        return value

    def feed_transition(channel):
        commit = api('repos/' + REPO + '/git/commits/' + channel['commit'])
        need([p['sha'] for p in commit['parents']] == [channel['expectedParent']], 'Feed commit parent differs')
        result = []
        for value in (channel['expectedParent'], channel['commit']):
            tree = api('repos/' + REPO + '/git/trees/' + value + '?recursive=1')
            need(tree['truncated'] is False, 'Incomplete feed Git tree')
            leaves = {x['path']: (x['mode'], x['type'], x['sha']) for x in tree['tree'] if x['type'] != 'tree'}
            result.append(leaves)
        before, after = result
        P.require_existing_feed(pin, channel['expectedParent'], before)
        need(P.FEED in before and P.FEED in after and before[P.FEED] != after[P.FEED] and
             {k: v for k, v in before.items() if k != P.FEED} == {k: v for k, v in after.items() if k != P.FEED}, 'Actual publication changed another Git leaf')
        item = api('repos/' + REPO + '/contents/' + P.FEED + '?ref=' + channel['commit'])
        raw = base64.b64decode(item['content'])
        need(item['sha'] == after[P.FEED][2] == blob(raw) and json.loads(raw, object_pairs_hook=pairs) == channel['feed'], 'Actual published feed bytes differ')
        main_ref = api('repos/' + REPO + '/git/ref/heads/main')
        main_tree = api('repos/' + REPO + '/git/trees/' + main_ref['object']['sha'] + '?recursive=1')
        need(main_tree['truncated'] is False and
             {x['path']: (x['mode'], x['type'], x['sha']) for x in main_tree['tree'] if x['type'] != 'tree'} == after,
             'Current main contains a different feed or another changed registry leaf')
        return {'commit': channel['commit'], 'parent': channel['expectedParent'], 'onlyChangedPath': P.FEED,
                'previousBlob': before[P.FEED][2], 'feedBlob': after[P.FEED][2], 'allOtherLeavesPreserved': True,
                'currentMain': main_ref['object']['sha'], 'currentMainAllLeavesEqualPublished': True}

    try:
        checkout_identity()
        report['checks']['originalReadersAndReviewedPinsExact'] = True
        P = load(publisher / 'tools/mouse660-android-publish.py', 'mouse60_original_android_public_audit')
        P.api = api
        S = load(publisher / 'tools/mouse660-android-site.py', 'mouse60_original_android_site_audit')
        S.PUBLISHER.api = api
        F = P.preflight_helper()
        M = P.macos_helper()
        pin = P.configure(publisher / 'tools/mouse660-android-pin.json')
        prepared_pin = P.configure(publisher / 'tools/mouse660-android-prepare-pin.json', publication=False)
        mac_pin = M.configure(publisher / 'tools/mouse660-macos-pin.json')
        need(P.source_pin(pin) == P.source_pin(prepared_pin) and
             (pin['source'], pin['run'], pin['attempt']) == (SOURCE, SOURCE_RUN, SOURCE_ATTEMPT), 'Final pin changed accepted preparation source fields')
        need((mac_pin['source'], mac_pin['run'], mac_pin['attempt'], mac_pin['scope']) == (SOURCE, MAC_SOURCE_RUN, 1, 'macos') and
             mac_pin['androidPrepared'] == pin['signedPreflight'], 'Reviewed Mac source/preparation pin differs')
        sealed = reviewed_proof(args.sealed_review_proof, args.sealed_review_proof_sha256, 'sealed-review', 'ubuntu-22.04',
                                '7c1683ebcfd4c17f5a4bea79204241e73bd259e9', 'tools/mouse660-sealed-audit.py', '53743c15a8253a11f4cee269cc6f141d9fb41512')
        sealed_checks = {'original37UnchangedAndOnlyReviewedPreparePinChanged', 'fullSealedZipCRCAndMemberMap',
                         'sealedReceiptAndOmittedUnsignedReference', 'exactFullUnsignedSourceRestored',
                         'originalSignedPackageAndNativeUpgradeReaders', 'feedsUnchangedAnd60Unpublished', 'immutableCheckoutsAfterReaders'}
        need(sealed['schema'] == 'mouse60-signed-preparation-audit/v1' and sealed['passed'] is True and
             sealed['source'] == SOURCE and sealed['preparePinSHA256'] == PREPARE_PIN_SHA and sealed['errors'] == [] and
             set(sealed['checks']) == sealed_checks and all(v is True for v in sealed['checks'].values()) and
             all(sealed[k] is False for k in ('signedOrResignedByAudit', 'publishedByAudit', 'activatedPinByAudit',
                                             'physicalPhoneVerified', 'physicalTvVerified', 'fullAcceptance')), 'Sealed candidate was not independently accepted')
        F.validate_anchor(sealed['anchor'])
        F.validate_source_transport(pin, sealed['anchor']['artifact']['files'])
        need(sealed['anchor'] == pin['signedPreflight'], 'Final preparation anchor changed')
        need(sealed['publisher'] == sealed['anchor']['publisher'] == PREPARER and
             sealed['run'] == sealed['anchor']['run'] and sealed['attempt'] == sealed['anchor']['attempt'] and
             sealed['artifactId'] == sealed['anchor']['artifact']['id'], 'Accepted sealed report identity is inconsistent')
        mac = reviewed_proof(args.macos_review_proof, args.macos_review_proof_sha256, 'macos-review', args.macos_review_runner,
                            args.macos_review_workflow_blob, args.macos_review_helper_path, args.macos_review_helper_blob)
        mac_true = ('allFiveSameAttemptJobsSuccessful', 'allRequiredStepsSuccessful', 'allFourPublisherArchiveDigestsCrcAndMemberBytesVerified',
                    'preparedRawSourceMembersEqualAcceptedSource', 'freshPublisherInstallVerified', 'publicReleaseVerified',
                    'allPublicAssetsFullBytesVerified', 'publicProofArchivesMatchCompleteOriginalMemberMaps',
                    'allPredecessorSnapshotsAndUnrelatedRegistryLeavesPreserved', 'archivedWebsiteRawMetadataAndVisiblePagesVerified',
                    'liveWebsiteOriginalReaderPassed', 'archivedUpgradeReceiptTypeExact')
        need(mac['schema'] == 'mouse60-macos-publication-audit/v1' and mac['passed'] is True and mac['source'] == SOURCE and
             mac['sourceTree'] == SOURCE_TREE and mac['sourceRun'] == MAC_SOURCE_RUN and mac['sourceAttempt'] == 1 and
             mac['repository'] == REPO and mac['workflowSha256'] == 'e213cb236b7de9823a2a1c6a28320b8ec2858c074918639af83c4a24f1c425bd' and
             all(mac.get(k) is True for k in mac_true) and mac['sourceNativeReaders'] == 'PASS' and mac['freshNativeReaders'] == 'PASS' and
             all(mac[k] is False for k in ('physicalUserDeviceVerified', 'physicalPhoneVerified', 'physicalTVVerified', 'fullAcceptance',
                                         'nativeExecutionPerformedByAudit', 'publicationPerformedByAudit', 'releasePinActivatedByAudit')),
             'Prior exact Mac publication/website review did not pass')
        M.validate_macos_publication_pin(mac['macosPublished'])
        need(mac['macosPublished'] == pin['macosPublished'] and mac['androidPreparationAnchor'] == pin['signedPreflight'], 'Prior reviewed Mac/Android anchors changed')
        need(mac['publisher'] == mac['macosPublished']['publisher'] and mac['run'] == mac['macosPublished']['website']['run'] and
             mac['attempt'] == mac['macosPublished']['website']['attempt'] and
             mac['publicationReceipt']['sha256'] == mac['macosPublished']['publicationReceiptSHA256'] and
             mac['androidReviewBinding'] == report['sealed-reviewOrigin']['proof'], 'Mac report origin or sealed-review proof differs')
        report['checks']['acceptedSealedAndMacProofsBound'] = True
        run = lifecycle(REPO, args.run, args.attempt, args.publisher_sha, WORKFLOW, BRANCH)
        listing = api('repos/' + REPO + '/actions/runs/' + str(args.run) + '/attempts/' + str(args.attempt) + '/jobs?per_page=100')
        need(listing['total_count'] == len(listing['jobs']) == 3 and {x['name'] for x in listing['jobs']} == set(JOBS), 'All three same-attempt final jobs required')
        jobs = {x['name']: x for x in listing['jobs']}
        for name, runner in JOBS.items():
            successful_job(jobs[name], run, name, runner)
        records = api('repos/' + REPO + '/actions/runs/' + str(args.run) + '/artifacts?per_page=100')
        need(records['total_count'] == len(records['artifacts']), 'Incomplete publisher artifacts listing')
        directories = {}
        for label, ident, prefix, job_name in (
            ('publisher-artifact', args.publisher_artifact, 'mouse-home60-publisher-', 'Publish exact prepared Mouse60 Android'),
            ('website-artifact', args.website_artifact, 'mouse-home60-website-', 'Verify public Mouse Android website delivery')):
            rows = [x for x in records['artifacts'] if x['name'] == prefix + str(args.attempt)]
            need(len(rows) == 1 and rows[0]['id'] == ident, 'Exact unique final artifact ID differs')
            record = rows[0]
            expected = {'id': ident, 'name': record['name'], 'size': record['size_in_bytes'], 'sha256': record['digest'][7:]}
            bind_artifact(record, expected, run, jobs[job_name])
            directories[label], _ = download_artifact(REPO, record, label)
        report['checks']['wholeFinalRunAndCompleteArtifactMaps'] = True
        evidence = directories['publisher-artifact']
        for name, expected in pin['signedPreflight']['artifact']['files'].items():
            if name.startswith('signed/') or name in ('reviewed-pin.json', 'signed-preflight.json', 'prepared.json'):
                need(name in maps['publisher-artifact']['files'] and identity(evidence / name) == expected, 'Final publisher replaced sealed evidence: ' + name)
        signed = sealed['signedPackage']
        need(identity(evidence / 'release' / P.APK) == {'size': signed['size'], 'sha256': signed['sha256']} and
             signed['filename'] == P.APK and signed['signerSha256'] == P.SIGNER and signed['payloadUnchangedAfterSigning'] is True and
             signed['unsignedSha256'] == pin['artifacts']['unsigned']['files'][P.UNSIGNED]['sha256'] and
             read(evidence / 'signed/apk.json') == signed and
             pin['signedPreflight']['artifact']['files']['release/' + P.APK] == {'size': signed['size'], 'sha256': signed['sha256']},
             'Published APK is not the accepted signed candidate')
        P.verify_macos_order(pin, evidence)
        context_out = out / 'context'; context_out.mkdir()
        site_args = SimpleNamespace(pin=publisher / 'tools/mouse660-android-pin.json', input=evidence, output=context_out,
                                    publisher_source=args.publisher_sha, publisher_run=args.run,
                                    publisher_attempt=args.attempt, publisher_artifact=args.publisher_artifact)
        context = S.load_context(site_args, pin)
        receipt = context['receipt']
        need(receipt['files'][P.APK] == {'size': signed['size'], 'sha256': signed['sha256']}, 'Public verification changed the sealed package')
        for name, expected in receipt['files'].items():
            need(identity(evidence / 'release' / name) == expected, 'Publisher release payload differs: ' + name)
        public = out / 'public-assets'; public.mkdir()
        for name, expected in receipt['files'].items():
            if name == P.APK:
                continue  # The original website reader performs the one complete public APK GET.
            path = public / name
            with path.open('xb') as stream:
                observed, _ = P.public_get(S.UPSTREAM + name, expected['size'], target=stream)
            need(observed['anonymousFullGet'] is True and identity(path) == expected, 'Anonymous public asset bytes differ: ' + name)
        proof_dir = out / 'public-proof'
        proof_files = archive(public / 'mouse-home60-evidence.zip', proof_dir, 'public-proof')
        fixed = {'reviewed-pin.json', 'publication-pin.json', 'signed-preflight.json', 'preflight-origin.json',
                 'source-provenance.json', 'source-provenance-final.json', 'unsigned-entry-sha256.json', 'public-services.json', 'macos-first.json'}
        sealed_files = pin['signedPreflight']['artifact']['files']
        expected_names = fixed | {x for x in sealed_files if x.startswith(('input/native/', 'signed/'))} | {
            'source/' + x for x in ('build.json', 'badging.txt', 'manifest.txt', 'SHA256SUMS.txt')}
        need(set(proof_files) == expected_names, 'Complete public proof ZIP inventory differs')
        for name in proof_files:
            if name.startswith(('input/native/', 'signed/')):
                expected = sealed_files[name]
            elif name.startswith('source/'):
                expected = pin['artifacts']['unsigned']['files'][name.removeprefix('source/')]
            elif name in ('reviewed-pin.json', 'signed-preflight.json', 'unsigned-entry-sha256.json'):
                expected = sealed_files[name]
            else:
                expected = maps['publisher-artifact']['files'][name]
            need(proof_files[name] == expected, 'Public proof member differs from accepted source/sealed evidence: ' + name)
        report['checks']['publicReleaseAssetsAndProofBytesBound'] = True
        report['feedTransition'] = feed_transition(receipt['channel'])
        report['checks']['actualOneLeafFeedTransition'] = True
        archived, website = website_layout(directories['website-artifact'], maps['website-artifact']['files'], P)
        need(website['schema'] == 'mouse-home60-website/v1' and website['passed'] is True and website['stage'] == 'complete' and
             website['publisher'] == {'sha': args.publisher_sha, 'run': args.run, 'attempt': args.attempt, 'artifact': args.publisher_artifact} and
             website['source'] == {'sha': SOURCE, 'run': SOURCE_RUN, 'attempt': SOURCE_ATTEMPT} and
             website['expected'] == context['expected'] and website['physicalPhoneVerified'] is False and website['fullAcceptance'] is False,
             'Original website job receipt differs')
        for key in ('headVerified', 'prefixAndSuffixRangesVerified', 'sameDomainNoRedirect'):
            need(website['apk'][key] is True, 'Archived public APK transport check missing')
        need(website['apk']['fullGets'] == 1 and website['apk']['size'] == signed['size'] and website['apk']['sha256'] == signed['sha256'] and
             website['desktopInstallerRequests'] == 0 and website['optionalInstallerRequests'] == 0 and website['publicationOperations'] == 0,
             'Archived public APK identity/request scope differs')
        report['archivedMetadataReplay'] = archived_metadata(S, archived, website, context, out / 'archived-metadata-replay')
        need((archived / 'publisher-receipt.json').read_bytes() == (evidence / 'receipt.json').read_bytes() and
             (archived / 'verification.json').read_bytes() == (evidence / 'release/verification.json').read_bytes() and
             (archived / 'publication-pin.json').read_bytes() == (evidence / 'publication-pin.json').read_bytes() and
             (archived / 'SHA256SUMS.txt').read_bytes() == (evidence / 'release/SHA256SUMS.txt').read_bytes(), 'Archived website used different publisher evidence')
        report['checks']['archivedWebsiteReceiptAndRawBytesBound'] = True
        fresh = out / 'current-website'; fresh.mkdir()
        site_args.output = fresh
        reader = S.Reader()
        current = {'schema': 'mouse-home60-website/v1', 'startedAt': S.now(), 'passed': False,
                   'stage': 'reviewed pin', 'physicalPhoneVerified': False, 'fullAcceptance': False, 'requests': reader.requests}
        try:
            S.run(site_args, reader, current)
        finally:
            current['finishedAt'] = S.now()
            current['evidence'] = {x.name: identity(x) for x in sorted(fresh.iterdir()) if x.is_file() and x.name != 'receipt.json'}
            write(fresh / 'receipt.json', current)
        need(current['passed'] is True and current['apk']['fullGets'] == 1 and current['apk']['sha256'] == signed['sha256'] and
             current['apk']['size'] == signed['size'], 'Fresh original anonymous website byte verification did not pass')
        report['checks']['currentOriginalWebsiteReaderPassed'] = True
        final_run = lifecycle(REPO, args.run, args.attempt, args.publisher_sha, WORKFLOW, BRANCH)
        need(final_run['conclusion'] == run['conclusion'], 'Final publisher lifecycle changed')
        checkout_identity()
        report['checks']['immutableCheckoutsAfterReaders'] = True
        report.update(passed=True, signedPackage=signed, signedPreflight=pin['signedPreflight'], macosPublished=pin['macosPublished'],
                      publisherArtifact=args.publisher_artifact, websiteArtifact=args.website_artifact,
                      publicationReceipt=identity(evidence / 'receipt.json'), archivedWebsiteReceipt=identity(archived / 'receipt.json'),
                      currentWebsiteReceipt=identity(fresh / 'receipt.json'), publicApk=current['apk'],
                      archiveMaps={k: {'archive': {'size': v['size'], 'sha256': v['sha256']}, 'members': len(v['files']),
                                       'mapFile': k + '-archive-map.json', **identity(out / (k + '-archive-map.json'))} for k, v in maps.items()})
        emit('current-website-receipt.json', current)
    except Exception as exc:
        report['passed'] = False
        report['errors'].append({'type': type(exc).__name__, 'message': str(exc)})
    write(out / 'complete-archive-maps.json', maps)
    write(out / 'android-publication-review.json', report)
    emit('android-publication-review.json', report)
    print('MOUSE60_ANDROID_PUBLICATION_AUDIT ' + ('PASS' if report['passed'] else 'FAIL'), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
