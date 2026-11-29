#!/usr/bin/env python3
"""Explicit Mac646 CI-harness derivation; default publication remains same-source.

No generic different-source option exists. The five reviewed source paths,
original Windows publication, original Mac candidate and every imported byte
are bound independently. Pending definitions authorize no publication.
"""
import base64
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
SOURCE = runpy.run_path(str(TOOLS / 'mouse646-source.py'))
PAYLOAD = runpy.run_path(str(TOOLS / 'mouse646-harness-payload.py'))
MODE = 'mac646-ci-harness-derivative-v1'
MANIFEST = 'staging/mouse/6.0.46-arm64/harness-derivation.json'
BASE = '3b6971d74985c83369549c075ff7d1d8f0c7d432'
SOURCE_REPO = 'jeep-jim/OSMINOG'
RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
BRANCH = 'mouse/646-native-input-observation-fix'
REVIEWED_SOURCE = {'source': 'ac28a51ccf8504d7788fe69679924fdd7ecd6869',
                   'tree': '1abb6cce7dcf5a054b276d204135f04437506bb9', 'sourcePR': 233}
PATHS = ('desktop/mouse-637-features-smoke.cjs', 'desktop/mouse-637-features-drag.test.cjs',
         'desktop/mouse-645-account-smoke.cjs', 'desktop/mouse-645-account-input.test.cjs',
         '.github/workflows/mouse-flash.yml')
ADDED = {'desktop/mouse-637-features-drag.test.cjs', 'desktop/mouse-645-account-input.test.cjs'}
OVERRIDES = ('desktop/mouse-645-account-smoke.cjs', '.github/workflows/mouse-flash.yml')
MAC_SNAPSHOT = 'tools/mouse646-mac-harness-source/'
BASE_CANDIDATE = {'artifact': 15312083679, 'size': 265308348,
                  'sha256': 'c132a051bd90d1e44e6be7bffb7139bd780a7e0d90b5a77305602d31d46952b5',
                  'run': 46265460599, 'attempt': 1, 'job': 141354312162}
BASE_PACKAGES = {
    'Mouse-Browser-6.0.46-mac-arm64.dmg': {'size': 132898331, 'sha256': 'fd94cab33bf4ce8bb7515242c5c85bbf1274ae0bee984739578186686eaa4970'},
    'Mouse-Browser-6.0.46-mac-arm64.zip': {'size': 132948571, 'sha256': '5d6603ddb5be1978c9da1e14798cd4f3e4d69825e22b55f47c3140e0a4513711'},
}
WINDOWS_TAG = 'mouse-windows-v6.0.46-x64'
WINDOWS_PACKAGE = {'name': 'Mouse-Browser-6.0.46-Windows-x64.exe', 'size': 114883735,
                   'sha256': '28cd623f6d848f906940da88081ec26ced1d67a25520fb83fcc50158a42e4808'}
WINDOWS_ASSETS = {
    'Mouse-Browser-6.0.46-Windows-x64.exe': (808776039, 114883735, WINDOWS_PACKAGE['sha256']),
    'mouse-windows-build.json': (808776276, 42711, 'da333079f08bc82a3197bc556c1ca2713e591c29e76c9fa1c1c7f1ec7692faeb'),
    'mouse-windows-verification.json': (808776308, 25491, '5195125d8428acd78e2ac3c2401f781e5132f2c6fc0b3b7604293edf61950630'),
    'SHA256SUMS.txt': (808776248, 103, 'a4f7ed2b496d64d5489729170b4bbfdce90a717a01955c6d7f6098c08afe7aea'),
}
WINDOWS_FILES = {
    'staging/mouse/6.0.46-windows-x64/pin.json': '1d482b1216c52511bc2ed4a59410a6118d4b71a61ddf070a554d9b834a9b781e',
    'staging/mouse/6.0.46-windows-x64/PUBLISH_OWNER': '1bb8d4dbcc734cb2ec620ba1daa47b2fc90d09de9bae66196bf977f211f6faca',
    'staging/mouse/6.0.46-windows-x64/evidence.schema.json': '123bd1f9c4fea3c89b8bbabe5589f8573aec351d40e77b422aa2faae0b12cf9b',
    'platforms/windows/mouse-x64/latest.json': '41d342f51dbb1d3394580ca8fe3133b858bd5db4277da6b5635956b4e4e50aef',
}
BASE_SNAPSHOT_SHA256 = '0423662783ad653b280047b273bc7afa628c1bf6c2a7e3b170a2c02290151d7b'
BASE_MAC_CONTRACT_SHA256 = '2906736c2e497ee42b244e81bbe33787164804b41a0935ad838916add267084a'
RUNTIME_FILES = (
    'tools/mouse646-harness-derivative.py', 'tools/mouse646-harness-payload.py',
    'tools/test_mouse646_harness_derivative.py', 'tools/test_mouse646_harness_payload.py',
    'tools/mouse646-publish-plan.py', 'tools/mouse646-release.py',
    '.github/workflows/publish-mouse646.yml', MANIFEST,
) + tuple(MAC_SNAPSHOT + name for name in OVERRIDES)


