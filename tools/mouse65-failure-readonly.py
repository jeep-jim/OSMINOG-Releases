#!/usr/bin/env python3
"""Read only the exact failed publisher5 documents evidence; no acceptance or retry."""
import argparse, base64, hashlib, json, os, re, resource, stat, subprocess, sys, zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
W = '.github/workflows/mouse65-failure-readonly.yml'
T = dict(repo='jeep-jim/OSMINOG-Releases', operator='mouse/read-only-mac65-publisher5-documents-failure',
 run=48432585792, attempt=1, sha='fb43847310af624e9f730bdc9628cb257c5513fe',
 branch='mouse/publish65-macos-session', workflow='.github/workflows/publish-mouse665-macos.yml',
 job=148768038275, jobName='fresh-macos', runner='macos-26', step=11,
 stepName='Verify real Finder drops, document viewers and proportional ImageIO decoding',
 upload=15, uploadName='Run actions/upload-artifact@v4',
 artifact=16348732436, artifactName='mouse65-publisher-macos-1', size=25923460,
 sha256='79d8377f0219638fb134b55223708ecd956822ddc9c8c263fd7dc1d05478333a',
 folder='mouse65-documents')
REQUIRED = ('documents-native.json', 'documents-summary.json', 'documents-installed.log')
OPTIONAL = ('documents-fixture.json', 'documents-welcome.json', 'display-preflight.json',
 'python-display-preflight.json', 'package-inspection.json', 'compile-driver.log',
 'display-preflight.log', 'python-display-preflight.log')
# These definitions are copied unchanged from the frozen review transport at
# OSMINOG-Releases/9759817556043950ddabf10e691b3edf43533c1e.
MAX_RESULT_BYTES = 16 * 1024**2
CHUNK_CHARS = 4096
def need(ok, text):
 if not ok: raise ValueError(text)
def now(): return datetime.now(timezone.utc).isoformat()
def sha(raw): return hashlib.sha256(raw).hexdigest()
def ident(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024**2), b''): h.update(b)
 return dict(size=path.stat().st_size, sha256=h.hexdigest())
def write(path, value): path.write_text(json.dumps(value, ensure_ascii=True, indent=2, allow_nan=False)+'\n')
def get(endpoint, path, bound, work, calls):
 row=dict(method='GET',endpoint=endpoint,startedAt=now());calls.append(row)
 def cap(): resource.setrlimit(resource.RLIMIT_FSIZE,(bound+1,bound+1))
 try:
  with path.open('xb') as out, (work/(path.name+'.stderr')).open('xb') as err:
   r=subprocess.run(['gh','api','--method','GET','-H','Accept: application/vnd.github+json','-H','X-GitHub-Api-Version: 2022-11-28',endpoint],stdout=out,stderr=err,timeout=180,preexec_fn=cap)
  row['returncode']=r.returncode;need(r.returncode==0 and path.stat().st_size<=bound,'Fixed GET failed or exceeded bound')
 finally:
  row['completedAt']=now()
  if path.is_file():row['body']=ident(path)

def require(value, message):
    if not value:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':'),
                       allow_nan=False) + '\n').encode('ascii')


