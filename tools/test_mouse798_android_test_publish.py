"""Refusal cases for the separate owner-requested test release contract."""
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock
import warnings
import zipfile


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PUBLISH = load('test_android198_explicit_test_publisher', 'mouse798-android-test-publish.py')
PRODUCTION = load('test_android63_unchanged_production_contract', 'mouse663-android-publish.py')
FILTER_FIXTURE = load('test_android64_network_fixture', 'test_mouse664_android_filter.py')


def fixture():
    # Synthetic metadata exercises only shape/refusal logic, never source
    # provenance, signing, installation or any release readiness assertion.
    pin = json.loads(Path(__file__).with_name('mouse798-android-test-prepare-pin.json').read_text())
    pin.update(template=False, enabled=True, readiness=True, source='a' * 40, run=101, attempt=1,
               workflowSha256='b' * 64, debugApkSha256='c' * 64)
    pin['engine'] = {'kind': 'diagnostic-custom-rgba', 'coordinate': PUBLISH.ENGINE_COORDINATE,
                     'aar': {'size': 400, 'sha256': 'd' * 64},
                     'provenance': {'repository': PUBLISH.SOURCE_REPO, 'source': 'e' * 40, 'run': 90, 'attempt': 1,
                                    'job': 901, 'artifact': {'id': 902, 'name': 'mouse63-test-gecko-maven-90-1',
                                                          'size': 500, 'sha256': 'f' * 64},
                                    'aarMember': PUBLISH.ENGINE_AAR_MEMBER}}
    pin['artifacts'] = {kind: {'job': 1001 + i, 'id': 2001 + i, 'size': 100, 'sha256': str(i + 1) * 64,
                              'files': {name: {'size': 1, 'sha256': '0' * 64} for name in names}}
                        for i, (kind, names) in enumerate([('unsigned', PUBLISH.UNSIGNED_FILES), ('native', PUBLISH.NATIVE_FILES)])}
    return pin


class TestExplicitTestContract(unittest.TestCase):
    def configure(self, pin, module=PUBLISH, publication=False):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'pin.json'
            path.write_text(json.dumps(pin))
            return module.configure(path, publication=publication)

    def test_reviewed_test_shape_does_not_call_network_or_sign(self):
        pin = fixture()
        self.assertEqual(self.configure(pin), pin)

    def test_disabled_template_and_false_acceptance_cannot_be_overridden(self):
        for key, value in [('enabled', False), ('readiness', False), ('template', True), ('releaseMode', 'production'),
                           ('productionQualified', True), ('fullAcceptance', True), ('physicalPhoneVerified', True), ('customEngine', False)]:
            with self.subTest(key=key):
                pin = fixture(); pin[key] = value
                with self.assertRaises(ValueError): self.configure(pin)

    def test_test_pin_cannot_enter_unchanged_production_contract(self):
        with self.assertRaises(ValueError): self.configure(fixture(), module=PRODUCTION)

    def test_unreviewed_engine_substitution_or_origin_is_rejected(self):
        mutations = [lambda p: p['engine'].update(kind='public-maven'),
                     lambda p: p['engine']['provenance'].update(repository='someone/else'),
                     lambda p: p['engine']['provenance']['artifact'].update(name='old-native.zip'),
                     lambda p: p['engine']['provenance'].update(aarMember='../foreign.aar'),
                     lambda p: p['engine']['aar'].update(sha256='unknown'),
                     lambda p: p['engine']['provenance'].update(attempt=True)]
        for mutate in mutations:
            pin = fixture(); mutate(pin)
            with self.assertRaises(ValueError): self.configure(pin)

    def test_existing_installed_package_signer_and_baseline_are_preserved(self):
        for key, value in [('versionCode', 661), ('version', '6.0.61'), ('signerSha256', '1' * 64), ('path', 'channels/foreign.json')]:
            pin = fixture(); pin['existingFeed'][key] = value
            with self.assertRaises(ValueError): self.configure(pin)
        pin = fixture(); pin['upgradeBaseline']['sha256'] = '2' * 64
        with self.assertRaises(ValueError): self.configure(pin)

    def test_missing_originals_private_members_and_same_job_are_rejected(self):
        mutations = [lambda p: p['artifacts']['unsigned']['files'].pop('test-scope.json'),
                     lambda p: p['artifacts']['native']['files'].pop('home63-pull-refresh-server.json'),
                     lambda p: p['artifacts']['native']['files'].pop(PUBLISH.FILTER.LOG),
                     lambda p: p['artifacts']['native']['files'].pop(PUBLISH.FILTER.PROOF),
                     lambda p: p['artifacts']['native']['files'].pop('screens/home54-evidence/' + PUBLISH.FILTER.PROOF),
                     lambda p: p['artifacts']['native']['files'].update({'private.key': {'size': 1, 'sha256': '0' * 64}}),
                     lambda p: p['artifacts']['native'].update(job=p['artifacts']['unsigned']['job']),
                     lambda p: p['artifacts']['native'].update(id=p['artifacts']['unsigned']['id'])]
        for mutate in mutations:
            pin = fixture(); mutate(pin)
            with self.assertRaises(ValueError): self.configure(pin)

    def test_first_update_note_must_disclose_test_scope(self):
        pin = fixture(); pin['changes'] = ['Everything passed; final production release']
        with self.assertRaises(ValueError): self.configure(pin)

    def test_publication_needs_distinct_completed_test_anchor(self):
        with self.assertRaises(ValueError): self.configure(fixture(), publication=True)
        helper = PUBLISH.preflight_helper()
        self.assertEqual(helper.BRANCH, 'mouse/publish198-test-android')
        self.assertEqual(helper.WORKFLOW, '.github/workflows/prepare-mouse798-android-test.yml')
        self.assertEqual(helper.ANCHOR_SCHEMA, 'mouse-home198-test-signed-preflight-anchor/v1')
        self.assertEqual(PRODUCTION.preflight_helper().ANCHOR_SCHEMA, 'mouse-home63-signed-preflight-anchor/v2')


