"""Offline refusal tests; captured origin metadata is never new acceptance."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


w = module('mouse56_readonly_recovery', 'mouse656-verify-published-windows.py')
p = module('mouse56_artifact_reader', 'mouse656-desktop-publish.py')
FIXTURE = Path(__file__).parent / 'fixtures' / 'mouse656-published-windows-origin.json'


class OriginTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads(FIXTURE.read_text())

    def test_actual_publication_and_six_jobs_preserve_the_failed_original_website(self):
        w.validate_run(self.fixture['run'], w.PUBLISHER, w.PUBLICATION['run'], 1,
                       'mouse/publish56-desktop', '.github/workflows/publish-mouse656-desktop.yml', 'completed', 'failure')
        jobs = w.validate_original_jobs(self.fixture['jobs'], self.fixture['run'])
        self.assertEqual(jobs['publish']['id'], 143661499092)
        self.assertEqual(jobs['fresh-windows']['id'], 143653222100)
        self.assertEqual(jobs['website']['conclusion'], 'failure')
        self.assertLess(jobs['fresh-macos']['completed_at'], jobs['fresh-macos']['started_at'])
        w.validate_publication_artifact(self.fixture['artifact'], self.fixture['run'], jobs, p)

    def test_original_run_identity_and_its_actual_failure_are_required(self):
        for key, wrong in (('id', 1), ('run_attempt', 2), ('head_sha', '0' * 40), ('head_branch', 'main'),
                           ('event', 'workflow_dispatch'), ('conclusion', 'success'), ('status', 'in_progress'),
                           ('updated_at', '2020-01-01T00:00:00Z'), ('created_at', '2026-12-02T16:50:48')):
            run = copy.deepcopy(self.fixture['run'])
            run[key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                w.validate_run(run, w.PUBLISHER, w.PUBLICATION['run'], 1, 'mouse/publish56-desktop',
                               '.github/workflows/publish-mouse656-desktop.yml', 'completed', 'failure')

    def test_actual_one_second_run_metadata_skew_preserves_raw_times_and_rejects_larger_or_unbounded_times(self):
        # Exact timestamp fields from failed recovery46933545196. This validates
        # timestamps only; its failed run/result is never accepted as evidence.
        observed = {'created_at': '2026-12-02T17:30:28Z', 'run_started_at': '2026-12-02T17:30:27Z',
                    'updated_at': '2026-12-02T17:30:53Z'}
        original = copy.deepcopy(observed)
        w.validate_run_times(observed)
        self.assertEqual(observed, original)
        wrong_records = [
            {**observed, 'run_started_at': '2026-12-02T17:30:26Z'},
            {**observed, 'updated_at': '2026-12-02T17:30:27Z'},
            {**observed, 'run_started_at': '2026-12-02T17:30:54Z'},
            {**observed, 'updated_at': '2099-01-01T00:00:00Z'},
        ]
        for key in observed:
            missing = copy.deepcopy(observed)
            del missing[key]
            wrong_records.extend([missing, {**observed, key: observed[key].removesuffix('Z')}])
        for index, wrong in enumerate(wrong_records):
            with self.subTest(case=index), self.assertRaises(ValueError):
                w.validate_run_times(wrong)

    def test_missing_extra_duplicate_or_changed_job_records_refuse(self):
        for change in ('missing', 'extra', 'duplicate', 'id', 'run_id', 'run_attempt', 'head_sha', 'status',
                       'conclusion', 'labels', 'runner_id', 'created_at', 'started_at', 'completed_at'):
            listing = copy.deepcopy(self.fixture['jobs'])
            row = listing['jobs'][0]
            if change == 'missing':
                listing['jobs'].pop()
            elif change == 'extra':
                listing['jobs'].append(copy.deepcopy(row))
            elif change == 'duplicate':
                row['id'] = listing['jobs'][1]['id']
            else:
                row[change] = {'id': 0, 'run_id': 1, 'run_attempt': 2, 'head_sha': '0' * 40,
                               'status': 'in_progress', 'conclusion': 'skipped', 'labels': ['ubuntu-latest'],
                               'runner_id': None, 'created_at': '2026-12-02T17:20:00Z',
                               'started_at': '2020-01-01T00:00:00Z', 'completed_at': '2026-12-02T17:20:00Z'}[change]
            with self.subTest(change=change), self.assertRaises(ValueError):
                w.validate_original_jobs(listing, self.fixture['run'])

    def test_failed_original_website_cannot_be_relabelled_as_success_or_skipped(self):
        for conclusion in ('success', 'skipped'):
            listing = copy.deepcopy(self.fixture['jobs'])
            next(row for row in listing['jobs'] if row['name'] == 'website')['conclusion'] = conclusion
            with self.subTest(conclusion=conclusion), self.assertRaises(ValueError):
                w.validate_original_jobs(listing, self.fixture['run'])

    def test_skipped_mac_cannot_be_relabelled_or_its_timestamps_normalized(self):
        for key, wrong in (('conclusion', 'success'), ('runner_id', 123), ('completed_at', '2026-12-02T17:50:05Z')):
            listing = copy.deepcopy(self.fixture['jobs'])
            next(row for row in listing['jobs'] if row['name'] == 'fresh-macos')[key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                w.validate_original_jobs(listing, self.fixture['run'])

    def test_publication_artifact_stays_exactly_bound_to_original_successful_publish_job(self):
        jobs = w.validate_original_jobs(self.fixture['jobs'], self.fixture['run'])
        for key, wrong in (('id', 1), ('name', 'mouse56-publication-2'), ('size_in_bytes', 1),
                           ('digest', 'sha256:' + '0' * 64), ('expired', True),
                           ('created_at', '2026-12-02T00:00:00Z')):
            item = copy.deepcopy(self.fixture['artifact'])
            item[key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                w.validate_publication_artifact(item, self.fixture['run'], jobs, p)


class VerificationExecutionTests(unittest.TestCase):
    def setUp(self):
        self.sha, self.run_id, self.job_id = 'f' * 40, 987654, 987655
        self.run = json.loads(FIXTURE.read_text())['run']
        self.run.update(id=self.run_id, head_sha=self.sha, head_branch=w.BRANCH, path=w.WORKFLOW,
                        status='in_progress', conclusion=None)
        self.job = {'id': self.job_id, 'name': 'website', 'run_id': self.run_id, 'run_attempt': 1,
                    'head_sha': self.sha, 'status': 'in_progress', 'conclusion': None,
                    'labels': ['ubuntu-24.04'], 'runner_id': 123,
                    'created_at': self.run['created_at'], 'started_at': self.run['created_at']}
        self.env = {'GITHUB_REPOSITORY': w.REPO, 'GITHUB_REF': 'refs/heads/' + w.BRANCH,
                    'GITHUB_WORKFLOW_REF': w.REPO + '/' + w.WORKFLOW + '@refs/heads/' + w.BRANCH,
                    'GITHUB_EVENT_NAME': 'push', 'GITHUB_JOB': 'website', 'GITHUB_SHA': self.sha,
                    'GITHUB_RUN_ID': str(self.run_id), 'GITHUB_RUN_ATTEMPT': '1'}

    def check(self, rows=None):
        rows = [self.job] if rows is None else rows
        with patch.dict(w.os.environ, self.env), patch.object(w, 'api', side_effect=[self.run, {'total_count': len(rows), 'jobs': rows}]):
            return w.verification_execution()

    def test_bridge_records_actual_new_verifier_identity_separately(self):
        value = self.check()
        self.assertEqual(value, {'repository': w.REPO, 'sha': self.sha, 'run': self.run_id, 'attempt': 1,
                                 'job': self.job_id, 'workflow': w.WORKFLOW, 'branch': w.BRANCH})
        self.assertNotEqual(value['sha'], w.PUBLICATION['publisher'])
        self.assertNotEqual(value['run'], w.PUBLICATION['run'])

    def test_old_publisher_wrong_attempt_or_wrong_job_cannot_claim_recovery_execution(self):
        for key, wrong in (('GITHUB_SHA', w.PUBLISHER), ('GITHUB_RUN_ATTEMPT', '2'),
                           ('GITHUB_REF', 'refs/heads/main'), ('GITHUB_JOB', 'publish')):
            previous = self.env[key]
            self.env[key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check()
            self.env[key] = previous
        for key, wrong in (('id', 0), ('head_sha', w.PUBLISHER), ('run_attempt', 2), ('status', 'completed'),
                           ('labels', ['macos-26']), ('runner_id', None)):
            previous = self.job[key]
            self.job[key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check()
            self.job[key] = previous
        with self.assertRaises(ValueError):
            self.check([self.job, self.job])


class ReadOnlyBoundaryTests(unittest.TestCase):
    def test_mutating_methods_and_other_repositories_are_refused_before_subprocess(self):
        for method in ('POST', 'PATCH', 'DELETE'):
            with patch.object(w.subprocess, 'run') as process, self.assertRaises(ValueError):
                w.api(f'repos/{w.REPO}/releases/466708374', method=method)
            process.assert_not_called()
        with patch.object(w.subprocess, 'run') as process, self.assertRaises(ValueError):
            w.api('repos/other/repository/actions/runs/1')
        process.assert_not_called()
        with patch.object(w.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '{}', '')) as process:
            w.api(f'repos/{w.REPO}/actions/runs/46934390137/attempts/1')
            self.assertEqual(process.call_args.args[0][-2:], ['--method', 'GET'])

    def test_site_cli_keeps_the_original_publication_identity(self):
        with patch.dict(w.os.environ, {'GITHUB_SHA': 'f' * 40, 'GITHUB_RUN_ID': '999', 'GITHUB_RUN_ATTEMPT': '1'}):
            command = w.site_command(Path('/published'), Path('/receipt.json'), Path('/website'))
        self.assertEqual(command[-6:], ['--publisher', w.PUBLISHER, '--run', '46934390137', '--attempt', '1'])
        self.assertEqual(command[2], '/published/tools/mouse656-desktop-site.py')

    def test_verifier_byte_failure_emits_only_failed_bridge_and_never_runs_site_or_github(self):
        with tempfile.TemporaryDirectory() as temporary, \
             patch.object(w, 'load_verifiers', side_effect=ValueError('Original verifier bytes changed')), \
             patch.object(w, 'api') as api, patch.object(w.subprocess, 'run') as process:
            output = Path(temporary) / 'evidence'
            with self.assertRaisesRegex(ValueError, 'verifier bytes changed'):
                w.verify(Path(temporary) / 'published', output)
            bridge = json.loads((output / 'website/verification-execution.json').read_text())
            self.assertIs(bridge['pass'], False)
            self.assertIsNone(bridge['verification'])
            self.assertIsNone(bridge['publicDownloadsSHA256'])
            api.assert_not_called()
            process.assert_not_called()


class WindowsResultTests(unittest.TestCase):
    def fixture(self):
        name = p.KINDS['windows']['package']
        package = {'size': 123386906, 'sha256': 'baa29c268f0dbe51eea00318dfb4e0529e042a2eae4e6173e0d4f88013fafb3a'}
        pin = {'files': {'windows': {name: package}}}
        result = {'schema': 1, 'version': '6.0.56', 'scope': 'windows', 'publishedPlatforms': ['windows'],
                  'publisher': w.PUBLISHER, 'publisherRun': w.PUBLICATION['run'], 'publisherAttempt': 1,
                  'receiptSHA256': w.PUBLICATION['receiptSHA256'],
                  **{key: True for key in ('pass', 'publicFeedsVerified', 'catalogVerified', 'visibleLinksVerified',
                                          'downloadScriptVerified', 'selectedInstallersVerified',
                                          'metadataRecheckedAfterFullDownloads', 'otherPlatformsPreserved')},
                  'websiteInstallers': {'windows': {'url': 'https://mouse.black/downloads/' + name, **package,
                      'anonymousFullGet': True, 'sameOriginNoRedirect': True, 'headVerified': True, 'rangeVerified': True}}}
        return result, pin

    def test_successful_windows_result_requires_old_publication_and_full_public_byte_checks(self):
        result, pin = self.fixture()
        w.validate_windows_website_result(result, pin, p)
        for key, wrong in (('pass', False), ('scope', 'macos'), ('publisher', '0' * 40), ('publisherRun', 1),
                           ('publisherAttempt', 2), ('receiptSHA256', '0' * 64), ('publishedPlatforms', ['windows', 'macos']),
                           ('otherPlatformsPreserved', False), ('metadataRecheckedAfterFullDownloads', False)):
            altered = copy.deepcopy(result)
            altered[key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                w.validate_windows_website_result(altered, pin, p)
        for key, wrong in (('url', 'https://github.com/upstream.exe'), ('size', 1), ('sha256', '0' * 64),
                           ('anonymousFullGet', False), ('sameOriginNoRedirect', False), ('headVerified', False), ('rangeVerified', False)):
            altered = copy.deepcopy(result)
            altered['websiteInstallers']['windows'][key] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                w.validate_windows_website_result(altered, pin, p)


if __name__ == '__main__':
    unittest.main()
