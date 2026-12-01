"""Concrete refusal cases for the single failed Android54 publisher attempt."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

from test_mouse654_android_site import Response

SPEC = importlib.util.spec_from_file_location('mouse54_reconcile_test', Path(__file__).with_name('mouse654-android-reconcile.py'))
R = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R)


class Reconciliation(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='mouse54-reconcile-test-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_only_fixed_anonymous_metadata_gets_are_possible(self):
        reader = R.RecoveryReader(self.root)
        calls = []
        class Opener:
            def open(self, request, timeout):
                calls.append(request)
                return Response(b'{}', url=request.full_url)
        reader.opener = Opener()
        url = R.API + f'actions/artifacts/{R.ARTIFACT_ID}'
        for method in ('POST', 'PATCH', 'PUT', 'DELETE', 'HEAD'):
            with self.subTest(method=method), self.assertRaisesRegex(ValueError, 'only anonymous metadata GET'):
                reader.open(url, method=method)
        for denied in (R.SITE.PUBLIC_URL, R.SITE.UPSTREAM + R.SITE.APK, R.API + 'actions/artifacts/1',
                       'https://example.test/metadata.json', R.API + 'git/refs/heads/main'):
            with self.subTest(url=denied), self.assertRaisesRegex(ValueError, 'outside fixed recovery metadata'):
                reader.open(denied)
        self.assertEqual(calls, [])
        with reader.open(url):
            pass
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].get_method(), 'GET')
        self.assertIsNone(calls[0].get_header('Authorization'))
        self.assertIsNone(calls[0].get_header('Cookie'))

    def publisher_metadata(self):
        run = {'id': R.PUBLISHER_RUN, 'run_attempt': 1, 'head_sha': R.PUBLISHER_SHA,
               'status': 'completed', 'conclusion': 'failure', 'path': R.WORKFLOW,
               'repository': {'full_name': R.SITE.REPO}}
        successes = ['Verify source run, both native jobs, exact artifact bytes and receipts',
                     'Sign the frozen unsigned APK without rebuilding it',
                     'Run reactivecircus/android-emulator-runner@v2',
                     'Preserve signed candidate and publication evidence even on failure']
        job = {'id': R.PUBLISHER_JOB, 'run_id': R.PUBLISHER_RUN, 'run_attempt': 1,
               'head_sha': R.PUBLISHER_SHA, 'name': 'signed-release', 'status': 'completed',
               'conclusion': 'failure', 'started_at': '2026-12-01T13:40:00Z', 'completed_at': '2026-12-01T13:49:00Z',
               'steps': [{'name': name, 'status': 'completed', 'conclusion': 'success'} for name in successes]
               + [{'name': R.PUBLISH_STEP, 'status': 'completed', 'conclusion': 'failure'}]}
        artifact = {'id': R.ARTIFACT_ID, 'name': 'mouse-home54-publisher-1', 'size_in_bytes': R.ARCHIVE['size'],
                    'digest': 'sha256:' + R.ARCHIVE['sha256'], 'expired': False,
                    'workflow_run': {'id': R.PUBLISHER_RUN, 'head_sha': R.PUBLISHER_SHA},
                    'created_at': '2026-12-01T13:48:49Z', 'updated_at': '2026-12-01T13:48:49Z'}
        return run, job, artifact

    def test_original_attempt_failure_stage_and_artifact_cannot_be_substituted(self):
        values = self.publisher_metadata()
        R.verify_publisher_metadata(*values)
        changes = [(0, 'conclusion', 'success'), (0, 'run_attempt', 2), (1, 'id', 1),
                   (2, 'digest', 'sha256:' + '0' * 64), (2, 'created_at', '2026-12-01T13:39:00Z')]
        for index, key, value in changes:
            changed = copy.deepcopy(values)
            changed[index][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                R.verify_publisher_metadata(*changed)
        changed = copy.deepcopy(values)
        changed[1]['steps'][2]['conclusion'] = 'failure'
        with self.assertRaisesRegex(ValueError, 'failure was not the feed publication step'):
            R.verify_publisher_metadata(*changed)

    def original(self):
        pin = {'source': R.SOURCE, 'run': R.SOURCE_RUN, 'attempt': 1, 'template': False,
               'artifacts': {'unsigned': {'files': {R.PUBLISHER.UNSIGNED: {'sha256': 'e' * 64}}}}}
        files = {name: {'size': 12, 'sha256': 'd' * 64} for name in R.PUBLISHER.PAYLOAD_FILES}
        files[R.SITE.APK] = R.SIGNED_APK
        receipt = {'schema': 'mouse-home54-publication/v1', 'source': R.SOURCE, 'publisher': R.PUBLISHER_SHA,
                   'published': True, 'feedAdvanced': False, 'releaseId': R.RELEASE_ID, 'files': files,
                   'publicReadback': {name: {**record, 'anonymousFullGet': True} for name, record in files.items()}}
        signed = {'schema': 'mouse-home54-signed-native/v1', 'filename': R.SITE.APK, **R.SIGNED_APK,
                  'signerSha256': R.SITE.SIGNER, 'passed': True, 'physicalPhoneVerified': False,
                  'payloadUnchangedAfterSigning': True, 'actualSignedApkInstalled': True, 'nativeHomeVisible': True,
                  'bottomNorkaVisible': True, 'newWindowVisible': True, 'processRestartVisible': True,
                  'emulatorApi': 35, 'unsignedSha256': 'e' * 64}
        intent = {'expectedParent': R.FEED_PARENT, 'commit': R.FEED_COMMIT,
                  'onlyChangedPath': R.SITE.FEED, 'feed': {'test': 'exact immutable intent'}}
        records = {'receipt.json': R.encoded(receipt), 'feed-intent.json': R.encoded(intent),
                   'signed/receipt.json': R.encoded(signed), 'reviewed-pin.json': R.encoded(pin),
                   'release/verification.json': R.encoded({'unsignedSha256': 'e' * 64})}
        return pin, records, R.SITE.byte_record(R.encoded(intent['feed']))

    def test_rewritten_original_failure_or_incomplete_signed_proof_is_refused(self):
        pin, records, feed_bytes = self.original()
        before = dict(records)
        with patch.object(R, 'FEED_BYTES', feed_bytes):
            R.original_context(records, pin)
            self.assertEqual(records, before)
            for name, key, value in [('receipt.json', 'feedAdvanced', True),
                                     ('signed/receipt.json', 'passed', False),
                                     ('signed/receipt.json', 'unsignedSha256', '0' * 64)]:
                changed = dict(records)
                data = json.loads(changed[name]); data[key] = value
                changed[name] = R.encoded(data)
                with self.subTest(key=key), self.assertRaises(ValueError):
                    R.original_context(changed, pin)
            changed = dict(records)
            data = json.loads(changed['receipt.json'])
            del data['publicReadback'][R.SITE.APK]
            changed['receipt.json'] = R.encoded(data)
            with self.assertRaisesRegex(ValueError, 'four full asset readbacks'):
                R.original_context(changed, pin)

    def test_feed_parent_tree_and_current_reference_are_exact(self):
        raw = b'exact feed bytes\n'
        parent = {'sha': R.FEED_PARENT, 'tree': {'sha': 'a' * 40}}
        commit = {'sha': R.FEED_COMMIT, 'parents': [{'sha': R.FEED_PARENT}], 'tree': {'sha': 'b' * 40}}
        leaf = {'path': 'channels/mouse/macos-arm64.json', 'type': 'blob', 'mode': '100644', 'sha': 'c' * 40}
        before = {'sha': 'a' * 40, 'truncated': False, 'tree': [leaf]}
        after = {'sha': 'b' * 40, 'truncated': False, 'tree': [copy.deepcopy(leaf),
                 {'path': R.SITE.FEED, 'type': 'blob', 'mode': '100644', 'sha': R.git_blob(raw)}]}
        main = {'ref': 'refs/heads/main', 'object': {'sha': R.FEED_COMMIT, 'type': 'commit'}}
        original = (parent, commit, before, after, main, raw)
        R.verify_feed_commit(*original)
        for mutation in ('parent', 'desktop', 'feed', 'main', 'truncated'):
            values = copy.deepcopy(original)
            if mutation == 'parent': values[1]['parents'][0]['sha'] = '0' * 40
            elif mutation == 'desktop': values[3]['tree'][0]['sha'] = '0' * 40
            elif mutation == 'feed': values[3]['tree'][1]['sha'] = '0' * 40
            elif mutation == 'main': values[4]['object']['sha'] = '0' * 40
            else: values[2]['truncated'] = True
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                R.verify_feed_commit(*values)

    def test_archive_digest_traversal_duplicate_and_symlink_are_refused(self):
        path = self.root / 'publisher.zip'
        for case in ('hash', 'traversal', 'duplicate', 'symlink'):
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', UserWarning)
                with zipfile.ZipFile(path, 'w') as archive:
                    if case == 'symlink':
                        info = zipfile.ZipInfo('receipt.json')
                        info.external_attr = (stat.S_IFLNK | 0o777) << 16
                        archive.writestr(info, 'elsewhere')
                    else:
                        archive.writestr('../receipt.json' if case == 'traversal' else 'receipt.json', '{}')
                        if case == 'duplicate': archive.writestr('receipt.json', '{}')
            record = R.SITE.byte_record(path.read_bytes())
            if case == 'hash': record['sha256'] = '0' * 64
            with patch.object(R, 'ARCHIVE', record), self.subTest(case=case), self.assertRaises(ValueError):
                R.archive_records(path, self.root)


if __name__ == '__main__':
    unittest.main(verbosity=2)
