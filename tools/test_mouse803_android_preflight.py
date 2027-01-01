"""Refuse substituted sealed packages and incomplete source/profile evidence."""
import copy
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FIXTURE = load('android203_explicit_fixture', 'test_mouse803_android_test_publish.py')
P = FIXTURE.PUBLISH
F = P.preflight_helper()


def record():
    return {'size': 1, 'sha256': 'a' * 64}


def anchor(pin):
    files = F.source_transport_members(pin)
    files.update({name: record() for name in F.ROOT_FILES | {'signed-preflight.json', 'signed/apk.json',
        'signed/receipt.json', 'signed/upgrade74/receipt.json', 'release/' + P.APK}})
    return {'schema': F.ANCHOR_SCHEMA, 'publisher': 'd' * 40, 'workflowSha256': 'e' * 64,
        'run': 201, 'attempt': 1, 'job': 301,
        'artifact': {'id': 401, 'name': 'mouse-home203-signed-preflight-1', 'size': 10000,
                     'sha256': 'f' * 64, 'files': files}}


class SealedPreparation(unittest.TestCase):
    def test_all_original_source_bytes_bound_except_only_redundant_unsigned_apk(self):
        pin = FIXTURE.fixture()
        sealed = anchor(pin)
        F.validate_anchor(sealed)
        F.validate_source_transport(pin, sealed['artifact']['files'])
        self.assertNotIn(F.OMITTED_UNSIGNED, sealed['artifact']['files'])
        for name in F.source_transport_members(pin):
            changed = copy.deepcopy(sealed['artifact']['files'])
            changed.pop(name)
            with self.subTest(name=name), self.assertRaises(ValueError):
                F.validate_source_transport(pin, changed)

    def test_older_candidate_or_predecessor_evidence_cannot_replace203_chain(self):
        sealed = anchor(FIXTURE.fixture())
        for mutation in ('artifact74', 'candidate74', 'upgrade64', 'extra-unsigned', 'private-key', 'oversized'):
            changed = copy.deepcopy(sealed)
            files = changed['artifact']['files']
            if mutation == 'artifact74': changed['artifact']['name'] = 'mouse-home74-signed-preflight-1'
            if mutation == 'candidate74': files['release/Mouse-Home-6.0.198-Android.apk'] = files.pop('release/' + P.APK)
            if mutation == 'upgrade64': files['signed/upgrade64/receipt.json'] = files.pop('signed/upgrade74/receipt.json')
            if mutation == 'extra-unsigned': files[F.OMITTED_UNSIGNED] = record()
            if mutation == 'private-key': files['signed/private.key'] = record()
            if mutation == 'oversized': changed['artifact']['size'] = F.ARCHIVE_LIMIT
            with self.subTest(mutation=mutation), self.assertRaises(ValueError): F.validate_anchor(changed)

    def test_artifact_upload_must_belong_to_exact_source_attempt(self):
        value = {'id': 1, 'name': 'mouse-home203-signed-preflight-2', 'expired': False,
            'workflow_run': {'id': 2, 'head_sha': 'a' * 40}, 'size_in_bytes': 1024, 'digest': 'sha256:' + 'b' * 64}
        self.assertEqual(F.validate_uploaded_artifact(value, 1, 2, 2, 'a' * 40), 1024)
        for key, changed in (('id', 9), ('name', 'mouse-home203-signed-preflight-1'), ('expired', True),
                             ('workflow_run', {'id': 3, 'head_sha': 'a' * 40}), ('digest', 'unknown')):
            altered = copy.deepcopy(value); altered[key] = changed
            with self.subTest(key=key), self.assertRaises(ValueError):
                F.validate_uploaded_artifact(altered, 1, 2, 2, 'a' * 40)


class RetainedSignatureBoundary(unittest.TestCase):
    def test_only_exact_existing_single_signer_and_verified_v2_accepted(self):
        good = 'Verified using v2 scheme (APK Signature Scheme v2): true\nSigner #1 certificate SHA-256 digest: ' + P.SIGNER + '\n'
        with patch.object(P.BASE, 'run', return_value=SimpleNamespace(stdout=good.encode())):
            self.assertEqual(P.signature_report('synthetic-tool', 'synthetic.apk'), good)
        bad = [good.replace(P.SIGNER, '0' * 64), good.replace(': true', ': false'),
               good + 'Signer #2 certificate SHA-256 digest: ' + P.SIGNER + '\n']
        for report in bad:
            with self.subTest(report=report), patch.object(P.BASE, 'run', return_value=SimpleNamespace(stdout=report.encode())):
                with self.assertRaises(ValueError): P.signature_report('synthetic-tool', 'synthetic.apk')


if __name__ == '__main__':
    unittest.main()
