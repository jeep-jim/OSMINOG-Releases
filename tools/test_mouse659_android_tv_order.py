"""Synthetic completed-publication fixtures; no source run, release or network action."""
import base64
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


O = load('mouse659-android-tv-order')
P = load('mouse659-android-publish')
T = O.tv_helper()


def encoded(value):
    return (json.dumps(value, sort_keys=True) + '\n').encode()


def identity(raw):
    return {'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def zip_bytes(files):
    result = io.BytesIO()
    with zipfile.ZipFile(result, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for name, raw in files.items():
            bundle.writestr(name, raw)
    return result.getvalue()


class CompletedTvOrderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package = b'Synthetic public TV package bytes only'
        self.phone = {'source': 'a' * 40, 'debugApkSha256': 'b' * 64, 'macosPublished': {'publisher': 'c' * 40}}
        self.anchor = {'schema': O.SCHEMA, 'template': False, 'source': self.phone['source'], 'publisher': 'd' * 40,
            'run': 100, 'attempt': 2, 'job': 200, 'workflowSha256': 'e' * 64,
            'artifact': {'id': 300, 'name': 'mouse-tv101-publisher-2', 'size': 1, 'sha256': 'f' * 64},
            'publicationReceiptSHA256': 'f' * 64, 'websiteReceiptSHA256': 'f' * 64,
            'releaseSnapshotSHA256': 'f' * 64, 'feedBlob': 'f' * 40, 'package': identity(self.package)}
        self.reviewed = {'schema': 'mouse-tv-pin/v2', 'template': False, 'source': self.phone['source'], 'run': 400, 'attempt': 3,
            'macosPublished': self.phone['macosPublished'], 'cross': {'run': 500, 'attempt': 4},
            'artifacts': {'candidate': {'files': {'app-debug.apk': {'sha256': '1' * 64}, 'app-debug-androidTest.apk': {'sha256': '2' * 64}}}}}
        self.cross = {'schema': 'mouse659-tv101-cross/v1', 'source': self.phone['source'], 'harnessSource': self.phone['source'], 'run': 500, 'attempt': 4,
            'physicalPhoneVerified': False, 'physicalTvVerified': False,
            'phone': {'appSha256': self.phone['debugApkSha256']}, 'tv': {'appSha256': '1' * 64, 'testSha256': '2' * 64},
            **dict.fromkeys(('passed', 'twoInstalledApps', 'phoneDisplayOffVerified', 'phoneKeyguardLockedVerified'), True),
            'phoneAfterWake': dict.fromkeys(('phoneKeyguardLocked', 'phoneSecureKeyguardConfigured', 'phoneKeyguardUnlockedAfterWake',
                                           'reconnectedAfterWake', 'actualTvPauseObserved', 'actualTvPlayObserved'), True)}
        self.verification = {'schema': 'mouse-tv-release/v1', 'source': self.phone['source'], 'sourceRun': 400, 'sourceAttempt': 3,
            'publisher': self.anchor['publisher'], 'publisherRun': '100', 'publisherAttempt': '2', 'filename': T.APK,
            'applicationId': T.PACKAGE, 'version': T.VERSION, 'versionCode': 2, 'signerSha256': T.SIGNER,
            'nativeTestsPassed': len(T.EXPECTED_TESTS),
            **identity(self.package), **dict.fromkeys(('actualSignedApkEmulatorVerified', 'actualSigned1To2Upgrade', 'twoInstalledAppsPhoneScreenOffVerified'), True),
            **dict.fromkeys(('physicalPhoneVerified', 'physicalTvVerified', 'fullAcceptance'), False)}
        self.feed = {'schema': 1, 'source': self.phone['source'], 'version': T.VERSION, 'versionCode': 2, 'applicationId': T.PACKAGE,
            'size': len(self.package), 'digest': 'sha256:' + identity(self.package)['sha256'], 'signerSha256': T.SIGNER}
        self.receipt = {'schema': 'mouse-tv-publication/v1', 'source': self.phone['source'], 'publisher': self.anchor['publisher'],
            'published': True, 'feedAdvanced': True, 'allOtherLeavesPreserved': True, 'releaseId': 600,
            'files': {T.APK: identity(self.package)}, 'feed': self.feed}
        self.website = {'passed': True, 'physicalTvVerified': False, 'url': 'https://mouse.black/downloads/' + T.APK, **identity(self.package)}

    def archive(self):
        verification = encoded(self.verification)
        nested = zip_bytes({'reviewed-pin.json': encoded(self.reviewed), 'input/cross/cross.json': encoded(self.cross)})
        self.receipt['files'].update({'verification.json': identity(verification), 'mouse-tv101-evidence.zip': identity(nested)})
        receipt, website = encoded(self.receipt), encoded(self.website)
        self.anchor.update(publicationReceiptSHA256=identity(receipt)['sha256'], websiteReceiptSHA256=identity(website)['sha256'])
        raw = zip_bytes({'receipt.json': receipt, 'website.json': website, 'reviewed-pin.json': encoded(self.reviewed),
                         'release/verification.json': verification, 'release/mouse-tv101-evidence.zip': nested})
        self.anchor['artifact'].update(identity(raw))
        path = self.root / 'tv.zip'; path.write_bytes(raw)
        return path

    def evidence(self):
        return O.archive_evidence(self.archive(), self.anchor, self.phone, P)

    def test_completed_publication_requires_same_source_phone_bytes_and_successful_upgrades(self):
        evidence = self.evidence()
        O.validate_anchor(self.anchor, self.phone)
        self.assertEqual(evidence['cross']['phone']['appSha256'], self.phone['debugApkSha256'])
        for target, field, value in ((self.anchor, 'template', True), (self.anchor, 'source', '9' * 40)):
            changed = copy.deepcopy(target); changed[field] = value
            with self.assertRaises(ValueError):
                O.validate_anchor(changed, self.phone)
        for name, mutate in (
            ('receipt', lambda value: value.update(feedAdvanced=False)),
            ('website', lambda value: value.update(passed=False)),
            ('reviewed', lambda value: value.update(macosPublished={'publisher': '9' * 40})),
            ('verification', lambda value: value.update(actualSigned1To2Upgrade=False)),
            ('verification', lambda value: value.update(signerSha256='9' * 64)),
            ('cross', lambda value: value['phone'].update(appSha256='9' * 64)),
            ('cross', lambda value: value['phoneAfterWake'].update(phoneKeyguardUnlockedAfterWake=False))):
            changed = copy.deepcopy(evidence); mutate(changed[name])
            with self.subTest(name=name), self.assertRaises(ValueError):
                O.validate_receipts(self.anchor, self.phone, publisher=P, **changed)

    def test_artifact_member_and_complete_zip_hashes_cannot_be_replaced(self):
        path = self.archive(); path.write_bytes(path.read_bytes() + b'changed')
        with self.assertRaisesRegex(ValueError, 'ZIP bytes'):
            O.archive_evidence(path, self.anchor, self.phone, P)
        path = self.archive(); self.anchor['websiteReceiptSHA256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'receipt bytes'):
            O.archive_evidence(path, self.anchor, self.phone, P)

    def test_run_job_website_step_and_artifact_must_be_same_successful_attempt(self):
        repo = {'id': 1, 'full_name': O.REPO}
        run = {'id': 100, 'run_attempt': 2, 'head_sha': self.anchor['publisher'], 'path': O.WORKFLOW,
            'head_branch': O.BRANCH, 'event': 'push', 'status': 'completed', 'conclusion': 'success', 'repository': repo, 'head_repository': repo}
        job = {'id': 200, 'run_id': 100, 'run_attempt': 2, 'head_sha': self.anchor['publisher'], 'name': O.JOB, 'labels': ['ubuntu-22.04'],
            'status': 'completed', 'conclusion': 'success', 'started_at': '2026-12-04T00:00:00Z', 'completed_at': '2026-12-04T00:03:00Z',
            'steps': [{'name': 'Verify the live Mouse TV button and complete same-domain APK', 'status': 'completed', 'conclusion': 'success'}]}
        artifact = {'id': 300, 'name': self.anchor['artifact']['name'], 'expired': False, 'size_in_bytes': 1,
            'digest': 'sha256:' + 'f' * 64, 'workflow_run': {'id': 100, 'head_sha': self.anchor['publisher'], 'repository_id': 1, 'head_repository_id': 1},
            'created_at': '2026-12-04T00:02:00Z', 'updated_at': '2026-12-04T00:02:10Z'}
        with patch.object(P, 'api', side_effect=[run, job, artifact]), patch.object(P, 'public_get', return_value=({'sha256': 'e' * 64}, b'')):
            O.provenance(self.anchor, P)
        for group, field, value in ((0, 'conclusion', 'failure'), (0, 'head_branch', 'main'), (1, 'run_attempt', 1),
                                    (1, 'steps', []), (2, 'created_at', '2026-12-03T00:00:00Z')):
            values = copy.deepcopy([run, job, artifact]); values[group][field] = value
            with patch.object(P, 'api', side_effect=values), self.assertRaises(ValueError):
                O.provenance(self.anchor, P)

    def test_current_feed_release_and_complete_website_bytes_are_rechecked(self):
        evidence = self.evidence()
        raw = encoded(self.feed)
        self.anchor['feedBlob'] = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        record = {'type': 'file', 'path': T.FEED, 'sha': self.anchor['feedBlob'], 'encoding': 'base64',
                  'size': len(raw), 'content': base64.b64encode(raw).decode()}
        snapshot = {'id': 600, 'target_commitish': self.anchor['publisher'], 'prerelease': True,
            'assets': [{'name': name, 'state': 'uploaded', 'size': info['size'], 'digest': 'sha256:' + info['sha256'],
                        'browser_download_url': f'https://github.com/{O.REPO}/releases/download/{T.TAG}/{name}'} for name, info in self.receipt['files'].items()]}
        mac = P.macos_helper(); self.anchor['releaseSnapshotSHA256'] = mac.json_sha(snapshot)
        catalog = {'androidTv': {'filename': T.APK, 'version': T.VERSION, 'url': '/downloads/' + T.APK, **identity(self.package)}}
        def download(url, limit):
            return encoded(catalog) if url.endswith('/downloads.json') else (('Mouse TV ' + T.APK).encode() if url.endswith('/') else self.package)
        with patch.object(P, 'api', return_value=record), patch.object(P, 'macos_helper', return_value=mac), \
             patch.object(mac, 'release_snapshot', return_value=snapshot), patch.object(O, 'tv_helper', return_value=T), \
             patch.object(T, 'public_bytes', side_effect=download):
            self.assertTrue(O.current_public(self.anchor, evidence, P)['website']['anonymousFullGet'])
            record['sha'] = '0' * 40
            with self.assertRaisesRegex(ValueError, 'feed changed'):
                O.current_public(self.anchor, evidence, P)
            record['sha'] = self.anchor['feedBlob']
            self.package += b'changed'
            with self.assertRaisesRegex(ValueError, 'download differs'):
                O.current_public(self.anchor, evidence, P)

    def test_phone_publication_refuses_before_any_remote_write_when_tv_is_incomplete(self):
        with patch.object(P, 'verify_signed_acceptance', return_value={}), \
             patch.object(P, 'preflight_helper', return_value=SimpleNamespace(verify_restored=lambda *args: None)), \
             patch.object(P, 'recheck_macos_before_publication'), \
             patch.object(P, 'verify_tv_order', side_effect=ValueError('Completed TV delivery required')), \
             patch.object(P, 'api', side_effect=AssertionError('No release or feed writes allowed')) as remote:
            with self.assertRaisesRegex(ValueError, 'TV delivery'):
                P.publish(self.phone, self.root, self.root)
            remote.assert_not_called()


if __name__ == '__main__':
    unittest.main()
