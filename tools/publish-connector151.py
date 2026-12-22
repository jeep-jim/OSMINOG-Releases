"""Publish only verified CI bytes for Mouse 6.0.151 and Connector 0.1.0.
No changes to other platforms or previous releases. The independent feed and
Mouse feed are advanced in one non-forced Git ref update after verification.
"""
import base64, hashlib, json, os, re, subprocess, time, urllib.request, zipfile
from pathlib import Path
SRC='jeep-jim/OSMINOG'; REPO=SRC+'-Releases'; BASE='repos/'+SRC; ROOT='repos/'+REPO
SOURCE='5237f531da9934d131ce126b83e3ed2989e0c2cc'; SOURCE_BRANCH='mouse/desktop151-connector-mac'; RUN=51062393029; OFFICE=51062393068
PUBLISH_BRANCH='mouse/publish151-connector-mac'; SHA=os.environ['GITHUB_SHA']; MAC_FEED='channels/mouse/macos-arm64.json'; CONN_FEED='channels/mouse/connector-macos-arm64.json'
OLD_DIGEST='sha256:94b98227083dfa449d5e7911149d396ba0a849d9d7b09d8723e5b2158070dd70'; OLD_SOURCE='5a3f010a1e5224cb4eace71325959781dba8fed5'
MAC_TAG='quadro-macos-v6.0.151-arm64'; CONN_TAG='mouse-connector-v0.1.0-mac-arm64'; DMG='Mouse-Browser-6.0.151-mac-arm64.dmg'; APP_ZIP='Mouse-Browser-6.0.151-mac-arm64.zip'; CONN_ZIP='Mouse-Connector-0.1.0-mac-arm64.zip'
NOTES='Mouse Connector: локальные MCP и Python SDK, постоянная конфигурация, отдельная кнопка обновления. Без трафика через сервер Mouse. Разрешения владельца обязательны.'
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def api(endpoint,*args,payload=None):
    return json.loads(subprocess.check_output(['gh','api',endpoint,*args],input=json.dumps(payload).encode() if payload is not None else None))
def digest(file):
    with open(file,'rb') as f: return 'sha256:'+hashlib.file_digest(f,'sha256').hexdigest()
def verify_heads():
    require(os.environ['GITHUB_REPOSITORY']==REPO,'wrong repository')
    require(api(BASE+'/git/ref/heads/'+SOURCE_BRANCH)['object']['sha']==SOURCE,'source changed')
    require(api(ROOT+'/git/ref/heads/'+PUBLISH_BRANCH)['object']['sha']==SHA,'publisher changed')
def verify_run(run,workflow):
    r=api(f'{BASE}/actions/runs/{run}');require(r['head_sha']==SOURCE and r['run_attempt']==1 and r['event']=='push' and r['path']==workflow and r['head_repository']['full_name']==SRC,'unexpected run identity')
    require(r['conclusion'] in (None,'success'),'source checks failed: '+str(r['conclusion']));return r['conclusion']=='success'
def wait_checks():
    for _ in range(180):
        verify_heads();a=verify_run(RUN,'.github/workflows/mouse-connector-release151.yml');b=verify_run(OFFICE,'.github/workflows/office151.yml')
        if a and b: break
        time.sleep(20)
    else: raise RuntimeError('source checks not complete')
    jobs={j['name']:j for j in api(f'{BASE}/actions/runs/{RUN}/jobs')['jobs']}
    require(set(jobs)=={'mac','standalone'} and all(j['conclusion']=='success' for j in jobs.values()),'missing jobs')
    for name in ['Verify mounted Mac package','Fresh install and restart using clean profile','Verify actual published 6.0.150 Update button and preserved profile']:
        require(any(s['name']==name and s['conclusion']=='success' for s in jobs['mac']['steps']),'missing native gate: '+name)
    require(any('build-standalone.sh' in s['name'] and s['conclusion']=='success' for s in jobs['standalone']['steps']),'standalone build gate missing')
    require(all(j['conclusion']=='success' for j in api(f'{BASE}/actions/runs/{OFFICE}/jobs')['jobs']),'Office checks failed')
def get_artifact(name,expected):
    matches=[a for a in api(f'{BASE}/actions/runs/{RUN}/artifacts')['artifacts'] if a['name']==name and not a['expired']]
    require(len(matches)==1,'artifact missing/ambiguous '+name);a=matches[0];require(a['workflow_run']['id']==RUN and re.fullmatch(r'sha256:[a-f0-9]{64}',a['digest'] or ''),'artifact identity')
    archive=Path(name+'.outer.zip')
    with archive.open('xb') as out: subprocess.run(['gh','api',f"{BASE}/actions/artifacts/{a['id']}/zip"],stdout=out,check=True)
    require(digest(archive)==a['digest'],'artifact archive digest mismatch');print('Verified artifact',a['id'],a['digest'])
    files={}
    with zipfile.ZipFile(archive) as z:
        require(sorted(z.namelist())==sorted(expected),'unexpected artifact contents: '+str(z.namelist()))
        for n in expected:
            require(Path(n).name==n and 0<z.getinfo(n).file_size<512*1024**2,'unexpected member')
            z.extract(n);files[n]={'digest':digest(n),'size':Path(n).stat().st_size}
    return files

