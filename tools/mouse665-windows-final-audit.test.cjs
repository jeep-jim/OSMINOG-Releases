'use strict';

/* Portable controls only. Synthetic IDs/data below are never acceptance evidence. */
function runMouse65WindowsFinalAuditTests(factory,decoderSource,contractText,actualFiles,providedZlib) {
  const zlib=providedZlib||(typeof require==='function'?require('node:zlib'):undefined),inflateSync=zlib?.inflateSync;
  const d=new Function(decoderSource+'\nreturn createMouse65ReviewDecoder;')()({inflateSync});
  const api=factory({decoderSource,contractText,inflateSync}), rows=[];
  const sourceReviewer=d.parseStrictJson(contractText).value.authorities.sourceReviewer;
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
      parts.push('MOUSE65_REVIEW_BEGIN '+d.canonicalMetadata({name,...manifest[name]}));
      for(let i=0;i<count;i++)parts.push('MOUSE65_REVIEW_PART '+d.canonicalMetadata({name,index:i,data:text.slice(i*4096,(i+1)*4096)}));
      parts.push('MOUSE65_REVIEW_END '+d.canonicalMetadata({name,...pin}));
    }
    parts.push('MOUSE65_REVIEW_MANIFEST '+d.canonicalMetadata(manifest));
    return parts.join('\n')+'\n';
  }
  function transport(texts={'sample.json':'{"float":31.0,"tiny":1e-07,"wide":9007199254740993}\n'}) {
    return d.decodeMouse65ReviewLog(logFor(texts),{expectedNames:Object.keys(texts)});
  }
  const read=(value,names=['sample.json'])=>api.preflight.verifyTransport(value,names,'fixture',{});
  test('Pinned decoder and contract initialize without network',()=>same(api.dependencies.decoder,id(decoderSource),'dependency'));
  test('Publisher site and review authorities match actual frozen executable bytes',()=>{
    const authorities=d.parseStrictJson(contractText).value.authorities;
    for(const key of ['publisher','site','sourceReviewer','publicationReviewer']){
      const pin=authorities[key],original=actualFiles[pin.path];
      check(original&&typeof original.content==='string','actual authority source absent: '+key);
      same(id(original.content),{size:pin.size,sha256:pin.sha256},'actual frozen authority '+key);
    }
  });
  test('Source and publication review helpers and checkout workflows use the same P and R commits',()=>{
    const authorities=d.parseStrictJson(contractText).value.authorities;
    const source=actualFiles[authorities.sourceReviewer.path].content;
    const publication=actualFiles[authorities.publicationReviewer.path].content;
    for(const raw of [source,publication]){
      check(raw.includes("READER_COMMIT = '"+authorities.frozenPublisherCommit+"'"),'publisher commit differs');
    }
    check(publication.includes("REVIEWER_COMMIT = '"+authorities.frozenReviewerCommit+"'"),'reviewer commit differs');
    for(const path of ['.github/workflows/review-mouse665-windows-source.yml','.github/workflows/review-mouse665-windows-publication.yml'])
      check(actualFiles[path].content.includes('ref: '+authorities.frozenPublisherCommit),'publisher checkout differs');
    check(actualFiles['.github/workflows/review-mouse665-windows-publication.yml'].content.includes('ref: '+authorities.frozenReviewerCommit),'reviewer checkout differs');
    check(authorities.sourceReviewer.commit===authorities.frozenReviewerCommit,'source reviewer authority differs');
    check(authorities.publicationReviewer.commit===authorities.frozenPublicationReviewerCommit,'publication reviewer authority differs');
  });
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
    const input=d.decodeMouse65ReviewLog(log,{expectedNames:['sample.json']});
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
  if(zlib){
    function metadataFixture(){
      const text='{"n":9007199254740993,"proof":"'+'a'.repeat(4096)+'"}\n';
      const bytes=zlib.deflateSync(d.utf8Encode(text));
      const row={...id(text),encoding:'zlib+base64',data:d.base64Encode(bytes)};
      const names=['publication-receipt.json','public-provenance.json','publisher-archive-pins.json','independent-native-acceptance.json'];
      const packet=()=>transport(Object.fromEntries(names.map(n=>[n,d.canonicalMetadata(row)+'\n'])));
      return {row,text,names,bytes,packet};
    }
    test('All four publication metadata records retain their original and wire hashes on both passes',()=>{
      const f=metadataFixture(),p=f.packet();
      for(const name of f.names)p.files[name].value.data='unused';
      for(let i=0;i<2;i++){
        const ledger={},decoded=api.preflight.verifyTransport(p,f.names,'publication',ledger);
        for(const name of f.names){
          same(ledger['publication/'+name],id(p.files[name].text),'wire bytes');
          same(ledger['publication-metadata/'+name],id(f.text),'metadata bytes');
          check(decoded.values[name].n.lexeme==='9007199254740993','lossless integer');
        }
      }
      check(read(p,f.names).values[f.names[0]].encoding==='zlib+base64','only publication reports are compressed');
    });
    test('A new outer hash cannot conceal changed original metadata or a trailing zlib stream',()=>{
      const f=metadataFixture(),readMeta=()=>api.preflight.verifyTransport(f.packet(),f.names,'publication',{});
      f.row.sha256='0'.repeat(64);refuse(readMeta,/SHA256/);
      f.row.sha256=id(f.text).sha256;f.row.data=d.base64Encode(Uint8Array.of(...f.bytes,0));refuse(readMeta,/unconsumed/);
      f.row.size=d.limits.outputBytes+1;refuse(readMeta,/metadata exceeds bound/);
    });
    function compressed(kind='source-readback-files'){
      const text='{"name":"Мышь","n":9007199254740993,"value":31.0}'+' '.repeat(2048)+'\n',pin=id(text);
      const packed=zlib.deflateSync(d.utf8Encode(text),{level:9});
      const item={...pin,encoding:'zlib+base64',data:d.base64Encode(packed)};
      const source=rawFixture().source,publication=kind==='publication-readback-files';
      const path=publication?'fresh-windows/mouse65-native/owner/report.json':'proofs/windows/mouse65-native/owner/report.json';
      const bundle={schema:1,kind,source,files:{[path]:item}};
      if(publication)Object.assign(bundle,{publisher:'b'.repeat(40),publisherRun:10,publisherAttempt:1});
      return {source,pin,text,packed,path,item,bundle,expected:{[path]:pin}};
    }
    for(const kind of ['source-readback-files','publication-readback-files'])test('Compressed '+kind+' survives both audit passes without trusting cached data',()=>{
      const f=compressed(kind),name=kind+'.json',packet=transport({[name]:d.canonicalMetadata(f.bundle)+'\n'});
      packet.rawBundles[name].files[f.path].text='substituted';
      packet.files[name].value.files[f.path].data='ignored';
      for(let i=0;i<2;i++){
        const parsed=read(packet,[name]).values[name],ledger={};
        const result=api.preflight.rawBundle(parsed,f.expected,kind,f.source,'proof',ledger)[f.path];
        check(result.text===f.text&&result.value.n.lexeme==='9007199254740993','unmodified bytes and number');
        same(result.identity,f.pin,'original hash');same(ledger['proof/'+f.path],f.pin,'ledger');
      }
    });
    test('Compressed inner record is independently checked against the ZIP',()=>{
      const f=compressed();f.expected[f.path]={...f.pin,size:f.pin.size+1};
      refuse(()=>rawRead(f),/ZIP member/);
    });
    test('Audit rejects appended bytes after the first zlib stream',()=>{
      const f=compressed();f.item.data=d.base64Encode(Uint8Array.of(...f.packed,0));
      refuse(()=>rawRead(f),/unconsumed/);
    });
    test('Rehash of compressed stream cannot replace original-byte SHA',()=>{
      const f=compressed();f.expected[f.path]=null;f.item.sha256=d.sha256(f.packed);
      refuse(()=>rawRead(f),/Raw member SHA/);
    });
    test('Audit checks machine partition size even outside the terminal decoder',()=>{
      const f=compressed(),second='proofs/windows/mouse65-native/owner/other.json';
      f.bundle.files[second]={...f.item,size:16777216};f.expected[second]=null;
      refuse(()=>rawRead(f),/partition exceeds bound/);
    });
  }
  function runFixture(kind='source') {
    const source=kind==='source',workflow=source?'.github/workflows/review-mouse665-windows-source.yml':'.github/workflows/review-mouse665-windows-publication.yml',
      helper=source?'tools/mouse665-windows-source-review.py':'tools/mouse665-windows-publication-review.py',
      branch=source?'mouse/review65-windows-source':'mouse/review65-windows-publication',name=source?'review-source':'review-publication';
    const execution={repository:'jeep-jim/OSMINOG-Releases',workflow,branch,sha:'a'.repeat(40),runId:101,attempt:1};
    const run={id:101,run_attempt:1,head_sha:execution.sha,head_branch:branch,path:workflow,event:'push',
      repository:{id:201,full_name:execution.repository},head_repository:{id:201,full_name:execution.repository},status:'completed',conclusion:'success'};
    const job={id:301,name,run_id:101,run_attempt:1,head_sha:execution.sha,labels:['ubuntu-24.04'],status:'completed',conclusion:'success',
      started_at:'2026-12-07T20:00:00Z',completed_at:'2026-12-07T20:05:00Z'};
    const artifact={id:401,name:'mouse65-windows-'+(source?'source-review':'publication-review')+'-1',size_in_bytes:1000,digest:'sha256:'+'b'.repeat(64),expired:false,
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
  test('Source review binds actual frozen source/workflow bytes and synthetic complete API',()=>{const f=runFixture();const result=review(f);check(result.artifact.id===401&&result.helper.size===sourceReviewer.size,'actual helper identity');});
  test('Exact source helper identity survives API extraction',()=>{const result=review(runFixture());check(result.helper.sha256===sourceReviewer.sha256,'wrong helper');});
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
  function ownerFixture(){
    const root='proof/mouse65-native',prefix=root+'/owner/',memberPrefix='mouse65-native/owner/',raw={},members={},
      source={sha:'a'.repeat(40),runId:'101',attempt:'1'},run={sha:'b'.repeat(40),runId:'102',attempt:'1'},packageValue=native().package;
    function put(name,value){const text=JSON.stringify(value)+'\n',pin=id(text);raw[prefix+name]={identity:pin,text,value};members[memberPrefix+name]={...pin};return {name,...pin};}
    const report=put('account665-write.json',{schema:1,completed:true,fixtureOnly:true}),png={name:'owned.png',size:3,sha256:d.sha256(d.utf8Encode('PNG'))};
    members[memberPrefix+png.name]={size:png.size,sha256:png.sha256};
    const evidence=[],exportContract=JSON.parse(contractText).sourceExport;
    for(const name of [...exportContract.requiredWorkspaceRelativeMembers,...exportContract.requiredSystemMenuRelativeMembers]){
      if(name.endsWith('.json'))evidence.push(put(name,{schema:1,synthetic:true,original:name}));
      else {const pin=id('controlled original '+name);members[memberPrefix+name]=pin;evidence.push({name,...pin});}
    }
    const value={schema:1,version:'6.0.65',platform:'win32',arch:'x64',passed:true,fixtureOnly:true,actualInstalled:true,
      physicalUserDeviceVerified:false,source:clone(source),execution:clone(run),package:clone(packageValue),
      installed:{executableSha256:'2'.repeat(64),asarSha256:'3'.repeat(64),nativeAddonSha256:'4'.repeat(64)},artifacts:[report,png,...evidence],
      workspaceRestore:{phases:['b','return-a','restored-a'],pid:501,observedPids:{b:501,'return-a':502,'restored-a':503},
        exitCode:0,flag:'--mouse-665-owner-read',elapsedMs:1234,log:'workspace65-native.log',logSha256:members[memberPrefix+'workspace65-native.log'].sha256}};
    const ownerIdentity=put('owner-summary.json',value),summary={...native(),ownerContinuityVerified:true,owner:value};
    return {root,raw,members,summary,ownerIdentity,source,run,packageValue,value};
  }
  const owner=f=>api.preflight.bindOwner(f.raw,f.root,f.members,f.summary,f.ownerIdentity,f.source,f.run,f.packageValue,'owner');
  test('Existing owner verdict retains original JSON and complete inventoried file byte bindings',()=>{
    const f=ownerFixture(),result=owner(f);check(result.report===f.value&&result.files['account665-write.json'].report.completed===true,'original owner verdict lost');
  });
  for(const [name,change,pattern] of [
    ['wrong owner source',f=>f.value.source.sha='c'.repeat(40),/owner source/],
    ['wrong owner execution',f=>f.value.execution.runId='999',/owner execution/],
    ['wrong owner package',f=>f.value.package.sha256='c'.repeat(64),/owner package/],
    ['wrong owner binary',f=>f.value.installed.executableSha256='c'.repeat(64),/owner installed bytes/],
    ['physical owner claim',f=>f.value.physicalUserDeviceVerified=true,/lifecycle verdict/],
    ['missing integrated owner gate',f=>f.summary.ownerContinuityVerified=false,/lifecycle verdict/],
    ['changed original owner summary hash',f=>f.ownerIdentity.sha256='c'.repeat(64),/summary identity/],
    ['missing owner artifact',f=>f.value.artifacts.pop(),/inventory membership/],
    ['foreign owner artifact bytes',f=>f.members['mouse65-native/owner/owned.png'].sha256='c'.repeat(64),/inventoried original/],
    ['missing dynamic owner JSON',f=>delete f.raw[f.root+'/owner/account665-write.json'],/original JSON missing/],
    ['changed exported owner JSON',f=>f.raw[f.root+'/owner/account665-write.json'].identity.sha256='c'.repeat(64),/exported owner original/]
  ])test(name+' refused',()=>{const f=ownerFixture();change(f);refuse(()=>owner(f),pattern);});
  test('Workspace continuation retains all20 original JSON and refuses every omitted raw original',()=>{
    const names=JSON.parse(contractText).sourceExport.requiredWorkspaceRelativeMembers.filter(name=>name.endsWith('.json'));
    check(names.length===20,'workspace JSON cardinality');const accepted=owner(ownerFixture());
    for(const name of names){check(accepted.files[name].report.original===name,'workspace original omitted');
      const f=ownerFixture();delete f.raw[f.root+'/owner/'+name];refuse(()=>owner(f),/original JSON missing/);}
  });
  test('Even a self-consistent owner inventory cannot omit any of28 workspace originals',()=>{
    const names=JSON.parse(contractText).sourceExport.requiredWorkspaceRelativeMembers;check(names.length===28,'workspace original cardinality');
    for(const name of names){const f=ownerFixture();f.value.artifacts=f.value.artifacts.filter(item=>item.name!==name);
      delete f.members['mouse65-native/owner/'+name];delete f.raw[f.root+'/owner/'+name];
      refuse(()=>owner(f),/original workspace continuation absent/);}
  });
  test('Workspace chain requires three distinct typed process IDs, original log and bounded execution',()=>{
    const changes=[v=>v.workspaceRestore=true,v=>v.workspaceRestore.phases.reverse(),v=>v.workspaceRestore.pid=true,
      v=>v.workspaceRestore.exitCode=false,v=>v.workspaceRestore.elapsedMs=true,v=>v.workspaceRestore.elapsedMs=370001,
      v=>v.workspaceRestore.observedPids.b=true,v=>v.workspaceRestore.observedPids['return-a']=501,
      v=>v.workspaceRestore.logSha256='0'.repeat(64),v=>delete v.workspaceRestore.observedPids['restored-a']];
    for(const change of changes){const f=ownerFixture();change(f.value);refuse(()=>owner(f),/typed workspace process continuation/);}
  });
  test('SystemMenu original JSON is retained and all21 owner originals are mandatory',()=>{
    const names=JSON.parse(contractText).sourceExport.requiredSystemMenuRelativeMembers;check(names.length===21,'SystemMenu cardinality');
    const name='windows-system-menu-capture65.json',accepted=owner(ownerFixture());
    check(accepted.files[name].report.original===name,'original SystemMenu proof omitted');
    for(const missing of names){const f=ownerFixture();f.value.artifacts=f.value.artifacts.filter(item=>item.name!==missing);
      delete f.members['mouse65-native/owner/'+missing];delete f.raw[f.root+'/owner/'+missing];
      refuse(()=>owner(f),/original SystemMenu evidence absent/);}
    const f=ownerFixture();delete f.raw[f.root+'/owner/'+name];refuse(()=>owner(f),/original JSON missing/);
    const changed=ownerFixture();changed.raw[changed.root+'/owner/'+name].identity.sha256='0'.repeat(64);
    refuse(()=>owner(changed),/exported owner original/);
  });
  function addWorkspaceAndMenuMembers(members){
    const contract=JSON.parse(contractText);
    for(const name of contract.sourceExport.requiredWorkspaceRelativeMembers)members['mouse65-native/owner/'+name]={size:1,sha256:'a'.repeat(64)};
    for(const name of contract.sourceExport.requiredNativeMenuRelativeMembers)members['mouse65-native/'+name]={size:1,sha256:'a'.repeat(64)};
    for(const name of contract.sourceExport.requiredSystemMenuRelativeMembers)members['mouse65-native/owner/'+name]={size:1,sha256:'a'.repeat(64)};
  }
  test('Owner namespace exports every dynamic original JSON and retains its mandatory minimum',()=>{
    const contract=JSON.parse(contractText),members={};
    addWorkspaceAndMenuMembers(members);
    for(const name of contract.sourceExport.requiredNativeRelativeJson)members['mouse65-native/'+name]={size:1,sha256:'a'.repeat(64)};
    for(const name of contract.sourceExport.requiredUpgradeRelativeJson)members['mouse65-native/'+contract.sourceExport.upgradeRoot+'/'+name]={size:1,sha256:'a'.repeat(64)};
    for(const name of contract.sourceExport.requiredAccountUpgradeRelativeJson)members['mouse65-native/'+contract.sourceExport.accountUpgradeRoot+'/'+name]={size:1,sha256:'a'.repeat(64)};
    members['mouse65-native/owner/new-observed-kernel.json']={size:1,sha256:'b'.repeat(64)};
    check(api.preflight.nativePaths(members).includes('mouse65-native/owner/new-observed-kernel.json'),'dynamic owner raw omitted');
    delete members['mouse65-native/owner/mouse665-gestures.json'];refuse(()=>api.preflight.nativePaths(members),/required native JSON absent/);
  });
  test('Original native capture preservation JSON is mandatory for source and fresh inventories',()=>{
    const contract=JSON.parse(contractText),members={};
    addWorkspaceAndMenuMembers(members);
    for(const name of contract.sourceExport.requiredNativeRelativeJson)members['mouse65-native/'+name]={size:1,sha256:'a'.repeat(64)};
    for(const name of contract.sourceExport.requiredUpgradeRelativeJson)members['mouse65-native/'+contract.sourceExport.upgradeRoot+'/'+name]={size:1,sha256:'a'.repeat(64)};
    for(const name of contract.sourceExport.requiredAccountUpgradeRelativeJson)members['mouse65-native/'+contract.sourceExport.accountUpgradeRoot+'/'+name]={size:1,sha256:'a'.repeat(64)};
    const capture='mouse65-native/notebook/capture-preservation65.json';
    check(api.preflight.nativePaths(members).includes(capture),'original capture receipt omitted');
    check(contract.publisherExport.requiredRaw.includes('fresh-windows/'+capture),'fresh original capture receipt absent from contract');
    delete members[capture];refuse(()=>api.preflight.nativePaths(members),/required native JSON absent/);
  });
  test('Renderer capture preservation and start-page originals cannot disappear from source exports',()=>{
    const contract=JSON.parse(contractText),artifacts={};
    for(const relative of contract.sourceExport.auxiliaryFiles){const parts=relative.split('/'),purpose=parts[1],member=parts.slice(2).join('/');
      (artifacts[purpose]??={members:{}}).members[member]={size:17,sha256:'a'.repeat(64)};}
    const expected=api.preflight.sourceAuxiliaryPaths(artifacts);
    for(const name of ['capture-preservation65/summary.json','start-page/start-ui.json']){
      same(expected['proofs/ui-contracts/'+name],artifacts['ui-contracts'].members[name],'exact original renderer identity');
      const missing=clone(artifacts);delete missing['ui-contracts'].members[name];
      refuse(()=>api.preflight.sourceAuxiliaryPaths(missing),/required source auxiliary JSON absent/);
    }
  });
  test('Both source and fresh inventories retain77 workspace/menu originals and export their29 JSON',()=>{
    const contract=JSON.parse(contractText),members={};addWorkspaceAndMenuMembers(members);
    for(const name of contract.sourceExport.requiredNativeRelativeJson)members['mouse65-native/'+name]={size:1,sha256:'a'.repeat(64)};
    for(const name of contract.sourceExport.requiredUpgradeRelativeJson)members['mouse65-native/'+contract.sourceExport.upgradeRoot+'/'+name]={size:1,sha256:'a'.repeat(64)};
    for(const name of contract.sourceExport.requiredAccountUpgradeRelativeJson)members['mouse65-native/'+contract.sourceExport.accountUpgradeRoot+'/'+name]={size:1,sha256:'a'.repeat(64)};
    const required=[...contract.sourceExport.requiredWorkspaceRelativeMembers.map(name=>'mouse65-native/owner/'+name),
      ...contract.sourceExport.requiredNativeMenuRelativeMembers.map(name=>'mouse65-native/'+name),
      ...contract.sourceExport.requiredSystemMenuRelativeMembers.map(name=>'mouse65-native/owner/'+name)];
    check(required.length===77,'exact workspace/menu cardinality');const exported=api.preflight.nativePaths(members);
    for(const name of required){if(name.endsWith('.json')){
      check(exported.includes(name),'source original JSON absent '+name);
      check(contract.publisherExport.requiredRaw.includes('fresh-windows/'+name),'fresh original JSON absent '+name);
    }else check(!exported.includes(name),'binary/log incorrectly exported as JSON');
      const missing=clone(members);delete missing[name];refuse(()=>api.preflight.nativePaths(missing),/required (workspace|native-menu|SystemMenu) original absent/);
    }
  });
  function signed56Fixture(){
    const root='proof/mouse65-native',prefix=root+'/upgrades/account56/',memberPrefix='mouse65-native/upgrades/account56/',raw={},members={},
      source={sha:'a'.repeat(40),runId:'101',attempt:'1'},run={sha:'b'.repeat(40),runId:'102',attempt:'1'},packageValue=native().package;
    function put(name,value){const text=JSON.stringify(value)+'\n',pin=id(text);raw[prefix+name]={identity:pin,text,value};members[memberPrefix+name]={...pin};return {...pin};}
    const artifacts={};
    for(const name of JSON.parse(contractText).sourceExport.requiredAccountUpgradeRelativeJson)if(name!=='account-upgrade-acceptance.json')
      artifacts[name]=put(name,{schema:1,fixtureOnly:true,synthetic:true,name});
    artifacts['account-upgrade65-signed-read-app.log']={size:3,sha256:d.sha256(d.utf8Encode('LOG'))};
    members[memberPrefix+'account-upgrade65-signed-read-app.log']={...artifacts['account-upgrade65-signed-read-app.log']};
    const value={schema:1,version:'6.0.65',platform:'win32',arch:'x64',passed:true,fixtureOnly:true,actualInstalled:true,
      actualSignedIn56Upgrade:true,physicalUserDeviceVerified:false,source:clone(source),execution:clone(run),package:clone(packageValue),
      installed:{executableSha256:'2'.repeat(64),asarSha256:'3'.repeat(64),nativeAddonSha256:'4'.repeat(64)},artifacts};
    const accountIdentity=put('account-upgrade-acceptance.json',value),summary={...native(),actualSignedIn56UpgradeVerified:true,accountUpgrade:value};
    return {root,raw,members,summary,accountIdentity,source,run,packageValue,value};
  }
  const signed56=f=>api.preflight.bindSigned56(f.raw,f.root,f.members,f.summary,f.accountIdentity,f.source,f.run,f.packageValue,'signed56');
  test('Standalone signed56 binding retains original verdict and all four process-chain JSON sets',()=>{
    const f=signed56Fixture(),result=signed56(f);check(result.report===f.value&&Object.keys(result.files).length===16,'signed56 originals lost');
    for(const phase of ['56-register','56-relaunched','56-signed-write','65-signed-read'])for(const kind of ['entry','observed','termination'])
      check(result.files['account-upgrade'+phase+'-'+kind+'.json'].report.synthetic===true,'original process proof omitted');
  });
  for(const [name,change,pattern] of [
    ['wrong signed56 source',f=>f.value.source.sha='c'.repeat(40),/signed56 source/],
    ['wrong signed56 execution',f=>f.value.execution.runId='999',/signed56 execution/],
    ['wrong signed56 candidate',f=>f.value.package.sha256='c'.repeat(64),/signed56 candidate/],
    ['wrong signed56 installed payload',f=>f.value.installed.asarSha256='c'.repeat(64),/signed56 installed bytes/],
    ['signed56 physical-device claim',f=>f.value.physicalUserDeviceVerified=true,/standalone signed56 migration verdict/],
    ['unsigned fixture substituted for signed56',f=>delete f.value.actualSignedIn56Upgrade,/standalone signed56 migration verdict/],
    ['missing integrated signed56 gate',f=>delete f.summary.actualSignedIn56UpgradeVerified,/standalone signed56 migration verdict/],
    ['boolean-only signed56 nested verdict',f=>f.summary.accountUpgrade=true,/original nested signed56 verdict/],
    ['changed signed56 acceptance identity',f=>f.accountIdentity.sha256='c'.repeat(64),/acceptance identity/],
    ['missing signed56 artifact',f=>delete f.value.artifacts['account-upgrade65.json'],/inventory membership/],
    ['foreign signed56 artifact bytes',f=>f.members['mouse65-native/upgrades/account56/account-upgrade65-signed-read-app.log'].sha256='c'.repeat(64),/inventoried original/],
    ['missing original signed56 kernel observation',f=>delete f.raw[f.root+'/upgrades/account56/account-upgrade56-relaunched-observed.json'],/original JSON missing/],
    ['changed exported signed56 kernel observation',f=>f.raw[f.root+'/upgrades/account56/account-upgrade56-relaunched-observed.json'].identity.sha256='c'.repeat(64),/exported signed56 original/],
    ['omitted signed56 process-chain member',f=>{delete f.value.artifacts['account-upgrade56-relaunched-entry.json'];delete f.members['mouse65-native/upgrades/account56/account-upgrade56-relaunched-entry.json'];},/original process chain absent/]
  ])test(name+' refused',()=>{const f=signed56Fixture();change(f);refuse(()=>signed56(f),pattern);});
  test('Native export binds all original signed56 JSON and refuses a missing process-chain file',()=>{
    const contract=JSON.parse(contractText),f=signed56Fixture(),members=f.members;
    addWorkspaceAndMenuMembers(members);
    for(const name of contract.sourceExport.requiredNativeRelativeJson)members['mouse65-native/'+name]={size:1,sha256:'a'.repeat(64)};
    for(const name of contract.sourceExport.requiredUpgradeRelativeJson)members['mouse65-native/'+contract.sourceExport.upgradeRoot+'/'+name]={size:1,sha256:'a'.repeat(64)};
    members['mouse65-native/upgrades/account56/observed-additional.json']={size:1,sha256:'b'.repeat(64)};
    check(api.preflight.nativePaths(members).includes('mouse65-native/upgrades/account56/observed-additional.json'),'dynamic signed56 original omitted');
    delete members['mouse65-native/upgrades/account56/account-upgrade56-relaunched-termination.json'];
    refuse(()=>api.preflight.nativePaths(members),/required signed56 JSON absent/);
  });
  const policy={ready:true,connectionRequestsRequired:true,avatarPresetsRequired:true,persistentDeviceSessionsRequired:true,
    identity:{persistentDeviceSessionsReady:true,persistentDeviceSessionsVersion:1}};
  test('Persistent device policy requires the exact observed integer capability',()=>{
    api.preflight.persistentPolicy(policy,'service');
    for(const value of [true,false,'1',null,0,2,1.1]){const bad=clone(policy);bad.identity.persistentDeviceSessionsVersion=value;refuse(()=>api.preflight.persistentPolicy(bad,'service'),/policy required/);}
    for(const change of [v=>delete v.persistentDeviceSessionsRequired,v=>v.identity.persistentDeviceSessionsReady=false,v=>v.ready=false]){
      const bad=clone(policy);change(bad);refuse(()=>api.preflight.persistentPolicy(bad,'service'),/policy required/);
    }
  });
  function upgradeFixture() {
    const root='proof/mouse65-native',prefix=root+'/upgrades/windows56/',memberPrefix='mouse65-native/upgrades/windows56/',raw={},members={};
    const packageValue=native().package,put=(name,value)=>{const text=JSON.stringify(value)+'\n',pin=id(text);raw[prefix+name]={identity:pin,text,value};members[memberPrefix+name]=pin;return name;};
    const aggregate={status:'PASS',passed:true,actual56Upgrade:true,from:'6.0.56',to:'6.0.65',platform:'win32',
      physicalUserDeviceVerified:false,publicChannelDownloadVerified:false,package:packageValue,raw:[]};
    for(const [name,stem,pid] of [['mouse-637-update-button.json','button',500],['mouse-637-upgrade.json','replacement',600]]){
      const result={ok:true,fromVersion:'6.0.56',toVersion:'6.0.65',platform:'win32',physicalUserDeviceVerified:false,package:packageValue};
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
    const producer=actualFiles['tools/mouse665-windows-publish.py']?.content;check(typeof producer==='string','actual frozen publisher required');
    check(id(producer).sha256==='ed429637eb077adfec0de86f36c3458449f2ec65ae020a43c3eba5778ee4c530','publisher byte identity');
    const block=/PROOF_NAMES = \{([^}]+)\}/.exec(producer);check(block,'actual PROOF_NAMES');
    const prefixes=Object.fromEntries([...block[1].matchAll(/'([^']+)':\s*'([^']+)'/g)].map(m=>[m[1],m[2]]));
    check(Object.keys(prefixes).length===4,'full original prefix set');
    for(const [purpose,prefix] of Object.entries(prefixes))for(const attempt of [1,2])
      check(api.preflight.sourceArtifactName(purpose,attempt)===prefix+attempt,'wrong actual artifact name '+purpose);
    check(api.preflight.sourceArtifactName('public-readiness',1)==='mouse65-windows-public-readiness-1','wrong readiness prefix');
    check(api.preflight.sourceArtifactName('windows-candidate',2)==='mouse65-windows-x64-candidate','candidate attempt suffix invented');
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
  return {schema:1,kind:'mouse65-final-audit-controlled-tests',runtime:zlib?'Node built-in zlib':'V8 without zlib',synthetic:true,
    pass:failed.length===0,total:rows.length,passed:rows.length-failed.length,failed:failed.length,tests:rows,
    actualSourceAccepted:false,actualPublicationAccepted:false,finalAuditGeneratedFromRealEvidence:false,
    scope:'Assembler input and binding controls; no complete synthetic native acceptance graph, network, ZIP download or native replay.',
    remainingValidation:'Complete assembly with actual successful source/post evidence remains pending.'};
}
if(typeof module!=='undefined'&&module.exports)module.exports={runMouse65WindowsFinalAuditTests};
