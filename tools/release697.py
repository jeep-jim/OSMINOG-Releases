import base64,hashlib,json,os,subprocess,sys,zipfile,time,urllib.request
from pathlib import Path
def run(*args,**kw):
    return subprocess.check_output(args,**kw)
def api(endpoint,**kw):
    return json.loads(run('gh','api',endpoint,**kw))
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def digest(path):
    with open(path,'rb') as f: return 'sha256:'+hashlib.file_digest(f,'sha256').hexdigest()
pin=json.loads(Path('tools/mouse697-pin.json').read_text(encoding='utf-8'))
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
    require(api(root+'/git/ref/heads/mouse/publish97-desktop')['object']['sha']==sha,'publisher superseded')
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
require(sys.argv[1]=='publish','wrong mode')
feed=pin['feed']
info=api(root+'/contents/'+feed+'?ref=main')
old=json.loads(base64.b64decode(info['content']))
require(old['version']==pin['previous'] and old['digest']==pin['previousDigest'],'channel changed')
name=next(iter(files))
tag=pin['tag']
verify()
run('gh','release','create',tag,*files,'--repo',repo,'--draft','--prerelease','--target',sha,'--title','Mouse Browser 6.0.97 '+pin['platform'],'--notes',pin['notes'])
check=next(a for a in api(root+'/releases?per_page=100') if a['tag_name']==tag)
require(check['draft'] and check['prerelease'] and check['target_commitish']==sha,'wrong draft')
require({a['name']:a['digest'] for a in check['assets']}==files,'asset mismatch')
verify()
run('gh','api',root+'/releases/'+str(check['id']),'--method','PATCH','--input','-',input=json.dumps({'draft':False,'prerelease':True,'make_latest':'false'}).encode())
release=api(root+'/releases/tags/'+tag)
require(not release['draft'] and release['prerelease'] and release['target_commitish']==sha,'release mismatch')
packages={}
for a in release['assets']:
    fn=a['name']
    url=a['browser_download_url']
    require(url==f'https://github.com/{repo}/releases/download/{tag}/{fn}','url mismatch')
    run('curl','-fsSL','--retry','4','--output','public.bin',url)
    require(digest('public.bin')==files[fn] and Path('public.bin').stat().st_size==a['size'],'public download differs')
    packages[fn]={'url':url,'size':a['size'],'digest':files[fn]}
data=dict(schema=1,version='6.0.97',platform=old['platform'],arch=old['arch'],**packages[name],publishedAt=release['published_at'],prerelease=True,source=pin['source'],sourceRun=rid,sourceAttempt=1,publisher=sha,freshPublisherInstallVerified=True,physicalPhoneVerified=False,fullAcceptance=False,notes=pin['notes'])
if old['platform']=='linux': data['packages']={k.split('.')[-1].lower():v for k,v in packages.items()}
verify()
body={'message':'Publish verified Mouse 6.0.97 '+pin['platform'],'branch':'main','sha':info['sha'],'content':base64.b64encode((json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()).decode()}
run('gh','api',root+'/contents/'+feed,'--method','PUT','--input','-',input=json.dumps(body).encode())
require(json.loads(base64.b64decode(api(root+'/contents/'+feed+'?ref=main')['content']))==data,'incorrect feed')
for n in range(40):
    try:
        with urllib.request.urlopen(urllib.request.Request('https://mouse.black/downloads.json',headers={'Cache-Control':'no-cache','User-Agent':'Mouse97-public-verifier'}),timeout=15) as f:
            catalog=f.read().decode()
        if '/downloads/'+name in catalog:
            run('curl','-fsSL','--retry','3','--output','site.bin','https://mouse.black/downloads/'+name)
            require(digest('site.bin')==files[name],'website package mismatch')
            print('Website verified',name);break
    except OSError: pass
    time.sleep(15)
else: raise RuntimeError('Website did not refresh')