def need(value, message):
    if not value:
        raise ValueError('Mouse646 Mac harness derivation: ' + message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def read(root, name, limit=8 * 1024**2):
    return SOURCE['read_bytes'](root, name, limit=limit)


def configured(root=ROOT):
    path = SOURCE['guarded_path'](root, MANIFEST, allow_missing=True)
    return path.exists()


def descriptor(value, *, added=False):
    if value is None:
        need(added, 'missing reviewed source descriptor')
        return
    need(isinstance(value, dict) and set(value) == {'gitBlobSHA', 'sha256', 'bytes', 'mode'}
         and isinstance(value['gitBlobSHA'], str) and re.fullmatch('[0-9a-f]{40}', value['gitBlobSHA'])
         and isinstance(value['sha256'], str) and re.fullmatch('[0-9a-f]{64}', value['sha256'])
         and type(value['bytes']) is int and 0 < value['bytes'] <= 2 * 1024**2
         and value['mode'] == '100644', 'invalid reviewed regular source blob')


def check_raw(raw, expected):
    descriptor(expected)
    need((len(raw), sha(raw), blob(raw)) == (expected['bytes'], expected['sha256'], expected['gitBlobSHA']),
         'reviewed source bytes differ')


def windows_seal(root=ROOT):
    for name, digest in WINDOWS_FILES.items():
        need(sha(read(root, name)) == digest, 'sealed Windows pin/owner/feed changed: ' + name)
    pin = json.loads(read(root, 'staging/mouse/6.0.46-windows-x64/pin.json'))
    need(pin.get('source') == BASE and pin.get('ready') is True and pin.get('package') == WINDOWS_PACKAGE,
         'published Windows package/source changed')
    return {'source': BASE, 'package': WINDOWS_PACKAGE, 'files': WINDOWS_FILES, 'publish': False}


def definition(root=ROOT):
    value = json.loads(read(root, MANIFEST))
    need(isinstance(value, dict) and set(value) == {'schema', 'mode', 'ready', 'productBase', 'reviewedSource', 'actualMac',
         'changedFiles', 'macSnapshots', 'windows', 'priorFailures'}, 'derivation manifest shape changed')
    need(value['schema'] == 1 and value['mode'] == MODE and type(value['ready']) is bool,
         'unknown derivation mode/readiness')
    need(value['productBase'] == {'source': BASE, 'sourcePR': 232,
         'sourceMerge': 'e8f14d233b665b8449fc4e1ad7843f2340a9e550',
         'candidate': BASE_CANDIDATE, 'packages': BASE_PACKAGES}, 'different product base')
    need(value['windows'] == windows_seal(root), 'Windows seal declaration differs')
    need(value['reviewedSource'] == REVIEWED_SOURCE, 'reviewed five-file candidate differs')
    need(sha(read(root, 'tools/mouse646-source-files.json')) == BASE_SNAPSHOT_SHA256,
         'shared 68-file source snapshot changed')
    SOURCE['validate']()
    need(isinstance(value['changedFiles'], dict) and set(value['changedFiles']) == set(PATHS),
         'source path allowlist differs')
    for name, change in value['changedFiles'].items():
        need(isinstance(change, dict) and set(change) == {'before', 'after'}, 'invalid source change')
        descriptor(change['before'], added=name in ADDED)
        descriptor(change['after'])
        need((change['before'] is None) == (name in ADDED) and change['before'] != change['after'],
             'reviewed addition/change shape differs')
    need(set(value['macSnapshots']) == set(OVERRIDES), 'Mac snapshot override set differs')
    for name in OVERRIDES:
        expected = value['changedFiles'][name]['after']
        need(value['macSnapshots'][name] == {'file': MAC_SNAPSHOT + name, **expected},
             'Mac source snapshot differs from its reviewed source descriptor')
        check_raw(read(root, MAC_SNAPSHOT + name), expected)
    before_workflow = SOURCE['checked']('.github/workflows/mouse-flash.yml')
    needle = b"'mouse/646-account-flash-polish']"
    need(before_workflow.count(needle) == 1, 'unexpected base RTC branch list')
    expected_workflow = before_workflow.replace(needle, b"'mouse/646-account-flash-polish', '" + BRANCH.encode() + b"']")
    need(read(root, MAC_SNAPSHOT + '.github/workflows/mouse-flash.yml') == expected_workflow,
         'RTC workflow changed beyond one exact push branch')
    history = value['priorFailures']
    expected_history = {(46270981212, 1), (46270981212, 2), (46270981212, 3), (46270981212, 4),
                        (46279321764, 1), (46279321764, 2)}
    need(isinstance(history, list) and len(history) == 6
         and {(row.get('run'), row.get('attempt')) for row in history} == expected_history
         and all(row.get('conclusion') == 'failure' and re.fullmatch('[0-9a-f]{64}', row.get('archiveSHA256', ''))
                 and type(row.get('artifact')) is int and row['artifact'] > 0 for row in history),
         'the six preceding failures are not preserved')
    actual = value['actualMac']
    if not value['ready']:
        need(actual is None, 'pending derivation claims accepted Mac provenance')
    else:
        need(isinstance(actual, dict) and set(actual) == {'source', 'sourcePR', 'sourceMerge', 'sourceTree', 'pinSHA256'},
             'actual Mac source binding missing')
        need(actual['source'] != BASE, 'changed Mac fixtures falsely claim the base source')
        need((actual['source'], actual['sourceTree'], actual['sourcePR'])
             == (REVIEWED_SOURCE['source'], REVIEWED_SOURCE['tree'], REVIEWED_SOURCE['sourcePR']),
             'accepted Mac source is not the exact reviewed candidate')
        for key in ('source', 'sourceMerge', 'sourceTree'):
            need(isinstance(actual[key], str) and re.fullmatch('[0-9a-f]{40}', actual[key]), 'invalid actual Mac ' + key)
        need(type(actual['sourcePR']) is int and actual['sourcePR'] > 232
             and isinstance(actual['pinSHA256'], str) and re.fullmatch('[0-9a-f]{64}', actual['pinSHA256']),
             'invalid actual Mac PR/pin binding')
        pin_raw = read(root, 'staging/mouse/6.0.46-arm64/pin.json')
        pin = json.loads(pin_raw)
        need(sha(pin_raw) == actual['pinSHA256'] and pin.get('ready') is True
             and all(pin.get(key) == actual[key] for key in ('source', 'sourcePR', 'sourceMerge')),
             'Mac pin is not the exact reviewed derivative pin')
        need(pin.get('packages') != BASE_PACKAGES, 'changed fixture package reuses the original byte identity')
    return value


def validate_plan(root, pins):
    value = definition(root)
    if not value['ready']:
        need(pins['macos-arm64'].get('source') == BASE
             and pins['macos-arm64'].get('packages') == BASE_PACKAGES,
             'pending definition changed the accepted base Mac pin')
        return False
    need(pins['windows-x64'].get('source') == BASE and pins['macos-arm64'].get('source') == value['actualMac']['source']
         and all(pin['ready'] for pin in pins.values()), 'derivative crossed its exact platform/source scope')
    return True


def contract(root=ROOT):
    value = definition(root)
    return {'validator': 'tools/mouse646-harness-derivative.py',
            'sha256': sha(read(root, 'tools/mouse646-harness-derivative.py')),
            'mode': MODE, 'platform': 'darwin', 'arch': 'arm64', 'productBase': BASE,
            'exactSourceChanges': list(PATHS), 'exactASARChanges': list(PAYLOAD['FIXTURES']),
            'sourceAndFreshInstalled': True, 'additionalGateOnly': True,
            'sameNativeCriteria': True, 'windowsPublish': False,
            'dependencies': {name: sha(read(root, name)) for name in RUNTIME_FILES}}


def validate_contract(stage):
    root = Path(stage).resolve().parents[2]
    if not configured(root):
        return
    schema = json.loads(read(root, 'staging/mouse/6.0.46-arm64/evidence.schema.json'))
    need(schema.get('x-mac646HarnessDerivative') == contract(root), 'Mac derivation contract/hash changed')
    unchanged = json.loads(json.dumps(schema))
    unchanged.pop('x-mac646HarnessDerivative')
    unchanged['x-direct645RTCGate']['sourceWorkflowSHA256'] = sha(SOURCE['checked']('.github/workflows/mouse-flash.yml'))
    need(sha(json.dumps(unchanged, sort_keys=True, separators=(',', ':')).encode()) == BASE_MAC_CONTRACT_SHA256,
         'a retained Mac acceptance schema predicate/dependency changed')


def validate_rtc_contract(stage, rtc):
    root = Path(stage).resolve().parents[2]
    if not configured(root):
        return rtc['validate_contract'](stage)
    value = definition(root)
    expected = rtc['contract']()
    expected['sourceWorkflowSHA256'] = value['changedFiles']['.github/workflows/mouse-flash.yml']['after']['sha256']
    schema = json.loads(read(root, 'staging/mouse/6.0.46-arm64/evidence.schema.json'))
    need(schema.get('x-direct645RTCGate') == expected, 'Mac RTC gate differs beyond the exact reviewed workflow hash')


def ready_definition(root=ROOT):
    value = definition(root)
    need(value['ready'] is True, 'pending derivation cannot import, run or publish')
    validate_contract(root / 'staging/mouse/6.0.46-arm64')
    return value


def source_tree(api, source):
    commit = api(SOURCE_REPO, 'git/commits/' + source)
    need(commit.get('sha') == source and re.fullmatch('[0-9a-f]{40}', commit.get('tree', {}).get('sha', '')),
         'Git commit/tree identity differs')
    tree_sha = commit['tree']['sha']
    tree = api(SOURCE_REPO, 'git/trees/' + tree_sha + '?recursive=1')
    need(tree.get('sha') == tree_sha and tree.get('truncated') is False
         and isinstance(tree.get('tree'), list) and 0 < len(tree['tree']) <= 100000,
         'complete recursive Git tree unavailable')
    leaves, seen = {}, set()
    for row in tree['tree']:
        name = row.get('path')
        PAYLOAD['relative'](name)
        need(name not in seen and row.get('type') in ('tree', 'blob', 'commit'), 'invalid Git tree entry')
        seen.add(name)
        if row['type'] != 'tree':
            leaves[name] = {key: row[key] for key in ('mode', 'type', 'sha')}
    return tree_sha, leaves


def remote_blob(api, source, name):
    record = api(SOURCE_REPO, f'contents/{name}?ref={source}')
    need(record.get('type') == 'file' and record.get('encoding') == 'base64', 'source response is not a file')
    raw = base64.b64decode(record['content'], validate=False)
    need(0 < len(raw) <= 2 * 1024**2 and record.get('sha') == blob(raw), 'source Git blob binding differs')
    return raw


def verify_source_tree(api, *, root=ROOT):
    value = ready_definition(root)
    actual = value['actualMac']
    base_sha, before = source_tree(api, BASE)
    current_sha, after = source_tree(api, actual['source'])
    need(current_sha == actual['sourceTree'], 'actual source tree differs from the reviewed H tree')
    changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    need(changed == set(PATHS), 'complete source tree differs outside the five reviewed paths')
    for name in PATHS:
        change = value['changedFiles'][name]
        for tree, key, source in [(before, 'before', BASE), (after, 'after', actual['source'])]:
            expected = change[key]
            if expected is None:
                need(name not in tree, 'new unit test already exists in base')
                continue
            need(tree.get(name) == {'mode': '100644', 'type': 'blob', 'sha': expected['gitBlobSHA']},
                 'changed source file type/blob differs')
            check_raw(remote_blob(api, source, name), expected)
    compare = api(SOURCE_REPO, f'compare/{BASE}...{actual["source"]}')
    need(compare.get('status') == 'ahead' and compare.get('behind_by') == 0
         and compare.get('merge_base_commit', {}).get('sha') == BASE, 'H is not derived from the exact accepted base')
    pr = api(SOURCE_REPO, f'pulls/{actual["sourcePR"]}')
    need(pr.get('merged') is True and pr.get('head', {}).get('sha') == actual['source']
         and pr.get('base', {}).get('ref') == 'main' and pr.get('merge_commit_sha') == actual['sourceMerge'],
         'the exact derivative source PR is not merged')
    ancestry = api(SOURCE_REPO, f'compare/{actual["source"]}...main')
    need(ancestry.get('status') in ('ahead', 'identical') and ancestry.get('behind_by') == 0,
         'actual H is not an ancestor of main')
    return {'schema': 1, 'status': 'PASS', 'mode': MODE, 'productBase': BASE, 'actualMac': actual,
            'baseTree': base_sha, 'actualTree': current_sha, 'completeTreeCompared': True,
            'baseEntries': before, 'actualEntries': after, 'changedFiles': value['changedFiles'],
            'nativeAcceptanceInherited': False}


def expected_source(name, value, *, root=ROOT):
    if name in OVERRIDES:
        raw = read(root, MAC_SNAPSHOT + name)
        check_raw(raw, value['changedFiles'][name]['after'])
        return raw
    return SOURCE['checked'](name)


def fetch_graph(api, source_repo, source, output, *, root=ROOT):
    value = ready_definition(root)
    need(source_repo == SOURCE_REPO and source == value['actualMac']['source'], 'Mac graph source/platform differs')
    output = SOURCE['managed_root'](output)
    for name in SOURCE['FILES']:
        SOURCE['guarded_path'](output, name, allow_missing=True)
    for name in SOURCE['FLAT_HELPERS']:
        SOURCE['guarded_path'](output, name)
        SOURCE['guarded_path'](output, 'tools/' + name, allow_missing=True)
    for name in SOURCE['FILES']:
        raw = remote_blob(api, source, name)
        need(raw == expected_source(name, value, root=root), 'Mac imported graph differs: ' + name)
        SOURCE['write_bytes'](output, name, raw)
    for name in SOURCE['FLAT_HELPERS']:
        raw = read(output, name)
        target = SOURCE['guarded_path'](output, 'tools/' + name, allow_missing=True)
        if target.exists():
            need(read(output, 'tools/' + name) == raw, 'Mac structured/flat helpers conflict')
        else:
            SOURCE['write_bytes'](output, 'tools/' + name, raw)
    verify_graph(output, root=root)


def verify_graph(output, *, root=ROOT):
    if not configured(root):
        return SOURCE['verify'](output)
    value = ready_definition(root)
    for name in SOURCE['FILES']:
        need(read(output, name) == expected_source(name, value, root=root), 'Mac imported helper changed: ' + name)
    for name in SOURCE['FLAT_HELPERS']:
        need(read(output, 'tools/' + name) == read(output, name), 'Mac structured legacy helper changed')


def anonymous_digest(url, expected_size):
    need(url.startswith('https://github.com/jeep-jim/OSMINOG-Releases/releases/download/' + WINDOWS_TAG + '/')
         or url == 'https://raw.githubusercontent.com/jeep-jim/OSMINOG-Releases/main/platforms/windows/mouse-x64/latest.json',
         'unexpected immutable Windows public URL')
    digest, size = hashlib.sha256(), 0
    request = urllib.request.Request(url, headers={'User-Agent': 'Mouse646-immutable-publication-proof'})
    with urllib.request.urlopen(request, timeout=30) as response:
        need(response.status == 200, 'public Windows bytes unavailable')
        while block := response.read(1024**2):
            size += len(block)
            need(size <= expected_size, 'public Windows download exceeds sealed size')
            digest.update(block)
    need(size == expected_size, 'public Windows download truncated')
    return {'bytes': size, 'sha256': digest.hexdigest(), 'anonymous': True, 'fullStream': True}


def verify_windows_public(api, *, root=ROOT, download=anonymous_digest):
    windows_seal(root)
    release = api(RELEASE_REPO, 'releases/tags/' + WINDOWS_TAG)
    need(release.get('id') == 462433838 and release.get('tag_name') == WINDOWS_TAG
         and release.get('draft') is False and release.get('prerelease') is True,
         'sealed Windows release changed')
    assets = release.get('assets', [])
    need(len(assets) == len(WINDOWS_ASSETS) and {row.get('name') for row in assets} == set(WINDOWS_ASSETS),
         'Windows public asset inventory changed')
    results = {}
    for row in assets:
        name = row['name']; ident, size, digest = WINDOWS_ASSETS[name]
        url = f'https://github.com/{RELEASE_REPO}/releases/download/{WINDOWS_TAG}/{name}'
        need((row.get('id'), row.get('size'), row.get('digest'), row.get('browser_download_url'))
             == (ident, size, 'sha256:' + digest, url), 'Windows asset identity/digest changed')
        result = download(url, size)
        need(result == {'bytes': size, 'sha256': digest, 'anonymous': True, 'fullStream': True},
             'Windows public full bytes changed')
        results[name] = {'id': ident, **result}
    feed_name = 'platforms/windows/mouse-x64/latest.json'
    record = api(RELEASE_REPO, 'contents/' + feed_name + '?ref=main')
    need(record.get('type') == 'file' and record.get('encoding') == 'base64', 'Windows feed unavailable')
    feed = base64.b64decode(record['content'], validate=False)
    need(record.get('sha') == blob(feed) and sha(feed) == WINDOWS_FILES[feed_name], 'Windows public feed changed')
    result = download(f'https://raw.githubusercontent.com/{RELEASE_REPO}/main/{feed_name}', len(feed))
    need(result == {'bytes': len(feed), 'sha256': sha(feed), 'anonymous': True, 'fullStream': True},
         'anonymous Windows feed changed')
    return {'schema': 1, 'status': 'PASS', 'source': BASE, 'release': 462433838,
            'checkedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'assets': results, 'feed': result, 'publish': False}


def verify_no_foreign_mac_release(api, pin):
    release = api(RELEASE_REPO, 'releases/tags/quadro-macos-v6.0.46-arm64', missing=True)
    if release is None:
        return
    packages = {**pin['packages'], 'Quadro-Browser-6.0.46-mac-arm64.dmg': pin['packages']['Mouse-Browser-6.0.46-mac-arm64.dmg']}
    for asset in release.get('assets', []):
        if asset.get('name') in packages:
            expected = packages[asset['name']]
            need((asset.get('size'), asset.get('digest')) == (expected['size'], 'sha256:' + expected['sha256']),
                 'a different Mac46 public package already exists')


def production_proof(module, *, root=ROOT, import_base=False):
    value = ready_definition(root)
    output, api, pin = module['OUT'], module['api'], module['PIN']
    need(pin.get('source') == value['actualMac']['source'], 'production proof uses another source')
    file = Path(output) / 'mouse646-harness-base-candidate.zip'
    if import_base:
        record = api(SOURCE_REPO, f'actions/artifacts/{BASE_CANDIDATE["artifact"]}')
        need(record.get('id') == BASE_CANDIDATE['artifact'] and record.get('name') == 'mouse-arm64-candidate'
             and record.get('expired') is False and record.get('size_in_bytes') == BASE_CANDIDATE['size']
             and record.get('digest') == 'sha256:' + BASE_CANDIDATE['sha256']
             and record.get('workflow_run', {}).get('id') == BASE_CANDIDATE['run']
             and record.get('workflow_run', {}).get('head_sha') == BASE, 'accepted base artifact binding changed')
        with SOURCE['parent_descriptor'](output, file.name, create=True) as (parent, leaf):
            descriptor_fd = os.open(leaf, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                    0o600, dir_fd=parent)
            with os.fdopen(descriptor_fd, 'wb') as stream:
                subprocess.run(['gh', 'api', f'repos/{SOURCE_REPO}/actions/artifacts/{BASE_CANDIDATE["artifact"]}/zip'],
                               stdout=stream, check=True, timeout=180)
    base_raw = read(output, file.name, limit=BASE_CANDIDATE['size'])
    need(len(base_raw) == BASE_CANDIDATE['size'] and sha(base_raw) == BASE_CANDIDATE['sha256'],
         'complete accepted base artifact bytes differ')
    import io
    with zipfile.ZipFile(io.BytesIO(base_raw)) as archive:
        names = [entry.filename for entry in archive.infolist()]
        need(len(names) == 4 and set(names) == set(BASE_PACKAGES) | {'mouse-build.json', 'SHA256SUMS.txt'},
             'accepted base candidate inventory differs')
        for name, expected in BASE_PACKAGES.items():
            raw = archive.read(name)
            need(len(raw) == expected['size'] and sha(raw) == expected['sha256'], 'base package bytes differ')
        package_name = 'Mouse-Browser-6.0.46-mac-arm64.zip'
        base_package = archive.read(package_name)
        base_dmg = archive.read('Mouse-Browser-6.0.46-mac-arm64.dmg')
    current_package = read(output, package_name, limit=PAYLOAD['MAX_PACKAGE'])
    expected = pin['packages'][package_name]
    need(len(current_package) == expected['size'] and sha(current_package) == expected['sha256'],
         'actual derivative app ZIP differs from its pin')
    result = PAYLOAD['verify'](base_package, current_package, value['changedFiles'])
    result['baseDMGToZIP'] = verify_base_bundle(base_dmg, base_package)
    result.update(productBase=BASE, actualMac=value['actualMac'], baseCandidate=BASE_CANDIDATE,
                  actualPackages=pin['packages'])
    SOURCE['write_bytes'](output, 'mouse646-harness-production.json', (json.dumps(result, indent=2) + '\n').encode())
    return result


def verify_base_bundle(dmg, package):
    need(sys.platform == 'darwin', 'complete base DMG proof requires the native Mac publisher')
    with tempfile.TemporaryDirectory(prefix='mouse646-base-bundle-', dir=os.environ.get('RUNNER_TEMP')) as directory:
        root = Path(directory)
        (root / 'base.dmg').write_bytes(dmg)
        mount = root / 'mount'; mount.mkdir()
        attached = False
        try:
            subprocess.run(['hdiutil', 'attach', str(root / 'base.dmg'), '-nobrowse', '-readonly',
                            '-mountpoint', str(mount)], check=True, timeout=60, capture_output=True)
            attached = True
            app = mount / 'Mouse Browser.app'
            subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)],
                           check=True, timeout=60, capture_output=True)
            result = PAYLOAD['verify_installed'](app, package)
            result.update(scope='accepted-base-dmg-versus-complete-base-zip', source=BASE,
                          baseCandidate=BASE_CANDIDATE)
            return result
        finally:
            if attached or os.path.ismount(mount):
                subprocess.run(['hdiutil', 'detach', str(mount)], check=True, timeout=60, capture_output=True)


