'use strict';

function runMouse64DiagnosticAdapterTests(adapter,d){
  const results=[],ok=(v,m)=>{if(!v)throw Error(m);};
  function test(name,fn){try{fn();results.push({name,pass:true});}catch(e){results.push({name,pass:false,error:e.message});}}
  function refused(name,fn,pattern){test(name,()=>{let e;try{fn();}catch(x){e=x;}ok(e,"Malformed case accepted");ok(pattern.test(e.message),"Unexpected refusal: "+e.message);});}
  const id=text=>{const b=d.utf8Encode(text);return{size:b.length,sha256:d.sha256(b)};};
  const names=["mouse64-native/retained/mouse-637-features.json","mouse64-native/retained/mouse-632-footer-failure.json","mouse64-native/retained/mouse-windows-smoke-write.json"];
  const source="540923b359a3c0aebfb967709559583be3229e1d",head="10753ee84ac5f21b1cc8ac89c4cd91678ae23cab",run=47898608175,job=146911342782;
  function value(){
    const files={},members={};let selectedTotalBytes=0;
    for(const [i,name]of names.entries()){
      const text='{"case":"synthetic-only","name":"Дом Mouse 👁","padding":"'+("x".repeat(i===0?5000:1))+'"}\n',identity=id(text);
      files[name]={identity,encoding:"base64",mediaType:"application/json",data:d.base64Encode(d.utf8Encode(text)),text};members[name]=identity;selectedTotalBytes+=identity.size;
    }
    const artifact={id:16097555395,name:"mouse64-windows-x64-verification-1",size:115506026,sha256:"87122b1608522de396a12a7953376c4b2c1498d8940393e41a51258ca94dca35",members};
    return{schema:1,diagnosticOnly:true,sourceAccepted:false,readiness:"NOT_READY",publicationTriggered:false,repositoryPublisherPin:"NOT_READY",readOnly:true,physicalUserDeviceVerified:false,
      source,sourceRun:run,sourceAttempt:1,sourceConclusion:"failure",sourceJob:job,
      execution:{repository:"jeep-jim/OSMINOG-Releases",workflow:".github/workflows/inspect-mouse664-windows-native.yml",branch:"mouse/inspect64-windows-native",sha:head,runId:1,attempt:1},
      readerCommit:"762624b93db92a63140707c9b45e4ae121a760ce",helper:{size:9795,sha256:"337b8bdda5cebb5cb62ef197c454f6c99d573b16bc1b1dca05381fe96f06a27a"},artifact,
      api:{run:{id:run,run_attempt:1,head_sha:source,head_branch:"mouse/windows-parity64",path:".github/workflows/mouse-windows-ui64.yml",event:"push",status:"completed",conclusion:"failure",repository:{full_name:"jeep-jim/OSMINOG"},head_repository:{full_name:"jeep-jim/OSMINOG"}},
        job:{id:job,run_id:run,run_attempt:1,head_sha:source,name:"Mouse64 installed Windows x64 editing tools",labels:["windows-2022"],status:"completed",conclusion:"failure"},
        artifact:{id:artifact.id,name:artifact.name,size_in_bytes:artifact.size,digest:"sha256:"+artifact.sha256,expired:false,workflow_run:{id:run,head_sha:source,head_branch:"mouse/windows-parity64"}}},
      wholeZipVerified:true,allMemberHashesAndCRCVerified:true,selectedTotalBytes,files};
  }
  function emit(v=value()){
    const text=d.canonicalMetadata(v)+"\n",record={name:"diagnostic.json",...id(text),parts:Math.ceil(text.length/4096),encoding:"canonical-ascii-json"},lines=[];
    lines.push("MOUSE64_DIAGNOSTIC_BEGIN "+JSON.stringify(record));
    for(let index=0;index<record.parts;index++)lines.push("MOUSE64_DIAGNOSTIC_PART "+JSON.stringify({name:"diagnostic.json",index,data:text.slice(index*4096,(index+1)*4096)}));
    lines.push("MOUSE64_DIAGNOSTIC_END "+JSON.stringify(record));
    lines.push("MOUSE64_DIAGNOSTIC_MANIFEST "+d.canonicalMetadata(record));
    return lines.join("\n")+"\n";
  }
  const call=log=>adapter(log,d,{runId:1,attempt:1}),good=emit();
  test("Exact full diagnostic profile with original bytes and no acceptance",()=>{const stamped=good.split("\n").filter(Boolean).map(x=>"2026-12-07T19:00:00.1234567Z "+x).join("\r\n")+"\r\n";const r=call(stamped);ok(r.transportVerified&&r.diagnosticOnly&&!r.sourceAccepted&&!r.acceptanceVerified,"scope");ok(!r.wholeDiagnosticJobVerifiedByThisAdapter&&!r.externalDiagnosticArtifactInventoryVerified,"external limits");ok(Object.keys(r.rawFiles).length===3&&r.rawFiles[names[0]].text===value().files[names[0]].text,"raw original");ok(r.originalLog.sha256===id(stamped).sha256,"original log hash");});
  refused("Missing original END",()=>call(good.split("\n").filter(x=>!x.startsWith("MOUSE64_DIAGNOSTIC_END ")).join("\n")),/MANIFEST differs/);
  refused("Duplicate original END",()=>call(good.replace(/(MOUSE64_DIAGNOSTIC_END [^\n]+\n)/,"$1$1")),/duplicate or mismatched original END/);
  refused("Mismatched original MANIFEST",()=>call(good.replace(/MOUSE64_DIAGNOSTIC_MANIFEST (.+)\n/,(_,s)=>{const v=JSON.parse(s);v.parts++;return"MOUSE64_DIAGNOSTIC_MANIFEST "+d.canonicalMetadata(v)+"\n";})),/Invalid full diagnostic record|MANIFEST differs/);
  refused("Missing original MANIFEST",()=>call(good.split("\n").filter(x=>!x.startsWith("MOUSE64_DIAGNOSTIC_MANIFEST ")).join("\n")),/Incomplete diagnostic/);
  refused("Diagnostic refused after complete result",()=>call(good+'MOUSE64_DIAGNOSTIC_REFUSED {"sourceAccepted":false}\n'),/refused diagnostic marker/);
  refused("Original END full fields are mandatory",()=>call(good.replace(/MOUSE64_DIAGNOSTIC_END (.+)\n/,(_,s)=>{const v=JSON.parse(s);delete v.encoding;return"MOUSE64_DIAGNOSTIC_END "+JSON.stringify(v)+"\n";})),/full diagnostic record keys/);
  refused("Wrong immutable failed source binding",()=>{const v=value();v.source="b".repeat(40);call(emit(v));},/source binding/);
  refused("Success cannot replace failed source API",()=>{const v=value();v.api.run.conclusion="success";call(emit(v));},/failed source run API/);
  refused("Raw text is not substituted for byte-identical base64",()=>{const v=value();v.files[names[0]].text+=" ";call(emit(v));},/text\/base64 differ/);
  refused("Raw selected SHA must equal original ZIP member",()=>{const v=value();v.artifact.members[names[0]]={...v.artifact.members[names[0]],sha256:"0".repeat(64)};call(emit(v));},/member binding differs/);
  test("One BOM immediately before exact timestamp preserves original log and payload",()=>{const original=good.split("\n").filter(Boolean).map((x,i)=>(i===1||i===2?"\ufeff":"")+"2026-12-07T19:00:00.1234567Z "+x).join("\n")+"\n";const r=call(original);ok(r.originalLog.sha256===id(original).sha256,"original BOM bytes hashed");ok(r.diagnostic.text===call(good).diagnostic.text,"PART bytes unchanged");});
  refused("BOM directly before marker without timestamp",()=>call("\ufeff"+good),/Unknown, mixed or refused/);
  refused("Two BOMs before timestamp",()=>call("\ufeff\ufeff2026-12-07T19:00:00.1234567Z "+good),/Unknown, mixed or refused/);
  refused("BOM after timestamp before marker",()=>call("2026-12-07T19:00:00.1234567Z \ufeff"+good),/Unknown, mixed or refused/);
  return{schema:1,kind:"mouse64-diagnostic-adapter-controlled-tests",runtime:"functions.exec V8",syntheticOnly:true,nodeExecuted:false,sourceAccepted:false,acceptanceVerified:false,
    tests:results.length,passed:results.filter(x=>x.pass).length,failed:results.filter(x=>!x.pass).length,cases:results};
}

if(typeof module!=='undefined'&&module.exports)module.exports=runMouse64DiagnosticAdapterTests;