class TestNativeFilterReleaseGate(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)
        self.mirror = self.directory / 'screens/home54-evidence'
        self.mirror.mkdir(parents=True)
        self.apk = FILTER_FIXTURE.write_apk(self.directory / 'unsigned.apk')
        self.raw = json.dumps(FILTER_FIXTURE.fixture()).encode()
        self.log = FILTER_FIXTURE.instrumentation()
        (self.directory / PUBLISH.FILTER.PROOF).write_bytes(self.raw)
        (self.mirror / PUBLISH.FILTER.PROOF).write_bytes(self.raw)
        (self.directory / PUBLISH.FILTER.LOG).write_bytes(self.log)
        self.receipt = {'filterInstrumentationSelector': PUBLISH.FILTER.SELECTOR,
                        'filterInstrumentation': PUBLISH.FILTER.verify_instrumentation(self.log),
                        'filterProof': {'file': PUBLISH.FILTER.PROOF, 'size': len(self.raw),
                                        'sha256': hashlib.sha256(self.raw).hexdigest()},
                        'filterReview': PUBLISH.FILTER.verify_filter_evidence(FILTER_FIXTURE.fixture(), FILTER_FIXTURE.ASSET_DIGESTS)}

    def tearDown(self):
        self.temp.cleanup()

    def test_original_native_records_and_actual_unsigned_assets_are_rechecked(self):
        review = PUBLISH.validate_filter_native(self.directory, self.receipt, self.apk)
        self.assertEqual(review, self.receipt['filterReview'])
        self.assertEqual(len(review['visits']), 12)

    def test_receipt_claims_cannot_replace_method_originals_or_unsigned_asset_equality(self):
        for mutation in ('selector', 'log-binding', 'proof-binding', 'review-boolean', 'mirror', 'unsigned-asset'):
            receipt = copy.deepcopy(self.receipt)
            (self.mirror / PUBLISH.FILTER.PROOF).write_bytes(self.raw)
            FILTER_FIXTURE.write_apk(self.apk)
            if mutation == 'selector': receipt['filterInstrumentationSelector'] = 'other.Class#method'
            if mutation == 'log-binding': receipt['filterInstrumentation']['sha256'] = '0' * 64
            if mutation == 'proof-binding': receipt['filterProof']['sha256'] = '0' * 64
            if mutation == 'review-boolean': receipt['filterReview'] = {'passed': True}
            if mutation == 'mirror': (self.mirror / PUBLISH.FILTER.PROOF).write_bytes(self.raw + b' ')
            if mutation == 'unsigned-asset':
                FILTER_FIXTURE.write_apk(self.apk, {**FILTER_FIXTURE.ASSET_BYTES, 'background.js': b'changed runtime'})
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                PUBLISH.validate_filter_native(self.directory, receipt, self.apk)