def _account(read_artifact, build, value, root):
    original = runpy.run_path(str(TOOLS / 'mouse646-new-evidence.py'))
    receipt = 'mouse-645-account-acceptance.json'
    raw, accepted, files = original['inventory'](read_artifact, receipt, r'mouse-645-account-[a-z0-9.-]+')
    with tempfile.TemporaryDirectory(prefix='mouse646-mac-harness-account-') as directory:
        temp = Path(directory)
        proof = temp / 'evidence'; proof.mkdir()
        SOURCE['write_bytes'](proof, receipt, raw)
        for name, content in files.items():
            SOURCE['write_bytes'](proof, name, content)
        graph = temp / 'mouse646-source'; graph.mkdir()
        for name in SOURCE['FILES']:
            SOURCE['write_bytes'](graph, name, expected_source(name, value, root=root))
        # The independent verifier/manifest/reader are unchanged. Their normal
        # relative imports resolve to this separately sealed Mac graph.
        SOURCE['write_bytes'](temp, 'mouse646-account-evidence.cjs', read(root, 'tools/mouse646-account-evidence.cjs'))
        env = {key: content for key, content in os.environ.items() if key not in ('GH_TOKEN', 'GITHUB_TOKEN')}
        result = subprocess.run(['node', str(temp / 'mouse646-account-evidence.cjs'), str(proof), 'darwin', 'arm64'],
                                capture_output=True, check=True, timeout=60, env=env)
        need(len(result.stdout) <= 2 * 1024**2, 'oversized Mac account reader result')
        verified = json.loads(result.stdout)
    need(verified.get('accepted') == accepted, 'Mac account receipt differs from independently recomputed facts')
    if build is not None:
        need(set(original['ACCOUNT_TOKENS']) <= set(build.get('tests', []))
             and build.get('account645') == verified['binding'], 'actual H build omits account proof')
    return accepted


