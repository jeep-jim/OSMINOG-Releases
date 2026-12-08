#!/usr/bin/env python3
"""Preserve completed P4/R4/Q4/T4 originals add-only; no tests or remote writes."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path

WORK = Path('/workspace/scratch/45f4a6378df3')
TROOT = WORK / 'mouse65-review-stage-t4'
PREFIX = 'docs/evidence/mouse665-windows-review-preservation-77/'
REPO = 'jeep-jim/OSMINOG-Releases'
BRANCH = 'mouse/prepare65-windows-review'

def need(condition, message):
    if not condition: raise ValueError(message)

def sha(data): return hashlib.sha256(data).hexdigest()

def blob(data): return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()

def jbytes(value): return (json.dumps(value, ensure_ascii=True, indent=2) + '\n').encode()

def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument('--output', type=Path, required=True)
    out = ap.parse_args().output.absolute(); need(not out.exists(), 'Output must be new')
    receipt_data = (TROOT / 'remote/closed-receipt.json').read_bytes(); receipt = json.loads(receipt_data)
    need(receipt['allFullReadbacksAndRefVerified'] is True and receipt['branch'] == BRANCH, 'T4 must already be fully closed')
    need(receipt['parent'] == 'e4bac27dbfb68765d3cef1c4112edb1b75dafe03' and receipt['sourceAccepted'] is False and receipt['publicationAllowed'] is False, 'Wrong T4 provenance or acceptance state')
    base_commit, base_tree = receipt['commit'], receipt['tree']
    utility = (WORK / 'mouse65-review-stage-q/assemble_stage_q.py').read_bytes()
    need(sha(utility) == 'f27889043b0fd6dd6da0d08fcc89a56b1e97d54a1c36fba94783801ad462a286', 'Pure tree utility differs')
    u = {'__name__': 'e77_pure_helpers'}; exec(utility.decode().split('\ndef main():', 1)[0], u)
    base_raw = (TROOT / 'final-tree-inventory.json').read_bytes(); base = u['inventory_rows'](json.loads(base_raw))
    need(len(base) == 5277 and u['tree_oid'](base) == base_tree, 'T4 full base differs')
    need(not any(path.startswith(PREFIX) for path in base), 'Evidence prefix collides')
    selected = []
    def add(label, path): selected.append((label, Path(path)))
    for stage in ('p4', 'r4', 'q4'):
        stage_root = WORK / ('mouse65-review-stage-' + stage)
        for name in ['manifest.json', 'assembler-snapshot.py', 'original-commit.json', 'owner-readonly-observation.json', 'create-commit-payload.json']:
            add(stage + '/' + name, stage_root / 'snapshot' / name)
        if stage == 'p4':
            for name in ['base-to-p4.diff', 'author-publisher-retry-receipt.json', 'semantic-peer-report.json']:
                add(stage + '/' + name, stage_root / 'snapshot' / name)
        else:
            add(stage + '/identity-only-repin.diff', stage_root / 'snapshot/identity-only-repin.diff')
            stem = 'source-review-tests' if stage == 'r4' else 'publication-review-tests'
            for suffix in ('-execution.json', '.stdout', '.stderr', '.log'):
                add(stage + '/' + stem + suffix, stage_root / 'snapshot' / (stem + suffix))
        for name in ['creation-responses.json', 'closed-receipt.json', 'independent-peer.json']:
            add(stage + '/remote/' + name, stage_root / 'remote' / name)
    for name in ['manifest.json', 'prepare_stage_t4.py', 'original-t.commit', 'owner-readonly-observation.json',
                 'candidate-vs-original-t.patch', 'v8-execution-packet.json', 'v8-execution-runner.js', 'v8-runner-manifest.json',
                 'build_v8_runner.py', 'runner-builder-provenance.json', 'finalize_stage_t4.py', 'finalizer-provenance.json',
                 'root-preexecution-inputs.json', 'actual-v8-started.json', 'actual-v8-return.json', 'actual-v8-report.json',
                 'actual-v8-execution.json', 'final-manifest.json', 'create-commit-payload.json']:
        add('t4/' + name, TROOT / name)
    add('t4/historical/provenance.json', TROOT / 'historical/provenance.json')
    add('t4/historical/mouse665-windows-final-audit-tests.json', TROOT / 'historical/tools/mouse665-windows-final-audit-tests.json')
    for name in ['creation-responses.json', 'closed-receipt.json', 'independent-peer-before-execution.json', 'independent-peer-final.json']:
        add('t4/remote/' + name, TROOT / 'remote' / name)
    add('t4/peer-static-inspector-attempt1.json', '/tmp/mouse65-peer-publisher-system-menu77/t4-peer/static-inspector-attempt1.json')
    add('coherent77/bindings.json', '/tmp/mouse65-peer-publisher-system-menu77/coherent77-bounded-public-bindings.json')
    add('coherent77/author-authorities.json', '/tmp/mouse65-peer-publisher-system-menu77/author-originals/docs/desktop/evidence/mouse665-windows-public-retry-pra/authorities.json')
    add('assembler.py', Path(__file__))
    need(len({label for label, _ in selected}) == len(selected), 'Duplicate evidence destination')
    sources = []
    for label, path in selected:
        need(path.is_file() and not path.is_symlink(), 'Missing original: ' + str(path))
        data = path.read_bytes(); text = data.decode('utf-8'); need(text.encode('utf-8') == data, 'Not exact UTF8')
        sources.append({'label': label, 'sourcePath': str(path), 'content': data, 'bytes': len(data), 'sha256': sha(data), 'blob': blob(data)})
    execution = json.loads((TROOT / 'actual-v8-execution.json').read_bytes())
    need(execution['pass'] is True and execution['total'] == execution['passed'] == 92 and execution['actualInvocationCount'] == 1, 'Wrong actual T4 run')
    need(execution['runtime'] == 'functions.exec V8' and not execution['nodeTestsExecuted'] and execution['inputBytesStable'], 'Wrong T4 execution')
    out.mkdir(parents=True)
    def save(path, data):
        p = out / path; p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as f: f.write(data)
        return {'path': path, 'bytes': len(data), 'sha256': sha(data)}
    base_pin = save('base-tree-inventory.json', base_raw)
    mapping, elements, rows = dict(base), [], []
    def include(relative, data, origin):
        path = PREFIX + relative; need(path not in mapping, 'Evidence collision')
        content_path = 'candidate/' + path; pin = save(content_path, data)
        row = {'path': path, 'mode': '100644', 'type': 'blob', 'status': 'A', 'bytes': len(data), 'sha256': sha(data), 'blob': blob(data),
               'contentPath': pin['path'], 'origin': origin}
        rows.append(row); mapping[path] = {'path': path, 'mode': '100644', 'type': 'blob', 'oid': row['blob']}
        elements.append({'path': path, 'mode': '100644', 'type': 'blob', 'content': data.decode('utf-8')})
    for row in sources:
        include(row['label'], row['content'], {'kind': 'existing-original', 'sourcePath': row['sourcePath'], 'bytes': row['bytes'], 'sha256': row['sha256']})
    authorities = {'P4': '44010e1b141cb13995d8aab24eac197b552ba495', 'R4': '633f0aa3b973f93dfaab18b3c4bd08647eab8622',
                   'Q4': 'e4bac27dbfb68765d3cef1c4112edb1b75dafe03', 'T4': base_commit}
    scope = {'schema': 1, 'kind': 'inactive77-preparation-evidence-only', 'preservedAtUTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
             'base': {'commit': base_commit, 'tree': base_tree, 'paths': 5277}, 'authorities': authorities,
             'originalSelectedDAG': {'P': '9d4d70fd1b3aa0b867a329d5fd3d2535207e8456', 'R': 'd35a6452004d6cdf3a1051f5f654bc0b9a8c3953',
                                     'Q': '19a6f785a0b27de0ee4ffbdb5896b66ae9da320d', 'T': '23d5becec380d15a00099c4a23fa8e35e387187a'},
             'proofContract': {'originals': 77, 'json': 29, 'png': 47, 'log': 1}, 'actualNewControls': {'R4': 4, 'Q4': 6, 'T4FunctionsExecV8': 92},
             'publisherBaselineRepeated': False, 'newTestsByEvidenceAssembler': False, 'newNativeExecution': False,
             'old56Preparation': {'tip': 'e53ef08474ce65bd0898355e8c4abb0efa59b119', 'historicalOnly': True, 'eligibleForFinal77Activation': False,
                                  'evidenceCommit': '5ed98b769c71d9a6f03323f8ce3c3bc8009bfcc6', 'receiptCommit': 'e11f1cf797cc559009bb45eab5382a5640eba52b'},
             'historical92ReportUsedAsNewValidation': False, 'sourceAccepted': False, 'publicationAccepted': False, 'publicationAllowed': False,
             'readiness': 'NOT_READY', 'allSourcePublicationSpecsRemainNull': True}
    include('scope.json', jbytes(scope), {'kind': 'derived-scope'})
    index = {'schema': 1, 'originalCount': len(sources), 'originalBytes': sum(row['bytes'] for row in sources),
             'originals': [{key: row[key] for key in ('label', 'sourcePath', 'bytes', 'sha256', 'blob')} for row in sources]}
    include('evidence-index.json', jbytes(index), {'kind': 'derived-index'})
    readme = ('# Windows65 inactive 77-original preparation evidence\n\n'
        'This add-only checkpoint preserves original preparation records. It does not activate a source review, publisher, release, feed or READY pin.\n\n'
        '## Exact preserved chain\n\n| Stage | Actual remote commit | Scope |\n| --- | --- | --- |\n' +
        ''.join('| ' + name + ' | `' + commit + '` | ' + desc + ' |\n' for (name, commit), desc in zip(authorities.items(),
        ['Exact two publisher files from immutable 9d4; no baseline rerun.', 'Complete source/native reviewer; four affected controls passed once.',
         'Publication reviewer; six affected controls passed once.', 'Final audit; root executed 92 controlled tests once in functions.exec V8.'])) +
        '\nThe contract retains 77 original members: 29 JSON, 47 PNG and one log. The actual runtime summaries and full input hashes are in the unchanged execution JSON and logs. The complete T4 execution packet and original V8 return are preserved.\n\n'
        '## Historical boundaries\n\nThe earlier 56-member preparation at e53ef08474ce65bd0898355e8c4abb0efa59b119 is historical and ineligible for the final 77-member contract. Its E and receipt history remain untouched. '
        'The immutable 23d5 author report is also historical: it describes its own nine input files and is not reused as the repinned T4 result. '
        'The original publisher receipt records author tests and references stdout by size/hash; those referenced stdout files were not present in the committed author evidence prefix. This archive does not invent them.\n\n'
        '## Preservation rules\n\nAll indexed originals are copied byte-for-byte. Identity-only patches and immutable blob manifests retain original R/Q/T preimages without redundant full code payloads. '
        'The original T packet is retained because it was the exact input to the root V8 invocation. This evidence assembler executes no tests. '
        'Every pre-existing repository path remains unchanged; all new paths are under this evidence prefix. Source/publication specs remain NULL/NOT_READY and real acceptance is pending.\n')
    include('README.md', readme.encode(), {'kind': 'derived-readme'})
    need(all(mapping[path] == row for path, row in base.items()), 'Existing path changed')
    need(set(mapping) - set(base) == {row['path'] for row in rows}, 'Nonclosed additions')
    for row in sources:
        need(Path(row['sourcePath']).read_bytes() == row['content'], 'Original moved during assembly')
    tree = u['tree_oid'](mapping)
    inv = save('candidate-tree-inventory.json', jbytes({'schema': 1, 'base': base_commit, 'tree': tree, 'entryCount': len(mapping), 'entries': [mapping[p] for p in sorted(mapping)]}))
    payload = save('create-tree-payload.json', jbytes({'repository_full_name': REPO, 'base_tree_sha': base_tree, 'tree_elements': elements}))
    commit = save('create-commit-payload.json', jbytes({'repository_full_name': REPO, 'parent_sha': base_commit, 'tree_sha': tree,
        'message': 'docs(mouse65): preserve original 77-member preparation and controlled-run evidence\n\nAdd only byte-exact P4/R4/Q4/T4 receipts, peers, input packet and actual test outputs.\nKeep the prior 56-member history explicit and unchanged.\nNo acceptance, READY pin, workflow activation or publication is created.\n'}))
    manifest = {'schema': 1, 'kind': 'inactive77-add-only-evidence', 'repository': REPO, 'base': {'commit': base_commit, 'tree': base_tree, 'paths': 5277},
        'intended': {'parent': base_commit, 'tree': tree, 'branch': BRANCH, 'newCommit': None}, 'prefix': PREFIX, 'changes': rows,
        'originalCount': len(sources), 'derivedCount': 3, 'addedPaths': len(rows), 'modifiedPaths': 0, 'deletedPaths': 0,
        'unchangedBasePaths': len(base), 'changedContentBytes': sum(row['bytes'] for row in rows), 'baseInventory': base_pin, 'candidateInventory': inv,
        'request': payload, 'commitRequest': commit, 'allOriginalBytesStable': True, 'old56HistoricalIneligible': True,
        'newTestsExecuted': False, 'sourceAccepted': False, 'publicationAccepted': False, 'publicationAllowed': False, 'readiness': 'NOT_READY'}
    mp = save('manifest.json', jbytes(manifest))
    print(json.dumps({'manifest': mp, 'payload': payload, 'tree': tree, 'parent': base_commit, 'originals': len(sources), 'additions': len(rows),
                      'bytes': manifest['changedContentBytes'], 'unchanged': len(base)}))

if __name__ == '__main__': main()
