"""Refusal contracts for a read-only website continuation; no public mutations."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import zipfile


spec = importlib.util.spec_from_file_location('mac59_continue', Path(__file__).with_name('mouse659-macos-site-continuation.py'))
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
M = C.M


def pin_value():
    value = {'schema': C.SCHEMA, 'template': False,
             'published': {'publisher': 'a' * 40, 'source': 'b' * 40, 'sourceRun': 10, 'sourceAttempt': 1,
                           'releaseId': 30, 'feedBlob': 'c' * 40, 'package': {'size': 123, 'sha256': 'd' * 64},
                           'releaseSnapshotSHA256': 'e' * 64, 'publicationReceiptSHA256': 'f' * 64},
             'publication': {'run': 20, 'attempt': 2, 'receiptSize': 100,
                             'jobs': {name: index for index, name in enumerate(C.JOBS, 100)}, 'artifacts': {}},
             'verifiers': {name: {'size': 10, 'sha256': '1' * 64} for name in C.VERIFIERS}}
    for index, (key, (prefix, _)) in enumerate(C.ARTIFACTS.items(), 200):
        value['publication']['artifacts'][key] = {'id': index, 'name': prefix + '2', 'size': 20, 'sha256': '2' * 64}
    return value


def provenance_records(pin):
    original = pin['publication']
    base = 'repos/' + M.RELEASE_REPO + '/actions'
    repository = {'full_name': M.RELEASE_REPO, 'id': 1}
    run = {'id': 20, 'run_attempt': 2, 'head_sha': 'a' * 40, 'path': M.WORKFLOW, 'head_branch': M.BRANCH,
           'event': 'push', 'repository': repository, 'head_repository': repository,
           'status': 'completed', 'conclusion': 'failure'}
    jobs = [{'id': original['jobs'][name], 'name': name, 'labels': [runner], 'run_id': 20,
             'run_attempt': 2, 'head_sha': 'a' * 40, 'status': 'completed',
             'conclusion': 'failure' if name == 'website' else 'success',
             'started_at': '2026-12-04T00:00:00Z', 'completed_at': '2026-12-04T00:02:00Z'}
            for name, runner in C.JOBS.items()]
    records = {f'{base}/runs/20/attempts/2': run,
               f'{base}/runs/20/attempts/2/jobs?per_page=100': {'total_count': 5, 'jobs': jobs}}
    for item in original['artifacts'].values():
        records[f'{base}/artifacts/{item["id"]}'] = {
            'id': item['id'], 'name': item['name'], 'size_in_bytes': item['size'], 'digest': 'sha256:' + item['sha256'],
            'expired': False, 'workflow_run': {'id': 20, 'head_sha': 'a' * 40, 'repository_id': 1, 'head_repository_id': 1},
            'created_at': '2026-12-04T00:00:30Z', 'updated_at': '2026-12-04T00:01:00Z'}
    return records


def anchor_value(continuation=True):
    anchor = copy.deepcopy(pin_value()['published'])
    anchor['website'] = {'run': 50 if continuation else 20, 'attempt': 1 if continuation else 2, 'job': 60,
                         'artifact': {'id': 70, 'name': 'mouse59-website-continuation-1' if continuation else 'mouse59-website-2',
                                      'size': 100, 'sha256': '3' * 64}}
    if continuation:
        anchor['website']['continuation'] = {'schema': C.SCHEMA, 'publisher': '4' * 40, 'pinSHA256': '5' * 64,
                                            'publicationRun': 20, 'publicationAttempt': 2}
    return anchor


def website_result(anchor):
    return {'schema': 1, 'version': M.VERSION, 'scope': 'macos', 'publisher': anchor['publisher'],
            'publisherRun': 20, 'publisherAttempt': 2, 'receiptSHA256': anchor['publicationReceiptSHA256'],
            'publishedPlatforms': ['macos'],
            **{key: True for key in ('pass', 'publicFeedsVerified', 'catalogVerified', 'visibleLinksVerified',
               'downloadScriptVerified', 'selectedInstallersVerified', 'metadataRecheckedAfterFullDownloads', 'otherPlatformsPreserved')},
            'websiteInstallers': {'macos': {'url': 'https://mouse.black/downloads/' + M.KINDS['macos']['package'],
                    **anchor['package'], **{key: True for key in ('anonymousFullGet', 'sameOriginNoRedirect', 'headVerified', 'rangeVerified')}}}}


class WebsiteContinuationRefusals(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_inactive_incomplete_or_mixed_pins_stop_before_external_work(self):
        valid = pin_value()
        self.assertEqual(C.validate_pin(valid), valid)
        mutations = (
            lambda p: p.update(template=True), lambda p: p.update(extra='unknown'),
            lambda p: p['publication']['jobs'].pop('fresh-macos'),
            lambda p: p['publication']['jobs'].update(website=p['publication']['jobs']['publish']),
            lambda p: p['publication']['artifacts'].pop('website'),
            lambda p: p['publication']['artifacts']['fresh'].update(name='mouse59-publisher-macos-1'),
            lambda p: p['publication']['artifacts']['fresh'].update(sha256='not-a-hash'),
            lambda p: p['verifiers'].pop('tools/mouse659-macos-publish.py'),
            lambda p: p['published'].update(sourceRun=True))
        with patch.object(M, 'api', side_effect=AssertionError('No external request')) as api:
            for change in mutations:
                value = copy.deepcopy(valid); change(value)
                with self.subTest(change=change), self.assertRaises(ValueError):
                    C.validate_pin(value)
            api.assert_not_called()

    def test_only_exact_four_successes_and_failed_website_attempt_are_allowed(self):
        pin = pin_value(); base = 'repos/' + M.RELEASE_REPO + '/actions'
        records = provenance_records(pin)
        with patch.object(M, 'api', side_effect=records.__getitem__):
            proof = C.original_provenance(pin)
        self.assertEqual(proof['run']['conclusion'], 'failure')
        self.assertEqual([j['conclusion'] for j in proof['jobs'].values()], ['success'] * 4 + ['failure'])
        for mutate in (
                lambda r: r[f'{base}/runs/20/attempts/2'].update(conclusion='success'),
                lambda r: r[f'{base}/runs/20/attempts/2'].update(head_sha='9' * 40),
                lambda r: r[f'{base}/runs/20/attempts/2/jobs?per_page=100']['jobs'][2].update(conclusion='failure'),
                lambda r: r[f'{base}/runs/20/attempts/2/jobs?per_page=100']['jobs'][4].update(conclusion='skipped'),
                lambda r: r[f'{base}/runs/20/attempts/2/jobs?per_page=100']['jobs'][3].update(run_attempt=1),
                lambda r: r[f'{base}/artifacts/200'].update(digest='sha256:' + '9' * 64),
                lambda r: r[f'{base}/artifacts/200'].update(created_at='2026-12-03T23:59:00Z'),
                lambda r: r[f'{base}/artifacts/201']['workflow_run'].update(head_repository_id=9)):
            changed = copy.deepcopy(records); mutate(changed)
            with patch.object(M, 'api', side_effect=changed.__getitem__), self.assertRaises(ValueError):
                C.original_provenance(pin)

    def test_full_archive_bytes_and_member_crc_are_checked(self):
        path = self.root / 'archive.zip'
        with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_STORED) as bundle:
            bundle.writestr('native/receipt.json', b'actual native proof')
            bundle.writestr('native/frame.png', b'actual frame bytes')
        expected = {'id': 1, 'name': 'original', **M.identity(path)}
        proof = C.archive_inventory(path, expected)
        self.assertEqual(len(proof['entries']), 2)
        self.assertEqual(proof['entries'][0]['sha256'], hashlib.sha256(b'actual native proof').hexdigest())
        changed = path.read_bytes().replace(b'actual native proof', b'forged native proof')
        path.write_bytes(changed)
        with self.assertRaisesRegex(ValueError, 'archive bytes'):
            C.archive_inventory(path, expected)
        with self.assertRaises(zipfile.BadZipFile):
            C.archive_inventory(path, {**expected, **M.identity(path)})

    def test_failed_original_website_cannot_be_rewritten_as_green_or_another_execution(self):
        pin = pin_value()
        value = {'schema': 1, 'version': M.VERSION, 'scope': 'macos', 'publisher': 'a' * 40,
                 'publisherRun': 20, 'publisherAttempt': 2, 'receiptSHA256': 'f' * 64,
                 'pass': False, 'pages': [], 'error': '<urlopen error timed out>'}
        C.validate_failed_website(value, pin)
        for change in ({'pass': True}, {'publisherRun': 50}, {'publisherAttempt': 3},
                       {'websiteInstallers': {}}, {'pages': ['already-saved-page']}, {'error': 'other failure'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                C.validate_failed_website({**value, **change}, pin)

    def test_site_child_receives_original_identity_without_environment_overrides(self):
        tree = self.root / 'original'; (tree / 'tools').mkdir(parents=True)
        script = tree / 'tools/mouse659-macos-site.py'
        script.write_text('import json,os,sys\nprint(json.dumps({"args":sys.argv[1:],"sha":os.environ["GITHUB_SHA"],'
                          '"run":os.environ["GITHUB_RUN_ID"],"attempt":os.environ["GITHUB_RUN_ATTEMPT"]}))\n')
        log = self.root / 'site.log'
        with patch.dict(os.environ, {'GITHUB_SHA': '4' * 40, 'GITHUB_RUN_ID': '50', 'GITHUB_RUN_ATTEMPT': '1'}):
            C.run_site(tree, self.root / 'old-receipt.json', self.root / 'website', pin_value(), log)
        observed = json.loads(log.read_text())
        self.assertEqual((observed['sha'], observed['run'], observed['attempt']), ('4' * 40, '50', '1'))
        args = observed['args']
        self.assertEqual(args[args.index('--publisher') + 1], 'a' * 40)
        self.assertEqual(args[args.index('--run') + 1], '20')
        self.assertEqual(args[args.index('--attempt') + 1], '2')

    def test_original_portable_readers_receive_original_fresh_execution(self):
        pin = pin_value(); source_pin = {'source': 'b' * 40}
        summary, avatar, upgrade = {'sha256': 's'}, {'sha256': 'a'}, {'from': '6.0.58'}
        receipt = {'pin': source_pin, 'sourceProvenance': {'passed': True},
                   'fresh': {'macos': {'summary': summary, 'avatars': avatar, 'actual58Upgrade': upgrade}}}
        original = SimpleNamespace(configure=Mock(return_value=source_pin), verify_checkout=Mock(),
            source_provenance=Mock(return_value=receipt['sourceProvenance']), verify_prepared=Mock(return_value={'source': True}),
            native_verify=Mock(return_value=summary), avatar_verify=Mock(return_value=avatar), upgrade_verify=Mock(return_value=upgrade))
        with patch.object(M, 'identity', return_value=pin['published']['package']):
            result = C.reverify_native(original, self.root / 'source', self.root / 'prepared', self.root / 'fresh', receipt, pin)
        expected = {'sha': 'a' * 40, 'runId': '20', 'attempt': '2'}
        self.assertEqual(original.native_verify.call_args.args[-1], expected)
        self.assertEqual(original.avatar_verify.call_args.args[-1], expected)
        self.assertFalse(result['nativeRerun'])
        original.native_verify.return_value = {'sha256': 'foreign-run'}
        with self.assertRaisesRegex(ValueError, 'fresh native'):
            C.reverify_native(original, self.root / 'source', self.root / 'prepared', self.root / 'fresh', receipt, pin)

    def test_two_closed_anchor_shapes_and_original_site_identity_are_distinct(self):
        for continued in (False, True):
            anchor = anchor_value(continued)
            M.validate_macos_publication_pin(anchor)
            M.verify_macos_website_result(website_result(anchor), anchor)
        valid = anchor_value()
        for change in (
                lambda a: a['website']['continuation'].update(extra=True),
                lambda a: a['website']['continuation'].update(publisher=None),
                lambda a: a['website']['continuation'].update(publicationRun=50, publicationAttempt=1),
                lambda a: a['website']['artifact'].update(name='mouse59-website-1'),
                lambda a: a['website'].update(unverified=True)):
            changed = copy.deepcopy(valid); change(changed)
            with self.assertRaises(ValueError):
                M.validate_macos_publication_pin(changed)
        for change in ({'publisherRun': 50}, {'publisherAttempt': 1}, {'publisher': '4' * 40}):
            with self.assertRaisesRegex(ValueError, 'another publication'):
                M.verify_macos_website_result({**website_result(valid), **change}, valid)
        result = website_result(valid)
        for field in ('pass', 'selectedInstallersVerified', 'visibleLinksVerified', 'metadataRecheckedAfterFullDownloads'):
            with self.assertRaises(ValueError):
                M.verify_macos_website_result({**result, field: False}, valid)
        for field in ('anonymousFullGet', 'headVerified', 'rangeVerified', 'sameOriginNoRedirect'):
            changed = copy.deepcopy(result); changed['websiteInstallers']['macos'][field] = False
            with self.assertRaises(ValueError):
                M.verify_macos_website_result(changed, valid)

    def test_actual_continuation_environment_is_not_the_original_publisher(self):
        env = {'GITHUB_REPOSITORY': M.RELEASE_REPO, 'GITHUB_SHA': '4' * 40,
               'GITHUB_REF': 'refs/heads/' + M.BRANCH, 'GITHUB_WORKFLOW_REF': M.RELEASE_REPO + '/' + C.WORKFLOW + '@refs/heads/' + M.BRANCH,
               'GITHUB_EVENT_NAME': 'push', 'GITHUB_JOB': 'website', 'GITHUB_RUN_ID': '50', 'GITHUB_RUN_ATTEMPT': '1'}
        job = {'id': 60, 'name': 'website', 'labels': ['ubuntu-24.04'], 'run_id': 50, 'run_attempt': 1,
               'head_sha': '4' * 40, 'status': 'in_progress'}
        with patch.dict(os.environ, env, clear=True), patch.object(C.subprocess, 'check_output', return_value='4' * 40), \
             patch.object(M, 'api', return_value={'total_count': 1, 'jobs': [job]}):
            self.assertEqual(C.execution_identity()['run'], 50)
            with patch.dict(os.environ, {'GITHUB_WORKFLOW_REF': M.RELEASE_REPO + '/' + M.WORKFLOW + '@refs/heads/' + M.BRANCH}), \
                 self.assertRaisesRegex(ValueError, 'context'):
                C.execution_identity()

    def completed_fixture(self):
        """Build real ZIP/member bytes with synthetic identities, never CI proof."""
        pin = pin_value(); output = self.root / 'completed'; output.mkdir()
        source, fresh = output / 'original-source', output / 'original-fresh'
        for folder, marker in ((source, 'source'), (fresh, 'publisher')):
            M.write(folder / 'mouse59-native/summary.json', {'synthetic': marker, 'native': True})
            M.write(folder / 'mouse59-avatars/avatar-summary.json', {'synthetic': marker, 'avatar': True})
        def archive(key, folder, prefix=''):
            path = self.root / (key + '.zip')
            with zipfile.ZipFile(path, 'w', zipfile.ZIP_STORED) as bundle:
                for item in sorted(folder.rglob('*')):
                    if item.is_file(): bundle.write(item, prefix + item.relative_to(folder).as_posix())
            expected = pin['publication']['artifacts'][key]
            expected.update(M.identity(path))
            M.write(output / 'original-inventories' / (key + '.json'), C.archive_inventory(path, expected))
        archive('prepared', source, 'proofs/macos/'); archive('fresh', fresh)
        records = provenance_records(pin)
        with patch.object(M, 'api', side_effect=records.__getitem__):
            provenance = C.original_provenance(pin)
        upgrade = {'from': '6.0.58', 'synthetic': True}
        fresh_proof = {'summary': M.identity(fresh / 'mouse59-native/summary.json'),
                       'avatars': M.identity(fresh / 'mouse59-avatars/avatar-summary.json'), 'actual58Upgrade': upgrade}
        state = {'blobs': {M.KINDS['macos']['feed']: 'c' * 40}}
        receipt = {'schema': 1, 'version': M.VERSION, 'scope': 'macos', 'pass': True,
                   'publisher': 'a' * 40, 'publisherRun': 20, 'publisherAttempt': 2,
                   'source': 'b' * 40, 'sourceRun': 10, 'sourceAttempt': 1,
                   'actual58UpgradeVerified': True, 'physicalTVVerified': False,
                   'pin': {'files': {'macos': {M.KINDS['macos']['package']: pin['published']['package']}}},
                   'preparedProvenance': {'job': provenance['jobs']['prepare'], 'artifact': provenance['artifacts']['prepared']},
                   'fresh': {'macos': {**fresh_proof, 'provenance': {'job': provenance['jobs']['fresh-macos'],
                                                                 'artifact': provenance['artifacts']['fresh']}}},
                   'releases': {'macos': {'id': 30}}, 'feedIntent': {'blobs': {M.KINDS['macos']['feed']: 'c' * 40}},
                   'registryAfter': state}
        M.write(output / 'original-publication/receipt.json', receipt)
        receipt_file = output / 'original-publication/receipt.json'
        pin['published']['publicationReceiptSHA256'] = M.sha(receipt_file)
        pin['publication']['receiptSize'] = receipt_file.stat().st_size
        failed = {'schema': 1, 'version': M.VERSION, 'scope': 'macos', 'publisher': 'a' * 40,
                  'publisherRun': 20, 'publisherAttempt': 2, 'receiptSHA256': M.sha(receipt_file),
                  'pass': False, 'pages': [], 'error': '<urlopen error timed out>'}
        M.write(output / 'original-failed-website/public-downloads.json', failed)
        archive('publication', output / 'original-publication'); archive('website', output / 'original-failed-website')
        records = provenance_records(pin)
        with patch.object(M, 'api', side_effect=records.__getitem__):
            M.write(output / 'original-provenance.json', C.original_provenance(pin))
        for name in C.VERIFIERS:
            path = output / 'original-verifiers' / name; path.parent.mkdir(parents=True, exist_ok=True)
            if name.endswith('site.py'):
                path.write_text('def validate_receipt(receipt, publisher, run, attempt):\n'
                                '    assert (receipt["publisher"],receipt["publisherRun"],receipt["publisherAttempt"]) == (publisher,run,attempt)\n')
            else: path.write_text('# Synthetic original verifier fixture\n')
            pin['verifiers'][name] = M.identity(path)
        snapshot = {'id': 30, 'synthetic': True}
        pin['published']['releaseSnapshotSHA256'] = M.json_sha(snapshot)
        M.write(output / 'public-before.json', {'registry': state, 'releaseSnapshot': snapshot})
        M.write(output / 'public-after.json', {'registry': state, 'releaseSnapshot': snapshot})
        M.write(output / 'reviewed-pin.json', pin)
        anchor = {**copy.deepcopy(pin['published']), 'website': anchor_value()['website']}
        anchor['website']['continuation']['pinSHA256'] = M.sha(output / 'reviewed-pin.json')
        result = website_result(anchor)
        M.write(output / 'website/public-downloads.json', result)
        run = {'id': 50, 'run_attempt': 1, 'head_sha': '4' * 40, 'path': C.WORKFLOW,
               'head_branch': M.BRANCH, 'event': 'push', 'status': 'completed', 'conclusion': 'success',
               'repository': {'full_name': M.RELEASE_REPO}, 'head_repository': {'full_name': M.RELEASE_REPO}}
        job = {'id': 60, 'name': 'website', 'labels': ['ubuntu-24.04'], 'run_id': 50, 'run_attempt': 1,
               'head_sha': '4' * 40, 'status': 'completed', 'conclusion': 'success'}
        records[f'repos/{M.RELEASE_REPO}/actions/runs/50/attempts/1/jobs?per_page=100'] = {'total_count': 1, 'jobs': [job]}
        report = {'schema': C.RESULT_SCHEMA, 'pass': True,
                  'execution': {'repository': M.RELEASE_REPO, 'sha': '4' * 40, 'run': 50, 'attempt': 1,
                                'workflow': C.WORKFLOW, 'branch': M.BRANCH, 'job': 60},
                  'pinSHA256': M.sha(output / 'reviewed-pin.json'), 'published': pin['published'],
                  'publicationRun': 20, 'publicationAttempt': 2, 'originalWorkflowConclusion': 'failure',
                  'originalWorkflowAccepted': False, 'publicationMutationPerformed': False, 'physicalUserDeviceVerified': False,
                  'portable': {'source': {'macos': M.identity(source / 'mouse59-native/summary.json'),
                                          'avatars': M.identity(source / 'mouse59-avatars/avatar-summary.json'), 'actual58Upgrade': upgrade},
                               'fresh': fresh_proof, 'package': pin['published']['package'], 'nativeRerun': False,
                               'readOnlyPortableReadersPassed': True},
                  **{key: True for key in ('originalFourSuccessfulJobsVerified', 'originalFailedWebsitePreserved',
                            'originalNativeProofsReverified', 'unchangedOriginalVerifierExecuted', 'publicationStatePreserved')},
                  'websiteResult': M.identity(output / 'website/public-downloads.json')}
        M.write(output / 'continuation.json', report)
        return output, anchor, run, job, records, report

    def test_complete_consumer_requires_new_whole_success_and_preserves_raw_old_failure(self):
        output, anchor, run, job, records, report = self.completed_fixture()
        with patch.object(M, 'api', side_effect=records.__getitem__):
            accepted = C.verify_completed(anchor, run, job, output)
            self.assertIs(accepted['originalWorkflowAccepted'], False)
            M.verify_macos_website_result(M.read(output / 'website/public-downloads.json'), anchor)
            for status, conclusion in (('in_progress', None), ('completed', 'failure'), ('completed', 'cancelled')):
                with self.assertRaisesRegex(ValueError, 'workflow and job success'):
                    C.verify_completed(anchor, {**run, 'status': status, 'conclusion': conclusion}, job, output)
            for change in ({'originalWorkflowAccepted': True}, {'originalNativeProofsReverified': False},
                           {'publicationRun': 50}, {'execution': {**report['execution'], 'sha': 'a' * 40}}):
                M.write(output / 'continuation.json', {**report, **change})
                with self.assertRaises(ValueError): C.verify_completed(anchor, run, job, output)
            M.write(output / 'continuation.json', report)
            raw = output / 'original-fresh/mouse59-avatars/avatar-summary.json'
            raw.write_text('different native proof')
            with self.assertRaisesRegex(ValueError, 'proof bytes'):
                C.verify_completed(anchor, run, job, output)

    def test_workflow_has_no_publication_or_signing_capability(self):
        path = Path(__file__).resolve().parent.parent / C.WORKFLOW
        text = path.read_text()
        self.assertIn('contents: read', text)
        self.assertIn('actions: read', text)
        self.assertIn('timeout-minutes: 55', text)
        self.assertIn('path: original-publisher', text)
        self.assertIn('path: source', text)
        for forbidden in ('contents: write', 'actions: write', 'secrets.', ' publish --', 'GITHUB_SHA:',
                          'GITHUB_RUN_ID:', 'GITHUB_RUN_ATTEMPT:', 'continue-on-error:', 'npm run build'):
            self.assertNotIn(forbidden, text)

    def test_upload_retains_hidden_verifier_only_inside_the_owned_proof_directory(self):
        text = (Path(__file__).resolve().parent.parent / C.WORKFLOW).read_text()
        uploads = re.findall(r"    - uses: actions/upload-artifact@v4\n(.*?)(?=\n    - |\n'on':|\Z)", text, re.S)
        self.assertEqual(len(uploads), 1)
        values = dict(re.findall(r'^        ([a-z-]+): (.+)$', uploads[0], re.M))
        self.assertEqual(values, {'name': 'mouse59-website-continuation-${{ github.run_attempt }}',
            'path': '${{ runner.temp }}/mouse59-website-continuation/', 'if-no-files-found': 'warn',
            'retention-days': '14', 'include-hidden-files': 'true'})
        paths = text.split('    paths:\n', 1)[1].split('  workflow_dispatch:', 1)[0]
        self.assertEqual(paths.splitlines(), ['    - ' + C.PIN_PATH, '    - ' + C.WORKFLOW])
        # Uploading only the owned proof tree retains the pinned public original
        # workflow under .github; the workspace and runner home are never inputs.
        self.assertNotIn('github.workspace', uploads[0])
        self.assertNotIn('~/', uploads[0])


if __name__ == '__main__':
    unittest.main()
