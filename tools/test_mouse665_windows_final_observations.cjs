'use strict';
// File-observation controls only. Actual fetched Q file responses; no invented
// run/job/artifact IDs, transport acceptance or whole acceptance graph.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const root=path.resolve(process.argv[2]||path.join(__dirname,'..'));
const read=name=>fs.readFileSync(path.join(root,name),'utf8');
const create=require(path.join(root,'tools/mouse665-windows-final-audit.cjs')).createMouse65WindowsFinalAudit;
const decoderSource=read('tools/mouse665-review-transport.cjs'),contractText=read('tools/mouse665-windows-final-report-contract.json');
const api=create({decoderSource,contractText}),c=JSON.parse(contractText),rows=[];
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const blob=bytes=>crypto.createHash('sha1').update(Buffer.concat([Buffer.from('blob '+bytes.length+'\0'),bytes])).digest('hex');
const identity=text=>({size:Buffer.byteLength(text),sha256:sha(Buffer.from(text))});
const check=(ok,message)=>{if(!ok)throw Error(message);};
const same=(a,b)=>check(JSON.stringify(a)===JSON.stringify(b),'values differ');
const refuse=(fn,pattern)=>{let error;try{fn();}catch(e){error=e;}check(error&&pattern.test(String(error.message)),'Expected '+pattern+', got '+String(error?.message));};
const test=(name,fn)=>{try{fn();rows.push({name,pass:true});}catch(error){rows.push({name,pass:false,error:String(error.stack||error)});}};
const directory='docs/desktop/evidence/mouse665-windows-final-observation-inputs/';
const paths={workflow:'.github/workflows/review-mouse665-windows-publication.yml',helper:'tools/mouse665-windows-publication-review.py'};
const response=field=>read(directory+'publication-'+field+'.fetch-file.json');
const descriptor=field=>({format:'github_fetch_file.structuredContent',response:response(field)});
const target=field=>({path:paths[field],sha:field==='helper'?c.authorities.publicationReviewer.sha256:sha(Buffer.from(read(paths[field]))),
  blob:c.transport.externalFileObservations.frozenGitBlobs[field==='helper'?'publicationHelper':'publicationWorkflow']});
