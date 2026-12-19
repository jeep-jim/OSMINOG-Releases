import base64,hashlib,json,os,subprocess,sys,zipfile,time,urllib.request
from pathlib import Path
def run(*args,**kw):
    return subprocess.check_output(args,**kw)
def api(endpoint,*args,**kw):
    return json.loads(run('gh','api',endpoint,*args,**kw))
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def digest(path):
    with open(path,'rb') as f: return 'sha256:'+hashlib.file_digest(f,'sha256').hexdigest()
pin=json.loads(Path('tools/mouse699-pin.json').read_text(encoding='utf-8'))
src='jeep-jim/OSMINOG'
repo=src+'-Releases'
root='repos/'+repo
base='repos/'+src
sha=os.environ['GITHUB_SHA']
require(os.environ['GITHUB_REPOSITORY']==repo,'wrong repo')
rid=pin['run']
def verify():
    r=api(f'{base}/actions/runs/{rid}')
    require(r['head_sha']==pin['source'] and r['run_attempt']==1 and r['conclusion']=='success' and r['event']=='push' and r['path']==pin['workflow'] and r['head_repository']['full_name']==src,'wrong source')
    require(api(base+'/git/ref/heads/'+r['head_branch'])['object']['sha']==pin['source'],'source superseded')
    require(api(root+'/git/ref/heads/mouse/verify123-desktop')['object']['sha']==sha,'publisher superseded')
    jobs=api(f'{base}/actions/runs/{rid}/jobs')['jobs']
    require({j['name'] for j in jobs}==set(pin['jobs']) and all(j['conclusion']=='success' for j in jobs),'checks incomplete')
verify()
art=api(base+'/actions/artifacts/'+str(pin['id']))
require(art['workflow_run']['id']==rid and art['digest']==pin['digest'] and art['name']==pin['artifact'],'unexpected artifact')
archive=Path('candidate.zip')
with archive.open('xb') as out:
    subprocess.run(['gh','api',base+'/actions/artifacts/'+str(pin['id'])+'/zip'],stdout=out,check=True)
require(digest(archive)==pin['digest'],'bad archive')
files=pin['files']
with zipfile.ZipFile(archive) as z:
    require(sorted(z.namelist())==sorted(files),'unexpected contents')
    for f in files:
        require(Path(f).name==f and z.getinfo(f).file_size<512*1024**2,'bad entry')
        z.extract(f)
        require(digest(f)==files[f],'incorrect package bytes')
if sys.argv[1]=='prepare': sys.exit()
