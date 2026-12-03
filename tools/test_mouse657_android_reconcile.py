import base64
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest import mock
import warnings
import zipfile


SPEC = importlib.util.spec_from_file_location('home57_reconciliation_tested', Path(__file__).with_name('mouse657-android-reconcile.py'))
R = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R)


def pin():
    return R.P.configure(Path(__file__).with_name('mouse657-android-pin.json'))


def identity_fixture():
    repo = {'id': 1352249842, 'full_name': R.REPO}
    run = {'id': R.RUN, 'run_attempt': R.ATTEMPT, 'head_sha': R.PUBLISHER,
           'head_branch': 'mouse/publish57-android-home', 'event': 'push',
           'path': '.github/workflows/publish-mouse657-android-home.yml',
           'status': 'completed', 'conclusion': 'failure', 'repository': repo, 'head_repository': repo}
    common = {'run_id': R.RUN, 'run_attempt': R.ATTEMPT, 'head_sha': R.PUBLISHER, 'status': 'completed'}
    steps = [{'name': name, 'number': i + 1, 'status': 'completed', 'conclusion': 'success'}
             for i, name in enumerate(R.REQUIRED_STEPS)]
    steps += [{'name': R.FAILURE_STEP, 'number': len(steps) + 1, 'status': 'completed', 'conclusion': 'failure'}]
    jobs = {'total_count': 3, 'jobs': [
        {**common, 'id': R.PREFLIGHT_JOB, 'name': 'preflight', 'conclusion': 'success', 'steps': []},
        {**common, 'id': R.JOB, 'name': 'signed-release', 'conclusion': 'failure', 'steps': steps,
         'started_at': '2026-12-03T05:43:00Z', 'completed_at': '2026-12-03T05:53:32Z'},
        {**common, 'id': R.WEBSITE_JOB, 'name': 'Verify public Mouse Home website delivery', 'conclusion': 'skipped', 'steps': []},
    ]}
    artifact = {'id': R.ARTIFACT['id'], 'name': 'mouse-home57-publisher-1', 'expired': False,
                'size_in_bytes': R.ARTIFACT['size'], 'digest': 'sha256:' + R.ARTIFACT['sha256'],
                'created_at': '2026-12-03T05:53:31Z', 'updated_at': '2026-12-03T05:53:31Z',
                'workflow_run': {'id': R.RUN, 'head_sha': R.PUBLISHER, 'head_branch': 'mouse/publish57-android-home',
                                 'repository_id': repo['id'], 'head_repository_id': repo['id']}}
    return run, jobs, artifact


def feed_fixture(output):
    value = pin()
    previous = {'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': R.P.PACKAGE,
                'version': '6.0.55', 'versionCode': 655, 'signerSha256': R.P.SIGNER}
    old_raw = (json.dumps(previous, indent=2) + '\n').encode()
    old_blob = hashlib.sha1(b'blob ' + str(len(old_raw)).encode() + b'\0' + old_raw).hexdigest()
    value['existingFeed'].update(gitBlobSha=old_blob, size=len(old_raw), sha256=hashlib.sha256(old_raw).hexdigest())
    current = {**previous, 'version': '6.0.57', 'versionCode': 657, 'source': R.SOURCE}
    raw = (json.dumps(current, ensure_ascii=False, indent=2) + '\n').encode()
    blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    old_tree = {'sha': R.PARENT_TREE, 'truncated': False, 'tree': [
        {'path': R.P.FEED, 'mode': '100644', 'type': 'blob', 'sha': old_blob},
        {'path': 'channels/mouse/macos-arm64.json', 'mode': '100644', 'type': 'blob', 'sha': 'd' * 40}]}
    new_tree = deepcopy(old_tree); new_tree['sha'] = R.COMMIT_TREE; new_tree['tree'][0]['sha'] = blob
    contents = lambda data, sha: {'type': 'file', 'path': R.P.FEED, 'sha': sha, 'size': len(data), 'encoding': 'base64',
                                  'content': base64.b64encode(data).decode()}
    responses = {
        f'{R.BASE}/git/ref/heads/main': {'object': {'sha': R.COMMIT}},
        f'{R.BASE}/git/commits/{R.PARENT}': {'sha': R.PARENT, 'tree': {'sha': R.PARENT_TREE}, 'parents': []},
        f'{R.BASE}/git/commits/{R.COMMIT}': {'sha': R.COMMIT, 'tree': {'sha': R.COMMIT_TREE}, 'parents': [{'sha': R.PARENT}]},
        f'{R.BASE}/git/trees/{R.PARENT_TREE}?recursive=1': old_tree,
        f'{R.BASE}/git/trees/{R.COMMIT_TREE}?recursive=1': new_tree,
        f'{R.BASE}/contents/{R.P.FEED}?ref={R.PARENT}': contents(old_raw, old_blob),
        f'{R.BASE}/contents/{R.P.FEED}?ref={R.COMMIT}': contents(raw, blob),
    }
    output.mkdir()
    reader = R.ReadOnly(value, output)
    reader.api = mock.Mock(side_effect=lambda endpoint, *args, **kwargs: deepcopy(responses[endpoint]))
    reader.public_get = mock.Mock(return_value=({**R.SITE.byte_record(raw), 'anonymousFullGet': True}, raw))
    intent = {'expectedParent': R.PARENT, 'commit': R.COMMIT, 'onlyChangedPath': R.P.FEED,
              'previousFeed': value['existingFeed'], 'previousFeedVerified': True, 'feed': current}
    return reader, value, intent, responses, raw


