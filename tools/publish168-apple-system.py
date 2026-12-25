"""Publish only verified attempt-1 Mouse 6.0.168 bytes. Connector 0.1.0 remains immutable."""
import base64, hashlib, json, os, re, subprocess, time, urllib.request, zipfile
from pathlib import Path
SRC='jeep-jim/OSMINOG'; REPO=SRC+'-Releases'; BASE='repos/'+SRC; ROOT='repos/'+REPO
SOURCE='c0c5bd2f0d18b172e5bebc0e788a26aa584eca2a'; SOURCE_BRANCH='mouse/apple-system-168-20261225'; RUN=51796750655; ATTEMPT=1
PUBLISH_BRANCH='mouse/publish168-apple-system'; SHA=os.environ['GITHUB_SHA']; MAC_FEED='channels/mouse/macos-arm64.json'; CONN_FEED='channels/mouse/connector-macos-arm64.json'
OLD_DIGEST='sha256:12d5e0dd2dda3090d1aaabf678c64c8196b4b0c898dea10f4d07ee9670777faf'; OLD_SOURCE='3a99a58011ab7b5bcaaa4fe49e58d37e0ecddf50'; CONN_DIGEST='sha256:71d581b0a4c15f74a116f29bdd97cd817a2980abc2f124731c6e2d385a752766'
MAC_TAG='quadro-macos-v6.0.168-arm64'; DMG='Mouse-Browser-6.0.168-mac-arm64.dmg'; APP_ZIP='Mouse-Browser-6.0.168-mac-arm64.zip'
NOTES="Mouse 6.0.168. Экспериментальный Mouse AI через системную локальную модель Apple Intelligence на macOS 26+ / Apple Silicon. Без отдельной загрузки моделей средствами Mouse. Русский диктант использует уже встроенный Vosk, озвучка — установленные системные голоса. Системная модель должна быть готова. Доступ через DOM, OCR и штатные инструменты Дома; зрение по изображению и универсальная русскоязычная модель не подтверждены. Действия подтверждаются."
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
def verify_run():
    r=api(f'{BASE}/actions/runs/{RUN}')
    require(r['head_sha']==SOURCE and r['head_branch']==SOURCE_BRANCH and r['run_attempt']==ATTEMPT and r['event']=='push' and r['path']=='.github/workflows/candidate168-apple-system.yml' and r['head_repository']['full_name']==SRC,'unexpected source run identity')
    require(r['conclusion'] in (None,'success'),'source checks failed: '+str(r['conclusion']))
    return r['conclusion']=='success'
def wait_checks():
    for _ in range(270):
        verify_heads()
        if verify_run(): break
        time.sleep(30)
    else: raise RuntimeError('source checks not complete')
    jobs={j['name']:j for j in api(f'{BASE}/actions/runs/{RUN}/attempts/{ATTEMPT}/jobs')['jobs']}
    require(set(jobs)=={'mac','linux-gate'} and all(j['conclusion']=='success' and j['head_sha']==SOURCE for j in jobs.values()),'missing or failed source jobs')
    checks={'linux-gate':['System-only agent, Russian commands, permission and no-download checks'],
            'mac':['Native intelligence unit checks','Compile native Apple Intelligence bridge with macOS SDK','Prepare existing bundled offline Russian speech','Real bundled Russian voice and native Apple model readiness','Verify local connector and new settings tests','Package verified local modules 6.0.168 (base 6.0.167) for macOS arm64','Verify mounted Mac package','Fresh install and restart using clean profile','Verify actual published 6.0.167 Update button and preserved profile','Verify Home scope, fallback, document tickets and notebook persistence','Validate fullscreen ownership, room isolation and video gestures']}
    for job,names in checks.items():
        for name in names:
            require(any(s['name']==name and s['conclusion']=='success' for s in jobs[job]['steps']),'missing required gate: '+name)
    # Read only the completed, pinned source job's shasum receipts. No guessed pins.
    logs=subprocess.check_output(['gh','api','--allow-escape-sequences',f"{BASE}/actions/jobs/{jobs['mac']['id']}/logs"],text=True)
    logs=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',logs)
    require('BUNDLED_RUSSIAN_TTS_OK' in logs and 'BUNDLED_RUSSIAN_ASR_OK' in logs,'Russian voice did not pass')
    global NOTES
    if 'APPLE_REAL_MODEL_TOOL_SEQUENCE_OK' not in logs:
        require('APPLE_MODEL_NOT_AVAILABLE_ON_RUNNER' in logs,'model readiness gate missing')
        NOTES+=' На сборочной машине модель Apple недоступна, нужен живой тест на Mac пользователя.'
    pins={}
    for name in (DMG,APP_ZIP):
        pattern=r'(?m)^\S+Z\s+([a-f0-9]{64})\s+dist-mouse/'+re.escape(name)+r'\s*$'
        found=set(re.findall(pattern,logs))
        require(len(found)==1,'missing or ambiguous completed source digest: '+name)
        pins[name]='sha256:'+found.pop()
    return pins