function observe(field,value=descriptor(field),changes={}){
 const t=target(field),bind={sha:c.authorities.frozenPublicationReviewerCommit,...changes};
 return api.preflight.reviewFileObservation(value,t.path,t.sha,t.blob,'publication',bind,field,null,'file control');
}
const changed=(field,fn)=>{const value=descriptor(field),result=JSON.parse(value.response);fn(result);value.response=JSON.stringify(result);return value;};
for(const field of ['workflow','helper']){
 test('Actual fetched '+field+' binds frozen bytes, Git blob, commit/path and honest provenance',()=>{
  const text=response(field),result=JSON.parse(text),raw=Buffer.from(result.content.replace(/\s/g,''),'base64'),t=target(field),value=observe(field);
  check(blob(raw)===result.sha&&result.sha===t.blob,'actual Git blob equality');
  check(raw.equals(Buffer.from(read(t.path))),'actual frozen dependency bytes');
  same(value.value,{path:t.path,blob:t.blob,size:raw.length,sha256:sha(raw)});
  check(value.observation.originalContentsRestBody===false,'connector mislabeled as REST');
  same(value.observation.responseIdentity,identity(text));same(value.observation.result,result);
 });
}
test('Outer descriptor and original connector text have separate byte identities',()=>{
 const value=descriptor('helper'),text=JSON.stringify(value),ledger={};
 same(api.preflight.externalText(text,'file',ledger),value);
 same(ledger['file.json'],identity(text));same(ledger['file.connector.json'],identity(value.response));
 const repeated={};api.preflight.externalText(text,'file',repeated);same(repeated,ledger);
});
test('Wrong actual execution commit rejected',()=>refuse(()=>observe('helper',descriptor('helper'),{sha:'0'.repeat(40)}),/commit\/path\/blob/));
test('Wrong committed path rejected',()=>refuse(()=>observe('helper',changed('helper',r=>r.display_url=r.display_url.replace('/tools/','/other/'))),/commit\/path\/blob/));
test('Wrong Git blob with unchanged valid content rejected',()=>refuse(()=>observe('helper',changed('helper',r=>r.sha='0'.repeat(40))),/commit\/path\/blob/));
test('Wrong encoding rejected',()=>refuse(()=>observe('helper',changed('helper',r=>r.encoding='utf-8')),/commit\/path\/blob/));
test('Decoded-file wrapper cannot masquerade as original REST response',()=>{
 const r=JSON.parse(response('helper'));refuse(()=>observe('helper',r),/exact contents API/);
});
test('Added constructed REST fields rejected in connector response',()=>refuse(()=>observe('helper',changed('helper',r=>Object.assign(r,{type:'file',path:paths.helper,size:37832}))),/keys/));
test('Wrong frozen helper bytes rejected despite preserved metadata',()=>refuse(()=>observe('helper',changed('helper',r=>r.content=Buffer.from('altered').toString('base64'))),/frozen connector bytes/));
test('Invalid Base64 rejected',()=>refuse(()=>observe('helper',changed('helper',r=>r.content='!invalid!')),/[Bb]ase64/));
test('Invalid UTF8 bytes rejected before frozen hash check',()=>refuse(()=>observe('helper',changed('helper',r=>r.content=Buffer.from([255]).toString('base64'))),/UTF.?8/));
test('Duplicate connector JSON key rejected',()=>{
 const v=descriptor('helper');v.response=v.response.replace('{"content":','{"encoding":"base64","content":');
 refuse(()=>observe('helper',v),/[Dd]uplicate/);
});
test('Connector alternative cannot replace source-review original Q record',()=>{
 const t=target('helper');refuse(()=>api.preflight.reviewFileObservation(descriptor('helper'),t.path,t.sha,t.blob,'source',
  {sha:c.authorities.frozenPublicationReviewerCommit},'helper',null,'source control'),/publication-review files only/);
});
test('Q record reference requires actual verified publication transport context',()=>{
 refuse(()=>api.preflight.reviewFileObservation({format:'publication-transport-record',file:'source-review-api.json',field:'helper'},
  c.authorities.sourceReviewer.path,c.authorities.sourceReviewer.sha256,c.transport.externalFileObservations.frozenGitBlobs.sourceHelper,
  'source',{sha:c.authorities.frozenReviewerCommit},'helper',null,'source control'),/original publication transport reference required/);
});
test('Q record cannot refer to another transport file or field',()=>{
 for(const value of [{format:'publication-transport-record',file:'other.json',field:'helper'},
                    {format:'publication-transport-record',file:'source-review-api.json',field:'workflow'}]){
  refuse(()=>api.preflight.reviewFileObservation(value,c.authorities.sourceReviewer.path,c.authorities.sourceReviewer.sha256,
   c.transport.externalFileObservations.frozenGitBlobs.sourceHelper,'source',{sha:c.authorities.frozenReviewerCommit},
   'helper',null,'source control'),/original publication transport reference required/);
 }
});
test('Empty evidence still cannot generate an accepted final report',()=>{
 const result=api.assemble({});check(result.state==='PENDING_EVIDENCE'&&result.pass===false&&result.finalReportGenerated===false,'fabricated acceptance');
});
const report={schema:1,scope:'Actual frozen Q file observations and narrowly scoped refusal controls only; no native/source/publication acceptance graph.',
 runtime:process.version,pass:rows.every(r=>r.pass),total:rows.length,passed:rows.filter(r=>r.pass).length,failed:rows.filter(r=>!r.pass).length,tests:rows,
 fileInputs:[directory+'publication-workflow.fetch-file.json',directory+'publication-helper.fetch-file.json',
  'tools/mouse665-windows-final-audit.cjs','tools/mouse665-windows-final-report-contract.json',
  'tools/test_mouse665_windows_final_observations.cjs'].map(name=>({path:name,...identity(read(name))}))};
process.stdout.write(JSON.stringify(report,null,2)+'\n');
if(!report.pass)process.exitCode=1;