class ReconciliationTests(unittest.TestCase):
    def test_observer_identity_is_independent_and_requires_exact_ci_repository_and_types(self):
        # Deliberate unit-test values, never represented as a real workflow run.
        environment = {'GITHUB_REPOSITORY': R.REPO, 'GITHUB_SHA': 'a' * 40,
                       'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1'}
        self.assertEqual(R.observer_identity(environment), {'repository': R.REPO, 'source': 'a' * 40, 'run': 123, 'attempt': 1})
        for change in ({'GITHUB_REPOSITORY': 'other/repo'}, {'GITHUB_SHA': 'bad'},
                       {'GITHUB_RUN_ID': str(R.RUN)}, {'GITHUB_RUN_ID': ''},
                       {'GITHUB_RUN_ATTEMPT': '0'}, {'GITHUB_RUN_ATTEMPT': '-1'}):
            with self.subTest(change=change), self.assertRaises(ValueError): R.observer_identity({**environment, **change})

    def test_exact_failed_run_requires_successful_sign_smoke_and_upgrade(self):
        run, jobs, artifact = identity_fixture()
        R.publisher_identity(run, jobs, artifact)
        for mutation in ('head', 'attempt', 'conclusion', 'job', 'smoke', 'upgrade', 'failure-step', 'ordering'):
            r, j, a = deepcopy((run, jobs, artifact))
            if mutation == 'head': r['head_sha'] = '0' * 40
            elif mutation == 'attempt': r['run_attempt'] = 2
            elif mutation == 'conclusion': r['conclusion'] = 'success'
            elif mutation == 'job': j['jobs'][1]['run_id'] += 1
            elif mutation == 'smoke': j['jobs'][1]['steps'][3]['conclusion'] = 'failure'
            elif mutation == 'upgrade': j['jobs'][1]['steps'][4]['conclusion'] = 'skipped'
            elif mutation == 'failure-step': j['jobs'][1]['steps'][-1]['name'] = 'Unexpected failure'
            else: j['jobs'][1]['steps'][4]['number'] = 100
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                R.publisher_identity(r, j, a)

    def test_artifact_must_belong_to_exact_original_job_attempt_and_bytes(self):
        original = identity_fixture()
        for mutation in ('id', 'size', 'digest', 'expired', 'owner', 'repository', 'time'):
            run, jobs, artifact = deepcopy(original)
            if mutation == 'id': artifact['id'] += 1
            elif mutation == 'size': artifact['size_in_bytes'] -= 1
            elif mutation == 'digest': artifact['digest'] = 'sha256:' + '0' * 64
            elif mutation == 'expired': artifact['expired'] = True
            elif mutation == 'owner': artifact['workflow_run']['head_sha'] = '0' * 40
            elif mutation == 'repository': artifact['workflow_run']['head_repository_id'] += 1
            else: artifact['created_at'] = '2026-12-03T05:54:00Z'
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                R.publisher_identity(run, jobs, artifact)

    def test_authenticated_api_is_explicit_get_and_rejects_mutations_before_subprocess(self):
        with tempfile.TemporaryDirectory() as folder:
            reader = R.ReadOnly(pin(), Path(folder))
            endpoint = f'{R.BASE}/git/ref/heads/main'
            with mock.patch.object(R.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, b'{}', b'')) as command:
                reader.api(endpoint)
                self.assertEqual(command.call_args.args[0], ['gh', 'api', endpoint, '--method', 'GET'])
                command.reset_mock()
                cases = [(endpoint, {'method': 'POST'}), (endpoint, {'method': 'PATCH'}), (endpoint, {'method': 'DELETE'}),
                         (endpoint, {'payload': {}}), (endpoint, {'missing': True}),
                         (f'{R.BASE}/releases', {}), (endpoint + '?unexpected=1', {})]
                for route, kwargs in cases:
                    with self.subTest(route=route, kwargs=kwargs), self.assertRaises(ValueError): reader.api(route, **kwargs)
                command.assert_not_called()

    def test_download_routes_and_public_gets_are_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            reader = R.ReadOnly(pin(), Path(folder))
            with mock.patch.object(R.subprocess, 'run') as command, mock.patch.object(R, 'PUBLIC_GET') as public:
                for endpoint in (f'{R.BASE}/actions/artifacts/1/zip', f'{R.BASE}/releases/{R.RELEASE}/assets',
                                 f'{R.BASE}/actions/artifacts/{R.ARTIFACT["id"]}/zip?other=1'):
                    with self.assertRaises(ValueError): reader.archive(endpoint, Path(folder) / 'unexpected.zip')
                for url in ('http://mouse.black/', 'https://other.test/a', R.RAW_FEED + '?mouse57=bad',
                            R.RAW_FEED + '?mouse57=1&other=2', 'https://github.com/' + R.REPO + '/releases/download/wrong/Other.apk'):
                    with self.assertRaises(ValueError): reader.public_get(url, 100)
                command.assert_not_called(); public.assert_not_called()
            self.assertEqual(set(reader.archives), {
                f'{R.BASE}/actions/artifacts/{R.ARTIFACT["id"]}/zip',
                *{f'repos/{R.P.SOURCE_REPO}/actions/artifacts/{item["id"]}/zip' for item in pin()['artifacts'].values()}})

    def test_exact_zip_checks_all_member_bytes_and_rejects_archive_corruption(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); archive = root / 'evidence.zip'
            with zipfile.ZipFile(archive, 'w') as bundle:
                bundle.writestr('receipt.json', '{}\n'); bundle.writestr('signed/empty.txt', '')
            expected = R.record(archive)
            members = R.extract_exact(archive, root / 'good', expected, 2)
            self.assertEqual(set(members), {'receipt.json', 'signed/empty.txt'})
            R.P.verify_members(root / 'good', members)
            with self.assertRaises(ValueError): R.extract_exact(archive, root / 'bad-count', expected, 3)
            archive.write_bytes(archive.read_bytes() + b'changed')
            with self.assertRaises(ValueError): R.extract_exact(archive, root / 'corrupt', expected, 2)

    def test_zip_refuses_duplicates_traversal_symlinks_and_keys_even_with_matching_zip_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for case in ('duplicate', 'traversal', 'symlink', 'key'):
                archive = root / (case + '.zip')
                with warnings.catch_warnings():
                    warnings.simplefilter('ignore', UserWarning)
                    with zipfile.ZipFile(archive, 'w') as bundle:
                        if case == 'duplicate': bundle.writestr('same', 'one'); bundle.writestr('same', 'two')
                        elif case == 'traversal': bundle.writestr('../outside', 'bad')
                        elif case == 'key': bundle.writestr('release.key', 'bad')
                        else:
                            entry = zipfile.ZipInfo('link'); entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                            bundle.writestr(entry, 'target')
                with self.subTest(case=case), self.assertRaises(ValueError):
                    R.extract_exact(archive, root / (case + '-out'), R.record(archive), 2 if case == 'duplicate' else 1)

    def test_feed_observation_checks_parent_tree_and_previous_exact_55_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            reader, value, intent, responses, raw = feed_fixture(root / 'good')
            channel, actual = R.observe_feed(reader, value, intent)
            self.assertEqual(actual, raw); self.assertTrue(channel['allOtherLeavesPreserved'])
            self.assertEqual(reader.public_get.call_count, 2)
            for case in ('main', 'parent', 'tree', 'desktop', 'truncated', 'old-bytes', 'new-blob'):
                reader, value, intent, responses, _ = feed_fixture(root / case)
                if case == 'main': responses[f'{R.BASE}/git/ref/heads/main']['object']['sha'] = '0' * 40
                elif case == 'parent': responses[f'{R.BASE}/git/commits/{R.COMMIT}']['parents'] = []
                elif case == 'tree': responses[f'{R.BASE}/git/commits/{R.COMMIT}']['tree']['sha'] = '0' * 40
                elif case == 'desktop': responses[f'{R.BASE}/git/trees/{R.COMMIT_TREE}?recursive=1']['tree'][1]['sha'] = '0' * 40
                elif case == 'truncated': responses[f'{R.BASE}/git/trees/{R.COMMIT_TREE}?recursive=1']['truncated'] = True
                elif case == 'old-bytes': responses[f'{R.BASE}/contents/{R.P.FEED}?ref={R.PARENT}']['content'] = base64.b64encode(b'{}').decode()
                else: responses[f'{R.BASE}/git/trees/{R.COMMIT_TREE}?recursive=1']['tree'][0]['sha'] = '0' * 40
                with self.subTest(case=case), self.assertRaises(ValueError): R.observe_feed(reader, value, intent)

    def test_canonical_tree_requests_handle_real_commitish_echo_without_weakening_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            reader, value, intent, responses, raw = feed_fixture(Path(folder) / 'actual-shapes')
            canonical = set()
            for commit, tree in ((R.PARENT, R.PARENT_TREE), (R.COMMIT, R.COMMIT_TREE)):
                route = f'{R.BASE}/git/trees/{tree}?recursive=1'
                legacy = f'{R.BASE}/git/trees/{commit}?recursive=1'
                # Actual API response shape observed on failed reconciliation1:
                # a commitish request echoes the commit SHA, not its tree SHA.
                responses[legacy] = {**deepcopy(responses[route]), 'sha': commit}
                self.assertNotEqual(commit, tree)
                self.assertNotIn(legacy, reader.allowed)
                self.assertIn(route, reader.allowed)
                canonical.add(route)
            _, observed = R.observe_feed(reader, value, intent)
            self.assertEqual(observed, raw)
            requested = {call.args[0] for call in reader.api.call_args_list if '/git/trees/' in call.args[0]}
            self.assertEqual(requested, canonical)
            responses[f'{R.BASE}/git/trees/{R.COMMIT_TREE}?recursive=1']['sha'] = R.COMMIT
            with self.assertRaisesRegex(ValueError, 'Feed commit tree identity differs'):
                R.observe_feed(reader, value, intent)

    def test_public_feed_must_match_exact_bytes_and_main_must_remain_same(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            reader, value, intent, _, _ = feed_fixture(root / 'public')
            reader.public_get.return_value = ({**R.SITE.byte_record(b'{}'), 'anonymousFullGet': True}, b'{}')
            with self.assertRaises(ValueError): R.observe_feed(reader, value, intent)
            reader, value, intent, responses, _ = feed_fixture(root / 'changed')
            count = 0
            def api(endpoint, *args, **kwargs):
                nonlocal count
                value = deepcopy(responses[endpoint])
                if endpoint.endswith('/git/ref/heads/main'):
                    count += 1
                    if count == 2: value['object']['sha'] = '0' * 40
                return value
            reader.api.side_effect = api
            with self.assertRaises(ValueError): R.observe_feed(reader, value, intent)

    def test_observation_preserves_original_failure_bytes_and_original_publisher_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); original = root / 'original'; original.mkdir(); output = root / 'output'; output.mkdir()
            receipt = {'schema': 'mouse-home57-publication/v1', 'publisher': R.PUBLISHER, 'source': R.SOURCE,
                       'published': True, 'feedAdvanced': False, 'releaseId': R.RELEASE}
            raw = (json.dumps(receipt, indent=3) + '\n').encode()
            (original / 'receipt.json').write_bytes(raw)
            for name in ('reviewed-pin.json', 'release/verification.json', 'release/SHA256SUMS.txt'):
                path = original / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_text('{}')
            evidence = R.record(original / 'receipt.json')
            observer = {'repository': R.REPO, 'source': 'a' * 40, 'run': 123, 'attempt': 1}
            observation = R.observed_receipt(receipt, {'commit': R.COMMIT, 'expectedParent': R.PARENT}, evidence, observer)
            stage = R.stage_observation(original, output, observation, evidence)
            self.assertEqual((original / 'receipt.json').read_bytes(), raw)
            self.assertEqual((output / 'original-publisher-receipt.json').read_bytes(), raw)
            self.assertFalse(json.loads(raw)['feedAdvanced'])
            self.assertTrue(R.read(stage / 'receipt.json')['feedAdvanced'])
            self.assertEqual(R.read(stage / 'receipt.json')['publisher'], R.PUBLISHER)
            details = observation['reconciliation']
            self.assertEqual(details['originalConclusion'], 'failure')
            self.assertEqual(details['originalReceipt'], evidence)
            self.assertEqual(details['originalArtifact'], R.ARTIFACT)
            self.assertEqual(details['observer'], observer)
            self.assertEqual(details['publicationOperations'], 0)
            (original / 'receipt.json').write_text('{}')
            with self.assertRaises(ValueError): R.stage_observation(original, output, observation, evidence)

    def test_workflow_is_read_only_and_uses_original_ids_with_unchanged_site_validator(self):
        raw = (Path(__file__).parents[1] / '.github/workflows/verify-mouse657-android-reconciliation.yml').read_text()
        self.assertIn('contents: read', raw); self.assertIn('actions: read', raw)
        for forbidden in ('contents: write', 'secrets.', '--phase sign', '--phase publish', 'workflow_run:', 'push --force'):
            self.assertNotIn(forbidden, raw)
        self.assertIn('tools/mouse657-android-site.py', raw)
        self.assertIn('--publisher-source ' + R.PUBLISHER, raw)
        self.assertIn('--publisher-run ' + str(R.RUN) + ' --publisher-attempt 1', raw)
        self.assertIn('--publisher-artifact ' + str(R.ARTIFACT['id']), raw)


if __name__ == '__main__':
    unittest.main()