def digest(raw):
    return {'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def emit_chunks(files):
    """Each JSON log line is under 64 KiB; concatenated data restores file bytes."""
    encoded = {name: canonical(value) for name, value in files.items()}
    require(sum(len(raw) for raw in encoded.values()) <= MAX_RESULT_BYTES, 'Complete review logs exceed bound')
    manifest = {}
    require(all(re.fullmatch('[A-Za-z0-9-]+[.]json', name) for name in encoded), 'Unsafe review result name')
    for name, raw in encoded.items():
        text = raw.decode('ascii')
        parts = [text[start:start + CHUNK_CHARS] for start in range(0, len(text), CHUNK_CHARS)]
        manifest[name] = {**digest(raw), 'parts': len(parts), 'encoding': 'canonical-ascii-json'}
        print('MOUSE65_REVIEW_BEGIN ' + json.dumps({'name': name, **manifest[name]}, separators=(',', ':')), flush=True)
        for index, value in enumerate(parts):
            print('MOUSE65_REVIEW_PART ' + json.dumps({'name': name, 'index': index, 'data': value},
                  ensure_ascii=True, separators=(',', ':')), flush=True)
        print('MOUSE65_REVIEW_END ' + json.dumps({'name': name, **digest(raw)}, separators=(',', ':')), flush=True)
    print('MOUSE65_REVIEW_MANIFEST ' + json.dumps(manifest, sort_keys=True, separators=(',', ':')), flush=True)
    return encoded, manifest




def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();t=T
 need(os.getenv('GITHUB_REPOSITORY')==t['repo'] and os.getenv('GITHUB_REF')=='refs/heads/'+t['operator'] and os.getenv('GITHUB_EVENT_NAME')=='push' and os.getenv('GITHUB_WORKFLOW_REF')==t['repo']+'/'+W+'@refs/heads/'+t['operator'],'Operator binding differs')
 a.output.mkdir(parents=True,exist_ok=False);out=a.output/'result';work=a.output/'work';out.mkdir();work.mkdir()
 calls=[];receipt=dict(target=t,acceptanceVerified=False,publicationTriggered=False,collectionComplete=False,requests=calls,startedAt=now(),operator={k:os.getenv(k) for k in ('GITHUB_SHA','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT')})
 try:
  base='repos/'+t['repo']+'/';data={}
  for name,ep in [('run',f'actions/runs/{t["run"]}/attempts/{t["attempt"]}'),('jobs',f'actions/runs/{t["run"]}/attempts/{t["attempt"]}/jobs?per_page=100'),('artifact',f'actions/artifacts/{t["artifact"]}')]:
   file=out/(name+'.json');get(base+ep,file,4*1024**2,work,calls);data[name]=json.loads(file.read_bytes())
  r,jobs,b=data['run'],data['jobs'],data['artifact']
  need(r.get('id')==t['run'] and r.get('run_attempt')==t['attempt'] and r.get('head_sha')==t['sha'] and r.get('head_branch')==t['branch'] and r.get('path')==t['workflow'] and r.get('event')=='push' and r.get('repository',{}).get('full_name')==t['repo'] and r.get('head_repository',{}).get('full_name')==t['repo'] and r.get('status')=='completed' and r.get('conclusion')=='failure','Original failed run differs')
  need(jobs.get('total_count')==5==len(jobs.get('jobs',[])),'Incomplete original five jobs')
  match=[j for j in jobs['jobs'] if j.get('id')==t['job']];need(len(match)==1,'Original native job missing');j=match[0]
  need(j.get('run_id')==t['run'] and j.get('run_attempt')==t['attempt'] and j.get('head_sha')==t['sha'] and j.get('name')==t['jobName'] and j.get('labels')==[t['runner']] and j.get('status')=='completed' and j.get('conclusion')=='failure','Original native job differs')
  failed=[s for s in j.get('steps',[]) if s.get('conclusion')=='failure']
  need(len(failed)==1 and failed[0].get('number')==t['step'] and failed[0].get('name')==t['stepName'] and failed[0].get('status')=='completed','Exact failed documents step differs')
  uploads=[s for s in j.get('steps',[]) if s.get('number')==t['upload']];need(len(uploads)==1,'Original upload missing');upload=uploads[0]
  need(upload.get('name')==t['uploadName'] and upload.get('status')=='completed' and upload.get('conclusion')=='success','Original diagnostic upload did not complete')
  w=b.get('workflow_run',{})
  need(b.get('id')==t['artifact'] and b.get('name')==t['artifactName'] and b.get('size_in_bytes')==t['size'] and b.get('digest')=='sha256:'+t['sha256'] and b.get('expired') is False and w.get('id')==t['run'] and w.get('head_sha')==t['sha'] and w.get('head_branch')==t['branch'] and w.get('repository_id')==r['repository']['id'],'Original artifact identity differs')
  need(j['started_at']<=failed[0]['started_at']<=failed[0]['completed_at']<=upload['started_at']<=b['created_at']<=b['updated_at']<=upload['completed_at']<=j['completed_at'],'Original job/upload/artifact chronology differs')
  archive=work/'native.zip';get(base+f'actions/artifacts/{t["artifact"]}/zip',archive,t['size'],work,calls)
  receipt['archive']=ident(archive);need(receipt['archive']=={k:t[k] for k in ('size','sha256')},'Original ZIP bytes differ')
  required=[t['folder']+'/'+name for name in REQUIRED];wanted=required+[t['folder']+'/'+name for name in OPTIONAL];selected=[];inventory=[]
  with zipfile.ZipFile(archive) as z:
   entries=z.infolist();names=[e.filename for e in entries]
   need(len(entries)<=2000 and len(names)==len(set(names)) and all(names.count(name)==1 for name in required),'Missing, duplicate or excessive ZIP members')
   need(all(0<=e.file_size<=64*1024**2 and not(e.flag_bits&1) for e in entries) and sum(e.file_size for e in entries)<=512*1024**2,'Original ZIP expansion exceeds bound')
   for e in entries:
    q=PurePosixPath(e.filename)
    need(not q.is_absolute() and '..' not in q.parts and '\\' not in e.filename and '\x00' not in e.filename and not stat.S_ISLNK(e.external_attr>>16),'Unsafe ZIP member')
    inventory.append(dict(path=e.filename,size=e.file_size,compressedSize=e.compress_size,crc32=f'{e.CRC:08x}'))
   write(out/'inventory.json',dict(entries=inventory))
   need(z.testzip() is None,'Original ZIP CRC differs');receipt['allMembersCRCVerified']=True
   for name in wanted:
    if name not in names:continue
    e=z.getinfo(name);need(not e.is_dir() and e.file_size<=(32*1024**2 if name.endswith('.json') else 8*1024**2),'Selected original exceeds bound')
    raw=z.read(e);need(len(raw)==e.file_size,'Original member length differs')
    dest=out/'raw'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw);selected.append(dict(path=name,**digest(raw)))
  inventoryResult=dict(entries=inventory,extracted=selected,missingOptional=[name for name in wanted if name not in names])
  write(out/'inventory.json',inventoryResult)
  report=json.loads((out/'raw'/required[0]).read_bytes());summary=json.loads((out/'raw'/required[1]).read_bytes())
  need(isinstance(report,dict) and isinstance(summary,dict),'Original report shape differs')
  diagnostics={k:report[k] for k in ('schema','passed','error','failure','failureDiagnostics','driverFailure','lastDocumentReadback') if k in report}
  diagnostics['summaryFailure']=summary.get('failure')
  diagnostics['originalReport']=selected[0]
  write(out/'diagnosis.json',diagnostics)
  # Original files remain byte-for-byte in the artifact. The frozen JSON chunk
  # transport wraps their original bytes in base64, including JSON and log files.
  files={'documents-diagnosis.json':diagnostics,'documents-inventory.json':inventoryResult}
  used=sum(len(canonical(value)) for value in files.values());need(used<=MAX_RESULT_BYTES,'Focused diagnosis exceeds console bound')
  omitted=[]
  for index,row in enumerate(selected):
   raw=(out/'raw'/row['path']).read_bytes()
   envelope={**row,'encoding':'base64','data':base64.b64encode(raw).decode('ascii')}
   size=len(canonical(envelope))
   if used+size<=MAX_RESULT_BYTES:
    files[f'documents-file-{index:02d}.json']=envelope;used+=size
   else:omitted.append(row)
  receipt['consoleOriginalOmissions']=omitted
  brief={k:str(diagnostics[k])[:8192] for k in ('error','failure','summaryFailure') if k in diagnostics}
  failureDiagnostics=diagnostics.get('failureDiagnostics')
  brief['phase']=str(failureDiagnostics.get('phase'))[:1024] if isinstance(failureDiagnostics,dict) else None
  print('MOUSE65_DOCUMENTS_FAILURE_DETAIL '+json.dumps(brief,ensure_ascii=True,allow_nan=False))
  encoded,manifest=emit_chunks(files)
  write(out/'console-manifest.json',manifest);receipt['collectionComplete']=True
 except Exception as error:
  receipt['error']=dict(name=type(error).__name__,messageSHA256=sha(str(error).encode()))
  print(json.dumps(dict(collectionComplete=False,error=receipt['error'])))
  return 1
 finally:
  receipt['completedAt']=now();write(out/'collection.json',receipt)
 return 0
if __name__=='__main__':sys.exit(main())
