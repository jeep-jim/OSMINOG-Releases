"""Synthetic artifact-boundary refusals; never run signing, an emulator or network traffic."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_mouse658_android_publish import M as P, pin_value, preflight_anchor, record

SPEC = importlib.util.spec_from_file_location('mouse58_preflight_test', Path(__file__).with_name('mouse658-android-preflight.py'))
F = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(F)


class SignedPreparationBoundary(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.final_pin = pin_value()
        self.pin = copy.deepcopy(self.final_pin)
        self.pin.update(macosPublished=None, signedPreflight=None)

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)

    def prepared_stage(self):
        P.write_json(self.root / 'reviewed-pin.json', self.pin)
        P.write_json(self.root / 'prepared.json', {'schema': 'mouse-home58-prepared/v1',
            'pinSHA256': hashlib.sha256(json.dumps(self.pin, sort_keys=True).encode()).hexdigest()})
        for kind, artifact in self.pin['artifacts'].items():
            for name in artifact['files']:
                self.write('input/' + kind + '/' + name, b'fixture')
        self.write('source-provenance.json', b'{}')
        self.write('unsigned-entry-sha256.json', b'{}')
        self.write('release/' + P.APK, b'APK fixture, not a signed executable')
        for name in ('apk.json', 'receipt.json', 'upgrade57/receipt.json'):
            self.write('signed/' + name, b'{}')

    def sealed_stage(self):
        self.prepared_stage()
        meta = {'fixture': True, 'signerSha256': P.SIGNER, **record((self.root / 'release' / P.APK).read_bytes())}
        anchor = preflight_anchor()
        receipt = {'schema': 'mouse-home58-signed-preflight/v1', 'passed': True,
            'preparer': {key: anchor[key] for key in ('publisher', 'run', 'attempt', 'workflowSha256')},
            'sourcePinSHA256': hashlib.sha256(json.dumps(P.source_pin(self.pin), sort_keys=True).encode()).hexdigest(),
            'candidate': meta, 'baseline': self.pin['upgradeBaseline'], 'actualSignedApkEmulatorVerified': True,
            'actualSigned57To58UpgradeVerified': True, 'published': False, 'feedAdvanced': False,
            'physicalPhoneVerified': False, 'fullAcceptance': False, 'files': F.members(self.root, P)}
        P.write_json(self.root / 'signed-preflight.json', receipt)
        anchor['artifact']['files'] = {**receipt['files'], 'signed-preflight.json': record((self.root / 'signed-preflight.json').read_bytes())}
        return meta, anchor, receipt

    def test_signing_preparation_needs_no_published_mac_but_publication_requires_both_anchors(self):
        path = self.root / 'source-pin.json'
        P.write_json(path, self.pin)
        self.assertEqual(P.configure(path, publication=False), self.pin)
        with self.assertRaises(ValueError): P.configure(path)
        P.write_json(path, self.final_pin)
        self.assertEqual(P.configure(path), self.final_pin)
        with self.assertRaisesRegex(ValueError, 'must precede'): P.configure(path, publication=False)
        for key in ('macosPublished', 'signedPreflight'):
            invalid = copy.deepcopy(self.final_pin); invalid[key] = None
            P.write_json(path, invalid)
            with self.assertRaises(ValueError): P.configure(path)

    def test_only_publication_anchors_may_change_after_signing(self):
        self.prepared_stage()
        with patch.object(P, 'validate_build'), patch.object(P, 'validate_native'):
            P.stage(self.final_pin, self.root)
            for field, replacement in (('source', 'e' * 40), ('debugApkSha256', 'e' * 64),
                                        ('changes', ['Unreviewed wording']), ('existingFeed', {}), ('upgradeBaseline', {})):
                bad = copy.deepcopy(self.final_pin); bad[field] = replacement
                with self.assertRaisesRegex(ValueError, 'Source, gates or signing contract'):
                    P.stage(bad, self.root)
        self.assertEqual(P.read_json(self.root / 'reviewed-pin.json'), self.pin)

    def test_sealed_raw_members_and_signed_bytes_cannot_be_substituted(self):
        meta, anchor, _ = self.sealed_stage()
        F.validate_anchor(anchor)
        F.verify_receipt(self.final_pin, self.root, meta, P, anchor)
        self.write('signed/upgrade57/receipt.json', b'{"passed":false}')
        with self.assertRaisesRegex(ValueError, 'raw files changed'):
            F.verify_receipt(self.final_pin, self.root, meta, P, anchor)

    def test_sealed_preparation_cannot_claim_publication_or_different_source(self):
        meta, anchor, receipt = self.sealed_stage()
        for field, value in (('published', True), ('feedAdvanced', True), ('physicalPhoneVerified', True),
                             ('sourcePinSHA256', '0' * 64), ('candidate', {}), ('actualSigned57To58UpgradeVerified', False)):
            changed = copy.deepcopy(receipt); changed[field] = value
            P.write_json(self.root / 'signed-preflight.json', changed)
            with self.assertRaises(ValueError): F.verify_receipt(self.final_pin, self.root, meta, P, anchor)

    def test_foreign_unsafe_or_incomplete_artifact_cannot_be_an_anchor(self):
        for mutate in (lambda a: a.update(job=True), lambda a: a.update(workflowSha256=None),
                       lambda a: a['artifact'].update(name='mouse-home57-publisher-1'),
                       lambda a: a['artifact']['files'].pop('signed/upgrade57/receipt.json'),
                       lambda a: a['artifact']['files'].__setitem__('signing/private.jks', record(b'key')),
                       lambda a: a['artifact']['files'].__setitem__('input/../escape', record(b'bad'))):
            anchor = preflight_anchor(); mutate(anchor)
            with self.assertRaises(ValueError): F.validate_anchor(anchor)

    def test_failed_or_incomplete_preflight_run_refused_before_artifact_download(self):
        anchor = preflight_anchor()
        run = {'id': anchor['run'], 'run_attempt': anchor['attempt'], 'head_sha': anchor['publisher'],
            'path': F.WORKFLOW, 'head_branch': F.BRANCH, 'event': 'workflow_dispatch',
            'repository': {'id': 1, 'full_name': F.REPO}, 'head_repository': {'id': 1, 'full_name': F.REPO}}
        for status, conclusion in (('in_progress', None), ('completed', 'failure'), ('completed', 'cancelled')):
            with patch.object(P, 'api', return_value={**run, 'status': status, 'conclusion': conclusion}) as api:
                with self.assertRaisesRegex(ValueError, 'completed successfully'): F.provenance(anchor, P)
                self.assertEqual(api.call_count, 1)

    def test_artifact_is_bound_to_exact_successful_job_and_workflow_bytes(self):
        anchor = preflight_anchor()
        run = {'id': anchor['run'], 'run_attempt': anchor['attempt'], 'head_sha': anchor['publisher'],
            'path': F.WORKFLOW, 'head_branch': F.BRANCH, 'event': 'workflow_dispatch', 'status': 'completed', 'conclusion': 'success',
            'repository': {'id': 1, 'full_name': F.REPO}, 'head_repository': {'id': 1, 'full_name': F.REPO}}
        job = {'id': anchor['job'], 'run_id': anchor['run'], 'run_attempt': anchor['attempt'], 'head_sha': anchor['publisher'],
            'name': F.JOB, 'labels': ['ubuntu-22.04'], 'status': 'completed', 'conclusion': 'success',
            'started_at': '2026-12-03T00:01:00Z', 'completed_at': '2026-12-03T00:04:00Z'}
        item = anchor['artifact']
        artifact = {'id': item['id'], 'name': item['name'], 'size_in_bytes': item['size'], 'digest': 'sha256:' + item['sha256'],
            'expired': False, 'created_at': '2026-12-03T00:02:00Z', 'updated_at': '2026-12-03T00:03:00Z',
            'workflow_run': {'id': anchor['run'], 'head_sha': anchor['publisher'], 'repository_id': 1, 'head_repository_id': 1}}
        with patch.object(P, 'api', side_effect=[run, job, artifact]), patch.object(P, 'public_get', return_value=({'sha256': anchor['workflowSha256']}, b'')):
            self.assertEqual(F.provenance(anchor, P)['artifact'], artifact)
        for mutate in (lambda v: v['workflow_run'].update(head_sha='f'*40), lambda v: v.update(updated_at='2026-12-03T00:05:00Z'),
                       lambda v: v.update(digest='sha256:'+'0'*64), lambda v: v.update(expired=True)):
            changed = copy.deepcopy(artifact); mutate(changed)
            with patch.object(P, 'api', side_effect=[run, job, changed]), patch.object(P, 'public_get') as download:
                with self.assertRaises(ValueError): F.provenance(anchor, P)
                download.assert_not_called()

    def test_sealing_cannot_skip_actual_signed_upgrade_acceptance(self):
        with patch.object(P, 'verify_signed_acceptance', side_effect=ValueError('Real upgrade failed')), patch.object(F, 'identity') as identity:
            with self.assertRaisesRegex(ValueError, 'Real upgrade failed'):
                F.seal(self.pin, self.root, self.root, P)
            identity.assert_not_called()
        self.assertFalse((self.root / 'signed-preflight.json').exists())


if __name__ == '__main__':
    unittest.main()