def account(read_artifact, build=None, *, root=ROOT):
    return _account(read_artifact, build, ready_definition(root), root)


def source_account(read_artifact, build, *, root=ROOT):
    """Read-only H source replay before merge; grants no import/publication readiness."""
    value = definition(root)
    need(isinstance(build, dict) and build.get('source') == REVIEWED_SOURCE['source']
         and build.get('version') == '6.0.46' and build.get('platform') == 'darwin'
         and build.get('arch') == 'arm64', 'source account replay is not the exact reviewed Mac H build')
    return _account(read_artifact, build, value, root)


def supplemental(module, *, fresh=False, root=ROOT):
    ready_definition(root)
    extra = runpy.run_path(str(TOOLS / 'mouse646-extra-evidence.py'))
    original = runpy.run_path(str(TOOLS / 'mouse646-new-evidence.py'))
    pin, output = module['PIN'], module['OUT']
    extra['validate_pin'](pin, 'darwin')
    extra['verify_helper_bytes'](output)
    build = None if fresh else json.loads(read(output, 'mouse-build.json'))
    if build is not None:
        extra['source_manifest'](build, pin)
    from contextlib import nullcontext
    archive = nullcontext(None) if fresh else extra['artifact'](module['api'], pin,
        id_key='verificationArtifact', hash_key='verificationSHA256', name='mouse-arm64-verification', output=output)
    with archive as opened:
        reader = (lambda name: read(output, name, limit=72 * 1024**2)) if fresh else opened.read
        values = []
        for label, entry in [('638-feedback', 'feedback'), ('639-adblock', 'adblock'),
                             ('640-settings', 'settings'), ('641-workspace', 'workspace'),
                             ('642-controls', 'controls'), ('643-polish', 'polish'),
                             ('644-sync', 'sync644'), ('644-branding', 'branding644')]:
            values.append((label, extra[entry](reader, platform='darwin', arch='arm64', build=build)))
        values.append(('645-identity', original['identity'](reader, build, platform='darwin', arch='arm64')))
        values.append(('645-account', account(reader, build, root=root)))
    prefix = 'installed' if fresh else 'source'
    for label, result in values:
        SOURCE['write_bytes'](output, prefix + label + '-independent.json', (json.dumps(result, indent=2) + '\n').encode())
    if not fresh:
        print('MOUSE_645_SOURCE_MAC_SUPPLEMENTAL_ACCEPTANCE_PASS', flush=True)
    return dict(values)


