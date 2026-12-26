import base64, hashlib, json, os, re, subprocess, time, urllib.request, zipfile
from pathlib import Path
SRC='jeep-jim/OSMINOG'; REPO=SRC+'-Releases'; BASE='repos/'+SRC; ROOT='repos/'+REPO
PUBLISH_BRANCH='mouse/publish171-all'; SHA=os.environ['GITHUB_SHA']
NOTES='Mouse 6.0.171. Улучшены редактирование PDF и исправление раскладки. На Windows и Linux добавлено плавное обновление страницы жестом на тачпаде. Проверка на физических тачпадах и передача заданий между реальными чатами не завершены. Аудиовосприятие ИИ не включено.'
pins=json.loads(Path('tools/verified171.json').read_text())
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def api(endpoint,*args,payload=None):
    return json.loads(subprocess.check_output(['gh','api',endpoint,*args],input=json.dumps(payload).encode() if payload is not None else None))
def digest(file):
    with open(file,'rb') as f: return 'sha256:'+hashlib.file_digest(f,'sha256').hexdigest()
def verify_heads():
    require(os.environ['GITHUB_REPOSITORY']==REPO,'wrong repository')
    for p in pins: require(api(BASE+'/git/ref/heads/'+p['branch'])['object']['sha']==p['source'],'source changed')
    require(api(ROOT+'/git/ref/heads/'+PUBLISH_BRANCH)['object']['sha']==SHA,'publisher changed')

def get_artifact(name,expected):
    matches=[a for a in api(f'{BASE}/actions/runs/{RUN}/artifacts')['artifacts'] if a['name']==name and not a['expired']]
    require(len(matches)==1,'artifact missing/ambiguous '+name);a=matches[0];require(a['workflow_run']['id']==RUN and a['workflow_run']['head_sha']==SOURCE and re.fullmatch(r'sha256:[a-f0-9]{64}',a['digest'] or ''),'artifact identity')
    require(isinstance(a['id'],int) and a['id']>0,'invalid immutable artifact identity')
    require(a['id']==p['id'] and a['digest']==p['digest'],'artifact changed')
    archive=Path(name+'.outer.zip')
    with archive.open('xb') as out: subprocess.run(['gh','api','--allow-escape-sequences',f"{BASE}/actions/artifacts/{a['id']}/zip"],stdout=out,check=True)
    require(digest(archive)==a['digest'],'artifact archive digest mismatch');print('Verified artifact',a['id'],a['digest'])
    files={}
    with zipfile.ZipFile(archive) as z:
        require(sorted(z.namelist())==sorted(expected),'unexpected artifact contents: '+str(z.namelist()))
        for n in expected:
            require(Path(n).name==n and 0<z.getinfo(n).file_size<512*1024**2,'unexpected member')
            z.extract(n);files[n]={'digest':digest(n),'size':Path(n).stat().st_size}
    return files


def old_feed(ref):
    for p in pins:
        d=json.loads(base64.b64decode(api(ROOT+'/contents/'+p['feed']+'?ref='+ref)['content']))
        require((d['version'],d['source'],d['digest'])==(p['previous'],p['oldSource'],p['oldDigest']),'channel changed')
def draft_release(tag,title,files):
    verify_heads();existing=[r for r in api(ROOT+'/releases?per_page=100') if r['tag_name']==tag];require(not existing,'release tag already exists; stop without overwrite')
    release=api(ROOT+'/releases','--method','POST','--input','-',payload=dict(tag_name=tag,target_commitish=SHA,draft=True,prerelease=True,name=title,body=NOTES))
    require(release['draft'] and release['target_commitish']==SHA,'unexpected draft')
    subprocess.run(['gh','release','upload',tag,*files,'--repo',REPO],check=True)
    r=api(ROOT+'/releases/'+str(release['id']));require(r['draft'] and {a['name']:{'digest':a['digest'],'size':a['size']} for a in r['assets']}==files,'draft bytes mismatch');return r['id']

