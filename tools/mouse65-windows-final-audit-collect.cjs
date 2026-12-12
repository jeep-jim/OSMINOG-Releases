'use strict';
// I/O only: the unchanged frozen assembler owns every acceptance decision.
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process'),crypto=require('node:crypto');
const REPO='jeep-jim/OSMINOG-Releases',BRANCH='mouse/read-only-windows65-final-audit';
const WORKFLOW='.github/workflows/mouse65-windows-final-audit-collect.yml';
const SPEC='tools/mouse65-windows-final-audit-collect.json';
const AUDIT='1b844b3af2497b981ec85864954d48e963f72c10',EMITTER='4691c396d7abc74b9ee35ab16c8f337509dc9376';
const FILES={
  assembler:{name:'tools/mouse665-windows-final-audit.cjs',size:64407,blob:'90079e179716389ecec5537d836baf4c6bf9960d'},
  decoder:{name:'tools/mouse665-review-transport.cjs',size:25799,blob:'86abbebbc412d07e00d22e9114f6021c7bee8838'},
  contract:{name:'tools/mouse665-windows-final-report-contract.json',size:37262,blob:'9679c071ccd67ecbafcfd89213d2abd37391e5b2'}
};
function need(ok,message){if(!ok)throw Error('Read-only final audit transport: '+message);}
function hash(raw){return crypto.createHash('sha256').update(raw).digest('hex');}
function identity(raw){return{size:raw.length,sha256:hash(raw)};}
function git(root,...args){return cp.execFileSync('git',['-C',root,...args],{encoding:'utf8',timeout:90000}).trim();}
function immutable(root,sha){
  need(git(root,'rev-parse','HEAD')===sha,'checkout commit differs');
  need(git(root,'status','--porcelain','--untracked-files=no')==='','tracked checkout changed');
}
function ordinary(file,limit){
  const stat=fs.lstatSync(file);need(stat.isFile()&&!stat.isSymbolicLink()&&stat.size<=limit,'bounded ordinary input required');
  const raw=fs.readFileSync(file);need(raw.length===stat.size,'input size changed');return raw;
}
function pinned(root,pin){
  const raw=ordinary(path.join(root,pin.name),pin.size);
  need(raw.length===pin.size&&crypto.createHash('sha1').update(Buffer.from('blob '+raw.length+'\0')).update(raw).digest('hex')===pin.blob,
       'frozen implementation bytes differ: '+pin.name);return raw.toString('ascii');
}
function keys(value,names,label){
  need(value&&typeof value==='object'&&!Array.isArray(value)&&Object.keys(value).sort().join('\0')===[...names].sort().join('\0'),label+' keys differ');
}
function operation(root){
  const sha=process.env.GITHUB_SHA||'',run=process.env.GITHUB_RUN_ID||'',attempt=process.env.GITHUB_RUN_ATTEMPT||'';
  need(process.env.GITHUB_REPOSITORY===REPO&&process.env.GITHUB_REF==='refs/heads/'+BRANCH
    &&process.env.GITHUB_WORKFLOW_REF===REPO+'/'+WORKFLOW+'@refs/heads/'+BRANCH&&process.env.GITHUB_EVENT_NAME==='push',
    'unexpected operator execution');
  need(/^[a-f0-9]{40}$/.test(sha)&&/^[1-9][0-9]*$/.test(run)&&/^[1-9][0-9]*$/.test(attempt),'exact operator identity required');
  const runId=Number(run),attemptId=Number(attempt);
  need(Number.isSafeInteger(runId)&&runId>0&&Number.isSafeInteger(attemptId)&&attemptId>0,'safe operator identity required');
  immutable(root,sha);return{repository:REPO,workflow:WORKFLOW,branch:BRANCH,sha,runId,attempt:attemptId};
}
function reportBlocks(final,d){
  const width=16*1024*1024;
  // Three native installation reports plus the catalog and archive inventories.
  // Each block and the complete encoded log still have independent 16 MiB bounds.
  need(final.length>0&&final.length<=5*width,'exact report outside bounded transport');
  const blocks=[];
  for(let start=0;start<final.length;start+=width){
    const raw=final.subarray(start,start+width);
    const coded=raw.length>=1024?require('node:zlib').deflateSync(raw,{level:9}):raw;
    const compressed=coded.length<raw.length;
    const block={...identity(raw),encoding:compressed?'zlib+base64':'base64',
      data:(compressed?coded:raw).toString('base64')};
    need(Buffer.from(d.decodeRawRecord(block,'report block '+blocks.length)).equals(raw),'report block differs from original');
    blocks.push(block);
  }
  return blocks;
}
function main(){
  need(process.argv.length===6,'expected operator root, frozen audit, frozen emitter and fresh result paths');
  const [root,auditTree,emitterTree,output]=process.argv.slice(2).map(x=>path.resolve(x));
  const execution=operation(root);immutable(auditTree,AUDIT);immutable(emitterTree,EMITTER);
  const builder=pinned(auditTree,FILES.assembler),decoderSource=pinned(auditTree,FILES.decoder),contractText=pinned(auditTree,FILES.contract);
  const create=new Function(builder+'\nreturn createMouse65WindowsFinalAudit;')();
  const inflateSync=require('node:zlib').inflateSync;
  const assembler=create({decoderSource,contractText,inflateSync});
  const d=new Function(decoderSource+'\nreturn createMouse65ReviewDecoder;')()({inflateSync});
  const contract=d.parseStrictJson(contractText).value;
  const spec=d.parseStrictJson(d.utf8Decode(ordinary(path.join(root,SPEC),16384))).value;
  keys(spec,['schema','sourceReview','publicationReview'],'spec');need(spec.schema===1,'spec schema');
  for(const kind of ['sourceReview','publicationReview']){
    const value=spec[kind];keys(value,['sha','run','attempt','job'],kind);
    need(/^[a-f0-9]{40}$/.test(value.sha)&&['run','attempt','job'].every(k=>Number.isSafeInteger(value[k])&&value[k]>0),
         'actual completed review identifiers required');
  }
  need(!fs.existsSync(output),'fresh result directory required');fs.mkdirSync(output,{recursive:true});
  const env={...process.env,NO_COLOR:'1',GH_PAGER:'cat',PAGER:'cat'};delete env.GH_DEBUG;delete env.GH_FORCE_TTY;
  const requests=[];
  function get(endpoint,file,maximum){
    need(endpoint.startsWith('repos/'+REPO+'/'),'fixed release repository GET required');
    fs.mkdirSync(path.dirname(file),{recursive:true});
    const startedAt=new Date().toISOString();
    const opts={env,encoding:null,timeout:180000,maxBuffer:maximum};
    let result=cp.spawnSync('gh',['api','--method','GET',endpoint],opts);
    if((result.error||result.status!==0)&&/^actions\/jobs\/[1-9][0-9]*\/logs$/.test(endpoint.slice(('repos/'+REPO+'/').length))){
      // Retry the same job log via HTTPS. Never attach the API credential to a redirect.
      const download=String.raw`
import os,sys,urllib.request,urllib.error,urllib.parse
class SecureRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if urllib.parse.urlsplit(newurl).scheme!='https':
            raise ValueError('non-HTTPS redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
try:
    req=urllib.request.Request('https://api.github.com/'+sys.argv[1],headers={'User-Agent':'Mouse-Windows-audit'})
    req.add_unredirected_header('Authorization','Bearer '+os.environ['GH_TOKEN'])
    limit=int(sys.argv[2])
    with urllib.request.build_opener(SecureRedirect()).open(req, timeout=120) as response:
        raw=response.read(limit+1)
        if response.status != 200 or not (0 < len(raw) <= limit): raise ValueError('invalid log response')
        sys.stdout.buffer.write(raw)
except urllib.error.HTTPError as err:
    print('HTTP',err.code,file=sys.stderr)
    sys.exit(1)
except Exception as err:
    print(type(err).__name__,file=sys.stderr)
    sys.exit(1)
`;
      result=cp.spawnSync('python3',['-B','-c',download,endpoint,String(maximum)],opts);
      if(result.error||result.status!==0){
        const status=/^HTTP [0-9]{3}$/.exec((result.stderr||'').toString().trim());
        throw Error('Job log read failed for '+endpoint+': '+(status?status[0]:'no complete response'));
      }
    }
    // stdout is the original body. Never print stderr or a signed redirect URL.
    const raw=result.stdout||Buffer.alloc(0);
    need(!result.error&&result.status===0,'GitHub GET did not complete: '+endpoint);
    need(raw.length>0&&raw.length<=maximum,'original response exceeds unchanged transport bound');
    fs.writeFileSync(file,raw,{flag:'wx'});
    const row={endpoint,file:path.relative(output,file).split(path.sep).join('/'),startedAt,completedAt:new Date().toISOString(),...identity(raw)};
    requests.push(row);fs.writeFileSync(path.join(output,'requests.json'),JSON.stringify(requests,null,2)+'\n');
    return{raw,text:d.utf8Decode(raw)};
  }
  const external={},transports={};
  for(const [kind,purpose] of [['sourceReview','source'],['publicationReview','publication']]){
    const binding=spec[kind],rule=purpose==='source'?contract.sourceReview:contract.publisherExport.hostedReview;
    const helper=purpose==='source'?contract.authorities.sourceReviewer.path:contract.authorities.publicationReviewer.path;
    const api='repos/'+REPO+'/actions',directory=path.join(output,kind);
    const endpoints={
      run:api+'/runs/'+binding.run+'/attempts/'+binding.attempt,
      jobs:api+'/runs/'+binding.run+'/attempts/'+binding.attempt+'/jobs?per_page=100',
      artifacts:api+'/runs/'+binding.run+'/artifacts?per_page=100',
      workflow:'repos/'+REPO+'/contents/'+rule.workflow+'?ref='+binding.sha,
      helper:'repos/'+REPO+'/contents/'+helper+'?ref='+binding.sha
    };
    const raw={},parsed={};
    for(const [key,endpoint] of Object.entries(endpoints)){
      const value=get(endpoint,path.join(directory,key+'.json'),16*1024*1024);
      raw[key]=value.text;parsed[key]=d.parseStrictJson(value.text).value;
    }
    const run=parsed.run,jobs=parsed.jobs;
    need(run.id===binding.run&&run.run_attempt===binding.attempt&&run.head_sha===binding.sha
      &&run.head_branch===rule.branch&&run.path===rule.workflow&&['push','workflow_dispatch'].includes(run.event)
      &&run.repository?.full_name===REPO&&run.head_repository?.full_name===REPO
      &&run.status==='completed'&&run.conclusion==='success','exact whole successful review required: '+kind);
    need(jobs.total_count===1&&Array.isArray(jobs.jobs)&&jobs.jobs.length===1,'one complete review job required: '+kind);
    const job=jobs.jobs[0];
    need(job.id===binding.job&&job.run_id===binding.run&&job.run_attempt===binding.attempt&&job.head_sha===binding.sha
      &&job.name===rule.job&&Array.isArray(job.labels)&&job.labels.length===1&&job.labels[0]===rule.runner
      &&job.status==='completed'&&job.conclusion==='success','exact successful original log owner required: '+kind);
    const log=get(api+'/jobs/'+binding.job+'/logs',path.join(directory,'terminal.log'),d.limits.logBytes);
    // gh performs the official log redirect; its auth transport omits tokens on cross-host redirects.
    // Decode the complete original log, including timestamps/BOM. No lines are filtered or rewritten.
    const transport=d.decodeMouse65ReviewLog(log.text,{expectedNames:assembler.expectedFiles[purpose],sha256:hash});
    need(transport.log.size===log.raw.length&&transport.log.sha256===hash(log.raw),'decoded log identity differs');
    raw.terminal={runId:binding.run,attempt:binding.attempt,jobId:binding.job,...identity(log.raw)};
    external[kind]=raw;transports[purpose]=transport;
    const decoded=path.join(directory,'decoded');fs.mkdirSync(decoded);
    for(const [name,row] of Object.entries(transport.files)){
      const bytes=Buffer.from(row.text,'utf8');need(bytes.length===row.size&&hash(bytes)===row.sha256,'decoded file identity differs');
      fs.writeFileSync(path.join(decoded,name),bytes,{flag:'wx'});
    }
    fs.writeFileSync(path.join(decoded,'result-manifest.json'),transport.manifestFile.text,{flag:'wx',encoding:'utf8'});
    fs.writeFileSync(path.join(directory,'terminal-receipt.json'),JSON.stringify(raw.terminal,null,2)+'\n');
  }
  const result=assembler.assemble({sourceTransport:transports.source,publicationTransport:transports.publication,external});
  const final=Buffer.from(assembler.serialize(result)+'\n','utf8');
  const reportFile=path.join(output,'mouse665-windows-final-audit.json');
  fs.writeFileSync(reportFile,final,{flag:'wx'});
  immutable(auditTree,AUDIT);immutable(emitterTree,EMITTER);immutable(root,execution.sha);
  for(const request of requests){
    const now=ordinary(path.join(output,request.file),request.size);
    need(now.length===request.size&&hash(now)===request.sha256,'original downloaded body changed');
  }
  const receipt={schema:1,execution,implementation:AUDIT,emitter:EMITTER,
    implementationFiles:Object.fromEntries(Object.entries(FILES).map(([key,value])=>[key,{...value,sha256:hash(Buffer.from(key==='assembler'?builder:key==='decoder'?decoderSource:contractText,'ascii'))}])),
    report:{name:path.basename(reportFile),...identity(final)},state:result.state,pass:result.pass,
    sourceAccepted:result.sourceAccepted,publicationAccepted:result.publicationAccepted,finalReportGenerated:result.finalReportGenerated,
    reviewResultZipsDownloaded:false,nativeTestsExecuted:false,publicationTriggered:false,sourceOrPublisherRefChanged:false,
    logs:{source:external.sourceReview.terminal,publication:external.publicationReview.terminal}};
  fs.writeFileSync(path.join(output,'audit-transport-receipt.json'),JSON.stringify(receipt,null,2)+'\n');
  console.log('MOUSE65_FINAL_AUDIT_SAVED '+JSON.stringify(receipt));
  // Preserve the assembler's exact lossless JSON as bytes. Do not JSON.parse / stringify that report.
  // Existing emit_chunks carries a base64 envelope and a small receipt; its existing 16MiB limit is unchanged.
  const envelope={'final-audit-bytes.json':{schema:2,kind:'mouse65-final-audit-original-bytes',
    file:receipt.report,encoding:'bounded-blocks',blocks:reportBlocks(final,d)},'audit-transport-receipt.json':receipt};
  const emission=path.join(output,'transport-input.json');
  fs.writeFileSync(emission,JSON.stringify(envelope)+'\n',{flag:'wx'});
  const python=[
    'import importlib.util,json,pathlib,sys',
    'tree,out=pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2])',
    "spec=importlib.util.spec_from_file_location('frozen_emit',tree/'tools/mouse665-windows-source-review.py')",
    'r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)',
    "encoded,manifest=r.emit_chunks(json.loads((out/'transport-input.json').read_text(encoding='utf-8')))",
    "target=out/'transport';target.mkdir()",
    'for name,raw in encoded.items():(target/name).write_bytes(raw)',
    "(target/'result-manifest.json').write_bytes(r.canonical(manifest))"
  ].join('\n');
  const sent=cp.spawnSync('python3',['-B','-c',python,emitterTree,output],{env,stdio:'inherit',timeout:120000});
  need(!sent.error&&sent.status===0,'complete final JSON transport was not emitted; original report remains saved');
  if(result.state==='PENDING_EVIDENCE'||result.pass!==true)process.exitCode=1;
}
if(require.main===module)main();
module.exports={main};