def before_import(module):
    if not configured():
        return
    ready_definition()
    verify_no_foreign_mac_release(module['api'], module['PIN'])
    # Full source comparison precedes execution of any imported H helper.
    source = verify_source_tree(module['api'])
    module['OUT'].mkdir(exist_ok=True)
    SOURCE['write_bytes'](module['OUT'], 'mouse646-harness-source.json', (json.dumps(source, indent=2) + '\n').encode())
    public = verify_windows_public(module['api'])
    SOURCE['write_bytes'](module['OUT'], 'mouse646-harness-windows-before-import.json', (json.dumps(public, indent=2) + '\n').encode())


def after_import(module):
    if not configured():
        return SOURCE['fetch'](module['api'], module['SOURCE'], module['HEAD'], module['OUT'])
    production_proof(module, import_base=True)
    fetch_graph(module['api'], module['SOURCE'], module['HEAD'], module['OUT'])


def before_phase(module, phase):
    need(phase in ('publish', 'channel'), 'unknown publication phase')
    verify_graph(module['OUT'])
    if configured():
        production_proof(module)
        verify_no_foreign_mac_release(module['api'], module['PIN'])
        public = verify_windows_public(module['api'])
        SOURCE['write_bytes'](module['OUT'], 'mouse646-harness-windows-before-' + phase + '.json',
                              (json.dumps(public, indent=2) + '\n').encode())


