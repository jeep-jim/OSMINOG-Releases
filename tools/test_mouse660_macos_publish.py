"""Synthetic refusal contracts only; no signing, CI, release or public network calls."""
import base64
import copy
from contextlib import ExitStack
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M = load('mouse660-macos-publish')
P = load('mouse660-android-preflight')



def android_anchor():
    files = P.ROOT_FILES | {'signed-preflight.json', 'signed/apk.json', 'signed/receipt.json',
                            'signed/upgrade59/receipt.json', 'release/Mouse-Home-6.0.60-Android.apk'}
    return {'schema': P.ANCHOR_SCHEMA, 'publisher': 'd' * 40, 'workflowSha256': 'e' * 64,
            'run': 90, 'attempt': 1, 'job': 91,
            'artifact': {'id': 92, 'name': 'mouse-home60-signed-preflight-1', 'size': 500, 'sha256': 'f' * 64,
                         'files': {name: {'size': 1, 'sha256': '1' * 64} for name in files}}}


def android_receipt(pin):
    anchor = pin['androidPrepared']
    return {'schema': 'mouse-home60-before-macos/v1', 'passed': True, 'source': pin['source'], 'anchor': anchor,
            'package': {'name': 'Mouse-Home-6.0.60-Android.apk',
                        **anchor['artifact']['files']['release/Mouse-Home-6.0.60-Android.apk'],
                        'signerSha256': 'd0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf'},
            'signedUpgradeVerified': True, 'fileOnlyNativeVerified': True, 'preparedSignedBytesVerified': True,
            'physicalPhoneVerified': False, 'fullAcceptance': False}


def mac_anchor():
    return {'publisher': '4' * 40, 'source': 'a' * 40, 'sourceRun': 123, 'sourceAttempt': 2,
            'releaseId': 20, 'feedBlob': '5' * 40, 'package': {'size': 100, 'sha256': '6' * 64},
            'releaseSnapshotSHA256': '7' * 64, 'publicationReceiptSHA256': '8' * 64,
            'website': {'run': 21, 'attempt': 1, 'job': 22,
                        'artifact': {'id': 23, 'name': 'mouse60-website-1', 'size': 200, 'sha256': '9' * 64}}}


def mac_pin():
    value = json.loads(Path(__file__).with_name('mouse660-macos-pin.json').read_text())
    value.update(template=False, readiness='READY', androidPrepared=android_anchor(), source='a' * 40, run=123, attempt=2, workflowSha256=hashlib.sha256(b'fixture workflow').hexdigest())
    for index, job in enumerate(value['jobs'].values(), 200):
        job['id'] = index
    for index, (key, item) in enumerate(value['artifacts'].items(), 300):
        item.update(id=index, size=100, sha256='b' * 64)
        item['name'] = M.KINDS['macos']['candidate'] if key == 'macos-candidate' else M.PROOF_NAMES[key] + str(value['attempt'])
    for record in value['files']['macos'].values():
        record.update(size=100, sha256='c' * 64)
    return value


def source_fixture(pin, event):
    base = 'repos/' + M.SOURCE_REPO + '/actions'
    repository = {'full_name': M.SOURCE_REPO, 'id': 11}
    records = {f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}': {
        'id': pin['run'], 'run_attempt': pin['attempt'], 'head_sha': pin['source'],
        'head_branch': pin['branch'], 'path': M.SOURCE_WORKFLOW, 'event': event,
        'repository': repository, 'head_repository': repository, 'status': 'completed', 'conclusion': 'success'},
        f'repos/{M.SOURCE_REPO}/contents/{M.SOURCE_WORKFLOW}?ref={pin["source"]}': {
            'type': 'file', 'encoding': 'base64', 'content': base64.b64encode(b'fixture workflow').decode()}}
    for job in pin['jobs'].values():
        records[f'{base}/jobs/{job["id"]}'] = {
            'id': job['id'], 'name': job['name'], 'labels': [job['runner']],
            'run_id': pin['run'], 'run_attempt': pin['attempt'], 'head_sha': pin['source'],
            'status': 'completed', 'conclusion': 'success',
            'started_at': '2026-12-04T00:00:00Z', 'completed_at': '2026-12-04T00:02:00Z'}
    for item in pin['artifacts'].values():
        records[f'{base}/artifacts/{item["id"]}'] = {
            'id': item['id'], 'name': item['name'], 'expired': False,
            'size_in_bytes': item['size'], 'digest': 'sha256:' + item['sha256'],
            'workflow_run': {'id': pin['run'], 'head_sha': pin['source'], 'repository_id': 11, 'head_repository_id': 11},
            'created_at': '2026-12-04T00:00:30Z', 'updated_at': '2026-12-04T00:01:00Z'}
    return records


