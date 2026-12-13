#!/usr/bin/env python3
"""Windows 6.0.89 single-channel publisher. No rebuilds or historical asset changes."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tempfile
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
SOURCE_REPO = 'jeep-jim/OSMINOG'
SOURCE_WORKFLOW = '.github/workflows/mouse-windows-ui89.yml'
RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
REGISTRY = '1a22d80db1f796fc63c96c9e4d13c79c2b73edbc'
MAC_PUBLISHER = 'fa877096fe2fae9da220429c34a1a8fdc52229c5'
MAC_FEED_BLOB = '31f993d89f12d56cc03eef95b61ad94f9e8aeea0'
MAC_PACKAGE = {'sha256': 'abd8ecfaf17ac606235aad1cb074154c76e1e72302c2862da093d8dc750943f2', 'size': 185073153}
PIN_SHA256 = 'cb87bb8ef784abf59bdf23deda60742463d66f63db24036a82d4e1398bf870a4'
WORKFLOW = '.github/workflows/publish-mouse689-windows.yml'
VERSION = '6.0.89'
PACKAGE = 'Mouse-Browser-6.0.89-Windows-x64.exe'
TAG = 'mouse-windows-v6.0.89-x64'
FEED = 'platforms/windows/mouse-x64/latest.json'
PROTECTED_FEEDS = (FEED, 'channels/mouse/macos-arm64.json', 'platforms/linux/mouse-x64/latest.json',
                   'channels/mouse/home-android.json', 'platforms/android/mouse-tv/latest.json')
KINDS = {'windows': {'tag': TAG}}
BASE = f'repos/{RELEASE_REPO}'
BRANCH = 'mouse/publish89-windows-ai-windows'
PREDECESSOR_TAG_COMMITS = {
    'quadro-macos-v6.0.89-arm64': MAC_PUBLISHER,
    'quadro-macos-v6.0.88-arm64': '5062c9281f7b46747026df21727ea4fe4113e518',
    'mouse-windows-v6.0.88-x64': '2ad5a4f863a9bbfad0b38971d0692181afbd5566',
    'quadro-macos-v6.0.87-arm64': '363d882e42477512e7314e0e4086099f58920780',
    'mouse-windows-v6.0.87-x64': '8425739940bf158715a8a1ee2aae586545ccbe22',
    'quadro-macos-v6.0.86-arm64': '92bbb9b9e80de8e959bfbd961d82ded90c176d7b',
    'mouse-windows-v6.0.86-x64': '22bbdadd398ae01e8010205cb5e485e33938db90',
}
NOTES = """В обычном окне чата включите «Доступ к Дому» и нажмите «Показать окна». В беседу передаются названия и сайты разрешённых окон. Для чтения страницы нажмите «Поручить». В режиме «Только чтение» поручение сразу получает свежий список.
Переключатель доступа появился и в режиме ИИ Google Поиска. На обычной странице поиска доступ остаётся закрыт.
Mouse распознаёт поле ввода Алисы и сообщает, если передаче мешает черновик. Для ответа на поручение Mouse просит обычный текст и отклоняет старые JSON-команды, в том числе в DeepSeek.
Обновление с версии 6.0.88 проверено через настройки на тестовом канале. Установщик Windows x64 без подписи Authenticode."""


def required_jobs(pin):
    return {'ui','native'}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def identity(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Expected ordinary file: ' + str(path))
    return {'size': path.stat().st_size, 'sha256': sha(path)}


def read(path):
    def unique(pairs):
        record = dict(pairs)
        require(len(record) == len(pairs), 'Duplicate JSON field')
        return record
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique)


def exact_sha(value, length=64):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{' + str(length) + '}', value) is not None


def safe_name(name):
    require(isinstance(name, str) and name and '\\' not in name and '\x00' not in name,
            'Unsafe archive member')
    parts = name.split('/')
    require(not name.startswith('/') and all(part not in ('', '.', '..') and ':' not in part for part in parts),
            'Unsafe archive member: ' + name)
    return PurePosixPath(name)


def validate_file_pin(item):
    require(isinstance(item, dict) and set(item) == {'size', 'sha256'}
            and type(item['size']) is int and 0 < item['size'] <= 2 * 1024**3
            and exact_sha(item['sha256']), 'Exact bounded file identity required')


def api(endpoint, method='GET', data=None, missing=False):
    require(method in ('GET', 'POST', 'PATCH'), 'Historical release/asset deletion is forbidden')
    command = ['gh', 'api', endpoint, '--method', method]
    if data is not None:
        command += ['--input', '-']
    attempts = 3 if method == 'GET' else 1
    for attempt in range(attempts):
        result = subprocess.run(command, input=json.dumps(data) if data is not None else None,
                                text=True, capture_output=True, timeout=90)
        transient = result.returncode != 0 and re.search(r'\bHTTP (502|503|504)\b', result.stderr)
        if not transient or attempt == attempts - 1:
            break
        time.sleep(attempt + 1)
    if missing and result.returncode and 'HTTP 404' in result.stderr:
        return None
    require(result.returncode == 0, 'GitHub API request failed: ' + endpoint + ': ' + result.stderr[-1200:])
    return json.loads(result.stdout)


def verify_handoff(job):
    steps = [step for step in job.get('steps', []) if step.get('name') == 'Ordinary AI window handoff']
    require(len(steps) == 1 and steps[0].get('status') == 'completed'
            and steps[0].get('conclusion') == 'success',
            'Ordinary AI window handoff was missing, skipped, incomplete or failed')


def source_provenance(pin):
    base = f'repos/{SOURCE_REPO}/actions'
    run = api(f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}')
    require(run['id'] == pin['run'] and run['run_attempt'] == pin['attempt'] and run['head_sha'] == pin['source']
            and run['head_branch'] == pin['branch'] and run['path'] == SOURCE_WORKFLOW
            and run['event'] == 'push'
            and run['repository']['full_name'] == SOURCE_REPO and run['head_repository']['full_name'] == SOURCE_REPO
            and run['status'] == 'completed' and run['conclusion'] == 'success',
            'Source run identity or lifecycle differs from the reviewed source')
    workflow = api(f'repos/{SOURCE_REPO}/contents/{SOURCE_WORKFLOW}?ref={pin["source"]}')
    require(workflow.get('type') == 'file' and workflow.get('encoding') == 'base64'
            and hashlib.sha256(base64.b64decode(''.join(workflow['content'].split()), validate=True)).hexdigest() == pin['workflowSha256'],
            'Source workflow bytes differ from the reviewed run')
    require(set(pin['jobs']) == required_jobs(pin), 'Scoped source gates are incomplete')
    result = {'scope': pin['scope'], 'run': run, 'jobs': {}, 'artifacts': {}}
    for key, expected in pin['jobs'].items():
        job = api(f'{base}/jobs/{expected["id"]}')
        require(job['id'] == expected['id'] and job['name'] == expected['name'] and job['labels'] == [expected['runner']]
                and job['run_id'] == pin['run'] and job['run_attempt'] == pin['attempt'] and job['head_sha'] == pin['source']
                and job['status'] == 'completed' and job['conclusion'] == 'success', 'Native source job mismatch: ' + key)
        if key == 'ui':
            verify_handoff(job)
        result['jobs'][key] = job
    for key, expected in pin['artifacts'].items():
        item = api(f'{base}/artifacts/{expected["id"]}')
        verify_artifact_record(item, expected, run, result['jobs'][expected['job']])
        result['artifacts'][key] = item
    return result


def verify_artifact_record(item, expected, run, job):
    require(item['id'] == expected['id'] and item['name'] == expected['name'] and item['expired'] is False
            and item['size_in_bytes'] == expected['size'] and item['digest'] == 'sha256:' + expected['sha256'],
            'Artifact REST identity differs')
    binding = item['workflow_run']
    require(binding['id'] == run['id'] and binding['head_sha'] == run['head_sha']
            and binding['repository_id'] == run['repository']['id']
            and binding['head_repository_id'] == run['head_repository']['id'], 'Artifact source/repository differs')
    require(job['started_at'] <= item['created_at'] <= item['updated_at'] <= job['completed_at'],
            'Artifact was not created in its exact successful job')


def download_artifact(repo, item, output):
    output = Path(output)
    require(not output.exists(), 'Download destination already exists')
    with output.open('xb') as stream:
        subprocess.run(['gh', 'api', f'repos/{repo}/actions/artifacts/{item["id"]}/zip'],
                       stdout=stream, check=True, timeout=1200)
    require(identity(output) == {key: item[key] for key in ('size', 'sha256')}, 'Downloaded archive bytes differ')


def extract(archive, output, files=None):
    output = Path(output)
    require(not output.exists(), 'Extraction destination already exists')
    with zipfile.ZipFile(archive) as bundle:
        members = bundle.infolist()
        require(0 < len(members) <= 10000, 'Unexpected archive member count')
        names = [member.filename for member in members]
        require(len(set(names)) == len(names) and len({name.casefold() for name in names}) == len(names),
                'Duplicate archive member')
        total = 0
        for member in members:
            safe_name(member.filename.rstrip('/') if member.is_dir() else member.filename)
            require(not member.flag_bits & 1 and not stat.S_ISLNK(member.external_attr >> 16), 'Encrypted or linked archive member')
            require(stat.S_IFMT(member.external_attr >> 16) in (0, stat.S_IFREG, stat.S_IFDIR), 'Special archive member')
            require(member.file_size <= 1024**3, 'Oversized archive member')
            total += member.file_size
        require(total <= 3 * 1024**3, 'Oversized expanded archive')
        ordinary = [member for member in members if not member.is_dir()]
        if files is not None:
            require({member.filename for member in ordinary} == set(files), 'Candidate archive members differ')
        output.mkdir(parents=True)
        for member in ordinary:
            target = output.joinpath(*safe_name(member.filename).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(member) as source, target.open('xb') as destination:
                shutil.copyfileobj(source, destination, length=1024 * 1024)
            require(target.stat().st_size == member.file_size, 'Expanded size differs')
            if files is not None:
                require(identity(target) == files[member.filename], 'Candidate member hash differs: ' + member.filename)


def registry_state():
    base = f'repos/{RELEASE_REPO}'
    ref = api(f'{base}/git/ref/heads/main')
    require(ref['ref'] == 'refs/heads/main' and ref['object']['type'] == 'commit', 'Expected main branch')
    commit = ref['object']['sha']
    record = api(f'{base}/git/commits/{commit}')
    require(record.get('sha') == commit and exact_sha(record.get('tree', {}).get('sha'), 40), 'Exact main commit tree required')
    tree = api(f'{base}/git/trees/{record["tree"]["sha"]}?recursive=1')
    require(tree.get('sha') == record['tree']['sha'] and tree.get('truncated') is False, 'Complete canonical release tree required')
    blobs = {item['path']: item['sha'] for item in tree['tree'] if item['type'] == 'blob'}
    leaves = {item['path']: [item['mode'], item['type'], item['sha']] for item in tree['tree'] if item['type'] != 'tree'}
    require(all(path in blobs for path in PROTECTED_FEEDS), 'Protected feeds missing')
    return {'commit': commit, 'tree': tree['sha'], 'blobs': blobs, 'leaves': leaves}


def anonymous_asset(url, expected):
    # A just-published asset may not yet be visible on all CDN edges. Retry
    # only transient anonymous reads, never writes or integrity failures.
    for attempt in range(4):
        try:
            return fetch_public_asset(url, expected)
        except urllib.error.HTTPError as error:
            if attempt == 3 or error.code not in (404, 502, 503, 504):
                raise
            error.close()
        except (TimeoutError, ConnectionError):
            if attempt == 3:
                raise
        time.sleep(2 ** (attempt + 1))


def fetch_public_asset(url, expected):
    validate_file_pin(expected)
    parsed = urllib.parse.urlsplit(url)
    require(parsed.scheme == 'https' and parsed.hostname == 'github.com' and parsed.path.startswith('/' + RELEASE_REPO + '/releases/download/'), 'Unexpected public asset URL')
    request = urllib.request.Request(url, headers={'User-Agent': 'Mouse89-public-delivery', 'Cache-Control': 'no-cache'})
    digest, size = hashlib.sha256(), 0
    with urllib.request.urlopen(request, timeout=60) as response:
        destination = urllib.parse.urlsplit(response.geturl())
        require(response.status == 200 and destination.scheme == 'https'
                and (destination.hostname in ('github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com')
                     or destination.hostname.endswith('.githubusercontent.com')), 'Unexpected public download destination')
        deadline = time.monotonic() + 900
        while True:
            require(time.monotonic() < deadline, 'Public download exceeded total timeout')
            block = response.read1(1024 * 1024)
            if not block:
                break
            size += len(block)
            require(size <= expected['size'], 'Public asset is oversized')
            digest.update(block)
    require({'size': size, 'sha256': digest.hexdigest()} == expected, 'Anonymous public bytes differ')
    return {'url': url, **expected, 'anonymousFullGet': True}


def upload_asset(release_id, file):
    name = Path(file).name
    endpoint = f'https://uploads.github.com/repos/{RELEASE_REPO}/releases/{release_id}/assets?name=' + urllib.parse.quote(name, safe='')
    subprocess.run(['gh', 'api', '--method', 'POST', endpoint, '-H', 'Content-Type: application/octet-stream',
                    '--input', str(file), '--silent'], check=True, timeout=1200)


def verify_release(release, kind, publisher, payload, draft):
    definition = KINDS[kind]
    require(release['tag_name'] == definition['tag'] and release['target_commitish'] == publisher
            and release['draft'] is draft and release['prerelease'] is True, 'Release identity differs')
    assets = release['assets']
    require(len(assets) == len(payload) and {item['name'] for item in assets} == set(payload), 'Release payload differs')
    for asset in assets:
        expected = payload[asset['name']]
        prefix = f'https://github.com/{RELEASE_REPO}/releases/download/'
        canonical_url = prefix + definition['tag'] + '/' + asset['name']
        draft_url = (draft and isinstance(asset['browser_download_url'], str)
                     and re.fullmatch(re.escape(prefix) + r'untagged-[a-f0-9]{20}/'
                                      + re.escape(asset['name']), asset['browser_download_url']) is not None)
        require(asset['state'] == 'uploaded' and asset['size'] == expected['size']
                and asset['digest'] == 'sha256:' + expected['sha256']
                and (asset['browser_download_url'] == canonical_url or draft_url), 'Release asset hash/URL differs')


def validate_release_tag(ref, tag, publisher):
    require(exact_sha(publisher, 40) and ref.get('ref') == 'refs/tags/' + tag
            and ref.get('object', {}).get('type') == 'commit'
            and ref['object'].get('sha') == publisher, 'Published tag differs from the exact publisher commit')


def verify_protected_macos(release):
    tag = 'quadro-macos-v6.0.89-arm64'
    name = 'Mouse-Browser-6.0.89-mac-arm64.dmg'
    url = f'https://github.com/{RELEASE_REPO}/releases/download/{tag}/{name}'
    files = [item for item in release['assets'] if item['name'] == name]
    require(release['tag_name'] == tag and release['draft'] is False and len(files) == 1
            and files[0]['state'] == 'uploaded' and files[0]['browser_download_url'] == url
            and files[0]['size'] == MAC_PACKAGE['size'] and files[0]['digest'] == 'sha256:' + MAC_PACKAGE['sha256'],
            'The published Mac installer must match the reviewed Mac89 feed')


def snapshot():
    state = registry_state()
    for tag, publisher in PREDECESSOR_TAG_COMMITS.items():
        validate_release_tag(api(f'{BASE}/git/ref/tags/{tag}'), tag, publisher)
    feeds = {
        FEED: 'd903fbf048a206990ffb2a2c32c6974df5781415',
        'channels/mouse/macos-arm64.json': MAC_FEED_BLOB,
        'platforms/linux/mouse-x64/latest.json': 'a2785eb072ab4e564d063e5618c2f5fb8c516da6',
        'channels/mouse/home-android.json': '5c32be7398e8d8d6dd360633aac2574a97bab6be',
        'platforms/android/mouse-tv/latest.json': 'c3c8e6fd5a6e8ecd82cb2c8f09c83b0d35b977ea',
        'registry.json': '559af7cf5589dbbd7ef5d700341a93ac7e7caea8',
    }
    require(state['commit'] == REGISTRY and all(state['blobs'].get(k) == v for k,v in feeds.items()),
            'Release state has advanced. Inspect the new versions first.')
    verify_protected_macos(api(f'{BASE}/releases/tags/quadro-macos-v6.0.89-arm64'))
    return state


def verify_pin(pin):
    encoded = json.dumps(pin, sort_keys=True, separators=(',', ':')).encode('utf-8')
    require(pin.get('readiness') == 'READY' and hashlib.sha256(encoded).hexdigest() == PIN_SHA256
            and exact_sha(REGISTRY, 40) and exact_sha(MAC_FEED_BLOB, 40) and exact_sha(MAC_PUBLISHER, 40),
            'Require reviewed Windows89 source and pre-activation registry')
    validate_file_pin(MAC_PACKAGE)
    require(pin['branch'] == 'mouse/windows89-ai-windows' and pin['scope'] == 'windows'
            and pin['jobs']['native']['runner'] == 'windows-2022' and pin['jobs']['ui']['runner'] == 'ubuntu-24.04'
            and exact_sha(pin['source'],40) and set(pin['artifacts']) == {'installer','proof'}, 'Pin scope')
    validate_file_pin(pin['package'])
    require(exact_sha(pin['workflowSha256']) and set(pin['jobs']) == required_jobs(pin)
            and all(type(pin[k]) is int and pin[k] > 0 for k in ('run', 'attempt')), 'Run identity')
    for group in (pin['jobs'],pin['artifacts']):
        require(all(type(v['id']) is int and v['id'] > 0 for v in group.values())
                and len({v['id'] for v in group.values()}) == len(group), 'Job or artifact identity')
    for item in pin['artifacts'].values():
        validate_file_pin({k: item[k] for k in ('sha256','size')})


def checked_package(pin, work):
    verify_pin(pin)
    result = source_provenance(pin)
    print('Verified source and jobs', pin['source'],pin['run'],flush=True)
    for key,label in [('installer','x64-candidate'),('proof','checks')]:
        item = pin['artifacts'][key]
        require(item['job']=='native' and item['name']==f'mouse89-windows-{label}-{pin["attempt"]}', 'Wrong artifact')
        archive = work / (key+'.zip')
        download_artifact(SOURCE_REPO,item,archive)
        if key=='installer':
            extract(archive,work/'release',{PACKAGE:pin['package']})
        else:
            with zipfile.ZipFile(archive) as z:
                summaries = [i for i in z.infolist() if i.filename in ('win89-upgrade/summary.json','summary.json')]
                require(len(summaries)==1 and summaries[0].file_size<65536, 'Need one bounded native summary')
                proof=json.loads(z.read(summaries[0]))
                require(proof['ok'] is True and proof['actual88UpgradeVerified'] is True and proof['fixtureTransportOnly'] is True
                        and proof['physicalUserDeviceVerified'] is False and proof['publicChannelDownloadVerified'] is False
                        and proof['automaticRelaunch'] is True and proof['profileReadBack'] is True
                        and proof['updateButtonVerified'] is True and proof['phase']=='complete'
                        and proof['schema']==1 and proof['version']==VERSION
                        and proof['platform']=='win32' and proof['arch']=='x64'
                        and proof['predecessorSource']=='5b1b51542fac39941728ba4e7e281f492301ef9b'
                        and proof['predecessorSHA256']=='7c59e07ba79bb0654e31c79e73861496c74cc68acdb081b359e3e16a2c9288d1'
                        and all(proof['preserved'].get(field) is True for field in (
                            'cookiePreserved','localStoragePreserved','bookmarkPreserved','tabPreserved','preferencesPreserved'))
                        and proof['fromVersion']=='6.0.88' and proof['toVersion']==VERSION and proof['source']==pin['source']
                        and int(proof['runId'])==pin['run'] and int(proof['attempt'])==pin['attempt']
                        and proof['package']==dict(name=PACKAGE,**pin['package'])
                        and proof['nativeInputs']==['#settings-button','#settings-sidebar-update','#update-download','#update-install'],
                        'Missing real pre-release settings upgrade')
    require(result['jobs']['native']['conclusion']=='success', 'Windows gate failed')
    print('MOUSE_WIN89_EXACT_CANDIDATE',json.dumps(pin['package']),flush=True)
    return work/'release'/PACKAGE


def activate(before, pin, release, publisher):
    feed = dict(schema=1,version=VERSION,platform='win32',arch='x64',
                url=f'https://github.com/{RELEASE_REPO}/releases/download/{TAG}/{PACKAGE}',
                size=pin['package']['size'],digest='sha256:'+pin['package']['sha256'],publishedAt=release['published_at'],
                prerelease=True,source=pin['source'],sourceRun=pin['run'],sourceAttempt=pin['attempt'],
                publisher=publisher,freshPublisherInstallVerified=True,physicalPhoneVerified=False,
                fullAcceptance=False,notes=NOTES)
    text = json.dumps(feed,ensure_ascii=False,indent=2)+'\n'
    data = text.encode('utf-8')
    blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    require(snapshot()==before, 'Release registry changed')
    tree = api(f'{BASE}/git/trees','POST',{'base_tree':before['tree'],'tree':[dict(path=FEED,mode='100644',type='blob',content=text)]})
    commit=api(f'{BASE}/git/commits','POST',{'message':'Activate Windows 6.0.89 for Mouse Settings and mouse.black',
                                            'tree':tree['sha'],'parents':[before['commit']]})
    require(api(f'{BASE}/git/ref/heads/main')['object']['sha']==before['commit'],'Main changed')
    api(f'{BASE}/git/refs/heads/main','PATCH',{'sha':commit['sha'],'force':False})
    after=registry_state()
    expected={**before['leaves'],FEED:['100644','blob',blob]}
    require(after['commit']==commit['sha'] and after['leaves']==expected,'Post-activation registry differs')
    print('MOUSE_WIN89_ACTIVE',commit['sha'],blob,json.dumps(feed),flush=True)


def publish(before, pin, exe, publisher):
    require(api(f'{BASE}/releases/tags/{TAG}',missing=True) is None
            and api(f'{BASE}/git/ref/tags/{TAG}',missing=True) is None,'Existing tag or release. Inspect first.')
    notes = 'Mouse 6.0.89 — Windows x64\n\n'+NOTES+'\n\n'+f'https://github.com/{SOURCE_REPO}/actions/runs/{pin["run"]}\n'
    root=exe.parent
    (root/'README-Mouse-6.0.89.txt').write_text(notes,encoding='utf-8')
    (root/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.name+'\n' for p in sorted(root.iterdir())))
    payload={p.name:identity(p) for p in root.iterdir()}
    require(payload[PACKAGE]==pin['package'] and len(payload)==3,'Unexpected bytes in release')
    draft=api(f'{BASE}/releases','POST',dict(tag_name=TAG,target_commitish=publisher,name='Mouse 6.0.89 — Windows x64',
                                       body=notes,draft=True,prerelease=True,make_latest='false'))
    endpoint=f'{BASE}/releases/{draft["id"]}'
    print('Draft ID',draft['id'],flush=True)
    for name in payload:
        upload_asset(draft['id'],root/name)
    verify_release(api(endpoint),'windows',publisher,payload,True)
    require(snapshot()==before,'Main changed before publishing')
    release=api(endpoint,'PATCH',dict(draft=False,prerelease=True,make_latest='false'))
    verify_release(release,'windows',publisher,payload,False)
    validate_release_tag(api(f'{BASE}/git/ref/tags/{TAG}'),TAG,publisher)
    for item in release['assets']:
        print('Verified public asset',anonymous_asset(item['browser_download_url'],payload[item['name']]),flush=True)
    verify_release(api(endpoint),'windows',publisher,payload,False)
    activate(before,pin,release,publisher)


def main():
    action, directory=sys.argv[1:]
    pin=read(Path(__file__).with_name('mouse689-windows-pin.json'))
    verify_pin(pin)
    publisher=os.environ['GITHUB_SHA']
    require(os.environ['GITHUB_REPOSITORY']==RELEASE_REPO and os.environ['GITHUB_EVENT_NAME']=='push'
            and os.environ['GITHUB_WORKFLOW_REF']==RELEASE_REPO+'/'+WORKFLOW+'@refs/heads/'+BRANCH
            and os.environ['GITHUB_REF']=='refs/heads/'+BRANCH and exact_sha(publisher,40),'Wrong publisher')
    require(action in ('prepare','publish'),'Unknown action')
    before=snapshot()
    work=Path(directory)
    work.mkdir(parents=True,exist_ok=False)
    exe=checked_package(pin,work)
    if action=='publish':
        require(sys.platform=='linux' and os.environ['FRESH_INSTALL_SHA256']==pin['package']['sha256'],
                'A separate Windows installation of the exact candidate must pass')
        publish(before,pin,exe,publisher)


if __name__=='__main__':
    main()
