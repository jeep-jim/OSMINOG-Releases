#!/usr/bin/env python3
"""Locally repin immutable Q19a to actual P4/R4 and execute only six affected tests."""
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
ORIGINAL = '19a6f785a0b27de0ee4ffbdb5896b66ae9da320d'
OLD_P = '9d4d70fd1b3aa0b867a329d5fd3d2535207e8456'
OLD_R = 'd35a6452004d6cdf3a1051f5f654bc0b9a8c3953'
P = '44010e1b141cb13995d8aab24eac197b552ba495'
R = '633f0aa3b973f93dfaab18b3c4bd08647eab8622'
BASE_TREE = '9ae055306ba97d3588de6d099547e0cc8b8adc9d'
HELPER = 'tools/mouse665-windows-publication-review.py'
WORKFLOW = '.github/workflows/review-mouse665-windows-publication.yml'
TEST = 'tools/test_mouse665_windows_publication_review.py'
PATHS = (HELPER, WORKFLOW, TEST)
ORIGINAL_PINS = {
    HELPER: (37832, 'ca7134781fdb53c3ead192627c58e1af60a382f82b5204fb24b95ac2c60f30fa'),
    WORKFLOW: (3529, '872c9dd2d177a555069555dafafdb7a400924e4ffeec7d57cbf80dcf2467f71d'),
    TEST: (11252, 'af6533348fb9dc7de55623fb8f3454079843cfb55ef4bd71c9d5995954faa3ef'),
}

def need(value, message):
    if not value: raise ValueError(message)

def sha(data): return hashlib.sha256(data).hexdigest()

def oid(data): return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()

def git(*args):
    return subprocess.run(['git', '-C', str(OWNER), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}).stdout

