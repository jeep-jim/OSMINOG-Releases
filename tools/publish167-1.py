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
pin=json.loads(Path('tools/verified167.json').read_text(encoding='utf-8'))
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
    require(api(root+'/git/ref/heads/mouse/publish167-windows-1')['object']['sha']==sha,'publisher superseded')
    for key,path in [('officeRun','office159-windows.yml'),('mediaRun','regression159-windows.yml'),('nativeRun','native159-windows.yml')]:
        check=api(base+'/actions/runs/'+str(pin[key]))
        require(check['head_sha']=='eb5977096f04391fdcb9eef5ed7dc74b813f0a9a' and api(base+'/git/commits/eb5977096f04391fdcb9eef5ed7dc74b813f0a9a')['parents'][0]['sha']==pin['source'] and check['path']=='.github/workflows/'+path and check['conclusion']=='success' and check['run_attempt']==1,'companion checks incomplete: '+key)
    for run,commit,path in [(51754769193,'47ca2b15046644ff91dcbbb51b3b4733125a9900','upgrade159.yml'),(51761849879,'eb5977096f04391fdcb9eef5ed7dc74b813f0a9a','dual159.yml')]:
        proof=api(base+'/actions/runs/'+str(run))
        require(proof['head_sha']==commit and proof['conclusion']=='success' and proof['path']=='.github/workflows/'+path,'incorrect upgrade or MCP run')
        if path=='upgrade159.yml':
            spec=base64.b64decode(api(base+'/contents/.github/workflows/'+path+'?ref='+commit)['content']).decode()
            require(all(x in spec for x in [pin['source'],pin['digest'],str(pin['id'])]),'upgrade pins')
            continue
        require(api(base+'/git/commits/'+commit)['parents'][0]['sha']==pin['source'],'different sources')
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
require(old['version']==pin['previous'] and old['digest']==pin['previousDigest'] and old['source']==pin['previousSource'],'channel changed')
name=next(iter(files))
tag=pin['tag']
verify()
prior=sha
for attempt in range(4):
    drafts=[r for r in api(root+'/releases?per_page=100') if r['tag_name']==tag]
    if drafts:
        require(len(drafts)==1,'ambiguous release')
        check=drafts[0]
        break
    try:
        check=api(root+'/releases','--method','POST','--input','-',input=json.dumps(dict(tag_name=tag,target_commitish=sha,draft=True,prerelease=True,name='Mouse Browser 6.0.167 '+pin['platform'],body=pin['notes'])).encode())
        break
    except subprocess.CalledProcessError:
        if attempt==3: raise
        time.sleep(12)
require(check['draft'] and check['prerelease'] and check['target_commitish'] in (prior,sha) and check['body']==pin['notes'],'wrong draft')
for attempt in range(4):
    check=api(root+'/releases/'+str(check['id']))
    require(check['draft'] and check['tag_name']==tag,'draft changed')
    assets={a['name']:a['digest'] for a in check['assets']}
    require(all(files.get(k)==v and k in files for k,v in assets.items()),'different content')
    if assets==files: break
    try:
        run('gh','release','upload',tag,*(f for f in files if f not in assets),'--repo',repo)
    except subprocess.CalledProcessError:
        time.sleep(10)
check=api(root+'/releases/'+str(check['id']))
require({a['name']:a['digest'] for a in check['assets']}==files,'asset mismatch')
verify()
run('gh','api',root+'/releases/'+str(check['id']),'--method','PATCH','--input','-',input=json.dumps({'target_commitish':sha,'draft':False,'prerelease':True,'make_latest':'false'}).encode())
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
data=dict(schema=1,version='6.0.167',platform=old['platform'],arch=old['arch'],**packages[name],publishedAt=release['published_at'],prerelease=True,source=pin['source'],sourceRun=rid,sourceAttempt=1,publisher=sha,freshPublisherInstallVerified=True,physicalPhoneVerified=False,fullAcceptance=False,notes=pin['notes'])
if old['platform']=='linux': data['packages']={k.split('.')[-1].lower():v for k,v in packages.items()}
verify()
body={'message':'Publish verified Mouse 6.0.167 '+pin['platform'],'branch':'main','sha':info['sha'],'content':base64.b64encode((json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()).decode()}
run('gh','api',root+'/contents/'+feed,'--method','PUT','--input','-',input=json.dumps(body).encode())
require(json.loads(base64.b64decode(api(root+'/contents/'+feed+'?ref=main')['content']))==data,'incorrect feed')
for n in range(40):
    try:
        with urllib.request.urlopen(urllib.request.Request('https://mouse.black/downloads.json',headers={'Cache-Control':'no-cache','User-Agent':'Mouse150-public-verifier'}),timeout=15) as f:
            catalog=f.read().decode()
        if '/downloads/'+name in catalog:
            run('curl','-fsSL','--retry','3','--output','site.bin','https://mouse.black/downloads/'+name)
            require(digest('site.bin')==files[name],'website package mismatch')
            print('Website verified',name);break
    except OSError: pass
    time.sleep(15)
else: raise RuntimeError('Website did not refresh')
