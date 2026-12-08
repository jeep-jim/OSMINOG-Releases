#!/usr/bin/env python3
"""Build a local R4 candidate from immutable d35, then run its affected suite once.

Only the isolated output is written. Git operations are read-only. No network,
native runtime, owner worktree/index/ref mutation or publisher baseline runs.
"""
import argparse
import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

ROOT = Path('/workspace/scratch/45f4a6378df3')
OWNER = Path('/tmp/mouse65-windows-publisher')
ORIGINAL = 'd35a6452004d6cdf3a1051f5f654bc0b9a8c3953'
OLD_P = '9d4d70fd1b3aa0b867a329d5fd3d2535207e8456'
BASE = '44010e1b141cb13995d8aab24eac197b552ba495'
BASE_TREE = '49cf2d6806b7a6c0f3e2e09be9655ffca533a60e'
PUB_SHA = '14f6e10b8d7dcf5e9b59511db6f29ab31e764b028857553f8a3e2025fd5a1dc5'
H, SW, W, TEST = ('tools/mouse665-windows-source-review.py', '.github/workflows/review-mouse665-windows-source.yml',
                  'verify-mouse665-windows-publisher-proofs.py', 'tools/test_mouse665_windows_source_review.py')
PATHS = (H, SW, W, TEST)
ORIGINAL_PINS = {
    H: (32029, '441b354c914b59f0dbd04a1f838552b7be7c9714c184a8a936a9a940b3880acd'),
    SW: (2760, '2c02edfd21fc7881425fb7045116cea9aacc297afada592a2dbaab4b7c9722b4'),
    W: (12810, 'bc3a8967e5c7b3f69585b388fb303829e7a4ae643e36edd516e147c80566d41c'),
    TEST: (9098, '57b13c967efd2e7db339ca1457416b49d6b26f6cdafa18f812a0b1ec717f00e0'),
}