def installed_bundle(application, output, *, root=ROOT):
    if configured(root):
        value = ready_definition(root)
        provenance = {'productBase': BASE, 'actualMac': value['actualMac'], 'mode': MODE}
    else:
        provenance = {'mode': 'same-source'}
    pin_raw = read(root, 'staging/mouse/6.0.46-arm64/pin.json')
    pin = json.loads(pin_raw)
    name = 'Mouse-Browser-6.0.46-mac-arm64.zip'
    package = read(output, name, limit=PAYLOAD['MAX_PACKAGE'])
    need(len(package) == pin['packages'][name]['size'] and sha(package) == pin['packages'][name]['sha256'],
         'installed comparison does not use the actual pinned ZIP')
    result = PAYLOAD['verify_installed'](application, package)
    result.update(source=pin['source'], pinSHA256=sha(pin_raw), provenance=provenance,
                  recordedAt=datetime.datetime.now(datetime.timezone.utc).isoformat())
    SOURCE['write_bytes'](output, 'mouse646-harness-installed-bundle.json', (json.dumps(result, indent=2) + '\n').encode())
    return result


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'verify-import':
        verify_graph(Path(sys.argv[2]))
        print('MOUSE_646_MAC_SOURCE_HELPERS_PASS')
    elif len(sys.argv) == 4 and sys.argv[1] == 'verify-installed':
        installed_bundle(sys.argv[2], Path(sys.argv[3]))
        print('MOUSE_646_COMPLETE_DMG_ZIP_BUNDLE_PASS')
    else:
        raise SystemExit('Expected verify-import IMPORTED_DIRECTORY or verify-installed APP IMPORTED_DIRECTORY')
