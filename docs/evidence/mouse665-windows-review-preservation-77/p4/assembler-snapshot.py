#!/usr/bin/env python3
"""Create a closed, read-only Git snapshot for the inactive Mouse65 P4 stage.

Reads immutable Git objects and previously verified receipts. Writes only a new
local output directory; no Git index/ref, network, source code or tests execute.
"""
import argparse
import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path('/workspace/scratch/45f4a6378df3')
OWNER = Path('/tmp/mouse65-windows-publisher')
BASE = 'e11f1cf797cc559009bb45eab5382a5640eba52b'
BASE_TREE = 'd8c022e42e4d4c2aac807439c339f2657b020ee1'
ORIGINAL = '9d4d70fd1b3aa0b867a329d5fd3d2535207e8456'
REPOSITORY = 'jeep-jim/OSMINOG-Releases'
BRANCH = 'mouse/prepare65-windows-review'
PINS = {
    'tools/mouse665-windows-publish.py': (74190, '14f6e10b8d7dcf5e9b59511db6f29ab31e764b028857553f8a3e2025fd5a1dc5', 'd176a32d3c853695a68b13200694f87d270b7e25'),
    'tools/test_mouse665_windows_publish.py': (40822, 'c4aafe829852c388a5003d74afad537baf65185eb75c3316d07577c92d5a8e7a', '1e25f057fc5f7a8512fca991a2307ad3d1e1dc09'),
}