def publish(tag,id,files):
    verify_heads();r=api(ROOT+'/releases/'+str(id),'--method','PATCH','--input','-',payload=dict(target_commitish=SHA,draft=False,prerelease=True,make_latest='false'));require(not r['draft'] and r['tag_name']==tag and r['target_commitish']==SHA,'release mismatch');out={}
    for a in r['assets']:
        n=a['name'];url=f'https://github.com/{REPO}/releases/download/{tag}/{n}';require(a['browser_download_url']==url,'unexpected download URL')
        subprocess.run(['curl','-fsSL','--retry','4','--output','verified-public.bin',url],check=True)
        require(digest('verified-public.bin')==files[n]['digest'] and Path('verified-public.bin').stat().st_size==files[n]['size'],'public bytes mismatch');out[n]={**files[n],'url':url}
    require(set(out)==set(files),'public assets mismatch');return r,out

def switch_feed(mac):
    for _ in range(6):
        verify_heads();ref=api(ROOT+'/git/ref/heads/main')['object']['sha'];old_feed(ref);tree=api(ROOT+'/git/commits/'+ref)['tree']['sha']
        entries=[{'path':name,'mode':'100644','type':'blob','content':json.dumps(data,ensure_ascii=False,indent=2)+'\n'} for name,data in mac.items()]
        t=api(ROOT+'/git/trees','--method','POST','--input','-',payload={'base_tree':tree,'tree':entries})['sha']
        new=api(ROOT+'/git/commits','--method','POST','--input','-',payload={'message':'Publish verified Mouse 6.0.171 macOS Windows Linux','tree':t,'parents':[ref]})['sha']
        result=subprocess.run(['gh','api',ROOT+'/git/refs/heads/main','--method','PATCH','--input','-'],input=json.dumps({'sha':new,'force':False}).encode(),capture_output=True)
        if result.returncode==0:
            for name,data in mac.items(): require(json.loads(base64.b64decode(api(ROOT+'/contents/'+name+'?ref=main')['content']))==data,'feed verification failed')
            print('Verified feeds commit',new);return
        time.sleep(3)
    raise RuntimeError('Concurrent channel update; did not force write')


verify_heads(); old_feed('main')
for p in pins:
    RUN=p['run'];SOURCE=p['source']
    for rid,commit in [(RUN,SOURCE),(p['proof'],p['proofSHA'])]:
        r=api(f'{BASE}/actions/runs/{rid}')
        require(r['head_sha']==commit and r['conclusion']=='success' and r['run_attempt']==1 and r['event']=='push' and r['head_repository']['full_name']==SRC,'run mismatch '+str(rid))
    if RUN!=p['proof']:
        spec=base64.b64decode(api(BASE+'/contents/.github/workflows/upgrade159.yml?ref='+p['proofSHA'])['content']).decode()
        require(all(x in spec for x in [SOURCE,p['digest'],str(p['id'])]),'upgrade pins')
    files=get_artifact(p['artifact'],list(p['files']))
    require({n:v['digest'] for n,v in files.items()}==p['files'],'package bytes mismatch')
    p['verified']=files
for p in pins:
    p['draft']=draft_release(p['tag'],'Mouse 6.0.171 '+p['platform'],p['verified'])
    print('Verified draft',p['draft'])
old_feed('main');feeds={}
for p in pins:
    r,packages=publish(p['tag'],p['draft'],p['verified'])
    primary=next(iter(p['files']))
    data=dict(schema=1,version='6.0.171',platform=p['platform'],arch=p['arch'],**packages[primary],publishedAt=r['published_at'],prerelease=True,source=p['source'],sourceRun=p['run'],sourceAttempt=1,publisher=SHA,freshPublisherInstallVerified=True,physicalPhoneVerified=False,fullAcceptance=False,notes=NOTES)
    if p['platform']=='linux': data['packages']={k.split('.')[-1].lower():v for k,v in packages.items()}
    feeds[p['feed']]=data
    print('Public downloads verified',p['tag'])
switch_feed(feeds)
pending={next(iter(p['files'])):p['files'][next(iter(p['files']))] for p in pins}
for _ in range(40):
    try:
        with urllib.request.urlopen(urllib.request.Request('https://mouse.black/downloads.json',headers={'Cache-Control':'no-cache','User-Agent':'Mouse171-public-verifier'}),timeout=15) as f: catalog=f.read().decode()
        for name in list(pending):
            if '/downloads/'+name not in catalog:continue
            subprocess.run(['curl','-fsSL','--retry','3','--output','site.bin','https://mouse.black/downloads/'+name],check=True)
            require(digest('site.bin')==pending[name],'site mismatch '+name)
            print('Verified site package',name);del pending[name]
        if not pending:break
    except OSError:pass
    time.sleep(15)
require(not pending,'site pending '+str(pending))
