// ROOT ONLY: execute in functions.exec V8 after independent static review.
// exec_command is used only for file I/O. No Node/Python test execution occurs.
need(typeof process === 'undefined' && typeof require === 'undefined', 'functions.exec V8 required; Node is forbidden');
const ROOT = "/workspace/scratch/45f4a6378df3/mouse65-review-stage-t";
const PACKET_SIZE = 320976;
const PACKET_SHA256 = "69dee60e773954253e1b32b062af4ea7c248b71d9d6b4f5a1b3c585d3528d598";
const PACKET_PATH = ROOT + '/v8-execution-packet.json';
function need(ok, message) { if (!ok) throw new Error('Stage T V8 execution: ' + message); }
function bytes(value) { need(value instanceof Uint8Array, 'Uint8Array required'); return value; }
function sha256(input) {
  const data = bytes(input);
  const K = [0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  const h = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  const size = Math.ceil((data.length + 9) / 64) * 64, padded = new Uint8Array(size);
  padded.set(data); padded[data.length] = 0x80;
  const bits = data.length * 8, high = Math.floor(bits / 4294967296), low = bits >>> 0;
  for (let i = 0; i < 4; i++) { padded[size-8+i] = (high >>> (24-8*i)) & 255; padded[size-4+i] = (low >>> (24-8*i)) & 255; }
  const w = new Int32Array(64), r = (x, n) => (x >>> n) | (x << (32-n));
  for (let offset = 0; offset < size; offset += 64) {
    for (let i = 0; i < 16; i++) { const p = offset + i*4; w[i] = (padded[p]<<24)|(padded[p+1]<<16)|(padded[p+2]<<8)|padded[p+3]; }
    for (let i = 16; i < 64; i++) {
      const a = w[i-15], b = w[i-2];
      w[i] = (w[i-16] + (r(a,7)^r(a,18)^(a>>>3)) + w[i-7] + (r(b,17)^r(b,19)^(b>>>10))) | 0;
    }
    let [a,b,c,d,e,f,g,k] = h;
    for (let i = 0; i < 64; i++) {
      const t1 = (k + (r(e,6)^r(e,11)^r(e,25)) + ((e&f)^(~e&g)) + K[i] + w[i]) | 0;
      const t2 = ((r(a,2)^r(a,13)^r(a,22)) + ((a&b)^(a&c)^(b&c))) | 0;
      k=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a;a=(t1+t2)|0;
    }
    [a,b,c,d,e,f,g,k].forEach((v,i)=>{h[i]=(h[i]+v)|0;});
  }
  return h.map(v => (v>>>0).toString(16).padStart(8,"0")).join("");
}

function asciiBytes(value) {
  need(typeof value === 'string' && /^[\x00-\x7f]*$/.test(value), 'ASCII required');
  return Uint8Array.from(value, c => c.charCodeAt(0));
}
need(sha256(asciiBytes('abc')) === 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad', 'SHA256 abc vector');
const packet=load('windows65_review_stage_t_packet');
need(packet && typeof packet==='object', 'Root preloaded packet required');
const EXPECTED_INPUTS=[{"path":"tools/mouse665-review-transport.cjs","size":23552,"sha256":"365e5d1361f932b6bead037b8162c340999b4b99f3945536b9e301116e9cbf92","sha":"f1c423ba1b75b52870abdbadb652194e62147968"},{"path":"tools/mouse665-windows-final-report-contract.json","size":34472,"sha256":"5d9ad78bfb5fe210b249cd2bcb6f1d42629b8ac69b0281e530594f9da70ccdc6","sha":"600d5ec2ff407f1fbfca6a23592b1278be74837a"},{"path":"tools/mouse665-windows-final-audit.cjs","size":63192,"sha256":"a3b980ebdd64297f3859efefd4f1dd603c8a9ffb3b312e2d87f81566b46097bd","sha":"7a94383b00916611f9ff9bbd9d37f206c5ff5623"},{"path":"tools/mouse665-windows-final-audit.test.cjs","size":36263,"sha256":"cab9d6cb03b8b74155aa037002502fbbcdde92482697044fc5c4cc1c075d2405","sha":"7be1215c75682e2eaf9516db94bb93ffea1432f9"},{"path":".github/workflows/review-mouse665-windows-source.yml","size":2760,"sha256":"c10bf39b407c85da98c4ea084ef4adaea92dbcbd91330013f2dbe115839f8d42","sha":"7440296df48bfbc752c101cda38201781a0ad244"},{"path":".github/workflows/review-mouse665-windows-publication.yml","size":3529,"sha256":"98c10eba286d253088513a0ab7f12e91a15ebf29237811dd9534d5f13014ff52","sha":"f883a7c441e3644b57ca6e40c2e3890d1ac3e65c"},{"path":"tools/mouse665-windows-source-review.py","size":31700,"sha256":"54817ad95ef03f60bc28944f7504d6884a4ceefe08383b3aade8686ddb15e29d","sha":"52b50dd078d7a1863f81e27eb51054b94fb788ba"},{"path":"tools/mouse665-windows-publication-review.py","size":37203,"sha256":"7b302c71bb6dca969014bc862d25f4916ba8f3bb7da4558fde3106dd42061164","sha":"cfb8fb6f05de9863a9edc85d26c2d2b1cacb01a8"},{"path":"tools/mouse665-windows-publish.py","size":73545,"sha256":"fcd4b915ac021b017f488064858bbf29d91e8836f1660fe04952271b0be7178c","sha":"1143f3f6259e8144cae56ac3f468c7a9682d423a"}];
need(packet.schema===1 && packet.kind==='mouse65-stage-t-functions-v8-execution-packet', 'Wrong execution packet');
need(packet.requiredRuntime==='functions.exec V8' && packet.executor==='/root', 'Wrong executor/runtime');
need(packet.testsExecutedByAssembler===false && packet.sourceAccepted===false && packet.publicationAccepted===false && packet.publicationAllowed===false, 'Unexpected packet acceptance');
need(packet.base.commit==='f2ce6282869e40ce75994b3d63974637768ce167' && packet.base.tree==='b56ef6789f1cd043aec6fdfaa4ce7195a4a3182d', 'Wrong actual Q base');
need(packet.authorities.P==='5dd107e92bf09232636bacbd52551a2d6967c988' && packet.authorities.R==='0af3998ee01c2d7ebeff51a5fd94657ba8e18d79' && packet.authorities.Q===packet.base.commit, 'Wrong actual authorities');
need(packet.fileInputs.length===9 && packet.historicalFileInputs.length===9, 'Wrong input count');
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
need(JSON.stringify(before)===JSON.stringify(EXPECTED_INPUTS), 'Exact nine input identities differ');
const rootVerified=load('windows65_t_inputs_verified');
need(Array.isArray(rootVerified) && rootVerified.length===9, 'Root prior nine-file verification missing');
const externalPaths=['.github/workflows/review-mouse665-windows-source.yml','.github/workflows/review-mouse665-windows-publication.yml','tools/mouse665-windows-source-review.py','tools/mouse665-windows-publication-review.py','tools/mouse665-windows-publish.py'];
need(JSON.stringify(packet.actualFilesPaths)===JSON.stringify(externalPaths), 'Wrong actualFiles five paths');
const actualFiles=Object.create(null);
for(const path of externalPaths) actualFiles[path]={content:files[path].content,sha:files[path].sha};
const auditPath='tools/mouse665-windows-final-audit.cjs', testPath='tools/mouse665-windows-final-audit.test.cjs', contractPath='tools/mouse665-windows-final-report-contract.json';
need(packet.outputPath===ROOT+'/actual-v8-report.json' && packet.executionPath===ROOT+'/actual-v8-execution.json', 'Output paths differ');
const startedAtUTC=new Date().toISOString();
const startReceipt={schema:1,kind:'mouse65-stage-t-v8-started',runtime:'functions.exec V8',packet:{size:PACKET_SIZE,sha256:PACKET_SHA256},startedAtUTC,fileInputs:before};
const start64=d.base64Encode(d.utf8Encode(JSON.stringify(startReceipt,null,2)+'\n'));
const startResult=await tools.exec_command({
  cmd:"python3 - <<'PY'\nimport pathlib,base64,json\nr=pathlib.Path("+JSON.stringify(ROOT)+")\nfor name in ['actual-v8-started.json','actual-v8-return.json','actual-v8-report.json','actual-v8-execution.json']:\n assert not (r/name).exists(), 'Existing execution output: '+name\nwith (r/'actual-v8-started.json').open('xb') as f:f.write(base64.b64decode('"+start64+"',validate=True))\nprint('Recorded first execution start')\nPY",
  workdir:'/',login:false,max_output_tokens:1000
});
need(startResult.exit_code===0, 'Existing execution or start receipt failure: '+startResult.output);
store('mouse65_stage_t_v8_started',startReceipt);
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
  Array.isArray(returned.tests) && returned.total===returned.tests.length &&
  returned.passed===returned.tests.filter(row=>row.pass===true).length && returned.failed===returned.tests.filter(row=>row.pass!==true).length &&
  returned.pass===(returned.failed===0) && returned.actualSourceAccepted===false && returned.actualPublicationAccepted===false && returned.finalAuditGeneratedFromRealEvidence===false;
const originalReturnText=JSON.stringify(returned===null?{unhandledException:thrown}:returned,null,2)+'\n';
const report=returned===null?{schema:1,kind:'mouse65-final-audit-controlled-test-execution-failed',runtime:'functions.exec V8',synthetic:true,pass:false,error:thrown,actualSourceAccepted:false,actualPublicationAccepted:false,finalAuditGeneratedFromRealEvidence:false}:JSON.parse(JSON.stringify(returned));
report.generatedAtUTC=finishedAtUTC;
report.fileInputs=after;
const reportText=JSON.stringify(report,null,2)+'\n';
const reportRaw=d.utf8Encode(reportText), originalRaw=d.utf8Encode(originalReturnText);
const execution={schema:1,kind:'mouse65-stage-t-actual-functions-v8-execution',runtime:'functions.exec V8',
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
store('mouse65_stage_t_v8_execution',execution);
store('mouse65_stage_t_v8_report',report);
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
