"""Synthetic artifact-boundary refusals; never run signing, an emulator or network traffic."""
import copy
from contextlib import redirect_stdout
import hashlib
import importlib.util
import json
import io
from pathlib import Path
import tempfile
import unittest
import zipfile
from types import SimpleNamespace
from unittest.mock import patch

from test_mouse660_android_publish import M as P, pin_value, preflight_anchor, record

SPEC = importlib.util.spec_from_file_location('mouse60_preflight_test', Path(__file__).with_name('mouse660-android-preflight.py'))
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
        P.write_json(self.root / 'prepared.json', {'schema': 'mouse-home60-prepared/v1',
            'pinSHA256': hashlib.sha256(json.dumps(self.pin, sort_keys=True).encode()).hexdigest()})
        for kind, artifact in self.pin['artifacts'].items():
            for name in artifact['files']:
                self.write('input/' + kind + '/' + name, b'fixture')
        self.write('source-provenance.json', b'{}')
        self.write('unsigned-entry-sha256.json', b'{}')
        self.write('release/' + P.APK, b'APK fixture, not a signed executable')
        for name in ('apk.json', 'receipt.json', 'upgrade59/receipt.json'):
            self.write('signed/' + name, b'{}')

    def sealed_stage(self):
        self.prepared_stage()
        meta = {'fixture': True, 'signerSha256': P.SIGNER, **record((self.root / 'release' / P.APK).read_bytes())}
        anchor = preflight_anchor()
        receipt = {'schema': F.RECEIPT_SCHEMA, 'passed': True,
            'preparer': {key: anchor[key] for key in ('publisher', 'run', 'attempt', 'workflowSha256')},
            'sourcePinSHA256': hashlib.sha256(json.dumps(P.source_pin(self.pin), sort_keys=True).encode()).hexdigest(),
            'candidate': meta, 'baseline': self.pin['upgradeBaseline'], 'actualSignedApkEmulatorVerified': True,
            'actualSigned59To60UpgradeVerified': True, 'published': False, 'feedAdvanced': False,
            'physicalPhoneVerified': False, 'physicalTvVerified': False, 'fullAcceptance': False, 'files': F.members(self.root, P),
            'omittedSourceBinary': F.unsigned_reference(self.pin, P)}
        P.write_json(self.root / 'signed-preflight.json', receipt)
        anchor['artifact']['files'] = {**receipt['files'], 'signed-preflight.json': record((self.root / 'signed-preflight.json').read_bytes())}
        return meta, anchor, receipt

    def test_mac_accepts_only_the_closed_signed_package_and_same_shared_source(self):
        # Synthetic contract fixture; no real artifact or publication identity.
        from test_mouse660_android_publish import preflight_anchor
        anchor = preflight_anchor(); source = 'b' * 40
        member = anchor['artifact']['files']['release/Mouse-Home-6.0.60-Android.apk']
        receipt = {'schema':'mouse-home60-before-macos/v1','passed':True,'source':source,'anchor':anchor,
                   'package':{'name':'Mouse-Home-6.0.60-Android.apk',**member,'signerSha256':P.SIGNER},
                   'signedUpgradeVerified':True,'fileOnlyNativeVerified':True,'preparedSignedBytesVerified':True,
                   'physicalPhoneVerified':False,'fullAcceptance':False}
        self.assertEqual(F.validate_before_macos(receipt,anchor,source),receipt)
        for mutate in (lambda v:v.update(source='c'*40),lambda v:v.update(passed=False),
                       lambda v:v.update(signedUpgradeVerified=False),lambda v:v.update(fileOnlyNativeVerified=False),
                       lambda v:v.update(preparedSignedBytesVerified=False),lambda v:v.update(physicalPhoneVerified=True),
                       lambda v:v['package'].update(sha256='0'*64),lambda v:v['package'].update(signerSha256='0'*64),
                       lambda v:v.update(unreviewed=True)):
            changed=copy.deepcopy(receipt);mutate(changed)
            with self.subTest(change=changed),self.assertRaises(ValueError):F.validate_before_macos(changed,anchor,source)

    def test_android_cannot_replace_the_preparation_accepted_before_mac(self):
        pin=copy.deepcopy(self.final_pin);anchor=pin['signedPreflight']
        member=anchor['artifact']['files']['release/'+P.APK]
        preparation={'schema':'mouse-home60-before-macos/v1','passed':True,'source':pin['source'],'anchor':anchor,
                     'package':{'name':P.APK,**member,'signerSha256':P.SIGNER},'signedUpgradeVerified':True,
                     'fileOnlyNativeVerified':True,'preparedSignedBytesVerified':True,'physicalPhoneVerified':False,'fullAcceptance':False}
        filename='Mouse-Browser-6.0.60-mac-arm64.dmg'
        proof={'anchor':pin['macosPublished'],'websiteResult':{'androidPreparation':preparation},
               'currentWebsiteInstaller':{'url':'https://mouse.black/downloads/'+filename,**pin['macosPublished']['package'],
                    'anonymousFullGet':True,'sameOriginNoRedirect':True,'headVerified':True,'rangeVerified':True}}
        P.write_json(self.root/'macos-first.json',proof)
        helper=SimpleNamespace(KINDS={'macos':{'package':filename}},verify_macos_website_result=lambda *args:None)
        with patch.object(P,'macos_helper',return_value=helper):
            self.assertEqual(P.verify_macos_order(pin,self.root),proof)
            changed=copy.deepcopy(pin);changed['signedPreflight']['publisher']='e'*40
            with self.assertRaisesRegex(ValueError,'exact reviewed signed Android'):P.verify_macos_order(changed,self.root)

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
        self.write('signed/upgrade59/receipt.json', b'{"passed":false}')
        with self.assertRaisesRegex(ValueError, 'raw files changed'):
            F.verify_receipt(self.final_pin, self.root, meta, P, anchor)

    def test_sealed_preparation_cannot_claim_publication_or_different_source(self):
        meta, anchor, receipt = self.sealed_stage()
        for field, value in (('published', True), ('feedAdvanced', True), ('physicalPhoneVerified', True),
                             ('sourcePinSHA256', '0' * 64), ('candidate', {}), ('actualSigned59To60UpgradeVerified', False)):
            changed = copy.deepcopy(receipt); changed[field] = value
            P.write_json(self.root / 'signed-preflight.json', changed)
            with self.assertRaises(ValueError): F.verify_receipt(self.final_pin, self.root, meta, P, anchor)

    def test_foreign_unsafe_or_incomplete_artifact_cannot_be_an_anchor(self):
        for mutate in (lambda a: a.update(job=True), lambda a: a.update(workflowSha256=None),
                       lambda a: a['artifact'].update(name='mouse-home57-publisher-1'),
                       lambda a: a['artifact']['files'].pop('signed/upgrade59/receipt.json'),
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

    @staticmethod
    def zip_bytes(files):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, raw in sorted(files.items()):
                archive.writestr(name, raw)
        return stream.getvalue()

    def transport_fixture(self):
        """Two real ZIPs containing synthetic bytes; never an actual Android acceptance claim."""
        meta, anchor, receipt = self.sealed_stage()
        source = self.pin['artifacts']['unsigned']
        source_zip = self.zip_bytes({name: (self.root / 'input/unsigned' / name).read_bytes() for name in source['files']})
        source.update(record(source_zip))
        P.write_json(self.root / 'reviewed-pin.json', self.pin)
        P.write_json(self.root / 'prepared.json', {'schema': 'mouse-home60-prepared/v1',
            'pinSHA256': hashlib.sha256(json.dumps(self.pin, sort_keys=True).encode()).hexdigest()})
        P.write_json(self.root / 'signed/apk.json', meta)
        receipt.update(sourcePinSHA256=hashlib.sha256(json.dumps(P.source_pin(self.pin), sort_keys=True).encode()).hexdigest(),
                       omittedSourceBinary=F.unsigned_reference(self.pin, P), files=F.members(self.root, P))
        P.write_json(self.root / 'signed-preflight.json', receipt)
        anchor['artifact']['files'] = {**receipt['files'], 'signed-preflight.json': record((self.root / 'signed-preflight.json').read_bytes())}
        preflight_zip = self.zip_bytes({name: (self.root / name).read_bytes() for name in anchor['artifact']['files']})
        anchor['artifact'].update(record(preflight_zip))
        final = copy.deepcopy(self.pin)
        final.update(signedPreflight=anchor, macosPublished=self.final_pin['macosPublished'])
        return final, meta, anchor, preflight_zip, source_zip

    def test_v2_transport_omits_only_the_redundant_unsigned_apk(self):
        final, meta, anchor, preflight_zip, _ = self.transport_fixture()
        F.validate_anchor(anchor)
        F.validate_source_transport(final, anchor['artifact']['files'])
        with zipfile.ZipFile(io.BytesIO(preflight_zip)) as archive:
            self.assertNotIn(F.OMITTED_UNSIGNED, archive.namelist())
            self.assertEqual(set(archive.namelist()), set(anchor['artifact']['files']))
        expected = {'input/' + kind + '/' + name for kind, artifact in final['artifacts'].items() for name in artifact['files']}
        self.assertEqual(expected - set(anchor['artifact']['files']), {F.OMITTED_UNSIGNED})
        F.verify_receipt(final, self.root, meta, P, anchor)
        for mutation in (lambda files: files.pop('input/unsigned/badging.txt'),
                         lambda files: files.pop('input/native/receipt.json'),
                         lambda files: files.__setitem__('input/unsigned/unreviewed.txt', record(b'extra'))):
            files = copy.deepcopy(anchor['artifact']['files']); mutation(files)
            with self.assertRaisesRegex(ValueError, 'Only the exact unsigned APK'):
                F.validate_source_transport(final, files)

    def test_old_schema_duplicate_apk_and_changed_source_reference_refused(self):
        final, meta, anchor, _, _ = self.transport_fixture()
        for change in (lambda a: a.update(schema='mouse-home60-signed-preflight-anchor/v1'),
                       lambda a: a['artifact']['files'].__setitem__(F.OMITTED_UNSIGNED, record(b'fixture'))):
            invalid = copy.deepcopy(anchor); change(invalid)
            with self.assertRaises(ValueError): F.validate_anchor(invalid)
        original = P.read_json(self.root / 'signed-preflight.json')
        for change in (lambda r: r.update(schema='mouse-home60-signed-preflight/v1'),
                       lambda r: r['omittedSourceBinary'].update(path='input/unsigned/badging.txt'),
                       lambda r: r['omittedSourceBinary']['artifact'].update(id=999),
                       lambda r: r['omittedSourceBinary']['member'].update(sha256='0'*64)):
            altered = copy.deepcopy(original); change(altered)
            P.write_json(self.root / 'signed-preflight.json', altered)
            with self.assertRaises(ValueError): F.verify_receipt(final, self.root, meta, P, anchor)

    def test_complete_two_archive_roundtrip_restores_before_original_acceptance(self):
        final, meta, anchor, preflight_zip, source_zip = self.transport_fixture()
        pin_path = self.root / 'final-pin.json'; P.write_json(pin_path, final)
        destination = self.root / 'restored'
        downloaded = []
        def download(command, stdout, **kwargs):
            endpoint = command[2]; downloaded.append(endpoint)
            payload = preflight_zip if endpoint == f'repos/{P.RELEASE_REPO}/actions/artifacts/{anchor["artifact"]["id"]}/zip' else source_zip
            self.assertEqual(command[-2:], ['--method', 'GET'])
            stdout.write(payload)
            return SimpleNamespace(returncode=0)
        def acceptance(pin, out, sdk):
            # The real Android/SDK acceptance is retained in production. This fixture
            # checks that every original source byte exists before that gate is called.
            for kind, item in pin['artifacts'].items(): P.verify_members(out / 'input' / kind, item['files'])
            self.assertEqual((out / F.OMITTED_UNSIGNED).read_bytes(), b'fixture')
            self.assertEqual(P.read_json(out / 'reviewed-pin.json'), self.pin)
            return meta
        with patch.object(F, 'provenance', return_value={'anchor': anchor}), patch.object(F.subprocess, 'run', side_effect=download), \
             patch.object(P, 'provenance', return_value={'fixture': True}), patch.object(P, 'verify_signed_acceptance', side_effect=acceptance) as accepted, \
             patch.object(P, 'verify_macos_order', return_value={}) as mac:
            F.restore(final, pin_path, destination, self.root, P)
        self.assertEqual(downloaded, [f'repos/{P.RELEASE_REPO}/actions/artifacts/{anchor["artifact"]["id"]}/zip',
                                     f'repos/{P.SOURCE_REPO}/actions/artifacts/{self.pin["artifacts"]["unsigned"]["id"]}/zip'])
        accepted.assert_called_once(); mac.assert_called_once()
        F.verify_restored(final, destination, meta)
        self.assertEqual((destination / 'signed-preflight.json').read_bytes(), (self.root / 'signed-preflight.json').read_bytes())
        self.assertEqual((destination / 'reviewed-pin.json').read_bytes(), (self.root / 'reviewed-pin.json').read_bytes())
        (destination / F.OMITTED_UNSIGNED).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Exact original unsigned APK'):
            F.verify_restored(final, destination, meta)

    def test_unsigned_zip_tamper_or_metadata_mismatch_never_restores_apk(self):
        final, _, _, _, source_zip = self.transport_fixture()
        for name, payload, bad_metadata in (('bad-zip', source_zip + b'tamper', False), ('bad-metadata', source_zip, True)):
            destination = self.root / name
            (destination / 'input/unsigned').mkdir(parents=True)
            for member in self.pin['artifacts']['unsigned']['files']:
                if member != P.UNSIGNED:
                    (destination / 'input/unsigned' / member).write_bytes(b'changed' if bad_metadata else b'fixture')
            def download(command, stdout, **kwargs):
                stdout.write(payload); return SimpleNamespace(returncode=0)
            with patch.object(F.subprocess, 'run', side_effect=download):
                with self.assertRaises(ValueError): F.restore_unsigned(final, destination, P, {'fixture': True})
            self.assertFalse((destination / F.OMITTED_UNSIGNED).exists())

    def test_missing_or_extra_raw_evidence_and_existing_binary_fail_closed(self):
        final, meta, anchor, _, _ = self.transport_fixture()
        with self.assertRaisesRegex(ValueError, 'unexpectedly supplied'):
            F.verify_receipt(final, self.root, meta, P, anchor, source_binary_present=False)
        with patch.object(F.subprocess, 'run') as command:
            with self.assertRaisesRegex(ValueError, 'cannot replace'):
                F.restore_unsigned(final, self.root, P, {'fixture': True})
            command.assert_not_called()
        self.write('signed/extra.json', b'extra')
        with self.assertRaisesRegex(ValueError, 'raw files changed'):
            F.verify_receipt(final, self.root, meta, P, anchor)

    def test_uploaded_archive_and_review_anchor_must_be_below_512_mib(self):
        anchor = preflight_anchor()
        artifact = {'id': anchor['artifact']['id'], 'name': anchor['artifact']['name'], 'expired': False,
                    'size_in_bytes': F.ARCHIVE_LIMIT - 1, 'digest': 'sha256:' + '1'*64,
                    'workflow_run': {'id': anchor['run'], 'head_sha': anchor['publisher']}}
        F.validate_uploaded_artifact(artifact, artifact['id'], anchor['run'], anchor['attempt'], anchor['publisher'])
        for size in (0, True, F.ARCHIVE_LIMIT, F.ARCHIVE_LIMIT + 1):
            with self.assertRaises(ValueError):
                F.validate_uploaded_artifact({**artifact, 'size_in_bytes': size}, artifact['id'], anchor['run'], anchor['attempt'], anchor['publisher'])
            changed = copy.deepcopy(anchor); changed['artifact']['size'] = size
            with self.assertRaises(ValueError): F.validate_anchor(changed)


class UploadedMetadataObservation(unittest.TestCase):
    def setUp(self):
        anchor = preflight_anchor()
        self.args = (anchor['artifact']['id'], anchor['run'], anchor['attempt'], anchor['publisher'])
        self.artifact = {'id': self.args[0], 'name': anchor['artifact']['name'], 'expired': False,
                         'size_in_bytes': 282409928, 'digest': 'sha256:' + '1' * 64,
                         'workflow_run': {'id': self.args[1], 'head_sha': self.args[3]}}
        self.secret = 'synthetic-token-do-not-log-58'
        self.clock = 100.0
        self.delays = []
        self.output = io.StringIO()
        self.addCleanup(patch.stopall)
        patch.object(F.time, 'monotonic', side_effect=lambda: self.clock).start()
        patch.object(F.time, 'sleep', side_effect=self.sleep).start()

    def sleep(self, seconds):
        self.delays.append(seconds)
        self.clock += seconds

    def response(self, status=200, artifact=None, stderr=None, body=None):
        if body is None: body = json.dumps(self.artifact if artifact is None else artifact)
        stdout = f'HTTP/2.0 {status} Status\r\nX-Diagnostic: {self.secret}\r\n\r\n{body}'.encode()
        error = '' if status == 200 else f'gh: {self.secret} (HTTP {status})\n'
        return SimpleNamespace(returncode=0 if status == 200 else 1, stdout=stdout,
                               stderr=(error if stderr is None else stderr).encode())

    def observations(self):
        raw = self.output.getvalue()
        self.assertNotIn(self.secret, raw)
        rows = [json.loads(line.removeprefix('MOUSE_HOME60_UPLOAD_OBSERVATION ')) for line in raw.splitlines()]
        for row in rows:
            self.assertEqual(row['expected'], {'repository': F.REPO, 'artifact': self.args[0],
                'name': self.artifact['name'], 'run': self.args[1], 'attempt': self.args[2], 'publisher': self.args[3]})
        return rows

    def test_only_explicit_transient_http_errors_retry_the_same_get(self):
        for status in (404, 408, 429, 500, 503, 599):
            with self.subTest(status=status):
                self.output = io.StringIO(); self.delays = []
                with patch.object(F.subprocess, 'run', side_effect=[self.response(status), self.response()]) as command, redirect_stdout(self.output):
                    self.assertEqual(F.verify_uploaded_artifact(*self.args), self.artifact['size_in_bytes'])
                self.assertEqual(command.call_count, 2)
                self.assertEqual(command.call_args_list[0], command.call_args_list[1])
                self.assertEqual(command.call_args.args[0], ['gh', 'api', f'repos/{F.REPO}/actions/artifacts/{self.args[0]}',
                    '--hostname', 'github.com', '--method', 'GET', '--include'])
                self.assertEqual(self.delays, [1])
                rows = self.observations()
                self.assertEqual([r['outcome'] for r in rows], ['transient-http-error', 'verified'])
                self.assertEqual([r['httpStatus'] for r in rows], [status, 200])
                self.assertEqual([r['returncode'] for r in rows], [1, 0])

    def test_permanent_http_unknown_and_client_errors_never_retry(self):
        cases = [self.response(status) for status in (400, 401, 403, 410, 422)] + [
            SimpleNamespace(returncode=1, stdout=b'', stderr=self.secret.encode()),
            self.response(200, stderr='gh: denied (HTTP 403)'),
            OSError(self.secret),
            F.subprocess.TimeoutExpired(['gh'], 10, output=b'HTTP/2.0 403 Forbidden\r\n\r\n', stderr=self.secret.encode())]
        for result in cases:
            with self.subTest(result=type(result).__name__):
                self.output = io.StringIO(); self.delays = []
                with patch.object(F.subprocess, 'run', side_effect=[result]) as command, redirect_stdout(self.output):
                    with self.assertRaises(ValueError) as error: F.verify_uploaded_artifact(*self.args)
                self.assertNotIn(self.secret, str(error.exception))
                self.assertEqual(command.call_count, 1); self.assertEqual(self.delays, [])
                self.assertFalse(self.observations()[0]['retry'])

    def test_timeout_records_safe_diagnostics_then_retries(self):
        timeout = F.subprocess.TimeoutExpired(['gh'], 10, output=b'HTTP/2.0 200 OK\r\n\r\n' + self.secret.encode(), stderr=self.secret.encode())
        with patch.object(F.subprocess, 'run', side_effect=[timeout, self.response()]) as command, redirect_stdout(self.output):
            self.assertEqual(F.verify_uploaded_artifact(*self.args), self.artifact['size_in_bytes'])
        self.assertEqual(command.call_count, 2)
        rows = self.observations()
        self.assertTrue(rows[0]['timeout']); self.assertIsNone(rows[0]['returncode'])
        self.assertEqual(rows[0]['httpStatus'], 200); self.assertEqual(rows[0]['outcome'], 'transport-timeout')
        self.assertEqual(rows[1]['outcome'], 'verified')

    def test_four_transient_failures_exhaust_attempt_budget(self):
        with patch.object(F.subprocess, 'run', return_value=self.response(404)) as command, redirect_stdout(self.output):
            with self.assertRaisesRegex(ValueError, 'retry-budget-exhausted'): F.verify_uploaded_artifact(*self.args)
        self.assertEqual(command.call_count, 4); self.assertEqual(self.delays, [1, 2, 4])
        rows = self.observations()
        self.assertEqual([r['readAttempt'] for r in rows], [1, 2, 3, 4])
        self.assertEqual([r['retry'] for r in rows], [True, True, True, False])

    def test_timeouts_share_absolute_deadline_and_shrink_last_request(self):
        limits = []
        def timeout(command, **kwargs):
            limits.append(kwargs['timeout']); self.clock += kwargs['timeout']
            raise F.subprocess.TimeoutExpired(command, kwargs['timeout'])
        with patch.object(F.subprocess, 'run', side_effect=timeout) as command, redirect_stdout(self.output):
            with self.assertRaisesRegex(ValueError, 'deadline-exhausted'): F.verify_uploaded_artifact(*self.args)
        self.assertEqual(command.call_count, 4); self.assertEqual(limits, [10, 10, 10, 8])
        self.assertEqual(self.clock, 145); self.assertEqual(self.observations()[-1]['elapsedMs'], 45000)

    def test_late_success_is_refused_after_absolute_deadline(self):
        def late(command, **kwargs):
            self.clock += 46
            return self.response()
        with patch.object(F.subprocess, 'run', side_effect=late) as command, redirect_stdout(self.output):
            with self.assertRaisesRegex(ValueError, 'deadline-exhausted'): F.verify_uploaded_artifact(*self.args)
        self.assertEqual(command.call_count, 1); self.assertEqual(self.delays, [])
        self.assertEqual(self.observations()[0]['outcome'], 'deadline-exhausted')

    def test_success_status_cannot_bypass_metadata_parser_or_identity(self):
        variants = [self.response(body=body) for body in ('[]', '{malformed ' + self.secret, '{"message":"HTTP 404"}')]
        for change in ({'id': self.args[0] + 1}, {'name': self.secret}, {'expired': True},
                       {'size_in_bytes': F.ARCHIVE_LIMIT}, {'digest': self.secret},
                       {'workflow_run': {'id': self.args[1] + 1, 'head_sha': self.args[3]}},
                       {'workflow_run': {'id': self.args[1], 'head_sha': '0' * 40}}):
            variants.append(self.response(artifact={**self.artifact, **change}))
        variants.append(self.response(body='x' * 65537))
        variants.append(SimpleNamespace(returncode=0, stdout=json.dumps(self.artifact).encode(), stderr=b''))
        for response in variants:
            self.output = io.StringIO(); self.delays = []
            with patch.object(F.subprocess, 'run', return_value=response) as command, redirect_stdout(self.output):
                with self.assertRaises(ValueError): F.verify_uploaded_artifact(*self.args)
            self.assertEqual(command.call_count, 1); self.assertEqual(self.delays, [])
            self.assertFalse(self.observations()[0]['retry'])

    def test_cli_http_error_can_be_observed_without_a_response_body(self):
        failure = SimpleNamespace(returncode=1, stdout=b'', stderr=f'gh: {self.secret} (HTTP 404)\n'.encode())
        with patch.object(F.subprocess, 'run', side_effect=[failure, self.response()]), redirect_stdout(self.output):
            F.verify_uploaded_artifact(*self.args)
        rows = self.observations()
        self.assertEqual(rows[0]['httpStatus'], 404); self.assertTrue(rows[0]['retry'])


if __name__ == '__main__':
    unittest.main()
