#!/usr/bin/env python3
"""Publish the owner's explicitly requested, unchanged Mac/Port preview only."""
import argparse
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
SOURCE = '3e16f32c015f708a34885743c5d5161826dfd76a'
RUN, ATTEMPT, JOB, ARTIFACT = 46400475947, 1, 141786029703, 15371547840
ARCHIVE_SIZE = 283963025
ARCHIVE_SHA = 'e5745ee48daa61798311f87e314adcc5ac00051fbf7586e6cdb08ecd3c2d42b4'
TAG = 'mouse-macos-v6.0.47-preview-3e16f32'
TITLE = 'Mouse 6.0.47 — предварительная версия для ручной проверки Порта'
DMG = 'Mouse-Browser-6.0.47-mac-arm64.dmg'
FILES = {
    DMG: (142252873, '2877f7d1bf82bf7cc8b330f1130e3779a062c42b32254394d1565cf6651dc35f'),
    'Mouse-Browser-6.0.47-mac-arm64.zip': (142288038, '563b4b37c1d44b4114bacd5d2bcf2978c54b9321678ce2c4b8d4193f7a3e7706'),
    'SHA256SUMS.txt': (202, 'b1f0b0434e7ba156341321b27ed0821d6335f530bfdfabf42d096e386036e7d7'),
    'mouse-build.json': (37408, 'cf975724fdbd6accfbc75f82649a3cc9b5918c9a71b7622514b450ca6f90f42a'),
}
PAYLOAD = (DMG, 'SHA256SUMS.txt', 'mouse-build.json')
NOTES = f'''Предварительная версия опубликована по явному запросу владельца: предоставить существующую сборку как есть для ручной проверки телефона, не ожидая полной приёмки.

Это неизменённый Mac arm64 DMG из source `{SOURCE}`, [source run {RUN}](https://github.com/{SOURCE_REPO}/actions/runs/{RUN}), attempt {ATTEMPT}, job {JOB}, artifact {ARTIFACT}. Исходная Mac15-проверка прошла. Свежая приёмка на Mac26 в [publisher run 46416514398](https://github.com/{RELEASE_REPO}/actions/runs/46416514398) остановилась на trusted click выбора языка (`#settings-language`); полная приёмка и исправленная пересборка остаются незавершёнными. Более поздние исправления chooser и словаря в этот DMG не входят.

Порт: для Android 11+ предусмотрено беспроводное сопряжение ADB через QR в одной сети; USB не является обязательным условием этого сценария. Работа с физическим телефоном владельца пока не проверена. Для iPhone доступен сценарий видео из внешнего окна, не полное управление устройством.

DMG подписан ad-hoc, без Developer ID и нотариализации. Этот отдельный prerelease не обновляет стабильный канал или автоматическое обновление. SHA256 DMG: `{FILES[DMG][1]}`. Приложенные `mouse-build.json` и `SHA256SUMS.txt` сохранены из source artifact; checksum-файл также содержит исходный ZIP, который здесь не публикуется.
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


def gh_api(endpoint, payload=None, missing=False):
    command = ['gh', 'api', endpoint]
    if payload is not None:
        command += ['--method', 'POST' if endpoint.endswith('/releases') else 'PATCH', '--input', '-']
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
    require(run['event'] == 'pull_request' and run['path'] == '.github/workflows/mouse-macos.yml', 'Source workflow mismatch')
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
            destination = (out / entry.filename).open('wb') if entry.filename in PAYLOAD else None
            try:
                with bundle.open(entry) as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                        h.update(chunk)
                        if destination:
                            destination.write(chunk)
            finally:
                if destination:
                    destination.close()
            require(h.hexdigest() == FILES[entry.filename][1], 'Archive member SHA mismatch')
    build = json.loads((out / 'mouse-build.json').read_text())
    expected = {'version': '6.0.47', 'source': SOURCE, 'runId': str(RUN), 'runAttempt': str(ATTEMPT), 'arch': 'arm64', 'platform': 'darwin', 'signing': 'ad-hoc', 'notarized': False}
    require(all(build.get(k) == v for k, v in expected.items()), 'Build/source/attempt/platform identity mismatch')
    sums = (out / 'SHA256SUMS.txt').read_text()
    for name in (DMG, 'Mouse-Browser-6.0.47-mac-arm64.zip'):
        require(f'{FILES[name][1]}  {name}\n' in sums, 'Source checksum ledger mismatch')
    return {'archiveBytes': ARCHIVE_SIZE, 'archiveSHA256': ARCHIVE_SHA, 'safeMembers': 4, 'allMembersCRCAndSHA256Verified': True, 'publishedPayload': {name: {'bytes': FILES[name][0], 'sha256': FILES[name][1]} for name in PAYLOAD}}


def anonymous_dmg(url):
    require(url == f'https://github.com/{RELEASE_REPO}/releases/download/{TAG}/{DMG}', 'Unexpected public DMG URL')
    request = urllib.request.Request(url, headers={'User-Agent': 'Mouse-owner-preview-byte-verifier', 'Accept': 'application/octet-stream'})
    h, size = hashlib.sha256(), 0
    # No gh, token, Authorization header, cookie jar, or HEAD-only substitute.
    with urllib.request.urlopen(request, timeout=120) as response:
        require(response.status == 200, 'Anonymous DMG GET failed')
        for chunk in iter(lambda: response.read(1024 * 1024), b''):
            size += len(chunk)
            require(size <= FILES[DMG][0], 'Public DMG exceeds pinned size')
            h.update(chunk)
    require((size, h.hexdigest()) == FILES[DMG], 'Anonymous public DMG bytes mismatch')
    return {'url': url, 'bytes': size, 'sha256': h.hexdigest(), 'anonymousFullGet': True}


def require_unused_tag(base):
    # A tag endpoint can hide a draft. Inspect the authenticated collection too.
    for page in range(1, 21):
        releases = gh_api(f'{base}/releases?per_page=100&page={page}')
        require(all(item['tag_name'] != TAG for item in releases), 'Preview release/draft already exists; assets will not be overwritten')
        if len(releases) < 100:
            break
    else:
        raise ValueError('Release collection exceeds the bounded safety check')
    require(gh_api(f'{base}/releases/tags/{TAG}', missing=True) is None, 'Preview release already exists; assets will not be overwritten')
    require(gh_api(f'{base}/git/ref/tags/{TAG}', missing=True) is None, 'Preview tag already exists; it will not be moved')


def upload_asset(release_id, path):
    # Address the exact newly created draft, never resolve an upload by tag.
    url = f'https://uploads.github.com/repos/{RELEASE_REPO}/releases/{release_id}/assets?name=' + urllib.parse.quote(path.name, safe='')
    request = urllib.request.Request(url, data=path.read_bytes(), method='POST', headers={
        'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
        'Content-Type': 'application/octet-stream', 'Accept': 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
    })
    with urllib.request.urlopen(request, timeout=300) as response:
        asset = json.load(response)
    require(asset['name'] == path.name and asset['state'] == 'uploaded', 'Unexpected uploaded asset identity')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-archive', type=Path, help='Read-only local archive validation; never publishes')
    args = parser.parse_args()
    if args.check_archive:
        with tempfile.TemporaryDirectory(prefix='mouse647-preview-check-') as temporary:
            print(json.dumps(verify_archive(args.check_archive, Path(temporary)), indent=2))
        return
    require(os.environ.get('GITHUB_REPOSITORY') == RELEASE_REPO and os.environ.get('GITHUB_REF') == 'refs/heads/main', 'Preview publication is restricted to the publisher main branch')
    publisher = os.environ['GITHUB_SHA']
    require(len(publisher) == 40 and all(c in '0123456789abcdef' for c in publisher), 'Publisher commit is not exact')
    out = Path(os.environ['MOUSE_PREVIEW_OUT'])
    out.mkdir(parents=True, exist_ok=False)
    receipt = {'scope': 'owner-requested-as-is-preview', 'fullAcceptance': False, 'source': SOURCE, 'publisher': publisher, 'tag': TAG, 'provenance': source_provenance()}
    record = lambda: (out / 'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    record()
    archive = out / 'candidate.zip'
    with archive.open('wb') as stream:
        subprocess.run(['gh', 'api', f'repos/{SOURCE_REPO}/actions/artifacts/{ARTIFACT}/zip'], stdout=stream, check=True, timeout=900)
    receipt['verification'] = verify_archive(archive, out)
    archive.unlink()
    record()
    base = f'repos/{RELEASE_REPO}'
    require_unused_tag(base)
    release = gh_api(f'{base}/releases', {'tag_name': TAG, 'target_commitish': publisher, 'name': TITLE, 'body': NOTES, 'draft': True, 'prerelease': True, 'make_latest': 'false'})
    require(release['draft'] and release['prerelease'] and not release['assets'], 'Unexpected initial release state')
    receipt['draftRelease'] = {'id': release['id'], 'url': release['html_url']}
    record()
    for name in PAYLOAD:
        upload_asset(release['id'], out / name)
    release = gh_api(f'{base}/releases/{release["id"]}')
    assets = release['assets']
    require(len(assets) == 3 and {x['name'] for x in assets} == set(PAYLOAD), 'Unexpected release asset set')
    for asset in assets:
        require(asset['state'] == 'uploaded' and asset['size'] == FILES[asset['name']][0] and asset.get('digest') == 'sha256:' + FILES[asset['name']][1], 'Uploaded asset size/digest mismatch')
    release = gh_api(f'{base}/releases/{release["id"]}', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
    require(not release['draft'] and release['prerelease'] and release['tag_name'] == TAG, 'Preview publish state mismatch')
    receipt['publishedRelease'] = release
    record()
    receipt['publicDmg'] = anonymous_dmg(next(x['browser_download_url'] for x in release['assets'] if x['name'] == DMG))
    record()
    print(json.dumps({'preview': release['html_url'], 'dmg': receipt['publicDmg'], 'fullAcceptance': False}, indent=2))


if __name__ == '__main__':
    main()
