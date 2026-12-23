"""Publish only verified attempt-1 Mouse 6.0.155 bytes. Connector 0.1.0 remains immutable."""
import base64, hashlib, json, os, re, subprocess, time, urllib.request, zipfile
from pathlib import Path
SRC='jeep-jim/OSMINOG'; REPO=SRC+'-Releases'; BASE='repos/'+SRC; ROOT='repos/'+REPO
SOURCE='44dfd99886053087958a179923257c3447c9cfb2'; SOURCE_BRANCH='mouse/candidate155-mac'; RUN=51357432010; OFFICE=51357432054; ATTEMPT=1
PUBLISH_BRANCH='mouse/publish155-mac-1'; SHA=os.environ['GITHUB_SHA']; MAC_FEED='channels/mouse/macos-arm64.json'; CONN_FEED='channels/mouse/connector-macos-arm64.json'
OLD_DIGEST='sha256:ecaa2b5e0f51e41a74156e8450bb2df2ecdb190a28594e63d2cdc0f116251e20'; OLD_SOURCE='4affc700b2236be324a526dcdb88a0f1a75617d5'; CONN_DIGEST='sha256:71d581b0a4c15f74a116f29bdd97cd817a2980abc2f124731c6e2d385a752766'
MAC_TAG='quadro-macos-v6.0.155-arm64'; DMG='Mouse-Browser-6.0.155-mac-arm64.dmg'; APP_ZIP='Mouse-Browser-6.0.155-mac-arm64.zip'
NOTES='Mouse 6.0.155. Для управления Домом доступны личный коннектор ChatGPT и локальный MCP для Claude. Другие ИИ открываются как обычные сайты. Экспериментальный Web AI убран. Исправлены повторное нажатие пробела в видеоплеере и возврат из полноэкранного видео в сетку комнаты. Проверка на устройствах пользователей продолжается.'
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
def verify_run(run,workflow,attempt):
    r=api(f'{BASE}/actions/runs/{run}');require(r['head_sha']==(SOURCE if run==RUN else '44dfd99886053087958a179923257c3447c9cfb2') and r['run_attempt']==attempt and r['event']=='push' and r['path']==workflow and r['head_repository']['full_name']==SRC,'unexpected run identity')
    require(r['conclusion'] in (None,'success'),'source checks failed: '+str(r['conclusion']));return r['conclusion']=='success'
def wait_checks():
    for _ in range(270):
        verify_heads();a=verify_run(RUN,'.github/workflows/candidate155-mac.yml',ATTEMPT);b=verify_run(OFFICE,'.github/workflows/office155-mac.yml',1)
        if a and b: break
        time.sleep(20)
    else: raise RuntimeError('source checks not complete')
    jobs={j['name']:j for j in api(f'{BASE}/actions/runs/{RUN}/jobs')['jobs']}
    require(set(jobs)=={'mac'} and all(j['conclusion']=='success' for j in jobs.values()),'missing jobs')
    require(jobs['mac']['id']==158668539369,'unexpected source job identity')
    for name in ['Verify local connector and new settings tests','Verify Home scope, fallback, document tickets and notebook persistence','Verify mounted Mac package','Fresh install and restart using clean profile','Verify actual published 6.0.154 Update button and preserved profile']:
        require(any(s['name']==name and s['conclusion']=='success' for s in jobs['mac']['steps']),'missing native gate: '+name)
    dual=api(BASE+'/actions/runs/51357454234')
    require(dual['head_sha']=='dbec6cf433e3a79f0b6a16067b4d3390ad39d1a0' and dual['conclusion']=='success','dual MCP test failed')
    office=api(f'{BASE}/actions/runs/{OFFICE}/jobs')['jobs'];require(all(j['conclusion']=='success' for j in office),'Office checks failed')
    require(any('connector152-ui.py' in step['name'] and step['conclusion']=='success' for job in office for step in job['steps']),'compact header and color gate missing')
def get_artifact(name,expected):
    matches=[a for a in api(f'{BASE}/actions/runs/{RUN}/artifacts')['artifacts'] if a['name']==name and not a['expired']]
    require(len(matches)==1,'artifact missing/ambiguous '+name);a=matches[0];require(a['workflow_run']['id']==RUN and a['workflow_run']['head_sha']==SOURCE and re.fullmatch(r'sha256:[a-f0-9]{64}',a['digest'] or ''),'artifact identity')
    require(a['id']==17673467489 and a['digest']=='sha256:b596168372e6509468cca041b0565cb2139e405644efe5e73788161cc66f7489','pinned source artifact mismatch')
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
    f=api(ROOT+'/contents/'+MAC_FEED+'?ref='+ref);o=json.loads(base64.b64decode(f['content']))
    require(o['version']=='6.0.154' and o['digest']==OLD_DIGEST and o['source']==OLD_SOURCE,'Mac channel changed; do not replace concurrent release')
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
        new=api(ROOT+'/git/commits','--method','POST','--input','-',payload={'message':'Publish verified Mouse 6.0.155 macOS','tree':t,'parents':[ref]})['sha']
        result=subprocess.run(['gh','api',ROOT+'/git/refs/heads/main','--method','PATCH','--input','-'],input=json.dumps({'sha':new,'force':False}).encode(),capture_output=True)
        if result.returncode==0:
            for name,data in [(MAC_FEED,mac)]: require(json.loads(base64.b64decode(api(ROOT+'/contents/'+name+'?ref=main')['content']))==data,'feed verification failed')
            print('Verified feeds commit',new);return
        time.sleep(3)
    raise RuntimeError('Concurrent channel update; did not force write')

wait_checks();old_feed('main')
macfiles=get_artifact('mouse155-mac-arm64',[DMG,APP_ZIP])
# Literal byte pins from the completed immutable source-run shasum receipts.
PACKAGE_PINS={"Mouse-Browser-6.0.155-mac-arm64.dmg":"sha256:8a93411b262a6bdc4666bf9b2b6f341317c06e4c10078d6bb12ce728d1170da6","Mouse-Browser-6.0.155-mac-arm64.zip":"sha256:ca7af587787603d6ddeb7061d06fb364cab93f18187ca97e8d263c36e3855df8"}
for name, expected in PACKAGE_PINS.items():
    require(macfiles[name]['digest']==expected,'source-log/package digest mismatch: '+name)
print('Package byte pins',json.dumps(macfiles))
mid=draft_release(MAC_TAG,'Mouse 6.0.155 macOS',macfiles);old_feed('main')
mr,mp=publish(MAC_TAG,mid,macfiles)
mac=dict(schema=1,version='6.0.155',platform='darwin',arch='arm64',**mp[DMG],publishedAt=mr['published_at'],prerelease=True,source=SOURCE,sourceRun=RUN,sourceAttempt=ATTEMPT,publisher=SHA,freshPublisherInstallVerified=True,physicalPhoneVerified=False,fullAcceptance=False,notes=NOTES)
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