def synthetic_zip(items, compression=zipfile.ZIP_DEFLATED):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression) as archive:
        for name, raw in items:
            archive.writestr(name, raw)
    return output.getvalue()


def synthetic_optimized_zip(raw):
    # The same duplicated-directory fixture as the source receiver's tests.
    end_at = raw.rfind(b'PK\x05\x06')
    end = list(struct.unpack_from('<4s4H2LH', raw, end_at))
    central = bytearray(raw[end[6]:end_at])
    local = raw[:end[6]]
    lower = 4 + len(central) + 22
    cursor = 0
    for _ in range(end[4]):
        offset = struct.unpack_from('<L', central, cursor + 42)[0]
        struct.pack_into('<L', central, cursor + 42, lower + offset)
        cursor += 46 + sum(struct.unpack_from('<3H', central, cursor + 28))
    assert cursor == len(central)
    end[6] = 4
    encoded = struct.pack('<4s4H2LH', *end)
    return struct.pack('<L', lower + len(local)) + central + encoded + local + encoded


class TestExactOptimizedLicenseRead(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.env = mock.patch.dict(os.environ, {'RUNNER_TEMP': str(self.root)})
        self.env.start()
        self.raw = b'<html>synthetic full license notices</html>'
        self.expected = {'path': PUBLISH.OMNI.LICENSE_PAGE, 'bytes': len(self.raw),
                         'sha256': hashlib.sha256(self.raw).hexdigest()}

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def package(self, omni):
        apk = self.root / 'candidate.apk'
        apk.write_bytes(synthetic_zip([('assets/omni.ja', omni)]))
        return apk

    def test_standard_and_optimized_omni_are_read_without_changing_apk(self):
        normal = synthetic_zip([(PUBLISH.OMNI.LICENSE_PAGE, self.raw), ('chrome/other.txt', b'retained')])
        for data in (normal, synthetic_optimized_zip(normal)):
            apk = self.package(data)
            original = apk.read_bytes()
            self.assertEqual(PUBLISH.OMNI.verify_apk_license(apk, self.expected), self.expected)
            self.assertEqual(apk.read_bytes(), original)
            self.assertFalse(list(self.root.glob('mouse63-test-license-*')))

    def test_missing_changed_duplicate_and_unsafe_license_are_rejected(self):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            cases = [synthetic_zip([('other', self.raw)]),
                     synthetic_zip([(PUBLISH.OMNI.LICENSE_PAGE, b'x' * len(self.raw))]),
                     synthetic_zip([(PUBLISH.OMNI.LICENSE_PAGE, self.raw)] * 2),
                     synthetic_zip([(PUBLISH.OMNI.LICENSE_PAGE, self.raw), ('../escape', b'no')])]
        for original in cases:
            for data in (original, synthetic_optimized_zip(original)):
                with self.assertRaises(PUBLISH.OMNI.Refusal):
                    PUBLISH.OMNI.verify_apk_license(self.package(data), self.expected)
                self.assertFalse(list(self.root.glob('mouse63-test-license-*')))

    def test_optimized_directory_copy_and_original_offsets_are_checked(self):
        data = synthetic_optimized_zip(synthetic_zip([(PUBLISH.OMNI.LICENSE_PAGE, self.raw)]))
        end = struct.unpack_from('<4s4H2LH', data, len(data) - 22)
        bad_copy = bytearray(data); bad_copy[4 + end[5] + 20] ^= 1
        bad_offset = bytearray(data); struct.pack_into('<L', bad_offset, 4 + 42, 1)
        for invalid in (bad_copy, bad_offset):
            with self.assertRaises(PUBLISH.OMNI.Refusal):
                PUBLISH.OMNI.verify_apk_license(self.package(invalid), self.expected)
            self.assertFalse(list(self.root.glob('mouse63-test-license-*')))

    def test_original_license_crc_is_verified(self):
        data = bytearray(synthetic_optimized_zip(synthetic_zip([(PUBLISH.OMNI.LICENSE_PAGE, self.raw)], zipfile.ZIP_STORED)))
        local = struct.unpack_from('<L', data, 4 + 42)[0]
        name_size, extra_size = struct.unpack_from('<2H', data, local + 26)
        data[local + 30 + name_size + extra_size] ^= 1
        with self.assertRaises(zipfile.BadZipFile):
            PUBLISH.OMNI.verify_apk_license(self.package(data), self.expected)
        self.assertFalse(list(self.root.glob('mouse63-test-license-*')))


if __name__ == '__main__':
    unittest.main()
