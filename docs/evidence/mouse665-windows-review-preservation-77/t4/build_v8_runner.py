#!/usr/bin/env python3
"""Write the root-only functions.exec runner; do not execute JavaScript."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
packet_bytes = (root / 'v8-execution-packet.json').read_bytes()
packet_sha = hashlib.sha256(packet_bytes).hexdigest()
assert packet_sha == 'bef22b05d361c31fee84ee10556b71d1116b218df315eb4090bf1f1c309808b6'
audit = (root / 'original-t/tools/mouse665-windows-final-audit.cjs').read_text()
assert hashlib.sha256(audit.encode()).hexdigest() == '00a4771349c8a9deee8b8905a2afe31e77a69eb111995a1913b768fe990b849c'
hash_source = audit[audit.index('  function sha256(input) {'):audit.index('  function pinnedAscii(')]
hash_source = '\n'.join(line[2:] if line.startswith('  ') else line for line in hash_source.splitlines()) + '\n'
runner = r'''// ROOT ONLY: execute in functions.exec V8 after independent static review.
// exec_command is used only for file I/O. No Node/Python test execution occurs.
need(typeof process === 'undefined' && typeof require === 'undefined', 'functions.exec V8 required; Node is forbidden');
const ROOT = __ROOT__;
const PACKET_SIZE = __SIZE__;
const PACKET_SHA256 = __SHA__;
const PACKET_PATH = ROOT + '/v8-execution-packet.json';
function need(ok, message) { if (!ok) throw new Error('Stage T V8 execution: ' + message); }
function bytes(value) { need(value instanceof Uint8Array, 'Uint8Array required'); return value; }
__HASH__
function asciiBytes(value) {
  need(typeof value === 'string' && /^[\x00-\x7f]*$/.test(value), 'ASCII required');
  return Uint8Array.from(value, c => c.charCodeAt(0));
}
function decodeBase64(text) {
  need(typeof text === 'string' && text.length % 4 === 0 && /^[A-Za-z0-9+/]*={0,2}$/.test(text), 'Bad file transport base64');
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/', rows = [];
  for (let i = 0; i < text.length; i += 4) {
    const a=alphabet.indexOf(text[i]), b=alphabet.indexOf(text[i+1]);
    const c=text[i+2]==='='?0:alphabet.indexOf(text[i+2]), e=text[i+3]==='='?0:alphabet.indexOf(text[i+3]);
    need(a>=0 && b>=0 && c>=0 && e>=0, 'Invalid file transport character');
    rows.push((a<<2)|(b>>4));
    if(text[i+2]!=='=') rows.push(((b&15)<<4)|(c>>2));
    else need(text[i+3]==='=' && (b&15)===0 && i+4===text.length, 'Noncanonical base64 tail');
    if(text[i+3]!=='=') rows.push(((c&3)<<6)|e);
    else if(text[i+2]!=='=') need((c&3)===0 && i+4===text.length, 'Noncanonical base64 tail');
  }
  return Uint8Array.from(rows);
}
need(sha256(asciiBytes('')) === 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 'SHA256 empty vector');
need(sha256(asciiBytes('abc')) === 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad', 'SHA256 abc vector');
// Each chunk is at most 16,384 base64 characters, below its explicit output budget.
const chunkSize = 12288, starts = [];
for(let offset=0;offset<PACKET_SIZE;offset+=chunkSize) starts.push(offset);
const loaded = await Promise.allSettled(starts.map(offset => tools.exec_command({
  cmd:"python3 - <<'PY'\nimport base64,hashlib,pathlib\np=pathlib.Path("+JSON.stringify(PACKET_PATH)+")\nb=p.read_bytes()\nassert len(b)=="+PACKET_SIZE+" and hashlib.sha256(b).hexdigest()=="+JSON.stringify(PACKET_SHA256)+"\nprint(base64.b64encode(b["+offset+":"+(offset+chunkSize)+"]).decode('ascii'))\nPY",
  workdir:'/',login:false,max_output_tokens:20000
})));
const whole = new Uint8Array(PACKET_SIZE);
for(let i=0;i<loaded.length;i++) {
  const item=loaded[i];
  need(item.status==='fulfilled', 'File chunk failed: '+i+' '+String(item.reason));
  need(item.value.exit_code===0 && !item.value.session_id, 'File chunk process failed: '+i);
  const raw=decodeBase64(item.value.output.trim());
  need(raw.length===Math.min(chunkSize,PACKET_SIZE-starts[i]), 'File chunk length: '+i);
  whole.set(raw,starts[i]);
}
need(sha256(whole)===PACKET_SHA256, 'Complete execution packet hash differs');
let packetText='';
for(const value of whole) { need(value<128, 'Packet must use canonical ASCII JSON'); packetText+=String.fromCharCode(value); }
const packet=JSON.parse(packetText);
need(packet.schema===1 && packet.kind==='mouse65-stage-t4-functions-v8-execution-packet', 'Wrong execution packet');
need(packet.requiredRuntime==='functions.exec V8' && packet.executor==='/root', 'Wrong executor/runtime');
need(packet.testsExecutedByAssembler===false && packet.sourceAccepted===false && packet.publicationAccepted===false && packet.publicationAllowed===false, 'Unexpected packet acceptance');
need(packet.base.commit==='e4bac27dbfb68765d3cef1c4112edb1b75dafe03' && packet.base.tree==='03c037fb831623e547c681406b23ea46a582f3af', 'Wrong actual Q base');
need(packet.authorities.P==='44010e1b141cb13995d8aab24eac197b552ba495' && packet.authorities.R==='633f0aa3b973f93dfaab18b3c4bd08647eab8622' && packet.authorities.Q===packet.base.commit, 'Wrong actual authorities');
need(packet.fileInputs.length===9 && packet.historicalFileInputs.length===9, 'Wrong input count');
need(packet.expectedControlledTestCount===92, 'Exact 92 controls required');
const files = Object.create(null);
for(const row of packet.fileInputs) {
  need(typeof row.path==='string' && !Object.prototype.hasOwnProperty.call(files,row.path), 'Duplicate file input');
  need(typeof row.content==='string' && /^[0-9a-f]{40}$/.test(row.sha), 'Malformed exact file input');
  files[row.path]=row;
}
const decoderPath='tools/mouse665-review-transport.cjs';
need(files[decoderPath].size===23552 && files[decoderPath].sha256==='365e5d1361f932b6bead037b8162c340999b4b99f3945536b9e301116e9cbf92', 'Wrong decoder identity');
need(sha256(asciiBytes(files[decoderPath].content))===files[decoderPath].sha256, 'Decoder bytes differ');
const d=new Function(files[decoderPath].content+'\nreturn createMouse65ReviewDecoder();')();
function inputIdentities() {
  return packet.fileInputs.map(row => {
    const raw=d.utf8Encode(row.content);
    need(raw.length===row.size && sha256(raw)===row.sha256, 'Input bytes differ: '+row.path);
    return {path:row.path,size:raw.length,sha256:row.sha256,sha:row.sha};
  });
}
const before=inputIdentities();
const externalPaths=['.github/workflows/review-mouse665-windows-source.yml','.github/workflows/review-mouse665-windows-publication.yml','tools/mouse665-windows-source-review.py','tools/mouse665-windows-publication-review.py','tools/mouse665-windows-publish.py'];
need(JSON.stringify(packet.actualFilesPaths)===JSON.stringify(externalPaths), 'Wrong actualFiles five paths');
const actualFiles=Object.create(null);
for(const path of externalPaths) actualFiles[path]={content:files[path].content,sha:files[path].sha};
const auditPath='tools/mouse665-windows-final-audit.cjs', testPath='tools/mouse665-windows-final-audit.test.cjs', contractPath='tools/mouse665-windows-final-report-contract.json';
need(packet.outputPath===ROOT+'/actual-v8-report.json' && packet.executionPath===ROOT+'/actual-v8-execution.json', 'Output paths differ');
const startedAtUTC=new Date().toISOString();
const startReceipt={schema:1,kind:'mouse65-stage-t4-v8-started',runtime:'functions.exec V8',packet:{size:PACKET_SIZE,sha256:PACKET_SHA256},startedAtUTC,fileInputs:before};
const start64=d.base64Encode(d.utf8Encode(JSON.stringify(startReceipt,null,2)+'\n'));
const startResult=await tools.exec_command({
  cmd:"python3 - <<'PY'\nimport pathlib,base64,json\nr=pathlib.Path("+JSON.stringify(ROOT)+")\nfor name in ['actual-v8-started.json','actual-v8-return.json','actual-v8-report.json','actual-v8-execution.json']:\n assert not (r/name).exists(), 'Existing execution output: '+name\nwith (r/'actual-v8-started.json').open('xb') as f:f.write(base64.b64decode('"+start64+"',validate=True))\nprint('Recorded first execution start')\nPY",
  workdir:'/',login:false,max_output_tokens:1000
});
need(startResult.exit_code===0, 'Existing execution or start receipt failure: '+startResult.output);
store('mouse65_stage_t4_v8_started',startReceipt);
let returned=null, thrown=null;
const started=Date.now();
try {
  const factory=new Function(files[auditPath].content+'\nreturn createMouse65WindowsFinalAudit;')();
  const run=new Function(files[testPath].content+'\nreturn runMouse65WindowsFinalAuditTests;')();
  returned=run(factory,files[decoderPath].content,files[contractPath].content,actualFiles);
} catch(error) {
  thrown={name:String(error?.name||'Error'),message:String(error?.message||error),stack:String(error?.stack||'')};
}
const elapsedMs=Date.now()-started, finishedAtUTC=new Date().toISOString();
const after=inputIdentities(), inputsStable=JSON.stringify(before)===JSON.stringify(after);
const validReturn=returned!==null && returned.runtime==='functions.exec V8' && returned.synthetic===true &&
  Array.isArray(returned.tests) && returned.total===92 && returned.total===returned.tests.length &&
  returned.passed===returned.tests.filter(row=>row.pass===true).length && returned.failed===returned.tests.filter(row=>row.pass!==true).length &&
  returned.pass===(returned.failed===0) && returned.actualSourceAccepted===false && returned.actualPublicationAccepted===false && returned.finalAuditGeneratedFromRealEvidence===false;
const originalReturnText=JSON.stringify(returned===null?{unhandledException:thrown}:returned,null,2)+'\n';
const report=returned===null?{schema:1,kind:'mouse65-final-audit-controlled-test-execution-failed',runtime:'functions.exec V8',synthetic:true,pass:false,error:thrown,actualSourceAccepted:false,actualPublicationAccepted:false,finalAuditGeneratedFromRealEvidence:false}:JSON.parse(JSON.stringify(returned));
report.generatedAtUTC=finishedAtUTC;
report.fileInputs=after;
const reportText=JSON.stringify(report,null,2)+'\n';
const reportRaw=d.utf8Encode(reportText), originalRaw=d.utf8Encode(originalReturnText);
const execution={schema:1,kind:'mouse65-stage-t4-actual-functions-v8-execution',runtime:'functions.exec V8',
  runtimeVerifiedByExecutorContext:{processGlobalAbsent:typeof process==='undefined',requireGlobalAbsent:typeof require==='undefined'},
  startedAtUTC,finishedAtUTC,elapsedMs,actualInvocationCount:1,
  packet:{path:PACKET_PATH,size:PACKET_SIZE,sha256:PACKET_SHA256},authorities:packet.authorities,originalT:packet.originalT,
  historicalReport:packet.historicalReport,historicalReportUsedAsCurrentResult:false,
  inputsBefore:before,inputsAfter:after,inputBytesStable:inputsStable,
  resultValidated:validReturn,unhandledException:thrown,
  pass:validReturn && thrown===null && inputsStable && returned.pass===true,
  total:returned?.total??null,passed:returned?.passed??null,failed:returned?.failed??null,
  originalReturn:{path:ROOT+'/actual-v8-return.json',size:originalRaw.length,sha256:sha256(originalRaw)},
  report:{path:ROOT+'/actual-v8-report.json',size:reportRaw.length,sha256:sha256(reportRaw)},
  outputKind:'The test function returns this original object; it does not write stdout or stderr.',
  fileIO:'Python subprocesses only read/write exact packet/result bytes; they do not execute the audit, decoder or test source.',
  nodeTestsExecuted:false,pythonTestsExecuted:false,nativeTestsExecuted:false,externalNetworkRequests:false,
  actualSourceAccepted:false,actualPublicationAccepted:false,publicationAllowed:false};
store('mouse65_stage_t4_v8_execution',execution);
store('mouse65_stage_t4_v8_report',report);
const writes=[{name:'actual-v8-return.json',text:originalReturnText},{name:'actual-v8-report.json',text:reportText},{name:'actual-v8-execution.json',text:JSON.stringify(execution,null,2)+'\n'}];
const output64=d.base64Encode(d.utf8Encode(JSON.stringify(writes)));
const saved=await tools.exec_command({
  cmd:"python3 - <<'PY'\nimport pathlib,base64,json,hashlib\nr=pathlib.Path("+JSON.stringify(ROOT)+")\nrows=json.loads(base64.b64decode('"+output64+"',validate=True))\nassert [x['name'] for x in rows]==['actual-v8-return.json','actual-v8-report.json','actual-v8-execution.json']\nfor x in rows:\n b=x['text'].encode('utf-8')\n with (r/x['name']).open('xb') as f:f.write(b)\n assert (r/x['name']).read_bytes()==b\n print(json.dumps({'path':str(r/x['name']),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}))\nPY",
  workdir:'/',login:false,max_output_tokens:3000
});
need(saved.exit_code===0,'Persisting actual result failed: '+saved.output);
text(saved.output);
text({runtime:'functions.exec V8',total:execution.total,passed:execution.passed,failed:execution.failed,pass:execution.pass,elapsedMs,inputBytesStable:inputsStable,sourceAccepted:false,publicationAccepted:false});
need(execution.pass,'Actual controlled execution failed; original result was preserved');
'''
runner = runner.replace('__ROOT__', json.dumps(str(root))).replace('__SIZE__', str(len(packet_bytes)))
runner = runner.replace('__SHA__', json.dumps(packet_sha)).replace('__HASH__', hash_source)
# Root already loaded and independently hashed the exact packet. Reuse that
# object instead of repeating file transport. Pin every input again in V8.
packet = json.loads(packet_bytes)
expected_inputs = [{k: v for k, v in row.items() if k != 'content'} for row in packet['fileInputs']]
prefix = runner[:runner.index('function decodeBase64(')]
prefix += "need(sha256(asciiBytes('abc')) === 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad', 'SHA256 abc vector');\n"
prefix += "const packet=load('windows65_review_stage_t4_packet');\nneed(packet && typeof packet==='object', 'Root preloaded packet required');\n"
prefix += "const EXPECTED_INPUTS=" + json.dumps(expected_inputs, ensure_ascii=True, separators=(',', ':')) + ";\n"
runner = prefix + runner[runner.index("need(packet.schema===1"):]
runner = runner.replace('const before=inputIdentities();',
                        "const before=inputIdentities();\nneed(JSON.stringify(before)===JSON.stringify(EXPECTED_INPUTS), 'Exact nine input identities differ');\nconst rootVerified=load('windows65_t4_inputs_verified');\nneed(Array.isArray(rootVerified) && rootVerified.length===9, 'Root prior nine-file verification missing');")
path = root / 'v8-execution-runner.js'
data = runner.encode('ascii')
assert not path.exists()
path.write_bytes(data)
record = {'schema': 1, 'runner': {'path': path.name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()},
          'packet': {'path': 'v8-execution-packet.json', 'bytes': len(packet_bytes), 'sha256': packet_sha},
          'hashBootstrap': {'source': 'original-t/tools/mouse665-windows-final-audit.cjs',
                            'function': 'sha256', 'functionBytes': len(hash_source.encode()), 'sha256': hashlib.sha256(hash_source.encode()).hexdigest()},
          'execution': 'Root only; not yet executed. The runner itself must be evaluated in functions.exec V8.',
          'testsExecutedByPreparation': False,
          'invocation': "await (new Function('tools','text','store','load','return (async()=>{'+runnerSource+'})();'))(tools,text,store,load);",
          'preloadedRootStoreKeys': ['windows65_review_stage_t4_packet', 'windows65_t4_inputs_verified']}
(root/'v8-runner-manifest.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))
