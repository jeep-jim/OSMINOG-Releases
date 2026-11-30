#!/usr/bin/env python3
"""Publish the explicitly requested Mac47 preview to its existing update channel."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import urllib.parse
import urllib.request
import zipfile

SOURCE_REPO = 'jeep-jim/OSMINOG'
RELEASE_REPO = 'jeep-jim/OSMINOG-Releases'
SOURCE = 'f0e0e019b80a84c11da45c91474c95b0b5fe4556'
RUN, ATTEMPT, JOB, ARTIFACT = 46424345273, 1, 141868155616, 15385145667
ARCHIVE_SIZE = 283962876
ARCHIVE_SHA = 'f1444c80770b050d144d9c40643229a743294a4f36a4c63da21298a81ec7b281'
VERSION = '6.0.47'
TAG = 'quadro-macos-v6.0.47-arm64'
TITLE = 'Mouse 6.0.47 — предварительное обновление по запросу владельца'
DMG = 'Mouse-Browser-6.0.47-mac-arm64.dmg'
ZIP = 'Mouse-Browser-6.0.47-mac-arm64.zip'
ALIAS = 'Quadro-Browser-6.0.47-mac-arm64.dmg'
FILES = {
    DMG: (142252821, '4d7a927c793750cf375e15fb03132369a6023b4b1ba3b8752aabdf2983d4c32e'),
    ZIP: (142288167, 'f1529013cad61810c0e693715400a6e5c87c3b1de64d9e09339ce784189898be'),
    'SHA256SUMS.txt': (202, '21707bf712dbd25fa54283e5a0ac87dfc0461c6ec776c4eacbc247990d0981de'),
    'mouse-build.json': (37407, 'badd4c18d03cb824eeb32f23b68d36f322b691114b64c361fbb220500dc62442'),
}
PAYLOAD = (DMG, ZIP, ALIAS, 'SHA256SUMS.txt', 'mouse-build.json')
CHANNEL_PATH = 'channels/mouse/macos-arm64.json'
CHANNEL_URL = f'https://raw.githubusercontent.com/{RELEASE_REPO}/main/{CHANNEL_PATH}'
BASE_CHANNEL = {
    'schema': 1, 'platform': 'darwin', 'arch': 'arm64', 'version': '6.0.46',
    'url': f'https://github.com/{RELEASE_REPO}/releases/download/quadro-macos-v6.0.46-arm64/Mouse-Browser-6.0.46-mac-arm64.dmg',
    'size': 132906840,
    'digest': 'sha256:3891072a05cebe2e571f669150dfb0911b039942ec80e8465372e562a56c89cb',
    'publishedAt': '2026-11-29T18:24:39Z',
}
NOTES = f'''Предварительное обновление опубликовано по явному запросу владельца: включить доступную сборку в обновление приложения и на mouse.black сейчас, продолжив полную приёмку отдельно.

Неизменённые DMG и ZIP из source `{SOURCE}`, [source run {RUN}](https://github.com/{SOURCE_REPO}/actions/runs/{RUN}), attempt {ATTEMPT}, native job {JOB}, artifact {ARTIFACT}. Исходный native CI на macOS15 завершился успешно. В пакет включены перенос открытия выбора языка на завершённый click и ограниченное дополнение русского словаря словом «ладно».

В этом source проверено реальное обновление46→47 с перезапуском и сохранением native profile/keychain, cookies, localStorage, закладки, вкладки и настроек; независимое чтение исходных raw receipts прошло. Это owned fixture: реальные внешние входы владельца и его физический телефон не проверялись. Live DeepSeek composer этим результатом не проверен.

Полная свежая installed-приёмка именно этого пакета в publisher на macOS26 ещё не завершена. `fullAcceptance: false`. Предыдущий fresh run46416514398 относился к более раннему source3e16 и остановился на trusted click выбора языка; его отказ не объявляется PASS. Публикация по текущему запросу владельца не меняет обычные acceptance predicates и не утверждает прохождение незавершённых проверок.

Mac arm64, ad-hoc подпись, без Developer ID/нотариализации. Релиз остаётся prerelease. Для совместимости установленного приложения используется существующий тег `{TAG}` и Mac feed; Windows/Linux не меняются. DMG alias `Quadro-Browser` побайтно совпадает с Mouse DMG. `mouse-build.json` сохранён из source artifact; release checksum-файл содержит исходные DMG/ZIP и этот alias. Исходный checksum-файл и его hash зафиксированы в provenance receipt.
'''


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def gh_api(endpoint, method='GET', payload=None, missing=False):
    command = ['gh', 'api', endpoint, '--method', method]
    if payload is not None:
        command += ['--input', '-']
    result = subprocess.run(command, input=None if payload is None else json.dumps(payload), text=True, capture_output=True, timeout=90)
    if missing and result.returncode and 'HTTP 404' in result.stderr:
        return None
    require(result.returncode == 0, f'GitHub API failed for {endpoint}: {result.stderr}')
    return json.loads(result.stdout)


def source_provenance():
    base = f'repos/{SOURCE_REPO}/actions'
    run = gh_api(f'{base}/runs/{RUN}/attempts/{ATTEMPT}')
    job = gh_api(f'{base}/jobs/{JOB}')
    artifact = gh_api(f'{base}/artifacts/{ARTIFACT}')
    require(run['id'] == RUN and run['run_attempt'] == ATTEMPT and run['head_sha'] == SOURCE, 'Source run identity mismatch')
    require(run['repository']['full_name'] == SOURCE_REPO and run['head_repository']['full_name'] == SOURCE_REPO, 'Source repository mismatch')
    require(run['event'] == 'push' and run['path'] == '.github/workflows/mouse-macos.yml', 'Source workflow mismatch')
    require(run['status'] == 'completed' and run['conclusion'] == 'success', 'Source run is not successful')
    require(job['id'] == JOB and job['run_id'] == RUN and job['run_attempt'] == ATTEMPT and job['head_sha'] == SOURCE, 'Native job identity mismatch')
    require(job['name'] == 'mouse-arm64' and job['status'] == 'completed' and job['conclusion'] == 'success' and 'macos-15' in job['labels'], 'Native Mac15 job is not successful')
    require(artifact['id'] == ARTIFACT and artifact['name'] == 'mouse-arm64-candidate' and not artifact['expired'], 'Candidate artifact identity mismatch')
    require(artifact['size_in_bytes'] == ARCHIVE_SIZE and artifact['digest'] == 'sha256:' + ARCHIVE_SHA, 'Candidate REST size/digest mismatch')
    binding = artifact['workflow_run']
    require(binding['id'] == RUN and binding['head_sha'] == SOURCE and binding['repository_id'] == run['repository']['id'] and binding['head_repository_id'] == run['head_repository']['id'], 'Artifact run/source binding mismatch')
    require(job['started_at'] <= artifact['created_at'] <= artifact['updated_at'] <= job['completed_at'], 'Artifact/native-job time binding mismatch')
    return {'run': run, 'job': job, 'artifact': artifact}


def verify_archive(archive, out):
    require(archive.stat().st_size == ARCHIVE_SIZE and digest(archive) == ARCHIVE_SHA, 'Candidate archive bytes mismatch')
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        require(len(entries) == 4 and {x.filename for x in entries} == set(FILES), 'Expected four unique, exact archive members')
        for entry in entries:
            mode = entry.external_attr >> 16
            require(not entry.is_dir() and not entry.flag_bits & 1 and not stat.S_ISLNK(mode) and stat.S_IFMT(mode) in (0, stat.S_IFREG), 'Unsafe archive member')
            require(entry.file_size == FILES[entry.filename][0], 'Archive member size mismatch')
            h = hashlib.sha256()
            with (out / entry.filename).open('xb') as destination, bundle.open(entry) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(chunk)
                    destination.write(chunk)
            require(h.hexdigest() == FILES[entry.filename][1], 'Archive member SHA mismatch')
    build = json.loads((out / 'mouse-build.json').read_text())
    expected = {'version': VERSION, 'source': SOURCE, 'runId': str(RUN), 'runAttempt': str(ATTEMPT), 'arch': 'arm64', 'platform': 'darwin', 'signing': 'ad-hoc', 'notarized': False}
    require(all(build.get(k) == v for k, v in expected.items()), 'Build/source/attempt/platform identity mismatch')
    sums = (out / 'SHA256SUMS.txt').read_text()
    require(sums == ''.join(f'{FILES[name][1]}  {name}\n' for name in (DMG, ZIP)), 'Source checksum ledger mismatch')
    return {'archiveBytes': ARCHIVE_SIZE, 'archiveSHA256': ARCHIVE_SHA, 'safeMembers': 4, 'allMembersCRCAndSHA256Verified': True,
            'members': {name: {'bytes': size, 'sha256': sha} for name, (size, sha) in FILES.items()},
            'sourceChecksumLedger': {'bytes': FILES['SHA256SUMS.txt'][0], 'sha256': FILES['SHA256SUMS.txt'][1], 'text': sums}}


def prepare_payload(out):
    original = (out / 'SHA256SUMS.txt').read_bytes()
    require(len(original) == FILES['SHA256SUMS.txt'][0] and hashlib.sha256(original).hexdigest() == FILES['SHA256SUMS.txt'][1], 'Original checksum bytes changed')
    (out / 'source-SHA256SUMS.txt').write_bytes(original)
    os.link(out / DMG, out / ALIAS)
    require((out / ALIAS).stat().st_size == FILES[DMG][0] and digest(out / ALIAS) == FILES[DMG][1], 'Legacy DMG alias differs')
    (out / 'SHA256SUMS.txt').write_bytes(original + f'{FILES[DMG][1]}  {ALIAS}\n'.encode())
    return {name: {'size': (out / name).stat().st_size, 'digest': 'sha256:' + digest(out / name)} for name in PAYLOAD}


def require_unused_tag(base):
    for page in range(1, 21):
        releases = gh_api(f'{base}/releases?per_page=100&page={page}')
        require(all(item['tag_name'] != TAG for item in releases), 'Canonical47 release/draft already exists; refusing overwrite')
        if len(releases) < 100:
            break
    else:
        raise ValueError('Release collection exceeds the bounded safety check')
    require(gh_api(f'{base}/releases/tags/{TAG}', missing=True) is None, 'Canonical47 release already exists')
    require(gh_api(f'{base}/git/ref/tags/{TAG}', missing=True) is None, 'Canonical47 tag already exists; it will not be moved')


def upload_asset(release_id, path):
    url = f'https://uploads.github.com/repos/{RELEASE_REPO}/releases/{release_id}/assets?name=' + urllib.parse.quote(path.name, safe='')
    request = urllib.request.Request(url, data=path.read_bytes(), method='POST', headers={
        'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Content-Type': 'application/octet-stream',
        'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28',
    })
    with urllib.request.urlopen(request, timeout=300) as response:
        asset = json.load(response)
    require(asset['name'] == path.name and asset['state'] == 'uploaded', 'Unexpected uploaded asset identity')


def verify_release(release, publisher, payload, draft):
    require(type(release.get('id')) is int and release['id'] > 0, 'Invalid release ID')
    require(release.get('tag_name') == TAG and release.get('target_commitish') == publisher, 'Release identity mismatch')
    require(release.get('draft') is draft and release.get('prerelease') is True and release.get('body') == NOTES, 'Release status/notes mismatch')
    assets = release['assets']
    require(len(assets) == len(PAYLOAD) and {x['name'] for x in assets} == set(PAYLOAD), 'Unexpected release asset set')
    for asset in assets:
        local = payload[asset['name']]
        expected_url = f'https://github.com/{RELEASE_REPO}/releases/download/{TAG}/{asset["name"]}'
        require(asset['state'] == 'uploaded' and asset['size'] == local['size'] and asset.get('digest') == local['digest'] and (draft or asset['browser_download_url'] == expected_url), 'Uploaded asset identity/size/digest mismatch')


def anonymous_dmg(url):
    require(url == f'https://github.com/{RELEASE_REPO}/releases/download/{TAG}/{DMG}', 'Unexpected public DMG URL')
    request = urllib.request.Request(url, headers={'User-Agent': 'Mouse-owner-update-byte-verifier', 'Accept': 'application/octet-stream'})
    h, size = hashlib.sha256(), 0
    # No gh/token/cookies: read every public DMG byte before advancing the feed.
    with urllib.request.urlopen(request, timeout=120) as response:
        require(response.status == 200, 'Anonymous DMG GET failed')
        for chunk in iter(lambda: response.read(1024 * 1024), b''):
            size += len(chunk)
            require(size <= FILES[DMG][0], 'Public DMG exceeds pinned size')
            h.update(chunk)
    require((size, h.hexdigest()) == FILES[DMG], 'Anonymous public DMG bytes mismatch')
    return {'url': url, 'bytes': size, 'sha256': h.hexdigest(), 'anonymousFullGet': True}


def read_channel():
    item = gh_api(f'repos/{RELEASE_REPO}/contents/{CHANNEL_PATH}?ref=main')
    require(item.get('type') == 'file' and item.get('path') == CHANNEL_PATH and item.get('encoding') == 'base64', 'Unexpected Mac channel object')
    raw = base64.b64decode(item['content'])
    require(len(raw) <= 65536, 'Mac channel exceeds limit')
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    require(item['sha'] == blob, 'Mac channel blob identity mismatch')
    return {'blob': blob, 'sha256': hashlib.sha256(raw).hexdigest(), 'data': json.loads(raw)}


def channel_payload(release):
    require(isinstance(release.get('published_at'), str) and release['published_at'].endswith('Z'), 'Release publication time is missing')
    asset = next(a for a in release['assets'] if a['name'] == DMG)
    return {'schema': 1, 'platform': 'darwin', 'arch': 'arm64', 'version': VERSION,
            'url': asset['browser_download_url'], 'size': asset['size'], 'digest': asset['digest'],
            'publishedAt': release['published_at'], 'prerelease': True, 'fullAcceptance': False,
            'source': SOURCE, 'sourceRun': RUN}


def activate_channel(before, data):
    current = read_channel()
    require(before['data'] == BASE_CHANNEL and current == before, 'Mac46 channel lease changed; refusing overwrite')
    encoded = base64.b64encode((json.dumps(data, indent=2) + '\n').encode()).decode()
    result = gh_api(f'repos/{RELEASE_REPO}/contents/{CHANNEL_PATH}', 'PUT', {
        'message': 'Activate owner-requested Mouse47 Mac preview update; full acceptance remains pending',
        'branch': 'main', 'sha': before['blob'], 'content': encoded,
    })
    observed = read_channel()
    require(observed['data'] == data and observed['blob'] == result['content']['sha'], 'Mac channel write/readback mismatch')
    return {'path': CHANNEL_PATH, 'url': CHANNEL_URL, 'previous': before, 'current': observed,
            'commit': result['commit']['sha'], 'fullAcceptance': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-archive', type=Path, help='Validate local archive and derived payload only; no network or publication')
    args = parser.parse_args()
    if args.check_archive:
        with tempfile.TemporaryDirectory(prefix='mouse647-owner-update-check-') as temporary:
            out = Path(temporary)
            proof = verify_archive(args.check_archive, out)
            proof['releasePayload'] = prepare_payload(out)
            print(json.dumps(proof, indent=2))
        return
    require(os.environ.get('GITHUB_REPOSITORY') == RELEASE_REPO and os.environ.get('GITHUB_REF') == 'refs/heads/main', 'Publication is restricted to the publisher main branch')
    publisher = os.environ['GITHUB_SHA']
    require(len(publisher) == 40 and all(c in '0123456789abcdef' for c in publisher), 'Publisher commit is not exact')
    out = Path(os.environ['MOUSE_OWNER_UPDATE_OUT'])
    out.mkdir(parents=True, exist_ok=False)
    receipt = {'scope': 'owner-requested-online-macos-preview', 'version': VERSION, 'fullAcceptance': False,
               'freshPublisherInstallVerified': False, 'websiteVerified': False, 'physicalPhoneVerified': False,
               'channelActivated': False, 'source': SOURCE, 'publisher': publisher, 'tag': TAG,
               'provenance': source_provenance()}
    record = lambda: (out / 'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    record()
    archive = out / 'candidate.zip'
    with archive.open('wb') as stream:
        subprocess.run(['gh', 'api', f'repos/{SOURCE_REPO}/actions/artifacts/{ARTIFACT}/zip'], stdout=stream, check=True, timeout=900)
    receipt['verification'] = verify_archive(archive, out)
    archive.unlink()
    payload = prepare_payload(out)
    receipt['releasePayload'] = payload
    before = read_channel()
    require(before['data'] == BASE_CHANNEL, 'Expected unchanged Mac46 channel before publication')
    receipt['previousChannel'] = before
    record()
    base = f'repos/{RELEASE_REPO}'
    require_unused_tag(base)
    release = gh_api(f'{base}/releases', 'POST', {'tag_name': TAG, 'target_commitish': publisher,
                     'name': TITLE, 'body': NOTES, 'draft': True, 'prerelease': True, 'make_latest': 'false'})
    require(type(release.get('id')) is int and release['id'] > 0 and release.get('tag_name') == TAG
            and release.get('target_commitish') == publisher and release['draft'] and release['prerelease']
            and not release['assets'], 'Unexpected initial release identity/state')
    release_id = release['id']
    receipt['draftRelease'] = {'id': release_id, 'url': release['html_url']}
    record()
    for name in PAYLOAD:
        upload_asset(release_id, out / name)
    release = gh_api(f'{base}/releases/{release_id}')
    verify_release(release, publisher, payload, True)
    release = gh_api(f'{base}/releases/{release_id}', 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
    verify_release(release, publisher, payload, False)
    receipt['publishedRelease'] = release
    record()
    receipt['publicDmg'] = anonymous_dmg(next(x['browser_download_url'] for x in release['assets'] if x['name'] == DMG))
    record()
    receipt['channel'] = activate_channel(before, channel_payload(release))
    receipt['channelActivated'] = True
    record()
    print(json.dumps({'release': release['html_url'], 'dmg': receipt['publicDmg'],
                      'channel': receipt['channel'], 'websiteVerified': False, 'fullAcceptance': False}, indent=2))


if __name__ == '__main__':
    main()
