'use strict';

/* Portable controls only. Synthetic IDs/data below are never acceptance evidence. */
function runMouse64WindowsFinalAuditTests(factory,decoderSource,contractText,actualFiles) {
  const d=new Function(decoderSource+'\nreturn createMouse64ReviewDecoder();')();
  const api=factory({decoderSource,contractText}), rows=[];
  function check(ok,message){if(!ok)throw Error(message);}
  function same(a,b,message){check(JSON.stringify(a)===JSON.stringify(b),message);}
  function refuse(fn,pattern){let error;try{fn();}catch(e){error=e;}check(error&&pattern.test(String(error.message)),'Expected refusal '+pattern+', got '+String(error?.message));}
  function test(name,fn){try{fn();rows.push({name,pass:true});}catch(error){rows.push({name,pass:false,error:String(error.stack||error)});}}
  const id=text=>({size:d.utf8Encode(text).length,sha256:d.sha256(d.utf8Encode(text))});
  const clone=value=>JSON.parse(JSON.stringify(value));
  function logFor(texts) {
    const manifest={},parts=[];
    for(const name of Object.keys(texts).sort()){
      const text=texts[name],pin=id(text),count=Math.ceil(pin.size/4096);
      manifest[name]={...pin,parts:count,encoding:'canonical-ascii-json'};
      parts.push('MOUSE64_REVIEW_BEGIN '+d.canonicalMetadata({name,...manifest[name]}));
      for(let i=0;i<count;i++)parts.push('MOUSE64_REVIEW_PART '+d.canonicalMetadata({name,index:i,data:text.slice(i*4096,(i+1)*4096)}));
      parts.push('MOUSE64_REVIEW_END '+d.canonicalMetadata({name,...pin}));
    }
    parts.push('MOUSE64_REVIEW_MANIFEST '+d.canonicalMetadata(manifest));
    return parts.join('\n')+'\n';
  }
  function transport(texts={'sample.json':'{"float":31.0,"tiny":1e-07,"wide":9007199254740993}\n'}) {
    return d.decodeMouse64ReviewLog(logFor(texts),{expectedNames:Object.keys(texts)});
  }
  const read=(value,names=['sample.json'])=>api.preflight.verifyTransport(value,names,'fixture',{});
  test('Pinned decoder and contract initialize without Node or network',()=>check(api.dependencies.decoder.size===23552,'dependency'));
  test('Modified decoder refused before it can execute',()=>refuse(()=>factory({decoderSource:decoderSource+'\nthrow Error("must never run");',contractText}),/decoder frozen bytes/));
  test('Modified contract refused',()=>refuse(()=>factory({decoderSource,contractText:contractText+' '}),/contract frozen bytes/));
  test('Original Python float lexemes and unsafe integer survive transport/report serialization',()=>{
    const input=transport(),result=read(input),serialized=api.serialize(result.values['sample.json']);
    check(result.manifest['sample.json'].sha256===input.files['sample.json'].sha256,'original hash');
    check(serialized.includes('"wide":9007199254740993')&&!serialized.includes('"lexeme"'),'lossless number');
    check(serialized.includes('"float":31')&&serialized.includes('"tiny":1e-7'),'finite values');
  });
  test('Mutable parsed caches cannot replace original text',()=>{
    const input=transport();input.files['sample.json'].value={float:999};input.rawBundles={madeUp:true};
    check(read(input).values['sample.json'].float===31,'cache used as evidence');
  });
  test('Original text substitution refused',()=>{const input=transport();input.files['sample.json'].text=input.files['sample.json'].text.replace('31.0','32.0');refuse(()=>read(input),/original bytes/);});
  test('Missing output refused',()=>{const input=transport();delete input.files['sample.json'];refuse(()=>read(input),/keys/);});
  test('Extra output refused',()=>{const input=transport();input.files['other.json']=input.files['sample.json'];refuse(()=>read(input),/keys/);});
  test('Incomplete framing refused',()=>{const input=transport();input.files['sample.json'].parts=2;refuse(()=>read(input),/framing/);});
  test('Changed manifest original refused',()=>{const input=transport();input.manifestFile.text=input.manifestFile.text.replace('"size":','"size":1');refuse(()=>read(input),/manifest bytes/);});
  test('Transport acceptance claim cannot replace reader verdict',()=>{const input=transport();input.acceptanceVerified=true;refuse(()=>read(input),/frozen transport/);});
  test('Result ZIP inventory is not needed for complete terminal transport',()=>{
    const input=transport();check(input.externalArtifactMembersVerified===false,'fixture ZIP unexpectedly read');
    check(read(input).artifactInventorySupplied===false,'false full-ZIP claim');
  });
  test('One timestamp BOM keeps original log identity',()=>{
    const plain=logFor({'sample.json':'{"v":1}\n'}),log=plain.split('\n').map((line,i)=>line?(i===1?'\ufeff':'')+'2026-12-07T20:00:00.0000000Z '+line:line).join('\n');
    const input=d.decodeMouse64ReviewLog(log,{expectedNames:['sample.json']});
    same(read(input).log,id(log),'BOM original log identity');
  });
  function rawFixture() {
    const text='{\n  "label": "Исходные байты",\n  "value": 31.0\n}\n',pin=id(text),source={sha:'1'.repeat(40),runId:'11',attempt:'1'};
    return {source,pin,text,expected:{'raw.json':pin},bundle:{schema:1,kind:'source-readback-files',source,
      files:{'raw.json':{...pin,encoding:'base64',data:d.base64Encode(d.utf8Encode(text))}}}};
  }
  const rawRead=f=>api.preflight.rawBundle(f.bundle,f.expected,'source-readback-files',f.source,'raw',{});
  test('Byte-preserving raw JSON retains Unicode whitespace and identity',()=>{const f=rawFixture(),got=rawRead(f);same(got['raw.json'].identity,f.pin,'raw bytes');check(got['raw.json'].text===f.text,'raw text');});
  test('Raw ZIP pin substitution refused',()=>{const f=rawFixture();f.expected['raw.json']={...f.pin,sha256:'0'.repeat(64)};refuse(()=>rawRead(f),/ZIP member/);});
  test('Raw base64 re-encoding with whitespace refused',()=>{const f=rawFixture();f.bundle.files['raw.json'].data+='\n';refuse(()=>rawRead(f),/base64/);});
  test('Missing dynamic raw file refused',()=>{const f=rawFixture();f.expected['startup-123.json']=f.pin;refuse(()=>rawRead(f),/file set/);});
  test('Extra raw data refused',()=>{const f=rawFixture();f.bundle.files['extra.json']=f.bundle.files['raw.json'];refuse(()=>rawRead(f),/file set/);});
  test('Path traversal refused even if a matching expected pin is supplied',()=>{const f=rawFixture();f.expected={'../raw.json':f.pin};f.bundle.files={'../raw.json':f.bundle.files['raw.json']};refuse(()=>rawRead(f),/unsafe evidence/);});
  test('Duplicate JSON keys refused in correctly hashed raw input',()=>{
    const f=rawFixture(),text='{"value":1,"value":2}\n',pin=id(text);f.expected['raw.json']=pin;
    f.bundle.files['raw.json']={...pin,encoding:'base64',data:d.base64Encode(d.utf8Encode(text))};
    refuse(()=>rawRead(f),/Duplicate/);
  });
  function runFixture(kind='source') {
    const source=kind==='source',workflow=source?'.github/workflows/review-mouse664-windows-source.yml':'.github/workflows/review-mouse664-windows-publication.yml',
      helper=source?'tools/mouse664-windows-source-review.py':'tools/mouse664-windows-publication-review.py',
      branch=source?'mouse/review64-windows-source':'mouse/review64-windows-publication',name=source?'review-source':'review-publication';
    const execution={repository:'jeep-jim/OSMINOG-Releases',workflow,branch,sha:'a'.repeat(40),runId:101,attempt:1};
    const run={id:101,run_attempt:1,head_sha:execution.sha,head_branch:branch,path:workflow,event:'push',
      repository:{id:201,full_name:execution.repository},head_repository:{id:201,full_name:execution.repository},status:'completed',conclusion:'success'};
    const job={id:301,name,run_id:101,run_attempt:1,head_sha:execution.sha,labels:['ubuntu-24.04'],status:'completed',conclusion:'success',
      started_at:'2026-12-07T20:00:00Z',completed_at:'2026-12-07T20:05:00Z'};
    const artifact={id:401,name:'mouse64-windows-'+(source?'source-review':'publication-review')+'-1',size_in_bytes:1000,digest:'sha256:'+'b'.repeat(64),expired:false,
      workflow_run:{id:101,head_sha:execution.sha,repository_id:201,head_repository_id:201},created_at:'2026-12-07T20:04:00Z',updated_at:'2026-12-07T20:04:01Z'};
    function content(path){const original=actualFiles[path];check(original&&original.content,'actual committed test dependency absent');return {path,type:'file',encoding:'base64',
      sha:original.sha,size:id(original.content).size,content:d.base64Encode(d.utf8Encode(original.content))};}
    const apiValues={run,jobs:{total_count:1,jobs:[job]},artifacts:{total_count:1,artifacts:[artifact]},workflow:content(workflow),helper:content(helper)};
    const t=read(transport());
    const input={...Object.fromEntries(Object.entries(apiValues).map(([key,value])=>[key,JSON.stringify(value)])),
      terminal:{runId:101,attempt:1,jobId:301,...t.log}};
    return {execution,run,job,artifact,apiValues,input,t,kind};
  }
  function review(f){return api.preflight.reviewApi(f.input,f.execution,f.kind,f.t,'external',{});}
  const change=(f,key,fn)=>{const v=JSON.parse(f.input[key]);fn(v);f.input[key]=JSON.stringify(v);return f;};
  test('Source review binds actual frozen source/workflow bytes and synthetic complete API',()=>{const f=runFixture();const result=review(f);check(result.artifact.id===401&&result.helper.size===27442,'actual helper identity');});
  test('Exact source helper identity survives API extraction',()=>{const result=review(runFixture());check(result.helper.sha256==='f539b7d6d5602ff0138b17375263bada94bc33713e99475c97116c93f35ba51b','wrong helper');});
  test('Last publication-review result artifact remains metadata-only',()=>{const result=review(runFixture('publication'));check(!('members'in result.artifact),'invented full result ZIP inventory');});
  test('Failed external review cannot bind a successful-looking transport',()=>{const f=change(runFixture(),'run',r=>r.conclusion='failure');refuse(()=>review(f),/successful exact/);});
  test('Boolean API run id refused',()=>{const f=change(runFixture(),'run',r=>r.id=true);refuse(()=>review(f),/successful exact/);});
  test('Different run attempt refused',()=>{const f=change(runFixture(),'run',r=>r.run_attempt=2);refuse(()=>review(f),/successful exact/);});
  test('Different review commit refused',()=>{const f=change(runFixture(),'run',r=>r.head_sha='c'.repeat(40));refuse(()=>review(f),/successful exact/);});
  test('Different repository refused',()=>{const f=change(runFixture(),'run',r=>r.head_repository.full_name='somebody/fork');refuse(()=>review(f),/successful exact/);});
  test('Partial jobs page refused',()=>{const f=change(runFixture(),'jobs',r=>r.total_count=2);refuse(()=>review(f),/complete unique jobs/);});
  test('Wrong runner refused',()=>{const f=change(runFixture(),'jobs',r=>r.jobs[0].labels=['windows-latest']);refuse(()=>review(f),/runner/);});
  test('Artifact belonging to another source refused',()=>{const f=change(runFixture(),'artifacts',r=>r.artifacts[0].workflow_run.head_sha='c'.repeat(40));refuse(()=>review(f),/artifact execution/);});
  test('Expired artifact refused',()=>{const f=change(runFixture(),'artifacts',r=>r.artifacts[0].expired=true);refuse(()=>review(f),/archive identity/);});
  test('Artifact created after job completion refused',()=>{const f=change(runFixture(),'artifacts',r=>r.artifacts[0].updated_at='2026-12-07T20:06:00Z');refuse(()=>review(f),/outside own job/);});
  test('Missing or extra result artifact refused',()=>{const f=change(runFixture(),'artifacts',r=>{r.artifacts.push({...r.artifacts[0],id:402});r.total_count=2;});refuse(()=>review(f),/one result artifact/);});
  test('Wrong immutable workflow bytes refused',()=>{const f=change(runFixture(),'workflow',r=>{r.content=d.base64Encode(d.utf8Encode('altered'));r.size=7;});refuse(()=>review(f),/committed bytes/);});
  test('Wrong immutable helper bytes refused',()=>{const f=change(runFixture(),'helper',r=>{r.content=d.base64Encode(d.utf8Encode('altered'));r.size=7;});refuse(()=>review(f),/committed bytes/);});
  test('Another terminal job refused',()=>{const f=runFixture();f.input.terminal.jobId=302;refuse(()=>review(f),/terminal execution/);});
  test('Another terminal byte hash refused',()=>{const f=runFixture();f.input.terminal.sha256='f'.repeat(64);refuse(()=>review(f),/terminal bytes/);});
  function native(){return {package:{name:'candidate.exe',size:500,sha256:'1'.repeat(64)},installed:{sha256:'2'.repeat(64),asar:{size:200,sha256:'3'.repeat(64)},nativeAddon:{size:100,sha256:'4'.repeat(64)}}};}
  test('Installed byte comparison intentionally ignores process-local paths',()=>{const a=native(),b=native();a.installed.path='C:/one';b.installed.path='C:/two';api.preflight.installedEqual(a,b,'case');});
  for(const field of ['package','executable','ASAR','addon'])test('Different installed '+field+' refused',()=>{
    const a=native(),b=native();if(field==='package')b.package.sha256='5'.repeat(64);else if(field==='executable')b.installed.sha256='5'.repeat(64);
    else b.installed[field==='ASAR'?'asar':'nativeAddon'].sha256='5'.repeat(64);
    refuse(()=>api.preflight.installedEqual(a,b,'case'),/differs/);
  });
  function upgradeFixture() {
    const root='proof/mouse64-native',prefix=root+'/upgrades/windows56/',memberPrefix='mouse64-native/upgrades/windows56/',raw={},members={};
    const packageValue=native().package,put=(name,value)=>{const text=JSON.stringify(value)+'\n',pin=id(text);raw[prefix+name]={identity:pin,text,value};members[memberPrefix+name]=pin;return name;};
    const aggregate={status:'PASS',passed:true,actual56Upgrade:true,from:'6.0.56',to:'6.0.64',platform:'win32',
      physicalUserDeviceVerified:false,publicChannelDownloadVerified:false,package:packageValue,raw:[]};
    for(const [name,stem,pid] of [['mouse-637-update-button.json','button',500],['mouse-637-upgrade.json','replacement',600]]){
      const result={ok:true,fromVersion:'6.0.56',toVersion:'6.0.64',platform:'win32',physicalUserDeviceVerified:false,package:packageValue};
      for(const [phase,suffix,n] of [['oldWrite','write',0],['newRead','read',1]]){
        const value={ok:true,pid:pid+n},file=put(stem+'-'+suffix+'.json',value);
        if(phase==='newRead'){
          const avatarName=put(stem+'-avatar.json',{pid:pid+n});
          value.avatarStartup={receipt:{name:avatarName,...members[memberPrefix+avatarName]}};
          put(file,value);
        }
        result[phase]={report:file,reportSha256:members[memberPrefix+file].sha256,result:value};
      }
      if(stem==='button'){
        const value={ok:true,nativeInputs:[{source:'User32'}]},file=put('mouse-637-update-button-native.json',value);
        result.native={report:file,reportSha256:members[memberPrefix+file].sha256,result:value};
      }
      put(name,result);
    }
    aggregate.raw=Object.entries(members).map(([name,pin])=>({file:name.slice(memberPrefix.length),bytes:pin.size,sha256:pin.sha256}));
    put('upgrade-acceptance.json',aggregate);
    return {root,raw,members,aggregate,packageValue};
  }
  const upgrade=f=>api.preflight.bindUpgrade(f.raw,f.root,f.members,f.aggregate,f.packageValue,'upgrade');
  test('Existing upgrade verdict is retained while raw JSON and envelopes are bound',()=>{const f=upgradeFixture();const r=upgrade(f);check(r.verdict===f.aggregate&&r.paths.updateButton.processes.newRead.report.pid===501,'original verdict/data not retained');});
  test('Rebuilt profile JSON cannot substitute for original bytes',()=>{const f=upgradeFixture();f.raw[f.root+'/upgrades/windows56/button-read.json'].identity={...f.raw[f.root+'/upgrades/windows56/button-read.json'].identity,sha256:'0'.repeat(64)};refuse(()=>upgrade(f),/profile raw hash/);});
  test('Mixed process envelope refused',()=>{const f=upgradeFixture();const top=f.raw[f.root+'/upgrades/windows56/mouse-637-upgrade.json'].value;top.newRead.result={ok:true,pid:999};refuse(()=>upgrade(f),/profile envelope/);});
  test('Different native update envelope refused',()=>{const f=upgradeFixture();f.raw[f.root+'/upgrades/windows56/mouse-637-update-button.json'].value.native.result={ok:false};refuse(()=>upgrade(f),/native update envelope/);});
  test('Missing referenced startup original refused',()=>{const f=upgradeFixture();delete f.raw[f.root+'/upgrades/windows56/button-avatar.json'];refuse(()=>upgrade(f),/startup original absent/);});
  test('Different startup PID refused',()=>{const f=upgradeFixture();f.raw[f.root+'/upgrades/windows56/button-avatar.json'].value.pid=999;refuse(()=>upgrade(f),/startup process/);});
  test('Original native receipt cannot claim a public-channel download',()=>{const f=upgradeFixture();f.aggregate.publicChannelDownloadVerified=true;refuse(()=>upgrade(f),/unchanged upgrade verdict/);});
  test('Source archive names equal the actual frozen publisher PROOF_NAMES',()=>{
    const producer=actualFiles['tools/mouse664-windows-publish.py']?.content;check(typeof producer==='string','actual frozen publisher required');
    check(id(producer).sha256==='c8e317b66b80ab3f32d0403512804099a1772d10a827101d31462926daee4795','publisher byte identity');
    const block=/PROOF_NAMES = \{([^}]+)\}/.exec(producer);check(block,'actual PROOF_NAMES');
    const prefixes=Object.fromEntries([...block[1].matchAll(/'([^']+)':\s*'([^']+)'/g)].map(m=>[m[1],m[2]]));
    check(Object.keys(prefixes).length===4,'full original prefix set');
    for(const [purpose,prefix] of Object.entries(prefixes))for(const attempt of [1,2])
      check(api.preflight.sourceArtifactName(purpose,attempt)===prefix+attempt,'wrong actual artifact name '+purpose);
    check(api.preflight.sourceArtifactName('public-readiness',1)==='mouse64-windows-public-readiness-1','wrong readiness prefix');
    check(api.preflight.sourceArtifactName('windows-candidate',2)==='mouse64-windows-x64-candidate','candidate attempt suffix invented');
  });
  test('Unknown source archive purpose and boolean attempt refused',()=>{
    refuse(()=>api.preflight.sourceArtifactName('other',1),/known source artifact purpose/);
    refuse(()=>api.preflight.sourceArtifactName('windows',true),/positive source artifact attempt/);
  });
  test('Equal second-granularity review/preflight times preserve frozen <= gate',()=>{
    const stamp='2026-12-07T20:05:00Z';api.preflight.completedBefore(stamp,stamp,'boundary');
    api.preflight.completedBefore('2026-12-07T20:04:59Z',stamp,'boundary');
    refuse(()=>api.preflight.completedBefore('2026-12-07T20:05:01Z',stamp,'boundary'),/completion follows/);
  });
  test('Missing whole evidence fails closed with explicit issue and device limits',()=>{
    const result=api.assemble({});check(result.state==='PENDING_EVIDENCE'&&result.pass===false&&result.finalReportGenerated===false&&result.issues.length>0,'pending');
    for(const key of ['sourceAccepted','publicationAccepted','physicalUserDeviceVerified','physicalPhoneVerified','physicalTVVerified','fullAcceptance'])check(result[key]===false,key);
  });
  test('Partial source/post outputs never become a final audit',()=>{
    const result=api.assemble({sourceTransport:transport(),publicationTransport:transport(),external:{sourceReview:{},publicationReview:{}}});
    check(result.pass===false&&result.state==='PENDING_EVIDENCE','partial transport promoted');
  });
  const failed=rows.filter(r=>!r.pass);
  return {schema:1,kind:'mouse64-final-audit-controlled-tests',runtime:'functions.exec V8',synthetic:true,
    pass:failed.length===0,total:rows.length,passed:rows.length-failed.length,failed:failed.length,tests:rows,
    actualSourceAccepted:false,actualPublicationAccepted:false,finalAuditGeneratedFromRealEvidence:false,
    scope:'New assembler input and binding controls; no complete synthetic native acceptance graph, network, ZIP download, Python/Node/native replay.',
    remainingValidation:'Complete assembly with actual successful source/post evidence remains pending.'};
}
if(typeof module!=='undefined'&&module.exports)module.exports={runMouse64WindowsFinalAuditTests};