def get_artifact(name,expected):
    matches=[a for a in api(f'{BASE}/actions/runs/{RUN}/artifacts')['artifacts'] if a['name']==name and not a['expired']]
    require(len(matches)==1,'artifact missing/ambiguous '+name);a=matches[0];require(a['workflow_run']['id']==RUN and a['workflow_run']['head_sha']==SOURCE and re.fullmatch(r'sha256:[a-f0-9]{64}',a['digest'] or ''),'artifact identity')
    require(isinstance(a['id'],int) and a['id']>0,'invalid immutable artifact identity')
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
    f=api(ROOT+'/contents/'+MAC_FEED+'?ref='+ref);o=json.loads(base64.b64decode(f['content']))
    require(o['version']=='6.0.167' and o['digest']==OLD_DIGEST and o['source']==OLD_SOURCE,'Mac channel changed; do not replace concurrent release')
    f=api(ROOT+'/contents/'+CONN_FEED+'?ref='+ref);conn=json.loads(base64.b64decode(f['content']))
    require(conn['version']=='0.1.0' and conn['digest']==CONN_DIGEST and conn['source']=='5237f531da9934d131ce126b83e3ed2989e0c2cc','Connector channel changed; do not replace')
    return o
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
        entries=[{'path':name,'mode':'100644','type':'blob','content':json.dumps(data,ensure_ascii=False,indent=2)+'\n'} for name,data in [(MAC_FEED,mac)]]
        t=api(ROOT+'/git/trees','--method','POST','--input','-',payload={'base_tree':tree,'tree':entries})['sha']
        new=api(ROOT+'/git/commits','--method','POST','--input','-',payload={'message':'Publish verified Mouse 6.0.168 macOS','tree':t,'parents':[ref]})['sha']
        result=subprocess.run(['gh','api',ROOT+'/git/refs/heads/main','--method','PATCH','--input','-'],input=json.dumps({'sha':new,'force':False}).encode(),capture_output=True)
        if result.returncode==0:
            for name,data in [(MAC_FEED,mac)]: require(json.loads(base64.b64decode(api(ROOT+'/contents/'+name+'?ref=main')['content']))==data,'feed verification failed')
            print('Verified feeds commit',new);return
        time.sleep(3)
    raise RuntimeError('Concurrent channel update; did not force write')

PACKAGE_PINS=wait_checks();old_feed('main')
macfiles=get_artifact('mouse168-apple-mac-arm64',[DMG,APP_ZIP])
# Compare the exact bytes against the completed pinned source job's shasum receipts.
for name, expected in PACKAGE_PINS.items():
    require(macfiles[name]['digest']==expected,'source-log/package digest mismatch: '+name)
print('Package byte pins',json.dumps(macfiles))
mid=draft_release(MAC_TAG,'Mouse 6.0.168 macOS',macfiles);old_feed('main')
mr,mp=publish(MAC_TAG,mid,macfiles)
mac=dict(schema=1,version='6.0.168',platform='darwin',arch='arm64',**mp[DMG],publishedAt=mr['published_at'],prerelease=True,source=SOURCE,sourceRun=RUN,sourceAttempt=ATTEMPT,publisher=SHA,freshPublisherInstallVerified=True,physicalPhoneVerified=False,fullAcceptance=False,notes=NOTES)
switch_feed(mac)
for _ in range(40):
    try:
        with urllib.request.urlopen(urllib.request.Request('https://mouse.black/downloads.json',headers={'Cache-Control':'no-cache','User-Agent':'Mouse152-public-verifier'}),timeout=15) as f: catalog=f.read().decode()
        if '/downloads/'+DMG in catalog:
            subprocess.run(['curl','-fsSL','--retry','3','--output','verified-site.bin','https://mouse.black/downloads/'+DMG],check=True)
            require(digest('verified-site.bin')==mac['digest'] and Path('verified-site.bin').stat().st_size==mac['size'],'site bytes mismatch');print('Verified site package',DMG);break
    except OSError: pass
    time.sleep(15)
else: raise RuntimeError('Website catalog not refreshed; feeds already verified')


