"""Synthetic refusal checks; these fixtures are never publication evidence."""
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from test_mouse656_desktop_publish import p, fixture_macos_anchor
from test_mouse656_desktop_order import website_result


def recovery_anchor():
    anchor = fixture_macos_anchor()
    anchor.update(publisher=p.MACOS_WEBSITE_RECOVERY_PUBLISHER,
                  publication=copy.deepcopy(p.MACOS_WEBSITE_RECOVERY_PUBLICATION),
                  publicationReceiptSHA256=p.MACOS_WEBSITE_RECOVERY_RECEIPT)
    anchor['website'].update(verifier='9' * 40, workflow=p.MACOS_WEBSITE_RECOVERY_WORKFLOW,
                             branch=p.MACOS_WEBSITE_RECOVERY_BRANCH)
    return anchor


def recovery_result(anchor):
    result = website_result(anchor)
    result.update(publisherRun=anchor['publication']['run'], publisherAttempt=anchor['publication']['attempt'])
    return result


class RecoveryIdentityTests(unittest.TestCase):
    def test_only_exact_origin_and_separate_real_execution_are_allowed(self):
        anchor = recovery_anchor()
        p.validate_macos_publication_pin(anchor)
        mutations = [(['publisher'], 'a' * 40), (['publicationReceiptSHA256'], 'b' * 64),
                     (['publication', 'run'], 3), (['publication', 'attempt'], 2),
                     (['publication', 'job'], 3), (['publication', 'artifact', 'id'], 3),
                     (['publication', 'artifact', 'name'], 'mouse56-publication-2'),
                     (['publication', 'artifact', 'size'], 42), (['publication', 'artifact', 'sha256'], 'b' * 64),
                     (['website', 'verifier'], anchor['publisher']), (['website', 'verifier'], 'main'),
                     (['website', 'workflow'], p.WORKFLOW), (['website', 'branch'], p.BRANCH),
                     (['website', 'run'], anchor['publication']['run'])]
        for path, value in mutations:
            changed = copy.deepcopy(anchor)
            cursor = changed
            for key in path[:-1]:
                cursor = cursor[key]
            cursor[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                p.validate_macos_publication_pin(changed)
        for key in ('verifier', 'workflow', 'branch'):
            changed = copy.deepcopy(anchor)
            del changed['website'][key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                p.validate_macos_publication_pin(changed)

    def test_public_result_keeps_original_publication_identity(self):
        anchor = recovery_anchor()
        result = recovery_result(anchor)
        p.verify_macos_website_result(result, anchor)
        for key, value in (('publisher', anchor['website']['verifier']),
                           ('publisherRun', anchor['website']['run']), ('publisherAttempt', 2)):
            changed = copy.deepcopy(result)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                p.verify_macos_website_result(changed, anchor)

    def bridge(self, anchor, result_path):
        site = anchor['website']
        return {'schema': 1, 'purpose': 'mouse56-macos-public-verification', 'pass': True,
                'publication': {'publisher': anchor['publisher'], **anchor['publication'],
                                'receiptSHA256': anchor['publicationReceiptSHA256']},
                'verification': {'repository': p.RELEASE_REPO, 'sha': site['verifier'],
                                 'run': site['run'], 'attempt': site['attempt'], 'job': site['job'],
                                 'workflow': site['workflow'], 'branch': site['branch']},
                'publicDownloadsSHA256': p.sha(result_path),
                'verifierFiles': copy.deepcopy(p.MACOS_WEBSITE_RECOVERY_VERIFIER_FILES)}

    def test_bridge_binds_both_executions_and_exact_result_bytes(self):
        anchor = recovery_anchor()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            p.write(root / 'public-downloads.json', recovery_result(anchor))
            bridge = self.bridge(anchor, root / 'public-downloads.json')
            p.write(root / 'verification-execution.json', bridge)
            self.assertEqual(p.verify_mac_recovery_execution(anchor, root), bridge)
            mutations = [(['pass'], False), (['pass'], 1), (['purpose'], 'other'),
                         (['publication', 'publisher'], 'a' * 40), (['publication', 'attempt'], 2),
                         (['publication', 'artifact', 'id'], 3), (['publication', 'receiptSHA256'], '0' * 64),
                         (['verification', 'sha'], anchor['publisher']), (['verification', 'run'], 3),
                         (['verification', 'job'], 3), (['verification', 'attempt'], 2),
                         (['verification', 'repository'], 'other/repository'),
                         (['verification', 'workflow'], p.WORKFLOW), (['verification', 'branch'], p.BRANCH),
                         (['publicDownloadsSHA256'], '0' * 64),
                         (['verifierFiles', 'tools/mouse656-desktop-site.py', 'sha256'], '0' * 64)]
            for path, value in mutations:
                changed = copy.deepcopy(bridge)
                cursor = changed
                for key in path[:-1]:
                    cursor = cursor[key]
                cursor[path[-1]] = value
                p.write(root / 'verification-execution.json', changed)
                with self.subTest(path=path), self.assertRaises(ValueError):
                    p.verify_mac_recovery_execution(anchor, root)
            for changed in ({**bridge, 'extra': True}, {key: value for key, value in bridge.items() if key != 'pass'}):
                p.write(root / 'verification-execution.json', changed)
                with self.assertRaises(ValueError):
                    p.verify_mac_recovery_execution(anchor, root)
            p.write(root / 'verification-execution.json', bridge)
            with (root / 'public-downloads.json').open('ab') as stream:
                stream.write(b'\n')
            with self.assertRaises(ValueError):
                p.verify_mac_recovery_execution(anchor, root)


class RecoveryOriginTests(unittest.TestCase):
    def fixture(self, receipt_change=None):
        anchor = recovery_anchor()
        origin = anchor['publication']
        receipt = {'schema': 1, 'version': p.VERSION, 'scope': 'macos', 'publisher': anchor['publisher'],
                   'publisherRun': origin['run'], 'publisherAttempt': origin['attempt'],
                   'source': anchor['source'], 'sourceRun': anchor['sourceRun'], 'sourceAttempt': anchor['sourceAttempt'],
                   'pass': True, 'channelsActivated': True, 'freshPublisherInstallVerified': True,
                   'protectedFeedsAndPredecessorsPreserved': True, 'physicalPhoneVerified': False, 'fullAcceptance': False,
                   'releases': {'macos': {'id': anchor['releaseId'], 'published': True}},
                   'registryAfter': {'blobs': {p.KINDS['macos']['feed']: anchor['feedBlob']}},
                   'pin': {'files': {'macos': {p.KINDS['macos']['package']: anchor['package']}}},
                   'fresh': {'macos': {'provenance': {'job': {'id': p.MACOS_WEBSITE_RECOVERY_JOBS['fresh-macos'][0]}}}}}
        if receipt_change:
            receipt_change(receipt)
        raw = json.dumps(receipt).encode()
        anchor['publicationReceiptSHA256'] = hashlib.sha256(raw).hexdigest()
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('receipt.json', raw)
        archive = stream.getvalue()
        origin['artifact'].update(size=len(archive), sha256=hashlib.sha256(archive).hexdigest())
        base = f'repos/{p.RELEASE_REPO}/actions'
        run = {'id': origin['run'], 'run_attempt': origin['attempt'], 'head_sha': anchor['publisher'],
               'path': p.WORKFLOW, 'head_branch': p.BRANCH, 'event': 'push', 'status': 'completed', 'conclusion': 'success',
               'repository': {'full_name': p.RELEASE_REPO, 'id': 4}, 'head_repository': {'full_name': p.RELEASE_REPO, 'id': 4},
               'created_at': '2026-12-02T16:50:48Z', 'updated_at': '2026-12-02T17:12:17Z'}
        records = {f'{base}/runs/{origin["run"]}/attempts/1': run}
        for name, (job_id, label, conclusion) in p.MACOS_WEBSITE_RECOVERY_JOBS.items():
            records[f'{base}/jobs/{job_id}'] = {
                'id': job_id, 'name': name, 'labels': [label], 'run_id': origin['run'], 'run_attempt': origin['attempt'],
                'head_sha': anchor['publisher'], 'status': 'completed', 'conclusion': conclusion,
                'created_at': '2026-12-02T16:51:00Z', 'started_at': '2026-12-02T16:52:00Z',
                'completed_at': '2026-12-02T17:12:16Z'}
        skipped = records[f'{base}/jobs/{p.MACOS_WEBSITE_RECOVERY_JOBS["website"][0]}']
        skipped.update(created_at='2026-12-02T17:12:17Z', started_at='2026-12-02T17:12:17Z')
        item = origin['artifact']
        records[f'{base}/artifacts/{item["id"]}'] = {
            'id': item['id'], 'name': item['name'], 'size_in_bytes': item['size'], 'digest': 'sha256:' + item['sha256'],
            'expired': False, 'created_at': '2026-12-02T17:12:10Z', 'updated_at': '2026-12-02T17:12:11Z',
            'workflow_run': {'id': run['id'], 'head_sha': run['head_sha'], 'repository_id': 4, 'head_repository_id': 4}}
        return anchor, records, archive

    def verify(self, anchor, records, archive, corrupt=False):
        def download(command, stdout, **kwargs):
            self.assertEqual(command, ['gh', 'api', f'repos/{p.RELEASE_REPO}/actions/artifacts/{anchor["publication"]["artifact"]["id"]}/zip'])
            stdout.write(archive + (b'corrupt' if corrupt else b''))
        # Only synthetic artifact bytes/checksum are substituted in this test.
        # The real runtime constants remain the reviewed immutable origin.
        with tempfile.TemporaryDirectory() as temporary, \
             patch.object(p, 'MACOS_WEBSITE_RECOVERY_RECEIPT', anchor['publicationReceiptSHA256']), \
             patch.object(p, 'MACOS_WEBSITE_RECOVERY_PUBLICATION', anchor['publication']), \
             patch.object(p, 'api', side_effect=lambda endpoint: records[endpoint]), \
             patch.object(p.subprocess, 'run', side_effect=download):
            return p.verify_mac_recovery_origin(anchor, Path(temporary) / 'website')

    def test_reads_real_origin_without_repeating_publication(self):
        anchor, records, archive = self.fixture()
        result = self.verify(anchor, records, archive)
        self.assertEqual(result['jobs']['publish']['id'], anchor['publication']['job'])
        self.assertEqual(result['jobs']['website']['conclusion'], 'skipped')
        self.assertEqual(result['receiptSHA256'], anchor['publicationReceiptSHA256'])

    def test_origin_run_and_each_original_job_remain_bound(self):
        base = f'repos/{p.RELEASE_REPO}/actions'
        changes = [(f'{base}/runs/46929162594/attempts/1', key, wrong) for key, wrong in
                   (('id', 3), ('run_attempt', 2), ('head_sha', 'a' * 40), ('path', 'other.yml'),
                    ('head_branch', 'main'), ('event', 'pull_request'), ('status', 'in_progress'), ('conclusion', 'failure'))]
        for name, (job_id, label, conclusion) in p.MACOS_WEBSITE_RECOVERY_JOBS.items():
            changes.extend((f'{base}/jobs/{job_id}', key, wrong) for key, wrong in
                           (('id', 3), ('name', 'wrong'), ('labels', ['ubuntu-latest']), ('run_id', 3),
                            ('run_attempt', 2), ('head_sha', 'a' * 40), ('status', 'in_progress'),
                            ('conclusion', 'failure')))
            if conclusion == 'success':
                changes.append((f'{base}/jobs/{job_id}', 'started_at', '2026-12-01T00:00:00Z'))
        changes.extend((f'{base}/artifacts/15634553772', key, wrong) for key, wrong in
                       (('digest', 'sha256:' + '0' * 64), ('size_in_bytes', 3), ('expired', True),
                        ('created_at', '2026-12-02T16:00:00Z')))
        for endpoint, key, wrong in changes:
            anchor, records, archive = self.fixture()
            records[endpoint][key] = wrong
            with self.subTest(endpoint=endpoint, key=key), self.assertRaises(ValueError):
                self.verify(anchor, records, archive)

    def test_corrupt_archive_and_consistently_rehashed_incomplete_receipt_refuse(self):
        with self.assertRaisesRegex(ValueError, 'Downloaded archive bytes differ'):
            self.verify(*self.fixture(), corrupt=True)
        for key, value in (('pass', False), ('channelsActivated', False), ('freshPublisherInstallVerified', False),
                           ('protectedFeedsAndPredecessorsPreserved', False), ('physicalPhoneVerified', True),
                           ('fullAcceptance', True), ('source', '7' * 40), ('publisherAttempt', 2)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify(*self.fixture(lambda receipt: receipt.update({key: value})))


if __name__ == '__main__':
    unittest.main()
