#!/usr/bin/env python3
"""Prepare exact T4 files and a root-only functions.exec V8 packet; execute no tests."""
import copy
import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
REPO = Path('/tmp/mouse65-windows-publisher')
T = '23d5becec380d15a00099c4a23fa8e35e387187a'
P = '44010e1b141cb13995d8aab24eac197b552ba495'
R = '633f0aa3b973f93dfaab18b3c4bd08647eab8622'
Q = 'e4bac27dbfb68765d3cef1c4112edb1b75dafe03'
Q_TREE = '03c037fb831623e547c681406b23ea46a582f3af'
QROOT = WORK / 'mouse65-review-stage-q4/snapshot'
AUDIT = 'tools/mouse665-windows-final-audit.cjs'
TEST = 'tools/mouse665-windows-final-audit.test.cjs'
README = 'tools/mouse665-windows-final-audit.md'
CONTRACT = 'tools/mouse665-windows-final-report-contract.json'
CONTRACT_MD = 'tools/mouse665-windows-final-report-contract.md'
REPORT = 'tools/mouse665-windows-final-audit-tests.json'
DECODER = 'tools/mouse665-review-transport.cjs'
TARGETS = [AUDIT, TEST, README, CONTRACT, CONTRACT_MD]
HISTORIC_SHA = '8a43a75996fd95158fbff1f68e2509324417a222a10271dc29f759b9f075ca23'

def need(ok, message):
    if not ok: raise ValueError(message)

def sha(data): return hashlib.sha256(data).hexdigest()

def oid(kind, data): return hashlib.sha1(kind.encode() + b' ' + str(len(data)).encode() + b'\0' + data).hexdigest()

def blob(data): return oid('blob', data)

def pin(path, data): return {'path': path, 'size': len(data), 'sha256': sha(data), 'sha': blob(data)}

def write(path, data):
    target = ROOT / path; target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists(): need(target.read_bytes() == data, 'Existing snapshot differs: ' + path)
    else:
        with target.open('xb') as f: f.write(data)
    return {'path': path, 'bytes': len(data), 'sha256': sha(data)}

def jbytes(value): return (json.dumps(value, ensure_ascii=True, indent=2) + '\n').encode()

def git(*args):
    return subprocess.run(['git', '-C', str(REPO), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}).stdout

