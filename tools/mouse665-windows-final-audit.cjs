'use strict';

/*
 * Report assembly only. It consumes the completed, unchanged readers; it does
 * not run native tests, download packages, publish, or create acceptance.
 * See mouse665-windows-final-report-contract.json and the adjacent README.
 */
function createMouse65WindowsFinalAudit(options) {
  const DECODER = {size:23552,sha256:'365e5d1361f932b6bead037b8162c340999b4b99f3945536b9e301116e9cbf92'};
  const CONTRACT = {size:37994,sha256:'02ee67ca7b9beb4b586813015d053c83bc5da85d17e4000778262b8350c302d9'};
  function need(ok,message) { if (!ok) throw new Error('Mouse65 final audit: '+message); }
  function bytes(value) { need(value instanceof Uint8Array,'Uint8Array required'); return value; }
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
  function pinnedAscii(text,pin,label) {
    need(typeof text==='string' && /^[\x00-\x7f]*$/.test(text),label+' exact ASCII source required');
    const data=Uint8Array.from(text,c=>c.charCodeAt(0));
    need(data.length===pin.size && sha256(data)===pin.sha256,label+' frozen bytes differ');
    return text;
  }
  need(options && typeof options==='object','dependencies required');
  const decoderSource=pinnedAscii(options.decoderSource,DECODER,'decoder');
  const d=new Function(decoderSource+'\nreturn createMouse65ReviewDecoder();')();
  const contractText=pinnedAscii(options.contractText,CONTRACT,'contract');
  const c=d.parseStrictJson(contractText).value;
  const A=c.authorities, SR=A.sourceRepository, RR=A.releaseRepository;
  const VERSION='6.0.65', PACKAGE=c.publisherExecution.candidate;
  const SOURCE_NAMES=c.sourceReview.requiredOutputs.filter(n=>n!=='result-manifest.json');
  const POST_NAMES=['accepted-pin.json','accepted-source.json','source-readback-files.json','source-api-final.json',
    'source-review-api.json','source-review-artifact-pin.json','publisher-api-final.json','publisher-archive-pins.json',
    'publication-receipt.json','website-result.json','independent-native-acceptance.json','independent-public-downloads.json',
    'independent-github-readback.json','publication-readback-files.json','public-provenance.json','publication-review-status.json'];
  const HASHES={
    "sourceReviewWorkflow": "1723028aaf7ec57d2baeabad46781cc0d8d3d424e995bdfc228dfb2719052784",
    "publisherWorkflow": "0a33aafceb3c1cb57dc42841f6aa68044b407d8e736e238ea5557accfe747d0d",
    "postWorkflow": "8f1591aeeacdff5a32edb9bde9a1599b3c942a7317f9bfdba04f21fe5a174086",
    "postHelper": "e008971eb66dc8f4bc97c37cf996d568fb14f0d9625c7376c7fe8c2edd4f85d4"
};
  const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
  const obj=o=>o!==null && typeof o==='object' && !Array.isArray(o) && !d.isLosslessInteger(o);
  const positive=n=>Number.isSafeInteger(n)&&n>0;
  const hex=(v,n=64)=>typeof v==='string' && new RegExp('^[a-f0-9]{'+n+'}$').test(v);
  function equal(a,b) {
    if(a===b) return true;
    if(d.isLosslessInteger(a)||d.isLosslessInteger(b)) return d.isLosslessInteger(a)&&d.isLosslessInteger(b)&&a.lexeme===b.lexeme;
    if(Array.isArray(a)||Array.isArray(b)) return Array.isArray(a)&&Array.isArray(b)&&a.length===b.length&&a.every((v,i)=>equal(v,b[i]));
    return obj(a)&&obj(b)&&Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>own(b,k)&&equal(a[k],b[k]));
  }
  function same(a,b,label) { need(equal(a,b),label+' differs'); }
  function keys(o,expected,label) { need(obj(o),label+' object required'); same(Object.keys(o).sort(),[...expected].sort(),label+' keys'); }
  function identity(value,label='file') {
    need(obj(value)&&Number.isSafeInteger(value.size)&&value.size>=0&&hex(value.sha256),label+' size/SHA256 required');
    return {size:value.size,sha256:value.sha256};
  }
  function textIdentity(text) { const raw=d.utf8Encode(text); return {size:raw.length,sha256:d.sha256(raw)}; }
  function safePath(name) {
    need(typeof name==='string'&&name.length>0&&!/[\\:\x00-\x1f]/.test(name)&&
      name.split('/').every(p=>p!==''&&p!=='.'&&p!=='..'),'unsafe evidence path');
    return name;
  }
  function serialize(value) {
    if(d.isLosslessInteger(value)) { need(/^-?(?:0|[1-9][0-9]*)$/.test(value.lexeme),'invalid lossless integer'); return value.lexeme; }
    if(value===null||typeof value==='string'||typeof value==='boolean') return JSON.stringify(value);
    if(typeof value==='number') { need(Number.isFinite(value),'nonfinite report number'); return Object.is(value,-0)?'-0':JSON.stringify(value); }
    if(Array.isArray(value)) return '['+value.map(serialize).join(',')+']';
    need(obj(value),'non-JSON report value');
    return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+serialize(value[k])).join(',')+'}';
  }
  function binding(pin) { need(hex(pin.source,40)&&positive(pin.run)&&positive(pin.attempt),'positive source binding required'); return {sha:pin.source,runId:String(pin.run),attempt:String(pin.attempt)}; }
  function execution(sha,run,attempt) { need(hex(sha,40)&&positive(run)&&positive(attempt),'positive execution identity required');return {sha,runId:String(run),attempt:String(attempt)}; }
  function epoch(value,label) { const n=typeof value==='string'?Date.parse(value):NaN;need(Number.isFinite(n),label+' timestamp required');return n; }
  function memberMap(map,label) {
    need(obj(map)&&Object.keys(map).length>0,label+' complete member map required');
    for(const [name,pin] of Object.entries(map)){safePath(name);keys(pin,['size','sha256'],label+'/'+name);identity(pin,label+'/'+name);}
    return map;
  }
  function jsonText(text,label,ledger) {
    need(typeof text==='string',label+' original JSON text required');
    if(ledger) ledger[label]=textIdentity(text);
    return d.parseStrictJson(text).value;
  }
  function verifyTransport(value,names,label,ledger) {
    need(obj(value)&&value.kind==='mouse65-review-transport'&&value.transportVerified===true&&
      value.acceptanceVerified===false&&value.originalTextPreserved===true,label+' completed frozen transport required');
    identity(value.log,label+' terminal');
    keys(value.files,names,label+' files');keys(value.manifest,names,label+' manifest');
    const manifestFile=value.manifestFile;
    same(textIdentity(manifestFile.text),identity(manifestFile),label+' original manifest bytes');
    const manifest=d.parseStrictJson(manifestFile.text,{canonical:true,sorted:true,trailingLF:true,integersOnly:true}).value;
    same(manifest,value.manifest,label+' manifest values');
    const parsed={};let total=0;
    for(const name of names){
      const row=value.files[name],meta=manifest[name];
      keys(meta,['size','sha256','parts','encoding'],label+'/'+name+' manifest');
      same(textIdentity(row.text),identity(row),label+'/'+name+' original bytes');
      same(identity(row),identity(meta),label+'/'+name+' manifest identity');
      need(meta.encoding==='canonical-ascii-json'&&row.encoding===meta.encoding&&meta.parts===Math.ceil(meta.size/4096)&&row.parts===meta.parts,label+'/'+name+' framing differs');
      parsed[name]=d.parseStrictJson(row.text,{canonical:true,sorted:true,trailingLF:true}).value;
      // Do not trust mutable .value or rawBundles caches returned by a caller.
      ledger[label+'/'+name]=identity(row);total+=row.size;
    }
    need(total===value.totalBytes&&total<=d.limits.outputBytes,label+' complete bounded transport size differs');
    ledger[label+'/result-manifest.json']=identity(manifestFile);
    ledger[label+'/terminal-log']=identity(value.log);
    return {values:parsed,manifest,log:identity(value.log),manifestIdentity:identity(manifestFile),totalBytes:total,
      artifactInventorySupplied:value.externalArtifactMembersVerified===true};
  }
  function rawBundle(bundle,expected,kind,source,label,ledger) {
    const fields=kind==='source-readback-files'?['schema','kind','source','files']:
      ['schema','kind','source','publisher','publisherRun','publisherAttempt','files'];
    keys(bundle,fields,label);need(bundle.schema===1&&bundle.kind===kind,label+' schema/kind differs');same(bundle.source,source,label+' source');
    keys(bundle.files,Object.keys(expected),label+' complete raw file set');
    const parsed={};
    for(const [name,pin] of Object.entries(expected)){
      safePath(name);const row=bundle.files[name];keys(row,['size','sha256','encoding','data'],label+'/'+name);
      need(row.encoding==='base64',label+'/'+name+' encoding');
      const raw=d.base64Decode(row.data,row.size),actual={size:raw.length,sha256:d.sha256(raw)};
      same(actual,identity(row),label+'/'+name+' original raw bytes');
      if(pin!==null)same(actual,identity(pin),label+'/'+name+' original ZIP member');
      const text=d.utf8Decode(raw);
      parsed[name]={identity:actual,text};
      if(name.endsWith('.json'))parsed[name].value=d.parseStrictJson(text).value;
      ledger[label+'/'+name]=actual;
    }
    return parsed;
  }
  function nativePaths(members) {
    const prefix='mouse65-native/',up=prefix+c.sourceExport.upgradeRoot+'/',owner=prefix+c.sourceExport.ownerRoot+'/',signed=prefix+c.sourceExport.accountUpgradeRoot+'/';
    const names=new Set(c.sourceExport.requiredNativeRelativeJson.map(n=>prefix+n));
    for(const n of c.sourceExport.requiredUpgradeRelativeJson)need(own(members,up+n),'required upgrade JSON absent: '+n);
    for(const n of c.sourceExport.requiredAccountUpgradeRelativeJson)need(own(members,signed+n),'required signed56 JSON absent: '+n);
    for(const n of c.sourceExport.requiredWorkspaceRelativeMembers)need(own(members,owner+n),'required workspace original absent: '+n);
    for(const n of c.sourceExport.requiredNativeMenuRelativeMembers)need(own(members,prefix+n),'required native-menu original absent: '+n);
    for(const n of c.sourceExport.requiredSystemMenuRelativeMembers)need(own(members,owner+n),'required SystemMenu original absent: '+n);
    for(const n of Object.keys(members))if((n.startsWith(up)||n.startsWith(owner)||n.startsWith(signed))&&n.endsWith('.json'))names.add(n);
    for(const n of names)need(own(members,n),'required native JSON absent: '+n);
    return [...names].sort();
  }
  function sourceAuxiliaryPaths(artifacts) {
    const expected={};
    for(const relative of c.sourceExport.auxiliaryFiles){
      safePath(relative);const parts=relative.split('/'),purpose=parts[1],member=parts.slice(2).join('/');
      need(parts[0]==='proofs'&&obj(artifacts)&&obj(artifacts[purpose])&&obj(artifacts[purpose].members)&&
        own(artifacts[purpose].members,member),'required source auxiliary JSON absent: '+relative);
      expected[relative]=identity(artifacts[purpose].members[member],relative);
    }
    return expected;
  }
  function contentApi(record,path,sha,label) {
    need(obj(record)&&record.type==='file'&&record.encoding==='base64'&&record.path===path&&hex(record.sha,40)&&
      typeof record.content==='string',label+' exact contents API required');
    const raw=d.base64Decode(record.content.replace(/[ \t\r\n]/g,''));
    need(d.sha256(raw)===sha&&record.size===raw.length,label+' committed bytes differ');
    return {path,blob:record.sha,size:raw.length,sha256:sha};
  }
  function externalText(text,label,ledger) {
    const value=jsonText(text,label+'.json',ledger);
    if(obj(value)&&value.format==='github_fetch_file.structuredContent'){
      keys(value,['format','response'],label+' connector observation');
      jsonText(value.response,label+'.connector.json',ledger);
    }
    return value;
  }
  function reviewFileObservation(record,path,sha,blob,kind,bind,field,original,label) {
    if(obj(record)&&record.format==='publication-transport-record'){
      keys(record,['format','file','field'],label+' transport reference');
      need(kind==='source'&&record.file==='source-review-api.json'&&record.field===field&&obj(original),
        label+' original publication transport reference required');
      same(textIdentity(original.text),identity(original.identity),label+' original publication transport file');
      const saved=jsonText(original.text,label+' original publication transport file');
      need(saved.run?.head_sha===bind.sha&&saved.run?.id===Number(bind.runId)&&saved.run?.run_attempt===Number(bind.attempt),
        label+' observed source-review execution differs');
      const value=contentApi(saved[field],path,sha,label+' saved Contents record');
      need(value.blob===blob,label+' frozen Git blob differs');
      return {value,observation:{format:record.format,file:record.file,field,
        sourceFileIdentity:identity(original.identity),publicationReviewExecution:original.execution,
        originalContentsRecord:saved[field],originalHTTPTextClaimed:false}};
    }
    if(obj(record)&&record.format==='github_fetch_file.structuredContent'){
      keys(record,['format','response'],label+' connector observation');
      need(kind==='publication',label+' connector alternative is for publication-review files only');
      const result=jsonText(record.response,label+' connector response');
      keys(result,['content','encoding','sha','display_url','display_title'],label+' authentic connector result');
      need(result.encoding==='base64'&&typeof result.content==='string'&&result.sha===blob&&
        result.display_url==='https://github.com/'+RR+'/blob/'+bind.sha+'/'+path&&
        result.display_title===path.split('/').pop(),label+' exact connector commit/path/blob required');
      const raw=d.base64Decode(result.content.replace(/[ \t\r\n]/g,''));
      d.utf8Decode(raw);
      need(d.sha256(raw)===sha,label+' frozen connector bytes differ');
      return {value:{path,blob:result.sha,size:raw.length,sha256:sha},observation:{format:record.format,
        originalContentsRestBody:false,responseIdentity:textIdentity(record.response),repository:RR,
        commit:bind.sha,path,result}};
    }
    return {value:contentApi(record,path,sha,label)};
  }
  function verifyRun(api,bind,repository,branch,workflow,jobs,label) {
    need(obj(api)&&obj(api.run)&&obj(api.jobs)&&obj(api.artifacts),label+' complete API required');
    const r=api.run;
    need(r.id===Number(bind.runId)&&r.run_attempt===Number(bind.attempt)&&positive(r.id)&&positive(r.run_attempt)&&
      r.head_sha===bind.sha&&r.head_branch===branch&&r.path===workflow&&['push','workflow_dispatch'].includes(r.event)&&
      r.repository?.full_name===repository&&r.head_repository?.full_name===repository&&positive(r.repository.id)&&positive(r.head_repository.id)&&
      r.status==='completed'&&r.conclusion==='success',label+' whole successful exact execution required');
    const rows=api.jobs.jobs;
    need(Array.isArray(rows)&&api.jobs.total_count===rows.length&&rows.length===Object.keys(jobs).length&&
      new Set(rows.map(j=>j.id)).size===rows.length,label+' complete unique jobs required');
    same(rows.map(j=>j.name).sort(),Object.values(jobs).map(j=>j.name).sort(),label+' job names');
    const mapped={};
    for(const [key,expected] of Object.entries(jobs)){
      const j=rows.find(j=>j.name===expected.name);
      need(positive(j.id)&&j.run_id===r.id&&j.run_attempt===r.run_attempt&&j.head_sha===r.head_sha&&
        j.status==='completed'&&j.conclusion==='success',label+'/'+key+' successful job identity');
      same(j.labels,[expected.runner],label+'/'+key+' runner');
      need(epoch(j.started_at,label+' started')<=epoch(j.completed_at,label+' completed'),label+' job timing');
      mapped[key]=j;
    }
    need(Array.isArray(api.artifacts.artifacts)&&api.artifacts.total_count===api.artifacts.artifacts.length&&
      new Set(api.artifacts.artifacts.map(a=>a.id)).size===api.artifacts.artifacts.length,label+' complete unique artifact API');
    return mapped;
  }
  function artifact(record,pin,run,job,label) {
    identity(pin,label);need(positive(record?.id)&&positive(pin.id)&&record.id===pin.id&&record.name===pin.name&&record.expired===false&&
      record.size_in_bytes===pin.size&&record.digest==='sha256:'+pin.sha256,label+' REST archive identity differs');
    const w=record.workflow_run;
    need(w?.id===run.id&&w.head_sha===run.head_sha&&w.repository_id===run.repository.id&&w.head_repository_id===run.head_repository.id,label+' artifact execution differs');
    need(epoch(job.started_at,label)<=epoch(record.created_at,label)&&epoch(record.created_at,label)<=epoch(record.updated_at,label)&&
      epoch(record.updated_at,label)<=epoch(job.completed_at,label),label+' artifact outside own job');
    return record;
  }
  function reviewApi(input,reviewExecution,kind,transport,label,ledger,sourceReviewOriginal=null) {
    keys(input,['run','jobs','artifacts','workflow','helper','terminal'],label);
    const api={};for(const key of ['run','jobs','artifacts','workflow','helper'])api[key]=['workflow','helper'].includes(key)?
      externalText(input[key],label+'/'+key,ledger):jsonText(input[key],label+'/'+key+'.json',ledger);
    const source=kind==='source',rule=source?c.sourceReview:c.publisherExport.hostedReview;
    keys(reviewExecution,c.sourceReview.executionKeys,label+' execution');
    need(reviewExecution.repository===RR&&reviewExecution.workflow===rule.workflow&&reviewExecution.branch===rule.branch,label+' execution repository/workflow');
    const bind=execution(reviewExecution.sha,reviewExecution.runId,reviewExecution.attempt);
    const jobs=verifyRun(api,bind,RR,rule.branch,rule.workflow,{[rule.job]:{name:rule.job,runner:rule.runner}},label);
    const blobs=c.transport.externalFileObservations.frozenGitBlobs;
    const workflow=reviewFileObservation(api.workflow,rule.workflow,source?HASHES.sourceReviewWorkflow:HASHES.postWorkflow,
      blobs[source?'sourceWorkflow':'publicationWorkflow'],kind,bind,'workflow',sourceReviewOriginal,label+' workflow');
    const helper=reviewFileObservation(api.helper,source?A.sourceReviewer.path:'tools/mouse665-windows-publication-review.py',
      source?A.sourceReviewer.sha256:HASHES.postHelper,blobs[source?'sourceHelper':'publicationHelper'],kind,bind,'helper',sourceReviewOriginal,label+' helper');
    const list=api.artifacts.artifacts;
    need(list.length===1,label+' one result artifact required');
    const item=list[0],pin={id:item.id,name:item.name,size:item.size_in_bytes,sha256:String(item.digest).replace(/^sha256:/,'')};
    need(pin.name==='mouse65-windows-'+(source?'source-review':'publication-review')+'-'+bind.attempt,label+' result artifact name');
    artifact(item,pin,api.run,jobs[rule.job],label);
    const log=input.terminal;keys(log,['runId','attempt','jobId','size','sha256'],label+' terminal receipt');
    need(log.runId===api.run.id&&log.attempt===api.run.run_attempt&&log.jobId===jobs[rule.job].id,label+' terminal execution binding');
    same(identity(log),transport.log,label+' actual downloaded terminal bytes');
    return {api,execution:reviewExecution,job:jobs[rule.job],artifact:pin,workflow:workflow.value,helper:helper.value,
      ...((workflow.observation||helper.observation)?{fileObservations:{workflow:workflow.observation||{format:'original-contents-rest'},helper:helper.observation||{format:'original-contents-rest'}}}:{}),
      links:{run:'https://github.com/'+RR+'/actions/runs/'+bind.runId+'/attempts/'+bind.attempt,
        job:'https://github.com/'+RR+'/actions/runs/'+bind.runId+'/job/'+jobs[rule.job].id,
        artifact:'https://github.com/'+RR+'/actions/runs/'+bind.runId+'/artifacts/'+pin.id,
        commit:'https://github.com/'+RR+'/commit/'+bind.sha}};
  }

  function bindUpgrade(raw,root,members,aggregate,packageValue,label) {
    const prefix=root+'/upgrades/windows56/',relative='mouse65-native/upgrades/windows56/';
    const result=raw[prefix+'upgrade-acceptance.json'];
    same(result.value,aggregate,label+' original upgrade acceptance');
    need(aggregate.status==='PASS'&&aggregate.passed===true&&aggregate.actual56Upgrade===true&&
      aggregate.from==='6.0.56'&&aggregate.to===VERSION&&aggregate.platform==='win32'&&
      aggregate.physicalUserDeviceVerified===false&&aggregate.publicChannelDownloadVerified===false,label+' unchanged upgrade verdict required');
    same(aggregate.package,packageValue,label+' upgrade package');
    // Bind the complete consumed log/PNG/JSON identities. Do not replay those readers.
    need(Array.isArray(aggregate.raw)&&aggregate.raw.length>0,label+' consumed upgrade files required');
    for(const item of aggregate.raw){
      need(typeof item.file==='string'&&!item.file.includes('/'),label+' upgrade basename');
      same({size:item.bytes,sha256:item.sha256},members[relative+item.file],label+'/'+item.file+' consumed member');
    }
    const paths={};
    for(const [path,name] of [['updateButton','mouse-637-update-button.json'],['replacement','mouse-637-upgrade.json']]){
      const record=raw[prefix+name],value=record.value;
      need(value?.ok===true&&value.fromVersion==='6.0.56'&&value.toVersion===VERSION&&value.platform==='win32'&&
        value.physicalUserDeviceVerified===false,label+'/'+path+' original successful report');
      same(value.package,packageValue,label+'/'+path+' package');
      const processes={};
      for(const phase of ['oldWrite','newRead']){
        const envelope=value[phase];need(obj(envelope)&&typeof envelope.report==='string'&&!envelope.report.includes('/'),label+' process report');
        const process=raw[prefix+envelope.report];
        need(process!==undefined,label+' original profile report absent');
        need(process.identity.sha256===envelope.reportSha256,label+' profile raw hash');
        same(process.value,envelope.result,label+' profile envelope');
        const avatar=process.value.avatarStartup?.receipt;
        if(avatar){
          const receipt=raw[prefix+avatar.name];need(receipt!==undefined,label+' startup original absent');
          same(receipt.identity,{size:avatar.size,sha256:avatar.sha256},label+' startup byte binding');
          need(receipt.value.pid===process.value.pid,label+' startup process binding');
        }
        processes[phase]={identity:process.identity,report:process.value};
      }
      if(path==='updateButton'){
        const envelope=value.native,driver=raw[prefix+envelope.report];
        need(driver!==undefined&&driver.identity.sha256===envelope.reportSha256,label+' native update original hash');
        same(driver.value,envelope.result,label+' native update envelope');
        paths[path]={identity:record.identity,report:value,processes,native:{identity:driver.identity,report:driver.value}};
      }else paths[path]={identity:record.identity,report:value,processes};
    }
    return {identity:result.identity,verdict:aggregate,paths,
      verificationAuthority:'Unchanged source upgrade reader; this assembler binds its original JSON and member identities.'};
  }
  function persistentPolicy(value,label) {
    need(value?.ready===true&&value.connectionRequestsRequired===true&&value.avatarPresetsRequired===true&&
      value.persistentDeviceSessionsRequired===true&&value.identity?.persistentDeviceSessionsReady===true&&
      Number.isSafeInteger(value.identity.persistentDeviceSessionsVersion)&&value.identity.persistentDeviceSessionsVersion===1,
      label+' exact current persistent device-session policy required');
  }
  function bindOwner(raw,root,members,summary,ownerIdentity,source,run,packageValue,label) {
    const prefix=root+'/owner/',memberPrefix='mouse65-native/owner/',record=raw[prefix+'owner-summary.json'];
    need(record!==undefined,label+' original owner summary absent');
    same(record.identity,identity(ownerIdentity),label+' original owner summary identity');
    const value=record.value;
    need(value.schema===1&&value.version===VERSION&&value.platform==='win32'&&value.arch==='x64'&&value.passed===true&&
      value.fixtureOnly===true&&value.actualInstalled===true&&value.physicalUserDeviceVerified===false&&
      summary.ownerContinuityVerified===true,label+' exact installed owner lifecycle verdict');
    same(value,summary.owner,label+' original nested owner verdict');
    same(value.source,source,label+' owner source');same(value.execution,run,label+' owner execution');
    same(value.package,packageValue,label+' owner package');
    same(value.installed,{executableSha256:summary.installed.sha256,asarSha256:summary.installed.asar.sha256,
      nativeAddonSha256:summary.installed.nativeAddon.sha256},label+' owner installed bytes');
    need(Array.isArray(value.artifacts)&&value.artifacts.length>0,label+' complete owner file inventory required');
    const pinned=Object.keys(members).filter(n=>n.startsWith(memberPrefix)&&n!==memberPrefix+'owner-summary.json');
    const names=value.artifacts.map(item=>{need(obj(item)&&typeof item.name==='string'&&!item.name.includes('/'),label+' owner inventory basename');return memberPrefix+safePath(item.name);});
    same(names.slice().sort(),pinned.slice().sort(),label+' complete owner inventory membership');
    for(const name of c.sourceExport.requiredWorkspaceRelativeMembers)need(own(members,memberPrefix+name),label+' original workspace continuation absent: '+name);
    for(const name of c.sourceExport.requiredSystemMenuRelativeMembers)need(own(members,memberPrefix+name),label+' original SystemMenu evidence absent: '+name);
    const chain=value.workspaceRestore,phases=['b','return-a','restored-a'];
    need(obj(chain)&&equal(chain.phases,phases)&&obj(chain.observedPids)&&
      equal(Object.keys(chain.observedPids).sort(),phases.slice().sort())&&
      phases.every(phase=>positive(chain.observedPids[phase]))&&new Set(Object.values(chain.observedPids)).size===3&&
      positive(chain.pid)&&chain.pid===chain.observedPids.b&&Number.isSafeInteger(chain.exitCode)&&chain.exitCode===0&&
      chain.flag==='--mouse-665-owner-read'&&positive(chain.elapsedMs)&&chain.elapsedMs<=370000&&
      chain.log==='workspace65-native.log'&&chain.logSha256===members[memberPrefix+chain.log].sha256,
      label+' complete typed workspace process continuation required');
    const files={};
    for(const item of value.artifacts){
      const name=item.name,pin=members[memberPrefix+name];same(identity(item),pin,label+' owner inventoried original '+name);
      if(name.endsWith('.json')){
        const original=raw[prefix+name];need(original!==undefined,label+' owner original JSON missing: '+name);
        same(original.identity,pin,label+' exported owner original '+name);files[name]={identity:original.identity,report:original.value};
      }
    }
    return {identity:record.identity,report:value,files,verificationAuthority:
      'Frozen source-owned Windows65 owner reader; original native process/input/pixel reports retain their measured scope. This assembler binds original bytes, source/execution and installed payload.'};
  }
  function bindSigned56(raw,root,members,summary,accountIdentity,source,run,packageValue,label) {
    const prefix=root+'/upgrades/account56/',memberPrefix='mouse65-native/upgrades/account56/',record=raw[prefix+'account-upgrade-acceptance.json'];
    need(record!==undefined,label+' original signed56 acceptance absent');
    same(record.identity,identity(accountIdentity),label+' original signed56 acceptance identity');
    const value=record.value;
    need(value.schema===1&&value.version===VERSION&&value.platform==='win32'&&value.arch==='x64'&&value.passed===true&&
      value.actualSignedIn56Upgrade===true&&value.actualInstalled===true&&value.fixtureOnly===true&&value.physicalUserDeviceVerified===false&&
      summary.actualSignedIn56UpgradeVerified===true,label+' exact standalone signed56 migration verdict');
    same(value,summary.accountUpgrade,label+' original nested signed56 verdict');
    same(value.source,source,label+' signed56 source');same(value.execution,run,label+' signed56 execution');
    same(value.package,packageValue,label+' signed56 candidate');
    same(value.installed,{executableSha256:summary.installed.sha256,asarSha256:summary.installed.asar.sha256,
      nativeAddonSha256:summary.installed.nativeAddon.sha256},label+' signed56 installed bytes');
    const inventory=memberMap(value.artifacts,label+' signed56 inventory');
    const pinned=Object.keys(members).filter(n=>n.startsWith(memberPrefix)&&n!==memberPrefix+'account-upgrade-acceptance.json');
    const names=Object.keys(inventory).map(name=>{need(!name.includes('/'),label+' signed56 inventory basename');return memberPrefix+name;});
    same(names.slice().sort(),pinned.slice().sort(),label+' complete signed56 inventory membership');
    for(const name of c.sourceExport.requiredAccountUpgradeRelativeJson)need(own(members,memberPrefix+name),label+' signed56 original process chain absent: '+name);
    const files={};
    for(const [name,pin] of Object.entries(inventory)){
      same(pin,members[memberPrefix+name],label+' signed56 inventoried original '+name);
      if(name.endsWith('.json')){
        const original=raw[prefix+name];need(original!==undefined,label+' signed56 original JSON missing: '+name);
        same(original.identity,pin,label+' exported signed56 original '+name);files[name]={identity:original.identity,report:original.value};
      }
    }
    return {identity:record.identity,report:value,files,verificationAuthority:
      'Frozen source-owned signed56 migration reader; real published56 registration/relaunch/seed and65 cold-read kernel lifecycles, pages and v1 vault remain in their original reports. This assembler binds original bytes and source/execution/candidate identities.'};
  }
  function bindNative(raw,root,members,verdict,aggregate,source,run,packageValue,label,ownerIdentity=verdict.owner,accountIdentity=verdict.signedIn56Upgrade) {
    const original=raw[root+'/summary.json'],summary=original.value;
    same(original.identity,verdict.summary,label+' original summary identity');
    need(summary.schema===1&&summary.version===VERSION&&summary.platform==='win32'&&summary.arch==='x64'&&summary.status==='PASS',label+' native summary');
    same(summary.source,source,label+' source');same(summary.execution,run,label+' execution');
    same(verdict.execution,run,label+' verdict execution');
    same(summary.package,packageValue,label+' package');same(verdict.package,packageValue,label+' verdict package');
    same(summary.installed,verdict.installed,label+' installed payload');same(summary.authenticode,verdict.authenticode,label+' measured signatures');
    need(summary.physicalUserDeviceVerified===false&&summary.publicChannelDownloadVerified===false,label+' CI scope limits');
    same(summary.upgrades,[aggregate],label+' original aggregate upgrade');
    const signatures=raw[root+'/authenticode.json'],inspection=raw[root+'/package-inspection.json'];
    same(signatures.value,summary.authenticode,label+' original signature receipt');
    same(inspection.value.installedAsar,summary.installed.asar,label+' original installed ASAR');
    same(inspection.value.nativeAddon,summary.installed.nativeAddon,label+' original installed addon');
    const features={};
    for(const name of c.sourceExport.requiredNativeRelativeJson.slice(3))features[name]={identity:raw[root+'/'+name].identity,report:raw[root+'/'+name].value};
    return {summary:{identity:original.identity,report:summary},authenticode:{identity:signatures.identity,report:signatures.value},
      packageInspection:{identity:inspection.identity,report:inspection.value},features,
      upgrade:bindUpgrade(raw,root,members,aggregate,packageValue,label),
      owner:bindOwner(raw,root,members,summary,ownerIdentity,source,run,packageValue,label),
      signedIn56Upgrade:bindSigned56(raw,root,members,summary,accountIdentity,source,run,packageValue,label),verdict};
  }
  function installedEqual(a,b,label) {
    same(a.package,b.package,label+' package');same(a.installed.sha256,b.installed.sha256,label+' executable');
    same(a.installed.asar,b.installed.asar,label+' ASAR');same(a.installed.nativeAddon,b.installed.nativeAddon,label+' native addon');
  }
  function siteBinding(value,receipt,receiptIdentity,publisher,label) {
    need(value?.pass===true&&value.schema===1&&value.version===VERSION&&value.scope==='windows'&&
      value.publisher===publisher.sha&&String(value.publisherRun)===publisher.runId&&String(value.publisherAttempt)===publisher.attempt&&
      value.receiptSHA256===receiptIdentity.sha256,label+' exact successful site receipt');
    same(value.publishedPlatforms,['windows'],label+' published platforms');
    return value;
  }
  function archiveRows(api,pins,jobs,label) {
    need(api.artifacts.artifacts.length===Object.keys(pins).length,label+' exact archive count');
    const result={};
    for(const [purpose,pin] of Object.entries(pins)){
      const record=api.artifacts.artifacts.find(row=>row.id===pin.id);
      need(record!==undefined&&jobs[pin.job]!==undefined,label+' archive/job missing');
      artifact(record,pin,api.run,jobs[pin.job],label+'/'+purpose);
      if(pin.members)memberMap(pin.members,label+'/'+purpose);
      result[purpose]={pin,api:record};
    }
    need(new Set(Object.values(pins).map(p=>p.id)).size===Object.keys(pins).length,label+' duplicate pinned artifact IDs');
    return result;
  }
  function registryBinding(receipt,provenance,pin) {
    const before=receipt.registryBefore,after=receipt.registryAfter,intent=receipt.feedIntent;
    need(obj(before)&&obj(after)&&hex(before.commit,40)&&hex(after.commit,40)&&hex(before.tree,40)&&hex(after.tree,40),'complete registry identities required');
    need(obj(before.blobs)&&obj(after.blobs)&&obj(before.leaves)&&obj(after.leaves),'complete registry maps required');
    keys(intent.blobs,[c.preservation.onlyActivatedFeed],'feed intent');
    same(Object.keys(before.blobs).sort(),Object.keys(after.blobs).sort(),'registry blob paths');
    const changed=Object.keys(before.blobs).filter(k=>before.blobs[k]!==after.blobs[k]);
    same(changed,[c.preservation.onlyActivatedFeed],'only Windows feed changed');
    const omit=o=>Object.fromEntries(Object.entries(o).filter(([k])=>!own(intent.blobs,k)));
    same(omit(before.leaves),omit(after.leaves),'preserved complete registry leaves');
    for(const [name,blob] of Object.entries(intent.blobs)){
      need(hex(blob,40)&&after.blobs[name]===blob,'activated blob mismatch');
      same(after.leaves[name],['100644','blob',blob],'activated leaf');
    }
    need(intent.parent===before.commit&&intent.commit===after.commit,'feed commit readback');
    keys(pin.protectedFeeds,c.preservation.protectedFeedPaths,'protected channels');
    for(const [name,blob] of Object.entries(pin.protectedFeeds)){
      need(hex(blob,40)&&before.blobs[name]===blob&&after.blobs[name]===blob,'protected channel changed: '+name);
    }
    same(provenance.registryBefore,after,'post current registry');same(provenance.registryAfter,after,'post registry after streams');
    same(provenance.predecessors,receipt.predecessorsBefore,'protected predecessor snapshots');
    return {before,after,protectedFeeds:pin.protectedFeeds,feedIntent:intent,
      predecessors:provenance.predecessors,verificationAuthority:'Frozen publisher complete untruncated registry comparison and post-review live recheck.'};
  }
  function sourceArtifactName(purpose,attempt) {
    need(positive(attempt),'positive source artifact attempt');
    const prefixes={windows:'mouse65-windows-x64-verification-','windows-modern':'mouse65-windows-x64-modern-verification-',
      'ui-contracts':'mouse65-windows-ui-contracts-','public-readiness':'mouse65-windows-public-readiness-'};
    need(purpose==='windows-candidate'||own(prefixes,purpose),'known source artifact purpose');
    return purpose==='windows-candidate'?'mouse65-windows-x64-candidate':prefixes[purpose]+attempt;
  }
  function completedBefore(completed,started,label) {
    need(epoch(completed,label+' completed')<=epoch(started,label+' started'),label+' completion follows next start');
  }
  function assemble(input) {
    try { return complete(input); }
    catch(error) { return {schema:1,kind:'mouse65-windows-final-audit',state:'PENDING_EVIDENCE',pass:false,
      sourceAccepted:false,publicationAccepted:false,finalReportGenerated:false,issues:[String(error?.message||error)],
      physicalUserDeviceVerified:false,physicalPhoneVerified:false,physicalTVVerified:false,fullAcceptance:false}; }
  }
  function complete(input) {
    need(obj(input),'input object required');keys(input,['sourceTransport','publicationTransport','external'],'assembly inputs');
    keys(input.external,['sourceReview','publicationReview'],'external observations');
    const ledger={},s=verifyTransport(input.sourceTransport,SOURCE_NAMES,'source',ledger),
      p=verifyTransport(input.publicationTransport,POST_NAMES,'publication',ledger),sv=s.values,pv=p.values;
    const pin=sv['accepted-pin.json'],accepted=sv['accepted-source.json'],status=pv['publication-review-status.json'];
    need(obj(pin)&&pin.schema===1&&pin.version===VERSION&&pin.scope==='windows'&&pin.readiness==='READY'&&pin.template===false&&
      pin.physicalPhoneVerified===false&&pin.fullAcceptance===false,'actual accepted Windows65 candidate pin required');
    const source=binding(pin),publisher=execution(status.publisher,status.publisherRun,status.publisherAttempt);
    for(const name of ['accepted-pin.json','accepted-source.json','source-readback-files.json'])
      same(input.sourceTransport.files[name].text,input.publicationTransport.files[name].text,'source result reused unchanged: '+name);
    same(sv['api-final.json'],pv['source-api-final.json'],'unchanged completed source API');
    need(accepted.pass===true&&accepted.source===pin.source&&accepted.run===pin.run&&accepted.attempt===pin.attempt&&
      accepted.readerCommit===A.frozenPublisherCommit&&accepted.originalEvidenceUnmodified===true&&accepted.repositoryPinRemainedNotReady===true&&
      accepted.readOnly===true&&accepted.physicalUserDeviceVerified===false&&accepted.sourceJobsVerified===4&&accepted.sourceArchivesVerified===5,
      'actual unchanged source acceptance required');
    need(accepted.actualSignedIn56UpgradeVerified===true,'actual standalone signed56 source acceptance required');
    same(accepted.workflowSha256,pin.workflowSha256,'accepted workflow');
    same(accepted.reviewHelper,{size:A.sourceReviewer.size,sha256:A.sourceReviewer.sha256},'source review helper');
    const sourceReviewOriginal={text:input.publicationTransport.files['source-review-api.json'].text,
      identity:ledger['publication/source-review-api.json'],execution:status.execution};
    const sr=reviewApi(input.external.sourceReview,accepted.reviewExecution,'source',s,'source-review-api',ledger,sourceReviewOriginal);
    const pr=reviewApi(input.external.publicationReview,status.execution,'publication',p,'publication-review-api',ledger);
    const reviewPin=pv['source-review-artifact-pin.json'];
    same(identity(reviewPin),identity(sr.artifact),'source-review full archive identity');
    need(reviewPin.id===sr.artifact.id&&reviewPin.name===sr.artifact.name,'source-review artifact API binding');
    memberMap(reviewPin.members,'source-review full archive');
    keys(reviewPin.members,[...SOURCE_NAMES,'result-manifest.json'],'source-review full archive');
    for(const name of SOURCE_NAMES)same(reviewPin.members[name],ledger['source/'+name],'source-review archived original: '+name);
    same(reviewPin.members['result-manifest.json'],s.manifestIdentity,'source-review archived manifest');
    const savedReviewAPI=pv['source-review-api.json'];
    const sj=verifyRun(savedReviewAPI,execution(sr.execution.sha,sr.execution.runId,sr.execution.attempt),RR,c.sourceReview.branch,c.sourceReview.workflow,
      {'review-source':{name:'review-source',runner:'ubuntu-24.04'}},'post observed source review');
    same(sj['review-source'],sr.job,'source-review job observed again');
    artifact(savedReviewAPI.artifacts.artifacts[0],reviewPin,savedReviewAPI.run,sj['review-source'],'source review archive observed again');
    need(savedReviewAPI.artifacts.artifacts.length===1,'post source-review artifact count');
    same(contentApi(savedReviewAPI.workflow,c.sourceReview.workflow,HASHES.sourceReviewWorkflow,'saved source-review workflow'),sr.workflow,'source-review workflow observed again');
    same(contentApi(savedReviewAPI.helper,A.sourceReviewer.path,A.sourceReviewer.sha256,'saved source-review helper'),sr.helper,'source-review helper observed again');
    need(status.schema===1&&status.pass===true&&status.readiness==='PUBLISHED_AND_INDEPENDENTLY_REVIEWED'&&
      status.readerCommit===A.frozenPublisherCommit&&status.reviewerCommit===A.frozenReviewerCommit&&status.readOnly===true&&
      status.publicationTriggered===false&&status.wholePublisherSuccessObserved===true&&status.sameSourceAndFreshInstalledBytes===true&&
      status.independentPublicPackageStreamsCompleted===true&&status.originalEvidenceUnmodified===true&&status.ownerContinuityVerified===true&&
      status.actualSignedIn56UpgradeVerified===true&&
      status.physicalUserDeviceVerified===false&&status.fullAcceptance===false,'actual completed publication-review verdict required');
    same(status.source,source,'publication-review source');
    const sourceAPI=sv['api-final.json'];
    keys(sourceAPI,c.sourceReview.apiFinalKeys,'source API');
    const sourceJobs=verifyRun(sourceAPI,source,SR,c.sourceExecution.branch,c.sourceExecution.workflow,c.sourceExecution.jobs,'source');
    same(contentApi(sourceAPI.workflow,c.sourceExecution.workflow,pin.workflowSha256,'source workflow').sha256,pin.workflowSha256,'source workflow pin');
    keys(pin.jobs,Object.keys(c.sourceExecution.jobs),'source pinned jobs');
    for(const [key,row] of Object.entries(sourceJobs))same(pin.jobs[key],{id:row.id,name:row.name,runner:row.labels[0]},'source job pin '+key);
    keys(pin.artifacts,c.sourceExecution.artifacts,'source archives');
    const sourceArchives=archiveRows(sourceAPI,pin.artifacts,sourceJobs,'source archives');
    for(const [key,row] of Object.entries(pin.artifacts)){
      const expectedName=sourceArtifactName(key,pin.attempt);
      need(row.name===expectedName,'source archive purpose '+key);
      need(accepted.sourceArchiveMemberCounts[key]===Object.keys(row.members).length,'source full member count '+key);
    }
    keys(pin.files,['windows'],'candidate platforms');memberMap(pin.files.windows,'candidate files');
    same(pin.files.windows,pin.artifacts['windows-candidate'].members,'candidate archive members');
    need(own(pin.files.windows,PACKAGE),'exact candidate missing');
    const packageValue={name:PACKAGE,...identity(pin.files.windows[PACKAGE])};
    const sourceProvenance=sv['source-provenance.json'];
    need(sourceProvenance.scope==='windows','source provenance scope');
    same(sourceProvenance.run,sourceAPI.run,'source provenance run');
    for(const [key,row] of Object.entries(sourceJobs))same(sourceProvenance.jobs[key],row,'source provenance job '+key);
    for(const [key,row] of Object.entries(sourceArchives))same(sourceProvenance.artifacts[key],row.api,'source provenance archive '+key);
    const rs=sv['review-status.json'],fields=sv['contract-fields.json'];
    need(rs.pass===true&&rs.readiness==='READY_CANDIDATE_FOR_REVIEW'&&rs.repositoryPublisherPin==='NOT_READY'&&
      rs.publicationTriggered===false&&rs.readOnly===true,'source review status');
    same(rs.execution,sr.execution,'source review status execution');
    for(const key of ['source','run','attempt'])need(rs.source[key]===pin[key]&&fields[key]===pin[key],'source contract identity '+key);
    need(fields.sourceAcceptance==='PASS'&&fields.publisherCheckpoint===A.frozenPublisherCommit&&fields.repositoryPublisherPin==='NOT_READY'&&
      fields.actualSignedIn56UpgradeVerified===true&&
      fields.freshWindowsPublisherVerified===false&&fields.windowsPublished===false&&fields.windowsWebsiteVerified===false&&
      fields.physicalUserDeviceVerified===false&&fields.fullAcceptance===false,'source contract remains source-only');
    same(fields.sourceJobs,pin.jobs,'source contract jobs');same(fields.candidate,pin.files.windows,'source contract candidate');
    same(sv['macosPublished.json'],pin.macosPublished,'accepted Mac anchor');same(sv['protected-feeds.json'],pin.protectedFeeds,'protected feeds export');
    same(fields.macosPublished,pin.macosPublished,'contract Mac anchor');same(fields.protectedFeeds,pin.protectedFeeds,'contract protected feeds');
    const sourceExpected=Object.fromEntries(c.sourceExport.preparedFiles.map(n=>[n,null]));
    for(const purpose of ['windows','windows-modern'])for(const name of nativePaths(pin.artifacts[purpose].members))
      sourceExpected['proofs/'+purpose+'/'+name]=pin.artifacts[purpose].members[name];
    Object.assign(sourceExpected,sourceAuxiliaryPaths(pin.artifacts));
    const sourceRaw=rawBundle(sv['source-readback-files.json'],sourceExpected,'source-readback-files',source,'source-raw',ledger);
    persistentPolicy(sourceRaw['public-services.json'].value,'source services');
    persistentPolicy(sourceRaw['proofs/public-readiness/mouse65-public-readiness.json'].value,'source readiness');
    const prepared=sourceRaw['prepared.json'].value;
    need(prepared.pass===true&&prepared.scope==='windows','original prepared verdict');
    same(prepared.source,source,'prepared source');same(prepared.verified,accepted.verified,'prepared exact verified native results');
    same(sourceRaw['macos-anchor/verified-macos.json'].value.anchor,pin.macosPublished,'original Mac anchor');
    const publisherAPI=pv['publisher-api-final.json'];
    keys(publisherAPI,c.sourceReview.apiFinalKeys,'publisher API');
    const publisherJobRules=Object.fromEntries(Object.entries(c.publisherExecution.jobs).map(([name,runner])=>[name,{name,runner}]));
    const publisherJobs=verifyRun(publisherAPI,publisher,RR,c.publisherExecution.branch,c.publisherExecution.workflow,publisherJobRules,'publisher');
    contentApi(publisherAPI.workflow,c.publisherExecution.workflow,HASHES.publisherWorkflow,'publisher workflow');
    completedBefore(sr.job.completed_at,publisherJobs.preflight.started_at,'source review before publisher preflight');
    need(epoch(publisherJobs.website.completed_at,'publisher end')<=epoch(pr.job.started_at,'post review start'),'post review before publisher completed');
    const archiveDocument=pv['publisher-archive-pins.json'];
    keys(archiveDocument,['preparedMetadataOnly','verifiedArchives'],'publisher archive document');
    keys(archiveDocument.verifiedArchives,['fresh-windows','publication','website'],'publisher independently read archives');
    const publisherPins={prepared:archiveDocument.preparedMetadataOnly,...archiveDocument.verifiedArchives};
    need(!own(publisherPins.prepared,'members'),'prepared archive is metadata-only in this independent reader');
    const publisherArchives=archiveRows(publisherAPI,publisherPins,publisherJobs,'publisher archives');
    for(const [purpose,rule] of Object.entries(c.publisherExecution.artifacts)){
      const a=publisherPins[purpose];need(a.job===rule.job&&a.name==='mouse65-windows-'+rule.stem+'-'+publisher.attempt,'publisher archive purpose '+purpose);
    }
    const native=pv['independent-native-acceptance.json'];
    need(native.pass===true&&native.wholePublisherSuccessObserved===true&&native.sameSourceAndFreshInstalledBytes===true&&native.originalEvidenceUnmodified===true&&
      native.physicalUserDeviceVerified===false&&native.independentPublicPackageStreamsCompleted===false&&native.ownerContinuityVerified===true&&
      native.actualSignedIn56UpgradeVerified===true,'unchanged independent native verdict required');
    same(native.source,source,'fresh source');same(native.execution,publisher,'fresh publisher');
    same(native.reviewer,{size:A.publisherRawReviewer.size,sha256:A.publisherRawReviewer.sha256},'frozen independent native reviewer');
    same(native.archives,archiveDocument.verifiedArchives,'original native archive maps');
    const postBundle=pv['publication-readback-files.json'];
    need(postBundle.publisher===publisher.sha&&String(postBundle.publisherRun)===publisher.runId&&String(postBundle.publisherAttempt)===publisher.attempt,'post raw bundle publisher');
    const postExpected={};
    for(const [purpose,row] of Object.entries(native.archives)){
      const names=purpose==='fresh-windows'?nativePaths(row.members):Object.keys(row.members);
      for(const name of names)postExpected[purpose+'/'+name]=row.members[name];
    }
    for(const name of ['review/independent-native-acceptance.json','review/independent-github-readback.json','review/publisher-api.json'])postExpected[name]=null;
    const publicNames=Object.keys(postBundle.files).filter(n=>n.startsWith('independent-public-readback/'));
    need(publicNames.includes('independent-public-readback/public-downloads.json'),'independent public raw result missing');
    for(const name of publicNames)postExpected[name]=null;
    const postRaw=rawBundle(postBundle,postExpected,'publication-readback-files',source,'publication-raw',ledger);
    persistentPolicy(postRaw['publication/public-services.json'].value,'publisher services');
    same(postRaw['review/independent-native-acceptance.json'].value,native,'original native report');
    same(postRaw['review/publisher-api.json'].value,publisherAPI,'original independent publisher API');
    same(postRaw['review/publisher-api.json'].identity,native.api,'native input API original bytes');
    const instances={};
    for(const purpose of ['windows','windows-modern']){
      const verdict=accepted.verified.native[purpose];
      instances[purpose]=bindNative(sourceRaw,'proofs/'+purpose+'/mouse65-native',pin.artifacts[purpose].members,verdict,
        verdict.actual56Upgrade,source,source,packageValue,purpose);
    }
    instances['fresh-windows']=bindNative(postRaw,'fresh-windows/mouse65-native',native.archives['fresh-windows'].members,native.native,
      native.actual56Upgrade,source,publisher,packageValue,'fresh-windows',native.owner,native.signedIn56Upgrade);
    installedEqual(accepted.verified.native.windows,accepted.verified.native['windows-modern'],'two source installs');
    installedEqual(accepted.verified.native.windows,native.native,'source/fresh installed bytes');

    const receiptRecord=postRaw['publication/receipt.json'],receipt=pv['publication-receipt.json'];
    same(receiptRecord.value,receipt,'original publication receipt');
    need(receipt.schema===1&&receipt.version===VERSION&&receipt.scope==='windows'&&receipt.pass===true&&
      receipt.source===pin.source&&receipt.sourceRun===pin.run&&receipt.sourceAttempt===pin.attempt&&
      receipt.publisher===publisher.sha&&String(receipt.publisherRun)===publisher.runId&&String(receipt.publisherAttempt)===publisher.attempt,
      'publication receipt source/publisher');
    same(receipt.pin,pin,'activated publisher pin');
    for(const key of ['channelsActivated','freshPublisherInstallVerified','protectedFeedsAndPredecessorsPreserved','actual56UpgradeVerified',
      'actualSignedIn56UpgradeVerified','windowsOnlyPublication','macos65PublicationVerified','ownerContinuityVerified','mouseTvPreserved'])need(receipt[key]===true,'publication gate '+key);
    for(const key of ['physicalPhoneVerified','physicalUserDeviceVerified','physicalTVVerified','fullAcceptance'])need(receipt[key]===false,'publication scope '+key);
    same(receipt.sourceProvenance,sourceProvenance,'publication original source provenance');
    same(receipt.fresh.windows.native,native.native,'receipt fresh native');
    same(receipt.fresh.windows.actual56Upgrade,native.actual56Upgrade,'receipt fresh upgrade');
    same(receipt.fresh.windows.owner,native.owner,'receipt fresh owner identity');
    same(receipt.fresh.windows.signedIn56Upgrade,native.signedIn56Upgrade,'receipt fresh signed56 identity');
    for(const [purpose,provenance] of [['prepared',receipt.preparedProvenance],['fresh-windows',receipt.fresh.windows.provenance]]){
      keys(provenance,['job','artifact'],'consumed publisher provenance');
      const actual=publisherArchives[purpose],job=publisherJobs[publisherPins[purpose].job];
      for(const key of ['id','name','run_id','run_attempt','head_sha','status','conclusion','labels','started_at','completed_at'])
        same(provenance.job[key],job[key],'receipt consumed job '+purpose+'/'+key);
      for(const key of ['id','name','size_in_bytes','digest','expired','workflow_run','created_at','updated_at'])
        same(provenance.artifact[key],actual.api[key],'receipt consumed artifact '+purpose+'/'+key);
    }
    const archivedSite=pv['website-result.json'],publicSite=pv['independent-public-downloads.json'],github=pv['independent-github-readback.json'];
    same(postRaw['website/public-downloads.json'].value,archivedSite,'original website artifact result');
    same(postRaw['independent-public-readback/public-downloads.json'].value,publicSite,'independent site original result');
    same(postRaw['review/independent-github-readback.json'].value,github,'independent GitHub original result');
    siteBinding(archivedSite,receipt,receiptRecord.identity,publisher,'publisher website');
    siteBinding(publicSite,receipt,receiptRecord.identity,publisher,'independent website');
    need(github.schema===1&&github.pass===true&&github.publisher===publisher.sha&&String(github.publisherRun)===publisher.runId&&
      String(github.publisherAttempt)===publisher.attempt&&github.readerCommit===A.frozenPublisherCommit&&
      github.readerSHA256===A.publisher.sha256&&github.authorizationHeaderSent===false&&github.storedPackageCopy===false,
      'actual independent GitHub full stream');
    same(github.source,source,'independent public source');
    need(epoch(github.startedAtUTC,'GitHub stream start')<=epoch(github.completedAtUTC,'GitHub stream end')&&
      epoch(pr.job.started_at,'post review start')<=epoch(github.startedAtUTC,'GitHub start')&&
      epoch(github.completedAtUTC,'GitHub end')<=epoch(pr.job.completed_at,'post review end'),'GitHub stream execution interval');
    const canonicalUrl='https://github.com/'+RR+'/releases/download/mouse-windows-v6.0.65-x64/'+PACKAGE;
    same(github.package,{url:canonicalUrl,...identity(packageValue),anonymousFullGet:true},'anonymous GitHub complete candidate bytes');
    const web=publicSite.websiteInstallers?.windows;
    need(web?.url===c.publicStreams.website.url&&web.anonymousFullGet===true&&web.sameOriginNoRedirect===true&&
      web.headVerified===true&&web.rangeVerified===true,'independent same-origin HEAD/full GET/Range');
    same(identity(web),identity(packageValue),'independent website full candidate bytes');
    for(const key of ['publicFeedsVerified','catalogVerified','visibleLinksVerified','downloadScriptVerified','selectedInstallersVerified',
      'metadataRecheckedAfterFullDownloads','otherPlatformsPreserved','androidTvPreserved','optionalMetadataPreserved'])
      need(publicSite[key]===true,'independent site gate '+key);
    need(publicSite.optionalInstallerRequests===0,'optional installers were requested');
    need(obj(publicSite.optionalDownloadsBefore)&&obj(publicSite.optionalDownloadsAfter),'optional catalog original maps');
    for(const [key,value] of Object.entries(publicSite.optionalDownloadsBefore))
      same(publicSite.optionalDownloadsAfter[key],value,'previously observed optional metadata preserved');
    for(const page of publicSite.pages){
      const relative=page.url==='https://mouse.black/'?'root.html':page.url==='https://mouse.black/ru/'?'ru.html':
        page.url==='https://mouse.black/en/'?'en.html':null;
      need(relative!==null&&page.visibleDownloadsVerified===true,'independent visible page identity');
      need(postRaw['independent-public-readback/'+relative]?.identity.sha256===page.sha256,'independent page original byte identity');
    }
    same(publicSite.pages.map(p=>p.url).sort(),['https://mouse.black/','https://mouse.black/en/','https://mouse.black/ru/'],'public page set');
    const provenance=pv['public-provenance.json'],preserved=registryBinding(receipt,provenance,pin);
    const release=provenance.releaseSnapshot,released=receipt.releases.windows;
    keys(receipt.releases,['windows'],'published releases');keys(receipt.feedIntent.feeds,['windows'],'activated feeds');
    need(release.id===released.id&&positive(release.id)&&released.published===true&&release.draft===false&&release.prerelease===true&&
      release.tag_name==='mouse-windows-v6.0.65-x64'&&release.target_commitish===publisher.sha&&
      release.tagObject?.type==='commit'&&release.tagObject.sha===publisher.sha&&release.published_at===released.release.published_at,'current release/tag snapshot');
    same(release.tagObject,released.tagObject,'publication tag object');
    keys(released.publicAssets,Object.keys(released.payload),'complete public asset receipts');
    need(Array.isArray(release.assets)&&release.assets.length===Object.keys(released.payload).length,'current release asset count');
    same(release.assets.map(a=>a.name).sort(),Object.keys(released.payload).sort(),'current release asset set');
    for(const asset of release.assets){
      const payload=released.payload[asset.name];identity(payload,'release payload');
      const url='https://github.com/'+RR+'/releases/download/'+release.tag_name+'/'+asset.name;
      need(positive(asset.id)&&asset.state==='uploaded'&&asset.size===payload.size&&asset.digest==='sha256:'+payload.sha256&&asset.browser_download_url===url,'current release asset identity');
      same(released.publicAssets[asset.name],{url,...payload,anonymousFullGet:true},'original release complete public readback');
    }
    same(released.payload[PACKAGE],identity(packageValue),'published EXE payload');
    const feed=receipt.feedIntent.feeds.windows;
    need(feed.version===VERSION&&feed.platform==='win32'&&feed.arch==='x64'&&feed.source===pin.source&&
      feed.sourceRun===pin.run&&feed.sourceAttempt===pin.attempt&&feed.publisher===publisher.sha&&feed.url===canonicalUrl&&
      feed.size===packageValue.size&&feed.digest==='sha256:'+packageValue.sha256,'actual activated candidate feed');
    // Source and publication readers carry the complete accepted Mac anchor.
    same(accepted.verified.macosPublished,pin.macosPublished,'verified Mac anchor');
    same(receipt.macosPublished.anchor,pin.macosPublished,'publication verified Mac anchor');
    const originalLedger=serialize(ledger);
    // Assemble original measured records; no new native or transport verdict is invented.
    const report={
      schema:1,kind:'mouse65-windows-final-audit',version:VERSION,scope:'windows',
      state:'PUBLISHED_AND_INDEPENDENTLY_REVIEWED',pass:true,sourceAccepted:true,publicationAccepted:true,finalReportGenerated:true,
      meaning:c.finalReport.successMeaning,
      implementation:{factory:textIdentity(createMouse65WindowsFinalAudit.toString()),decoder:DECODER,contract:CONTRACT,
        oldLocalGeneratorRecovered:false,executionRuntime:'V8-compatible JavaScript; no native tests or network requests performed by this assembler'},
      executions:{
        source:{identity:source,repository:SR,workflow:c.sourceExecution.workflow,branch:c.sourceExecution.branch,run:sourceAPI.run,
          workflowBytes:{sha256:pin.workflowSha256},jobs:sourceJobs,archives:sourceArchives,
          links:{run:'https://github.com/'+SR+'/actions/runs/'+source.runId+'/attempts/'+source.attempt,commit:'https://github.com/'+SR+'/commit/'+source.sha}},
        sourceReview:sr,publisher:{identity:publisher,repository:RR,workflow:c.publisherExecution.workflow,branch:c.publisherExecution.branch,
          run:publisherAPI.run,jobs:publisherJobs,archives:publisherArchives,
          links:{run:'https://github.com/'+RR+'/actions/runs/'+publisher.runId+'/attempts/'+publisher.attempt,commit:'https://github.com/'+RR+'/commit/'+publisher.sha}},
        publicationReview:pr
      },
      transport:{
        source:{terminalTransportVerification:{verified:true,log:s.log,files:s.manifest,manifest:s.manifestIdentity,execution:sr.execution},
          originalProofZipVerification:{verified:true,count:5,execution:sr.execution,archives:pin.artifacts},
          resultArchiveInventoryVerification:{verified:true,execution:pr.execution,archive:reviewPin}},
        publication:{terminalTransportVerification:{verified:true,log:p.log,files:p.manifest,manifest:p.manifestIdentity,execution:pr.execution},
          originalProofZipVerification:{verified:true,count:3,execution:pr.execution,archives:native.archives},
          preparedArchive:{verification:'API metadata only in independent post-review',pin:publisherPins.prepared},
          resultArchiveInventoryVerification:{verified:false,verification:'API metadata only; no result-ZIP download or CRC claim',artifact:pr.artifact}},
        noRecursiveResultArchiveGate:true
      },
      candidate:{name:PACKAGE,...identity(packageValue),files:pin.files.windows,identicalSourceAndFreshInstalledBytes:true},
      nativeInstances:instances,ownerContinuityVerified:true,actualSignedIn56UpgradeVerified:true,
      sourceAuxiliary:{renderer:{identity:sourceRaw['proofs/ui-contracts/windows-renderer.json'].identity,report:sourceRaw['proofs/ui-contracts/windows-renderer.json'].value},
        capturePreservation65:{identity:sourceRaw['proofs/ui-contracts/capture-preservation65/summary.json'].identity,report:sourceRaw['proofs/ui-contracts/capture-preservation65/summary.json'].value},
        startPage65:{identity:sourceRaw['proofs/ui-contracts/start-page/start-ui.json'].identity,report:sourceRaw['proofs/ui-contracts/start-page/start-ui.json'].value},
        publicReadiness:{identity:sourceRaw['proofs/public-readiness/mouse65-public-readiness.json'].identity,report:sourceRaw['proofs/public-readiness/mouse65-public-readiness.json'].value},
        publicServices:{identity:sourceRaw['public-services.json'].identity,report:sourceRaw['public-services.json'].value}},
      unchangedVerdicts:{source:accepted,independentNative:native,postReview:status},
      publication:{receipt:{identity:receiptRecord.identity,report:receipt},websiteArtifactResult:archivedSite,
        releaseSnapshot:release,feed,registry:preserved,macosAnchor:pin.macosPublished,
        currentMacReadback:{identity:sourceRaw['macos-anchor/verified-macos.json'].identity,report:sourceRaw['macos-anchor/verified-macos.json'].value}},
      publicBytes:{github,sameOrigin:publicSite,
        authority:{github:A.publisher,website:A.site,readerCommit:A.frozenPublisherCommit,
          explanation:'Original full-stream receipts and unchanged readers enforce EOF, exact bytes, anonymous headers, same-origin redirects, attachment and Range checks. Unrecorded raw HTTP headers are not fabricated.'}},
      authenticode:Object.fromEntries(Object.entries(instances).map(([key,value])=>[key,value.authenticode])),
      physicalUserDeviceVerified:false,physicalPhoneVerified:false,physicalTVVerified:false,fullAcceptance:false,
      limits:{physicalUserDeviceVerified:false,physicalPhoneVerified:false,physicalTVVerified:false,fullAcceptance:false,
        signatureMeaning:'Measured original Authenticode fields only; no inferred reputation, notarization or device result.',
        noRebuildOrNativeReplayByAssembler:true,lastResultZipDownloadedByAssembler:false},
      inputIdentities:ledger,rawNumberPolicy:'Original input bytes and hashes are authoritative; unsafe integral values retain their exact decimal lexeme in serialized output.'
    };
    // Re-read every externally supplied text/blob after building. No async gap or
    // mutable parsed-cache value is used as evidence.
    const finalLedger={};
    verifyTransport(input.sourceTransport,SOURCE_NAMES,'source',finalLedger);
    verifyTransport(input.publicationTransport,POST_NAMES,'publication',finalLedger);
    for(const [kind,api] of Object.entries(input.external))for(const key of ['run','jobs','artifacts','workflow','helper']){
      const label=(kind==='sourceReview'?'source-review-api':'publication-review-api')+'/'+key;
      if(['workflow','helper'].includes(key))externalText(api[key],label,finalLedger);
      else jsonText(api[key],label+'.json',finalLedger);
    }
    rawBundle(sv['source-readback-files.json'],sourceExpected,'source-readback-files',source,'source-raw',finalLedger);
    rawBundle(postBundle,postExpected,'publication-readback-files',source,'publication-raw',finalLedger);
    same(serialize(finalLedger),originalLedger,'input byte identities after assembly');
    // Force successful lossless JSON serialization before returning a positive result.
    serialize(report);
    return report;
  }
  return Object.freeze({assemble,serialize,
    preflight:Object.freeze({verifyTransport,rawBundle,installedEqual,contentApi,externalText,reviewFileObservation,verifyRun,artifact,reviewApi,bindUpgrade,bindOwner,bindSigned56,persistentPolicy,nativePaths,sourceAuxiliaryPaths,sourceArtifactName,completedBefore}),
    expectedFiles:Object.freeze({source:Object.freeze(SOURCE_NAMES.slice()),publication:Object.freeze(POST_NAMES.slice())}),
    dependencies:Object.freeze({decoder:DECODER,contract:CONTRACT})});
}
if(typeof module!=='undefined'&&module.exports)module.exports={createMouse65WindowsFinalAudit};