def old_feed(ref):
    f=api(ROOT+'/contents/'+MAC_FEED+'?ref='+ref);o=json.loads(base64.b64decode(f['content']));require(o['version']=='6.0.150' and o['digest']==OLD_DIGEST and o['source']==OLD_SOURCE,'Mac channel changed; do not replace concurrent release')
    result=subprocess.run(['gh','api',ROOT+'/contents/'+CONN_FEED+'?ref='+ref],capture_output=True,text=True)
    require(result.returncode!=0 and '404' in result.stderr,'independent channel already exists or check failed');return o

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

def switch_feeds(mac,conn):
    for _ in range(6):
        verify_heads();ref=api(ROOT+'/git/ref/heads/main')['object']['sha'];old_feed(ref);tree=api(ROOT+'/git/commits/'+ref)['tree']['sha']
        entries=[{'path':name,'mode':'100644','type':'blob','content':json.dumps(data,ensure_ascii=False,indent=2)+'\n'} for name,data in [(MAC_FEED,mac),(CONN_FEED,conn)]]
        t=api(ROOT+'/git/trees','--method','POST','--input','-',payload={'base_tree':tree,'tree':entries})['sha']
        new=api(ROOT+'/git/commits','--method','POST','--input','-',payload={'message':'Publish verified Mouse 6.0.151 and Connector 0.1.0','tree':t,'parents':[ref]})['sha']
        result=subprocess.run(['gh','api',ROOT+'/git/refs/heads/main','--method','PATCH','--input','-'],input=json.dumps({'sha':new,'force':False}).encode(),capture_output=True)
        if result.returncode==0:
            for name,data in [(MAC_FEED,mac),(CONN_FEED,conn)]: require(json.loads(base64.b64decode(api(ROOT+'/contents/'+name+'?ref=main')['content']))==data,'feed verification failed')
            print('Verified feeds commit',new);return
        time.sleep(3)
    raise RuntimeError('Concurrent channel update; did not force write')

wait_checks();old_feed('main')
macfiles=get_artifact('mouse151-mac-arm64',[DMG,APP_ZIP]);connfiles=get_artifact('mouse-connector-standalone-mac-arm64-0.1.0',[CONN_ZIP,'SHA256.txt'])
require(Path('SHA256.txt').read_text().split()==[connfiles[CONN_ZIP]['digest'][7:],CONN_ZIP],'connector checksum receipt mismatch');del connfiles['SHA256.txt']
print('Package byte pins',json.dumps({**macfiles,**connfiles}))
# Both drafts and checked bytes before making either public.
mid=draft_release(MAC_TAG,'Mouse 6.0.151 macOS',macfiles);cid=draft_release(CONN_TAG,'Mouse Connector 0.1.0 macOS',connfiles);old_feed('main')
cr,cp=publish(CONN_TAG,cid,connfiles);mr,mp=publish(MAC_TAG,mid,macfiles)
mac=dict(schema=1,version='6.0.151',platform='darwin',arch='arm64',**mp[DMG],publishedAt=mr['published_at'],prerelease=True,source=SOURCE,sourceRun=RUN,sourceAttempt=1,publisher=SHA,freshPublisherInstallVerified=True,physicalPhoneVerified=False,fullAcceptance=False,notes=NOTES)
conn=dict(schema=1,wireVersion=1,version='0.1.0',platform='darwin',arch='arm64',**cp[CONN_ZIP],publishedAt=cr['published_at'],prerelease=True,source=SOURCE,sourceRun=RUN,sourceAttempt=1,publisher=SHA)
switch_feeds(mac,conn)
for _ in range(40):
    try:
        with urllib.request.urlopen(urllib.request.Request('https://mouse.black/downloads.json',headers={'Cache-Control':'no-cache','User-Agent':'Mouse151-public-verifier'}),timeout=15) as f: catalog=f.read().decode()
        if '/downloads/'+DMG in catalog:
            subprocess.run(['curl','-fsSL','--retry','3','--output','verified-site.bin','https://mouse.black/downloads/'+DMG],check=True)
            require(digest('verified-site.bin')==mac['digest'] and Path('verified-site.bin').stat().st_size==mac['size'],'site bytes mismatch');print('Verified site package',DMG);break
    except OSError: pass
    time.sleep(15)
else: raise RuntimeError('Website catalog not refreshed; feeds already verified')
