import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import unittest
import zipfile


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


p = module('desktop56_test_publisher', 'mouse656-desktop-publish.py')
s = module('desktop56_test_site', 'mouse656-desktop-site.py')


def fixture_pin():
    """Synthetic refusal-test fixture; never used as release evidence."""
    pin = {'schema': 1, 'version': p.VERSION, 'template': False,
           'publicationMode': 'desktop-channels-and-website', 'physicalPhoneVerified': False, 'fullAcceptance': False,
           'source': 'a' * 40, 'branch': 'mouse/desktop56', 'workflow': p.SOURCE_WORKFLOW,
           'run': 1, 'attempt': 1, 'jobs': {}, 'artifacts': {}, 'files': {}, 'changes': ['Synthetic unit fixture']}
    for number, key in enumerate(sorted(p.REQUIRED_JOBS), 10):
        runner = 'macos-26' if key == 'mouse-arm64' else 'windows-2022' if key == 'mouse-windows-x64' else 'windows-latest' if key == 'mouse-windows-x64-modern' else 'ubuntu-24.04'
        pin['jobs'][key] = {'id': number, 'name': key, 'runner': runner}
    for kind, definition in p.KINDS.items():
        files = {definition['package'], definition['manifest'], 'SHA256SUMS.txt'}
        if kind == 'macos':
            files.add('Mouse-Browser-6.0.56-mac-arm64.zip')
        pin['files'][kind] = {name: {'size': 42, 'sha256': 'b' * 64} for name in files}
    artifact_jobs = {'macos': 'mouse-arm64', 'windows': 'mouse-windows-x64',
                     'windows-modern': 'mouse-windows-x64-modern', 'android': 'port-android-native'}
    for number, key in enumerate(('macos-candidate', 'windows-candidate', *p.PROOF_NAMES), 30):
        kind = key.removesuffix('-candidate')
        name = p.KINDS[kind]['candidate'] if key.endswith('-candidate') else p.PROOF_NAMES[key] + '1'
        pin['artifacts'][key] = {'id': number, 'name': name, 'job': artifact_jobs[kind], 'size': 100, 'sha256': 'c' * 64}
    return pin


class PinTests(unittest.TestCase):
    def check(self, pin):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'pin.json'
            path.write_text(json.dumps(pin))
            return p.configure(path)

    def test_exact_fixture_contract(self):
        self.assertEqual(self.check(fixture_pin()), fixture_pin())

    def test_rejects_unreviewed_and_claimed_physical_acceptance(self):
        for key, value in (('template', True), ('physicalPhoneVerified', True), ('fullAcceptance', True),
                           ('workflow', '.github/workflows/other.yml'), ('branch', 'main'),
                           ('source', 'latest'), ('publicationMode', 'owner-prerelease-only')):
            with self.subTest(key=key):
                pin = fixture_pin()
                pin[key] = value
                with self.assertRaises(ValueError):
                    self.check(pin)

    def test_rejects_missing_or_reused_native_gates(self):
        pin = fixture_pin()
        del pin['jobs']['mouse-windows-x64-modern']
        with self.assertRaises(ValueError):
            self.check(pin)
        pin = fixture_pin()
        pin['jobs']['mouse-arm64']['id'] = pin['jobs']['port-ui']['id']
        with self.assertRaises(ValueError):
            self.check(pin)
        pin = fixture_pin()
        pin['jobs']['mouse-windows-x64']['runner'] = 'ubuntu-24.04'
        with self.assertRaises(ValueError):
            self.check(pin)

    def test_rejects_artifact_rebinding_or_extra_payload(self):
        for change in ('job', 'id', 'member'):
            pin = fixture_pin()
            if change == 'job':
                pin['artifacts']['windows-modern']['job'] = 'mouse-arm64'
            elif change == 'id':
                pin['artifacts']['windows-modern']['id'] = pin['artifacts']['android']['id']
            else:
                pin['files']['macos']['other.exe'] = {'size': 42, 'sha256': 'b' * 64}
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.check(pin)


