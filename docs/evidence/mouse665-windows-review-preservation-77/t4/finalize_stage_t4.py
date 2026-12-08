#!/usr/bin/env python3
"""Bind the root's already completed V8 execution and emit stage-T API payloads.

No JavaScript, tests, network calls, Git mutations, or publisher operations run.
"""
import copy
import datetime
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
Q = 'e4bac27dbfb68765d3cef1c4112edb1b75dafe03'
Q_TREE = '03c037fb831623e547c681406b23ea46a582f3af'
REPORT = 'tools/mouse665-windows-final-audit-tests.json'
MANIFEST_SHA = '404be048313acf27b5f684ce38002737b4e8dda6295d8faf53231a509d111d33'
PACKET_SHA = 'bef22b05d361c31fee84ee10556b71d1116b218df315eb4090bf1f1c309808b6'
RUNNER_SHA = '43a760b8cdfeea0583776284a3477ae1defbe831314978f910d59737d3996edc'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def load_file(path):
    p = ROOT / path
    need(p.is_file() and not p.is_symlink(), 'Missing ordinary file: ' + path)
    return p.read_bytes()


def pin(path, data):
    return {'path': path, 'bytes': len(data), 'sha256': sha(data)}


def write(path, data):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    need(not p.exists() and not p.is_symlink(), 'Refusing existing final output: ' + path)
    with p.open('xb') as f:
        f.write(data)
    need(p.read_bytes() == data, 'Final readback differs: ' + path)
    return pin(path, data)


def jbytes(value):
    return (json.dumps(value, ensure_ascii=True, indent=2) + '\n').encode('ascii')