def need(value, label):
    if not value:
        raise ValueError(label)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def oid(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()

def git(*args):
    return subprocess.run(['git', '-C', str(OWNER), *args], env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'},
                          check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', required=True, type=Path)
    out = ap.parse_args().output.absolute()
    need(not out.exists(), 'Output already exists')
    before = {'head': git('rev-parse', 'HEAD').decode().strip(), 'status': git('status', '--porcelain=v1').decode()}
    qm = json.loads((ROOT / 'mouse65-review-stage-q/manifest.json').read_bytes())
    helper = (ROOT / 'mouse65-review-stage-q/assemble_stage_q.py').read_bytes()
    need(sha(helper) == qm['assembler']['sha256'] == 'f27889043b0fd6dd6da0d08fcc89a56b1e97d54a1c36fba94783801ad462a286', 'Pure tree utility differs')
    util = {'__name__': 'p4_pure_tree_helpers'}
    exec(helper.decode().split('\ndef main():', 1)[0], util)
    base_data = (ROOT / 'mouse65-review-preservation-e-receipt/candidate-tree-inventory.json').read_bytes()
    need(sha(base_data) == 'fedce9878020deca09b4c9ece746da028caf3743e26dc6a4d68a4dc147d1d958', 'Base inventory differs')
    base = util['inventory_rows'](json.loads(base_data))
    need(len(base) == 5277 and util['tree_oid'](base) == BASE_TREE, 'Wrong actual E-receipt base tree')
    receipt = (ROOT / 'mouse65-review-preservation-e-receipt/remote-closed-receipt.json').read_bytes()
    need(sha(receipt) == '2317d871015ee973f638475dbae67f3b2046991a390f69898df7fc2ba4660c88', 'Base remote receipt differs')
    rr = json.loads(receipt)
    need(rr['commit'] == BASE and rr['tree'] == BASE_TREE and rr['allFullReadbacksAndRefVerified'], 'Base is not closed')
    out.mkdir(parents=True)
    def save(path, data):
        p = out / path
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as f:
            f.write(data)
        return {'path': path, 'bytes': len(data), 'sha256': sha(data)}
    def js(path, value):
        return save(path, (json.dumps(value, ensure_ascii=True, indent=2) + '\n').encode())
    supporting = [save('base-tree-inventory.json', base_data), save('base-remote-closed-receipt.json', receipt)]
    metadata = git('show', '-s', '--format=%H%n%P%n%T%n%aI%n%cI%n%s', ORIGINAL).decode().splitlines()
    need(metadata[0] == ORIGINAL and metadata[2] == '9d937158af13b478f999c4f88aa32246dbfdd985', 'Original immutable P changed')
    original = dict(zip(['commit', 'parent', 'tree', 'authorDate', 'committerDate', 'subject'], metadata))
    supporting.append(js('original-commit.json', original))
    contents, target, changes, elements, diffs = {}, dict(base), [], [], []
    for path, (size, digest, blob) in PINS.items():
        data = git('show', ORIGINAL + ':' + path)
        need((len(data), sha(data), oid(data)) == (size, digest, blob), 'Wrong original P bytes: ' + path)
        need(base[path]['mode'] == '100644' and base[path]['type'] == 'blob', 'Unexpected base mode')
        old = git('cat-file', 'blob', base[path]['oid'])
        need(oid(old) == base[path]['oid'], 'Old blob mismatch')
        source = save('original/' + path, data)
        old_pin = save('base/' + path, old)
        copy = save('candidate/' + path, data)
        changes.append({'path': path, 'status': 'M', 'mode': '100644', 'type': 'blob', 'bytes': size,
                        'sha256': digest, 'blob': blob, 'contentPath': copy['path'], 'original': source,
                        'baseContent': old_pin, 'old': base[path], 'exactImmutableCopy': True})
        elements.append({'path': path, 'mode': '100644', 'type': 'blob', 'content': data.decode('utf-8')})
        target[path] = {'path': path, 'mode': '100644', 'type': 'blob', 'oid': blob}
        contents[path] = data
        diffs.extend(difflib.unified_diff(old.decode().splitlines(True), data.decode().splitlines(True), fromfile='a/' + path, tofile='b/' + path))
    unchanged = []
    for path in ['tools/mouse665-windows-pin.json', 'tools/mouse665-windows-source-review.json',
                 'tools/mouse665-windows-publication-review.json', 'tools/mouse665-windows-macos-prerequisite.json',
                 'tools/mouse665-windows-final-report-contract.json']:
        data = ((ROOT / 'mouse65-review-stage-t/candidate' / path).read_bytes() if path.endswith('final-report-contract.json')
                else git('cat-file', 'blob', base[path]['oid']))
        need(oid(data) == base[path]['oid'], 'Inactive specification differs from actual remote base')
        pin = save('unchanged/' + path, data)
        unchanged.append({**pin, 'repositoryPath': path, 'blob': base[path]['oid']})
        contents[path] = data
    util['check_inactive_specs'](contents)
    for source_path, name, expected in [
        (Path('/tmp/mouse65-peer-publisher-system-menu77/semantic-peer-report.json'), 'semantic-peer-report.json', 'f0443b3338482263298be0a45afc96e637d6f338a5484961df1492e2121427a5'),
        (Path('/tmp/mouse65-peer-publisher-system-menu77/author-originals/docs/desktop/evidence/mouse665-windows-public-retry-pra/publisher-retry-receipt.json'), 'author-publisher-retry-receipt.json', 'f39d13e78dfa4feaa381df6a9cce9fa0801ccf947fa23b94088ec9928426e231')]:
        data = source_path.read_bytes()
        need(sha(data) == expected, 'Original peer/receipt changed')
        supporting.append(save(name, data))
    tree = util['tree_oid'](target)
    need({p for p in base if target[p] != base[p]} == set(PINS) and len(target) == 5277, 'Delta is not closed to two files')
    supporting.append(save('base-to-p4.diff', ''.join(diffs).encode()))
    inventory = js('candidate-tree-inventory.json', {'schema': 1, 'base': BASE, 'tree': tree, 'entryCount': len(target), 'entries': [target[p] for p in sorted(target)]})
    request = js('create-tree-payload.json', {'repository_full_name': REPOSITORY, 'base_tree_sha': BASE_TREE, 'tree_elements': elements})
    commit = js('create-commit-payload.json', {'repository_full_name': REPOSITORY, 'parent_sha': BASE, 'tree_sha': tree,
        'message': 'chore(mouse65): preserve exact 77-original publisher with bounded public probes\n\nCopy only the two immutable publisher files from ' + ORIGINAL + '.\nPreserve all preparation history and leave review specifications NULL/NOT_READY.\nLater reader stages must bind this returned commit; no publication or active workflow is activated.\n'})
    after = {'head': git('rev-parse', 'HEAD').decode().strip(), 'status': git('status', '--porcelain=v1').decode()}
    supporting.append(js('owner-readonly-observation.json', {'before': before, 'after': after, 'unchanged': before == after, 'immutableSourceUsed': ORIGINAL, 'ownerMutated': False}))
    assembler = save('assembler-snapshot.py', Path(__file__).read_bytes())
    manifest = {'schema': 1, 'kind': 'inactive-p4-exact-77-original-publisher-snapshot', 'createdAtUTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'repository': REPOSITORY, 'base': {'commit': BASE, 'tree': BASE_TREE, 'paths': 5277, 'fullRemoteReadbacksClosed': True},
        'originalPublisher': original, 'intended': {'parent': BASE, 'tree': tree, 'branch': BRANCH, 'newCommit': None},
        'changes': changes, 'modifiedPaths': list(PINS), 'addedPaths': [], 'deletedPaths': [], 'changedContentBytes': sum(v[0] for v in PINS.values()),
        'unchangedBasePaths': 5275, 'candidateInventory': inventory, 'unchangedSpecifications': unchanged, 'supportingFiles': supporting,
        'request': request, 'commitRequest': commit, 'assembler': assembler, 'originalPublisherSemanticsChanged': False,
        'newTestsExecuted': False, 'authorRecordedPublisherTests': 29, 'authorRawStdoutIndependentlyAvailableHere': False,
        'testEvidenceScope': 'The copied original author JSON records 29 passing tests; its referenced stdout files are not in the committed evidence prefix. No baseline is rerun for this exact byte copy.',
        'selected77Originals': {'total': 77, 'json': 29, 'png': 47, 'log': 1},
        'downstreamReadersStillHistoricalUntilR4Q4T4': True, 'readiness': 'NOT_READY', 'sourceAccepted': False,
        'publicationAccepted': False, 'publicationAllowed': False, 'remoteMutationsPerformed': False}
    mp = js('manifest.json', manifest)
    print(json.dumps({'manifest': mp, 'request': request, 'commitRequest': commit, 'tree': tree, 'changedPaths': list(PINS),
                      'bytes': manifest['changedContentBytes'], 'ownerStable': before == after}, ensure_ascii=False))

if __name__ == '__main__':
    main()
