'use strict';

function runMouse65ReviewDecoderTests(create,providedZlib) {
  "use strict";
  const zlib=providedZlib||(typeof require==="function"?require("node:zlib"):undefined);
  const d=create({inflateSync:zlib?.inflateSync}), results=[], sourceNames=["accepted-pin.json","accepted-source.json","source-provenance.json","api-final.json","macosPublished.json","protected-feeds.json","contract-fields.json","review-status.json","source-readback-files.json"];
  const postNames=["accepted-pin.json","accepted-source.json","source-readback-files.json","source-api-final.json","source-review-api.json","source-review-artifact-pin.json","publisher-api-final.json","publisher-archive-pins.json","publication-receipt.json","website-result.json","independent-native-acceptance.json","independent-public-downloads.json","independent-github-readback.json","publication-readback-files.json","public-provenance.json","publication-review-status.json"];
  function check(value,message){if(!value)throw Error(message);}
  function test(name,fn){try{fn();results.push({name,pass:true});}catch(error){results.push({name,pass:false,error:String(error.message||error)});}}
  function refuses(name,fn,expected){test(name,()=>{let error;try{fn();}catch(e){error=e;}check(error,"Accepted malformed input");if(expected)check(expected.test(error.message),"Wrong refusal: "+error.message);});}
  function canonical(v){if(v===null||typeof v!=="object")return JSON.stringify(v).replace(/[\u007f-\uffff]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"));if(Array.isArray(v))return"["+v.map(canonical).join(",")+"]";return"{"+Object.keys(v).sort().map(k=>canonical(k)+":"+canonical(v[k])).join(",")+"}";}
  const textBytes=s=>d.utf8Encode(s), identity=s=>({size:textBytes(s).length,sha256:d.sha256(textBytes(s))});
  function rawRecord(text){return{...identity(text),encoding:"base64",data:d.base64Encode(textBytes(text))};}
  function recordBytes(raw){return{size:raw.length,sha256:d.sha256(raw),encoding:"base64",data:d.base64Encode(raw)};}
  const bind={sha:"a".repeat(40),runId:"47800000000",attempt:"1"};
  function sourceBundle(raw='{"label":"Дом Mouse 👁","safe":true,"value":31.0}\n'){return{schema:1,kind:"source-readback-files",source:bind,files:{"proofs/windows/mouse65-native/summary.json":rawRecord(raw)}};}
  function postBundle(){return{schema:1,kind:"publication-readback-files",source:bind,publisher:"b".repeat(40),publisherRun:47900000000,publisherAttempt:1,files:{
    "review/independent-native-acceptance.json":rawRecord('{"pass":true,"physicalUserDeviceVerified":false}\n'),
    "independent-public-readback/index.html":rawRecord("\ufeff<!doctype html>\n<title>Мышь</title>\n")}};}
  function emit(texts,{crlf=false,timestamps=false}={}){
    let lines=[],manifest={},pins={};
    for(const[name,text]of Object.entries(texts)){
      const id=identity(text),parts=Math.ceil(text.length/4096),meta={...id,parts,encoding:"canonical-ascii-json"};manifest[name]=meta;pins[name]=id;
      lines.push("MOUSE65_REVIEW_BEGIN "+JSON.stringify({name,...meta}));
      for(let index=0;index<parts;index++)lines.push("MOUSE65_REVIEW_PART "+JSON.stringify({name,index,data:text.slice(index*4096,(index+1)*4096)}));
      lines.push("MOUSE65_REVIEW_END "+JSON.stringify({name,...id}));
    }
    lines.push("MOUSE65_REVIEW_MANIFEST "+canonical(manifest));
    pins["result-manifest.json"]=identity(canonical(manifest)+"\n");
    if(timestamps)lines=lines.map(line=>"2026-12-07T18:01:02.1234567Z "+line);
    return{log:lines.join(crlf?"\r\n":"\n")+(crlf?"\r\n":"\n"),pins,names:Object.keys(texts)};
  }
  function decode(packet,override={}){return d.decodeMouse65ReviewLog(packet.log,{expectedNames:packet.names,expectedFileIdentities:packet.pins,...override});}
  function single(text='{"a":1,"b":"'+("x".repeat(5000))+'","z":31.0}\n'){return emit({"sample.json":text});}
  function rewrite(packet,fn){const lines=packet.log.trimEnd().split("\n");return{...packet,log:fn(lines).join("\n")+"\n"};}
  function mutateFrame(packet,type,fn,occurrence=0){let n=0;return rewrite(packet,lines=>lines.map(line=>{const prefix="MOUSE65_REVIEW_"+type+" ";if(!line.startsWith(prefix)||n++!==occurrence)return line;const value=JSON.parse(line.slice(prefix.length));const changed=fn(value);return prefix+JSON.stringify(changed===undefined?value:changed);}));}
  function bundlePacket(bundle){return emit({"source-readback-files.json":canonical(bundle)+"\n"});}
  const p=single();
  test("SHA256 byte known vectors",()=>{check(d.sha256(new Uint8Array(0))==="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855","empty");check(d.sha256(textBytes("abc"))==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","abc");check(d.sha256(Uint8Array.from({length:256},(_,i)=>i))==="40aff2e9d2d8922e47afd4648e6967497158785fbd1da870e7110266bf944880","bytes");});
  test("Canonical base64 known vectors",()=>{for(const[s,b]of[["",""],["f","Zg=="],["fo","Zm8="],["foo","Zm9v"],["foob","Zm9vYg=="],["fooba","Zm9vYmE="],["foobar","Zm9vYmFy"]]){check(d.base64Encode(textBytes(s))===b,"encode");check(d.utf8Decode(d.base64Decode(b))===s,"decode");}});
  test("UTF8 exact nonASCII and supplementary roundtrip",()=>{const s="Дом Mouse 👁 \u0000 \u007f \u0080 \u07ff \u0800 \ud7ff \ue000 \uffff \udbff\udfff";check(d.utf8Decode(textBytes(s))===s,"roundtrip");});
  test("Source9 closed files timestamped CRLF + original raw bytes",()=>{const texts=Object.fromEntries(sourceNames.map(n=>[n,n==="source-readback-files.json"?canonical(sourceBundle())+"\n":'{"note":"MOUSE65_REVIEW_END is data","value":31.0,"z":1e-07}\n']));const packet=emit(texts,{crlf:true,timestamps:true});packet.log="2026-12-07T18:00:00Z Setup ordinary log\r\n2026-12-07T18:00:01Z MOUSE65_REVIEW_STAGE verified\r\n"+packet.log+"2026-12-07T18:02:00Z Upload artifact\r\n";const r=decode(packet);check(Object.keys(r.files).length===9&&r.externalArtifactMembersVerified&&r.transportVerified&&!r.acceptanceVerified,"transport scope");check(r.rawBundles["source-readback-files.json"].files["proofs/windows/mouse65-native/summary.json"].text.includes("Дом Mouse 👁"),"raw text");check(r.files["accepted-pin.json"].text.includes("31.0"),"float original");});
  test("Postpublication16 closed files and UTF8 HTML BOM preserved",()=>{const texts=Object.fromEntries(postNames.map(n=>[n,canonical(n==="source-readback-files.json"?sourceBundle():n==="publication-readback-files.json"?postBundle():{})+"\n"]));const r=decode(emit(texts));check(Object.keys(r.files).length===16,"16");check(r.rawBundles["publication-readback-files.json"].files["independent-public-readback/index.html"].text.startsWith("\ufeff"),"BOM original");});
  test("4096 split, manifest canonical artifact exact",()=>{const r=decode(p);check(r.files["sample.json"].parts===2&&r.files["sample.json"].text.includes('"z":31.0'),"parts");check(r.manifestFile.sha256===p.pins["result-manifest.json"].sha256,"manifest");});
  test("Unsafe integer remains lossless instead of rounding",()=>{const r=decode(single('{"large":9007199254740993,"negative":-9007199254740993}\n'));check(d.isLosslessInteger(r.files["sample.json"].value.large)&&r.files["sample.json"].value.large.lexeme==="9007199254740993","large exact");});
  test("Python scalar key sorting and ensure_ascii escapes",()=>{decode(single('{"\\ue000":1,"\\ud83d\\ude00":2}\n'));});
  test("JSON __proto__ is an own data key without prototype mutation",()=>{const v=d.parseStrictJson('{"__proto__":{"polluted":true}}').value;check(Object.getPrototypeOf(v)===null&&Object.prototype.polluted===undefined&&v.__proto__.polluted===true,"prototype");});
  refuses("Explicit expected names mandatory",()=>d.decodeMouse65ReviewLog(p.log,{}),/expected file list/);
  refuses("Duplicate expected name",()=>decode(p,{expectedNames:["sample.json","sample.json"]}),/expected file list/);
  refuses("Unexpected external member",()=>decode(p,{expectedFileIdentities:{...p.pins,"extra.json":p.pins["sample.json"]}}),/external artifact/);
  refuses("Wrong external file hash",()=>decode(p,{expectedFileIdentities:{...p.pins,"sample.json":{...p.pins["sample.json"],sha256:"0".repeat(64)}}}),/External artifact member/);
  refuses("Wrong external manifest hash",()=>decode(p,{expectedFileIdentities:{...p.pins,"result-manifest.json":{...p.pins["result-manifest.json"],sha256:"0".repeat(64)}}}),/External result manifest/);
  refuses("Duplicate BEGIN",()=>decode(rewrite(p,x=>[x[0],...x])),/Nested/);
  refuses("Duplicate PART",()=>decode(rewrite(p,x=>[...x.slice(0,2),x[1],...x.slice(2)])),/duplicate PART/);
  refuses("PART wrong index",()=>decode(mutateFrame(p,"PART",v=>{v.index=1;})),/PART index/);
  refuses("PART wrong name",()=>decode(mutateFrame(p,"PART",v=>{v.name="other.json";})),/matching BEGIN/);
  refuses("PART removed",()=>decode(rewrite(p,x=>x.filter((_,i)=>i!==1))),/PART index/);
  refuses("PART order swapped",()=>decode(rewrite(p,x=>[x[0],x[2],x[1],...x.slice(3)])),/PART index/);
  refuses("PART size enlarged",()=>decode(mutateFrame(p,"PART",v=>{v.data+="x";})),/PART size/);
  refuses("Substituted same-size PART contents",()=>decode(mutateFrame(p,"PART",v=>{v.data=v.data.replace('"a":1','"a":2');})),/SHA256 differs/);
  refuses("BEGIN wrong part count",()=>decode(mutateFrame(p,"BEGIN",v=>{v.parts++;})),/BEGIN parts/);
  refuses("BEGIN wrong encoding",()=>decode(mutateFrame(p,"BEGIN",v=>{v.encoding="utf-8";})),/BEGIN parts/);
  refuses("BEGIN extra key",()=>decode(mutateFrame(p,"BEGIN",v=>{v.extra=true;})),/BEGIN keys/);
  refuses("BEGIN boolean size",()=>decode(mutateFrame(p,"BEGIN",v=>{v.size=true;})),/BEGIN identity/);
  refuses("BEGIN noninteger lexical number",()=>decode({...p,log:p.log.replace('"parts":2','"parts":2.0')}),/canonical integers/);
  refuses("BEGIN duplicate name key",()=>decode({...p,log:p.log.replace('{"name":"sample.json"','{"name":"sample.json","name":"sample.json"')}),/Duplicate JSON key/);
  refuses("END wrong digest",()=>decode(mutateFrame(p,"END",v=>{v.sha256="0".repeat(64);})),/END differs/);
  refuses("END missing",()=>decode(rewrite(p,x=>x.filter(l=>!l.startsWith("MOUSE65_REVIEW_END")))),/Manifest before/);
  refuses("Manifest missing",()=>decode(rewrite(p,x=>x.slice(0,-1))),/Incomplete/);
  refuses("Manifest duplicate",()=>decode(rewrite(p,x=>x.concat(x[x.length-1]))),/after final manifest/);
  refuses("Manifest mismatched member",()=>decode(mutateFrame(p,"MANIFEST",v=>{v["sample.json"].size++;})),/Manifest member/);
  refuses("Manifest extra file",()=>decode(mutateFrame(p,"MANIFEST",v=>{v["extra.json"]=v["sample.json"];})),/keys are not sorted|MANIFEST keys/);
  refuses("File BEGIN after manifest",()=>decode(rewrite(p,x=>x.concat(x[0]))),/after final manifest/);
  refuses("Missing final protocol newline",()=>decode({...p,log:p.log.slice(0,-1)}),/Unterminated protocol/);
  refuses("Truncated terminal PART text",()=>decode({...p,log:p.log.slice(0,300)}),/Unterminated protocol/);
  refuses("Unknown review marker",()=>decode({...p,log:"MOUSE65_REVIEW_UNKNOWN {}\n"+p.log}),/Unknown/);
  refuses("Indented hidden protocol marker",()=>decode({...p,log:" MOUSE65_REVIEW_BEGIN {}\n"+p.log}),/malformed/);
  refuses("Source refusal marker after complete output",()=>decode({...p,log:p.log+'MOUSE65_REVIEW_REFUSED {"pass":false}\n'}),/refused marker/);
  refuses("Publication refusal marker",()=>decode({...p,log:'MOUSE65_PUBLICATION_REVIEW_REFUSED {"pass":false}\n'+p.log}),/refused marker/);
  refuses("Telemetry inside output block",()=>decode(rewrite(p,x=>[x[0],"MOUSE65_REVIEW_STAGE forged",...x.slice(1)])),/Telemetry interleaves/);
  refuses("Ordinary line inside contiguous frame block",()=>decode(rewrite(p,x=>[x[0],"Unexpected output",...x.slice(1)])),/Noncontiguous/);
  refuses("Output byte bound cannot increase",()=>decode(p,{maxOutputBytes:16*1024*1024+1}),/only narrow/);
  refuses("Narrow output bound enforced",()=>decode(p,{maxOutputBytes:100}),/BEGIN parts|output bound/);
  refuses("Wrong injected SHA callback",()=>decode(p,{sha256:()=>"0".repeat(64)}),/known-vector/);
  refuses("Outer payload duplicate key rehashed",()=>decode(single('{"a":1,"a":2}\n')),/Duplicate JSON key/);
  refuses("Raw escaped duplicate key",()=>decode(bundlePacket(sourceBundle('{"a":1,"\\u0061":2}\n'))),/Duplicate JSON key/);
  refuses("NaN token rehashed",()=>decode(single('{"a":NaN}\n')),/nonfinite/);
  refuses("Infinity token rehashed",()=>decode(single('{"a":Infinity}\n')),/nonfinite/);
  refuses("Overflow exponent rehashed",()=>decode(single('{"a":1e999}\n')),/Nonfinite/);
  refuses("Underflow exponent rehashed",()=>decode(single('{"a":1e-999}\n')),/underflows/);
  refuses("Unsorted outer JSON keys",()=>decode(single('{"b":1,"a":2}\n')),/keys are not sorted/);
  refuses("Noncompact outer JSON whitespace",()=>decode(single('{"a": 1}\n')),/Invalid|noncompact/);
  refuses("Outer literal Unicode",()=>decode(single('{"a":"Дом"}\n')),/ASCII/);
  refuses("Outer unnecessary ASCII escape",()=>decode(single('{"a":"\\u0061"}\n')),/Noncanonical JSON string/);
  refuses("Uppercase canonical Unicode hex",()=>decode(single('{"a":"\\u00E9"}\n')),/Noncanonical JSON string/);
  refuses("Unpaired JSON high surrogate",()=>decode(single('{"a":"\\ud800"}\n')),/surrogate/);
  refuses("Extra outer trailing newline",()=>decode(single('{"a":1}\n\n')),/Trailing/);
  refuses("Missing outer trailing newline",()=>decode(single('{"a":1}')),/trailing LF/);
  refuses("Raw record wrong hash",()=>{const b=sourceBundle();b.files[Object.keys(b.files)[0]].sha256="0".repeat(64);decode(bundlePacket(b));},/Raw member SHA/);
  refuses("Raw record wrong size",()=>{const b=sourceBundle();b.files[Object.keys(b.files)[0]].size++;decode(bundlePacket(b));},/decoded size/);
  refuses("Raw base64 whitespace",()=>{const b=sourceBundle();b.files[Object.keys(b.files)[0]].data+="\n";decode(bundlePacket(b));},/base64/);
  refuses("Raw base64 nonzero padding bits",()=>d.base64Decode("Zh=="),/pad bits/);
  refuses("Raw base64 nonzero single padding bits",()=>d.base64Decode("Zm9="),/pad bits/);
  refuses("Raw base64 URL-safe alias",()=>d.base64Decode("_w=="),/base64/);
  refuses("Raw base64 extra padding",()=>d.base64Decode("Zg===="),/base64/);
  refuses("Raw base64 misplaced padding",()=>d.base64Decode("Z=g="),/base64/);
  refuses("Raw UTF8 overlong encoding with matching hash",()=>{const b=sourceBundle();b.files[Object.keys(b.files)[0]]=recordBytes(Uint8Array.of(0xc0,0xaf));decode(bundlePacket(b));},/UTF-8/);
  refuses("Raw UTF8 truncated scalar with matching hash",()=>{const b=sourceBundle();b.files[Object.keys(b.files)[0]]=recordBytes(Uint8Array.of(0xf0,0x9f,0x98));decode(bundlePacket(b));},/UTF-8/);
  refuses("Raw UTF8 surrogate",()=>d.utf8Decode(Uint8Array.of(0xed,0xa0,0x80)),/UTF-8 scalar/);
  refuses("Raw UTF8 out of range",()=>d.utf8Decode(Uint8Array.of(0xf4,0x90,0x80,0x80)),/UTF-8 scalar/);
  refuses("Raw JSON BOM is not stripped",()=>decode(bundlePacket(sourceBundle('\ufeff{"a":1}\n'))),/JSON token/);
  refuses("Raw JSON nonfinite",()=>decode(bundlePacket(sourceBundle('{"a":1e999}\n'))),/Nonfinite/);
  refuses("Raw unsafe relative path",()=>{const b=sourceBundle();b.files["../summary.json"]=b.files[Object.keys(b.files)[0]];decode(bundlePacket(b));},/Unsafe raw/);
  refuses("Raw backslash path",()=>{const b=sourceBundle();b.files["proofs\\summary.json"]=b.files[Object.keys(b.files)[0]];decode(bundlePacket(b));},/Unsafe raw/);
  refuses("Raw file unknown encoding",()=>{const b=sourceBundle();b.files[Object.keys(b.files)[0]].encoding="base64url";decode(bundlePacket(b));},/base64 raw file/);
  // Original Python zlib.compress(raw,9) bytes, including the exact LF.
  const compressedText='{"message":"Мышь","number":9007199254740993,"data":"'+"x".repeat(1024)+'"}\n';
  const packed={encoding:"zlib+base64",size:1083,sha256:"db0f10a9926365c7f41055e9f6d7bdd3e24ffd252084ea6d0a880e83d6ddc9d8",
    data:"eNqrVspNLS5OTE9VslK6MOdi98WOiz1KOkp5pblJqUVKVpYGBuaGlpZGpibmJgaWlsY6SimJJYlAtRWjYBSMghELlGq5AH5h80A="};
  const rawPacket=(record=packed)=>bundlePacket({...sourceBundle(),files:{"original.json":record}});
  const rejected=(name,fields,pattern)=>refuses(name,()=>decode(rawPacket({...packed,...fields})),pattern);
  refuses("Missing inflater never treats compressed data as plain bytes",()=>create().decodeRawRecord(packed,"original.json"),/inflater required/);
  rejected("Empty packed value rejected",{data:""},/base64/);
  rejected("Compressed whitespace alias rejected",{data:packed.data+"\r\n"},/base64/);
  rejected("Compressed noncanonical padding rejected",{data:packed.data.slice(0,-2)+"B="},/pad bits/);
  rejected("Sub-threshold packed original rejected",{size:1023},/undersized/);
  rejected("Non-shrinking packed record rejected",{data:d.base64Encode(new Uint8Array(1083))},/Non-beneficial/);
  rejected("Declared expansion exceeds original per-file maximum",{size:16777217},/identity/);
  function partPacket(publication,paths){
    const b=publication?postBundle():sourceBundle();
    b.files=Object.fromEntries(paths.map(path=>[path,{...packed,size:8388609}]));
    return emit({[b.kind+".json"]:canonical(b)+"\n"});
  }
  for(const [name,post,paths]of [
    ["primary",false,["proofs/windows/a.json","proofs/windows/upload/b.json"]],
    ["modern",false,["proofs/windows-modern/a.json","proofs/windows-modern/b.json"]],
    ["common source",false,["proofs/windows-alt/a.json","fresh-windows/b.json"]],
    ["fresh",true,["fresh-windows/a.json","fresh-windows/b.json"]],
    ["common post",true,["proofs/fresh-windows/a.json","proofs/windows/b.json"]]
  ])refuses("Declared "+name+" partition over 16MiB rejected before inflate",()=>decode(partPacket(post,paths)),/partition exceeds bound/);
  if(zlib){
    test("Python RFC1950 original and unsafe integer survive the full transport",()=>{
      const transport=decode(rawPacket()),file=transport.rawBundles["source-readback-files.json"].files["original.json"];
      check(file.text===compressedText&&file.size===packed.size&&file.sha256===packed.sha256,"original bytes differ");
      check(file.value.number.lexeme==="9007199254740993"&&transport.transportVerified&&!transport.acceptanceVerified,"number or scope");
    });
    const body=d.base64Decode(packed.data),extra=tail=>d.base64Encode(Uint8Array.of(...body,...tail));
    rejected("Trailing zero refused",{data:extra([0])},/unconsumed/);
    rejected("Second complete stream refused",{data:extra(body)},/unconsumed/);
    rejected("Truncated checksum refused",{data:d.base64Encode(body.slice(0,-1))});
    rejected("Empty decoded stream refused",{data:d.base64Encode(zlib.deflateSync(new Uint8Array(0),{level:9}))},/decoded size/);
    rejected("Compressed original cannot exceed declared output",{size:1024},/larger|length|buffer/i);
    rejected("Compressed original cannot fall short",{size:1084},/decoded size/);
    rejected("Compressed payload with incorrect original SHA refused",{sha256:"0".repeat(64)},/Raw member SHA/);
    function pack(text){return{...identity(text),encoding:"zlib+base64",data:d.base64Encode(zlib.deflateSync(textBytes(text),{level:9}))};}
    test("Threshold 1024 accepted with capped inflater",()=>{
      const record=pack("{}"+" ".repeat(1022));
      let called=0;const bounded=create({inflateSync:(raw,options)=>{
        check(options.info===true&&options.maxOutputLength===1024,"incorrect output bound");called++;return zlib.inflateSync(raw,options);
      }});
      check(bounded.decodeRawRecord(record,"x.json").length===1024&&called===1,"threshold");
    });
    rejected("Compressed duplicate-key JSON rejected after exact digest",pack('{"a":1,"a":2}'+" ".repeat(1024)),/Duplicate JSON key/);
    test("One complete compressed source with two machines and common originals over 16MiB aggregate",()=>{
      const record=pack("{}"+" ".repeat(1048574)),b=sourceBundle();b.files={};
      for(let i=0;i<17;i++)b.files[(i<8?"proofs/windows/":i<16?"proofs/windows-modern/":"common/")+i+".json"]=record;
      const transport=decode(bundlePacket(b)),bundle=transport.rawBundles["source-readback-files.json"];
      check(bundle.totalBytes===17*1048576&&Object.keys(bundle.files).length===17&&transport.totalBytes<16777216,"bounded partitions");
    });
  }
  refuses("Raw bundle extra keys",()=>{const b=sourceBundle();b.extra=true;decode(bundlePacket(b));},/raw bundle keys/);
  refuses("Raw bundle boolean schema",()=>{const b=sourceBundle();b.schema=true;decode(bundlePacket(b));},/schema/);
  refuses("Raw binding wrong SHA type",()=>{const b=sourceBundle();b.source={...bind,sha:[bind.sha]};decode(bundlePacket(b));},/source binding/);
  refuses("JSON depth bound",()=>d.parseStrictJson("[".repeat(130)+"0"+"]".repeat(130)),/structural bound/);
  refuses("Unknown decoder option refuses a misspelled identity binding",()=>decode(p,{expectedFileIdentity:{}}),/Unknown decoder option/);
  test("One BOM before exact GitHub timestamps preserves original log and PART bytes",()=>{const raw=p.log.split("\n").filter(Boolean).map((line,index)=>(index===1||index===2?"\ufeff":"")+"2026-12-07T18:01:02.1234567Z "+line).join("\r\n")+"\r\n";const r=decode({...p,log:raw});check(r.log.sha256===identity(raw).sha256&&r.log.size===identity(raw).size,"original BOM log bytes");check(r.files["sample.json"].text===decode(p).files["sample.json"].text,"PART bytes unchanged");check(r.externalArtifactMembersVerified&&!r.acceptanceVerified,"unchanged evidence scope");});
  refuses("BOM before marker without GitHub timestamp",()=>decode({...p,log:"\ufeff"+p.log}),/Unknown or malformed/);
  refuses("Two BOMs before exact GitHub timestamp",()=>decode({...p,log:"\ufeff\ufeff2026-12-07T18:01:02.1234567Z "+p.log}),/Unknown or malformed/);
  refuses("BOM after GitHub timestamp before marker",()=>decode({...p,log:"2026-12-07T18:01:02.1234567Z \ufeff"+p.log}),/Unknown or malformed/);
  const failed=results.filter(x=>!x.pass);
  return {schema:1,kind:"mouse65-review-decoder-controlled-tests",runtime:zlib?"Node built-in zlib; no native app execution":"V8; no Node zlib execution",syntheticOnly:true,
    acceptanceVerified:false,tests:results.length,passed:results.length-failed.length,failed:failed.length,cases:results};
}

if (typeof module !== 'undefined' && module.exports) module.exports = runMouse65ReviewDecoderTests;