def main():
    need(not (ROOT / 'final-manifest.json').exists(), 'Final snapshot already exists')
    raw_manifest, raw_packet = load_file('manifest.json'), load_file('v8-execution-packet.json')
    need(sha(raw_manifest) == MANIFEST_SHA and sha(raw_packet) == PACKET_SHA, 'Reviewed draft changed')
    draft, packet = json.loads(raw_manifest), json.loads(raw_packet)
    need(sha(load_file('v8-execution-runner.js')) == RUNNER_SHA, 'Reviewed invocation changed')
    qm = json.loads((ROOT.parent/'mouse65-review-stage-q/manifest.json').read_bytes())
    utility_source = (ROOT.parent/'mouse65-review-stage-q/assemble_stage_q.py').read_bytes()
    need(sha(utility_source) == qm['assembler']['sha256'], 'Pure tree utility changed')
    util = {'__name__': 'stage_t_finalize_helpers'}
    exec(utility_source.decode().split('\ndef main():', 1)[0], util)
    strict = util['strict_json']
    base = util['inventory_rows'](strict(load_file('base-q-inventory.json')))
    need(len(base) == 5277 and util['tree_oid'](base) == Q_TREE, 'Actual Q base tree differs')
    candidate = util['inventory_rows'](strict(load_file('candidate-five-files-inventory.json')))
    need(util['tree_oid'](candidate) == draft['provisionalFiveFileTree'], 'Reviewed five-file tree differs')
    contents = {}
    for row in draft['changes']:
        data = load_file(row['contentPath'])
        need(len(data) == row['size'] and sha(data) == row['sha256'] and blob(data) == row['sha'], 'Candidate differs: ' + row['path'])
        need(candidate[row['path']]['oid'] == row['sha'] and row['base'] == base[row['path']], 'Candidate tree binding differs')
        contents[row['path']] = data
    for row in draft['dependencies']:
        data = load_file(row['contentPath'])
        need(len(data) == row['size'] and sha(data) == row['sha256'] and blob(data) == row['sha'], 'Dependency differs: ' + row['path'])
        need(base[row['path']]['oid'] == row['sha'] and base[row['path']] == candidate[row['path']], 'Dependency no longer unchanged')
        contents[row['path']] = data
    util['check_inactive_specs'](contents)
    expected_inputs = draft['expectedTestInputs']
    need(len(expected_inputs) == len(packet['fileInputs']) == 9, 'Wrong tested input count')
    for row, expected in zip(packet['fileInputs'], expected_inputs):
        data = row['content'].encode('utf-8')
        need({k: v for k, v in row.items() if k != 'content'} == expected, 'Packet identity differs')
        need(contents[row['path']] == data and sha(data) == row['sha256'] and blob(data) == row['sha'], 'Executed input not final bytes')
    raw_return = load_file('actual-v8-return.json')
    raw_report = load_file('actual-v8-report.json')
    raw_execution = load_file('actual-v8-execution.json')
    raw_start = load_file('actual-v8-started.json')
    returned, report, execution, start = map(strict, [raw_return, raw_report, raw_execution, raw_start])
    need(execution['runtime'] == 'functions.exec V8' and execution['actualInvocationCount'] == 1, 'Wrong actual runtime/invocation count')
    need(execution['runtimeVerifiedByExecutorContext'] == {'processGlobalAbsent': True, 'requireGlobalAbsent': True}, 'Node context is forbidden')
    need(execution['packet']['size'] == len(raw_packet) and execution['packet']['sha256'] == PACKET_SHA, 'Execution packet differs')
    need(execution['authorities'] == draft['authorities'] and execution['originalT'] == draft['originalT'], 'Execution authorities differ')
    need(execution['pass'] is True and execution['resultValidated'] is True and execution['unhandledException'] is None, 'Actual execution did not pass')
    need(execution['inputBytesStable'] is True and execution['inputsBefore'] == execution['inputsAfter'] == expected_inputs, 'Executed input identities differ')
    need(start['runtime'] == 'functions.exec V8' and start['packet']['sha256'] == PACKET_SHA and start['fileInputs'] == expected_inputs, 'Start receipt differs')
    need(execution['startedAtUTC'] == start['startedAtUTC'], 'Start timestamp differs')
    need(datetime.datetime.fromisoformat(execution['startedAtUTC'].replace('Z','+00:00')) <= datetime.datetime.fromisoformat(execution['finishedAtUTC'].replace('Z','+00:00')), 'Execution time order differs')
    need(type(execution['elapsedMs']) is int and execution['elapsedMs'] >= 0, 'Invalid elapsed milliseconds')
    for key in ['nodeTestsExecuted','pythonTestsExecuted','nativeTestsExecuted','externalNetworkRequests','actualSourceAccepted','actualPublicationAccepted','publicationAllowed']:
        need(execution[key] is False, 'Unexpected execution or acceptance: ' + key)
    for key, raw in [('originalReturn',raw_return),('report',raw_report)]:
        need(execution[key]['size'] == len(raw) and execution[key]['sha256'] == sha(raw), 'Execution output binding differs: ' + key)
    need(returned['runtime'] == 'functions.exec V8' and returned['synthetic'] is True and returned['pass'] is True, 'Wrong original return')
    need(returned['total'] == returned['passed'] == execution['total'] == execution['passed'] == 92, 'Wrong actual preserved test count')
    need(returned['failed'] == execution['failed'] == 0 and len(returned['tests']) == 92, 'Actual controlled test failure')
    need(all(row['pass'] is True for row in returned['tests']), 'Failed controlled test row')
    need(len({row['name'] for row in returned['tests']}) == 92, 'Duplicate controlled test name')
    need(all(returned[key] is False for key in ['actualSourceAccepted','actualPublicationAccepted','finalAuditGeneratedFromRealEvidence']), 'Unexpected test acceptance claim')
    expected_report = copy.deepcopy(returned)
    expected_report['generatedAtUTC'], expected_report['fileInputs'] = execution['finishedAtUTC'], expected_inputs
    need(report == expected_report, 'Actual report does not preserve original return')
    historic = load_file(draft['historicalReport']['contentPath'])
    need(sha(historic) == '8a43a75996fd95158fbff1f68e2509324417a222a10271dc29f759b9f075ca23', 'Historical report changed')
    need(raw_report != historic and execution['historicalReportUsedAsCurrentResult'] is False, 'Historical result misused')
    report_copy = write('candidate/' + REPORT, raw_report)
    report_identity = {'path': REPORT, 'size': len(raw_report), 'sha256': sha(raw_report), 'sha': blob(raw_report),
                       'contentPath': report_copy['path'], 'status': 'M', 'mode': '100644', 'base': base[REPORT],
                       'provenance': 'Original new root functions.exec V8 result, with actual timestamp and nine exact inputs.',
                       'actualExecution': pin('actual-v8-execution.json', raw_execution),
                       'historicalReportCopiedAsCurrent': False}
    changes = draft['changes'] + [report_identity]
    candidate[REPORT] = {'path': REPORT, 'mode': '100644', 'type': 'blob', 'oid': blob(raw_report)}
    contents[REPORT] = raw_report
    changed = {row['path'] for row in changes}
    need(len(changed) == 6 and {p for p in base if base[p] != candidate[p]} == changed, 'Final delta not closed to six paths')
    need(all(base[p] == candidate[p] for p in base if p not in changed), 'Unrelated base paths changed')
    tree = util['tree_oid'](candidate)
    inv = {'schema': 1, 'base': Q, 'tree': tree, 'entryCount': len(candidate), 'entries': [candidate[p] for p in sorted(candidate)]}
    inv_pin = write('final-tree-inventory.json', jbytes(inv))
    request = {'repository_full_name':'jeep-jim/OSMINOG-Releases','base_tree_sha':Q_TREE,
               'tree_elements':[{'path':row['path'],'mode':'100644','type':'blob','content':contents[row['path']].decode('utf-8')} for row in changes]}
    commit = {'repository_full_name':'jeep-jim/OSMINOG-Releases','parent_sha':Q,'tree_sha':tree,
              'message':'chore(mouse65): bind final audit to preserved immutable authorities\n\nPreserve frozen 23d5becec380d15a00099c4a23fa8e35e387187a guard bodies and full workspace/menu original evidence schema.\nBind actual P/R/Q authority bytes and record one fresh 92/92 controlled functions.exec V8 result.\nSource/publication evidence and activation remain pending; this inactive preparation creates no acceptance.\n'}
    request_pin = write('create-tree-payload.json', jbytes(request))
    commit_pin = write('create-commit-payload.json', jbytes(commit))
    plan = {'schema':1,'repository':'jeep-jim/OSMINOG-Releases','expectedCurrentPreparationRef':Q,
            'preparationRef':'refs/heads/mouse/prepare65-windows-review','expectedSoleParent':Q,'expectedTree':tree,
            'fullFileReadbacksRequired':6,'expectedChangedContentBytes':sum(row['size'] for row in changes),
            'newCommit':None,'activationRefsMustRemainUnchanged':True,
            'sourceAccepted':False,'publicationAccepted':False,'publicationAllowed':False}
    plan_pin = write('plan.json', jbytes(plan))
    final = {'schema':1,'kind':'mouse65-final-audit-stage-t4-ready-for-inactive-preservation',
             'repository':'jeep-jim/OSMINOG-Releases','createdAtUTC':datetime.datetime.now(datetime.timezone.utc).isoformat(),
             'base':draft['base'],'originalT':draft['originalT'],'authorities':draft['authorities'],
             'intended':{'parent':Q,'tree':tree,'newCommit':None,'preparationRef':plan['preparationRef']},
             'reviewedDraft':pin('manifest.json',raw_manifest),'executionPacket':pin('v8-execution-packet.json',raw_packet),
             'runner':pin('v8-execution-runner.js',load_file('v8-execution-runner.js')),
             'baseInventory':draft['baseInventory'],'candidateInventory':inv_pin,'changes':changes,
             'dependencies':draft['dependencies'],'basePaths':len(base),'unchangedBasePaths':len(base)-6,
             'modifiedPaths':6,'addedPaths':0,'deletedPaths':0,'changedContentBytes':sum(row['size'] for row in changes),
             'actualExecution':pin('actual-v8-execution.json',raw_execution),'originalReturn':pin('actual-v8-return.json',raw_return),
             'actualReport':pin('actual-v8-report.json',raw_report),'actualStart':pin('actual-v8-started.json',raw_start),
             'actualTestCount':92,'actualTestsPassed':92,'actualTestsFailed':0,'actualRuntime':'functions.exec V8',
             'historicalReport':draft['historicalReport'],'historicalProvenance':draft['historicalProvenance'],
             'treeRequest':request_pin,'commitRequest':commit_pin,'plan':plan_pin,
             'finalizer':pin(Path(__file__).name,Path(__file__).read_bytes()),
             'readyForRemoteWrite':True,'remoteMutationsPerformed':False,'sourceAccepted':False,'publicationAccepted':False,
             'publicationAllowed':False,'readiness':'NOT_READY','specificationsRemainNull':True,
             'testExecutionRepeatedByFinalizer':False,'ownerWorktreeIndexRefsWritten':False}
    final_pin = write('final-manifest.json', jbytes(final))
    print(json.dumps({'manifest':final_pin,'tree':tree,'parent':Q,'files':6,'unchangedBasePaths':len(base)-6,
                      'contentBytes':final['changedContentBytes'],'request':request_pin,'tests':{'runtime':'functions.exec V8','passed':92,'failed':0},
                      'publicationAllowed':False},indent=2))


if __name__ == '__main__':
    main()