def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument('--output', type=Path, required=True)
    out = ap.parse_args().output.absolute(); need(not out.exists(), 'Output must be new')
    rdir = ROOT / 'mouse65-review-stage-r4'; pdir = ROOT / 'mouse65-review-stage-p4'
    raw_receipt = (rdir / 'remote/closed-receipt.json').read_bytes()
    need(sha(raw_receipt) == '21cf50ff877fbf884c0a826c685b8e567952c941525a851ccd950ce16de88b47', 'R4 closure differs')
    closed = json.loads(raw_receipt); need(closed['commit'] == R and closed['tree'] == BASE_TREE and closed['allFullReadbacksAndRefVerified'], 'Wrong R4 closure')
    utility = (ROOT / 'mouse65-review-stage-q/assemble_stage_q.py').read_bytes()
    need(sha(utility) == 'f27889043b0fd6dd6da0d08fcc89a56b1e97d54a1c36fba94783801ad462a286', 'Pure tree helper differs')
    u = {'__name__': 'q4_pure_helpers'}; exec(utility.decode().split('\ndef main():', 1)[0], u)
    invraw = (rdir / 'snapshot/candidate-tree-inventory.json').read_bytes(); base = u['inventory_rows'](json.loads(invraw))
    need(len(base) == 5277 and u['tree_oid'](base) == BASE_TREE, 'Base inventory mismatch')
    before = {'head': git('rev-parse', 'HEAD').decode().strip(), 'status': git('status', '--porcelain=v1').decode()}
    out.mkdir(parents=True)
    def save(path, data):
        target = out / path; target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as f: f.write(data)
        return {'path': path, 'bytes': len(data), 'sha256': sha(data)}
    def js(path, value): return save(path, (json.dumps(value, ensure_ascii=True, indent=2) + '\n').encode())
    supporting = [save('base-remote-closed-receipt.json', raw_receipt), save('base-tree-inventory.json', invraw)]
    fields = git('show', '-s', '--format=%H%n%P%n%T%n%aI%n%cI%n%s', ORIGINAL).decode().splitlines()
    original = dict(zip(['commit', 'parent', 'tree', 'authorDate', 'committerDate', 'subject'], fields))
    supporting.append(js('original-commit.json', original))
    old = {path: git('show', ORIGINAL + ':' + path) for path in PATHS}
    for path, data in old.items(): need((len(data), sha(data)) == ORIGINAL_PINS[path], 'Original Q bytes differ: ' + path)
    new, repins = dict(old), {path: [] for path in PATHS}
    def replace(path, old_text, new_text):
        need(new[path].count(old_text.encode()) == 1, 'Pin must occur exactly once: ' + old_text)
        new[path] = new[path].replace(old_text.encode(), new_text.encode())
        repins[path].append({'old': old_text, 'new': new_text})
    hashes = dict(closed['hashes'])
    old_hashes = {'SOURCE_REVIEW_HELPER_SHA': '441b354c914b59f0dbd04a1f838552b7be7c9714c184a8a936a9a940b3880acd',
                  'SOURCE_REVIEW_WORKFLOW_SHA': '2c02edfd21fc7881425fb7045116cea9aacc297afada592a2dbaab4b7c9722b4',
                  'INVENTORY_SHA': '441b354c914b59f0dbd04a1f838552b7be7c9714c184a8a936a9a940b3880acd',
                  'WRAPPER_SHA': 'bc3a8967e5c7b3f69585b388fb303829e7a4ae643e36edd516e147c80566d41c'}
    for path in PATHS:
        replace(path, OLD_P, P); replace(path, OLD_R, R)
    for name, key in [('SOURCE_REVIEW_HELPER_SHA', 'H'), ('SOURCE_REVIEW_WORKFLOW_SHA', 'SW'), ('INVENTORY_SHA', 'H'), ('WRAPPER_SHA', 'W')]:
        replace(HELPER, name + " = '" + old_hashes[name] + "'", name + " = '" + hashes[key] + "'")
    need(sum(map(len, repins.values())) == 10, 'Wrong replacement count')
    target, contents, changes, elements, patch = dict(base), {}, [], [], []
    historical_manifest = json.loads((ROOT / 'mouse65-review-stage-q/manifest.json').read_bytes())
    historical_changes = {row['path']: row for row in historical_manifest['changes']}
    for path in PATHS:
        source = save('original/' + path, old[path]); source['blob'] = oid(old[path])
        preimage = (ROOT / 'mouse65-review-stage-q' / historical_changes[path]['contentPath']).read_bytes()
        need(oid(preimage) == base[path]['oid'], 'Actual base preimage differs')
        preimage_pin = save('base/' + path, preimage); candidate = save('candidate/' + path, new[path])
        reversed_bytes = new[path]
        for step in reversed(repins[path]):
            need(reversed_bytes.count(step['new'].encode()) == 1, 'Reverse pin must be unique')
            reversed_bytes = reversed_bytes.replace(step['new'].encode(), step['old'].encode())
        need(reversed_bytes == old[path], 'Non-pin delta')
        blob = oid(new[path]); target[path] = {'path': path, 'mode': '100644', 'type': 'blob', 'oid': blob}; contents[path] = new[path]
        changes.append({'path': path, 'mode': '100644', 'type': 'blob', 'status': 'M', 'bytes': len(new[path]), 'sha256': sha(new[path]), 'blob': blob,
                        'contentPath': candidate['path'], 'old': base[path], 'baseContent': preimage_pin, 'original': source, 'repins': repins[path]})
        elements.append({'path': path, 'mode': '100644', 'type': 'blob', 'content': new[path].decode()})
        patch.extend(difflib.unified_diff(old[path].decode().splitlines(True), new[path].decode().splitlines(True), fromfile='original/' + path, tofile='candidate/' + path))
    dep_sources = {
        'tools/mouse665-windows-publish.py': pdir / 'snapshot/candidate/tools/mouse665-windows-publish.py',
        'tools/test_mouse665_windows_publish.py': pdir / 'snapshot/candidate/tools/test_mouse665_windows_publish.py',
        'tools/mouse665-windows-source-review.py': rdir / 'snapshot/candidate/tools/mouse665-windows-source-review.py',
        '.github/workflows/review-mouse665-windows-source.yml': rdir / 'snapshot/candidate/.github/workflows/review-mouse665-windows-source.yml',
        'verify-mouse665-windows-publisher-proofs.py': rdir / 'snapshot/candidate/verify-mouse665-windows-publisher-proofs.py',
    }
    dependencies = []
    for path in list(dep_sources) + ['tools/test_mouse665_windows_review.py', 'tools/mouse665-windows-site.py', '.github/workflows/publish-mouse665-windows.yml']:
        data = dep_sources[path].read_bytes() if path in dep_sources else git('cat-file', 'blob', base[path]['oid'])
        need(oid(data) == base[path]['oid'], 'Unchanged dependency mismatch: ' + path)
        pin = save('candidate/' + path, data); dependencies.append({**pin, 'repositoryPath': path, 'blob': oid(data)}); contents[path] = data
    unchanged = []
    for path in ['tools/mouse665-windows-pin.json', 'tools/mouse665-windows-source-review.json', 'tools/mouse665-windows-publication-review.json',
                 'tools/mouse665-windows-macos-prerequisite.json', 'tools/mouse665-windows-final-report-contract.json']:
        data = (pdir / 'snapshot/unchanged' / path).read_bytes(); need(oid(data) == base[path]['oid'], 'Inactive spec changed')
        unchanged.append({**save('unchanged/' + path, data), 'repositoryPath': path, 'blob': oid(data)}); contents[path] = data
    u['check_inactive_specs'](contents)
    hashes.update({'R': R, 'PH': sha(new[HELPER]), 'PW': sha(new[WORKFLOW])})
    tree = u['tree_oid'](target); need({path for path in base if target[path] != base[path]} == set(PATHS), 'Nonclosed delta')
    candidate_inventory = js('candidate-tree-inventory.json', {'schema': 1, 'base': R, 'tree': tree, 'entryCount': len(target), 'entries': [target[path] for path in sorted(target)]})
    supporting.append(save('identity-only-repin.diff', ''.join(patch).encode()))
    def inputs():
        rows = []
        for path in sorted(set(PATHS) | {row['repositoryPath'] for row in dependencies}):
            data = (out / 'candidate' / path).read_bytes(); rows.append({'path': path, 'bytes': len(data), 'sha256': sha(data), 'blob': oid(data)})
        return rows
    before_inputs = inputs(); need(len(before_inputs) == 11, 'Expected complete 11 inputs')
    argv = [sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tools', '-p', 'test_mouse665_windows_publication_review.py', '-v']
    started = datetime.datetime.now(datetime.timezone.utc).isoformat(); clock = time.monotonic()
    run = subprocess.run(argv, cwd=out / 'candidate', env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUNBUFFERED': '1'}, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    elapsed = time.monotonic() - clock
    stdout = save('publication-review-tests.stdout', run.stdout); stderr = save('publication-review-tests.stderr', run.stderr)
    log = save('publication-review-tests.log', run.stdout + run.stderr); after_inputs = inputs(); count = re.search(rb'Ran (\d+) tests? in ', run.stderr)
    execution = {'schema': 1, 'startedAtUTC': started, 'finishedAtUTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'runtime': sys.version, 'pythonExecutable': sys.executable, 'hostPlatform': platform.platform(), 'argv': argv, 'cwd': str(out / 'candidate'),
        'exitCode': run.returncode, 'elapsedSeconds': elapsed, 'testCount': int(count.group(1)) if count else None, 'stdout': stdout, 'stderr': stderr,
        'combinedLog': log, 'inputsBefore': before_inputs, 'inputsAfter': after_inputs, 'inputBytesStable': before_inputs == after_inputs,
        'fixtureOnly': True, 'networkAccessByTest': False, 'nativeAcceptance': False, 'publisherBaselineRerun': False}
    ep = js('publication-review-tests-execution.json', execution)
    need(run.returncode == 0 and execution['testCount'] == 6 and execution['inputBytesStable'], 'Affected Q suite failed; originals preserved')
    req = js('create-tree-payload.json', {'repository_full_name': 'jeep-jim/OSMINOG-Releases', 'base_tree_sha': BASE_TREE, 'tree_elements': elements})
    cp = js('create-commit-payload.json', {'repository_full_name': 'jeep-jim/OSMINOG-Releases', 'parent_sha': R, 'tree_sha': tree,
        'message': 'chore(mouse65): bind the 77-original publication reviewer to preserved P4 and R4\n\nKeep immutable ' + ORIGINAL + ' behavior and original-byte refusal gates.\nOnly ten immutable authority references change. All review specs remain NULL/NOT_READY.\nNo source, publication or active review workflow is activated.\n'})
    after = {'head': git('rev-parse', 'HEAD').decode().strip(), 'status': git('status', '--porcelain=v1').decode()}
    supporting.append(js('owner-readonly-observation.json', {'before': before, 'after': after, 'unchanged': before == after, 'immutableSourceUsed': ORIGINAL, 'ownerMutated': False}))
    assembler = save('assembler-snapshot.py', Path(__file__).read_bytes())
    manifest = {'schema': 1, 'kind': 'inactive-q4-complete77-publication-reviewer', 'repository': 'jeep-jim/OSMINOG-Releases',
        'base': {'commit': R, 'tree': BASE_TREE, 'paths': 5277, 'fullRemoteReadbacksClosed': True}, 'originalReviewer': original,
        'intended': {'parent': R, 'tree': tree, 'branch': 'mouse/prepare65-windows-review', 'newCommit': None}, 'changes': changes,
        'modifiedPaths': list(PATHS), 'addedPaths': [], 'deletedPaths': [], 'unchangedBasePaths': 5274, 'changedContentBytes': sum(len(new[path]) for path in PATHS),
        'repinCount': 10, 'sourceCodeChangesBeyondReversiblePins': False, 'candidateInventory': candidate_inventory,
        'dependencies': dependencies, 'unchangedSpecifications': unchanged, 'supportingFiles': supporting, 'hashes': hashes,
        'request': req, 'commitRequest': cp, 'assembler': assembler, 'affectedTestExecution': ep, 'affectedSuiteExecutedOnce': True,
        'publisherBaselineRerun': False, 'nativeTestsExecuted': False, 'ownerMutated': False, 'remoteMutationsPerformed': False,
        'readiness': 'NOT_READY', 'sourceAccepted': False, 'publicationAccepted': False, 'publicationAllowed': False, 'futureTRequiresActualQCommit': True}
    mp = js('manifest.json', manifest)
    print(json.dumps({'manifest': mp, 'request': req, 'commitRequest': cp, 'tree': tree, 'hashes': hashes, 'tests': 6,
                      'exitCode': run.returncode, 'execution': ep, 'ownerStable': before == after}))

if __name__ == '__main__': main()