def main():
    need(not (ROOT / 'manifest.json').exists(), 'T4 snapshot already frozen')
    before = {'head': git('rev-parse', 'HEAD').decode().strip(), 'status': git('status', '--porcelain=v1').decode()}
    qraw = (QROOT / 'manifest.json').read_bytes()
    need(sha(qraw) == '4e621a8ab3e399dcd5c2b3c7dc0e755942043f642b142996a1acf7404ec6b0b1', 'Q4 manifest differs')
    qm = json.loads(qraw)
    receipt = (QROOT.parent / 'remote/closed-receipt.json').read_bytes()
    need(sha(receipt) == 'ead72a13a8fa2ae99ec2606d85ec61e8a886506280e54a8a505089bee591a685', 'Q4 closure differs')
    qr = json.loads(receipt)
    need(qr['commit'] == Q and qr['tree'] == Q_TREE and qr['allFullReadbacksAndRefVerified'], 'Q4 not fully closed')
    write('base-q-remote-closed-receipt.json', receipt)
    utility = (WORK / 'mouse65-review-stage-q/assemble_stage_q.py').read_bytes()
    need(sha(utility) == 'f27889043b0fd6dd6da0d08fcc89a56b1e97d54a1c36fba94783801ad462a286', 'Pure tree utility changed')
    u = {'__name__': 't4_pure_helpers'}; exec(utility.decode().split('\ndef main():', 1)[0], u)
    qinv = (QROOT / 'candidate-tree-inventory.json').read_bytes(); base = u['inventory_rows'](json.loads(qinv))
    need(len(base) == 5277 and u['tree_oid'](base) == Q_TREE, 'Q4 full inventory differs')
    base_pin = write('base-q-inventory.json', qinv)
    commit_raw = git('cat-file', 'commit', T); need(oid('commit', commit_raw) == T, 'Immutable T commit object differs')
    ttree = commit_raw.split(b'\n', 1)[0].decode().removeprefix('tree ')
    write('original-t.commit', commit_raw)
    original = {}
    for path in TARGETS + [REPORT]:
        original[path] = git('show', T + ':' + path)
        write(('historical/' if path == REPORT else 'original-t/') + path, original[path])
    need(sha(original[REPORT]) == HISTORIC_SHA, 'Historical92 report differs')
    historic = json.loads(original[REPORT]); need(historic['passed'] == historic['total'] == 92 and historic['runtime'] == 'functions.exec V8', 'Wrong original author report')
    need(isinstance(historic['fileInputs'], dict) and len(historic['fileInputs']) == 9, 'Historical report must keep original nine-entry object')
    old_inputs = []
    for path, identity in historic['fileInputs'].items():
        data = git('show', T + ':' + path); expected = {'path': path, **identity}
        need(pin(path, data) == expected, 'Historical input differs: ' + path)
        write('original-t/' + path, data); old_inputs.append(expected)
    dependencies, dependency_rows = {}, []
    for row in qm['changes'] + qm['dependencies'] + qm['unchangedSpecifications']:
        path = row.get('repositoryPath', row['path'])
        if path in TARGETS or path == REPORT: continue
        content_path = row.get('contentPath', row['path'])
        data = (QROOT / content_path).read_bytes()
        need(len(data) == row['bytes'] and sha(data) == row['sha256'] and blob(data) == base[path]['oid'] == row['blob'], 'Q4 dependency differs: ' + path)
        dependencies[path] = data; write('dependencies/' + path, data)
        dependency_rows.append({**pin(path, data), 'contentPath': 'dependencies/' + path})
    decoder = git('show', T + ':' + DECODER)
    need(blob(decoder) == base[DECODER]['oid'], 'Transport decoder must remain unchanged')
    dependencies[DECODER] = decoder; write('dependencies/' + DECODER, decoder)
    dependency_rows.append({**pin(DECODER, decoder), 'contentPath': 'dependencies/' + DECODER})
    hashes, replacements, candidate = qm['hashes'], [], dict(original)
    def replace(path, old, new, field):
        need(candidate[path].count(old.encode()) == 1, 'Expected unique replacement: ' + field)
        candidate[path] = candidate[path].replace(old.encode(), new.encode())
        replacements.append({'path': path, 'field': field, 'old': old, 'new': new, 'occurrences': 1})
    contract = json.loads(original[CONTRACT]); need(jbytes(contract) == original[CONTRACT], 'Contract serializer is not byte-preserving')
    before_authorities = copy.deepcopy(contract['authorities']); authority = contract['authorities']
    authority['frozenPublisherCommit'], authority['frozenReviewerCommit'], authority['frozenPublicationReviewerCommit'] = P, R, Q
    authority['sourceReviewer']['commit'], authority['publicationReviewer']['commit'] = R, Q
    for name, path in {'publisher': 'tools/mouse665-windows-publish.py', 'site': 'tools/mouse665-windows-site.py',
                       'publisherRawReviewer': 'verify-mouse665-windows-publisher-proofs.py', 'sourceReviewer': 'tools/mouse665-windows-source-review.py',
                       'publicationReviewer': 'tools/mouse665-windows-publication-review.py'}.items():
        need(authority[name]['path'] == path, 'Authority path changed')
        authority[name]['size'], authority[name]['sha256'] = len(dependencies[path]), sha(dependencies[path])
    candidate[CONTRACT] = jbytes(contract)
    reverse_contract = copy.deepcopy(contract); reverse_contract['authorities'] = before_authorities
    need(jbytes(reverse_contract) == original[CONTRACT], 'Contract changed outside immutable authorities')
    old_contract, new_contract = pin(CONTRACT, original[CONTRACT]), pin(CONTRACT, candidate[CONTRACT])
    replace(AUDIT, f"const CONTRACT = {{size:{old_contract['size']},sha256:'{old_contract['sha256']}'}};",
            f"const CONTRACT = {{size:{new_contract['size']},sha256:'{new_contract['sha256']}'}};", 'CONTRACT size/hash')
    for field, key in [('sourceReviewWorkflow', 'SW'), ('postWorkflow', 'PW'), ('postHelper', 'PH')]:
        lines = [line for line in original[AUDIT].decode().splitlines() if f'"{field}":' in line]
        need(len(lines) == 1, 'Expected unique HASHES field')
        old_line = lines[0]; new_line = old_line[:old_line.index(':') + 2] + '"' + hashes[key] + '"' + (',' if old_line.endswith(',') else '')
        replace(AUDIT, old_line, new_line, 'HASHES.' + field)
    replace(TEST, before_authorities['sourceReviewer']['sha256'], hashes['H'], 'exact source helper expected hash')
    replace(README, f"| {CONTRACT} | {old_contract['size']} | {old_contract['sha256']} |", f"| {CONTRACT} | {new_contract['size']} | {new_contract['sha256']} |", 'documented contract hash')
    for name, value in [('frozenPublisherCommit', P), ('frozenReviewerCommit', R), ('frozenPublicationReviewerCommit', Q)]:
        replace(README, before_authorities[name], value, 'documented ' + name)
    replace(README, 'This Windows65 preparation is local and has not accepted or published a source.',
            'This Windows65 preparation has not accepted or published a source.', 'accurate remote preparation status')
    replace(README, 'The Windows65 audit has **85/85 controlled tests** executed in functions.exec V8 against the exact dependency bytes above.',
            'The adjacent mouse665-windows-final-audit-tests.json records the actual controlled test execution, runtime, counts and exact fileInputs for this preparation. The original 92-control report from immutable checkpoint ' + T + ' (SHA256 ' + HISTORIC_SHA + ') is preserved separately as historical evidence and does not validate these repinned bytes.',
            'historical result separated from actual candidate execution')
    for path in [AUDIT, TEST, README]:
        reverse = candidate[path]
        for row in reversed([row for row in replacements if row['path'] == path]):
            need(reverse.count(row['new'].encode()) == 1, 'Reverse replacement not unique')
            reverse = reverse.replace(row['new'].encode(), row['old'].encode())
        need(reverse == original[path], 'Unexpected semantic change: ' + path)
    need(candidate[CONTRACT_MD] == original[CONTRACT_MD], 'Contract prose changed')
    contents = {**dependencies, **{path: candidate[path] for path in TARGETS}}
    u['check_inactive_specs'](contents)
    changes, mapping = [], dict(base)
    for path in TARGETS:
        data = candidate[path]; stored = write('candidate/' + path, data); identity = pin(path, data)
        need(base[path]['mode'] == '100644', 'Target mode changed')
        mapping[path] = {'path': path, 'mode': '100644', 'type': 'blob', 'oid': identity['sha']}
        changes.append({**identity, 'contentPath': stored['path'], 'status': 'M', 'mode': '100644', 'base': base[path],
                        'original': pin(path, original[path]), 'originalPath': 'original-t/' + path,
                        'repins': [row for row in replacements if row['path'] == path], 'reverseRecoversOriginal': True})
    need({path for path in base if mapping[path] != base[path]} == set(TARGETS), 'Five-file delta is not closed')
    tree = u['tree_oid'](mapping)
    inv = write('candidate-five-files-inventory.json', jbytes({'schema': 1, 'base': Q, 'tree': tree, 'entryCount': len(mapping),
              'provisionalUntilActualTestReport': True, 'entries': [mapping[path] for path in sorted(mapping)]}))
    diff = ''.join(''.join(difflib.unified_diff(original[path].decode().splitlines(True), candidate[path].decode().splitlines(True), fromfile='original-t/' + path, tofile='candidate/' + path)) for path in TARGETS)
    patch = write('candidate-vs-original-t.patch', diff.encode())
    inputs = []
    for old in old_inputs:
        path = old['path']; data = contents[path]
        inputs.append({**pin(path, data), 'content': data.decode('utf-8')})
    external = ['.github/workflows/review-mouse665-windows-source.yml', '.github/workflows/review-mouse665-windows-publication.yml',
                'tools/mouse665-windows-source-review.py', 'tools/mouse665-windows-publication-review.py', 'tools/mouse665-windows-publish.py']
    packet = {'schema': 1, 'kind': 'mouse65-stage-t4-functions-v8-execution-packet', 'requiredRuntime': 'functions.exec V8', 'executor': '/root',
        'testsExecutedByAssembler': False, 'base': {'commit': Q, 'tree': Q_TREE}, 'authorities': {'P': P, 'R': R, 'Q': Q},
        'originalT': {'commit': T, 'tree': ttree}, 'historicalReport': {**pin(REPORT, original[REPORT]), 'sourceCommit': T, 'historicalOnly': True},
        'historicalFileInputs': old_inputs, 'historicalOriginalFileInputsShape': 'object; preserved byte-exact in historical report',
        'fileInputs': inputs, 'actualFilesPaths': external, 'outputPath': str(ROOT / 'actual-v8-report.json'), 'executionPath': str(ROOT / 'actual-v8-execution.json'),
        'expectedControlledTestCount': 92, 'sourceAccepted': False, 'publicationAccepted': False, 'publicationAllowed': False}
    packet_pin = write('v8-execution-packet.json', jbytes(packet))
    provenance = write('historical/provenance.json', jbytes({'schema': 1, 'sourceCommit': T, 'sourceTree': ttree, 'report': pin(REPORT, original[REPORT]),
        'reportedRuntime': historic['runtime'], 'reportedPassed': historic['passed'], 'reportedTotal': historic['total'], 'reportedGeneratedAtUTC': historic['generatedAtUTC'],
        'originalFileInputsShape': 'object', 'normalizedFileInputs': old_inputs, 'reportBytesUnchanged': True, 'newCandidateTestsExecuted': False,
        'rule': 'Historical result only; it does not validate repinned T4 input bytes.'}))
    payload = write('draft-create-tree-five-files.json', jbytes({'repository_full_name': 'jeep-jim/OSMINOG-Releases', 'base_tree_sha': Q_TREE,
        'tree_elements': [{'path': path, 'mode': '100644', 'type': 'blob', 'content': candidate[path].decode()} for path in TARGETS]}))
    after = {'head': git('rev-parse', 'HEAD').decode().strip(), 'status': git('status', '--porcelain=v1').decode()}
    owner = write('owner-readonly-observation.json', jbytes({'before': before, 'after': after, 'unchanged': before == after, 'immutableSourceUsed': T, 'ownerMutated': False}))
    manifest = {'schema': 1, 'kind': 'mouse65-stage-t4-five-file-candidate-awaiting-root-v8', 'repository': 'jeep-jim/OSMINOG-Releases',
        'createdAtUTC': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'base': {'commit': Q, 'tree': Q_TREE, 'fullRemoteReadbackVerified': True},
        'originalT': {'commit': T, 'tree': ttree}, 'authorities': packet['authorities'], 'preparationRef': 'refs/heads/mouse/prepare65-windows-review', 'newCommit': None,
        'provisionalFiveFileTree': tree, 'finalTree': None, 'readyForRemoteWrite': False, 'baseInventory': base_pin, 'candidateInventory': inv,
        'basePaths': len(base), 'unchangedBasePathsInDraft': len(base) - 5, 'changes': changes, 'dependencies': dependency_rows, 'replacements': replacements,
        'contractAuthorityBefore': before_authorities, 'contractAuthorityAfter': authority, 'patch': patch, 'draftTreeRequest': payload,
        'executionPacket': packet_pin, 'historicalReport': {**pin(REPORT, original[REPORT]), 'contentPath': 'historical/' + REPORT}, 'historicalProvenance': provenance,
        'expectedTestInputs': [{k: v for k, v in row.items() if k != 'content'} for row in inputs], 'expectedControlledTestCount': 92,
        'historicalFileInputsVerifiedAgainstImmutableT': True, 'runtimeTestsExecuted': False, 'rootV8RunRequired': True, 'reportMustBeNewActualExecution': True,
        'sourceAccepted': False, 'publicationAccepted': False, 'publicationAllowed': False, 'readiness': 'NOT_READY', 'specificationsRemainNull': True,
        'ownerWorktreeIndexRefsWritten': False, 'remoteMutationsPerformed': False, 'ownerObservation': owner,
        'assembler': {'path': Path(__file__).name, 'bytes': len(Path(__file__).read_bytes()), 'sha256': sha(Path(__file__).read_bytes())}}
    m = write('manifest.json', jbytes(manifest))
    print(json.dumps({'manifest': m, 'packet': packet_pin, 'tree': tree, 'files': [{k: row[k] for k in ['path','size','sha256','sha']} for row in changes], 'testsExecuted': False}, indent=2))

if __name__ == '__main__': main()