def need(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def oid(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()

def git(*args):
    return subprocess.run(['git', '-C', str(OWNER), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}).stdout

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', type=Path, required=True)
    out = ap.parse_args().output.absolute()
    need(not out.exists(), 'Output must be new, preserving every prior execution')
    helper = (ROOT / 'mouse65-review-stage-q/assemble_stage_q.py').read_bytes()
    need(sha(helper) == 'f27889043b0fd6dd6da0d08fcc89a56b1e97d54a1c36fba94783801ad462a286', 'Tree utility mismatch')
    u = {'__name__': 'r4_pure_tree_helpers'}
    exec(helper.decode().split('\ndef main():', 1)[0], u)
    original_meta = git('show', '-s', '--format=%H%n%P%n%T%n%aI%n%cI%n%s', ORIGINAL).decode().splitlines()
    before = {'head': git('rev-parse', 'HEAD').decode().strip(), 'status': git('status', '--porcelain=v1').decode()}
    p4 = ROOT / 'mouse65-review-stage-p4'
    inventory_data = (p4 / 'snapshot/candidate-tree-inventory.json').read_bytes()
    base = u['inventory_rows'](json.loads(inventory_data))
    need(len(base) == 5277 and u['tree_oid'](base) == BASE_TREE, 'Wrong actual P4 base')
    receipt_data = (p4 / 'remote/closed-receipt.json').read_bytes()
    need(sha(receipt_data) == 'f3101ca9ad75d42f9e871b8f9709633897ef6e09f6908810704e4bbb5b1ff6c4', 'P4 remote receipt differs')
    receipt = json.loads(receipt_data)
    need(receipt['commit'] == BASE and receipt['tree'] == BASE_TREE and receipt['allFullReadbacksAndRefVerified'], 'P4 remote closure missing')
    out.mkdir(parents=True)
    def save(path, data):
        p = out / path; p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as f: f.write(data)
        return {'path': path, 'bytes': len(data), 'sha256': sha(data)}
    def js(path, value):
        return save(path, (json.dumps(value, ensure_ascii=True, indent=2) + '\n').encode())
    support = [save('base-tree-inventory.json', inventory_data), save('base-remote-closed-receipt.json', receipt_data)]
    original = dict(zip(['commit', 'parent', 'tree', 'authorDate', 'committerDate', 'subject'], original_meta))
    support.append(js('original-commit.json', original))
    data = {path: git('show', ORIGINAL + ':' + path) for path in PATHS}
    for path, raw in data.items():
        need((len(raw), sha(raw)) == ORIGINAL_PINS[path], 'Immutable R input differs: ' + path)
    new, repins = dict(data), {path: [] for path in PATHS}
    def replace(path, old, new_value):
        need(new[path].count(old.encode()) == 1, 'Pin replacement must be unique: ' + path)
        new[path] = new[path].replace(old.encode(), new_value.encode())
        repins[path].append({'old': old, 'new': new_value})
    for path in (H, SW, TEST): replace(path, OLD_P, BASE)
    h = sha(new[H]); replace(W, ORIGINAL_PINS[H][1], h)
    need(("PUBLISHER = ('tools/mouse665-windows-publish.py', '" + PUB_SHA + "')").encode() in new[W], 'Publisher authority must stay exact')
    changes, target, elements, diff, contents = [], dict(base), [], [], {}
    for path in PATHS:
        source = save('original/' + path, data[path]); source['blob'] = oid(data[path])
        old = (ROOT / 'mouse65-review-stage-r-p3/candidate' / path).read_bytes()
        need(oid(old) == base[path]['oid'], 'Actual base preimage differs: ' + path)
        old_pin = save('base/' + path, old)
        candidate = save('candidate/' + path, new[path])
        reverse = new[path]
        for step in reversed(repins[path]):
            need(reverse.count(step['new'].encode()) == 1, 'Reverse pin not unique')
            reverse = reverse.replace(step['new'].encode(), step['old'].encode())
        need(reverse == data[path], 'Changes exceed exact authority substitutions')
        blob = oid(new[path])
        changes.append({'path': path, 'status': 'M', 'mode': '100644', 'type': 'blob', 'bytes': len(new[path]), 'sha256': sha(new[path]),
                        'blob': blob, 'contentPath': candidate['path'], 'original': source, 'baseContent': old_pin, 'old': base[path], 'repins': repins[path]})
        target[path] = {'path': path, 'mode': '100644', 'type': 'blob', 'oid': blob}
        elements.append({'path': path, 'mode': '100644', 'type': 'blob', 'content': new[path].decode()})
        contents[path] = new[path]
        diff.extend(difflib.unified_diff(data[path].decode().splitlines(True), new[path].decode().splitlines(True), fromfile='original/' + path, tofile='candidate/' + path))
    pub_path = 'tools/mouse665-windows-publish.py'
    pub = (p4 / 'snapshot/candidate' / pub_path).read_bytes()
    need(sha(pub) == PUB_SHA and oid(pub) == base[pub_path]['oid'], 'Actual P4 publisher differs')
    pub_pin = save('candidate/' + pub_path, pub)
    contents[pub_path] = pub
    dependencies = [{**pub_pin, 'repositoryPath': pub_path, 'blob': oid(pub)}]
    unchanged = []
    for path in ['tools/mouse665-windows-pin.json', 'tools/mouse665-windows-source-review.json', 'tools/mouse665-windows-publication-review.json',
                 'tools/mouse665-windows-macos-prerequisite.json', 'tools/mouse665-windows-final-report-contract.json']:
        raw = (p4 / 'snapshot/unchanged' / path).read_bytes()
        need(oid(raw) == base[path]['oid'], 'Inactive base spec changed')
        unchanged.append({**save('unchanged/' + path, raw), 'repositoryPath': path, 'blob': oid(raw)})
        contents[path] = raw
    u['check_inactive_specs'](contents)
    support.append(save('identity-only-repin.diff', ''.join(diff).encode()))
    need({path for path in base if target[path] != base[path]} == set(PATHS), 'Unclosed R delta')
    tree = u['tree_oid'](target)
    inv = js('candidate-tree-inventory.json', {'schema': 1, 'base': BASE, 'tree': tree, 'entryCount': len(target), 'entries': [target[p] for p in sorted(target)]})
    def input_pins():
        result = []
        for path in (*PATHS, pub_path):
            raw = (out / 'candidate' / path).read_bytes()
            result.append({'path': path, 'bytes': len(raw), 'sha256': sha(raw), 'blob': oid(raw)})
        return result
    inputs_before = input_pins()
    argv = [sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tools', '-p', 'test_mouse665_windows_source_review.py', '-v']
    started = datetime.datetime.now(datetime.timezone.utc).isoformat(); clock = time.monotonic()
    ran = subprocess.run(argv, cwd=out / 'candidate', env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUNBUFFERED': '1'}, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    elapsed = time.monotonic() - clock
    stdout = save('source-review-tests.stdout', ran.stdout); stderr = save('source-review-tests.stderr', ran.stderr)
    combined = save('source-review-tests.log', ran.stdout + ran.stderr)
    inputs_after = input_pins()
    count = re.search(rb'Ran (\d+) tests? in ', ran.stderr)
    execution = {'schema': 1, 'startedAtUTC': started, 'finishedAtUTC': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'runtime': sys.version,
        'pythonExecutable': sys.executable, 'hostPlatform': platform.platform(), 'argv': argv, 'cwd': str(out / 'candidate'), 'exitCode': ran.returncode,
        'elapsedSeconds': elapsed, 'testCount': int(count.group(1)) if count else None, 'stdout': stdout, 'stderr': stderr, 'combinedLog': combined,
        'inputsBefore': inputs_before, 'inputsAfter': inputs_after, 'inputBytesStable': inputs_before == inputs_after,
        'fixtureOnly': True, 'networkAccessByTest': False, 'nativeAcceptance': False, 'publisherBaselineRerun': False}
    ep = js('source-review-tests-execution.json', execution)
    need(ran.returncode == 0 and execution['testCount'] == 4 and execution['inputBytesStable'], 'Affected R suite failed; original outputs preserved')
    request = js('create-tree-payload.json', {'repository_full_name': 'jeep-jim/OSMINOG-Releases', 'base_tree_sha': BASE_TREE, 'tree_elements': elements})
    cp = js('create-commit-payload.json', {'repository_full_name': 'jeep-jim/OSMINOG-Releases', 'parent_sha': BASE, 'tree_sha': tree,
        'message': 'chore(mouse65): bind the complete 77-original source reviewer to preserved publisher\n\nPreserve immutable ' + ORIGINAL + ' source, native wrapper and original-byte tests.\nChange only four immutable authority references; retain all NULL/NOT_READY specifications.\nNo source acceptance or publication is activated.\n'})
    after = {'head': git('rev-parse', 'HEAD').decode().strip(), 'status': git('status', '--porcelain=v1').decode()}
    support.append(js('owner-readonly-observation.json', {'before': before, 'after': after, 'unchanged': before == after, 'immutableSourceUsed': ORIGINAL, 'ownerMutated': False}))
    assembler = save('assembler-snapshot.py', Path(__file__).read_bytes())
    manifest = {'schema': 1, 'kind': 'inactive-r4-complete77-source-reviewer', 'repository': 'jeep-jim/OSMINOG-Releases',
        'base': {'commit': BASE, 'tree': BASE_TREE, 'paths': 5277, 'fullRemoteReadbacksClosed': True}, 'originalReviewer': original,
        'intended': {'parent': BASE, 'tree': tree, 'branch': 'mouse/prepare65-windows-review', 'newCommit': None}, 'changes': changes,
        'modifiedPaths': list(PATHS), 'addedPaths': [], 'deletedPaths': [], 'unchangedBasePaths': 5273, 'changedContentBytes': sum(len(new[p]) for p in PATHS),
        'repinCount': 4, 'sourceCodeChangesBeyondReversiblePins': False, 'candidateInventory': inv, 'dependencies': dependencies,
        'unchangedSpecifications': unchanged, 'supportingFiles': support, 'hashes': {'P': BASE, 'publisher': PUB_SHA, 'H': h, 'SW': sha(new[SW]), 'W': sha(new[W])},
        'request': request, 'commitRequest': cp, 'assembler': assembler, 'affectedTestExecution': ep, 'affectedSuiteExecutedOnce': True,
        'publisherBaselineRerun': False, 'nativeTestsExecuted': False, 'ownerMutated': False, 'remoteMutationsPerformed': False,
        'readiness': 'NOT_READY', 'sourceAccepted': False, 'publicationAccepted': False, 'publicationAllowed': False, 'futureQRequiresActualRCommit': True}
    mp = js('manifest.json', manifest)
    print(json.dumps({'manifest': mp, 'request': request, 'commitRequest': cp, 'tree': tree, 'hashes': manifest['hashes'],
                      'tests': execution['testCount'], 'exitCode': ran.returncode, 'testExecution': ep, 'ownerStable': before == after}))

if __name__ == '__main__':
    main()