class ArchiveTests(unittest.TestCase):
    def extract(self, entries, files=None):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / 'source.zip'
            with zipfile.ZipFile(archive, 'w') as bundle:
                for name, data in entries:
                    bundle.writestr(name, data)
            p.extract(archive, root / 'out', files)
            return {file.relative_to(root / 'out').as_posix(): file.read_bytes()
                    for file in (root / 'out').rglob('*') if file.is_file()}

    def test_valid_bytes_are_checked_and_extracted(self):
        expected = {'proof.json': {'size': 2, 'sha256': hashlib.sha256(b'{}').hexdigest()}}
        self.assertEqual(self.extract([('proof.json', b'{}')], expected), {'proof.json': b'{}'})

    def test_refuses_escape_absolute_and_windows_special_paths(self):
        for name in ('../outside', '/absolute', 'C:/outside', 'a\\outside', 'a/../outside', 'a//b'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.extract([(name, b'x')])

    def test_refuses_link_special_case_collision_and_wrong_hash(self):
        link = zipfile.ZipInfo('linked')
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        special = zipfile.ZipInfo('pipe')
        special.external_attr = (stat.S_IFIFO | 0o600) << 16
        for entries in ([(link, b'../outside')], [(special, b'x')], [('A', b'x'), ('a', b'y')]):
            with self.subTest(entries=str(entries)), self.assertRaises(ValueError):
                self.extract(entries)
        with self.assertRaises(ValueError):
            self.extract([('proof.json', b'{}')], {'proof.json': {'size': 2, 'sha256': '0' * 64}})


class LeaseTests(unittest.TestCase):
    def baseline(self):
        return {'blobs': {**{value['feed']: value['previousBlob'] for value in p.KINDS.values()},
                          'channels/mouse/home-android.json': 'a', 'platforms/linux/mouse-x64/latest.json': 'b', 'registry.json': 'c'}}

    def test_prior_feeds_must_be_exact(self):
        before = self.baseline()
        p.validate_previous_registry(before)
        before['blobs'][p.KINDS['windows']['feed']] = 'another-commit'
        with self.assertRaises(ValueError):
            p.validate_previous_registry(before)

    def test_activation_is_exactly_two_feeds_preserving_every_other_blob(self):
        before = self.baseline()
        expected = {value['feed']: str(number) * 40 for number, value in enumerate(p.KINDS.values(), 1)}
        after = copy.deepcopy(before)
        after['blobs'].update(expected)
        p.check_registry_change(before, after, expected)
        after['blobs']['channels/mouse/home-android.json'] = 'changed'
        with self.assertRaises(ValueError):
            p.check_registry_change(before, after, expected)
        after = copy.deepcopy(before)
        after['blobs'].update(expected)
        after['blobs']['unexpected'] = 'new'
        with self.assertRaises(ValueError):
            p.check_registry_change(before, after, expected)


class ProvenanceTests(unittest.TestCase):
    def test_rejects_another_run_job_window_or_digest(self):
        expected = {'id': 2, 'name': 'proof', 'size': 100, 'sha256': 'b' * 64}
        run = {'id': 1, 'head_sha': 'a' * 40, 'repository': {'id': 3}, 'head_repository': {'id': 3}}
        job = {'started_at': '2026-12-02T00:00:00Z', 'completed_at': '2026-12-02T00:30:00Z'}
        artifact = {'id': 2, 'name': 'proof', 'size_in_bytes': 100, 'digest': 'sha256:' + 'b' * 64,
                    'expired': False, 'created_at': '2026-12-02T00:10:00Z', 'updated_at': '2026-12-02T00:11:00Z',
                    'workflow_run': {'id': 1, 'head_sha': 'a' * 40, 'repository_id': 3, 'head_repository_id': 3}}
        p.verify_artifact_record(artifact, expected, run, job)
        for key, value in (('digest', 'sha256:' + 'c' * 64), ('expired', True), ('created_at', '2026-12-01T00:00:00Z')):
            mutated = copy.deepcopy(artifact)
            mutated[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                p.verify_artifact_record(mutated, expected, run, job)
        artifact['workflow_run']['head_sha'] = 'd' * 40
        with self.assertRaises(ValueError):
            p.verify_artifact_record(artifact, expected, run, job)


class WebsiteTests(unittest.TestCase):
    def test_catalog_cannot_use_github_link_stale_version_or_changed_android(self):
        expected = {kind: {'platform': kind, 'version': version, 'filename': kind + '.bin',
                           'url': '/downloads/' + kind + '.bin', 'size': 1, 'sha256': 'a' * 64}
                    for kind, version in (('macos', p.VERSION), ('windows', p.VERSION), ('linux', '6.0.42'), ('android', '6.0.55'))}
        catalog = {'schema': 1, 'version': p.VERSION, 'files': [expected[key] for key in ('macos', 'windows', 'linux')], 'android': expected['android']}
        s.validate_catalog(catalog, expected)
        for field, value in (('url', 'https://github.com/unreviewed'), ('version', '6.0.46')):
            mutated = copy.deepcopy(catalog)
            mutated['files'][1][field] = value
            with self.assertRaises(ValueError):
                s.validate_catalog(mutated, expected)
        mutated = copy.deepcopy(catalog)
        mutated['android']['sha256'] = 'b' * 64
        with self.assertRaises(ValueError):
            s.validate_catalog(mutated, expected)

    def test_receipt_must_bind_successful_native_publication(self):
        good = {'schema': 1, 'version': p.VERSION, 'pass': True, 'publisher': 'a' * 40,
                'publisherRun': 1, 'publisherAttempt': 1, 'channelsActivated': True,
                'freshPublisherInstallVerified': True, 'protectedFeedsAndPredecessorsPreserved': True,
                'physicalPhoneVerified': False, 'fullAcceptance': False,
                'releases': {'macos': {}, 'windows': {}}, 'feedIntent': {'feeds': {'macos': {}, 'windows': {}}}}
        s.validate_receipt(good, 'a' * 40, 1, 1)
        for key in ('pass', 'channelsActivated', 'freshPublisherInstallVerified'):
            mutated = {**good, key: False}
            with self.assertRaises(ValueError):
                s.validate_receipt(mutated, 'a' * 40, 1, 1)
        with self.assertRaises(ValueError):
            s.validate_receipt(good, 'b' * 40, 1, 1)


if __name__ == '__main__':
    unittest.main()
