#!/usr/bin/env python3
"""Read only the existing small diagnostic artifact; do not repeat native tests."""
import argparse, hashlib, json, os, resource, subprocess, zipfile
from pathlib import Path
REPO='jeep-jim/OSMINOG-Releases'
BRANCH='mouse/read-only-mac65-publisher4-failure'
RUN=48406247736
HEAD='16a903273f04c369779e50302abdbae731584fda'
ARTIFACT=16336112692
SIZE=4591997
DIGEST='b101af15b24c64a721c5e00696a057f260982a86adddee74848007b214a791d9'
def need(ok,message):
 if not ok:raise ValueError(message)
def identity(raw):return {'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def get(endpoint,path,limit):
 def cap():resource.setrlimit(resource.RLIMIT_FSIZE,(limit+1,limit+1))
 with path.open('xb') as out,(path.parent/(path.name+'.stderr')).open('xb') as err:
  r=subprocess.run(['gh','api','--method','GET','-H','X-GitHub-Api-Version: 2022-11-28','repos/'+REPO+'/'+endpoint],stdout=out,stderr=err,timeout=180,preexec_fn=cap)
 need(r.returncode==0 and path.stat().st_size<=limit,'Fixed read failed')
p=argparse.ArgumentParser();p.add_argument('--target',choices=['mac'],required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
need(os.getenv('GITHUB_REPOSITORY')==REPO and os.getenv('GITHUB_REF')=='refs/heads/'+BRANCH and os.getenv('GITHUB_EVENT_NAME')=='push','Read-only operator binding differs')
a.output.mkdir(parents=True,exist_ok=False);out=a.output/'result';out.mkdir()
get('actions/runs/'+str(RUN)+'/attempts/1',out/'run.json',2*1024**2)
r=json.loads((out/'run.json').read_bytes())
need(r['id']==RUN and r['run_attempt']==1 and r['head_sha']==HEAD and r['head_branch']==BRANCH and r['repository']['full_name']==REPO and r['head_repository']['full_name']==REPO and r['path']=='.github/workflows/mouse65-failure-readonly.yml' and r['event']=='push' and r['status']=='completed' and r['conclusion']=='success','Diagnostic execution differs')
get('actions/artifacts/'+str(ARTIFACT),out/'artifact.json',2*1024**2)
b=json.loads((out/'artifact.json').read_bytes());w=b['workflow_run']
need(b['id']==ARTIFACT and b['name']=='mouse65-mac-failure-readonly-1' and b['size_in_bytes']==SIZE and b['digest']=='sha256:'+DIGEST and b['expired'] is False and w['id']==RUN and w['head_sha']==HEAD and w['repository_id']==r['repository']['id'],'Small diagnostic artifact differs')
archive=a.output/'diagnostic.zip';get('actions/artifacts/'+str(ARTIFACT)+'/zip',archive,SIZE)
need(identity(archive.read_bytes())=={'size':SIZE,'sha256':DIGEST},'Small diagnostic ZIP bytes differ')
with zipfile.ZipFile(archive) as z:
 names=z.namelist();need(len(names)==len(set(names)) and len(names)<=20,'Diagnostic archive entry set differs')
 def read(name,limit):
  need(names.count(name)==1,'Exact original diagnostic member missing')
  info=z.getinfo(name);need(0<info.file_size<=limit and not info.is_dir(),'Diagnostic member bound differs')
  raw=z.read(name);need(len(raw)==info.file_size,'Member length differs');return raw
 diagnosisRaw=read('diagnosis.json',1024**2);need(identity(diagnosisRaw)=={'size':626879,'sha256':'7147d3df0069b9105088203fd5594380cb34c6691e6469bf2b62d938e1a5bdc6'},'Sanitized original diagnosis differs')
 diagnosis=json.loads(diagnosisRaw);collection=json.loads(read('collection.json',1024**2))
 need(collection['collectionComplete'] is True and collection['acceptanceVerified'] is False and collection['publicationTriggered'] is False and collection['archive']=={'size':53585601,'sha256':'ffa3a807fcc5ca525f284c0927e9479ddb3ef9c00e9ac56f726f13f3542a183a'},'Original fixed ZIP collection differs')
 reportRaw=read('raw/mouse65-native/installed-read.json',64*1024**2);report=json.loads(reportRaw)
 need(report['mode']=='read' and report['pass'] is False,'Original failed installed-read report differs')
 home=report.get('checks',{}).get('homeOverview',{})
 need(identity(reportRaw)=={'size':20854218,'sha256':'5264159540d10542120ff774d5a0a1b2d799ff6d0e122ad9d5f194c4d2ebd41d'},'Original failed report identity differs')
 drag=home.get('drags',[]);need(len(drag)==2,'Expected original second drag missing')
 rawDrag=json.dumps(drag[-1],ensure_ascii=True,separators=(',',':'));need(len(rawDrag)<=100000,'Native drag record exceeds bound')
 print('MOUSE65_MAC_RAW_DRAG_DETAIL '+rawDrag)
 result={'originalReport':identity(reportRaw),'sourceRun':48396079372,'sourceAttempt':1,'checkKeys':diagnosis['checksInsertionOrder'],'failure':diagnosis.get('failure'),'nativeInputs':diagnosis.get('nativeInputs'),'homeOverview':diagnosis.get('checks',{}).get('homeOverview'),'homeKeys':list(home),'acceptanceVerified':False,'publicationTriggered':False}
 # Stack frames contain source locations only; omit exception messages/values.
 result['failureFrames']=[line.strip() for obj in [report.get('failure',{}),home.get('failure',{})] for line in str(obj.get('stack','')).splitlines() if line.strip().startswith('at ')][:30]
 raw=json.dumps(result,ensure_ascii=True,separators=(',',':')).encode()
 need(len(raw)<=1024**2,'Bounded sanitized detail exceeds limit')
 (out/'detail.json').write_bytes(raw+b'\n')
 print('MOUSE65_MAC_FAILURE_DETAIL '+raw.decode())
 print('MOUSE65_MAC_FAILURE_DETAIL_IDENTITY '+json.dumps(identity(raw+b'\n')))
