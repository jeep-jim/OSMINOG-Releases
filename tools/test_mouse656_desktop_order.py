"""Synthetic tests of publication order and external mutation boundaries."""
import base64
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from test_mouse656_desktop_publish import p, fixture_pin, fixture_macos_anchor


def website_result(anchor):
    return {'schema': 1, 'version': p.VERSION, 'scope': 'macos', 'publishedPlatforms': ['macos'],
            'publisher': anchor['publisher'], 'publisherRun': anchor['website']['run'],
            'publisherAttempt': anchor['website']['attempt'], 'receiptSHA256': anchor['publicationReceiptSHA256'],
            **{key: True for key in ('pass', 'publicFeedsVerified', 'catalogVerified', 'visibleLinksVerified',
                                    'downloadScriptVerified', 'selectedInstallersVerified',
                                    'metadataRecheckedAfterFullDownloads', 'otherPlatformsPreserved')},
            'websiteInstallers': {'macos': {'url': 'https://mouse.black/downloads/' + p.KINDS['macos']['package'],
                **anchor['package'], 'anonymousFullGet': True, 'sameOriginNoRedirect': True,
                'headVerified': True, 'rangeVerified': True}}}


class MacPublicationOrderTests(unittest.TestCase):
    def test_verified_website_result_is_exact_and_complete(self):
        anchor = fixture_macos_anchor()
        result = website_result(anchor)
        p.verify_macos_website_result(result, anchor)
        for key, wrong in (('pass', False), ('scope', 'windows'), ('publisherRun', 3), ('publisherAttempt', 2),
                           ('publisher', 'e' * 40), ('receiptSHA256', 'a' * 64), ('publishedPlatforms', ['macos', 'windows']),
                           ('otherPlatformsPreserved', False), ('selectedInstallersVerified', False)):
            mutated = copy.deepcopy(result)
            mutated[key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                p.verify_macos_website_result(mutated, anchor)
        for key, wrong in (('size', 42), ('sha256', 'e' * 64), ('anonymousFullGet', False),
                           ('sameOriginNoRedirect', False), ('headVerified', False), ('rangeVerified', False),
                           ('url', 'https://github.com/unreviewed')):
            mutated = copy.deepcopy(result)
            mutated['websiteInstallers']['macos'][key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                p.verify_macos_website_result(mutated, anchor)

    def fixture(self):
        pin = fixture_pin('windows')
        anchor = pin['macosPublished']
        package_bytes = (b'Synthetic Mac installer bytes. ' * 100)[:2048]
        anchor['package'] = {'size': len(package_bytes), 'sha256': hashlib.sha256(package_bytes).hexdigest()}
        definition = p.KINDS['macos']
        feed = {'schema': 1, 'version': p.VERSION, 'platform': 'darwin', 'arch': 'arm64',
                'source': anchor['source'], 'sourceRun': anchor['sourceRun'], 'sourceAttempt': anchor['sourceAttempt'],
                'publisher': anchor['publisher'], 'size': anchor['package']['size'],
                'digest': 'sha256:' + anchor['package']['sha256'], 'freshPublisherInstallVerified': True,
                'physicalPhoneVerified': False, 'fullAcceptance': False, 'prerelease': True,
                'publishedAt': '2026-12-02T01:00:00Z',
                'url': f'https://github.com/{p.RELEASE_REPO}/releases/download/{definition["tag"]}/{definition["package"]}'}
        raw = (json.dumps(feed) + '\n').encode()
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        anchor['feedBlob'] = blob
        state = {'commit': '9' * 40, 'blobs': {definition['feed']: blob}}
        snapshot = {'id': anchor['releaseId'], 'target_commitish': anchor['publisher'], 'prerelease': True,
                    'published_at': feed['publishedAt'], 'assets': [{'name': definition['package'], 'state': 'uploaded',
                    'size': anchor['package']['size'], 'digest': feed['digest'], 'browser_download_url': feed['url']}]}
        anchor['releaseSnapshotSHA256'] = p.json_sha(snapshot)
        base = f'repos/{p.RELEASE_REPO}/actions'
        records = {
            f'repos/{p.RELEASE_REPO}/contents/{definition["feed"]}?ref={state["commit"]}':
                {'type': 'file', 'sha': blob, 'encoding': 'base64', 'content': base64.b64encode(raw).decode()},
            f'{base}/runs/2/attempts/1': {'id': 2, 'run_attempt': 1, 'head_sha': anchor['publisher'],
                'path': p.WORKFLOW, 'head_branch': p.BRANCH, 'event': 'push', 'status': 'completed', 'conclusion': 'success',
                'repository': {'full_name': p.RELEASE_REPO, 'id': 4}, 'head_repository': {'full_name': p.RELEASE_REPO, 'id': 4}},
            f'{base}/jobs/200': {'id': 200, 'name': 'website', 'labels': ['ubuntu-24.04'], 'run_id': 2,
                'run_attempt': 1, 'head_sha': anchor['publisher'], 'status': 'completed', 'conclusion': 'success',
                'started_at': '2026-12-02T01:01:00Z', 'completed_at': '2026-12-02T01:10:00Z'},
            f'{base}/artifacts/201': {'id': 201, 'name': 'mouse56-website-1', 'size_in_bytes': 100,
                'digest': 'sha256:' + 'e' * 64, 'expired': False,
                'created_at': '2026-12-02T01:08:00Z', 'updated_at': '2026-12-02T01:09:00Z',
                'workflow_run': {'id': 2, 'head_sha': anchor['publisher'], 'repository_id': 4, 'head_repository_id': 4}},
        }
        return pin, state, snapshot, records

    def verify_fixture(self, pin, state, snapshot, records, wrong_result=None, current_error=None, corrupt_zip=False):
        anchor = pin['macosPublished']
        result = wrong_result or website_result(anchor)
        zip_bytes = io.BytesIO()
        with zipfile.ZipFile(zip_bytes, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('public-downloads.json', json.dumps(result))
        zip_bytes = zip_bytes.getvalue()
        old_artifact = copy.deepcopy(anchor['website']['artifact'])
        anchor['website']['artifact'].update(size=len(zip_bytes), sha256=hashlib.sha256(zip_bytes).hexdigest())
        artifact_record = records[f'repos/{p.RELEASE_REPO}/actions/artifacts/201']
        if artifact_record['digest'] == 'sha256:' + old_artifact['sha256']:
            artifact_record['digest'] = 'sha256:' + anchor['website']['artifact']['sha256']
        if artifact_record['size_in_bytes'] == old_artifact['size']:
            artifact_record['size_in_bytes'] = len(zip_bytes)
        package_bytes = (b'Synthetic Mac installer bytes. ' * 100)[:2048]
        class Response(io.BytesIO):
            def __init__(self, body, status=200, headers=None):
                super().__init__(body)
                self.status, self.headers = status, headers or {}
        def website_request(path, method='GET', headers=None):
            if current_error:
                raise current_error
            if path == '/downloads.json':
                record = {'platform': 'macos', 'version': p.VERSION, 'filename': p.KINDS['macos']['package'],
                          'url': '/downloads/' + p.KINDS['macos']['package'], **anchor['package']}
                return Response(json.dumps({'schema': 1, 'version': p.VERSION, 'files': [record]}).encode())
            self.assertEqual(path, '/downloads/' + p.KINDS['macos']['package'])
            if headers:
                self.assertEqual(headers, {'Range': 'bytes=0-1023'})
                return Response(package_bytes[:1024], 206, {'Content-Range': 'bytes 0-1023/2048'})
            return Response(b'' if method == 'HEAD' else package_bytes, headers={
                'Content-Length': '2048', 'Content-Disposition': 'attachment; filename=synthetic.dmg'})
        def download(command, stdout, **kwargs):
            self.assertEqual(command, ['gh', 'api', f'repos/{p.RELEASE_REPO}/actions/artifacts/201/zip'])
            stdout.write(zip_bytes + (b'corruption' if corrupt_zip else b''))
        with tempfile.TemporaryDirectory() as temporary, \
             patch.object(p, 'api', side_effect=lambda endpoint: records[endpoint]), \
             patch.object(p, 'release_snapshot', return_value=snapshot), \
             patch.object(p.subprocess, 'run', side_effect=download), \
             patch.object(p, 'website_request', side_effect=website_request):
            return p.verify_published_macos(pin, state, Path(temporary) / 'prior-mac')

    def test_windows_accepts_only_exact_successful_prior_mac_website_job(self):
        self.assertEqual(self.verify_fixture(*self.fixture())['websiteJob']['id'], 200)
        base = f'repos/{p.RELEASE_REPO}/actions'
        for endpoint, key, wrong in (
            (f'{base}/runs/2/attempts/1', 'conclusion', 'failure'),
            (f'{base}/runs/2/attempts/1', 'status', 'in_progress'),
            (f'{base}/jobs/200', 'conclusion', 'skipped'),
            (f'{base}/jobs/200', 'name', 'publish'),
            (f'{base}/jobs/200', 'head_sha', 'e' * 40),
            (f'{base}/jobs/200', 'run_attempt', 2),
            (f'{base}/artifacts/201', 'digest', 'sha256:' + 'c' * 64),
            (f'{base}/artifacts/201', 'created_at', '2026-12-02T00:00:00Z'),
        ):
            pin, state, snapshot, records = self.fixture()
            records[endpoint][key] = wrong
            with self.subTest(endpoint=endpoint, key=key), self.assertRaises(ValueError):
                self.verify_fixture(pin, state, snapshot, records)

    def test_changed_feed_release_receipt_or_live_website_blocks_windows(self):
        for kind in ('feed', 'release', 'receipt', 'website'):
            pin, state, snapshot, records = self.fixture()
            result, error = None, None
            if kind == 'feed':
                state['blobs'][p.KINDS['macos']['feed']] = 'f' * 40
            elif kind == 'release':
                snapshot['assets'][0]['size'] += 1
            elif kind == 'receipt':
                result = website_result(pin['macosPublished'])
                result['receiptSHA256'] = 'e' * 64
            else:
                error = ValueError('Synthetic current website failure')
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                self.verify_fixture(pin, state, snapshot, records, result, error)

    def test_downloaded_mac_website_archive_is_hashed_before_extraction(self):
        with self.assertRaisesRegex(ValueError, 'Downloaded archive bytes differ'):
            self.verify_fixture(*self.fixture(), corrupt_zip=True)

    def test_windows_writes_nothing_when_prior_mac_gate_refuses(self):
        pin = fixture_pin('windows')
        state = {'blobs': {p.KINDS['macos']['feed']: pin['macosPublished']['feedBlob'],
                           p.KINDS['windows']['feed']: p.KINDS['windows']['previousBlob']}}
        with tempfile.TemporaryDirectory() as temporary, \
             patch.object(p, 'publisher_identity', return_value='f' * 40), \
             patch.dict(p.os.environ, {'GITHUB_RUN_ID': '3', 'GITHUB_RUN_ATTEMPT': '1'}), \
             patch.object(p, 'read_publisher_artifact', return_value={}), \
             patch.object(p, 'verify_prepared', return_value={}), \
             patch.object(p, 'source_provenance', return_value={}), \
             patch.object(p, 'native_verify', return_value={}), \
             patch.object(p.subprocess, 'run'), \
             patch.object(p, 'registry_state', return_value=state), \
             patch.object(p, 'verify_published_macos', side_effect=ValueError('Synthetic prior Mac gate refusal')), \
             patch.object(p, 'api') as api:
            output = Path(temporary) / 'publication'
            with self.assertRaisesRegex(ValueError, 'prior Mac gate refusal'):
                p.publish(output, Path(temporary) / 'source', pin, 300, None, 301)
            api.assert_not_called()
            receipt = p.read(output / 'receipt.json')
            self.assertIs(receipt['pass'], False)
            self.assertNotIn('channelsActivated', receipt)

    def test_fresh_mac_native_failure_prevents_every_external_write(self):
        with tempfile.TemporaryDirectory() as temporary, \
             patch.object(p, 'publisher_identity', return_value='f' * 40), \
             patch.dict(p.os.environ, {'GITHUB_RUN_ID': '3', 'GITHUB_RUN_ATTEMPT': '1'}), \
             patch.object(p, 'read_publisher_artifact', return_value={}), \
             patch.object(p, 'verify_prepared', return_value={}), \
             patch.object(p, 'source_provenance', return_value={}), \
             patch.object(p, 'native_verify', side_effect=ValueError('Synthetic fresh native failure')), \
             patch.object(p, 'api') as api:
            output = Path(temporary) / 'publication'
            with self.assertRaisesRegex(ValueError, 'fresh native failure'):
                p.publish(output, Path(temporary) / 'source', fixture_pin(), 300, 301, None)
            api.assert_not_called()
            self.assertIs(p.read(output / 'receipt.json')['pass'], False)


if __name__ == '__main__':
    unittest.main()
