"""Offline integration of two real ZIP readers and both publication identities.

All records and installer bytes here are synthetic test fixtures. The production
origin constants are replaced only inside each test's context, never on disk.
"""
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

import test_mouse656_desktop_order as order
import test_mouse656_desktop_recovery as recovery

p = order.p
BASE = f'repos/{p.RELEASE_REPO}/actions'


def json_archive(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, value in files.items():
            archive.writestr(name, json.dumps(value).encode('utf-8'))
    return stream.getvalue()


class RecoveryPathIntegrationTests(unittest.TestCase):
    def fixture(self, change_bridge=None):
        # Reuse the ordinary feed/release/live-installer fixture, then bind it
        # to the recovery fixture's separate publication and verification runs.
        pin, state, snapshot, records = order.MacPublicationOrderTests().fixture()
        ordinary = pin['macosPublished']
        anchor, origin_records, origin_zip = recovery.RecoveryOriginTests().fixture()
        anchor['package'] = ordinary['package']
        pin['macosPublished'] = anchor
        records.update(origin_records)
        definition = p.KINDS['macos']
        content_endpoint = f'repos/{p.RELEASE_REPO}/contents/{definition["feed"]}?ref={state["commit"]}'
        feed_record = records[content_endpoint]
        feed = json.loads(base64.b64decode(feed_record['content']))
        feed.update(publisher=anchor['publisher'], publishedAt='2026-12-02T17:11:56Z')
        raw = (json.dumps(feed) + '\n').encode('utf-8')
        anchor['feedBlob'] = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        state['blobs'][definition['feed']] = anchor['feedBlob']
        feed_record.update(sha=anchor['feedBlob'], content=base64.b64encode(raw).decode())
        snapshot.update(target_commitish=anchor['publisher'], published_at=feed['publishedAt'])
        anchor['releaseSnapshotSHA256'] = p.json_sha(snapshot)

        with zipfile.ZipFile(io.BytesIO(origin_zip)) as archive:
            receipt = json.loads(archive.read('receipt.json'))
        receipt['registryAfter']['blobs'][definition['feed']] = anchor['feedBlob']
        receipt['pin']['files']['macos'][definition['package']] = anchor['package']
        receipt_raw = json.dumps(receipt).encode('utf-8')
        anchor['publicationReceiptSHA256'] = hashlib.sha256(receipt_raw).hexdigest()
        origin_zip = json_archive({'receipt.json': receipt})
        origin = anchor['publication']
        origin['artifact'].update(size=len(origin_zip), sha256=hashlib.sha256(origin_zip).hexdigest())
        records[f'{BASE}/artifacts/{origin["artifact"]["id"]}'].update(
            size_in_bytes=len(origin_zip), digest='sha256:' + origin['artifact']['sha256'])

        website = anchor['website']
        records[f'{BASE}/runs/{website["run"]}/attempts/{website["attempt"]}'].update(
            head_sha=website['verifier'], path=website['workflow'], head_branch=website['branch'],
            created_at='2026-12-02T17:20:00Z', updated_at='2026-12-02T17:25:00Z')
        records[f'{BASE}/jobs/{website["job"]}'].update(
            head_sha=website['verifier'], created_at='2026-12-02T17:20:02Z',
            started_at='2026-12-02T17:20:03Z', completed_at='2026-12-02T17:24:59Z')
        item = records[f'{BASE}/artifacts/{website["artifact"]["id"]}']
        item.update(created_at='2026-12-02T17:24:57Z', updated_at='2026-12-02T17:24:58Z')
        item['workflow_run']['head_sha'] = website['verifier']
        result = recovery.recovery_result(anchor)
        with tempfile.TemporaryDirectory() as temporary:
            result_path = Path(temporary) / 'public-downloads.json'
            result_path.write_bytes(json.dumps(result).encode('utf-8'))
            bridge = recovery.RecoveryIdentityTests().bridge(anchor, result_path)
        if change_bridge:
            change_bridge(bridge, anchor)
        website_zip = json_archive({'public-downloads.json': result, 'verification-execution.json': bridge})
        website['artifact'].update(size=len(website_zip), sha256=hashlib.sha256(website_zip).hexdigest())
        item.update(size_in_bytes=len(website_zip), digest='sha256:' + website['artifact']['sha256'])
        return {'pin': pin, 'state': state, 'snapshot': snapshot, 'records': records,
                'archives': {origin['artifact']['id']: origin_zip, website['artifact']['id']: website_zip}}

    def verify(self, fixture, corrupt_artifact=None, live_error=None):
        anchor = fixture['pin']['macosPublished']
        package_bytes = (b'Synthetic Mac installer bytes. ' * 100)[:2048]
        calls, downloads, requests = [], [], []

        def api(endpoint, method='GET', data=None, missing=False):
            self.assertEqual(method, 'GET', 'This acceptance check must never mutate GitHub')
            self.assertIsNone(data)
            self.assertFalse(missing)
            calls.append(endpoint)
            return copy.deepcopy(fixture['records'][endpoint])

        def release_snapshot(tag, publisher):
            self.assertEqual((tag, publisher), (p.KINDS['macos']['tag'], anchor['publisher']))
            return copy.deepcopy(fixture['snapshot'])

        def download(command, stdout, **kwargs):
            matches = [identity for identity in fixture['archives']
                       if command == ['gh', 'api', f'{BASE}/artifacts/{identity}/zip']]
            self.assertEqual(len(matches), 1, 'Only the two exact artifact GETs are allowed')
            identity = matches[0]
            downloads.append(identity)
            stdout.write(fixture['archives'][identity] + (b'corrupt' if corrupt_artifact == identity else b''))

        class Response(io.BytesIO):
            def __init__(self, body, status=200, headers=None):
                super().__init__(body)
                self.status, self.headers = status, headers or {}

        def website_request(path, method='GET', headers=None):
            requests.append((path, method, headers))
            if live_error:
                raise live_error
            if path == '/downloads.json':
                self.assertEqual((method, headers), ('GET', None))
                item = {'platform': 'macos', 'version': p.VERSION, 'filename': p.KINDS['macos']['package'],
                        'url': '/downloads/' + p.KINDS['macos']['package'], **anchor['package']}
                return Response(json.dumps({'schema': 1, 'version': p.VERSION, 'files': [item]}).encode())
            self.assertEqual(path, '/downloads/' + p.KINDS['macos']['package'])
            if headers:
                self.assertEqual((method, headers), ('GET', {'Range': 'bytes=0-1023'}))
                return Response(package_bytes[:1024], 206, {'Content-Range': 'bytes 0-1023/2048'})
            self.assertIn(method, ('HEAD', 'GET'))
            return Response(b'' if method == 'HEAD' else package_bytes, headers={
                'Content-Length': '2048', 'Content-Disposition': 'attachment; filename=synthetic.dmg'})

        # The real origin, artifact readers, bridge check, and live website
        # checker run together; only their external transports are replaced.
        with tempfile.TemporaryDirectory() as temporary, \
             patch.object(p, 'MACOS_WEBSITE_RECOVERY_RECEIPT', anchor['publicationReceiptSHA256']), \
             patch.object(p, 'MACOS_WEBSITE_RECOVERY_PUBLICATION', anchor['publication']), \
             patch.object(p, 'api', side_effect=api), \
             patch.object(p, 'release_snapshot', side_effect=release_snapshot), \
             patch.object(p.subprocess, 'run', side_effect=download), \
             patch.object(p, 'website_request', side_effect=website_request):
            result = p.verify_published_macos(fixture['pin'], fixture['state'], Path(temporary) / 'prior-mac')
        return result, calls, downloads, requests

    def test_complete_recovery_reads_both_archives_and_rechecks_current_website(self):
        fixture = self.fixture()
        anchor = fixture['pin']['macosPublished']
        result, calls, downloads, requests = self.verify(fixture)
        self.assertEqual(downloads, [anchor['publication']['artifact']['id'], anchor['website']['artifact']['id']])
        for job_id, _, _ in p.MACOS_WEBSITE_RECOVERY_JOBS.values():
            self.assertIn(f'{BASE}/jobs/{job_id}', calls)
        self.assertIn(f'{BASE}/jobs/{anchor["website"]["job"]}', calls)
        self.assertEqual(result['publicationOrigin']['jobs']['website']['conclusion'], 'skipped')
        self.assertEqual(result['websiteJob']['conclusion'], 'success')
        self.assertEqual(result['websiteResult']['publisherRun'], anchor['publication']['run'])
        self.assertEqual(result['verificationExecution']['verification']['run'], anchor['website']['run'])
        self.assertTrue(result['currentWebsiteInstaller']['anonymousFullGet'])
        self.assertTrue(result['currentWebsiteInstaller']['headVerified'])
        self.assertTrue(result['currentWebsiteInstaller']['rangeVerified'])
        self.assertEqual([(method, headers) for _, method, headers in requests],
                         [('GET', None), ('HEAD', None), ('GET', None), ('GET', {'Range': 'bytes=0-1023'})])

    def test_new_verifier_identity_success_and_order_cannot_be_substituted(self):
        cases = [
            ('run', {'id': 3}), ('run', {'run_attempt': 2}),
            ('run', {'head_sha': p.MACOS_WEBSITE_RECOVERY_PUBLISHER}),
            ('run', {'path': p.WORKFLOW}), ('run', {'head_branch': p.BRANCH}),
            ('run', {'status': 'in_progress'}), ('run', {'conclusion': 'failure'}),
            ('job', {'conclusion': 'skipped'}), ('job', {'run_id': 3}),
            ('job', {'head_sha': p.MACOS_WEBSITE_RECOVERY_PUBLISHER}),
            ('job', {'created_at': '2026-12-02T17:11:00Z', 'started_at': '2026-12-02T17:11:01Z',
                     'completed_at': '2026-12-02T17:11:02Z'}),
        ]
        for kind, changes in cases:
            fixture = self.fixture()
            website = fixture['pin']['macosPublished']['website']
            endpoint = (f'{BASE}/runs/{website["run"]}/attempts/{website["attempt"]}' if kind == 'run'
                        else f'{BASE}/jobs/{website["job"]}')
            fixture['records'][endpoint].update(changes)
            with self.subTest(kind=kind, changes=changes), self.assertRaises(ValueError):
                self.verify(fixture)

    def test_rehashed_website_archive_cannot_relabel_the_bridge(self):
        changes = [
            lambda bridge, anchor: bridge['publication'].update(publisher=anchor['website']['verifier']),
            lambda bridge, anchor: bridge['publication'].update(run=anchor['website']['run']),
            lambda bridge, anchor: bridge['verification'].update(sha=anchor['publisher']),
            lambda bridge, anchor: bridge['verification'].update(run=anchor['publication']['run']),
            lambda bridge, anchor: bridge.update(publicDownloadsSHA256='0' * 64),
        ]
        for index, change in enumerate(changes):
            with self.subTest(change=index), self.assertRaisesRegex(ValueError, 'verification execution differs'):
                self.verify(self.fixture(change_bridge=change))

    def test_either_corrupt_archive_is_rejected_before_acceptance(self):
        for purpose in ('publication', 'website'):
            fixture = self.fixture()
            artifact = fixture['pin']['macosPublished'][purpose]['artifact']['id']
            with self.subTest(purpose=purpose), self.assertRaisesRegex(ValueError, 'Downloaded archive bytes differ'):
                self.verify(fixture, corrupt_artifact=artifact)

    def test_prior_successful_proof_cannot_replace_current_site_verification(self):
        with self.assertRaisesRegex(ValueError, 'Synthetic current website failure'):
            self.verify(self.fixture(), live_error=ValueError('Synthetic current website failure'))


if __name__ == '__main__':
    unittest.main()
