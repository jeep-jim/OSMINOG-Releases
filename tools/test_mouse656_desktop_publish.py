import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


p = module('desktop56_test_publisher', 'mouse656-desktop-publish.py')
s = module('desktop56_test_site', 'mouse656-desktop-site.py')


def fixture_macos_anchor():
    """Synthetic prior-publication fixture, never a real release identity."""
    return {'publisher': 'd' * 40, 'source': 'a' * 40, 'sourceRun': 1, 'sourceAttempt': 1,
            'releaseId': 100, 'feedBlob': 'e' * 40, 'package': {'size': 2048, 'sha256': 'b' * 64},
            'releaseSnapshotSHA256': 'c' * 64, 'publicationReceiptSHA256': 'f' * 64,
            'website': {'run': 2, 'attempt': 1, 'job': 200,
                        'artifact': {'id': 201, 'name': 'mouse56-website-1', 'size': 100, 'sha256': 'e' * 64}}}


def fixture_pin(scope='macos'):
    """Synthetic refusal-test fixture; never used as release evidence."""
    pin = {'schema': 1, 'version': p.VERSION, 'scope': scope, 'template': False,
           'publicationMode': 'desktop-channels-and-website', 'physicalPhoneVerified': False, 'fullAcceptance': False,
           'source': 'a' * 40, 'branch': 'mouse/desktop56', 'workflow': p.SOURCE_WORKFLOW,
           'run': 1, 'attempt': 1, 'jobs': {}, 'artifacts': {}, 'files': {}, 'changes': ['Synthetic unit fixture']}
    if scope == 'windows':
        pin['macosPublished'] = fixture_macos_anchor()
    for number, key in enumerate(sorted(p.required_jobs(pin)), 10):
        runner = 'macos-26' if key == 'mouse-arm64' else 'windows-2022' if key == 'mouse-windows-x64' else 'windows-latest' if key == 'mouse-windows-x64-modern' else 'ubuntu-22.04' if key == 'port-ui' else 'ubuntu-24.04'
        pin['jobs'][key] = {'id': number, 'name': p.JOB_NAMES[key], 'runner': runner}
    for kind, definition in p.scoped_kinds(pin).items():
        files = {definition['package'], definition['manifest'], 'SHA256SUMS.txt'}
        if kind == 'macos':
            files.add('Mouse-Browser-6.0.56-mac-arm64.zip')
        pin['files'][kind] = {name: {'size': 42, 'sha256': 'b' * 64} for name in files}
    artifact_jobs = {'macos': 'mouse-arm64', 'windows': 'mouse-windows-x64',
                     'windows-modern': 'mouse-windows-x64-modern', 'android': 'port-android-native'}
    for number, key in enumerate((scope + '-candidate', *p.PLATFORM_PROOFS[scope]), 30):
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
        for scope in p.KINDS:
            self.assertEqual(self.check(fixture_pin(scope)), fixture_pin(scope))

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
        pin = fixture_pin('windows')
        del pin['jobs']['mouse-windows-x64-modern']
        with self.assertRaises(ValueError):
            self.check(pin)
        pin = fixture_pin()
        pin['jobs']['mouse-arm64']['id'] = pin['jobs']['port-ui']['id']
        with self.assertRaises(ValueError):
            self.check(pin)
        pin = fixture_pin('windows')
        pin['jobs']['mouse-windows-x64']['runner'] = 'ubuntu-24.04'
        with self.assertRaises(ValueError):
            self.check(pin)

    def test_rejects_artifact_rebinding_or_extra_payload(self):
        for change in ('job', 'id', 'member'):
            pin = fixture_pin('windows')
            if change == 'job':
                pin['artifacts']['windows-modern']['job'] = 'mouse-arm64'
            elif change == 'id':
                pin['artifacts']['windows-modern']['id'] = pin['artifacts']['android']['id']
            else:
                pin['files']['windows']['other.exe'] = {'size': 42, 'sha256': 'b' * 64}
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.check(pin)

    def test_scope_is_explicit_and_cannot_mix_or_drop_common_gates(self):
        for scope in p.KINDS:
            for key in p.COMMON_JOBS | p.PLATFORM_JOBS[scope]:
                pin = fixture_pin(scope)
                del pin['jobs'][key]
                with self.subTest(scope=scope, key=key), self.assertRaises(ValueError):
                    self.check(pin)
        for value in (None, '', 'both', ['macos', 'windows']):
            pin = fixture_pin()
            pin['scope'] = value
            with self.subTest(scope=value), self.assertRaises((ValueError, TypeError)):
                self.check(pin)
        pin = fixture_pin()
        pin['jobs']['mouse-windows-x64'] = fixture_pin('windows')['jobs']['mouse-windows-x64']
        with self.assertRaises(ValueError):
            self.check(pin)

    def test_successful_job_names_cannot_be_substituted(self):
        for scope in p.KINDS:
            for key in p.required_jobs(fixture_pin(scope)):
                pin = fixture_pin(scope)
                pin['jobs'][key]['name'] = 'public-readiness' if key != 'public-readiness' else 'mouse-arm64'
                with self.subTest(scope=scope, key=key), self.assertRaises(ValueError):
                    self.check(pin)

    def test_windows_requires_exact_completed_mac_publication_anchor(self):
        for key in fixture_macos_anchor():
            pin = fixture_pin('windows')
            del pin['macosPublished'][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check(pin)
        pin = fixture_pin('windows')
        pin['macosPublished']['website']['artifact']['name'] = 'mouse56-publication-1'
        with self.assertRaises(ValueError):
            self.check(pin)
        pin = fixture_pin()
        pin['macosPublished'] = fixture_macos_anchor()
        with self.assertRaises(ValueError):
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
    def baseline(self, scope='macos'):
        before = {'blobs': {**{value['feed']: value['previousBlob'] for value in p.KINDS.values()},
                            'channels/mouse/home-android.json': 'a', 'platforms/linux/mouse-x64/latest.json': 'b', 'registry.json': 'c'}}
        if scope == 'windows':
            before['blobs'][p.KINDS['macos']['feed']] = fixture_macos_anchor()['feedBlob']
        return before

    def test_prior_feeds_must_be_exact(self):
        before = self.baseline()
        p.validate_previous_registry(before, fixture_pin())
        before['blobs'][p.KINDS['windows']['feed']] = 'another-commit'
        with self.assertRaises(ValueError):
            p.validate_previous_registry(before, fixture_pin())
        before = self.baseline('windows')
        p.validate_previous_registry(before, fixture_pin('windows'))
        before['blobs'][p.KINDS['macos']['feed']] = p.KINDS['macos']['previousBlob']
        with self.assertRaises(ValueError):
            p.validate_previous_registry(before, fixture_pin('windows'))

    def test_activation_is_exactly_one_feed_preserving_every_other_blob(self):
        for scope in p.KINDS:
            before = self.baseline(scope)
            expected = {p.KINDS[scope]['feed']: '1' * 40}
            after = copy.deepcopy(before)
            after['blobs'].update(expected)
            p.check_registry_change(before, after, expected, scope)
            for key in before['blobs']:
                if key in expected:
                    continue
                wrong = copy.deepcopy(after)
                wrong['blobs'][key] = 'changed'
                with self.subTest(scope=scope, preserved=key), self.assertRaises(ValueError):
                    p.check_registry_change(before, wrong, expected, scope)
            after['blobs']['unexpected'] = 'new'
            with self.assertRaises(ValueError):
                p.check_registry_change(before, after, expected, scope)
            both = {value['feed']: '2' * 40 for value in p.KINDS.values()}
            with self.assertRaises(ValueError):
                p.check_registry_change(before, before, both, scope)


class ProvenanceTests(unittest.TestCase):
    def source_records(self, pin, status='completed', conclusion='failure'):
        base = f'repos/{p.SOURCE_REPO}/actions'
        run = {'id': pin['run'], 'run_attempt': pin['attempt'], 'head_sha': pin['source'],
               'head_branch': pin['branch'], 'path': pin['workflow'], 'event': 'push',
               'repository': {'full_name': p.SOURCE_REPO, 'id': 3},
               'head_repository': {'full_name': p.SOURCE_REPO, 'id': 3}, 'status': status, 'conclusion': conclusion}
        records = {f'{base}/runs/1/attempts/1': run}
        for item in pin['jobs'].values():
            records[f'{base}/jobs/{item["id"]}'] = {'id': item['id'], 'name': item['name'], 'labels': [item['runner']],
                'run_id': 1, 'run_attempt': 1, 'head_sha': pin['source'], 'status': 'completed', 'conclusion': 'success',
                'started_at': '2026-12-02T00:00:00Z', 'completed_at': '2026-12-02T01:00:00Z'}
        for item in pin['artifacts'].values():
            records[f'{base}/artifacts/{item["id"]}'] = {'id': item['id'], 'name': item['name'],
                'size_in_bytes': item['size'], 'digest': 'sha256:' + item['sha256'], 'expired': False,
                'created_at': '2026-12-02T00:20:00Z', 'updated_at': '2026-12-02T00:21:00Z',
                'workflow_run': {'id': 1, 'head_sha': pin['source'], 'repository_id': 3, 'head_repository_id': 3}}
        return records

    def test_mac_common_gates_can_finish_before_unrelated_windows_run(self):
        pin = fixture_pin()
        for status, conclusion in (('in_progress', None), ('completed', 'failure'), ('completed', 'success'), ('completed', 'cancelled')):
            records = self.source_records(pin, status, conclusion)
            with self.subTest(status=status, conclusion=conclusion), patch.object(p, 'api', side_effect=lambda endpoint: records[endpoint]):
                result = p.source_provenance(pin)
                self.assertEqual(set(result['jobs']), p.COMMON_JOBS | {'mouse-arm64'})
                self.assertEqual(set(result['artifacts']), {'macos-candidate', 'macos', 'android'})
                self.assertEqual(result['run']['conclusion'], conclusion)

    def test_every_scoped_source_gate_still_requires_exact_success_and_attempt(self):
        for scope in p.KINDS:
            pin = fixture_pin(scope)
            for key, item in pin['jobs'].items():
                for field, wrong in (('conclusion', 'failure'), ('status', 'in_progress'), ('run_attempt', 2),
                                     ('head_sha', 'f' * 40), ('labels', ['ubuntu-latest'])):
                    records = self.source_records(pin)
                    records[f'repos/{p.SOURCE_REPO}/actions/jobs/{item["id"]}'][field] = wrong
                    with self.subTest(scope=scope, job=key, field=field), patch.object(p, 'api', side_effect=lambda endpoint: records[endpoint]), self.assertRaises(ValueError):
                        p.source_provenance(pin)

    def test_source_run_identity_and_lifecycle_are_not_waived(self):
        pin = fixture_pin()
        for field, wrong in (('head_sha', 'f' * 40), ('head_branch', 'main'), ('run_attempt', 2),
                             ('event', 'workflow_dispatch'), ('status', 'queued'), ('conclusion', 'action_required')):
            records = self.source_records(pin)
            records[f'repos/{p.SOURCE_REPO}/actions/runs/1/attempts/1'][field] = wrong
            with self.subTest(field=field), patch.object(p, 'api', side_effect=lambda endpoint: records[endpoint]), self.assertRaises(ValueError):
                p.source_provenance(pin)

    def test_old_main_target_label_keeps_its_exact_historical_tag(self):
        tag = 'mouse-windows-v6.0.46-x64'
        release = {'draft': False, 'tag_name': tag, 'target_commitish': 'main', 'assets': []}
        ref = {'ref': 'refs/tags/' + tag, 'object': {'type': 'commit', 'sha': p.PREDECESSOR_TAG_COMMITS[tag]}}
        with patch.object(p, 'api', side_effect=[release, ref]):
            self.assertEqual(p.release_snapshot(tag)['tagObject'], ref['object'])
        ref['object']['sha'] = 'a' * 40
        with patch.object(p, 'api', side_effect=[release, ref]), self.assertRaises(ValueError):
            p.release_snapshot(tag)

    def test_new_release_tag_cannot_point_at_another_commit(self):
        tag, sha = p.KINDS['macos']['tag'], 'a' * 40
        ref = {'ref': 'refs/tags/' + tag, 'object': {'type': 'commit', 'sha': sha}}
        p.validate_release_tag(ref, tag, sha)
        for wrong in ({**ref, 'ref': 'refs/tags/other'},
                      {**ref, 'object': {'type': 'tag', 'sha': sha}},
                      {**ref, 'object': {'type': 'commit', 'sha': 'b' * 40}}):
            with self.assertRaises(ValueError):
                p.validate_release_tag(wrong, tag, sha)

    def test_source_proof_cannot_replace_fresh_publisher_installation(self):
        pin = fixture_pin()
        source = {'sha': pin['source'], 'runId': '1', 'attempt': '1'}
        fresh = {'sha': 'd' * 40, 'runId': '2', 'attempt': '1'}
        p.expected_execution({'execution': source}, pin)
        p.expected_execution({'execution': fresh}, pin, fresh)
        with self.assertRaises(ValueError):
            p.expected_execution({'execution': source}, pin, fresh)
        with self.assertRaises(ValueError):
            p.expected_execution({'execution': {**fresh, 'attempt': '2'}}, pin, fresh)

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
    def test_localized_pages_and_download_script_must_match_catalog(self):
        expected = {kind: {'platform': kind, 'version': version, 'filename': kind + '.bin',
                           'url': '/downloads/' + kind + '.bin', 'size': 1, 'sha256': 'a' * 64}
                    for kind, version in (('macos', p.VERSION), ('windows', p.VERSION), ('linux', '6.0.42'), ('android', '6.0.55'))}
        page = '<html lang="en">' + ''.join(f'<a class="download" data-platform="{kind}" href="{item["url"]}" download="{item["filename"]}"></a><span data-download-version="{kind}">v{item["version"]}</span>' for kind, item in expected.items() if kind != 'android') + '</html>'
        s.validate_page(page.encode(), expected, '/en/')
        for wrong in (page.replace('lang="en"', 'lang="ru"'), page.replace('windows.bin', 'old-windows.exe'),
                      page.replace('v' + p.VERSION, 'v6.0.46', 1), page + '<a href="https://github.com/else">Other</a>'):
            with self.assertRaises(ValueError):
                s.validate_page(wrong.encode(), expected, '/en/')
        catalog = {'schema': 1, 'version': p.VERSION, 'files': [expected[key] for key in ('macos', 'windows', 'linux')], 'android': expected['android']}
        script = ('window.MOUSE_DOWNLOADS_CURRENT=' + json.dumps(catalog) + ';').encode()
        s.validate_script(script, catalog)
        for wrong in (script.replace(p.VERSION.encode(), b'6.0.52', 1), script + b'alert(1)'):
            with self.assertRaises(ValueError):
                s.validate_script(wrong, catalog)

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
        pin = fixture_pin()
        before = LeaseTests().baseline()
        after = copy.deepcopy(before)
        expected = {p.KINDS['macos']['feed']: '1' * 40}
        after['blobs'].update(expected)
        good = {'schema': 1, 'version': p.VERSION, 'pass': True, 'publisher': 'a' * 40,
                'scope': 'macos', 'pin': pin, 'registryBefore': before, 'registryAfter': after,
                'publisherRun': 1, 'publisherAttempt': 1, 'channelsActivated': True,
                'freshPublisherInstallVerified': True, 'protectedFeedsAndPredecessorsPreserved': True,
                'physicalPhoneVerified': False, 'fullAcceptance': False,
                'releases': {'macos': {}}, 'feedIntent': {'feeds': {'macos': {}}, 'blobs': expected}}
        s.validate_receipt(good, 'a' * 40, 1, 1)
        for key in ('pass', 'channelsActivated', 'freshPublisherInstallVerified'):
            mutated = {**good, key: False}
            with self.assertRaises(ValueError):
                s.validate_receipt(mutated, 'a' * 40, 1, 1)
        with self.assertRaises(ValueError):
            s.validate_receipt(good, 'b' * 40, 1, 1)
        with self.assertRaises(ValueError):
            s.validate_receipt({**good, 'scope': 'windows'}, 'a' * 40, 1, 1)
        wrong = copy.deepcopy(good)
        wrong['registryAfter']['blobs'][p.KINDS['windows']['feed']] = 'changed'
        with self.assertRaises(ValueError):
            s.validate_receipt(wrong, 'a' * 40, 1, 1)

    def test_mac_catalog_preserves_windows46_and_windows_catalog_preserves_mac56(self):
        for scope in p.KINDS:
            pin = fixture_pin(scope)
            definition = p.KINDS[scope]
            receipt = {'scope': scope, 'pin': pin, 'feedIntent': {'feeds': {scope: {
                'version': p.VERSION, 'size': 42, 'digest': 'sha256:' + 'b' * 64}}}}
            other = 'windows' if scope == 'macos' else 'macos'
            versions = {other: '6.0.46' if other == 'windows' else p.VERSION, 'linux': '6.0.42', 'android': '6.0.55'}
            unchanged = {kind: {'version': version, 'url': 'https://example.invalid/' + kind + '.bin',
                                'size': 23, 'digest': 'sha256:' + 'c' * 64} for kind, version in versions.items()}
            expected = s.expected_catalog(receipt, unchanged)
            self.assertEqual(expected[scope]['filename'], definition['package'])
            self.assertEqual(expected[other]['version'], versions[other])
            catalog = {'schema': 1, 'version': p.VERSION, 'files': [expected[key] for key in ('macos', 'windows', 'linux')],
                       'android': expected['android']}
            s.validate_catalog(catalog, expected)
            catalog['files'][0 if other == 'macos' else 1]['sha256'] = 'd' * 64
            with self.assertRaises(ValueError):
                s.validate_catalog(catalog, s.expected_catalog(receipt, unchanged))


if __name__ == '__main__':
    unittest.main()