class Mac60Refusals(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def configure(self, value):
        file = self.root / 'fixture-pin.json'
        file.write_text(json.dumps(value))
        return M.configure(file)

    def test_connection_readiness_is_required_before_preparation_and_publication(self):
        pin = mac_pin()
        pin['artifacts'] = {}
        def unavailable(arguments, **options):
            self.assertIn('--require-ready', arguments)
            self.assertIn('--require-connections', arguments)
            self.assertIn('--require-avatars', arguments)
            self.assertIs(options['check'], True)
            raise RuntimeError('Owned connection-readiness refusal fixture')
        with ExitStack() as stack:
            for name in ('verify_checkout', 'source_provenance', 'verify_prepared',
                         'read_publisher_artifact', 'native_verify', 'avatar_verify', 'upgrade_verify',
                         'stage_android_preparation', 'verify_android_preparation'):
                stack.enter_context(patch.object(M, name, return_value={}))
            stack.enter_context(patch.object(M, 'publisher_identity', return_value='f' * 40))
            stack.enter_context(patch.dict(M.os.environ, {'GITHUB_RUN_ID': '10', 'GITHUB_RUN_ATTEMPT': '1'}))
            launch = stack.enter_context(patch.object(M.subprocess, 'run', side_effect=unavailable))
            registry = stack.enter_context(patch.object(M, 'registry_state', side_effect=AssertionError('No registry work allowed')))
            network = stack.enter_context(patch.object(M, 'api', side_effect=AssertionError('No release work allowed')))
            with self.assertRaisesRegex(RuntimeError, 'readiness refusal'):
                M.prepare(self.root / 'prepare', self.root / 'source', pin)
            with self.assertRaisesRegex(RuntimeError, 'readiness refusal'):
                M.publish(self.root / 'publish', self.root / 'source', pin, 1, 2, None)
            self.assertEqual(launch.call_count, 2)
            registry.assert_not_called()
            network.assert_not_called()
            self.assertFalse(M.read(self.root / 'publish' / 'receipt.json')['pass'])

    def test_not_ready_template_refuses_all_external_work_even_when_template_flag_is_cleared(self):
        checked_in = M.read(Path(__file__).with_name('mouse660-macos-pin.json'))
        checked_in.update(template=True, readiness='NOT_READY')
        for value in (checked_in, {**mac_pin(), 'template': True}, {**mac_pin(), 'readiness': 'NOT_READY'}):
            path = self.root / 'template.json'
            M.write(path, value)
            with patch.object(M.subprocess, 'run', side_effect=AssertionError('No external command allowed')) as command, \
                 patch.object(M, 'api', side_effect=AssertionError('No network allowed')) as network:
                with self.assertRaisesRegex(ValueError, 'NOT_READY'):
                    M.configure(path)
                for action in (lambda:M.prepare(self.root/'prepare', self.root/'source', value),
                               lambda:M.publish(self.root/'publish', self.root/'source', value, 1, 2, None)):
                    with self.assertRaisesRegex(ValueError, 'NOT_READY'):
                        action()
                command.assert_not_called(); network.assert_not_called()
        self.assertFalse((self.root / 'prepare').exists())
        self.assertFalse((self.root / 'publish').exists())

    def test_exact_mac_only_source_jobs_artifacts_and_packages_are_required(self):
        value = mac_pin()
        self.assertEqual(self.configure(value), value)
        self.assertEqual(set(M.scoped_kinds(value)), {'macos'})
        for mutate in (lambda v:v.update(scope='windows'), lambda v:v.update(source=None),
                       lambda v:v.update(workflowSha256=None), lambda v:v.update(physicalPhoneVerified=True),
                       lambda v:v.update(androidPrepared=None), lambda v:v.update(readiness=True),
                       lambda v:v['jobs'].pop('tv-contracts'), lambda v:v['artifacts'].pop('macos'),
                       lambda v:v['files']['macos'].pop('Mouse-Browser-6.0.60-mac-arm64.zip')):
            changed = copy.deepcopy(value)
            mutate(changed)
            with self.assertRaises(ValueError):
                self.configure(changed)

    def test_accepted_source_and_publisher_branches_are_exact(self):
        value = mac_pin()
        self.assertEqual(value['branch'], 'mouse/ui60-port-retirement')
        self.assertEqual(M.BRANCH, 'mouse/publish60-ui')
        for branch in ('main', 'mouse/tv59-remote-desktop-off', 'mouse/home-avatar-collection', 'mouse/publish60-ui'):
            with self.subTest(branch=branch), self.assertRaises(ValueError):
                self.configure({**value, 'branch': branch})

    def test_avatar_reader_binds_source_and_publisher_execution_without_environment_overrides(self):
        pin = mac_pin()
        tree = self.root / 'source'; (tree / 'tools').mkdir(parents=True)
        (tree / 'tools/mouse660-avatar-native.py').write_text(
            'import json\n'
            'def verify(output, package, tree, source, execution):\n'
            '    report=json.loads((output/"avatar-summary.json").read_text())\n'
            '    if report["source"]!=source or report["execution"]!=execution or report.get("passed") is not True:\n'
            '        raise ValueError("Synthetic source avatar reader refused incomplete evidence")\n'
            '    (output/"reader-called.json").write_text(json.dumps({"source":source,"execution":execution}))\n')
        proof = self.root / 'avatars'; proof.mkdir()
        source = {'sha': pin['source'], 'runId': str(pin['run']), 'attempt': str(pin['attempt'])}
        execution = {'sha': 'f' * 40, 'runId': '876', 'attempt': '3'}
        with patch.object(M, 'verify_checkout', return_value=tree) as checkout:
            for expected in (source, execution):
                M.write(proof / 'avatar-summary.json', {'source': source, 'execution': expected, 'passed': True})
                result = M.avatar_verify(tree, proof, self.root / 'candidate.dmg', pin, expected)
                self.assertEqual(result, M.identity(proof / 'avatar-summary.json'))
                self.assertEqual(M.read(proof / 'reader-called.json'), {'source': source, 'execution': expected})
            with self.assertRaisesRegex(ValueError, 'another execution'):
                M.avatar_verify(tree, proof, self.root / 'candidate.dmg', pin, source)
            M.write(proof / 'avatar-summary.json', {'source': source, 'execution': execution, 'passed': False})
            with self.assertRaisesRegex(ValueError, 'reader refused'):
                M.avatar_verify(tree, proof, self.root / 'candidate.dmg', pin, execution)
            self.assertEqual(checkout.call_count, 4)

    def test_preparation_cannot_omit_avatar_proof_even_when_old_native_and_upgrade_pass(self):
        pin = mac_pin(); output = self.root / 'prepared'; output.mkdir()
        M.write(output / 'reviewed-pin.json', pin)
        with patch.object(M, 'verify_android_preparation', return_value={'receiptIdentity': {}}), \
             patch.object(M, 'verify_checkout', return_value=self.root), patch.object(M, 'verify_candidate'), \
             patch.object(M, 'native_verify', return_value={'passed': True}), patch.object(M, 'upgrade_verify', return_value={'passed': True}):
            with self.assertRaises(FileNotFoundError):
                M.verify_prepared(output, self.root, pin)

    def test_failed_or_still_running_source_workflow_cannot_publish(self):
        pin = mac_pin()
        run = {'id':pin['run'], 'run_attempt':pin['attempt'], 'head_sha':pin['source'], 'head_branch':pin['branch'],
               'path':M.SOURCE_WORKFLOW, 'event':'push', 'repository':{'full_name':M.SOURCE_REPO}, 'head_repository':{'full_name':M.SOURCE_REPO}}
        for state, conclusion in (('in_progress',None), ('completed','failure'), ('completed','cancelled')):
            with patch.object(M, 'api', return_value={**run, 'status':state, 'conclusion':conclusion}) as api:
                with self.assertRaises(ValueError):
                    M.source_provenance(pin)
                self.assertEqual(api.call_count,1)

    def test_source_workflow_is_bound_to_reviewed_exact_bytes(self):
        pin = mac_pin()
        run = {'id':pin['run'], 'run_attempt':pin['attempt'], 'head_sha':pin['source'], 'head_branch':pin['branch'],
               'path':M.SOURCE_WORKFLOW, 'event':'push', 'status':'completed', 'conclusion':'success',
               'repository':{'full_name':M.SOURCE_REPO}, 'head_repository':{'full_name':M.SOURCE_REPO}}
        workflow = {'type':'file','encoding':'base64','content':base64.b64encode(b'changed workflow').decode()}
        with patch.object(M,'api',side_effect=[run,workflow]) as api:
            with self.assertRaisesRegex(ValueError,'workflow bytes'):
                M.source_provenance(pin)
            self.assertEqual(api.call_count,2)

    def test_only_push_or_manual_dispatch_may_supply_complete_exact_source_evidence(self):
        pin = mac_pin()
        for event in ('push', 'workflow_dispatch'):
            records = source_fixture(pin, event)
            with self.subTest(event=event), patch.object(M, 'api', side_effect=records.__getitem__) as api:
                proof = M.source_provenance(pin)
                self.assertEqual(proof['run']['event'], event)
                self.assertEqual(set(proof['jobs']), set(pin['jobs']))
                self.assertEqual(set(proof['artifacts']), set(pin['artifacts']))
                self.assertEqual(api.call_count, len(records))
        for event in ('pull_request', 'pull_request_target', 'workflow_run', 'schedule', 'repository_dispatch'):
            records = source_fixture(pin, event)
            with self.subTest(event=event), patch.object(M, 'api', side_effect=records.__getitem__) as api:
                with self.assertRaisesRegex(ValueError, 'Source run identity'):
                    M.source_provenance(pin)
                self.assertEqual(api.call_count, 1)

    def test_manual_dispatch_preserves_exact_commit_branch_job_and_artifact_attempt_checks(self):
        pin = mac_pin()
        base = 'repos/' + M.SOURCE_REPO + '/actions'
        run_key = f'{base}/runs/{pin["run"]}/attempts/{pin["attempt"]}'
        job_key = f'{base}/jobs/{pin["jobs"]["mouse-arm64"]["id"]}'
        artifact_key = f'{base}/artifacts/{pin["artifacts"]["macos"]["id"]}'
        for key, field, value in (
                (run_key, 'head_sha', 'f' * 40), (run_key, 'head_branch', 'main'),
                (run_key, 'path', '.github/workflows/unreviewed.yml'),
                (job_key, 'head_sha', 'f' * 40), (job_key, 'run_attempt', pin['attempt'] + 1),
                (job_key, 'conclusion', 'skipped'), (artifact_key, 'created_at', '2026-12-03T23:59:00Z')):
            records = source_fixture(pin, 'workflow_dispatch')
            records[key][field] = value
            with self.subTest(field=field, value=value), patch.object(M, 'api', side_effect=records.__getitem__):
                with self.assertRaises(ValueError):
                    M.source_provenance(pin)

    def test_registry_reads_canonical_tree_identity_and_refuses_truncation(self):
        commit, tree = '1'*40, '2'*40
        leaves = [{'path':path, 'mode':'100644', 'type':'blob', 'sha':'3'*40} for path in M.PROTECTED_FEEDS]
        def result(endpoint, **kwargs):
            if endpoint.endswith('/git/ref/heads/main'):
                return {'ref':'refs/heads/main','object':{'type':'commit','sha':commit}}
            if endpoint.endswith('/git/commits/'+commit):
                return {'sha':commit,'tree':{'sha':tree}}
            self.assertTrue(endpoint.endswith('/git/trees/'+tree+'?recursive=1'))
            return {'sha':tree,'truncated':False,'tree':leaves}
        with patch.object(M,'api',side_effect=result):
            observed=M.registry_state()
        self.assertEqual(observed['tree'],tree)
        for malformed in ({'sha':commit,'truncated':False,'tree':leaves}, {'sha':tree,'truncated':True,'tree':leaves}):
            with patch.object(M,'api',side_effect=[{'ref':'refs/heads/main','object':{'type':'commit','sha':commit}},
                                                  {'sha':commit,'tree':{'sha':tree}},malformed]):
                with self.assertRaises(ValueError):M.registry_state()

    def test_only_mac_feed_can_change_including_modes_and_other_leaves(self):
        feed=M.KINDS['macos']['feed']
        before={'blobs':{feed:'1'*40,'unchanged':'2'*40},'leaves':{feed:['100644','blob','1'*40],'unchanged':['100644','blob','2'*40]}}
        after=copy.deepcopy(before)
        after['blobs'][feed]='3'*40;after['leaves'][feed]=['100644','blob','3'*40]
        M.check_registry_change(before,after,{feed:'3'*40},'macos')
        for mutate in (lambda v:v['leaves']['unchanged'].__setitem__(0,'100755'),
                       lambda v:v['blobs'].__setitem__('windows','4'*40),
                       lambda v:v['leaves'][feed].__setitem__(0,'100755')):
            changed=copy.deepcopy(after);mutate(changed)
            with self.assertRaises(ValueError):M.check_registry_change(before,changed,{feed:'3'*40},'macos')

    def test_old_feeds_and_assets_cannot_be_deleted_or_replaced(self):
        state={'blobs':{M.KINDS['macos']['feed']:M.KINDS['macos']['previousBlob'],**M.PROTECTED_BASELINE}}
        M.validate_previous_registry(state,mac_pin())
        for path in M.PROTECTED_BASELINE:
            changed=copy.deepcopy(state);changed['blobs'][path]='f'*40
            with self.assertRaises(ValueError):M.validate_previous_registry(changed,mac_pin())
        for module in (M,):
            with patch.object(module.subprocess,'run',side_effect=AssertionError('No DELETE may reach gh')):
                with self.assertRaises(ValueError):module.api('repos/'+M.RELEASE_REPO+'/releases/1','DELETE')

    def test_android_order_helper_requires_direct_completed_mac60_anchor(self):
        value = mac_anchor()
        M.validate_macos_publication_pin(value)
        for mutate in (lambda v:v['website'].update(job=None),
                       lambda v:v['website']['artifact'].update(name='mouse59-website-1'),
                       lambda v:v['website'].update(continuation={'schema':'mouse-mac59-website-continuation/v1'}),
                       lambda v:v.update(source=None), lambda v:v.update(fullAcceptance=True)):
            changed = copy.deepcopy(value); mutate(changed)
            with self.assertRaises(ValueError):
                M.validate_macos_publication_pin(changed)

    def test_signed_android_preparation_failure_stops_mac_before_source_downloads_or_release_mutation(self):
        pin = mac_pin()
        with ExitStack() as stack:
            for name in ('verify_checkout', 'read_publisher_artifact', 'verify_prepared'):
                stack.enter_context(patch.object(M, name, return_value={}))
            stack.enter_context(patch.object(M, 'publisher_identity', return_value='f' * 40))
            stack.enter_context(patch.dict(M.os.environ, {'GITHUB_RUN_ID': '10', 'GITHUB_RUN_ATTEMPT': '1'}))
            stack.enter_context(patch.object(M, 'stage_android_preparation', side_effect=ValueError('signed Android missing')))
            stack.enter_context(patch.object(M, 'verify_android_preparation', side_effect=ValueError('signed Android missing')))
            source = stack.enter_context(patch.object(M, 'source_provenance', side_effect=AssertionError('No source download')))
            api = stack.enter_context(patch.object(M, 'api', side_effect=AssertionError('No publication mutation')))
            native = stack.enter_context(patch.object(M, 'native_verify', side_effect=AssertionError('No native claim')))
            with self.assertRaisesRegex(ValueError, 'signed Android missing'):
                M.prepare(self.root / 'prepare', self.root / 'source', pin)
            with self.assertRaisesRegex(ValueError, 'signed Android missing'):
                M.publish(self.root / 'publish', self.root / 'source', pin, 1, 2, None)
            source.assert_not_called(); api.assert_not_called(); native.assert_not_called()
            self.assertFalse(M.read(self.root / 'publish/receipt.json')['pass'])

    def test_android_stage_keeps_only_validated_receipt_and_rechecks_same_live_anchor(self):
        pin = mac_pin(); output = self.root / 'prepare'; output.mkdir()
        receipt = android_receipt(pin); directories = []
        def checked(anchor, source, directory):
            self.assertEqual(anchor, pin['androidPrepared']); self.assertEqual(source, pin['source'])
            self.assertFalse(directory.exists()); directory.mkdir(); (directory / 'candidate.apk').write_bytes(b'fixture')
            directories.append(directory)
            return copy.deepcopy(receipt)
        helper = object()
        with patch.object(M, 'android_preflight', return_value=P), patch.object(P, 'verify_before_macos', side_effect=checked), \
             patch.object(M, 'android_publisher', return_value=helper), \
             patch.object(P, 'provenance', return_value={'exact': True}) as provenance:
            self.assertEqual(M.stage_android_preparation(pin, output), receipt)
            self.assertEqual({path.name for path in output.iterdir()}, {'android-preparation.json'})
            self.assertTrue(all(not path.exists() for path in directories))
            verified = M.verify_android_preparation(pin, output, fresh=True)
            self.assertEqual(verified['receipt'], receipt); self.assertEqual(verified['provenance'], {'exact': True})
            provenance.assert_called_once_with(pin['androidPrepared'], helper)
            for mutate in (lambda value:value.update(source='e' * 40),
                           lambda value:value['package'].update(sha256='0' * 64),
                           lambda value:value.update(signedUpgradeVerified=False),
                           lambda value:value.update(fileOnlyNativeVerified=False),
                           lambda value:value.update(physicalPhoneVerified=True)):
                changed = copy.deepcopy(receipt); mutate(changed); M.write(output / 'android-preparation.json', changed)
                with self.assertRaises(ValueError):
                    M.verify_android_preparation(pin, output, fresh=True)
            self.assertEqual(provenance.call_count, 1, 'invalid saved receipt must not reach provenance')
            M.write(output / 'android-preparation.json', receipt)
            provenance.side_effect = ValueError('previous preparation no longer successful')
            with self.assertRaisesRegex(ValueError, 'no longer successful'):
                M.verify_android_preparation(pin, output, fresh=True)

    def upgrade_reader_fixture(self):
        tree = self.root / 'source'; (tree / 'tools').mkdir(parents=True)
        reader = tree / 'tools/mouse660-upgrade-evidence.py'
        reader.write_text('import json\n'
                          'def verify(directory, platform, previous, package):\n'
                          '    (directory/"called.json").write_text(json.dumps({"platform":platform,"previous":previous,"package":package}))\n'
                          '    return json.loads((directory/"fixture-result.json").read_text())\n')
        proof = self.root / 'proof'; proof.mkdir(); package = self.root / M.KINDS['macos']['package']; package.write_bytes(b'owned fixture')
        # The exact source verify() API returns raw proof, not the CLI envelope.
        good = {'from': '6.0.59', 'to': '6.0.60', 'platform': 'darwin', 'publicChannelDownloadVerified': False,
                'package': {'name': package.name, **M.identity(package)},
                'baseline': {'name': 'fixture-published59.dmg', 'sha256': '1' * 64},
                'nativePids': [101, 102, 103, 104, 105, 106],
                'raw': [{'file': 'fixture-raw.json', 'bytes': 1, 'sha256': '2' * 64}]}
        receipt = {'schema': 'mouse-mac59-upgrade-acceptance/v1', 'passed': True,
                   'actual59Upgrade': True, 'physicalUserDeviceVerified': False, **good}
        M.write(proof / 'fixture-result.json', good)
        M.write(proof / 'upgrade-acceptance.json', receipt)
        return tree, proof, package, good, receipt

    def test_upgrade_reader_requires_published59_and_completed_native_update_button_proof(self):
        tree, proof, package, good, receipt = self.upgrade_reader_fixture()
        self.assertNotIn('passed', good)
        self.assertNotIn('actual59Upgrade', good)
        self.assertEqual(M.upgrade_verify(tree, proof, package), receipt)
        self.assertEqual(M.read(proof / 'called.json'), {'platform': 'darwin', 'previous': '6.0.59',
                          'package': {'name': package.name, **M.identity(package)}})
        for key, value in [('from', '6.0.58'), ('to', '6.0.59'), ('platform', 'win32'),
                           ('publicChannelDownloadVerified', True), ('passed', True)]:
            with self.subTest(rawField=key):
                M.write(proof / 'fixture-result.json', {**good, key: value})
                M.write(proof / 'upgrade-acceptance.json', {**receipt, key: value})
                with self.assertRaises(ValueError):
                    M.upgrade_verify(tree, proof, package)

    def test_upgrade_receipt_must_be_a_real_present_bounded_ordinary_file(self):
        tree, proof, package, good, receipt = self.upgrade_reader_fixture()
        actual = proof / 'upgrade-acceptance.json'
        actual.unlink()
        with self.assertRaisesRegex(ValueError, 'Actual archived'):
            M.upgrade_verify(tree, proof, package)
        actual.symlink_to(proof / 'fixture-result.json')
        with self.assertRaisesRegex(ValueError, 'Actual archived'):
            M.upgrade_verify(tree, proof, package)
        actual.unlink(); actual.write_bytes(b'')
        with self.assertRaisesRegex(ValueError, 'Actual archived'):
            M.upgrade_verify(tree, proof, package)
        with actual.open('wb') as stream:
            stream.seek(8 * 1024 * 1024); stream.write(b'x')
        with self.assertRaisesRegex(ValueError, 'Actual archived'):
            M.upgrade_verify(tree, proof, package)

    def test_upgrade_receipt_rejects_forged_flags_stale_binding_and_extra_or_missing_fields(self):
        tree, proof, package, good, receipt = self.upgrade_reader_fixture()
        mutations = [
            lambda r:r.update(schema='mouse-mac58-upgrade-acceptance/v1'),
            lambda r:r.update(passed=False), lambda r:r.update(passed=1),
            lambda r:r.update(actual59Upgrade=False), lambda r:r.update(actual59Upgrade=1),
            lambda r:r.update(physicalUserDeviceVerified=True), lambda r:r.update(physicalUserDeviceVerified=0),
            lambda r:r.update(publicChannelDownloadVerified=True),
            lambda r:r.update({'from': '6.0.58'}), lambda r:r.update(to='6.0.59'),
            lambda r:r['package'].update(sha256='3' * 64),
            lambda r:r['baseline'].update(sha256='4' * 64),
            lambda r:r['raw'][0].update(sha256='5' * 64),
            lambda r:r['nativePids'].__setitem__(0, 999),
            lambda r:r.update(unobservedExtra=True), lambda r:r.pop('raw'),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(mutation=index):
                changed = copy.deepcopy(receipt); mutate(changed)
                M.write(proof / 'upgrade-acceptance.json', changed)
                with self.assertRaisesRegex(ValueError, 'differs from verified raw'):
                    M.upgrade_verify(tree, proof, package)

    def test_upgrade_receipt_cannot_override_failed_or_newer_raw_verification(self):
        tree, proof, package, good, receipt = self.upgrade_reader_fixture()
        changed = copy.deepcopy(good); changed['raw'][0]['sha256'] = '6' * 64
        M.write(proof / 'fixture-result.json', changed)
        with self.assertRaisesRegex(ValueError, 'differs from verified raw'):
            M.upgrade_verify(tree, proof, package)
        (tree / 'tools/mouse660-upgrade-evidence.py').write_text(
            'def verify(directory, platform, previous, package):\n'
            '    raise ValueError("actual raw upgrade evidence rejected")\n')
        with self.assertRaisesRegex(ValueError, 'actual raw upgrade evidence rejected'):
            M.upgrade_verify(tree, proof, package)

    def test_direct_website_anchor_preserves_tv_and_is_bound_to_exact_publisher_attempt(self):
        anchor = mac_anchor()
        result = {'schema': 1, 'version': '6.0.60', 'scope': 'macos', 'publisher': anchor['publisher'],
                  'publisherRun': anchor['website']['run'], 'publisherAttempt': anchor['website']['attempt'],
                  'receiptSHA256': anchor['publicationReceiptSHA256'], 'publishedPlatforms': ['macos'],
                  'websiteInstallers': {'macos': {'url': 'https://mouse.black/downloads/' + M.KINDS['macos']['package'],
                                                 **anchor['package'], 'anonymousFullGet': True, 'sameOriginNoRedirect': True,
                                                 'headVerified': True, 'rangeVerified': True}},
                  'preservedAndroidTvFeedBlob': M.TV_FEED_BLOB,
                  'androidPreparation': android_receipt(mac_pin()),
                  'optionalDownloadsBefore': {'androidTv': M.TV_DOWNLOAD}, 'optionalDownloadsAfter': {'androidTv': M.TV_DOWNLOAD}}
        for flag in ('pass', 'publicFeedsVerified', 'catalogVerified', 'visibleLinksVerified', 'downloadScriptVerified',
                     'selectedInstallersVerified', 'metadataRecheckedAfterFullDownloads', 'otherPlatformsPreserved', 'androidTvPreserved'):
            result[flag] = True
        M.verify_macos_website_result(result, anchor)
        for key, value in [('publisherRun', 99), ('publisherAttempt', 2), ('publisher', 'e' * 40),
                           ('receiptSHA256', 'f' * 64), ('androidTvPreserved', False), ('preservedAndroidTvFeedBlob', '0' * 40),
                           ('optionalDownloadsAfter', {}), ('selectedInstallersVerified', False), ('androidPreparation', None)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                M.verify_macos_website_result({**result, key: value}, anchor)
        for mutate in (lambda value:value['androidPreparation'].update(source='f' * 40),
                       lambda value:value['androidPreparation']['package'].update(sha256='f' * 64)):
            changed = copy.deepcopy(result); mutate(changed)
            with self.assertRaises(ValueError):
                M.verify_macos_website_result(changed, anchor)

    def test_android_published_mac_reader_refuses_missing_or_foreign_preparation_before_network(self):
        anchor = mac_anchor()
        for pin in ({'scope': 'android', 'macosPublished': anchor},
                    {'scope': 'android', 'macosPublished': anchor, 'source': 'f' * 40, 'signedPreflight': android_anchor()},
                    {'scope': 'android', 'macosPublished': anchor, 'source': anchor['source'], 'signedPreflight': None}):
            with patch.object(M, 'api', side_effect=AssertionError('No network allowed')) as api:
                with self.assertRaises(ValueError):
                    M.verify_published_macos(pin, {}, self.root / 'mac-order')
                api.assert_not_called()

    def test_workflow_triggers_and_not_ready_pin_cannot_start_from_android_preparation_changes(self):
        workflow = (Path(__file__).parent.parent / M.WORKFLOW).read_text()
        triggers = workflow.split("'on':", 1)[1]
        self.assertIn('- mouse/publish60-ui', triggers)
        self.assertIn('workflow_dispatch: {}', triggers)
        self.assertEqual([line.strip()[2:] for line in triggers.split('    paths:', 1)[1].splitlines() if line.strip().startswith('- ')],
                         [M.WORKFLOW, M.PIN_PATH])
        self.assertIn('pin = module.configure(path)', workflow)
        self.assertIn('needs: preflight', workflow)
        self.assertIn('needs.preflight.outputs.reviewed == \'true\'', workflow)
        self.assertNotIn('mouse659-', workflow)
        self.assertIn('source/tools/mouse660-macos-native.py', workflow)
        self.assertIn('--from-version 6.0.59', workflow)

    def test_passive_mac_observer_guard_is_bound_to_new_owned_branch(self):
        observer=load('mouse660-macos-observe-native')
        environment={'CI':'true','GITHUB_ACTIONS':'true','RUNNER_OS':'macOS','GITHUB_REPOSITORY':M.RELEASE_REPO,
                     'GITHUB_REF':'refs/heads/'+M.BRANCH,'RUNNER_TEMP':str(self.root)}
        output=self.root/'macos-observation'
        self.assertEqual(observer.guarded_output(output,environment,'darwin'),output)
        for old in ('refs/heads/mouse/publish56-desktop','refs/heads/main'):
            with self.assertRaises(ValueError):observer.guarded_output(output,{**environment,'GITHUB_REF':old},'darwin')
        swift=Path(__file__).with_name('mouse660-macos-observer.swift').read_text()
        self.assertIn('"refs/heads/'+M.BRANCH+'"',swift)
        self.assertNotIn('publish56-desktop',swift)


if __name__ == '__main__':
    unittest.main()
